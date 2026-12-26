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
from r34_benchmark import add_metrics, paired
from r34_dynamic import run_world
from r34_formal import summary, validate_protocol
from r34_inputs import fingerprint, make_inputs

TOL = 1e-7


def close(x, y, context):
    if not math.isclose(x, y, rel_tol=0, abs_tol=TOL):
        raise AssertionError(f"{context}: {x} != {y}")


def inputs():
    if not __debug__:
        raise RuntimeError("R34 协议核验依赖断言，请关闭 -O")
    protocol = json.loads((ARCHIVE / "r34_main_protocol.json").read_text(encoding="utf-8"))
    validate_protocol(protocol)
    with (ARCHIVE / "analysis_main_v1/world_differences.csv").open(encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["contrast"] == "I1-I0"]
    with (ARCHIVE / "formal_main_v1/progress.jsonl").open(encoding="utf-8") as f:
        log = [json.loads(line) for line in f]
    reference = {r["unit_id"]: r for r in rows}
    hashes = {r["unit_id"]: r["input_fingerprint"] for r in log}
    units = protocol["units"]
    if not (len(rows) == len(log) == len(units) == 1800 and
            reference.keys() == hashes.keys() == {u["unit_id"] for u in units}):
        raise ValueError("公开协议、逐单元比较及检查点不匹配")
    # 在 R34 已公布的结果中定位优先申请组平均增量最大的单元，单独输出该单元的轨迹。
    case = max(rows, key=lambda r: float(r["C_mean_delay"]))["unit_id"]
    return [(u, protocol["input_settings"], protocol["config"], reference[u["unit_id"]],
             hashes[u["unit_id"]], u["unit_id"] == case) for u in units]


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
    network, orders, nodes, manifest = make_inputs(**settings, **{
        k: unit[k] for k in ("seed", "graph_seed", "topology", "peak")})
    if fingerprint(manifest) != digest:
        raise AssertionError(f"{uid} 输入指纹不符")
    # 共同期限沿用 R34 源码：同雨强 T0 普通预测加余量。
    tail = run_world(network, orders, nodes, policy="T0", severity=severity, audit=False, **config)
    deadlines = {o["order_id"]: o["common_deadline"] for o in tail["orders"]}
    worlds = {}
    for policy in ("I0", "I1"):
        world = run_world(network, orders, nodes, policy=policy, severity=severity,
                          common_deadlines=deadlines, **config)
        worlds[policy] = add_metrics(world, network, orders, settings["horizon"], severity, config)
    base, treatment = worlds.values()
    cell = dict(worlds=worlds, comparisons={"I1-I0": paired(base, treatment)})
    comparison = summary(cell, unit)[0]
    for field in list(expected)[7:]:
        close(comparison[field], float(expected[field]), (uid, field))
    lhs, rhs = [decompose(w, network, orders, config["speed"], severity) for w in worlds.values()]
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
    return applications, history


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
    tasks = inputs()
    rows, history = [], []
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for i, (applications, events) in enumerate(pool.map(replay, tasks, chunksize=3), 1):
            rows.extend(applications)
            history.extend(events)
            if i % 100 == 0:
                print(f"R35 {i}/{len(tasks)}", flush=True)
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
