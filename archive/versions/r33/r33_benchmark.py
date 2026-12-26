"""R33：固定资源、共同需求与共同承诺的普通/立即优先/等待优先比较。"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import statistics
import sys
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile

import r33_engine as engine
from r33_accounting import evaluate_world

POLICIES = ("ordinary", "priority_immediate", "priority_wait")
PENALTIES = (30.0, 60.0, 120.0, 240.0)
CONFIG = dict(horizon=240.0, n_riders=8, fee=5.0, split_rate=0.5,
              distance_rate=3.0, time_rate=0.4, compensation_rate=10.0,
              slack=10.0, prep_max=5.0, patience=4.0, wait_timeout=6.0,
              delta=1.0, alpha=0.10, m=100, peak_a=2.0)


def _mean(values):
    return statistics.mean(values) if values else None


def _hash(value):
    data = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _finite(value):
    return value if math.isfinite(value) else None


def source_hash(path):
    # 文本读取统一 LF，使 Windows 与 Linux CI 的版本身份一致。
    return hashlib.sha256(Path(path).read_text(encoding="utf-8").encode("utf-8")).hexdigest()


def input_record(orders, riders, graph):
    """指纹覆盖原始需求、备餐/旅行/WTP抽样、初始运力和整个路网。"""
    return {
        "orders": [dict(order_id=o.order_id, kind=o.kind, arrival=o.arrival,
                        merchant_node=o.merchant_node, customer_node=o.customer_node,
                        u_pickup=o.u_pickup, u_deliver=o.u_deliver, u_extra=o.u_extra,
                        prep_draw=o.prep_time, wtp=o.wtp) for o in orders],
        "riders": [dict(rider_id=r.rider_id, node=r.pos_node) for r in riders],
        "graph": dict(nodes=[(p.x, p.y) for p in graph.nodes], edges=graph.edges),
    }


def export_world(orders, riders, common_deadlines, scenario, cfg):
    rows = []
    for o in orders:
        direct = engine.gdist(o.merchant_node, o.customer_node) / engine.V0
        direct *= engine._mult(scenario.rain_severity, o.u_deliver)
        rows.append(dict(
            order_id=o.order_id, kind=o.kind, arrival=o.arrival,
            merchant_node=o.merchant_node, customer_node=o.customer_node,
            delivered_at=_finite(o.delivered_at), assigned_at=_finite(o.assigned_at),
            cancelled=o.cancelled, inserted=o.inserted, rider=o.rider,
            final_status=("delivered" if math.isfinite(o.delivered_at) else
                          "cancelled" if o.cancelled else "unfinished"),
            common_deadline=common_deadlines[o.order_id],
            own_eta0=_finite(o.eta0), direct_service_min=o.prep_time + direct,
            wait_min=o.wait_min, insert_gross_km=o.insert_detour_km or 0.0,
            insert_gross_min=o.insert_detour_min or 0.0,
            insert_target_order_id=o.insert_b_order_id,
            insert_margin=o.insert_margin, reject_reason=o.reject_reason,
            priority_attempted=o.insert_attempts > 0, wait_insert=o.wait_insert,
            cancellation_at=_finite(o.patience_at) if o.cancelled else None,
            legs=o.legs,
        ))
    wait_by_rider = {r.rider_id: 0.0 for r in riders}
    for o in orders:
        if o.rider >= 0:
            wait_by_rider[o.rider] += o.wait_min
    rider_rows = [dict(rider_id=r.rider_id, travel_km=r.km_total,
                       travel_min=r.min_busy, wait_min=wait_by_rider[r.rider_id])
                  for r in riders]
    metrics = evaluate_world(
        rows, rider_rows, horizon=cfg["horizon"], fee=cfg["fee"],
        split_rate=cfg["split_rate"], distance_rate=cfg["distance_rate"],
        time_rate=cfg["time_rate"], compensation_rate=cfg["compensation_rate"],
        slack=cfg["slack"], penalties=PENALTIES)
    metrics["capacity"] = dict(
        scheduled_online_min=cfg["n_riders"] * cfg["horizon"],
        drain_travel_min=sum(max(0.0, lg["start"] + lg["duration"]
                                 - max(cfg["horizon"], lg["start"]))
                             for o in orders for lg in o.legs),
        drain_wait_min=sum(max(0.0, o.pickup_done
                              - max(cfg["horizon"], o.pickup_done - o.wait_min))
                           for o in orders if math.isfinite(o.pickup_done)),
        last_delivery_at=max((o.delivered_at for o in orders
                              if math.isfinite(o.delivered_at)), default=None),
    )
    candidates = [o for o in orders if o.kind == "C"]
    metrics["priority_service"] = dict(
        n_requests=len(candidates), n_attempted=sum(o.insert_attempts > 0 for o in candidates),
        n_inserted=sum(o.inserted for o in candidates),
        n_not_inserted_but_delivered=sum(not o.inserted and math.isfinite(o.delivered_at) for o in candidates),
        n_cancelled=sum(o.cancelled for o in candidates),
        n_unfinished=sum(not o.cancelled and not math.isfinite(o.delivered_at) for o in candidates),
        rider_refusal_events=sum(r.n_refusals for r in riders),
        final_insertion_reason_counts=dict(Counter(o.reject_reason for o in candidates
                                                  if o.reject_reason is not None)),
        n_platform_order_rejected=0,
        note="拒绝一次插入不等于订单失败；平台终态拒单未建模，0不是现实平台观测。")
    # 骑手资源必须能逐段重算，包括被中断的已行驶部分。
    for field, leg_field in (("travel_km", "km"), ("travel_min", "duration")):
        logged = sum(lg[leg_field] for row in rows for lg in row["legs"])
        observed = sum(r[field] for r in rider_rows)
        if not math.isclose(logged, observed, abs_tol=1e-8):
            raise AssertionError(f"资源账不平: {field} {logged} != {observed}")
    return dict(orders=rows, riders=rider_rows, metrics=metrics)


def paired_comparison(baseline, treatment):
    """完成者配对提速与全到达损失分开；输出每个失败惩罚的翻转阈值。"""
    bmap = {o["order_id"]: o for o in baseline["orders"]}
    tmap = {o["order_id"]: o for o in treatment["orders"]}
    if bmap.keys() != tmap.keys():
        raise AssertionError("比较对象不一致")
    pairs = {}
    for kind in ("ALL", "B", "C"):
        ids = [i for i, b in bmap.items() if kind == "ALL" or b["kind"] == kind]
        shared = [i for i in ids if bmap[i]["delivered_at"] is not None
                  and tmap[i]["delivered_at"] is not None]
        delays = [tmap[i]["delivered_at"] - bmap[i]["delivered_at"] for i in shared]
        bsum = sum(bmap[i]["delivered_at"] - bmap[i]["arrival"] for i in ids
                   if bmap[i]["delivered_at"] is not None)
        tsum = sum(tmap[i]["delivered_at"] - tmap[i]["arrival"] for i in ids
                   if tmap[i]["delivered_at"] is not None)
        bfail = sum(bmap[i]["delivered_at"] is None for i in ids)
        tfail = sum(tmap[i]["delivered_at"] is None for i in ids)
        failure_delta = tfail - bfail
        pairs[kind] = dict(
            n_arrived=len(ids), n_shared_completed=len(shared),
            shared_completion_mean_delay_min=_mean(delays),
            shared_completion_mean_speedup_min=_mean([-v for v in delays]),
            n_completed_only_baseline=sum(bmap[i]["delivered_at"] is not None
                                         and tmap[i]["delivered_at"] is None for i in ids),
            n_completed_only_treatment=sum(bmap[i]["delivered_at"] is None
                                          and tmap[i]["delivered_at"] is not None for i in ids),
            n_failed_delta=failure_delta,
            delivered_elapsed_sum_delta=tsum - bsum,
            failure_penalty_break_even_min=(-(tsum - bsum) / failure_delta
                                            if failure_delta else None),
            failure_adjusted_loss_delta_by_penalty={
                str(p): ((tsum - bsum + p * failure_delta) / len(ids) if ids else None)
                for p in PENALTIES},
        )
    bm, tm = baseline["metrics"], treatment["metrics"]
    result = dict(cohorts=pairs,
                  resources_delta={k: tm["resources"][k] - bm["resources"][k]
                                   for k in ("travel_km", "travel_min", "wait_min", "active_min")},
                  platform_partial_balance_delta=(tm["cash"]["platform_partial_balance"]
                                                  - bm["cash"]["platform_partial_balance"]),
                  compensation_delta=tm["cash"]["compensation"] - bm["cash"]["compensation"],
                  rider_topup_delta=tm["cash"]["rider_topup"] - bm["cash"]["rider_topup"],
                  operating_cost_proxy_delta=(tm["cost_proxy"]["operating_cost_proxy"]
                                              - bm["cost_proxy"]["operating_cost_proxy"]))
    # 仅作为已声明限制下的逐世界诊断，绝不赋予全福利/真实平台结论。
    result["screen"] = dict(
        no_additional_failure=pairs["ALL"]["n_failed_delta"] <= 0,
        no_positive_mean_B_delay=(pairs["B"]["shared_completion_mean_delay_min"] is not None
                                  and pairs["B"]["shared_completion_mean_delay_min"] <= 1e-9),
        B_common_deadline_failures_nonincreasing=(tm["cohorts"]["B"]["n_common_deadline_violations"]
                                                 <= bm["cohorts"]["B"]["n_common_deadline_violations"]),
        C_shared_speedup_positive=(pairs["C"]["shared_completion_mean_speedup_min"] is not None
                                   and pairs["C"]["shared_completion_mean_speedup_min"] > 0),
        active_resource_nonincreasing=result["resources_delta"]["active_min"] <= 1e-9,
        platform_partial_balance_nonnegative=result["platform_partial_balance_delta"] >= -1e-9,
    )
    return result


def run_cell(seed, topo, peak, severity, cfg=None):
    cfg = dict(CONFIG if cfg is None else cfg)
    scenario = engine.Scenario(f"rain_{severity:g}", severity, peak)
    engine._G = engine.generate_street_network(topo, engine._derived(seed, "roadnet").randrange(1 << 30))
    template = engine.generate_orders(
        scenario, seed, horizon=cfg["horizon"], priority_fee=cfg["fee"],
        peak_a=cfg["peak_a"], demand_mode="wtp")
    initial_riders = engine.generate_riders(cfg["n_riders"], seed)
    inputs = input_record(template, initial_riders, engine._G)
    common_deadlines = {}
    worlds = {}
    for policy in POLICIES:
        orders = copy.deepcopy(template)
        if policy != "ordinary":
            for o in orders:
                o.reference_eta = common_deadlines[o.order_id] - cfg["slack"]
        insertion = policy != "ordinary"
        orders, riders = engine.run_world(
            orders, initial_riders, scenario, seed, insertion=insertion,
            slack=cfg["slack"], delta=cfg["delta"], alpha=cfg["alpha"], m=cfg["m"],
            detour_cap=20.0, eta_mode="frozen", prep_max=cfg["prep_max"],
            nc_max=1, wait_timeout=cfg["wait_timeout"] if policy == "priority_wait" else 0.0,
            patience=cfg["patience"], supply_a=0.0, temp_a=0.0,
            priority_fee=cfg["fee"], split_rate=cfg["split_rate"], opp_cost=cfg["time_rate"],
            stop_eps=math.inf, predictor_enabled=False, load_lookahead=0.0,
            margin_gate=False, b_comp_mode="dynamic")
        if policy == "ordinary":
            common_deadlines = {o.order_id: o.eta0 + cfg["slack"] for o in orders}
        worlds[policy] = export_world(orders, riders, common_deadlines, scenario, cfg)
        worlds[policy]["input_fingerprint"] = _hash(inputs)
    comparisons = {p: paired_comparison(worlds["ordinary"], worlds[p]) for p in POLICIES[1:]}
    comparisons["wait_vs_immediate"] = paired_comparison(worlds["priority_immediate"], worlds["priority_wait"])
    return dict(seed=seed, topo=topo, peak=peak, rain_severity=severity,
                input_fingerprint=_hash(inputs), inputs=inputs,
                worlds=worlds, comparisons=comparisons)


def aggregate(cells):
    groups = []
    for severity in sorted({c["rain_severity"] for c in cells}):
        for policy in POLICIES[1:]:
            selected = [c for c in cells if c["rain_severity"] == severity]
            comps = [c["comparisons"][policy] for c in selected]
            groups.append(dict(
                rain_severity=severity, policy=policy, n_worlds=len(selected),
                n_arrived=sum(c["worlds"]["ordinary"]["metrics"]["cohorts"]["ALL"]["n_arrived"] for c in selected),
                n_cancelled=sum(c["worlds"][policy]["metrics"]["cohorts"]["ALL"]["n_cancelled"] for c in selected),
                n_inserted=sum(o["inserted"] for c in selected for o in c["worlds"][policy]["orders"]),
                mean_world_active_min_delta=_mean([c["resources_delta"]["active_min"] for c in comps]),
                mean_world_platform_partial_balance_delta=_mean([c["platform_partial_balance_delta"] for c in comps]),
                failure_adjusted_loss_mean_world_delta_by_penalty={
                    str(p): _mean([c["cohorts"]["ALL"]["failure_adjusted_loss_delta_by_penalty"][str(p)]
                                   for c in comps if c["cohorts"]["ALL"]["n_arrived"]]) for p in PENALTIES},
                screen_all_pass_n=sum(all(c["screen"].values()) for c in comps),
            ))
    # 每个 seed/topo/peak 在雨天与无雨下订单及资源相同；这里只隔离天气旅行冲击。
    dry = {(c["seed"], c["topo"], c["peak"]): c for c in cells if c["rain_severity"] == 0}
    interactions = []
    for severity in sorted({c["rain_severity"] for c in cells if c["rain_severity"] > 0}):
        rainy = [c for c in cells if c["rain_severity"] == severity]
        for policy in POLICIES[1:]:
            deltas = []
            for c in rainy:
                d = dry[(c["seed"], c["topo"], c["peak"])]
                if c["input_fingerprint"] != d["input_fingerprint"]:
                    raise AssertionError("雨/无雨外生需求或资源不一致")
                v = c["comparisons"][policy]["cohorts"]["ALL"]["failure_adjusted_loss_delta_by_penalty"]
                dv = d["comparisons"][policy]["cohorts"]["ALL"]["failure_adjusted_loss_delta_by_penalty"]
                deltas.append({str(p): v[str(p)] - dv[str(p)] for p in PENALTIES})
            interactions.append(dict(rain_severity=severity, policy=policy, n_pairs=len(deltas),
                                     mean_interaction_by_penalty={str(p): _mean([d[str(p)] for d in deltas]) for p in PENALTIES}))
    return dict(groups=groups, weather_interactions=interactions,
                averaging="世界等权；逐订单与各世界分母保存在原始输出，未声称统计显著")


def write_json(path, data):
    path = Path(path)
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                            prefix=".priority-sim-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        json.dump(data, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("r33_results.json"))
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        c = run_cell(20261004, "radial", True, 0.7)
        assert len(c["worlds"]) == 3
        assert len({w["input_fingerprint"] for w in c["worlds"].values()}) == 1
        assert engine._derived(1, "wtp", 0).random() != engine._derived(2, "wtp", 0).random()
        print("R33 SELF-CHECK PASSED")
        return
    cells = []
    for seed in (20261004, 20261005, 20261006):
        for topo in engine.TOPO_MODES:
            for peak in (False, True):
                for severity in (0.0, 0.35, 0.70):
                    cells.append(run_cell(seed, topo, peak, severity))
        print(f"completed seed {seed}: {len(cells)} cells", flush=True)
    source_files = ("r33_engine.py", "r33_accounting.py", "r33_benchmark.py")
    manifest = {f: source_hash(Path(__file__).with_name(f)) for f in source_files}
    data = dict(model_spec_id="r33-baselines-accounting-1.0", status="REVISE-UNDETERMINED",
                config=CONFIG, failure_penalties_min=PENALTIES,
                source_hashes=manifest, source_hash_protocol="SHA-256 of UTF-8 text with LF newlines",
                parameter_manifest_hash=_hash(dict(config=CONFIG, penalties=PENALTIES,
                                                    seeds=[20261004, 20261005, 20261006],
                                                    policies=POLICIES, topologies=engine.TOPO_MODES,
                                                    peaks=[False, True], rain_severities=[0, .35, .70])),
                frozen_parent_sha256=source_hash(Path(__file__).parents[1].joinpath("r32/r32_wtp_demand.py")),
                environment=dict(python=sys.version, dependencies="standard-library only"),
                protocol=dict(seeds=[20261004, 20261005, 20261006],
                              capacity="8 fixed riders; no surge; 240 min demand horizon + drain",
                              common_random_numbers="same graph, arrivals, WTP, prep and order travel draws across policies and rain",
                              cancellation="only unassigned priority pool patience; not universal demand cancellation",
                              payment="charge only inserted and completed C; all other requests refunded [S]",
                              platform_balance="priority-contract partial incremental balance; excludes base service revenue/cost",
                              gate="off in main experiment to separate technical dispatch effects from profitability selection"),
                aggregate=aggregate(cells), cells=cells)
    write_json(args.output, data)
    print(f"Wrote {args.output}: {len(cells)} cells / {len(cells) * len(POLICIES)} worlds")


if __name__ == "__main__":
    main()
