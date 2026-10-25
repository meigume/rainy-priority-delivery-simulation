"""冻结与执行R34固定主样本；gzip完整世界＋只追加检查点，拒绝覆盖历史。"""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import gzip
import hashlib
import json
import platform
import sys
import time

from r34_benchmark import CONFIG, source_hashes, run_cell
from r34_inputs import fingerprint, parent
from r34_review import review_cell

ROOT = 2026101604


def derive(*parts):
    return int.from_bytes(hashlib.sha256(":".join(map(str, (ROOT,) + parts)).encode()).digest()[:8], "big")


def frozen_sources():
    result = source_hashes()
    folder = Path(__file__).resolve().parent
    for name in ("r34_formal.py", "r34_review.py", "test_r34_insertion.py", "test_r34_dynamic.py", "test_r34_formal.py"):
        result[f"r34/{name}"] = hashlib.sha256((folder / name).read_text(encoding="utf-8").encode()).hexdigest()
    return result


def utc():
    return datetime.now(timezone.utc).isoformat()


def write_new(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, allow_nan=False, indent=2)
        handle.write("\n")


def build_protocol(profile="main"):
    if profile not in ("main", "test"):
        raise ValueError("协议配置错误")
    topologies = ("rgg", "grid", "radial") if profile == "main" else ("radial",)
    graphs, repeats = (10, 10) if profile == "main" else (2, 2)
    loads = (False, True) if profile == "main" else (True,)
    rains = (0.0, 0.35, 0.7) if profile == "main" else (0.0, 0.7)
    graph_records, units, unique_weights, seeds = [], [], set(), set()
    for topo in topologies:
        for g in range(graphs):
            graph_seed = derive("graph", topo, g)
            graph = parent.generate_street_network(topo, graph_seed)
            graph_data = dict(nodes=[(p.x, p.y) for p in graph.nodes], edges=graph.edges, distances=graph.D)
            weights_hash = fingerprint(sorted(w for _, _, w in graph.edges))
            if weights_hash in unique_weights:
                raise AssertionError("图边权签名重复，不能宣称独立图变化")
            unique_weights.add(weights_hash)
            graph_records.append(dict(topology=topo, graph_index=g, graph_seed=graph_seed,
                                      graph_fingerprint=fingerprint(graph_data), weights_hash=weights_hash,
                                      n_nodes=len(graph.nodes), n_edges=len(graph.edges)))
            for repeat in range(repeats):
                for peak in loads:
                    seed = derive("orders", topo, g, repeat, int(peak))
                    if seed in seeds or seed == 20261004:
                        raise AssertionError("正式订单种子重复或与开发种子相同")
                    seeds.add(seed)
                    for severity in rains:
                        name = f"{topo}-g{g:02d}-r{repeat:02d}-p{int(peak)}-s{severity:g}"
                        units.append(dict(unit_id=name, topology=topo, graph_index=g, repeat=repeat,
                                          graph_seed=graph_seed, seed=seed, peak=peak, severity=severity))
    protocol = dict(model_spec_id="r34-fixed-resource-deterministic-budget-main-1.0",
                    status="FROZEN-BEFORE-FORMAL-RUN" if profile == "main" else "TEST-ONLY",
                    profile=profile, created_at=utc(), master_seed=ROOT, config=dict(CONFIG),
                    input_settings=dict(horizon=240.0 if profile == "main" else 15.0,
                                        n_riders=8 if profile == "main" else 2, prep_max=5.0),
                    design=dict(topologies=list(topologies), graphs_per_topology=graphs, repeats_per_graph=repeats,
                                loads=list(loads), rains=list(rains), cells=len(units), worlds=4 * len(units)),
                    assumptions=dict(known_prep=True, all_requests_delivered=True, all_riders_accept=True,
                                     fixed_fleet=True, physical_capacity=3, priority_class="fixed WTP fee5 labels",
                                     predictor="expected travel factor; actual u private to movement",
                                     protection="per-decision predicted B delay relative to normal, not cumulative or probabilistic",
                                     waiting=False, cancellation=False, full_profit=False, welfare=False),
                    primary=dict(contrast="I1-I0", metric="ALL_mean_delay", weight="equal exogenous worlds",
                                 interpretation="positive means priority constraint increases total-customer mean elapsed"),
                    secondary_metrics=["B_mean_delay", "C_mean_delay", "B_deadline_rate_delta", "ALL_p95_delta",
                                       "travel_km_delta", "active_min_delta"],
                    diagnostic_contrasts=["T1-T0", "I0-T0", "I1-T0"],
                    inference=dict(cluster="graph instance within topology", bootstrap_repetitions=2000,
                                   confidence=0.95, method="percentile cluster bootstrap with replacement",
                                   seed=derive("bootstrap"), missing_C="retain world; omit only undefined C metric and report n",
                                   stratification="topology x load x rain; no pooled independent-order inference",
                                   multiplicity="pointwise intervals, no familywise or optimality claim",
                                   rain_interaction="pair same graph/rep/load policy contrast at severity s minus severity0",
                                   precision="10 synthetic graph clusters; finite simulation precision not real-city causal inference"),
                    graph_records=graph_records, units=units, source_hashes=frozen_sources())
    protocol["protocol_sha256"] = fingerprint(protocol)
    return protocol


def validate_protocol(protocol):
    expected = protocol["protocol_sha256"]
    assert fingerprint({k: v for k, v in protocol.items() if k != "protocol_sha256"}) == expected, "协议被修改"
    assert protocol["source_hashes"] == frozen_sources(), "冻结后源码变化，需新版本而非沿用正式协议"
    assert len(protocol["units"]) == protocol["design"]["cells"]
    assert len({u["unit_id"] for u in protocol["units"]}) == len(protocol["units"])


def summary(cell, unit):
    rows = []
    for contrast, pair in cell["comparisons"].items():
        baseline, treatment = {"T1-T0": ("T0", "T1"), "I0-T0": ("T0", "I0"),
                               "I1-I0": ("I0", "I1"), "I1-T0": ("T0", "I1")}[contrast]
        bm, tm = cell["worlds"][baseline]["metrics"], cell["worlds"][treatment]["metrics"]
        n_b = pair["cohorts"]["B"]["n"]
        row = dict(unit_id=unit["unit_id"], topology=unit["topology"], graph_index=unit["graph_index"],
                   repeat=unit["repeat"], peak=unit["peak"], severity=unit["severity"], contrast=contrast,
                   n_arrived=tm["n_arrived"], n_B=n_b, n_C=pair["cohorts"]["C"]["n"],
                   ALL_mean_delay=pair["cohorts"]["ALL"]["mean_delay"],
                   B_mean_delay=pair["cohorts"]["B"]["mean_delay"], C_mean_delay=pair["cohorts"]["C"]["mean_delay"],
                   B_deadline_rate_delta=pair["cohorts"]["B"]["common_deadline_violation_delta"] / n_b if n_b else None,
                   ALL_p95_delta=(tm["cohorts"]["ALL"]["delivered_p95"] - bm["cohorts"]["ALL"]["delivered_p95"]
                                  if tm["n_arrived"] else None),
                   travel_km_delta=pair["resources_delta"]["travel_km"], active_min_delta=pair["resources_delta"]["active_min"],
                   accepted_priority=tm["n_priority_accepted"], n_failed=tm["n_failed"])
        rows.append(row)
    return rows


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_protocol(protocol, folder, limit=None):
    validate_protocol(protocol)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    manifest_path = folder / "manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert manifest["protocol_sha256"] == protocol["protocol_sha256"], "输出目录属于其他协议"
    else:
        write_new(manifest_path, dict(protocol_sha256=protocol["protocol_sha256"], source_hashes=protocol["source_hashes"],
                                      started_at=utc(), python=sys.version, executable=sys.executable, platform=platform.platform()))
    checkpoint = folder / "progress.jsonl"
    records = []
    if checkpoint.exists():
        with checkpoint.open(encoding="utf-8") as handle:
            records = [json.loads(line) for line in handle if line.strip()]
    done = {r["unit_id"]: r for r in records}
    assert len(done) == len(records), "检查点有重复单元"
    expected_units = {u["unit_id"] for u in protocol["units"]}
    assert done.keys() <= expected_units, "检查点有协议外单元"
    for record in records:
        assert file_hash(folder / record["file"]) == record["archive_sha256"], "已完成分片被修改"
    graph_hashes = {(r["topology"], r["graph_index"]): r["graph_fingerprint"] for r in protocol["graph_records"]}
    input_crn = {}
    for record in records:
        key = (record["topology"], record["graph_index"], record["repeat"], record["peak"])
        assert key not in input_crn or input_crn[key] == record["input_fingerprint"]
        input_crn[key] = record["input_fingerprint"]
    added = 0
    started = time.perf_counter()
    for unit in protocol["units"]:
        if unit["unit_id"] in done:
            continue
        if limit is not None and added >= limit:
            break
        validate_protocol(protocol)
        args = {k: unit[k] for k in ("seed", "graph_seed", "topology", "severity", "peak")}
        cell = run_cell(**args, **protocol["input_settings"], config=protocol["config"])
        assert fingerprint(cell["inputs"]["graph"]) == graph_hashes[(unit["topology"], unit["graph_index"])], "图与冻结清单不一致"
        key = (unit["topology"], unit["graph_index"], unit["repeat"], unit["peak"])
        assert key not in input_crn or input_crn[key] == cell["input_fingerprint"], "跨雨强外生输入改变"
        input_crn[key] = cell["input_fingerprint"]
        review_cell(cell, protocol["config"])
        validate_protocol(protocol)
        payload = dict(protocol_sha256=protocol["protocol_sha256"], unit=unit, cell=cell)
        text = json.dumps(payload, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":"))
        relative = f"cells/{unit['unit_id']}.json.gz"
        target = folder / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        # 不覆盖已归档分片。若在写分片后、写检查点前中断，显式停下供核对。
        with gzip.open(target, "xt", encoding="utf-8", compresslevel=6) as handle:
            handle.write(text)
        record = dict(unit_id=unit["unit_id"], topology=unit["topology"], graph_index=unit["graph_index"],
                      repeat=unit["repeat"], peak=unit["peak"], severity=unit["severity"], file=relative,
                      input_fingerprint=cell["input_fingerprint"], content_sha256=hashlib.sha256(text.encode()).hexdigest(),
                      archive_sha256=file_hash(target), rows=summary(cell, unit),
                      runtime_seconds=sum(cell["runtime_seconds"].values()))
        with checkpoint.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n")
            handle.flush()
        done[unit["unit_id"]] = record
        added += 1
        if added % 25 == 0 or len(done) == len(protocol["units"]):
            print(f"PROGRESS {len(done)}/{len(protocol['units'])} cells; added_seconds={time.perf_counter() - started:.1f}", flush=True)
    complete = len(done) == len(protocol["units"])
    if complete:
        validate_protocol(protocol)
        completion = folder / "complete.json"
        if not completion.exists():
            write_new(completion, dict(status="COMPLETED-AUTHOR-AUDITED", protocol_sha256=protocol["protocol_sha256"],
                                       cells=len(done), worlds=4 * len(done), checkpoint_sha256=file_hash(checkpoint),
                                       finished_at=utc(), limitation="No independent external adversarial review; no real-platform inference."))
        else:
            value = json.loads(completion.read_text(encoding="utf-8"))
            assert value["checkpoint_sha256"] == file_hash(checkpoint), "完成后检查点发生变化"
    return dict(complete=complete, cells=len(done), added=added)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    freeze = sub.add_parser("freeze")
    freeze.add_argument("--profile", choices=("main", "test"), default="main")
    freeze.add_argument("--output", required=True)
    run = sub.add_parser("run")
    run.add_argument("--protocol", required=True)
    run.add_argument("--output-dir", required=True)
    run.add_argument("--limit", type=int)
    args = parser.parse_args()
    if args.command == "freeze":
        value = build_protocol(args.profile)
        write_new(Path(args.output), value)
        print(json.dumps(dict(protocol_sha256=value["protocol_sha256"], design=value["design"]), ensure_ascii=False))
    else:
        if args.limit is not None and args.limit < 1:
            raise ValueError("limit必须为正")
        protocol = json.loads(Path(args.protocol).read_text(encoding="utf-8"))
        print(json.dumps(run_protocol(protocol, args.output_dir, args.limit), ensure_ascii=False))


if __name__ == "__main__":
    main()
