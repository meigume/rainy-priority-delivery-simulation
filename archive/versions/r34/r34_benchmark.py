"""R34开发配对运行；正式样本协议尚未冻结，不能将本输出称正式论文结果。"""
from dataclasses import asdict
from pathlib import Path
import argparse
import hashlib
import json
import math
import platform
import statistics
import sys
import time

from r34_dynamic import run_world
from r34_inputs import make_inputs, fingerprint, parent

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "r33"))
from r33_accounting import evaluate_world

POLICIES = ("T0", "T1", "I0", "I1")
CONFIG = dict(speed=0.4, capacity=3, delta=1.0, budget=2.0, slack=10.0)


def source_hashes():
    folder = Path(__file__).resolve().parent
    paths = [folder / name for name in ("r34_insertion.py", "r34_dynamic.py", "r34_inputs.py", "r34_benchmark.py")]
    paths += [folder.parent / "r33" / name for name in ("r33_engine.py", "r33_accounting.py")]
    return {p.relative_to(folder.parent).as_posix(): hashlib.sha256(p.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
            for p in paths}


def add_metrics(world, network, orders, horizon, severity, config):
    inputs = {o.request.order_id: o for o in orders}
    wait_by_order = {oid: 0.0 for oid in inputs}
    for leg in world["legs"]:
        wait_by_order[leg["order_id"]] += leg["wait_min"]
    rows = []
    for row in world["orders"]:
        item = inputs[row["order_id"]]
        request = item.request
        direct = network.distances[request.merchant][request.customer] / config["speed"]
        direct *= 1 + severity * (0.55 + 0.45 * item.delivery_u)
        rows.append(dict(order_id=row["order_id"], kind=row["kind"], arrival=row["arrival"],
                         delivered_at=row["delivered_at"], cancelled=False,
                         inserted=row["priority_accepted"], common_deadline=row["common_deadline"],
                         direct_service_min=request.ready - request.arrival + direct,
                         wait_min=wait_by_order[row["order_id"]], insert_gross_km=0.0, insert_gross_min=0.0))
    # 复用R33的订单／资源测量，不导出零合同现金账，不假装核算了利润。
    accounting = evaluate_world(rows, world["riders"], horizon=horizon, fee=0.0,
                                split_rate=0.0, distance_rate=0.0, time_rate=0.0,
                                compensation_rate=0.0, slack=config["slack"], penalties=(30., 60., 120., 240.))
    world["metrics"] = dict(cohorts=accounting["cohorts"],
                            resources={k: accounting["resources"][k] for k in
                                       ("travel_km", "travel_min", "wait_min", "active_min", "completed_orders_per_km")},
                            n_priority_accepted=sum(r["priority_accepted"] for r in world["orders"]),
                            last_delivery=max((r["delivered_at"] for r in world["orders"]), default=None),
                            n_arrived=len(rows), n_failed=0)
    # 累计资源必须逐骑手逐段对平，两个时钟分开核对。
    for rider in world["riders"]:
        logs = [l for l in world["legs"] if l["rider_id"] == rider["rider_id"]]
        for key, field in (("travel_km", "km"), ("travel_min", "travel_min"), ("wait_min", "wait_min")):
            if not math.isclose(rider[key], sum(l[field] for l in logs), rel_tol=1e-10, abs_tol=1e-8):
                raise AssertionError(f"骑手资源账不平：{key}")
        for left, right in zip(logs, logs[1:]):
            if left["end"] > right["start"] + 1e-8:
                raise AssertionError("骑手资源时段重叠")
    # 某单被携带经过其他订单任务时，使用那些任务的实际乘数；它自身的
    # 直送乘数仅是独送参考，不是所有共享路线的物理下界，excess允许为负。
    world["metrics"]["n_negative_direct_excess"] = sum(
        row["delivered_at"] < row["arrival"] + row["direct_service_min"] - 1e-8 for row in rows)
    world["metrics"]["direct_reference_note"] = "own-task direct multiplier is a solo-service reference, not a universal lower bound"
    for row in rows:
        request = inputs[row["order_id"]].request
        fastest = network.distances[request.merchant][request.customer] / config["speed"] * (1 + severity * 0.55)
        if row["delivered_at"] < request.ready + fastest - 1e-8:
            raise AssertionError(f"送达快于统一最快旅行下界: {row['order_id']}")
    return world


def paired(baseline, treatment):
    bm = {r["order_id"]: r for r in baseline["orders"]}
    tm = {r["order_id"]: r for r in treatment["orders"]}
    if bm.keys() != tm.keys():
        raise AssertionError("跨策略订单不一致")
    for oid in bm:
        if any(bm[oid][k] != tm[oid][k] for k in ("arrival", "kind", "common_deadline")):
            raise AssertionError("共同需求或承诺不一致")
    cohorts = {}
    for kind in ("ALL", "B", "C"):
        ids = [oid for oid in bm if kind == "ALL" or bm[oid]["kind"] == kind]
        delay = [tm[i]["delivered_at"] - bm[i]["delivered_at"] for i in ids]
        bviol = sum(bm[i]["delivered_at"] > bm[i]["common_deadline"] for i in ids)
        tviol = sum(tm[i]["delivered_at"] > tm[i]["common_deadline"] for i in ids)
        cohorts[kind] = dict(n=len(ids), mean_delay=statistics.mean(delay) if ids else None,
                             total_delay=sum(delay), common_deadline_violation_delta=tviol - bviol)
    resources = {k: treatment["metrics"]["resources"][k] - baseline["metrics"]["resources"][k]
                 for k in ("travel_km", "travel_min", "wait_min", "active_min")}
    return dict(cohorts=cohorts, resources_delta=resources)


def run_cell(*, seed, graph_seed, topology, severity, peak=True, horizon=240.0,
             n_riders=8, prep_max=5.0, config=None, audit=True):
    config = dict(CONFIG if config is None else config)
    network, orders, nodes, manifest = make_inputs(seed=seed, graph_seed=graph_seed, topology=topology,
                                                   peak=peak, horizon=horizon, n_riders=n_riders, prep_max=prep_max)
    digest = fingerprint(manifest)
    worlds, runtimes = {}, {}
    deadlines = None
    for policy in POLICIES:
        started = time.perf_counter()
        world = run_world(network, orders, nodes, policy=policy, severity=severity,
                          common_deadlines=deadlines, audit=audit, **config)
        runtimes[policy] = time.perf_counter() - started
        if policy == "T0":
            deadlines = {o["order_id"]: o["common_deadline"] for o in world["orders"]}
        worlds[policy] = add_metrics(world, network, orders, horizon, severity, config)
        worlds[policy]["input_fingerprint"] = digest
    comparisons = {"T1-T0": paired(worlds["T0"], worlds["T1"]),
                   "I0-T0": paired(worlds["T0"], worlds["I0"]),
                   "I1-I0": paired(worlds["I0"], worlds["I1"]),
                   "I1-T0": paired(worlds["T0"], worlds["I1"])}
    return dict(seed=seed, graph_seed=graph_seed, topology=topology, severity=severity, peak=peak,
                horizon=horizon, n_riders=n_riders, input_fingerprint=digest, inputs=manifest,
                worlds=worlds, comparisons=comparisons, runtime_seconds=runtimes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("smoke", "development"), default="smoke")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    if output.exists():
        raise FileExistsError(f"不覆盖已有输出：{output}")
    hashes = source_hashes()
    started = time.perf_counter()
    cells = []
    pairs = (("radial", 0.7),) if args.suite == "smoke" else tuple(
        (topo, severity) for topo in ("rgg", "grid", "radial") for severity in (0.0, 0.7))
    for topo, severity in pairs:
        graph_seed = parent._derived(20261004, "r34-development-graph", topo).randrange(1 << 30)
        cell = run_cell(seed=20261004, graph_seed=graph_seed, topology=topo, severity=severity,
                        horizon=60.0 if args.suite == "smoke" else 240.0,
                        n_riders=2 if args.suite == "smoke" else 8)
        cells.append(cell)
        print(f"DEVELOPMENT {topo} rain={severity}: {len(cell['inputs']['orders'])} orders; "
              f"runtime={sum(cell['runtime_seconds'].values()):.3f}s", flush=True)
    if source_hashes() != hashes:
        raise AssertionError("运行期间源码变化，不归档为有效结果")
    report = dict(model_spec_id="r34-dynamic-development-0.1", status="DEVELOPMENT-NOT-FORMAL",
                  config=CONFIG, suite=args.suite, source_hashes=hashes,
                  environment=dict(python=sys.version, executable=sys.executable, platform=platform.platform()),
                  protocol=dict(known_prep=True, deterministic_incremental_budget=True,
                                probabilistic_risk_guarantee=False, rider_acceptance="all-accept",
                                same_demands=True, same_fixed_resources=True, waiting=False, cancellation=False,
                                information="past/current position and expected travel; actual task u not passed to selector",
                                actual_travel="fixed per-order pickup/delivery multiplier, reused after interruption",
                                common_deadlines="T0 arrival-time ordinary forecast + slack; frozen per world",
                                no_profit_or_welfare_claim=True),
                  runtime_seconds=time.perf_counter() - started, cells=cells)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, allow_nan=False, indent=2)
        handle.write("\n")
    print(f"DEVELOPMENT PASSED: {len(cells)} cells / {4 * len(cells)} worlds -> {output}")


if __name__ == "__main__":
    main()
