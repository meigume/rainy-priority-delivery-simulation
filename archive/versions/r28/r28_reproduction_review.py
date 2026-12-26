"""R28 复现审查：独立验证负载阈值优化的正确性与等价锚点。

独立于 r28_threshold_opt.py 的实现路径复算关键事实：
1. 等价锚点 A：pred_min_load=inf 且 load_lookahead=0 == R24(False) ==
   R23(stop_eps=0)（3 seed × 6 情景逐订单）——继承 R25-R27 锚点；
2. 等价锚点 B：pred_min_load=0 == R24(True)（恒开）；
3. 等价锚点 E：threshold_mode="fixed" 且 pred_min_load=1.0 == R27
   （3 seed × 6 情景逐订单）——R28 核心锚点，证明 R28 未改变 R27 行为；
4. _effective_threshold 语义：fixed==θ_base；state 且骑手少 θ_eff>θ_base；
   骑手齐 θ_eff==θ_base；α 越大越严；
5. P13 扫描可复算：r28_threshold_scan.json 中 medium_peak 最优 θ=1.0、
   low_peak 最优 θ=1.5、high_peak 对阈值免疫（所有 θ 结果相同）；
6. 数据完整性：r28_results.json 6 情景齐备，CSV 行数一致。

全部输出 [O]；阈值/状态依赖参数 [S]。标准库 only。
"""

from __future__ import annotations

import importlib.util
import json
import math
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


def _equiv(a, b, label, lines, scenario, keys):
    ok = True
    for key in keys:
        va = a["summary"].get(key, a["summary"]["treatment"].get(key))
        vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
        if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
            if abs(float(va) - float(vb)) >= 1e-9:
                ok = False
                lines.append(f"  [FAIL] {scenario.name} {key}: {va} vs {vb}")
    for ra, rb in zip(a["orders"], b["orders"]):
        for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                    "inserted", "wait_insert", "insert_attempts",
                    "assigned_at", "cancelled"):
            if ra[key] != rb[key]:
                ok = False
                lines.append(f"  [FAIL] {scenario.name} 行级 {ra['order_id']} {key}")
    return ok


def check_anchor_a(r24, r28) -> list[str]:
    """pred_min_load=inf 且 load_lookahead=0 == R24(False)：3 seed × 6 情景。"""
    lines = []
    common = _common()
    keys = ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
            "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate")
    ok = True
    for seed in (20260909, 20260910, 20260911):
        for scenario in r28.SCENARIOS:
            a = r24.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=False, **common)
            b = r28.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, pred_min_load=math.inf,
                                 load_lookahead=0.0, weight_mode="time",
                                 threshold_mode="fixed", **common)
            if not _equiv(a, b, "A", lines, scenario, keys):
                ok = False
    lines.insert(0, ("[PASS] 锚点A (inf,0) == R24(False) == R23 (3 seed × 6 情景逐订单)"
                     if ok else "[FAIL] 锚点A 破坏"))
    return lines


def check_anchor_b(r24, r28) -> list[str]:
    """pred_min_load=0 == R24(True)：3 seed × 6 情景。"""
    lines = []
    common = _common()
    keys = ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
            "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate")
    ok = True
    for seed in (20260909, 20260910, 20260911):
        for scenario in r28.SCENARIOS:
            a = r24.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, **common)
            b = r28.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, pred_min_load=0.0,
                                 weight_mode="time", threshold_mode="fixed",
                                 **common)
            if not _equiv(a, b, "B", lines, scenario, keys):
                ok = False
    lines.insert(0, ("[PASS] 锚点B (0) == R24(True) (3 seed × 6 情景逐订单)"
                     if ok else "[FAIL] 锚点B 破坏"))
    return lines


def check_anchor_e(r27, r28) -> list[str]:
    """threshold_mode="fixed" 且 pred_min_load=1.0 == R27：3 seed × 6 情景。"""
    lines = []
    common = _common()
    keys = ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
            "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate")
    ok = True
    for seed in (20260909, 20260910, 20260911):
        for scenario in r28.SCENARIOS:
            a = r27.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, pred_min_load=1.0,
                                 load_lookahead=6.0, weight_mode="time",
                                 **common)
            b = r28.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, pred_min_load=1.0,
                                 load_lookahead=6.0, weight_mode="time",
                                 threshold_mode="fixed", **common)
            if not _equiv(a, b, "E", lines, scenario, keys):
                ok = False
    lines.insert(0, ("[PASS] 锚点E (fixed==R27) (3 seed × 6 情景逐订单)"
                     if ok else "[FAIL] 锚点E 破坏"))
    return lines


def check_theta_semantics(r28) -> list[str]:
    """_effective_threshold 语义：fixed/state/α 正确。"""
    lines = []
    ok = True
    if abs(r28._effective_threshold(1.0, 8, 8, 1.0, "fixed", 0.5) - 1.0) > 1e-9:
        ok = False
        lines.append("  [FAIL] fixed 模式 θ_eff 应 == pred_min_load")
    thr_strict = r28._effective_threshold(1.0, 4, 8, 1.0, "state", 0.5)
    if not (thr_strict > 1.0):
        ok = False
        lines.append(f"  [FAIL] state 且骑手少(4<8) θ_eff 应>1.0: {thr_strict}")
    if abs(r28._effective_threshold(1.0, 8, 8, 1.0, "state", 0.5) - 1.0) > 1e-9:
        ok = False
        lines.append("  [FAIL] state 且骑手齐(8==8) θ_eff 应==1.0")
    if not (r28._effective_threshold(1.0, 4, 8, 1.0, "state", 2.0) > thr_strict):
        ok = False
        lines.append("  [FAIL] α 越大 θ_eff 应越高")
    lines.insert(0, ("[PASS] _effective_threshold 语义（fixed/state/α 正确）"
                     if ok else "[FAIL] θ_eff 语义异常"))
    return lines


def check_p13_scan() -> list[str]:
    """P13 扫描可复算：最优阈值随情景变；high_peak 阈值免疫。"""
    lines = []
    d = json.loads(Path("r28_threshold_scan.json").read_text(encoding="utf-8"))
    ok = True
    by = {row["pred_min_load"]: row["by_scenario"] for row in d["scan"]}
    # medium_peak：θ=1.0 提速应 > θ=0.5 和 θ=1.5（1.0 是最优）
    mp = by[1.0]["medium_peak"]["speedup_mean"]
    if not (mp > by[0.5]["medium_peak"]["speedup_mean"] and
            mp > by[1.5]["medium_peak"]["speedup_mean"]):
        ok = False
        lines.append(f"  [FAIL] medium_peak θ=1.0 应是最优: {mp}")
    # high_peak：所有 θ 结果应相同（阈值免疫）
    hp_vals = {by[t]["high_peak"]["speedup_mean"] for t in by}
    if len(hp_vals) > 1:
        ok = False
        lines.append(f"  [FAIL] high_peak 应对阈值免疫: {hp_vals}")
    # low_peak：θ=1.5 提速应 > θ=1.0（不同情景最优不同）
    lp15 = by[1.5]["low_peak"]["speedup_mean"]
    if not (lp15 > by[1.0]["low_peak"]["speedup_mean"]):
        ok = False
        lines.append(f"  [FAIL] low_peak θ=1.5 应优于 θ=1.0: {lp15}")
    lines.insert(0, ("[PASS] P13 扫描可复算（最优阈值随情景变；high_peak 阈值免疫）"
                     if ok else "[FAIL] P13 扫描异常"))
    return lines


def check_data_completeness() -> list[str]:
    """数据完整性：6 情景齐备，CSV 行数一致。"""
    lines = []
    d = json.loads(Path("r28_results.json").read_text(encoding="utf-8"))
    ok = True
    if len(d["results"]) != 6:
        ok = False
        lines.append(f"  [FAIL] 情景数 {len(d['results'])} != 6")
    total_orders = sum(len(r["orders"]) for r in d["results"])
    csv_lines = len(Path("r28_results.csv").read_text(encoding="utf-8").splitlines())
    if csv_lines != total_orders + 1:
        ok = False
        lines.append(f"  [FAIL] CSV 行数 {csv_lines} != orders {total_orders}+1")
    lines.insert(0, ("[PASS] 数据完整（6 情景；CSV 行数一致）"
                     if ok else "[FAIL] 数据不完整"))
    return lines


def main() -> None:
    print("== R28 复现审查 ==")
    r24 = _load("r24_forward_waiting", "r24_forward_waiting.py")
    r27 = _load("r27_time_weighted", "r27_time_weighted.py")
    r28 = _load("r28_threshold_opt", "r28_threshold_opt.py")
    checks = [
        ("锚点A (inf,0) == R24(False) == R23", check_anchor_a(r24, r28)),
        ("锚点B (0) == R24(True)", check_anchor_b(r24, r28)),
        ("锚点E (fixed) == R27", check_anchor_e(r27, r28)),
        ("_effective_threshold 语义", check_theta_semantics(r28)),
        ("P13 扫描可复算", check_p13_scan()),
        ("数据完整性", check_data_completeness()),
    ]
    failed = 0
    for title, lines in checks:
        print(f"\n== {title} ==")
        for line in lines:
            print(line)
            if line.startswith("[FAIL]"):
                failed += 1
    print()
    if failed:
        print(f"REVIEW FAILED: {failed} 项失败")
        raise SystemExit(1)
    print("REVIEW PASSED: all R28 checks")


if __name__ == "__main__":
    main()
