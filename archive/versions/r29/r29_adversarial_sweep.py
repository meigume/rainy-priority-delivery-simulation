"""R29 对抗扫描：挑战"动态 B 补偿改善利润但未翻盘"结论的边界。

主结论（[O]）：dynamic 补偿（=真实延误成本）改善平台利润（6 情景合计
-69.03 → -56.18，high_offpeak 少亏 64%）但未翻盘（仍 6 情景全亏）——
P8 弱版本成立、强版本未获支持。

对抗检验（全部 [O]，补偿参数 [S]）：
1. 补偿基准扫描（B_COMP ∈ {0, 5, 10, 20}，dynamic vs fixed）：改善是否
   随基准变化；B_COMP=0 时（无补偿）基线利润是多少——定位"少赚"缺口；
2. 3-seed 稳定性（high_offpeak + high_peak）：dynamic 的利润改善是否跨
   seed 稳健（还是单 seed 现象）；
3. 系统性不翻盘确认：全部参数组合下 dynamic 是否都未盈利（P8 强版本
   系统性不成立）；
4. 阈值交互：dynamic 补偿 + 不同负载阈值（1.0/1.5）的利润。

标准库 only；输出 JSON。
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import statistics
import sys
from pathlib import Path


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _common(b_comp=10.0):
    return dict(n_riders=8, m=30, detour_cap=1e18, eta_mode="dynamic",
                prep_max=0.0, demand_rain=0.0, supply_rain=0.0,
                nc_max=1, priority_fee=5.0, elasticity=1.0,
                wait_timeout=6.0, patience=4.0, topo="radial",
                peak_a=2.0, peak_sigma=30.0, supply_a=2.0, supply_sigma=30.0,
                supply_lag=0.0, temp_a=0.5, temp_window=30.0,
                split_rate=0.5, opp_cost=0.4)


def scan_comp_base(r29) -> list[dict]:
    """B_COMP 基准扫描（high_offpeak + high_peak，seed 20260909）。

    _b_comp_cost 读取 run_scenario 模块全局 B_COMP，故 monkeypatch r29.B_COMP
    后再调用 run_scenario（函数体内 B_COMP 解析为模块全局）。
    """
    rows = []
    for b_comp in (0.0, 5.0, 10.0, 20.0):
        r29.B_COMP = b_comp  # monkeypatch 模块常量（_b_comp_cost 经 run_scenario 读它）
        common = _common()
        row = {"b_comp": b_comp}
        for sc_idx, sc_name in ((2, "high_offpeak"), (5, "high_peak")):
            fx = r29.run_scenario(scenario=r29.SCENARIOS[sc_idx], seed=20260909,
                                  stop_eps=0.0, predictor_enabled=True,
                                  pred_min_load=1.0, load_lookahead=6.0,
                                  weight_mode="time", threshold_mode="fixed",
                                  b_comp_mode="fixed", **common)
            dy = r29.run_scenario(scenario=r29.SCENARIOS[sc_idx], seed=20260909,
                                  stop_eps=0.0, predictor_enabled=True,
                                  pred_min_load=1.0, load_lookahead=6.0,
                                  weight_mode="time", threshold_mode="fixed",
                                  b_comp_mode="dynamic", **common)
            s_fx, s_dy = fx["summary"], dy["summary"]
            row[sc_name] = {
                "profit_fixed": s_fx["platform_profit"],
                "profit_dynamic": s_dy["platform_profit"],
                "delta": s_dy["platform_profit"] - s_fx["platform_profit"],
            }
        rows.append(row)
    r29.B_COMP = 10.0  # 还原
    return rows


def scan_seeds(r29) -> dict:
    """3-seed 稳定性（high_offpeak + high_peak，dynamic 改善）。"""
    out = {}
    common = _common()
    for sc_idx, sc_name in ((2, "high_offpeak"), (5, "high_peak")):
        deltas = []
        for seed in (20260909, 20260910, 20260911):
            fx = r29.run_scenario(scenario=r29.SCENARIOS[sc_idx], seed=seed,
                                  stop_eps=0.0, predictor_enabled=True,
                                  pred_min_load=1.0, load_lookahead=6.0,
                                  weight_mode="time", threshold_mode="fixed",
                                  b_comp_mode="fixed", **common)
            dy = r29.run_scenario(scenario=r29.SCENARIOS[sc_idx], seed=seed,
                                  stop_eps=0.0, predictor_enabled=True,
                                  pred_min_load=1.0, load_lookahead=6.0,
                                  weight_mode="time", threshold_mode="fixed",
                                  b_comp_mode="dynamic", **common)
            deltas.append(dy["summary"]["platform_profit"] -
                          fx["summary"]["platform_profit"])
        out[sc_name] = {
            "deltas": deltas,
            "all_positive": all(d > 0 for d in deltas),
            "median_delta": statistics.median(deltas),
        }
    return out


def scan_all_scenarios_profit(r29) -> dict:
    """全部 6 情景 × 3 seed：dynamic 是否任何情景盈利。"""
    out = {}
    common = _common()
    any_profit = False
    for sc in r29.SCENARIOS:
        profits = []
        for seed in (20260909, 20260910, 20260911):
            dy = r29.run_scenario(scenario=sc, seed=seed, stop_eps=0.0,
                                  predictor_enabled=True, pred_min_load=1.0,
                                  load_lookahead=6.0, weight_mode="time",
                                  threshold_mode="fixed",
                                  b_comp_mode="dynamic", **common)
            p = dy["summary"]["platform_profit"]
            profits.append(p)
            if p > 0:
                any_profit = True
        out[sc.name] = {"profits_3seeds": profits,
                        "all_negative": all(p <= 0 for p in profits)}
    out["_summary"] = {"any_profit_any_scenario": any_profit}
    return out


def scan_threshold_interaction(r29) -> list[dict]:
    """dynamic 补偿 × 负载阈值（high_offpeak）。"""
    rows = []
    common = _common()
    for thr in (1.0, 1.5):
        fx = r29.run_scenario(scenario=r29.SCENARIOS[2], seed=20260909,
                              stop_eps=0.0, predictor_enabled=True,
                              pred_min_load=thr, load_lookahead=6.0,
                              weight_mode="time", threshold_mode="fixed",
                              b_comp_mode="fixed", **common)
        dy = r29.run_scenario(scenario=r29.SCENARIOS[2], seed=20260909,
                              stop_eps=0.0, predictor_enabled=True,
                              pred_min_load=thr, load_lookahead=6.0,
                              weight_mode="time", threshold_mode="fixed",
                              b_comp_mode="dynamic", **common)
        rows.append({
            "threshold": thr,
            "profit_fixed": fx["summary"]["platform_profit"],
            "profit_dynamic": dy["summary"]["platform_profit"],
            "delta": dy["summary"]["platform_profit"] -
                     fx["summary"]["platform_profit"],
        })
    return rows


def _self_check(r29=None) -> None:
    if r29 is None:
        r29 = _load("r29_dynamic_comp", "r29_dynamic_comp.py")
    # B_COMP=0 时 fixed 与 dynamic 应相同（无补偿可计）
    common = _common(0.0)
    fx = r29.run_scenario(scenario=r29.SCENARIOS[2], seed=20260909,
                          stop_eps=0.0, predictor_enabled=True,
                          pred_min_load=1.0, load_lookahead=6.0,
                          weight_mode="time", threshold_mode="fixed",
                          b_comp_mode="fixed", **common)
    dy = r29.run_scenario(scenario=r29.SCENARIOS[2], seed=20260909,
                          stop_eps=0.0, predictor_enabled=True,
                          pred_min_load=1.0, load_lookahead=6.0,
                          weight_mode="time", threshold_mode="fixed",
                          b_comp_mode="dynamic", **common)
    assert abs(fx["summary"]["platform_profit"] -
               dy["summary"]["platform_profit"]) < 1e-9, \
        "B_COMP=0 时 fixed/dynamic 利润应相同"
    print("self-check: ok (对抗逻辑自洽；B_COMP=0 时 fixed==dynamic)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true")
    parser.add_argument("--json", metavar="PATH",
                        default="r29_adversarial_results.json")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    r29 = _load("r29_dynamic_comp", "r29_dynamic_comp.py")
    out = {
        "model_spec_id": "r29-dynamic-comp-1.0 (adversarial)",
        "comp_base_scan": scan_comp_base(r29),
        "seed_stability": scan_seeds(r29),
        "all_scenarios_profit": scan_all_scenarios_profit(r29),
        "threshold_interaction": scan_threshold_interaction(r29),
    }
    Path(args.json).write_text(json.dumps(out, ensure_ascii=False, indent=2),
                               encoding="utf-8")
    print(f"adversarial results written to {args.json}")
    print("\n== B_COMP 基准扫描（dynamic 改善 vs fixed）==")
    for row in out["comp_base_scan"]:
        ho, hp = row["high_offpeak"], row["high_peak"]
        print(f"  B_COMP={row['b_comp']:>4}: HO Δ={ho['delta']:+7.2f} "
              f"({ho['profit_fixed']:+.2f}→{ho['profit_dynamic']:+.2f}) | "
              f"HP Δ={hp['delta']:+7.2f} ({hp['profit_fixed']:+.2f}→{hp['profit_dynamic']:+.2f})")
    print("\n== 3-seed 稳定性（dynamic 改善）==")
    for sc, d in out["seed_stability"].items():
        print(f"  {sc}: deltas={[round(x,2) for x in d['deltas']]} "
              f"全正={d['all_positive']} median={d['median_delta']:+.2f}")
    print("\n== 全部情景 × 3 seed：dynamic 是否盈利 ==")
    as_ = out["all_scenarios_profit"]
    for sc, d in as_.items():
        if sc != "_summary":
            print(f"  {sc:14s} 3seed 利润 {[round(x,2) for x in d['profits_3seeds']]} "
                  f"全负={d['all_negative']}")
    print(f"  任何情景盈利: {as_['_summary']['any_profit_any_scenario']}"
          f"（False=系统性不翻盘）")
    print("\n== 阈值交互（high_offpeak）==")
    for row in out["threshold_interaction"]:
        print(f"  θ={row['threshold']}: Δ={row['delta']:+7.2f} "
              f"({row['profit_fixed']:+.2f}→{row['profit_dynamic']:+.2f})")


if __name__ == "__main__":
    main()
