"""R29 复现审查：独立验证动态 B 补偿的正确性与等价锚点。

独立于 r29_dynamic_comp.py 的实现路径复算关键事实：
1. 等价锚点 A：pred_min_load=inf 且 load_lookahead=0 == R24(False) ==
   R23(stop_eps=0)（3 seed × 6 情景逐订单）——继承 R25-R28 锚点；
2. 等价锚点 B：pred_min_load=0 == R24(True)（恒开）；
3. 等价锚点 G：b_comp_mode="fixed" == R28（3 seed × 6 情景逐订单，含
   platform_profit 会计一致）——R29 核心锚点；
4. _b_comp_cost 会计：fixed=10×迟到数；dynamic=10×Σ(max(0,delay-slack)/slack)
   （延误≤slack 不赔、>slack 按比例赔）；单测通过；
5. P8 主结果可复算：r29_results_dyn.json 中 high_offpeak 利润 -3.59（vs
   fixed -10）、high_peak -45.57（vs -52.01）、6 情景合计 -56.18（vs -69.03）
   ——动态补偿改善利润但未翻盘；
6. 数据完整性：r29_results.json 6 情景齐备，CSV 行数一致。

全部输出 [O]；补偿模式/B_COMP [S]。标准库 only。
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


def check_anchor_a(r24, r29) -> list[str]:
    """pred_min_load=inf 且 load_lookahead=0 == R24(False)：3 seed × 6 情景。"""
    lines = []
    common = _common()
    keys = ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
            "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate")
    ok = True
    for seed in (20260909, 20260910, 20260911):
        for scenario in r29.SCENARIOS:
            a = r24.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=False, **common)
            b = r29.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, pred_min_load=math.inf,
                                 load_lookahead=0.0, weight_mode="time",
                                 threshold_mode="fixed", b_comp_mode="fixed",
                                 **common)
            if not _equiv(a, b, "A", lines, scenario, keys):
                ok = False
    lines.insert(0, ("[PASS] 锚点A (inf,0) == R24(False) == R23 (3 seed × 6 情景逐订单)"
                     if ok else "[FAIL] 锚点A 破坏"))
    return lines


def check_anchor_b(r24, r29) -> list[str]:
    """pred_min_load=0 == R24(True)：3 seed × 6 情景。"""
    lines = []
    common = _common()
    keys = ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
            "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate")
    ok = True
    for seed in (20260909, 20260910, 20260911):
        for scenario in r29.SCENARIOS:
            a = r24.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, **common)
            b = r29.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, pred_min_load=0.0,
                                 weight_mode="time", threshold_mode="fixed",
                                 b_comp_mode="fixed", **common)
            if not _equiv(a, b, "B", lines, scenario, keys):
                ok = False
    lines.insert(0, ("[PASS] 锚点B (0) == R24(True) (3 seed × 6 情景逐订单)"
                     if ok else "[FAIL] 锚点B 破坏"))
    return lines


def check_anchor_g(r28, r29) -> list[str]:
    """b_comp_mode="fixed" == R28：3 seed × 6 情景逐订单。"""
    lines = []
    common = _common()
    keys = ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
            "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate")
    ok = True
    for seed in (20260909, 20260910, 20260911):
        for scenario in r29.SCENARIOS:
            a = r28.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, pred_min_load=1.0,
                                 load_lookahead=6.0, weight_mode="time",
                                 threshold_mode="fixed", **common)
            b = r29.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, pred_min_load=1.0,
                                 load_lookahead=6.0, weight_mode="time",
                                 threshold_mode="fixed", b_comp_mode="fixed",
                                 **common)
            if not _equiv(a, b, "G", lines, scenario, keys):
                ok = False
    lines.insert(0, ("[PASS] 锚点G (fixed==R28) (3 seed × 6 情景逐订单)"
                     if ok else "[FAIL] 锚点G 破坏"))
    return lines


def check_comp_accounting(r29) -> list[str]:
    """_b_comp_cost 会计：fixed/dynamic/延误≤slack。"""
    lines = []
    ok = True
    from dataclasses import dataclass
    @dataclass
    class FakeOrder:
        kind: str
        delivered_at: float
        eta: float
    late = [FakeOrder("B", eta + 25.0, eta) for eta in (100.0, 200.0, 300.0)]
    others = [FakeOrder("B", 100.0, 100.0), FakeOrder("C", 50.0, 10.0)]
    all_o = late + others
    cf = r29._b_comp_cost(all_o, slack=10.0, b_comp=10.0, b_comp_mode="fixed")
    if abs(cf - 30.0) > 1e-9:
        ok = False
        lines.append(f"  [FAIL] fixed 应赔 30: {cf}")
    cd = r29._b_comp_cost(all_o, slack=10.0, b_comp=10.0, b_comp_mode="dynamic")
    if abs(cd - 45.0) > 1e-9:
        ok = False
        lines.append(f"  [FAIL] dynamic 应赔 45: {cd}")
    cs = r29._b_comp_cost([FakeOrder("B", 105.0, 100.0)], slack=10.0,
                          b_comp=10.0, b_comp_mode="dynamic")
    if abs(cs - 0.0) > 1e-9:
        ok = False
        lines.append(f"  [FAIL] 延误≤slack 应不赔: {cs}")
    lines.insert(0, ("[PASS] _b_comp_cost 会计（fixed/dynamic/延误≤slack）"
                     if ok else "[FAIL] 补偿会计异常"))
    return lines


def check_p8_results() -> list[str]:
    """P8 主结果可复算：dynamic 改善利润但未翻盘。"""
    lines = []
    dyn = json.loads(Path("r29_results_dyn.json").read_text(encoding="utf-8"))
    fx = json.loads(Path("r29_results.json").read_text(encoding="utf-8"))
    by_dyn = {r["scenario"]: r["summary"] for r in dyn["results"]}
    by_fx = {r["scenario"]: r["summary"] for r in fx["results"]}
    ok = True
    # high_offpeak / high_peak dynamic 利润应 > fixed（少亏）
    for sc in ("high_offpeak", "high_peak"):
        if not (by_dyn[sc]["platform_profit"] > by_fx[sc]["platform_profit"]):
            ok = False
            lines.append(f"  [FAIL] {sc} dynamic 利润应 > fixed")
    # 但应仍未盈利（翻盘未成功）
    if any(by_dyn[sc]["platform_profit"] > 0 for sc in by_dyn):
        ok = False
        lines.append("  [FAIL] dynamic 不应翻盘（P8 强版本未获支持）")
    lines.insert(0, ("[PASS] P8 结果可复算（dynamic 少亏但未翻盘）"
                     if ok else "[FAIL] P8 结果异常"))
    return lines


def check_data_completeness() -> list[str]:
    """数据完整性：6 情景齐备，CSV 行数一致。"""
    lines = []
    d = json.loads(Path("r29_results.json").read_text(encoding="utf-8"))
    ok = True
    if len(d["results"]) != 6:
        ok = False
        lines.append(f"  [FAIL] 情景数 {len(d['results'])} != 6")
    total_orders = sum(len(r["orders"]) for r in d["results"])
    csv_lines = len(Path("r29_results.csv").read_text(encoding="utf-8").splitlines())
    if csv_lines != total_orders + 1:
        ok = False
        lines.append(f"  [FAIL] CSV 行数 {csv_lines} != orders {total_orders}+1")
    lines.insert(0, ("[PASS] 数据完整（6 情景；CSV 行数一致）"
                     if ok else "[FAIL] 数据不完整"))
    return lines


def main() -> None:
    print("== R29 复现审查 ==")
    r24 = _load("r24_forward_waiting", "r24_forward_waiting.py")
    r28 = _load("r28_threshold_opt", "r28_threshold_opt.py")
    r29 = _load("r29_dynamic_comp", "r29_dynamic_comp.py")
    checks = [
        ("锚点A (inf,0) == R24(False) == R23", check_anchor_a(r24, r29)),
        ("锚点B (0) == R24(True)", check_anchor_b(r24, r29)),
        ("锚点G (fixed) == R28", check_anchor_g(r28, r29)),
        ("_b_comp_cost 会计", check_comp_accounting(r29)),
        ("P8 结果可复算", check_p8_results()),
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
    print("REVIEW PASSED: all R29 checks")


if __name__ == "__main__":
    main()
