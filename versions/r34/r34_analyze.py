"""按已冻结定义汇总R34；图簇bootstrap，不把订单或图内重复当独立簇。"""
from collections import defaultdict
from pathlib import Path
import argparse
import csv
import gzip
import hashlib
import json
import random
import statistics

from r34_formal import file_hash, summary, validate_protocol

METRICS = ("ALL_mean_delay", "B_mean_delay", "C_mean_delay", "B_deadline_rate_delta",
           "ALL_p95_delta", "travel_km_delta", "active_min_delta")


def quantile(values, p):
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * p
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def cluster_interval(rows, metric, *, seed, repetitions=2000, confidence=0.95):
    clusters = defaultdict(list)
    for row in rows:
        clusters[row["graph_index"]].append(row[metric])
    cluster_ids = sorted(clusters)
    totals = [(sum(v for v in clusters[g] if v is not None),
               sum(v is not None for v in clusters[g])) for g in cluster_ids]
    n_valid = sum(n for _, n in totals)
    estimate = sum(s for s, _ in totals) / n_valid if n_valid else None
    rng = random.Random(seed)
    boot = []
    if n_valid:
        for _ in range(repetitions):
            draw = [totals[rng.randrange(len(totals))] for _ in totals]
            denominator = sum(n for _, n in draw)
            if denominator:
                boot.append(sum(s for s, _ in draw) / denominator)
    tail = (1 - confidence) / 2
    return dict(estimate=estimate, ci_low=quantile(boot, tail), ci_high=quantile(boot, 1 - tail),
                n_worlds=len(rows), n_valid=n_valid, n_graphs=len(totals), bootstrap_valid=len(boot))


def group_seed(seed, key):
    text = json.dumps([seed, list(key)], sort_keys=True, separators=(",", ":"))
    return int.from_bytes(hashlib.sha256(text.encode()).digest()[:8], "big")


def estimate_groups(rows, inference):
    groups = defaultdict(list)
    for row in rows:
        groups[(row["topology"], row["peak"], row["severity"], row["contrast"])].append(row)
    estimates = []
    for key, values in sorted(groups.items()):
        for metric in METRICS:
            result = cluster_interval(values, metric, seed=group_seed(inference["seed"], key),
                                      repetitions=inference["bootstrap_repetitions"], confidence=inference["confidence"])
            estimates.append(dict(topology=key[0], peak=key[1], severity=key[2], contrast=key[3], metric=metric, **result))
    return estimates


def rain_interactions(rows):
    index = {(r["topology"], r["graph_index"], r["repeat"], r["peak"], r["severity"], r["contrast"]): r for r in rows}
    if len(index) != len(rows):
        raise AssertionError("重复世界指标")
    interactions = []
    for row in rows:
        if row["severity"] == 0:
            continue
        key = (row["topology"], row["graph_index"], row["repeat"], row["peak"], 0.0, row["contrast"])
        baseline = index[key]
        if any(row[k] != baseline[k] for k in ("n_arrived", "n_B", "n_C")):
            raise AssertionError("雨强改变了固定需求")
        new = dict(row)
        for metric in METRICS:
            new[metric] = (row[metric] - baseline[metric]
                           if row[metric] is not None and baseline[metric] is not None else None)
        interactions.append(new)
    return interactions


def load_completed(protocol, folder, *, verify_archives=True):
    validate_protocol(protocol)
    folder = Path(folder)
    completion = json.loads((folder / "complete.json").read_text(encoding="utf-8"))
    assert completion["protocol_sha256"] == protocol["protocol_sha256"]
    checkpoint = folder / "progress.jsonl"
    assert file_hash(checkpoint) == completion["checkpoint_sha256"], "完成后检查点变化"
    with checkpoint.open(encoding="utf-8") as handle:
        records = [json.loads(line) for line in handle if line.strip()]
    assert len(records) == protocol["design"]["cells"] == completion["cells"]
    assert {r["unit_id"] for r in records} == {u["unit_id"] for u in protocol["units"]}
    assert len({r["unit_id"] for r in records}) == len(records)
    protocol_units = {u["unit_id"]: u for u in protocol["units"]}
    rows = []
    for record in records:
        path = folder / record["file"]
        assert file_hash(path) == record["archive_sha256"], "结果分片被修改"
        if verify_archives:
            with gzip.open(path, "rt", encoding="utf-8") as handle:
                text = handle.read()
            assert hashlib.sha256(text.encode()).hexdigest() == record["content_sha256"]
            payload = json.loads(text)
            assert payload["protocol_sha256"] == protocol["protocol_sha256"]
            assert payload["unit"] == protocol_units[record["unit_id"]]
            # 检查点指标必须能由完整分片重新得出；不只信任轻量日志。
            # 归档以 sort_keys=True 序列化，comparisons 键序为字典序，与运行时插入序
            # 不同；按对比名对齐后逐项核对，行列表顺序不是核对对象。
            derived = summary(payload["cell"], payload["unit"])
            assert {row["contrast"]: row for row in derived} == {row["contrast"]: row for row in record["rows"]}
        rows.extend(record["rows"])
    assert len(rows) == 4 * protocol["design"]["cells"]
    return rows, completion


def csv_new(path, rows):
    if not rows:
        raise ValueError("不输出空表")
    with path.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def fmt(value):
    return "NA" if value is None else f"{value:.4f}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=False)
    protocol = json.loads(Path(args.protocol).read_text(encoding="utf-8"))
    rows, completion = load_completed(protocol, args.run_dir)
    estimates = estimate_groups(rows, protocol["inference"])
    interactions = estimate_groups(rain_interactions(rows), protocol["inference"])
    csv_new(output / "world_differences.csv", rows)
    csv_new(output / "group_estimates.csv", estimates)
    csv_new(output / "rain_interactions.csv", interactions)
    descriptive = []
    for contrast in sorted({r["contrast"] for r in rows}):
        values = [r for r in rows if r["contrast"] == contrast]
        descriptive.append(dict(contrast=contrast, **{metric: statistics.mean(r[metric] for r in values if r[metric] is not None)
                                                       for metric in METRICS}))
    csv_new(output / "descriptive_all_worlds.csv", descriptive)
    primary = [e for e in estimates if e["contrast"] == "I1-I0" and e["metric"] == "ALL_mean_delay"]
    lines = ["# R34冻结主样本汇总", "", "仅限声明的合成模型；区间按图实例聚类，点对点且未做多重检验控制。",
             "正差表示优先约束增加平均耗时；不是实际平台因果效应。", "",
             "| 图族 | 峰期 | 雨强 | I1−I0平均耗时差（分/单） | 95%图簇区间 | 世界数 | 图簇数 |",
             "|---|---|---:|---:|---|---:|---:|"]
    for e in primary:
        lines.append(f"| {e['topology']} | {e['peak']} | {e['severity']} | {fmt(e['estimate'])} | "
                     f"[{fmt(e['ci_low'])}, {fmt(e['ci_high'])}] | {e['n_valid']} | {e['n_graphs']} |")
    lines += ["", "图内重复不作为独立簇；主结果不按订单数加权。只有10图簇时尾部精度有限。",
              "全体需求在该模型中强制最终配送；零失败不是现实取消或拒单风险结论。",
              "源码与协议冻结不等于独立对抗审查；文献新颖性、现实校准和完整利润仍未确立。"]
    with (output / "results-summary.md").open("x", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    metadata = dict(status="ANALYZED-FROZEN-SYNTHETIC-SAMPLE", protocol_sha256=protocol["protocol_sha256"],
                    cells=completion["cells"], worlds=completion["worlds"], checkpoint_sha256=completion["checkpoint_sha256"],
                    inference=protocol["inference"],
                    analyzer_sha256=hashlib.sha256(Path(__file__).read_text(encoding="utf-8").encode()).hexdigest(),
                    pointwise_no_multiplicity_control=True, full_archives_verified=True)
    with (output / "analysis.json").open("x", encoding="utf-8") as handle:
        json.dump(metadata, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps(metadata, ensure_ascii=False, indent=2))
    print("DESCRIPTIVE (not a pooled-cluster CI):", json.dumps(descriptive, ensure_ascii=False))


if __name__ == "__main__":
    main()
