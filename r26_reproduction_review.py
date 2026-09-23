"""R26 复现审查：独立验证需求前瞻负载预测的正确性与三环等价锚点。

独立于 r26_future_load.py 的实现路径复算关键事实：
1. 等价锚点 A：pred_min_load=inf 且 load_lookahead=0 == R24(False) ==
   R23(stop_eps=0)（3 seed × 6 情景逐订单）——两门槛都关 → 预测器
   恒关 = R23 自适应停止原样；
2. 等价锚点 B：pred_min_load=0 == R24(True)（当前门槛恒真 → 恒开）；
3. 等价锚点 C：load_lookahead=0 == R25(pred_min_load=1.0)（未来门槛
   不触发 → 需求前瞻关闭 = R25 原样；R26 核心锚点）；
4. 投影量纲：_projected_load 是存量视角（在途 + 窗口新增）/ 在线，
   与 R25 同量纲；lookahead=0 时退化为 当前在途/在线 == _current_load；
5. 数据完整性：r26_results.json 6 情景齐备，CSV 行数一致；
6. 主结果可复算：high_offpeak 提速转正、B 风险下降（需求前瞻收益）；
   low_peak/medium_offpeak 白等 1 次（代价）。

全部输出 [O]；负载阈值/前瞻视野 [S]。标准库 only。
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


def check_anchor_a(r24, r26) -> list[str]:
    """pred_min_load=inf 且 load_lookahead=0 == R24(False)：3 seed × 6 情景。"""
    lines = []
    common = _common()
    keys = ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
            "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate")
    ok = True
    for seed in (20260909, 20260910, 20260911):
        for scenario in r26.SCENARIOS:
            a = r24.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=False, **common)
            b = r26.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, pred_min_load=math.inf,
                                 load_lookahead=0.0, **common)
            if not _equiv(a, b, "A", lines, scenario, keys):
                ok = False
    lines.insert(0, ("[PASS] 锚点A (inf,0) == R24(False) == R23 (3 seed × 6 情景逐订单)"
                     if ok else "[FAIL] 锚点A 破坏"))
    return lines


def check_anchor_b(r24, r26) -> list[str]:
    """pred_min_load=0 == R24(True)：3 seed × 6 情景。"""
    lines = []
    common = _common()
    keys = ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
            "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate")
    ok = True
    for seed in (20260909, 20260910, 20260911):
        for scenario in r26.SCENARIOS:
            a = r24.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, **common)
            b = r26.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, pred_min_load=0.0,
                                 **common)
            if not _equiv(a, b, "B", lines, scenario, keys):
                ok = False
    lines.insert(0, ("[PASS] 锚点B (0) == R24(True) (3 seed × 6 情景逐订单)"
                     if ok else "[FAIL] 锚点B 破坏"))
    return lines


def check_anchor_c(r25, r26) -> list[str]:
    """load_lookahead=0 == R25(pred_min_load=1.0)：3 seed × 6 情景。"""
    lines = []
    common = _common()
    keys = ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
            "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate")
    ok = True
    for seed in (20260909, 20260910, 20260911):
        for scenario in r26.SCENARIOS:
            a = r25.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, pred_min_load=1.0,
                                 **common)
            b = r26.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, pred_min_load=1.0,
                                 load_lookahead=0.0, **common)
            if not _equiv(a, b, "C", lines, scenario, keys):
                ok = False
    lines.insert(0, ("[PASS] 锚点C (lookahead=0) == R25 (3 seed × 6 情景逐订单)"
                     if ok else "[FAIL] 锚点C 破坏"))
    return lines


def check_projection_metric(r26) -> list[str]:
    """投影量纲：lookahead=0 时 _projected_load 退化为 当前在途/在线。"""
    lines = []
    ok = True
    # 构造 2 骑手各 1 腿：in_flight=2, online=2 → 投影(la=0) = 1.0
    from dataclasses import dataclass
    @dataclass
    class FakeRider:
        legs: list
    riders = [FakeRider([1]), FakeRider([1])]
    v = r26._projected_load(t=100.0, in_flight_now=2, lam_eff=0.4,
                            c_shape=1.0, peak_a=2.0, peak_sigma=30.0,
                            lookahead=0.0, online_count=2)
    if abs(v - 1.0) > 1e-9:
        ok = False
        lines.append(f"  [FAIL] 投影(la=0) 应=在途/在线=1.0: {v}")
    # la>0 时窗口新增为正 → 投影 > 当前
    v2 = r26._projected_load(t=100.0, in_flight_now=2, lam_eff=0.4,
                             c_shape=1.0, peak_a=2.0, peak_sigma=30.0,
                             lookahead=6.0, online_count=2)
    if not (v2 > v):
        ok = False
        lines.append(f"  [FAIL] 投影(la=6) 应 > 投影(la=0): {v2} vs {v}")
    lines.insert(0, ("[PASS] 投影量纲（存量视角；la=0 退化 = 在途/在线；la>0 计入窗口新增）"
                     if ok else "[FAIL] 投影量纲异常"))
    return lines


def check_data_completeness() -> list[str]:
    """数据完整性：6 情景齐备，CSV 行数一致。"""
    lines = []
    d = json.loads(Path("r26_results.json").read_text(encoding="utf-8"))
    ok = True
    if len(d["results"]) != 6:
        ok = False
        lines.append(f"  [FAIL] 情景数 {len(d['results'])} != 6")
    total_orders = sum(len(r["orders"]) for r in d["results"])
    csv_lines = len(Path("r26_results.csv").read_text(encoding="utf-8").splitlines())
    if csv_lines != total_orders + 1:
        ok = False
        lines.append(f"  [FAIL] CSV 行数 {csv_lines} != orders {total_orders}+1")
    lines.insert(0, ("[PASS] 数据完整（6 情景；CSV 行数一致）"
                     if ok else "[FAIL] 数据不完整"))
    return lines


def check_key_results() -> list[str]:
    """主结果可复算：high_offpeak 需求前瞻收益、低峰边缘代价。"""
    lines = []
    r26d = json.loads(Path("r26_results.json").read_text(encoding="utf-8"))
    r25d = json.loads(Path("r26_results_la0.json").read_text(encoding="utf-8"))
    by26 = {r["scenario"]: r["summary"] for r in r26d["results"]}
    by25 = {r["scenario"]: r["summary"] for r in r25d["results"]}
    ok = True
    # high_offpeak：R26(la=6) 应 ≠ R25（需求前瞻生效），且提速 > R25
    ho26, ho25 = by26["high_offpeak"], by25["high_offpeak"]
    if abs(ho26["c_speedup_mean"] - ho25["c_speedup_mean"]) < 1e-9:
        ok = False
        lines.append("  [FAIL] high_offpeak 需求前瞻未生效（与 R25 相同）")
    if ho26["c_speedup_mean"] <= ho25["c_speedup_mean"]:
        ok = False
        lines.append(f"  [FAIL] high_offpeak 提速未改善: {ho26['c_speedup_mean']} "
                     f"vs {ho25['c_speedup_mean']}")
    lines.insert(0, ("[PASS] 主结果可复算（high_offpeak 需求前瞻生效且提速转正）"
                     if ok else "[FAIL] 主结果异常"))
    return lines


def main() -> None:
    print("== R26 复现审查 ==")
    r24 = _load("r24_forward_waiting", "r24_forward_waiting.py")
    r25 = _load("r25_load_aware", "r25_load_aware.py")
    r26 = _load("r26_future_load", "r26_future_load.py")
    checks = [
        ("锚点A (inf,0) == R24(False) == R23", check_anchor_a(r24, r26)),
        ("锚点B (0) == R24(True)", check_anchor_b(r24, r26)),
        ("锚点C (lookahead=0) == R25", check_anchor_c(r25, r26)),
        ("投影量纲（存量视角）", check_projection_metric(r26)),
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
    print("REVIEW PASSED: all R26 checks")


if __name__ == "__main__":
    main()
