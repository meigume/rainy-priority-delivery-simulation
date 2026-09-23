"""R18B-ext 跨图稳健性：直接扫图 seed，检验 R18 三拓扑结论在多少张图上成立。

背景（协议塌缩继承）：R18 的 run_scenario 内部用
`_derived(seed, "roadnet").randrange(...)` 派生图 seed，而 `_derived`
的派生 key 未拼入 seed（R13-B 协议观察）→ 所有世界 seed 派生同一张图，
R18 的三拓扑结论（radial 压 B 风险、grid 最差、枢纽是稳定器）是
**每种拓扑单图实例**。

R18B-ext 做什么：不改变任何配送机制，直接扫图 seed——对每个
(topo, graph_seed) 用显式图生成并跑 R18 的完整机制链（同一 6 情景、
同一默认参数、订单级 CRN），汇总每种拓扑跨 24 张图的指标分布，
把 R18 结论升级为"跨图稳健"或"图敏感"。

- 图注入：`r18._G = r18.generate_street_network(topo, graph_seed)`，
  随后调用的 generate_orders / generate_riders / run_world / gdist
  全部经由模块级 _G（唯一路网访问点），与 R18 内部机制完全一致。
- 等价锚点：topo="rgg" 且 graph_seed=1047512493（R18 实际用图）
  必须逐订单等价于 R18 主运行（复现审查强制检查，3 seed × 6 情景）。
- 证据标签：跨图汇总全部 [O]；图 seed 列表 [S]（首项 = R18 实际图，
  其余连续声明 seed，不挑 seed）；结论只限合成路网域内各图实例。

运行：python r18b_ext.py --csv r18b_ext_results.csv > r18b_ext_results.json
依赖：标准库 only；import r18_street_network（同一目录）。
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import statistics
import sys
from pathlib import Path

# ---------------- 版本常量（[S]） ----------------
MODEL_SPEC_ID = "r18b-ext-cross-graph-robustness-1.0"
N_GRAPHS = 24  # [S] 每拓扑扫描图数（含 R18 实际图）
# [S] 声明的图 seed 列表：首项 = R18 实际路网图 seed（1047512493，
# 来自 R13 路网；r18 主运行经 _derived 塌缩实际使用该图），其余为
# 连续声明的合成 seed（与 R13-B GRAPH_SEEDS 同模式，不挑 seed）。
GRAPH_SEEDS = (1047512493,) + tuple(20260001 + i for i in range(N_GRAPHS - 1))
TOPO_MODES = ("rgg", "grid", "radial")

# 跨图汇总关注的 R18 核心指标（summary 顶层字段）
KEY_METRICS = (
    "b_eta0_risk_treat",   # B 风险（treatment，eta0 口径）
    "c_speedup_mean",      # C 净提速（分钟）
    "insertion_rate",      # C 插入率
    "platform_profit",     # 平台增量利润
    "b_risk_delta",        # B 风险增量（treatment - baseline）
    "c_unfulfilled_rate",  # C 未兑现率（提速 < delta）
    "sys_total_delta",     # 系统总时长增量
)


def _load_r18() -> object:
    """加载同目录 r18_street_network.py 模块（复用全部模拟内核）。"""
    spec = importlib.util.spec_from_file_location(
        "r18_street_network", "r18_street_network.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["r18_street_network"] = module
    spec.loader.exec_module(module)
    return module


def run_scenario_with_graph(r18, *, topo: str, graph_seed: int,
                            scenario, seed: int, **kw) -> dict:
    """图注入版 run_scenario：显式设置 _G 后复刻 R18 调用序列。

    与 r18.run_scenario 的唯一差异：图不是 `_derived(seed,...)` 派生，
    而是直接用 graph_seed 生成。其余（orders/riders/run_world/汇总）
    逐行一致；因所有模拟函数经模块级 _G 取路网，注入即生效。
    """
    r18._G = r18.generate_street_network(topo, graph_seed)
    sev = scenario.rain_severity
    lam_eff = scenario.lam * (1.0 + kw["demand_rain"] * sev)
    n_eff = max(1, round(kw["n_riders"] * (1.0 - kw["supply_rain"] * sev)))
    orders_b = r18.generate_orders(scenario, seed, lam=lam_eff,
                                   priority_fee=kw["priority_fee"],
                                   elasticity=kw["elasticity"])
    orders_t = r18.generate_orders(scenario, seed, lam=lam_eff,
                                   priority_fee=kw["priority_fee"],
                                   elasticity=kw["elasticity"])
    riders = r18.generate_riders(n_eff, seed)
    baseline, _ = r18.run_world(
        orders_b, riders, scenario, seed, insertion=False,
        slack=kw["slack"], delta=kw["delta"], alpha=kw["alpha"], m=kw["m"],
        detour_cap=kw["detour_cap"], eta_mode=kw["eta_mode"],
        prep_max=kw["prep_max"], nc_max=kw["nc_max"],
        wait_timeout=kw["wait_timeout"],
        pool_eligibility=kw["pool_eligibility"], patience=kw["patience"])
    riders_t = r18.generate_riders(n_eff, seed)
    treatment, riders_t = r18.run_world(
        orders_t, riders_t, scenario, seed, insertion=True,
        slack=kw["slack"], delta=kw["delta"], alpha=kw["alpha"], m=kw["m"],
        detour_cap=kw["detour_cap"], eta_mode=kw["eta_mode"],
        prep_max=kw["prep_max"], nc_max=kw["nc_max"],
        wait_timeout=kw["wait_timeout"],
        pool_eligibility=kw["pool_eligibility"], patience=kw["patience"])
    b_by_id = {o.order_id: o for o in baseline}
    rows = []
    for o in treatment:
        bo = b_by_id[o.order_id]
        rows.append({
            "order_id": o.order_id, "kind": o.kind, "arrival": o.arrival,
            "eta": o.eta, "eta0": o.eta0,
            "deferrals": o.deferrals, "defer_min": o.defer_min,
            "rider": o.rider, "assigned_at": o.assigned_at,
            "pickup_done": o.pickup_done, "delivered_at": o.delivered_at,
            "inserted": o.inserted, "reject_reason": o.reject_reason,
            "wait_insert": o.wait_insert, "timeout_at": o.timeout_at,
            "insert_attempts": o.insert_attempts,
            "min_risk_hat": o.min_risk_hat, "max_saving_pred": o.max_saving_pred,
            "entry_reason": o.entry_reason,
            "patience_at": o.patience_at, "cancelled": o.cancelled,
            "baseline_delivered": bo.delivered_at,
        })
    sb, st = r18._summary(baseline, kw["slack"]), r18._summary(treatment, kw["slack"])
    c_speedups = [rows[i]["baseline_delivered"] - rows[i]["delivered_at"]
                  for i, o in enumerate(treatment)
                  if o.kind == "C" and o.delivered_at < math.inf
                  and rows[i]["baseline_delivered"] < math.inf]
    inserted_orders = [o for o in treatment if o.kind == "C" and o.inserted]
    unfulfilled = sum(1 for o in inserted_orders
                      if b_by_id[o.order_id].delivered_at - o.delivered_at < kw["delta"]) \
        / len(inserted_orders) if inserted_orders else 0.0
    summary = {
        "scenario": scenario.name, "seed": seed,
        "topo": topo, "graph_seed": graph_seed,
        "slack": kw["slack"], "delta": kw["delta"], "alpha": kw["alpha"],
        "m": kw["m"], "detour_cap": kw["detour_cap"],
        "eta_mode": kw["eta_mode"], "prep_max": kw["prep_max"],
        "wait_timeout": kw["wait_timeout"],
        "pool_eligibility": kw["pool_eligibility"], "patience": kw["patience"],
        "lambda": scenario.lam, "lam_eff": lam_eff, "n_eff": n_eff,
        "demand_rain": kw["demand_rain"], "supply_rain": kw["supply_rain"],
        "nc_max": kw["nc_max"], "priority_fee": kw["priority_fee"],
        "graph_n_nodes": len(r18._G.nodes), "graph_n_edges": len(r18._G.edges),
        "graph_betweenness": r18._G.betweenness,
        "elasticity": kw["elasticity"],
        "baseline": sb, "treatment": st,
        "insertion_rate": st["n_inserted"] / st["n_c"] if st["n_c"] else 0.0,
        "refusal_rate": st["n_refused"] / st["n_c"] if st["n_c"] else 0.0,
        "b_eta0_risk_treat": st["b_eta0_risk"],
        "promise_deferral_mean": st["promise_deferral_mean"],
        "promise_defer_min_mean": st["promise_defer_min_mean"],
        "c_speedup_mean": sum(c_speedups) / len(c_speedups) if c_speedups else 0.0,
        "c_unfulfilled_rate": unfulfilled,
        "sys_total_delta": st["sys_total_mean"] - sb["sys_total_mean"],
        "b_risk_delta": st["b_risk"] - sb["b_risk"],
        "platform_profit": (
            kw["priority_fee"] * sum(1 for o in treatment if o.kind == "C" and o.inserted)
            - r18.DETOUR_FEE * sum(o.insert_detour_km for o in treatment
                                   if o.kind == "C" and o.inserted and o.insert_detour_km)
            - r18.B_COMP * sum(1 for o in treatment
                               if o.kind == "B" and o.delivered_at < 1e12
                               and o.delivered_at > o.eta + kw["slack"])
        ),
        "n_applied": sum(1 for o in treatment if o.kind == "C"),
        "rider": r18._rider_summary(riders_t),
    }
    return {"model_spec_id": MODEL_SPEC_ID, "scenario": scenario.name,
            "seed": seed, "orders": rows, "summary": summary}


def _default_kw(r18) -> dict:
    return dict(
        n_riders=r18.N_RIDERS, slack=r18.SLACK, delta=1.0, alpha=0.10,
        m=r18.M_DEFAULT, detour_cap=r18.A_DETOUR_CAP_DEFAULT,
        eta_mode="dynamic", prep_max=r18.PREP_MAX_DEFAULT,
        demand_rain=r18.DEMAND_RAIN_DEFAULT, supply_rain=r18.SUPPLY_RAIN_DEFAULT,
        nc_max=r18.NC_MAX_DEFAULT, priority_fee=r18.PRIORITY_FEE_DEFAULT,
        elasticity=r18.DEMAND_ELASTICITY_DEFAULT,
        wait_timeout=r18.WAIT_TIMEOUT_DEFAULT,
        pool_eligibility=r18.POOL_ELIGIBILITY_DEFAULT,
        patience=r18.PATIENCE_DEFAULT,
    )


def _mean(vals):
    return statistics.mean(vals) if vals else 0.0


def scan_graphs(r18, *, topo: str, graph_seeds: tuple, seed: int = 20260909,
                n_graphs: int = N_GRAPHS) -> dict:
    """扫描一个拓扑的 n_graphs 张图 × 6 情景，返回每图结果 + 跨图汇总。"""
    kw = _default_kw(r18)
    per_graph = []
    for graph_seed in graph_seeds[:n_graphs]:
        graph_runs = {}
        for scenario in r18.SCENARIOS:
            r = run_scenario_with_graph(r18, topo=topo, graph_seed=graph_seed,
                                        scenario=scenario, seed=seed, **kw)
            graph_runs[scenario.name] = {
                "insertion_rate": r["summary"]["insertion_rate"],
                "b_eta0_risk_treat": r["summary"]["b_eta0_risk_treat"],
                "c_speedup_mean": r["summary"]["c_speedup_mean"],
                "platform_profit": r["summary"]["platform_profit"],
                "b_risk_delta": r["summary"]["b_risk_delta"],
                "c_unfulfilled_rate": r["summary"]["c_unfulfilled_rate"],
                "sys_total_delta": r["summary"]["sys_total_delta"],
                "graph_n_nodes": r["summary"]["graph_n_nodes"],
                "graph_n_edges": r["summary"]["graph_n_edges"],
                "graph_betweenness": r["summary"]["graph_betweenness"],
            }
        per_graph.append({"graph_seed": graph_seed, "scenarios": graph_runs})

    # 跨图汇总：每情景 × 每指标 → 分布（min/p25/median/p75/max/mean/robust_sign）
    scenario_names = [s.name for s in r18.SCENARIOS]
    summary_by_scenario = {}
    for sc in scenario_names:
        sc_summary = {}
        for metric in KEY_METRICS:
            vals = [g["scenarios"][sc][metric] for g in per_graph]
            # robust_sign：指标符号跨图一致性（全部 > 0 / 全部 < 0 / 混合）
            pos = sum(1 for v in vals if v > 0)
            neg = sum(1 for v in vals if v < 0)
            if pos == len(vals):
                sign = "all_positive"
            elif neg == len(vals):
                sign = "all_negative"
            else:
                sign = "mixed"
            sc_summary[metric] = {
                "min": min(vals), "p25": _percentile(vals, 0.25),
                "median": _percentile(vals, 0.50),
                "p75": _percentile(vals, 0.75), "max": max(vals),
                "mean": _mean(vals), "n": len(vals),
                "n_positive": pos, "n_negative": neg, "sign": sign,
            }
        summary_by_scenario[sc] = sc_summary
    return {
        "topo": topo, "n_graphs": len(per_graph),
        "graph_seeds": list(graph_seeds[:n_graphs]),
        "per_graph": per_graph,
        "cross_graph_summary": summary_by_scenario,
    }


def _percentile(vals, p):
    s = sorted(vals)
    if not s:
        return 0.0
    k = (len(s) - 1) * p
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return s[int(k)]
    return s[f] * (c - k) + s[c] * (k - f)


def simulate_all(**kwargs) -> dict:
    r18 = _load_r18()
    topo_mode = kwargs.get("topo") or "all"
    n_graphs = int(kwargs.get("n_graphs", N_GRAPHS))
    seed = int(kwargs.get("seed", 20260909))
    topos = TOPO_MODES if topo_mode == "all" else (topo_mode,)
    results = [scan_graphs(r18, topo=t, graph_seeds=GRAPH_SEEDS,
                           seed=seed, n_graphs=n_graphs) for t in topos]
    return {
        "model_spec_id": MODEL_SPEC_ID,
        "metadata": {
            "model": "R18 完整机制链（继承 R23 全部参数：顾客耐心/进池资格/事件触发重估/拓扑等）；仅图 seed 显式化",
            "common_random_numbers": "订单级 CRN（同 R4/R18）",
            "graph_injection": "_G = generate_street_network(topo, graph_seed)；gdist 经模块级 _G 取路网",
            "equivalence_anchor": "topo=rgg & graph_seed=1047512493 == R18 主运行（复现审查强制检查）",
            "protocol_collapse": "R18 内 _derived(seed,'roadnet') 不拼 seed（R13-B 协议观察继承）；本版本显式扫图 seed 是其补测",
            "metrics": {
                "B": "delivered_at > ETA + SLACK（b_eta0_risk_treat）",
                "C": "speedup = baseline_delivered - treatment_delivered",
                "A": "km_total, min_busy, insert_extra_km/min (recorded burden)",
            },
            "n_graphs_per_topo": n_graphs,
            "graph_seed_list": list(GRAPH_SEEDS[:n_graphs]),
        },
        "results": results,
    }


def _self_check(r18=None) -> None:
    """自检：图注入生效 + 等价锚点 + 指标提取一致性。"""
    if r18 is None:
        r18 = _load_r18()
    # 1) 等价锚点：rgg + graph_seed=1047512493 必须等于 R18 主运行
    #    （R18 主运行经 _derived(20260909,'roadnet') 塌缩到该图）
    r18_main = r18.run_scenario(scenario=r18.SCENARIOS[2], seed=20260909, topo="rgg")
    r18b = run_scenario_with_graph(
        r18, topo="rgg", graph_seed=1047512493,
        scenario=r18.SCENARIOS[2], seed=20260909, **_default_kw(r18))
    for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                "platform_profit", "sys_total_delta"):
        va = r18_main["summary"][key]
        vb = r18b["summary"][key]
        assert abs(float(va) - float(vb)) < 1e-9, f"等价锚点破坏: {key} {va} vs {vb}"
    for ra, rb in zip(r18_main["orders"], r18b["orders"]):
        for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason", "inserted"):
            assert ra[key] == rb[key], \
                f"等价锚点行级不等价: {ra['order_id']} {key}"
    # 2) 图注入确实换图：不同 graph_seed 产生不同图
    g1 = r18.generate_street_network("rgg", GRAPH_SEEDS[0])
    g2 = r18.generate_street_network("rgg", GRAPH_SEEDS[1])
    # 图拓扑相同（同生成器）但随机撒点不同 → 坐标/边不同（孤立节点
    # 被 _build_network 移除，故连通节点数允许不同——属正常行为）
    coords1 = sorted((nd.x, nd.y) for nd in g1.nodes)
    coords2 = sorted((nd.x, nd.y) for nd in g2.nodes)
    assert coords1 != coords2, "不同 graph_seed 应生成不同图"
    assert len(g1.nodes) >= 10 and len(g2.nodes) >= 10, "图节点过少"
    # 3) 拓扑阶梯保持（单图抽查，与 R18 自检一致：grid < rgg < radial）
    def _gini_of(g):
        vals = sorted(g.betweenness)
        nn = len(vals)
        cum = sum((2 * (i + 1) - nn - 1) * v for i, v in enumerate(vals))
        mean = sum(vals) / nn
        return cum / (nn * nn * mean) if mean > 0 else 0.0
    gini_by_topo = {t: _gini_of(r18.generate_street_network(t, 1047512493))
                    for t in TOPO_MODES}
    assert gini_by_topo["grid"] < gini_by_topo["rgg"] < gini_by_topo["radial"], \
        f"拓扑异质性阶梯被破坏: {gini_by_topo}"
    # 4) 指标提取：summary 顶层字段齐全
    r = run_scenario_with_graph(r18, topo="rgg", graph_seed=GRAPH_SEEDS[0],
                                scenario=r18.SCENARIOS[0], seed=20260909,
                                **_default_kw(r18))
    for key in KEY_METRICS:
        assert key in r["summary"], f"指标缺失: {key}"
    print("self-check: ok (R18B-ext 图注入生效；rgg/1047512493 == R18 主运行；"
          "换图生效；拓扑阶梯保持；指标齐全)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topo", type=str, default="all",
                        choices=("all",) + TOPO_MODES)
    parser.add_argument("--n-graphs", type=int, default=N_GRAPHS)
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--csv", metavar="PATH")
    parser.add_argument("--json", metavar="PATH", default="r18b_ext_results.json")
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    output = simulate_all(topo=args.topo, n_graphs=args.n_graphs, seed=args.seed)
    if args.csv:
        _write_csv(args.csv, output["results"])
    # 结果 JSON 由本脚本写入文件（UTF-8），避免 shell 重定向编码问题
    out_json = args.json or "r18b_ext_results.json"
    Path(out_json).write_text(
        json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"results written to {out_json}")


def _write_csv(path: str, results: list) -> None:
    import csv
    from tempfile import NamedTemporaryFile
    output = Path(path)
    fieldnames = ["topo", "graph_seed", "scenario"] + list(KEY_METRICS) \
        + ["graph_n_nodes", "graph_n_edges"]
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=output.parent,
                            prefix=".r18b-ext-", suffix=".tmp",
                            delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for topo_result in results:
            for graph in topo_result["per_graph"]:
                for sc, vals in graph["scenarios"].items():
                    row = {"topo": topo_result["topo"],
                           "graph_seed": graph["graph_seed"], "scenario": sc}
                    for metric in KEY_METRICS:
                        row[metric] = vals[metric]
                    row["graph_n_nodes"] = vals["graph_n_nodes"]
                    row["graph_n_edges"] = vals["graph_n_edges"]
                    writer.writerow(row)
    temporary.replace(output)


if __name__ == "__main__":
    main()
