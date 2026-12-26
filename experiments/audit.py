import argparse
import csv
import json
import math
import os
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "archive" / "versions" / "r34"
sys.path.insert(0, str(ARCHIVE))
from r34_analyze import METRICS, estimate_groups, rain_interactions
from r34_benchmark import run_cell
from r34_dynamic import InputOrder, Network
from r34_formal import summary, validate_protocol
from r34_insertion import Request
from r34_review import review_cell

TOL = 1e-7
CONTRASTS = ("T1-T0", "I0-T0", "I1-I0", "I1-T0")


def close(x, y, context):
    if not math.isclose(x, y, rel_tol=0, abs_tol=TOL):
        raise AssertionError(f"{context}: {x} != {y}")


def inputs():
    if not __debug__:
        raise RuntimeError("R34 协议核验依赖断言，请关闭 -O")
    protocol = json.loads((ARCHIVE / "r34_main_protocol.json").read_text(encoding="utf-8"))
    validate_protocol(protocol)
    with (ARCHIVE / "formal_main_v1/progress.jsonl").open(encoding="utf-8") as f:
        log = [json.loads(line) for line in f]
    reference = {r["unit_id"]: r for r in log}
    units = protocol["units"]
    if len(log) != 1800 or reference.keys() != {u["unit_id"] for u in units}:
        raise ValueError("公开协议、逐单元比较及检查点不匹配")
    tasks = []
    for u in units:
        entry = reference[u["unit_id"]]
        comparisons = {r["contrast"]: r for r in entry["rows"]}
        if len(entry["rows"]) != 4 or set(comparisons) != set(CONTRASTS):
            raise ValueError("检查点的四组对照不完整")
        tasks.append((u, protocol["input_settings"], protocol["config"], comparisons, entry["input_fingerprint"]))
    # 在 R34 已公布的结果中定位优先申请组平均增量最大的单元，单独输出该单元的轨迹。
    case = max(tasks, key=lambda t: t[3]["I1-I0"]["C_mean_delay"])
    return [(*t, t is case) for t in tasks], protocol["inference"]


def check_table(name, actual):
    with (ARCHIVE / "analysis_main_v1" / name).open(encoding="utf-8", newline="") as f:
        for i, (row, ref) in enumerate(zip(actual, csv.DictReader(f), strict=True), 2):
            if row.keys() != ref.keys():
                raise AssertionError(f"{name} 字段不符")
            for key, value in row.items():
                if type(value) is float:
                    close(value, float(ref[key]), (name, i, key))
                elif str(value) != ref[key]:
                    raise AssertionError((name, i, key, value, ref[key]))
    print(f"{name} 核验通过，{len(actual)} 行", flush=True)


def check_all(rows, inference):
    check_table("world_differences.csv", rows)
    check_table("group_estimates.csv", estimate_groups(rows, inference))
    check_table("rain_interactions.csv", estimate_groups(rain_interactions(rows), inference))
    overall = []
    for contrast in sorted(CONTRASTS):
        selected = [r for r in rows if r["contrast"] == contrast]
        overall.append(dict(contrast=contrast, **{m: statistics.mean(r[m] for r in selected) for m in METRICS}))
    check_table("descriptive_all_worlds.csv", overall)


def decompose(world, network, orders, speed, severity):
    # 每次派单后，固定当时的停靠序列，按实际旅行乘数推演至送达。
    # 只作事后核算，未来行程和乘数均不反馈给 R34 的派单程序。
    items = {o.request.order_id: o for o in orders}
    rows = {o["order_id"]: o for o in world["orders"]}
    legs = {}
    for leg in world["legs"]:
        legs.setdefault((leg["rider_id"], leg["order_id"], leg["pickup"]), []).append(leg)
    stats = {}
    for decision in world["decisions"]:
        new = decision["order_id"]
        at = decision["at"]
        previous = None
        normal = dict(decision["normal_completed"])
        chosen = dict(decision["chosen_completed"])
        for oid, pickup in decision["stops"]:
            item = items[oid]
            req = item.request
            target = req.merchant if pickup else req.customer
            factor = 1 + severity * (0.55 + 0.45 * (item.pickup_u if pickup else item.delivery_u))
            if previous is None:
                # 首段可能已经在途中、被再次中断或正在等餐。使用原计划全段长度而非最终走过的长度。
                chain = legs[decision["chosen_rider"], oid, pickup]
                leg = next(l for l in chain if l["start"] <= at <= l["end"])
                length = sum(piece[2] for piece in leg.get("planned_pieces", ()))
                t = leg["start"] + length / speed * factor
            else:
                t += network.distances[previous][target] / speed * factor
            previous = target
            if pickup:
                t = max(t, req.ready)
                continue
            if severity == 0:
                close(t, chosen[oid], (oid, "无雨时固定路线预测"))
            if oid == new:
                stats[oid] = dict(normal=normal[oid], initial=chosen[oid], frozen=t, last=t,
                                  by_priority=0.0, by_other=0.0, updates=0)
            else:
                s = stats[oid]
                key = "by_priority" if decision["priority_accepted"] else "by_other"
                s[key] += t - s["last"]
                s["updates"] += abs(t - s["last"]) > TOL
                s["last"] = t
    for oid, row in rows.items():
        s = stats[oid]
        close(s["last"], row["delivered_at"], (oid, "最后一次固定路线与送达"))
        close(s["frozen"] + s["by_priority"] + s["by_other"], row["delivered_at"], (oid, "后续变化"))
    return stats


def trace(world, unit_id):
    kinds = {row["order_id"]: row["kind"] for row in world["orders"]}
    events = []
    for d in world["decisions"]:
        for oid, eta in d["chosen_completed"]:
            if kinds[oid] == "C":
                events.append(dict(unit_id=unit_id, order_id=oid, policy=world["policy"],
                                   event="arrival" if oid == d["order_id"] else "update",
                                   at=d["at"], eta=eta, trigger_id=d["order_id"],
                                   trigger_accepted=int(d["priority_accepted"])))
    for r in world["orders"]:
        if r["kind"] == "C":
            events.append(dict(unit_id=unit_id, order_id=r["order_id"], policy=world["policy"],
                               event="delivery", at=r["delivered_at"], eta=r["delivered_at"],
                               trigger_id="", trigger_accepted=""))
    return sorted(events, key=lambda e: (e["order_id"], e["at"]))


def replay(task):
    unit, settings, config, expected, digest, record = task
    uid = unit["unit_id"]
    severity = unit["severity"]
    # 直接使用原四策略入口和审计代码，按同雨强 T0 普通预测加余量确定共同期限。
    cell = run_cell(**settings, config=config, **{
        k: unit[k] for k in ("seed", "graph_seed", "topology", "peak", "severity")})
    if cell["input_fingerprint"] != digest:
        raise AssertionError(f"{uid} 输入指纹不符")
    review_cell(cell, config)
    comparisons = summary(cell, unit)
    if {r["contrast"]: r for r in comparisons} != expected:
        raise AssertionError(f"{uid} 重算结果与原检查点不符")
    manifest = cell["inputs"]
    graph = manifest["graph"]
    network = Network(graph["distances"], graph["edges"])
    orders = [InputOrder(Request(**o["request"]), o["pickup_u"], o["delivery_u"]) for o in manifest["orders"]]
    base, treatment = cell["worlds"]["I0"], cell["worlds"]["I1"]
    lhs, rhs = [decompose(w, network, orders, config["speed"], severity) for w in (base, treatment)]
    applications = []
    for a, b in zip(base["orders"], treatment["orders"], strict=True):
        oid = a["order_id"]
        if oid != b["order_id"]:
            raise AssertionError(f"{uid} 订单顺序不符")
        if b["kind"] != "C":
            continue
        x, y = lhs[oid], rhs[oid]
        gain = y["normal"] - y["initial"]
        state = y["normal"] - x["initial"]
        error = (y["frozen"] - y["initial"]) - (x["frozen"] - x["initial"])
        later = (y["last"] - y["frozen"]) - (x["last"] - x["frozen"])
        delta = b["delivered_at"] - a["delivered_at"]
        close(state - gain + error + later, delta, (uid, oid, "分解"))
        applications.append(dict(unit_id=uid, order_id=oid, accepted=int(b["priority_accepted"]),
            arrival=a["arrival"], initial_i0=x["initial"], normal_i1=y["normal"], initial_i1=y["initial"],
            predicted_gain=gain, delivered_i0=a["delivered_at"], delivered_i1=b["delivered_at"],
            delta=delta, state_gap=state, error_gap=error, later_gap=later,
            later_priority_i1=y["by_priority"], later_other_i1=y["by_other"],
            later_i0=x["by_other"], changes_i1=y["updates"]))
    history = trace(base, uid) + trace(treatment, uid) if record else []
    return applications, history, comparisons


def describe(rows):
    fields = ["delta", "state_gap", "predicted_gain", "error_gap", "later_gap",
              "later_priority_i1", "later_other_i1", "later_i0", "changes_i1"]
    return dict(n=len(rows), faster=sum(r["delta"] < -TOL for r in rows),
                slower=sum(r["delta"] > TOL for r in rows),
                median_delta=statistics.median(r["delta"] for r in rows),
                means={k: statistics.mean(r[k] for r in rows) for k in fields})


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(v, 8) if isinstance(v, float) else v for k, v in row.items()})


def main():
    ap = argparse.ArgumentParser(description="重新运行 R34 并核验逐单元差分，生成 R35 分解表")
    ap.add_argument("--jobs", type=int, default=min(6, os.cpu_count() or 1))
    ap.add_argument("--output", type=Path, default=ROOT / "results")
    args = ap.parse_args()
    tasks, inference = inputs()
    rows, history, comparisons = [], [], []
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for i, (applications, events, pairs) in enumerate(pool.map(replay, tasks, chunksize=3), 1):
            rows.extend(applications)
            history.extend(events)
            comparisons.extend(pairs)
            if i % 100 == 0:
                print(f"R35 {i}/{len(tasks)}", flush=True)
    check_all(comparisons, inference)
    report = dict(checked_pairs=len(tasks), applications=describe(rows),
                  accepted=describe([r for r in rows if r["accepted"]]),
                  fallback=describe([r for r in rows if not r["accepted"]]),
                  case=history[0]["unit_id"])
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "orders.csv", rows)
    write_csv(args.output / "trace.csv", history)
    (args.output / "audit.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n",
                                            encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
