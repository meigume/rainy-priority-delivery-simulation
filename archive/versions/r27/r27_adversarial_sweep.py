"""R27 对抗扫描：挑战剩余时间加权负载结论的边界。

主结论（[O]）：time 加权负载在 medium_peak/low_offpeak 改善（提速
+0.95/+0.77、B 风险 -1.2pp），在 high_offpeak/low_peak 变差（提速
-2.23/-0.95）——负载度量是情景依赖的权衡，无免费午餐。

对抗检验（全部 [O]，权重模式/阈值/前瞻 [S]）：
1. 全情景差异面（time - count）：确认没有隐藏恶化，量化收益/代价；
2. 3-seed 稳定性（medium_peak + high_offpeak）：time 的改善与代价
   是否跨 seed 稳健（对比 R24 已知提速 seed 敏感）；
3. 阈值敏感性（medium_peak，time vs count）：改善是否依赖阈值取点；
4. 前瞻交互（time + lookahead 组合）：time 与需求前瞻是否叠加或抵消。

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


def _common():
    return dict(n_riders=8, m=30, detour_cap=1e18, eta_mode="dynamic",
                prep_max=0.0, demand_rain=0.0, supply_rain=0.0,
                nc_max=1, priority_fee=5.0, elasticity=1.0,
                wait_timeout=6.0, patience=4.0, topo="radial",
                peak_a=2.0, peak_sigma=30.0, supply_a=2.0, supply_sigma=30.0,
                supply_lag=0.0, temp_a=0.5, temp_window=30.0,
                split_rate=0.5, opp_cost=0.4)


def full_diff(r27) -> dict:
    """全情景差异面：time - count（lookahead=6）。"""
    common = _common()
    out = {}
    for sc in r27.SCENARIOS:
        rt = r27.run_scenario(scenario=sc, seed=20260909, stop_eps=0.0,
                              predictor_enabled=True, pred_min_load=1.0,
                              load_lookahead=6.0, weight_mode="time", **common)
        rc = r27.run_scenario(scenario=sc, seed=20260909, stop_eps=0.0,
                              predictor_enabled=True, pred_min_load=1.0,
                              load_lookahead=6.0, weight_mode="count", **common)
        st, sc_ = rt["summary"], rc["summary"]
        out[sc.name] = {
            "speedup_time": st["c_speedup_mean"], "speedup_count": sc_["c_speedup_mean"],
            "speedup_delta": st["c_speedup_mean"] - sc_["c_speedup_mean"],
            "risk_time": st["b_eta0_risk_treat"], "risk_count": sc_["b_eta0_risk_treat"],
            "risk_delta": st["b_eta0_risk_treat"] - sc_["b_eta0_risk_treat"],
            "fw_waited_time": st["n_fw_waited"], "fw_waited_count": sc_["n_fw_waited"],
            "profit_delta": st["platform_profit"] - sc_["platform_profit"],
        }
    return out


def scan_seeds(r27) -> dict:
    """3-seed 稳定性（medium_peak 改善 + high_offpeak 代价）。"""
    common = _common()
    out = {"medium_peak": {}, "high_offpeak": {}}
    for sc_idx, sc_name in ((3, "medium_peak"), (2, "high_offpeak")):
        speeds_t, speeds_c = [], []
        for seed in (20260909, 20260910, 20260911):
            rt = r27.run_scenario(scenario=r27.SCENARIOS[sc_idx], seed=seed,
                                  stop_eps=0.0, predictor_enabled=True,
                                  pred_min_load=1.0, load_lookahead=6.0,
                                  weight_mode="time", **common)
            rc = r27.run_scenario(scenario=r27.SCENARIOS[sc_idx], seed=seed,
                                  stop_eps=0.0, predictor_enabled=True,
                                  pred_min_load=1.0, load_lookahead=6.0,
                                  weight_mode="count", **common)
            st, sc_ = rt["summary"], rc["summary"]
            speeds_t.append(st["c_speedup_mean"])
            speeds_c.append(sc_["c_speedup_mean"])
            out[sc_name][seed] = {
                "speedup_time": st["c_speedup_mean"],
                "speedup_count": sc_["c_speedup_mean"],
                "delta": st["c_speedup_mean"] - sc_["c_speedup_mean"],
                "risk_time": st["b_eta0_risk_treat"],
                "risk_count": sc_["b_eta0_risk_treat"],
            }
        out[sc_name]["_summary"] = {
            "time_median": statistics.median(speeds_t),
            "count_median": statistics.median(speeds_c),
            "time_all_better": all(t > c for t, c in zip(speeds_t, speeds_c)),
            "deltas": [t - c for t, c in zip(speeds_t, speeds_c)],
        }
    return out


def scan_threshold(r27) -> list[dict]:
    """阈值敏感性（medium_peak，time vs count）。"""
    common = _common()
    rows = []
    for thr in (0.5, 1.0, 1.5):
        rt = r27.run_scenario(scenario=r27.SCENARIOS[3], seed=20260909,
                              stop_eps=0.0, predictor_enabled=True,
                              pred_min_load=thr, load_lookahead=6.0,
                              weight_mode="time", **common)
        rc = r27.run_scenario(scenario=r27.SCENARIOS[3], seed=20260909,
                              stop_eps=0.0, predictor_enabled=True,
                              pred_min_load=thr, load_lookahead=6.0,
                              weight_mode="count", **common)
        st, sc_ = rt["summary"], rc["summary"]
        rows.append({
            "pred_min_load": thr,
            "speedup_time": st["c_speedup_mean"], "speedup_count": sc_["c_speedup_mean"],
            "delta": st["c_speedup_mean"] - sc_["c_speedup_mean"],
            "fw_time": st["n_fw_waited"], "fw_count": sc_["n_fw_waited"],
        })
    return rows


def scan_lookahead_interaction(r27) -> list[dict]:
    """前瞻交互：time 模式在不同 lookahead 下 vs count（medium_peak）。"""
    common = _common()
    rows = []
    for la in (0.0, 3.0, 6.0, 12.0):
        rt = r27.run_scenario(scenario=r27.SCENARIOS[3], seed=20260909,
                              stop_eps=0.0, predictor_enabled=True,
                              pred_min_load=1.0, load_lookahead=la,
                              weight_mode="time", **common)
        rc = r27.run_scenario(scenario=r27.SCENARIOS[3], seed=20260909,
                              stop_eps=0.0, predictor_enabled=True,
                              pred_min_load=1.0, load_lookahead=la,
                              weight_mode="count", **common)
        st, sc_ = rt["summary"], rc["summary"]
        rows.append({
            "load_lookahead": la,
            "speedup_time": st["c_speedup_mean"], "speedup_count": sc_["c_speedup_mean"],
            "delta": st["c_speedup_mean"] - sc_["c_speedup_mean"],
            "fw_time": st["n_fw_waited"], "fw_count": sc_["n_fw_waited"],
        })
    return rows


def _self_check(r27=None) -> None:
    if r27 is None:
        r27 = _load("r27_time_weighted", "r27_time_weighted.py")
    fd = full_diff(r27)
    # 至少一个情景 time != count（生效）
    assert any(abs(fd[s]["speedup_delta"]) > 1e-9 for s in fd)
    # medium_peak 应改善（与主结果一致）
    assert fd["medium_peak"]["speedup_delta"] > 0
    print("self-check: ok (对抗扫描逻辑自洽；time/count 有差异且 medium_peak 改善)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true")
    parser.add_argument("--json", metavar="PATH",
                        default="r27_adversarial_results.json")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    r27 = _load("r27_time_weighted", "r27_time_weighted.py")
    out = {
        "model_spec_id": "r27-time-weighted-load-1.0 (adversarial)",
        "full_diff": full_diff(r27),
        "seed_stability": scan_seeds(r27),
        "threshold_scan": scan_threshold(r27),
        "lookahead_interaction": scan_lookahead_interaction(r27),
    }
    Path(args.json).write_text(json.dumps(out, ensure_ascii=False, indent=2),
                               encoding="utf-8")
    print(f"adversarial results written to {args.json}")
    print("\n== 全情景差异面（time - count）==")
    for sc, d in out["full_diff"].items():
        print(f"  {sc:14s} 提速Δ={d['speedup_delta']:+7.2f} "
              f"风险Δ={d['risk_delta']:+.4f} 利润Δ={d['profit_delta']:+7.2f} "
              f"等待 {d['fw_waited_count']}→{d['fw_waited_time']}")
    print("\n== 3-seed 稳定性 ==")
    for sc_name, data in out["seed_stability"].items():
        s = data["_summary"]
        print(f"  {sc_name}: time_median={s['time_median']:+7.2f} "
              f"count_median={s['count_median']:+7.2f} "
              f"time全优={s['time_all_better']} deltas={[round(d,2) for d in s['deltas']]}")
    print("\n== 阈值敏感性（medium_peak）==")
    for row in out["threshold_scan"]:
        print(f"  thr={row['pred_min_load']}: time={row['speedup_time']:+7.2f} "
              f"count={row['speedup_count']:+7.2f} Δ={row['delta']:+7.2f} "
              f"等待 {row['fw_count']}→{row['fw_time']}")
    print("\n== 前瞻交互（medium_peak）==")
    for row in out["lookahead_interaction"]:
        print(f"  la={row['load_lookahead']:>4}: time={row['speedup_time']:+7.2f} "
              f"count={row['speedup_count']:+7.2f} Δ={row['delta']:+7.2f} "
              f"等待 {row['fw_count']}→{row['fw_time']}")


if __name__ == "__main__":
    main()
