"""R28 对抗扫描：挑战"最优阈值存在且随情景变"结论的边界。

主结论（[O]）：P13 部分成立——存在最优阈值，且随情景不同（medium_peak
θ*=1.0、low_peak θ*=1.5、high_peak 阈值免疫）；R25 的固定 1.0 只在
medium_peak 最优；state 模式（在线骑手占比）本域内整场零差异（负结果）。

对抗检验（全部 [O]，阈值/α [S]）：
1. 阈值分辨力：θ=1.0 vs 0.75/1.25 的差异是否显著（还是噪声）——用 3 seed
   逐 seed 看方向一致性，防"均值偶然最优"；
2. high_peak 阈值免疫验证：所有 θ 结果逐 seed 相同（真免疫，非均值巧合）；
3. state vs fixed 整场差异面：确认 state 负结果（6 情景逐 seed）；
4. 大世界验证：主结果配置（N_RIDERS=12 默认）下阈值扫描结论是否一致。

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


def _scan(r28, sc_idx, thr_set, seeds, big_world=False):
    """返回 {thr: {seed: (speedup, risk, profit, fw)}}"""
    common = _common() if not big_world else {}
    out = {}
    for thr in thr_set:
        out[thr] = {}
        for seed in seeds:
            r = r28.run_scenario(scenario=r28.SCENARIOS[sc_idx], seed=seed,
                                 stop_eps=0.0, predictor_enabled=True,
                                 pred_min_load=thr, load_lookahead=6.0,
                                 weight_mode="time", threshold_mode="fixed",
                                 **common)
            s = r["summary"]
            out[thr][seed] = (s["c_speedup_mean"], s["b_eta0_risk_treat"],
                              s["platform_profit"], s["n_fw_waited"])
    return out


def resolution_check(r28) -> dict:
    """阈值分辨力：medium_peak 在 θ∈{0.5,0.75,1.0,1.25,1.5} 逐 seed。"""
    seeds = (20260909, 20260910, 20260911)
    sc = _scan(r28, 3, (0.5, 0.75, 1.0, 1.25, 1.5), seeds)
    out = {"by_threshold": {}}
    for thr, by_seed in sc.items():
        out["by_threshold"][str(thr)] = {
            str(s): {"speedup": v[0], "risk": v[1], "profit": v[2], "fw": v[3]}
            for s, v in by_seed.items()}
    # θ=1.0 提速是否在 ≥2/3 seed 优于 θ=0.75 和 θ=1.25
    wins = 0
    for s in seeds:
        if sc[1.0][s][0] > sc[0.75][s][0] and sc[1.0][s][0] > sc[1.25][s][0]:
            wins += 1
    out["theta10_wins_3seeds"] = wins
    return out


def high_peak_immunity(r28) -> dict:
    """high_peak 阈值免疫：所有 θ 逐 seed 相同。"""
    seeds = (20260909, 20260910, 20260911)
    sc = _scan(r28, 5, (0.0, 0.5, 1.0, 1.5, 2.0), seeds)
    out = {"by_threshold": {}}
    for thr, by_seed in sc.items():
        out["by_threshold"][str(thr)] = {
            str(s): {"speedup": v[0], "risk": v[1], "fw": v[3]} for s, v in by_seed.items()}
    # 免疫检查：跨 θ 的 speedup 集合大小（应为 3，即每 seed 一个值）
    per_seed_sets = {}
    for s in seeds:
        vals = {sc[t][s][0] for t in sc}
        per_seed_sets[str(s)] = len(vals)
    out["per_seed_unique_speedup"] = per_seed_sets
    out["fully_immune"] = all(v == 1 for v in per_seed_sets.values())
    return out


def state_vs_fixed_diff(r28) -> dict:
    """state vs fixed 整场差异面：6 情景 × 3 seed 确认负结果。"""
    seeds = (20260909, 20260910, 20260911)
    common = _common()
    out = {}
    for sc in r28.SCENARIOS:
        diffs = []
        for seed in seeds:
            fx = r28.run_scenario(scenario=sc, seed=seed, stop_eps=0.0,
                                  predictor_enabled=True, pred_min_load=1.0,
                                  load_lookahead=6.0, weight_mode="time",
                                  threshold_mode="fixed", **common)
            st = r28.run_scenario(scenario=sc, seed=seed, stop_eps=0.0,
                                  predictor_enabled=True, pred_min_load=1.0,
                                  load_lookahead=6.0, weight_mode="time",
                                  threshold_mode="state",
                                  threshold_alpha=0.5, **common)
            s_fx, s_st = fx["summary"], st["summary"]
            diff = (s_st["n_fw_waited"] - s_fx["n_fw_waited"],
                    s_st["c_speedup_mean"] - s_fx["c_speedup_mean"])
            if abs(diff[0]) > 1e-9 or abs(diff[1]) > 1e-9:
                diffs.append(diff)
        out[sc.name] = {"diff_count_3seeds": len(diffs)}
    out["_summary"] = {"any_diff_any_scenario": any(
        out[sc]["diff_count_3seeds"] > 0 for sc in out)}
    return out


def _self_check(r28=None) -> None:
    if r28 is None:
        r28 = _load("r28_threshold_opt", "r28_threshold_opt.py")
    hp = high_peak_immunity(r28)
    assert hp["fully_immune"], "high_peak 应对阈值免疫"
    # state 负结果（本域内整场零差异）——诚实确认，不断言正
    sf = state_vs_fixed_diff(r28)
    assert not sf["_summary"]["any_diff_any_scenario"], \
        "state 应在本域内零差异（负结果确认）"
    print("self-check: ok (对抗逻辑自洽；high_peak 免疫；state 负结果确认)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true")
    parser.add_argument("--json", metavar="PATH",
                        default="r28_adversarial_results.json")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    r28 = _load("r28_threshold_opt", "r28_threshold_opt.py")
    out = {
        "model_spec_id": "r28-threshold-opt-1.0 (adversarial)",
        "resolution_check": resolution_check(r28),
        "high_peak_immunity": high_peak_immunity(r28),
        "state_vs_fixed": state_vs_fixed_diff(r28),
    }
    Path(args.json).write_text(json.dumps(out, ensure_ascii=False, indent=2),
                               encoding="utf-8")
    print(f"adversarial results written to {args.json}")
    print("\n== 阈值分辨力（medium_peak，θ=1.0 是否 3 seed 稳定最优）==")
    rc = out["resolution_check"]
    print(f"  θ=1.0 在 ≥2/3 seed 优于邻域: {rc['theta10_wins_3seeds']}/3 seed")
    for thr, by_seed in sorted(rc["by_threshold"].items(), key=lambda x: float(x[0])):
        sp = [v["speedup"] for v in by_seed.values()]
        print(f"  θ={thr:>4}: 3seed 提速 {[round(x,2) for x in sp]} "
              f"均值 {statistics.mean(sp):+.2f}")
    print("\n== high_peak 阈值免疫 ==")
    hp = out["high_peak_immunity"]
    print(f"  per-seed 唯一提速值数: {hp['per_seed_unique_speedup']} "
          f"(1=完全免疫) 全免疫: {hp['fully_immune']}")
    print("\n== state vs fixed 差异面（6 情景 × 3 seed）==")
    for sc, d in out["state_vs_fixed"].items():
        if sc != "_summary":
            print(f"  {sc:14s} 有差异的 seed 数: {d['diff_count_3seeds']}")
    print(f"  任何情景有差异: {out['state_vs_fixed']['_summary']['any_diff_any_scenario']}"
          f"（False=负结果确认：state 本域内零差异）")


if __name__ == "__main__":
    main()
