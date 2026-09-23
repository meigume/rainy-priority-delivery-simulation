"""R18B-ext 对抗扫描：挑战跨图稳健结论的边界。

主结论（[O]）：radial 压 B 风险（23/24 图 < rgg，24/24 < grid）、
grid 最差（19/24 图最高）、平台利润全负、枢纽是稳定器。

对抗检验（全部 [O]，图 seed [S]）：
1. 子样本稳健性：只用前 8 / 前 16 张图重算稳健率——结论是否随
   样本量稳定（防"24 图里的少数图撑起结论"）；
2. 口径变体：B 风险改按 eta（承诺口径，非 eta0）重算稳健率——
   结论是否依赖单一风险口径；
3. 逐图配对分布：radial 领先 rgg 的幅度分布（中位差、最差图）——
   "领先"是否普遍还是少数图拉高；
4. 反例图定位：唯一一张 radial >= rgg 的图（若存在）的图 seed 与
   其特征（节点数/边数），确认反例图没有系统特征；
5. medium_peak 稳健率（次级关键情景）：radial 优势是否只在
   high_peak 成立。

标准库 only；输出 JSON/CSV。
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import statistics
import sys
from pathlib import Path


def _load_r18():
    spec = importlib.util.spec_from_file_location(
        "r18_street_network", "r18_street_network.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["r18_street_network"] = module
    spec.loader.exec_module(module)
    return module


def _load_ext():
    spec = importlib.util.spec_from_file_location(
        "r18b_ext", "r18b_ext.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["r18b_ext"] = module
    spec.loader.exec_module(module)
    return module


def _load_main_results() -> dict:
    d = json.loads(Path("r18b_ext_results.json").read_text(encoding="utf-8"))
    return d["results"]


def _by_topo_graph(results, metric, scenario="high_peak"):
    """{topo: {graph_seed: metric}}"""
    return {r["topo"]: {g["graph_seed"]: g["scenarios"][scenario][metric]
                        for g in r["per_graph"]} for r in results}


def check_subsample_robustness(results) -> list[dict]:
    """子样本稳健性：前 8 / 前 16 图重算稳健率。"""
    rows = []
    by_topo = _by_topo_graph(results, "b_eta0_risk_treat")
    for n in (8, 16, 24):
        seeds = [g["graph_seed"] for g in results[0]["per_graph"]][:n]
        rad_lt_rgg = sum(1 for s in seeds
                         if by_topo["radial"][s] < by_topo["rgg"][s])
        rad_lt_grid = sum(1 for s in seeds
                          if by_topo["radial"][s] < by_topo["grid"][s])
        grid_worst = sum(1 for s in seeds
                         if by_topo["grid"][s] >= by_topo["rgg"][s]
                         and by_topo["grid"][s] >= by_topo["radial"][s])
        rows.append({
            "n_graphs": n,
            "radial_lt_rgg": rad_lt_rgg, "radial_lt_rgg_rate": rad_lt_rgg / n,
            "radial_lt_grid": rad_lt_grid, "radial_lt_grid_rate": rad_lt_grid / n,
            "grid_worst": grid_worst, "grid_worst_rate": grid_worst / n,
        })
    return rows


def check_metric_variant(results, r18, ext, scenario="high_peak",
                         n_graphs: int = 12) -> dict:
    """口径变体：用 eta（承诺口径）而非 eta0 重算 B 风险稳健率。

    独立重跑 n_graphs 张图（每拓扑），从 orders 行级重算
    b_risk_eta_treat（delivered_at > eta + slack），看结论是否
    依赖 b_eta0_risk 单一口径。
    """
    kw = ext._default_kw(r18)
    by_topo = {}
    for topo in ext.TOPO_MODES:
        by_topo[topo] = {}
        for graph_seed in ext.GRAPH_SEEDS[:n_graphs]:
            r = ext.run_scenario_with_graph(
                r18, topo=topo, graph_seed=graph_seed,
                scenario=r18.SCENARIOS[5] if scenario == "high_peak"
                else r18.SCENARIOS[3],
                seed=20260909, **kw)
            # 行级重算 eta 口径 B 风险
            b_rows = [o for o in r["orders"] if o["kind"] == "B"
                      and o["delivered_at"] < 1e12]
            risk = (sum(1 for o in b_rows if o["delivered_at"] > o["eta"] + kw["slack"])
                    / len(b_rows)) if b_rows else 0.0
            by_topo[topo][graph_seed] = risk
    seeds = list(by_topo["rgg"])
    rad_lt_rgg = sum(1 for s in seeds
                     if by_topo["radial"][s] < by_topo["rgg"][s])
    rad_lt_grid = sum(1 for s in seeds
                      if by_topo["radial"][s] < by_topo["grid"][s])
    return {
        "scenario": scenario, "metric": "b_risk_eta_treat (行级重算)",
        "n_graphs": len(seeds),
        "radial_lt_rgg": rad_lt_rgg, "radial_lt_rgg_rate": rad_lt_rgg / len(seeds),
        "radial_lt_grid": rad_lt_grid, "radial_lt_grid_rate": rad_lt_grid / len(seeds),
        "per_topo_median": {t: statistics.median(by_topo[t].values())
                            for t in by_topo},
    }


def check_pairwise_margin(results) -> dict:
    """逐图配对领先幅度：radial vs rgg 的 B 风险差分布。"""
    by_topo = _by_topo_graph(results, "b_eta0_risk_treat")
    seeds = sorted(by_topo["rgg"])
    margins = [by_topo["rgg"][s] - by_topo["radial"][s] for s in seeds]
    margins_sorted = sorted(margins)
    return {
        "n_pairs": len(margins),
        "margin_median": margins_sorted[len(margins) // 2],
        "margin_min": margins_sorted[0],
        "margin_p25": margins_sorted[int(len(margins) * 0.25)],
        "margin_p75": margins_sorted[int(len(margins) * 0.75)],
        "margin_max": margins_sorted[-1],
        "n_positive_margin": sum(1 for m in margins if m > 0),
    }


def check_counterexample(results) -> dict:
    """反例图定位：radial >= rgg 的图（若有）。"""
    by_topo = _by_topo_graph(results, "b_eta0_risk_treat")
    seeds = sorted(by_topo["rgg"])
    counter = [s for s in seeds if by_topo["radial"][s] >= by_topo["rgg"][s]]
    out = {"counterexamples": counter}
    if counter:
        for s in counter:
            g_rgg = next(g for g in results[0]["per_graph"]
                         if g["graph_seed"] == s)
            g_rad = next(g for g in results[2]["per_graph"]
                         if g["graph_seed"] == s)
            out[f"graph_{s}"] = {
                "rgg_nodes": g_rgg["scenarios"]["high_peak"]["graph_n_nodes"],
                "rgg_edges": g_rgg["scenarios"]["high_peak"]["graph_n_edges"],
                "radial_nodes": g_rad["scenarios"]["high_peak"]["graph_n_nodes"],
                "radial_edges": g_rad["scenarios"]["high_peak"]["graph_n_edges"],
                "rgg_risk": by_topo["rgg"][s], "radial_risk": by_topo["radial"][s],
            }
    return out


def check_medium_peak(results) -> dict:
    """medium_peak 稳健率（次级关键情景）。"""
    by_topo = _by_topo_graph(results, "b_eta0_risk_treat", scenario="medium_peak")
    seeds = sorted(by_topo["rgg"])
    rad_lt_rgg = sum(1 for s in seeds
                     if by_topo["radial"][s] < by_topo["rgg"][s])
    rad_lt_grid = sum(1 for s in seeds
                      if by_topo["radial"][s] < by_topo["grid"][s])
    return {
        "scenario": "medium_peak",
        "n_pairs": len(seeds),
        "radial_lt_rgg": rad_lt_rgg, "radial_lt_rgg_rate": rad_lt_rgg / len(seeds),
        "radial_lt_grid": rad_lt_grid, "radial_lt_grid_rate": rad_lt_grid / len(seeds),
        "per_topo_median": {t: statistics.median(by_topo[t].values())
                            for t in by_topo},
    }


def _self_check(r18=None, ext=None) -> None:
    if r18 is None:
        r18 = _load_r18()
    if ext is None:
        ext = _load_ext()
    # 对抗复用主结果：等价锚点已由复现审查覆盖；这里只验证对抗逻辑自洽
    results = _load_main_results()
    sub = check_subsample_robustness(results)
    assert len(sub) == 3 and all(0 <= r["radial_lt_rgg_rate"] <= 1 for r in sub)
    margin = check_pairwise_margin(results)
    assert margin["n_pairs"] == 24
    med = check_medium_peak(results)
    assert med["n_pairs"] == 24
    print("self-check: ok (对抗子检验逻辑自洽)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-graphs", type=int, default=12,
                        help="口径变体独立重跑的图数（默认 12，省时）")
    parser.add_argument("--self-check", action="store_true")
    parser.add_argument("--json", metavar="PATH", default="r18b_ext_adversarial_results.json")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    r18 = _load_r18()
    ext = _load_ext()
    results = _load_main_results()
    out = {
        "model_spec_id": "r18b-ext-cross-graph-robustness-1.0 (adversarial)",
        "subsample_robustness": check_subsample_robustness(results),
        "pairwise_margin": check_pairwise_margin(results),
        "counterexamples": check_counterexample(results),
        "medium_peak": check_medium_peak(results),
        "metric_variant_eta": check_metric_variant(
            results, r18, ext, n_graphs=args.n_graphs),
    }
    Path(args.json).write_text(json.dumps(out, ensure_ascii=False, indent=2),
                               encoding="utf-8")
    print(f"adversarial results written to {args.json}")
    # 简要输出
    print("\n== 子样本稳健性 ==")
    for r in out["subsample_robustness"]:
        print(f"  n={r['n_graphs']}: radial<rgg {r['radial_lt_rgg_rate']:.0%}, "
              f"radial<grid {r['radial_lt_grid_rate']:.0%}, "
              f"grid最高 {r['grid_worst_rate']:.0%}")
    print("\n== 逐图领先幅度 (radial 相对 rgg 的 B 风险差) ==")
    m = out["pairwise_margin"]
    print(f"  median={m['margin_median']:.3f} p25={m['margin_p25']:.3f} "
          f"p75={m['margin_p75']:.3f} min={m['margin_min']:.3f} "
          f"max={m['margin_max']:.3f} 正向 {m['n_positive_margin']}/24")
    print("\n== 反例图 ==")
    c = out["counterexamples"]
    if c["counterexamples"]:
        for s in c["counterexamples"]:
            info = c[f"graph_{s}"]
            print(f"  graph_seed={s}: rgg_risk={info['rgg_risk']:.3f} "
                  f"radial_risk={info['radial_risk']:.3f}")
    else:
        print("  无（radial 在全部 24 图 < rgg）" if False else
              f"  {len(c['counterexamples'])} 张反例图")
    print("\n== medium_peak 稳健率 ==")
    mp = out["medium_peak"]
    print(f"  radial<rgg {mp['radial_lt_rgg']}/{mp['n_pairs']} "
          f"({mp['radial_lt_rgg_rate']:.0%}), radial<grid "
          f"{mp['radial_lt_grid']}/{mp['n_pairs']} ({mp['radial_lt_grid_rate']:.0%})")
    print("\n== eta 口径变体（独立重跑，行级重算 B 风险） ==")
    ev = out["metric_variant_eta"]
    print(f"  radial<rgg {ev['radial_lt_rgg']}/{ev['n_graphs']} "
          f"({ev['radial_lt_rgg_rate']:.0%}), radial<grid "
          f"{ev['radial_lt_grid']}/{ev['n_graphs']} ({ev['radial_lt_grid_rate']:.0%})")


if __name__ == "__main__":
    main()
