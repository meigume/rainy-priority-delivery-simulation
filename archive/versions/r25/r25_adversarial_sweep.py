"""R25 对抗扫描：挑战负载感知预测器结论的边界。

主结论（[O]）：负载感知预测器消除低载代价（low_offpeak 未兑现
100%→0、fw_waited→0）且保留高载收益（high_peak 与 R24 逐值一致，
提速 +16.11、B 风险 0.274）。

对抗检验（全部 [O]，阈值参数 [S]）：
1. pred_min_load 阈值扫描（0/0.5/1.0/1.5/2.0）：低载情景的代价消除
   与高载情景的收益保留对阈值是否稳健——阈值太小（低载仍开）还是
   太大（高载误关）；
2. 3-seed 稳定性（high_peak + medium_peak）：R25 高载收益跨 seed
   方向一致（对比 R24 已知提速 seed 敏感）；
3. 中间情景（medium_peak）：负载感知部分开启的净效果；
4. 阈值=2.0 边界：medium_peak 是否被误关（负载可能 < 2）——检验
   "高阈值伤高载"的风险。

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


def scan_threshold(r25) -> list[dict]:
    """阈值扫描（low_offpeak + high_peak + medium_peak）。"""
    common = _common()
    rows = []
    for thr in (0.0, 0.5, 1.0, 1.5, 2.0):
        row = {"pred_min_load": thr}
        for sc_idx, sc_name in ((0, "low_offpeak"), (3, "medium_peak"), (5, "high_peak")):
            r = r25.run_scenario(scenario=r25.SCENARIOS[sc_idx], seed=20260909,
                                 stop_eps=0.0, predictor_enabled=True,
                                 pred_min_load=thr, **common)
            s = r["summary"]
            row[sc_name] = {
                "c_speedup_mean": s["c_speedup_mean"],
                "b_eta0_risk_treat": s["b_eta0_risk_treat"],
                "insertion_rate": s["insertion_rate"],
                "c_unfulfilled_rate": s["c_unfulfilled_rate"],
                "n_fw_waited": s["n_fw_waited"],
            }
        rows.append(row)
    return rows


def scan_seeds(r25) -> dict:
    """3-seed 稳定性（high_peak，阈值 1.0）。"""
    common = _common()
    out = {"by_seed": {}}
    speeds, risks = [], []
    for seed in (20260909, 20260910, 20260911):
        r = r25.run_scenario(scenario=r25.SCENARIOS[5], seed=seed,
                             stop_eps=0.0, predictor_enabled=True,
                             pred_min_load=1.0, **common)
        s = r["summary"]
        out["by_seed"][seed] = {
            "c_speedup_mean": s["c_speedup_mean"],
            "b_eta0_risk_treat": s["b_eta0_risk_treat"],
            "n_fw_waited": s["n_fw_waited"],
        }
        speeds.append(s["c_speedup_mean"])
        risks.append(s["b_eta0_risk_treat"])
    out["speedup_median"] = statistics.median(speeds)
    out["speedup_all_positive"] = all(v > 0 for v in speeds)
    out["risk_median"] = statistics.median(risks)
    out["risk_all_below_r23"] = all(v < 0.387 for v in risks)  # R23 高载基线 0.387
    return out


def check_medium_peak_threshold(r25) -> dict:
    """medium_peak 在阈值 1.0 vs 2.0 的对比（高阈值是否伤中间情景）。"""
    common = _common()
    out = {}
    for thr in (1.0, 2.0):
        r = r25.run_scenario(scenario=r25.SCENARIOS[3], seed=20260909,
                             stop_eps=0.0, predictor_enabled=True,
                             pred_min_load=thr, **common)
        s = r["summary"]
        out[str(thr)] = {
            "c_speedup_mean": s["c_speedup_mean"],
            "b_eta0_risk_treat": s["b_eta0_risk_treat"],
            "insertion_rate": s["insertion_rate"],
            "n_fw_waited": s["n_fw_waited"],
        }
    return out


def _self_check(r25=None) -> None:
    if r25 is None:
        r25 = _load("r25_load_aware", "r25_load_aware.py")
    r24 = _load("r24_forward_waiting", "r24_forward_waiting.py")
    # 阈值 0 == R24 恒开（同一小世界配置下逐值一致）
    a = r24.run_scenario(scenario=r25.SCENARIOS[5], seed=20260909, stop_eps=0.0,
                         predictor_enabled=True, **_common())
    b = r25.run_scenario(scenario=r25.SCENARIOS[5], seed=20260909, stop_eps=0.0,
                         predictor_enabled=True, pred_min_load=0.0, **_common())
    assert abs(a["summary"]["c_speedup_mean"] -
               b["summary"]["c_speedup_mean"]) < 1e-9, "thr=0 应 == R24 恒开"
    # 阈值 2.0 高载应仍开启（high_peak 负载高）
    rows = scan_threshold(r25)
    assert rows[-1]["high_peak"]["n_fw_waited"] > 0
    print("self-check: ok (对抗扫描逻辑自洽；thr=0 == R24 恒开)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true")
    parser.add_argument("--json", metavar="PATH",
                        default="r25_adversarial_results.json")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    r25 = _load("r25_load_aware", "r25_load_aware.py")
    out = {
        "model_spec_id": "r25-load-aware-predictor-1.0 (adversarial)",
        "threshold_scan": scan_threshold(r25),
        "seed_stability": scan_seeds(r25),
        "medium_peak_threshold": check_medium_peak_threshold(r25),
    }
    Path(args.json).write_text(json.dumps(out, ensure_ascii=False, indent=2),
                               encoding="utf-8")
    print(f"adversarial results written to {args.json}")
    print("\n== 阈值扫描 ==")
    for row in out["threshold_scan"]:
        hp = row["high_peak"]
        lo = row["low_offpeak"]
        print(f"  thr={row['pred_min_load']}: HP提速={hp['c_speedup_mean']:+7.2f} "
              f"HP风险={hp['b_eta0_risk_treat']:.3f} "
              f"LO未兑现={lo['c_unfulfilled_rate']:.2f} LO等待={lo['n_fw_waited']}")
    print("\n== 3-seed 稳定性 (high_peak, thr=1.0) ==")
    ss = out["seed_stability"]
    for seed, d in ss["by_seed"].items():
        print(f"  seed={seed}: 提速={d['c_speedup_mean']:+7.2f} "
              f"B风险={d['b_eta0_risk_treat']:.3f} 等待={d['n_fw_waited']}")
    print(f"  提速全正={ss['speedup_all_positive']} median={ss['speedup_median']:+.2f} "
          f"风险全低于R23={ss['risk_all_below_r23']}")
    print("\n== medium_peak 阈值 1.0 vs 2.0 ==")
    mt = out["medium_peak_threshold"]
    for thr, d in mt.items():
        print(f"  thr={thr}: 提速={d['c_speedup_mean']:+7.2f} "
              f"B风险={d['b_eta0_risk_treat']:.3f} 等待={d['n_fw_waited']}")


if __name__ == "__main__":
    main()
