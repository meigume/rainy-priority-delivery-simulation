"""R31 复现审查：独立验证门槛加成的正确性与等价锚点。

独立于 r31_gate_markup.py 的实现路径复算关键事实：
1. 等价锚点 N：margin_gate=True 且 gate_markup=0 == R30 gate on（3 seed ×
   6 情景逐订单，fixed/dynamic 双口径，含 platform_profit 会计一致）——
   R31 核心锚点；
2. 等价锚点继承：margin_gate=False == R29（3 seed × 6 情景逐订单，fixed
   口径——R31 的 gate-off 路径与 R30 逐字一致，单口径足以发现复制损坏）；
3. 加成记账（主结果行级）：μ>0 文件中被接受插单 insert_margin ≥ μ；
   μ 扫描插单数逐情景单调不增；
4. 默认费率下的 margin 双峰性可复算：fee=5 时 μ∈{1,2,5} 的接受集合与
   μ=0 完全相同（margin 取值无 (0,5] 中间地带）——[O] 事实；
5. 数据完整性：dynamic μ 扫描 3 文件 + fixed 口径存档 3 文件，各 6 情景、
   CSV 行数一致。

全部输出 [O]；μ/fee/口径 [S]。标准库 only。
"""

from __future__ import annotations

import importlib.util
import json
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
                split_rate=0.5, opp_cost=0.4, stop_eps=0.0,
                predictor_enabled=True, pred_min_load=1.0, load_lookahead=6.0,
                weight_mode="time", threshold_mode="fixed")


def _equiv(a, b, lines, scenario, keys):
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


def check_anchor_n(r30, r31) -> list[str]:
    """锚点 N：gate on + μ=0 == R30 gate on（双口径，3 seed × 6 情景逐订单）。"""
    lines = []
    common = _common()
    keys = ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
            "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate")
    ok = True
    for mode in ("fixed", "dynamic"):
        for seed in (20260909, 20260910, 20260911):
            for scenario in r31.SCENARIOS:
                a = r30.run_scenario(scenario=scenario, seed=seed,
                                     margin_gate=True, b_comp_mode=mode, **common)
                b = r31.run_scenario(scenario=scenario, seed=seed,
                                     margin_gate=True, gate_markup=0.0,
                                     b_comp_mode=mode, **common)
                if not _equiv(a, b, lines, scenario, keys):
                    ok = False
    lines.insert(0, ("[PASS] 锚点N (gate on μ=0 == R30，双口径 3 seed × 6 情景逐订单)"
                     if ok else "[FAIL] 锚点N 破坏"))
    return lines


def check_anchor_m_inherit(r29, r31) -> list[str]:
    """锚点继承：gate off == R29（fixed 口径，3 seed × 6 情景逐订单）。"""
    lines = []
    common = _common()
    keys = ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
            "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate")
    ok = True
    for seed in (20260909, 20260910, 20260911):
        for scenario in r31.SCENARIOS:
            a = r29.run_scenario(scenario=scenario, seed=seed,
                                 b_comp_mode="fixed", **common)
            b = r31.run_scenario(scenario=scenario, seed=seed,
                                 margin_gate=False, b_comp_mode="fixed", **common)
            if not _equiv(a, b, lines, scenario, keys):
                ok = False
    lines.insert(0, ("[PASS] 锚点继承 (gate off == R29，fixed，3 seed × 6 情景逐订单)"
                     if ok else "[FAIL] 锚点继承破坏"))
    return lines


def check_markup_bookkeeping() -> list[str]:
    """加成记账：μ>0 接受边际 ≥ μ；插单数随 μ 单调不增；双峰性（接受集合不变）。"""
    lines = []
    ok = True
    mus = (("mu1", 1.0, "r31_results_mu1.json"),
           ("mu2", 2.0, "r31_results_mu2.json"),
           ("mu5", 5.0, "r31_results_mu5.json"))
    base = json.loads(Path("r30_results_gate_dyn.json").read_text(encoding="utf-8"))
    base_n = {r["scenario"]: r["summary"]["treatment"]["n_inserted"]
              for r in base["results"]}
    for label, mu, path in mus:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        for r in d["results"]:
            s = r["summary"]
            sc = r["scenario"]
            if abs(s["gate_markup"] - mu) > 1e-12:
                ok = False
                lines.append(f"  [FAIL] {label} {sc} summary gate_markup 不符")
            n_ins = s["treatment"]["n_inserted"]
            if n_ins > base_n[sc]:
                ok = False
                lines.append(f"  [FAIL] {label} {sc} μ>0 插单数 > μ=0 ({n_ins} > {base_n[sc]})")
            for o in r["orders"]:
                if o["kind"] == "C" and o["inserted"]:
                    if o["insert_margin"] is None or o["insert_margin"] < mu - 1e-9:
                        ok = False
                        lines.append(f"  [FAIL] {label} {sc} 订单{o['order_id']} "
                                     f"边际 {o['insert_margin']} < μ={mu}")
    # 默认费率下的双峰性：fee=5 时 μ∈{1,2,5} 接受集合与 μ=0 完全相同
    for label, mu, path in mus:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        for r in d["results"]:
            if r["summary"]["treatment"]["n_inserted"] != base_n[r["scenario"]]:
                ok = False
                lines.append(f"  [FAIL] {label} {r['scenario']} 双峰性破坏："
                             f"μ={mu} 接受集合与 μ=0 不同")
    lines.insert(0, ("[PASS] 加成记账（边际 ≥ μ；插单单调不增；fee=5 下接受集合不变=双峰性）"
                     if ok else "[FAIL] 加成记账异常"))
    return lines


def check_data_completeness() -> list[str]:
    """数据完整性：dynamic 3 文件 + fixed 存档 3 文件，各 6 情景、CSV 一致。"""
    lines = []
    ok = True
    pairs = (("r31_results_mu1.json", "r31_results_mu1.csv"),
             ("r31_results_mu2.json", "r31_results_mu2.csv"),
             ("r31_results_mu5.json", "r31_results_mu5.csv"),
             ("r31_results_mu1_fixed.json", "r31_results_mu1_fixed.csv"),
             ("r31_results_mu2_fixed.json", "r31_results_mu2_fixed.csv"),
             ("r31_results_mu5_fixed.json", "r31_results_mu5_fixed.csv"))
    for path, csv in pairs:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        if len(d["results"]) != 6:
            ok = False
            lines.append(f"  [FAIL] {path} 情景数 {len(d['results'])} != 6")
        total = sum(len(r["orders"]) for r in d["results"])
        n_lines = len(Path(csv).read_text(encoding="utf-8").splitlines())
        if n_lines != total + 1:
            ok = False
            lines.append(f"  [FAIL] {csv} 行数 {n_lines} != {total}+1")
    lines.insert(0, ("[PASS] 数据完整（6 文件 × 6 情景；CSV 行数一致）"
                     if ok else "[FAIL] 数据不完整"))
    return lines


def main() -> None:
    print("== R31 复现审查 ==")
    r29 = _load("r29_dynamic_comp", "r29_dynamic_comp.py")
    r30 = _load("r30_margin_gate", "r30_margin_gate.py")
    r31 = _load("r31_gate_markup", "r31_gate_markup.py")
    checks = [
        ("锚点N (gate on μ=0) == R30 双口径", check_anchor_n(r30, r31)),
        ("锚点继承 (gate off) == R29", check_anchor_m_inherit(r29, r31)),
        ("加成记账 + 双峰性", check_markup_bookkeeping()),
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
    print("REVIEW PASSED: all R31 checks")


if __name__ == "__main__":
    main()
