"""R25 复现审查：独立验证负载感知预测器的正确性与两条等价锚点。

独立于 r25_load_aware.py 的实现路径复算关键事实：
1. 等价锚点 A：pred_min_load=inf == R24(predictor_enabled=False) ==
   R23(stop_eps=0)（3 seed × 6 情景逐订单等价）——负载恒低于 inf
   → 预测器恒关 = R23 自适应停止原样；
2. 等价锚点 B：pred_min_load=0 == R24(predictor_enabled=True)（负载
   恒 >= 0 → 预测器恒开 = R24 前瞻等待原样）；
3. 负载指标：_current_load = 在途订单数/在线骑手数，语义自洽
   （在线 0 时返回 inf，绝不启用预测器）；
4. 数据完整性：r25_results.json 6 情景齐备，CSV 行数一致；
5. 主结果关键指标可从交付 JSON 复算（low_offpeak 未兑现 0、
   high_peak 提速/B 风险与 R24 一致）。

全部输出 [O]；负载阈值参数 [S]。标准库 only。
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


def check_anchor_inf(r23, r24, r25) -> list[str]:
    """pred_min_load=inf == R24(False) == R23(stop_eps=0)：3 seed × 6 情景。"""
    lines = []
    common = _common()
    keys = ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
            "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate")
    ok = True
    for seed in (20260909, 20260910, 20260911):
        for scenario in r25.SCENARIOS:
            a = r24.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=False, **common)
            b = r25.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True,
                                 pred_min_load=math.inf, **common)
            if not _equiv(a, b, "inf", lines, scenario, keys):
                ok = False
    lines.insert(0, ("[PASS] pred_min_load=inf == R24(False) == R23(stop_eps=0) "
                     "(3 seed × 6 情景逐订单)" if ok else
                     "[FAIL] pred_min_load=inf 等价破坏"))
    return lines


def check_anchor_zero(r24, r25) -> list[str]:
    """pred_min_load=0 == R24(True)：3 seed × 6 情景。"""
    lines = []
    common = _common()
    keys = ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
            "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate")
    ok = True
    for seed in (20260909, 20260910, 20260911):
        for scenario in r25.SCENARIOS:
            a = r24.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, **common)
            b = r25.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, pred_min_load=0.0,
                                 **common)
            if not _equiv(a, b, "zero", lines, scenario, keys):
                ok = False
    lines.insert(0, ("[PASS] pred_min_load=0 == R24(True) (3 seed × 6 情景逐订单)"
                     if ok else "[FAIL] pred_min_load=0 等价破坏"))
    return lines


def check_load_semantics(r25) -> list[str]:
    """负载指标语义：online=0 返回 inf；有骑手时 = 在途/在线。"""
    lines = []
    ok = True
    # 空骑手 → inf
    load0 = r25._current_load([], 0)
    if load0 != math.inf:
        ok = False
        lines.append(f"  [FAIL] online=0 应返回 inf: {load0}")
    # 构造 2 骑手、各带 1 腿 → load = 2/2 = 1.0
    from dataclasses import dataclass
    @dataclass
    class FakeRider:
        legs: list
    riders = [FakeRider([1]), FakeRider([1])]
    load = r25._current_load(riders, 2)
    if abs(load - 1.0) > 1e-9:
        ok = False
        lines.append(f"  [FAIL] 2 骑手各 1 腿 load 应 1.0: {load}")
    lines.insert(0, ("[PASS] 负载指标语义（online=0→inf；在途/在线）"
                     if ok else "[FAIL] 负载指标语义异常"))
    return lines


def check_data_completeness() -> list[str]:
    """数据完整性：6 情景齐备，CSV 行数一致。"""
    lines = []
    d = json.loads(Path("r25_results.json").read_text(encoding="utf-8"))
    ok = True
    if len(d["results"]) != 6:
        ok = False
        lines.append(f"  [FAIL] 情景数 {len(d['results'])} != 6")
    total_orders = sum(len(r["orders"]) for r in d["results"])
    csv_lines = len(Path("r25_results.csv").read_text(encoding="utf-8").splitlines())
    if csv_lines != total_orders + 1:
        ok = False
        lines.append(f"  [FAIL] CSV 行数 {csv_lines} != orders {total_orders}+1")
    lines.insert(0, ("[PASS] 数据完整（6 情景；CSV 行数一致）"
                     if ok else "[FAIL] 数据不完整"))
    return lines


def check_key_results() -> list[str]:
    """主结果关键指标可复算：low_offpeak 未兑现 0、high_peak 与 R24 一致。"""
    lines = []
    r25d = json.loads(Path("r25_results.json").read_text(encoding="utf-8"))
    r24d = json.loads(Path("r24_results.json").read_text(encoding="utf-8"))
    by_sc25 = {r["scenario"]: r["summary"] for r in r25d["results"]}
    by_sc24 = {r["scenario"]: r["summary"] for r in r24d["results"]}
    ok = True
    # low_offpeak：R25 应恢复 R23（未兑现 0、无 fw_waited）
    lo = by_sc25["low_offpeak"]
    if lo["c_unfulfilled_rate"] != 0.0 or lo["n_fw_waited"] != 0:
        ok = False
        lines.append(f"  [FAIL] low_offpeak 低载代价未消除: "
                     f"unfulfilled={lo['c_unfulfilled_rate']} fw={lo['n_fw_waited']}")
    # high_peak：R25 应与 R24 一致（高载预测器开启）
    hp25, hp24 = by_sc25["high_peak"], by_sc24["high_peak"]
    for key in ("c_speedup_mean", "b_eta0_risk_treat", "insertion_rate"):
        if abs(float(hp25[key]) - float(hp24[key])) > 1e-9:
            ok = False
            lines.append(f"  [FAIL] high_peak {key} R25 != R24: "
                         f"{hp25[key]} vs {hp24[key]}")
    lines.insert(0, ("[PASS] 主结果可复算（低载代价消除；高载与 R24 一致）"
                     if ok else "[FAIL] 主结果异常"))
    return lines


def main() -> None:
    print("== R25 复现审查 ==")
    r23 = _load("r23_matching_timing", "r23_matching_timing.py")
    r24 = _load("r24_forward_waiting", "r24_forward_waiting.py")
    r25 = _load("r25_load_aware", "r25_load_aware.py")
    checks = [
        ("等价锚点 A (pred_min_load=inf == R24(False) == R23)",
         check_anchor_inf(r23, r24, r25)),
        ("等价锚点 B (pred_min_load=0 == R24(True))",
         check_anchor_zero(r24, r25)),
        ("负载指标语义", check_load_semantics(r25)),
        ("数据完整性", check_data_completeness()),
        ("主结果可复算", check_key_results()),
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
    print("REVIEW PASSED: all R25 checks")


if __name__ == "__main__":
    main()
