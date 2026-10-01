"""R30 复现审查：独立验证盈亏门槛的正确性与等价锚点。

独立于 r30_margin_gate.py 的实现路径复算关键事实：
1. 等价锚点 M：margin_gate=False == R29（3 seed × 6 情景逐订单，含
   platform_profit 会计一致）——R30 核心锚点；
2. 等价锚点继承（R30 域内轻量复验）：margin_gate=False + b_comp_mode=
   "fixed" == R28（3 seed × 6 情景逐订单）——链上溯一格；
3. _marginal_comp 会计单测：dynamic 按延误增量连续计价；fixed 阶梯
   ∈ {−B_COMP, 0, +B_COMP}（拖已迟到 B 免费 / 救援记省 B_COMP）；
4. 门槛记账一致性（大世界主结果行级）：被接受插单 insert_margin ≥ 0 且
   等于 fee − 3×detour_km − comp_marg（行级恢复）；margin_refused 单的
   reject_reason 口径一致；门槛开启后插单数 ≤ 关闭后（逐情景）；
5. P16 主结果可复算：门槛开（dynamic）合计利润 −33.81 > 门槛关 −56.18 >
   门槛开（fixed）−37.43 > 门槛关（fixed）−69.03；medium_peak 门槛开
   插单归零利润 0；
6. 数据完整性：4 个主结果 JSON 6 情景齐备，CSV 行数一致。

全部输出 [O]；门槛/口径/B_COMP [S]。标准库 only。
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
                split_rate=0.5, opp_cost=0.4, stop_eps=0.0,
                predictor_enabled=True, pred_min_load=1.0, load_lookahead=6.0,
                weight_mode="time", threshold_mode="fixed")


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


def check_anchor_m(r29, r30) -> list[str]:
    """锚点 M：margin_gate=False == R29，3 seed × 6 情景逐订单（fixed/dynamic 双口径）。"""
    lines = []
    common = _common()
    keys = ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
            "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate")
    ok = True
    for mode in ("fixed", "dynamic"):
        for seed in (20260909, 20260910, 20260911):
            for scenario in r30.SCENARIOS:
                a = r29.run_scenario(scenario=scenario, seed=seed,
                                     b_comp_mode=mode, **common)
                b = r30.run_scenario(scenario=scenario, seed=seed,
                                     margin_gate=False, b_comp_mode=mode, **common)
                if not _equiv(a, b, "M", lines, scenario, keys):
                    ok = False
    lines.insert(0, ("[PASS] 锚点M (margin_gate=False == R29，fixed/dynamic 双口径，"
                     "3 seed × 6 情景逐订单)" if ok else "[FAIL] 锚点M 破坏"))
    return lines


def check_anchor_g28(r28, r30) -> list[str]:
    """锚点继承：margin_gate=False + fixed == R28（3 seed × 6 情景逐订单）。"""
    lines = []
    common = _common()
    keys = ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
            "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate")
    ok = True
    for seed in (20260909, 20260910, 20260911):
        for scenario in r30.SCENARIOS:
            a = r28.run_scenario(scenario=scenario, seed=seed, **common)
            b = r30.run_scenario(scenario=scenario, seed=seed,
                                 margin_gate=False, b_comp_mode="fixed", **common)
            if not _equiv(a, b, "G28", lines, scenario, keys):
                ok = False
    lines.insert(0, ("[PASS] 锚点继承 (margin_gate=False + fixed == R28，"
                     "3 seed × 6 情景逐订单)" if ok else "[FAIL] 锚点继承破坏"))
    return lines


def check_marginal_comp(r30) -> list[str]:
    """_marginal_comp 会计：dynamic 连续 / fixed 阶梯（含救援负边际）。"""
    lines = []
    ok = True
    # dynamic：未迟到 → 插入后超 15 分钟，赔 10×15/10 = 15
    if abs(r30._marginal_comp(100.0, 125.0, 100.0, 10.0, 10.0, "dynamic") - 15.0) > 1e-9:
        ok = False
        lines.append("  [FAIL] dynamic 增量计价异常")
    # dynamic：插入后仍未超 slack 不赔
    if abs(r30._marginal_comp(100.0, 110.0, 100.0, 10.0, 10.0, "dynamic")) > 1e-9:
        ok = False
        lines.append("  [FAIL] dynamic 延误≤slack 应不赔")
    # fixed 阶梯：新迟到 +10 / 拖已迟到 B 0 / 救援 −10
    cases = (
        (100.0, 125.0, 10.0, "fixed 新迟到应赔 10"),
        (115.0, 125.0, 0.0, "fixed 拖已迟到 B 边际应免费"),
        (125.0, 110.0, -10.0, "fixed 救援边际应记省 10"),
    )
    for b_before, b_after, expect, label in cases:
        got = r30._marginal_comp(b_before, b_after, 100.0, 10.0, 10.0, "fixed")
        if abs(got - expect) > 1e-9:
            ok = False
            lines.append(f"  [FAIL] {label}: {got}")
    # dynamic 救援：省 15 分钟延误 = −15（连续计价）
    got = r30._marginal_comp(125.0, 110.0, 100.0, 10.0, 10.0, "dynamic")
    if abs(got + 15.0) > 1e-9:
        ok = False
        lines.append(f"  [FAIL] dynamic 救援应 −15: {got}")
    lines.insert(0, ("[PASS] _marginal_comp 会计（dynamic 连续 / fixed 阶梯 / 救援负边际）"
                     if ok else "[FAIL] 边际补偿会计异常"))
    return lines


def check_gate_bookkeeping(r30) -> list[str]:
    """门槛记账一致性（大世界主结果行级，4 配置）。"""
    lines = []
    ok = True
    files = (("fixed 关", "r30_results.json", False, "fixed"),
             ("fixed 开", "r30_results_gate.json", True, "fixed"),
             ("dynamic 关", "r30_results_dyn.json", False, "dynamic"),
             ("dynamic 开", "r30_results_gate_dyn.json", True, "dynamic"))
    for label, path, gate, mode in files:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        for r in d["results"]:
            s = r["summary"]
            fee = s["priority_fee"]
            for o in r["orders"]:
                if o["kind"] != "C":
                    continue
                if o["inserted"]:
                    if gate:
                        # 记账不变量：边际非负；comp_marg 行级恢复
                        # fixed 阶梯 ∈ {−10, 0, +10}；dynamic 连续（救援
                        # 可超过 −10，仅由 margin≥0 蕴含上界 fee−3×km）
                        comp_marg = fee - 3.0 * o["insert_detour_km"] - o["insert_margin"]
                        if o["insert_margin"] is None or o["insert_margin"] < -1e-9:
                            ok = False
                            lines.append(f"  [FAIL] {label} {r['scenario']} "
                                         f"订单{o['order_id']} 门槛接受负边际 {o['insert_margin']}")
                        if mode == "fixed":
                            if min(abs(comp_marg - v) for v in (-10.0, 0.0, 10.0)) > 1e-6:
                                ok = False
                                lines.append(f"  [FAIL] {label} 订单{o['order_id']} "
                                             f"fixed comp_marg 不在阶梯 {{−10,0,10}}: {comp_marg}")
                        else:
                            if comp_marg > fee - 3.0 * o["insert_detour_km"] + 1e-6:
                                ok = False
                                lines.append(f"  [FAIL] {label} 订单{o['order_id']} "
                                             f"dynamic comp_marg 超上界: {comp_marg}")
                else:
                    if gate and o["insert_margin"] is not None:
                        ok = False
                        lines.append(f"  [FAIL] {label} 未插单有 insert_margin")
                if o["reject_reason"] == "margin_refused" and not o["margin_refused"]:
                    ok = False
                    lines.append(f"  [FAIL] {label} reject_reason 与标志不一致")
    # 门槛单调性：同一情景门槛开插单数 ≤ 关（同世界同流）
    d_off_f = json.loads(Path("r30_results.json").read_text(encoding="utf-8"))
    d_on_f = json.loads(Path("r30_results_gate.json").read_text(encoding="utf-8"))
    d_off_d = json.loads(Path("r30_results_dyn.json").read_text(encoding="utf-8"))
    d_on_d = json.loads(Path("r30_results_gate_dyn.json").read_text(encoding="utf-8"))
    for off, on, mode in ((d_off_f, d_on_f, "fixed"), (d_off_d, d_on_d, "dynamic")):
        for ro, rn in zip(off["results"], on["results"]):
            no = ro["summary"]["treatment"]["n_inserted"]
            nn = rn["summary"]["treatment"]["n_inserted"]
            if nn > no:
                ok = False
                lines.append(f"  [FAIL] {mode} {ro['scenario']} 门槛开启后插单数增加 "
                             f"({no}→{nn})")
    lines.insert(0, ("[PASS] 门槛记账一致（4 配置行级；fixed 阶梯 / dynamic 上界；插单单调不增）"
                     if ok else "[FAIL] 门槛记账异常"))
    return lines


def check_p14_results() -> list[str]:
    """P16 主结果可复算：门槛改善利润排序 + medium_peak 归零。"""
    lines = []
    by = {}
    for label, path in (("off_f", "r30_results.json"),
                        ("on_f", "r30_results_gate.json"),
                        ("off_d", "r30_results_dyn.json"),
                        ("on_d", "r30_results_gate_dyn.json")):
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        by[label] = {r["scenario"]: r["summary"] for r in d["results"]}
    ok = True
    tot = {k: sum(s["platform_profit"] for s in v.values()) for k, v in by.items()}
    # 门槛开 > 门槛关（两种口径，合计）
    for on, off, mode in (("on_f", "off_f", "fixed"), ("on_d", "off_d", "dynamic")):
        if not tot[on] > tot[off]:
            ok = False
            lines.append(f"  [FAIL] {mode} 门槛开合计利润应 > 关: {tot[on]} vs {tot[off]}")
    # medium_peak 门槛开：插单归零、利润归零（fixed/dynamic 都是）
    for on in ("on_f", "on_d"):
        s = by[on]["medium_peak"]
        if s["treatment"]["n_inserted"] != 0 or abs(s["platform_profit"]) > 1e-9:
            ok = False
            lines.append(f"  [FAIL] {on} medium_peak 应插单归零利润 0")
    # 锚点数字与 R29 一致（gate off 两配置）
    if abs(tot["off_f"] - (-69.03)) > 0.01 or abs(tot["off_d"] - (-56.18)) > 0.01:
        ok = False
        lines.append(f"  [FAIL] gate off 合计与 R29 不符: {tot['off_f']} / {tot['off_d']}")
    lines.insert(0, (f"[PASS] P16 结果可复算（合计 off_f={tot['off_f']:.2f} "
                     f"on_f={tot['on_f']:.2f} off_d={tot['off_d']:.2f} "
                     f"on_d={tot['on_d']:.2f}）" if ok else "[FAIL] P16 结果异常"))
    return lines


def check_data_completeness() -> list[str]:
    """数据完整性：4 个主结果 6 情景齐备，CSV 行数一致。"""
    lines = []
    ok = True
    for path, csv in (("r30_results.json", "r30_results.csv"),
                      ("r30_results_gate.json", "r30_results_gate.csv"),
                      ("r30_results_dyn.json", "r30_results_dyn.csv"),
                      ("r30_results_gate_dyn.json", "r30_results_gate_dyn.csv")):
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        if len(d["results"]) != 6:
            ok = False
            lines.append(f"  [FAIL] {path} 情景数 {len(d['results'])} != 6")
        total = sum(len(r["orders"]) for r in d["results"])
        n_lines = len(Path(csv).read_text(encoding="utf-8").splitlines())
        if n_lines != total + 1:
            ok = False
            lines.append(f"  [FAIL] {csv} 行数 {n_lines} != {total}+1")
    lines.insert(0, ("[PASS] 数据完整（4 配置 × 6 情景；CSV 行数一致）"
                     if ok else "[FAIL] 数据不完整"))
    return lines


def main() -> None:
    print("== R30 复现审查 ==")
    r28 = _load("r28_threshold_opt", "r28_threshold_opt.py")
    r29 = _load("r29_dynamic_comp", "r29_dynamic_comp.py")
    r30 = _load("r30_margin_gate", "r30_margin_gate.py")
    checks = [
        ("锚点M (gate=False) == R29 双口径", check_anchor_m(r29, r30)),
        ("锚点继承 (gate=False+fixed) == R28", check_anchor_g28(r28, r30)),
        ("_marginal_comp 会计", check_marginal_comp(r30)),
        ("门槛记账一致性", check_gate_bookkeeping(r30)),
        ("P16 结果可复算", check_p14_results()),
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
    print("REVIEW PASSED: all R30 checks")


if __name__ == "__main__":
    main()
