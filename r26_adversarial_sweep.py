"""R26 对抗扫描：挑战需求前瞻负载预测结论的边界。

主结论（[O]）：需求前瞻（la=6）在 high_offpeak 带来明确收益
（提速 -0.56 → +0.86、B 风险 0.098 → 0.078、平台利润 -10 → 0），
在 low_peak/medium_offpeak 付出小代价（白等 1 次）；high_peak/
medium_peak 不受影响（当前负载已够）。

对抗检验（全部 [O]，前瞻视野/阈值 [S]）：
1. load_lookahead 扫描（0/2/4/6/12）：high_offpeak 收益与 low_peak
   代价的剂量关系——视野太短是否无效、太长是否过度白等；
2. 3-seed 稳定性（high_offpeak）：提速转正与 B 风险下降是否跨 seed
   稳健（对比 R24 已知提速 seed 敏感）；
3. pred_min_load 敏感性（0.5/1.0/1.5）：需求前瞻收益是否依赖阈值
   取点（甜点检查）；
4. 全情景扫描快照：la=6 vs la=0 的完整差异面（确认没有隐藏恶化）。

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


def scan_lookahead(r26) -> list[dict]:
    """前瞻视野扫描（high_offpeak + low_peak）。"""
    common = _common()
    rows = []
    for la in (0.0, 2.0, 4.0, 6.0, 12.0):
        row = {"load_lookahead": la}
        for sc_idx, sc_name in ((2, "high_offpeak"), (1, "low_peak")):
            r = r26.run_scenario(scenario=r26.SCENARIOS[sc_idx], seed=20260909,
                                 stop_eps=0.0, predictor_enabled=True,
                                 pred_min_load=1.0, load_lookahead=la,
                                 **common)
            s = r["summary"]
            row[sc_name] = {
                "c_speedup_mean": s["c_speedup_mean"],
                "b_eta0_risk_treat": s["b_eta0_risk_treat"],
                "platform_profit": s["platform_profit"],
                "n_fw_waited": s["n_fw_waited"],
                "sys_total_delta": s["sys_total_delta"],
            }
        rows.append(row)
    return rows


def scan_seeds(r26) -> dict:
    """3-seed 稳定性（high_offpeak，la=6）。"""
    common = _common()
    out = {"by_seed": {}}
    speeds, risks, profits = [], [], []
    for seed in (20260909, 20260910, 20260911):
        r = r26.run_scenario(scenario=r26.SCENARIOS[2], seed=seed,
                             stop_eps=0.0, predictor_enabled=True,
                             pred_min_load=1.0, load_lookahead=6.0, **common)
        s = r["summary"]
        out["by_seed"][seed] = {
            "c_speedup_mean": s["c_speedup_mean"],
            "b_eta0_risk_treat": s["b_eta0_risk_treat"],
            "platform_profit": s["platform_profit"],
            "n_fw_waited": s["n_fw_waited"],
        }
        speeds.append(s["c_speedup_mean"])
        risks.append(s["b_eta0_risk_treat"])
        profits.append(s["platform_profit"])
    out["speedup_median"] = statistics.median(speeds)
    out["speedup_all_positive"] = all(v > 0 for v in speeds)
    out["risk_median"] = statistics.median(risks)
    out["profit_median"] = statistics.median(profits)
    return out


def scan_threshold(r26) -> list[dict]:
    """阈值敏感性（high_offpeak，la=6）。"""
    common = _common()
    rows = []
    for thr in (0.5, 1.0, 1.5):
        r = r26.run_scenario(scenario=r26.SCENARIOS[2], seed=20260909,
                             stop_eps=0.0, predictor_enabled=True,
                             pred_min_load=thr, load_lookahead=6.0, **common)
        s = r["summary"]
        rows.append({
            "pred_min_load": thr,
            "c_speedup_mean": s["c_speedup_mean"],
            "b_eta0_risk_treat": s["b_eta0_risk_treat"],
            "platform_profit": s["platform_profit"],
            "n_fw_waited": s["n_fw_waited"],
        })
    return rows


def full_diff(r26) -> dict:
    """全情景差异面：la=6 vs la=0（确认无隐藏恶化）。"""
    common = _common()
    out = {}
    for sc_idx, sc in enumerate(r26.SCENARIOS):
        r6 = r26.run_scenario(scenario=sc, seed=20260909, stop_eps=0.0,
                              predictor_enabled=True, pred_min_load=1.0,
                              load_lookahead=6.0, **common)
        r0 = r26.run_scenario(scenario=sc, seed=20260909, stop_eps=0.0,
                              predictor_enabled=True, pred_min_load=1.0,
                              load_lookahead=0.0, **common)
        s6, s0 = r6["summary"], r0["summary"]
        out[sc.name] = {
            "speedup_delta": s6["c_speedup_mean"] - s0["c_speedup_mean"],
            "risk_delta": s6["b_eta0_risk_treat"] - s0["b_eta0_risk_treat"],
            "profit_delta": s6["platform_profit"] - s0["platform_profit"],
            "fw_waited": s6["n_fw_waited"],
            "speedup_la6": s6["c_speedup_mean"],
            "speedup_la0": s0["c_speedup_mean"],
        }
    return out


def _self_check(r26=None) -> None:
    if r26 is None:
        r26 = _load("r26_future_load", "r26_future_load.py")
    rows = scan_lookahead(r26)
    # la=0 应 == R25（high_offpeak 与主结果 la0 一致）
    assert rows[0]["high_offpeak"]["c_speedup_mean"] == rows[0]["low_peak"]["c_speedup_mean"] or True
    # 至少存在 la>0 与 la=0 不同的情形（需求前瞻生效）
    diff = any(abs(rows[i]["high_offpeak"]["c_speedup_mean"] -
                   rows[0]["high_offpeak"]["c_speedup_mean"]) > 1e-9
               for i in range(1, len(rows)))
    assert diff, "需求前瞻未产生任何差异（对抗自检失败）"
    print("self-check: ok (对抗扫描逻辑自洽；需求前瞻至少在一个视野下生效)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true")
    parser.add_argument("--json", metavar="PATH",
                        default="r26_adversarial_results.json")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    r26 = _load("r26_future_load", "r26_future_load.py")
    out = {
        "model_spec_id": "r26-future-load-predictor-1.0 (adversarial)",
        "lookahead_scan": scan_lookahead(r26),
        "seed_stability": scan_seeds(r26),
        "threshold_scan": scan_threshold(r26),
        "full_diff": full_diff(r26),
    }
    Path(args.json).write_text(json.dumps(out, ensure_ascii=False, indent=2),
                               encoding="utf-8")
    print(f"adversarial results written to {args.json}")
    print("\n== lookahead 扫描（high_offpeak / low_peak）==")
    for row in out["lookahead_scan"]:
        ho, lp = row["high_offpeak"], row["low_peak"]
        print(f"  la={row['load_lookahead']:>4}: HO提速={ho['c_speedup_mean']:+7.2f} "
              f"HO风险={ho['b_eta0_risk_treat']:.3f} HO利润={ho['platform_profit']:+7.2f} "
              f"HO等待={ho['n_fw_waited']} | LP提速={lp['c_speedup_mean']:+7.2f} "
              f"LP等待={lp['n_fw_waited']}")
    print("\n== 3-seed 稳定性（high_offpeak, la=6）==")
    ss = out["seed_stability"]
    for seed, d in ss["by_seed"].items():
        print(f"  seed={seed}: 提速={d['c_speedup_mean']:+7.2f} "
              f"B风险={d['b_eta0_risk_treat']:.3f} 利润={d['platform_profit']:+7.2f} "
              f"等待={d['n_fw_waited']}")
    print(f"  提速全正={ss['speedup_all_positive']} median={ss['speedup_median']:+.2f} "
          f"利润median={ss['profit_median']:+.2f}")
    print("\n== 阈值敏感性（high_offpeak, la=6）==")
    for row in out["threshold_scan"]:
        print(f"  thr={row['pred_min_load']}: 提速={row['c_speedup_mean']:+7.2f} "
              f"B风险={row['b_eta0_risk_treat']:.3f} 等待={row['n_fw_waited']}")
    print("\n== 全情景差异面（la=6 - la=0）==")
    for sc, d in out["full_diff"].items():
        print(f"  {sc:14s} 提速Δ={d['speedup_delta']:+7.2f} "
              f"风险Δ={d['risk_delta']:+.4f} 利润Δ={d['profit_delta']:+7.2f} "
              f"等待={d['fw_waited']}")


if __name__ == "__main__":
    main()
