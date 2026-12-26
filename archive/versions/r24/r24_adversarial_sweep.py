"""R24 对抗扫描：挑战前瞻性等待结论的边界。

主结论（[O]）：前瞻性等待在 high_peak/medium_peak 显著正向——C 提速
从负转正（high_peak +18.8 分钟）、B 风险下降（-11.3pp）、插入率上升；
低载情景有代价（未兑现率升）。

对抗检验（全部 [O]，预测器参数 [S]）：
1. fore_lookahead 扫描（0/2/4/6/12 分钟）：预测视野大小对 high_peak
   主指标的剂量关系——视野太小无效、太大是否过度等待；
2. PRED_NEIGHBOR_KM 扫描（1.0/2.0/3.0 km）：顺路判定半径的敏感性；
3. 3-seed 稳定性：high_peak 提速/B 风险的跨 seed 方向一致性（结论
   是否单 seed 现象）；
4. 低载代价确认：low_offpeak 未兑现率（前瞻等待是否把 C 拖到取消）。

标准库 only；输出 JSON。
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import statistics
import sys
from pathlib import Path


def _load_r24():
    spec = importlib.util.spec_from_file_location(
        "r24_forward_waiting", "r24_forward_waiting.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["r24_forward_waiting"] = module
    spec.loader.exec_module(module)
    return module


def _common(r24):
    return dict(n_riders=8, m=30, detour_cap=1e18, eta_mode="dynamic",
                prep_max=0.0, demand_rain=0.0, supply_rain=0.0,
                nc_max=1, priority_fee=5.0, elasticity=1.0,
                wait_timeout=6.0, patience=4.0, topo="radial",
                peak_a=2.0, peak_sigma=30.0, supply_a=2.0, supply_sigma=30.0,
                supply_lag=0.0, temp_a=0.5, temp_window=30.0,
                split_rate=0.5, opp_cost=0.4)


def scan_lookahead(r24) -> list[dict]:
    """预测视野扫描（high_peak）。"""
    common = _common(r24)
    rows = []
    for la in (0.0, 2.0, 4.0, 6.0, 12.0):
        r = r24.run_scenario(scenario=r24.SCENARIOS[5], seed=20260909,
                             stop_eps=0.0, predictor_enabled=True,
                             fore_lookahead=la, **common)
        s = r["summary"]
        rows.append({
            "fore_lookahead": la,
            "insertion_rate": s["insertion_rate"],
            "b_eta0_risk_treat": s["b_eta0_risk_treat"],
            "c_speedup_mean": s["c_speedup_mean"],
            "platform_profit": s["platform_profit"],
            "sys_total_delta": s["sys_total_delta"],
            "n_fw_waited": s["n_fw_waited"],
            "n_fw_forecast_hits": s["n_fw_forecast_hits"],
            "n_c_cancelled": s["treatment"]["n_c_cancelled"],
        })
    return rows


def scan_neighbor(r24) -> list[dict]:
    """顺路邻域半径扫描（high_peak，lookahead 固定 6）。"""
    common = _common(r24)
    rows = []
    for km in (1.0, 2.0, 3.0):
        # 直接改模块常量（运行时注入，不改源码）
        old = r24.PRED_NEIGHBOR_KM
        r24.PRED_NEIGHBOR_KM = km
        try:
            r = r24.run_scenario(scenario=r24.SCENARIOS[5], seed=20260909,
                                 stop_eps=0.0, predictor_enabled=True,
                                 fore_lookahead=6.0, **common)
            s = r["summary"]
            rows.append({
                "neighbor_km": km,
                "insertion_rate": s["insertion_rate"],
                "b_eta0_risk_treat": s["b_eta0_risk_treat"],
                "c_speedup_mean": s["c_speedup_mean"],
                "n_fw_forecast_hits": s["n_fw_forecast_hits"],
            })
        finally:
            r24.PRED_NEIGHBOR_KM = old
    return rows


def scan_seeds(r24) -> dict:
    """3-seed 稳定性（high_peak，lookahead=6）。"""
    common = _common(r24)
    out = {"by_seed": {}}
    speeds, risks, insertions = [], [], []
    for seed in (20260909, 20260910, 20260911):
        r = r24.run_scenario(scenario=r24.SCENARIOS[5], seed=seed,
                             stop_eps=0.0, predictor_enabled=True,
                             fore_lookahead=6.0, **common)
        s = r["summary"]
        out["by_seed"][seed] = {
            "c_speedup_mean": s["c_speedup_mean"],
            "b_eta0_risk_treat": s["b_eta0_risk_treat"],
            "insertion_rate": s["insertion_rate"],
            "n_fw_waited": s["n_fw_waited"],
        }
        speeds.append(s["c_speedup_mean"])
        risks.append(s["b_eta0_risk_treat"])
        insertions.append(s["insertion_rate"])
    out["speedup_median"] = statistics.median(speeds)
    out["speedup_all_positive"] = all(v > 0 for v in speeds)
    out["risk_median"] = statistics.median(risks)
    out["insertion_median"] = statistics.median(insertions)
    return out


def scan_lowload_cost(r24) -> dict:
    """低载代价：low_offpeak 前瞻等待的未兑现/取消。"""
    common = _common(r24)
    out = {}
    for label, on in (("ON", True), ("OFF", False)):
        r = r24.run_scenario(scenario=r24.SCENARIOS[0], seed=20260909,
                             stop_eps=0.0, predictor_enabled=on,
                             fore_lookahead=6.0, **common)
        s = r["summary"]
        out[label] = {
            "insertion_rate": s["insertion_rate"],
            "c_speedup_mean": s["c_speedup_mean"],
            "c_unfulfilled_rate": s["c_unfulfilled_rate"],
            "n_c_cancelled": s["treatment"]["n_c_cancelled"],
            "n_fw_waited": s["n_fw_waited"],
        }
    return out


def _self_check(r24=None) -> None:
    if r24 is None:
        r24 = _load_r24()
    rows = scan_lookahead(r24)
    assert rows[0]["fore_lookahead"] == 0.0
    # lookahead=0 应等价于关闭（与主结果 nopred 的 insertion 一致）
    assert abs(rows[0]["insertion_rate"] -
               r24.run_scenario(scenario=r24.SCENARIOS[5], seed=20260909,
                                stop_eps=0.0, predictor_enabled=False,
                                **_common(r24))["summary"]["insertion_rate"]) < 1e-9
    print("self-check: ok (对抗扫描逻辑自洽；lookahead=0 == OFF)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true")
    parser.add_argument("--json", metavar="PATH",
                        default="r24_adversarial_results.json")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    r24 = _load_r24()
    out = {
        "model_spec_id": "r24-forward-waiting-1.0 (adversarial)",
        "lookahead_scan": scan_lookahead(r24),
        "neighbor_scan": scan_neighbor(r24),
        "seed_stability": scan_seeds(r24),
        "lowload_cost": scan_lowload_cost(r24),
    }
    Path(args.json).write_text(json.dumps(out, ensure_ascii=False, indent=2),
                               encoding="utf-8")
    print(f"adversarial results written to {args.json}")
    print("\n== lookahead 扫描 (high_peak) ==")
    for row in out["lookahead_scan"]:
        print(f"  la={row['fore_lookahead']:>4}: 提速={row['c_speedup_mean']:+7.2f} "
              f"B风险={row['b_eta0_risk_treat']:.3f} 插入={row['insertion_rate']:.3f} "
              f"等待={row['n_fw_waited']}")
    print("\n== 邻域扫描 (high_peak) ==")
    for row in out["neighbor_scan"]:
        print(f"  km={row['neighbor_km']}: 提速={row['c_speedup_mean']:+7.2f} "
              f"B风险={row['b_eta0_risk_treat']:.3f} hits={row['n_fw_forecast_hits']}")
    print("\n== 3-seed 稳定性 (high_peak) ==")
    ss = out["seed_stability"]
    for seed, d in ss["by_seed"].items():
        print(f"  seed={seed}: 提速={d['c_speedup_mean']:+7.2f} "
              f"B风险={d['b_eta0_risk_treat']:.3f} 插入={d['insertion_rate']:.3f}")
    print(f"  提速全正: {ss['speedup_all_positive']}  median={ss['speedup_median']:+.2f}")
    print("\n== 低载代价 (low_offpeak) ==")
    lc = out["lowload_cost"]
    print(f"  ON : 提速={lc['ON']['c_speedup_mean']:+.2f} "
          f"未兑现={lc['ON']['c_unfulfilled_rate']:.2f} 取消={lc['ON']['n_c_cancelled']}")
    print(f"  OFF: 提速={lc['OFF']['c_speedup_mean']:+.2f} "
          f"未兑现={lc['OFF']['c_unfulfilled_rate']:.2f} 取消={lc['OFF']['n_c_cancelled']}")


if __name__ == "__main__":
    main()
