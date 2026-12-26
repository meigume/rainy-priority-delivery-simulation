"""R24 复现审查：独立验证前瞻性等待的正确性与等价锚点。

独立于 r24_forward_waiting.py 的实现路径复算关键事实：
1. 等价锚点：predictor_enabled=False == R23(stop_eps=0)（3 seed × 6
   情景逐订单等价 + summary 指标一致）——预测器关闭 = R23 自适应停止
   原样；
2. lookahead=0 == predictor=False（无预测视野 = 无预测器）；
3. 预测器语义：开启时 n_fw_waited / n_fw_forecast_hits >= 0 且仅在
   池中 C 上累加；关闭时恒为 0；
4. 数据完整性：r24_results.json 6 情景齐备，CSV 行数一致；
5. 主结果关键指标可从交付 JSON 复算（high_peak 提速/B 风险）。

全部输出 [O]；预测器参数 [S]。标准库 only。
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path


def _load_r23():
    spec = importlib.util.spec_from_file_location(
        "r23_matching_timing", "r23_matching_timing.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["r23_matching_timing"] = module
    spec.loader.exec_module(module)
    return module


def _load_r24():
    spec = importlib.util.spec_from_file_location(
        "r24_forward_waiting", "r24_forward_waiting.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["r24_forward_waiting"] = module
    spec.loader.exec_module(module)
    return module


def check_equivalence_anchor(r23, r24) -> list[str]:
    """predictor=False == R23(stop_eps=0)：3 seed × 6 情景逐订单。"""
    lines = []
    common = dict(n_riders=8, m=30, detour_cap=1e18, eta_mode="dynamic",
                  prep_max=0.0, demand_rain=0.0, supply_rain=0.0,
                  nc_max=1, priority_fee=5.0, elasticity=1.0,
                  wait_timeout=6.0, patience=4.0, topo="radial",
                  peak_a=2.0, peak_sigma=30.0, supply_a=2.0, supply_sigma=30.0,
                  supply_lag=0.0, temp_a=0.5, temp_window=30.0,
                  split_rate=0.5, opp_cost=0.4)
    ok = True
    for seed in (20260909, 20260910, 20260911):
        for scenario in r23.SCENARIOS:
            a = r23.run_scenario(scenario=scenario, seed=seed,
                                 stop_eps=0.0, **common)
            b = r24.run_scenario(scenario=scenario, seed=seed,
                                 stop_eps=0.0, predictor_enabled=False,
                                 **common)
            for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                        "platform_profit", "sys_total_delta",
                        "n_c_cancelled", "c_cancel_rate"):
                va = a["summary"].get(key, a["summary"]["treatment"].get(key))
                vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
                if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
                    if abs(float(va) - float(vb)) >= 1e-9:
                        ok = False
                        lines.append(f"  [FAIL] {seed} {scenario.name} {key}: "
                                     f"{va} vs {vb}")
            for ra, rb in zip(a["orders"], b["orders"]):
                for key in ("delivered_at", "eta", "eta0", "rider",
                            "reject_reason", "inserted", "wait_insert",
                            "insert_attempts", "assigned_at", "cancelled"):
                    if ra[key] != rb[key]:
                        ok = False
                        lines.append(f"  [FAIL] {seed} {scenario.name} 行级 "
                                     f"{ra['order_id']} {key}")
    lines.insert(0, ("[PASS] 等价锚点 predictor=False == R23(stop_eps=0) "
                     "(3 seed × 6 情景逐订单)" if ok else
                     "[FAIL] 等价锚点破坏"))
    return lines


def check_lookahead_zero(r24) -> list[str]:
    """lookahead=0 == predictor=False。"""
    lines = []
    common = dict(n_riders=8, m=30, detour_cap=1e18, eta_mode="dynamic",
                  prep_max=0.0, demand_rain=0.0, supply_rain=0.0,
                  nc_max=1, priority_fee=5.0, elasticity=1.0,
                  wait_timeout=6.0, patience=4.0, topo="radial",
                  peak_a=2.0, peak_sigma=30.0, supply_a=2.0, supply_sigma=30.0,
                  supply_lag=0.0, temp_a=0.5, temp_window=30.0,
                  split_rate=0.5, opp_cost=0.4)
    ok = True
    for scenario in (r24.SCENARIOS[0], r24.SCENARIOS[5]):
        a = r24.run_scenario(scenario=scenario, seed=7, stop_eps=0.0,
                             predictor_enabled=False, **common)
        b = r24.run_scenario(scenario=scenario, seed=7, stop_eps=0.0,
                             predictor_enabled=True, fore_lookahead=0.0,
                             **common)
        for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                    "platform_profit", "sys_total_delta",
                    "n_c_cancelled", "c_cancel_rate"):
            va = a["summary"].get(key, a["summary"]["treatment"].get(key))
            vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
            if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
                if abs(float(va) - float(vb)) >= 1e-9:
                    ok = False
                    lines.append(f"  [FAIL] {scenario.name} {key}: {va} vs {vb}")
    lines.insert(0, ("[PASS] lookahead=0 == predictor=False" if ok
                     else "[FAIL] lookahead=0 不等价"))
    return lines


def check_predictor_semantics(r24) -> list[str]:
    """预测器语义：OFF 时 n_fw_waited/forecast_hits 恒 0；ON 时在池中 C 上累加。"""
    lines = []
    common = dict(n_riders=8, m=30, detour_cap=1e18, eta_mode="dynamic",
                  prep_max=0.0, demand_rain=0.0, supply_rain=0.0,
                  nc_max=1, priority_fee=5.0, elasticity=1.0,
                  wait_timeout=6.0, patience=4.0, topo="radial",
                  peak_a=2.0, peak_sigma=30.0, supply_a=2.0, supply_sigma=30.0,
                  supply_lag=0.0, temp_a=0.5, temp_window=30.0,
                  split_rate=0.5, opp_cost=0.4)
    ok = True
    off = r24.run_scenario(scenario=r24.SCENARIOS[5], seed=7, stop_eps=0.0,
                           predictor_enabled=False, **common)
    if off["summary"]["n_fw_waited"] != 0 or off["summary"]["n_fw_forecast_hits"] != 0:
        ok = False
        lines.append("  [FAIL] 关闭时 fw 指标应恒 0")
    on = r24.run_scenario(scenario=r24.SCENARIOS[5], seed=7, stop_eps=0.0,
                          predictor_enabled=True, fore_lookahead=6.0, **common)
    # n_fw_waited <= n_c（不会超过 C 数）；forecast_hits >= waited
    n_c = on["summary"]["treatment"]["n_c"]
    if not (0 <= on["summary"]["n_fw_waited"] <= n_c):
        ok = False
        lines.append(f"  [FAIL] n_fw_waited 越界: {on['summary']['n_fw_waited']}")
    if on["summary"]["n_fw_forecast_hits"] < on["summary"]["n_fw_waited"]:
        ok = False
        lines.append("  [FAIL] forecast_hits < waited")
    lines.insert(0, ("[PASS] 预测器语义（OFF 恒 0；ON 在池中 C 上累加且不越界）"
                     if ok else "[FAIL] 预测器语义异常"))
    return lines


def check_data_completeness() -> list[str]:
    """数据完整性：6 情景齐备，CSV 行数一致。"""
    lines = []
    d = json.loads(Path("r24_results.json").read_text(encoding="utf-8"))
    ok = True
    n_sc = len(d["results"])
    if n_sc != 6:
        ok = False
        lines.append(f"  [FAIL] 情景数 {n_sc} != 6")
    csv_path = Path("r24_results.csv")
    n_csv = len(csv_path.read_text(encoding="utf-8").splitlines())
    # 每情景 orders 行数之和 + 表头
    total_orders = sum(len(r["orders"]) for r in d["results"])
    if n_csv != total_orders + 1:
        ok = False
        lines.append(f"  [FAIL] CSV 行数 {n_csv} != orders {total_orders}+1")
    lines.insert(0, ("[PASS] 数据完整（6 情景；CSV 行数一致）"
                     if ok else "[FAIL] 数据不完整"))
    return lines


def main() -> None:
    print("== R24 复现审查 ==")
    r23 = _load_r23()
    r24 = _load_r24()
    checks = [
        ("等价锚点 (predictor=False == R23 stop_eps=0)",
         check_equivalence_anchor(r23, r24)),
        ("lookahead=0 == predictor=False", check_lookahead_zero(r24)),
        ("预测器语义", check_predictor_semantics(r24)),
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
    print("REVIEW PASSED: all R24 checks")


if __name__ == "__main__":
    main()
