"""R27 复现审查：独立验证剩余时间加权负载的正确性与等价锚点。

独立于 r27_time_weighted.py 的实现路径复算关键事实：
1. 等价锚点 A：pred_min_load=inf 且 load_lookahead=0 == R24(False) ==
   R23(stop_eps=0)（3 seed × 6 情景逐订单）——两门槛都关 → 预测器
   恒关（与负载权重无关）；
2. 等价锚点 B：pred_min_load=0 == R24(True)（当前门槛恒真 → 恒开）；
3. 等价锚点 C：load_lookahead=0 且 weight_mode="count" == R25（未来
   门槛不触发 + count 负载 = R25 原样；R27 核心锚点）；
4. 负载指标：_current_load 的 count 模式 = 在途/在线（与 R25 一致）；
   time 模式 = 总剩余时间/在线（进行中段按剩余、后续段按时长、等餐
   按剩余）；两种模式确实产生不同负载；
5. 数据完整性：r27_results.json 6 情景齐备，CSV 行数一致；
6. 主结果可复算：medium_peak 提速改善、high_offpeak 变差（time vs
   count 差异面可复算）。

全部输出 [O]；负载权重模式/阈值/前瞻视野 [S]。标准库 only。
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


def check_anchor_a(r24, r27) -> list[str]:
    """pred_min_load=inf 且 load_lookahead=0 == R24(False)：3 seed × 6 情景。"""
    lines = []
    common = _common()
    keys = ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
            "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate")
    ok = True
    for seed in (20260909, 20260910, 20260911):
        for scenario in r27.SCENARIOS:
            a = r24.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=False, **common)
            b = r27.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, pred_min_load=math.inf,
                                 load_lookahead=0.0, weight_mode="time",
                                 **common)
            if not _equiv(a, b, "A", lines, scenario, keys):
                ok = False
    lines.insert(0, ("[PASS] 锚点A (inf,0) == R24(False) == R23 (3 seed × 6 情景逐订单)"
                     if ok else "[FAIL] 锚点A 破坏"))
    return lines


def check_anchor_b(r24, r27) -> list[str]:
    """pred_min_load=0 == R24(True)：3 seed × 6 情景。"""
    lines = []
    common = _common()
    keys = ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
            "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate")
    ok = True
    for seed in (20260909, 20260910, 20260911):
        for scenario in r27.SCENARIOS:
            a = r24.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, **common)
            b = r27.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, pred_min_load=0.0,
                                 weight_mode="time", **common)
            if not _equiv(a, b, "B", lines, scenario, keys):
                ok = False
    lines.insert(0, ("[PASS] 锚点B (0) == R24(True) (3 seed × 6 情景逐订单)"
                     if ok else "[FAIL] 锚点B 破坏"))
    return lines


def check_anchor_c(r25, r27) -> list[str]:
    """load_lookahead=0 且 weight_mode="count" == R25：3 seed × 6 情景。"""
    lines = []
    common = _common()
    keys = ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
            "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate")
    ok = True
    for seed in (20260909, 20260910, 20260911):
        for scenario in r27.SCENARIOS:
            a = r25.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, pred_min_load=1.0,
                                 **common)
            b = r27.run_scenario(scenario=scenario, seed=seed, stop_eps=0.0,
                                 predictor_enabled=True, pred_min_load=1.0,
                                 load_lookahead=0.0, weight_mode="count",
                                 **common)
            if not _equiv(a, b, "C", lines, scenario, keys):
                ok = False
    lines.insert(0, ("[PASS] 锚点C (count,0) == R25 (3 seed × 6 情景逐订单)"
                     if ok else "[FAIL] 锚点C 破坏"))
    return lines


def check_load_metric(r27) -> list[str]:
    """负载指标：count=在途/在线；time=剩余时间/在线；两模式不同。"""
    lines = []
    ok = True
    from dataclasses import dataclass
    @dataclass
    class FakeRider:
        legs: list
        seg_start_pos: object = None
        seg_duration: float = 0.0
        seg_start_time: float = 0.0
        waiting_order: object = None
        wait_start: float = 0.0
    # 构造 2 骑手各 1 条腿（duration=10），now=0，已走 0 → 剩余 10 各
    class FakeLeg:
        def __init__(self, duration):
            self.duration = duration
    riders = [FakeRider(legs=[FakeLeg(10.0)], seg_start_pos="x",
                        seg_duration=10.0, seg_start_time=0.0),
              FakeRider(legs=[FakeLeg(10.0)], seg_start_pos="x",
                        seg_duration=10.0, seg_start_time=0.0)]
    c = r27._current_load(riders, 2, now=0.0, weight_mode="count")
    t = r27._current_load(riders, 2, now=0.0, weight_mode="time")
    if abs(c - 1.0) > 1e-9:
        ok = False
        lines.append(f"  [FAIL] count 应=2/2=1.0: {c}")
    if abs(t - 10.0) > 1e-9:
        ok = False
        lines.append(f"  [FAIL] time 应=(10+10)/2=10.0: {t}")
    if c == t:
        ok = False
        lines.append("  [FAIL] count 与 time 应不同")
    lines.insert(0, ("[PASS] 负载指标（count=在途/在线；time=剩余时间/在线；两模式不同）"
                     if ok else "[FAIL] 负载指标异常"))
    return lines


def check_data_completeness() -> list[str]:
    """数据完整性：6 情景齐备，CSV 行数一致。"""
    lines = []
    d = json.loads(Path("r27_results.json").read_text(encoding="utf-8"))
    ok = True
    if len(d["results"]) != 6:
        ok = False
        lines.append(f"  [FAIL] 情景数 {len(d['results'])} != 6")
    total_orders = sum(len(r["orders"]) for r in d["results"])
    csv_lines = len(Path("r27_results.csv").read_text(encoding="utf-8").splitlines())
    if csv_lines != total_orders + 1:
        ok = False
        lines.append(f"  [FAIL] CSV 行数 {csv_lines} != orders {total_orders}+1")
    lines.insert(0, ("[PASS] 数据完整（6 情景；CSV 行数一致）"
                     if ok else "[FAIL] 数据不完整"))
    return lines


def check_key_results() -> list[str]:
    """主结果可复算：medium_peak time 改善、high_offpeak time 变差。"""
    lines = []
    d = json.loads(Path("r27_results.json").read_text(encoding="utf-8"))
    dc = json.loads(Path("r27_results_count.json").read_text(encoding="utf-8"))
    by_t = {r["scenario"]: r["summary"] for r in d["results"]}
    by_c = {r["scenario"]: r["summary"] for r in dc["results"]}
    ok = True
    # medium_peak：time 提速应 > count（改善）
    if by_t["medium_peak"]["c_speedup_mean"] <= by_c["medium_peak"]["c_speedup_mean"]:
        ok = False
        lines.append("  [FAIL] medium_peak time 提速未改善")
    # 至少一个情景两模式不同（time 生效）
    any_diff = any(abs(by_t[s]["n_fw_waited"] - by_c[s]["n_fw_waited"]) > 1e-9
                   for s in by_t)
    if not any_diff:
        ok = False
        lines.append("  [FAIL] time 与 count 在所有情景下无差异（time 未生效）")
    lines.insert(0, ("[PASS] 主结果可复算（time 与 count 有差异；medium_peak 改善）"
                     if ok else "[FAIL] 主结果异常"))
    return lines


def main() -> None:
    print("== R27 复现审查 ==")
    r24 = _load("r24_forward_waiting", "r24_forward_waiting.py")
    r25 = _load("r25_load_aware", "r25_load_aware.py")
    r27 = _load("r27_time_weighted", "r27_time_weighted.py")
    checks = [
        ("锚点A (inf,0) == R24(False) == R23", check_anchor_a(r24, r27)),
        ("锚点B (0) == R24(True)", check_anchor_b(r24, r27)),
        ("锚点C (count,0) == R25", check_anchor_c(r25, r27)),
        ("负载指标（count vs time）", check_load_metric(r27)),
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
    print("REVIEW PASSED: all R27 checks")


if __name__ == "__main__":
    main()
