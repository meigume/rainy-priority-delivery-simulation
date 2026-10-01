"""R32 复现审查：独立验证 WTP 需求流的正确性与等价锚点。

独立于 r32_wtp_demand.py 的实现路径复算关键事实：
1. 等价锚点 W：demand_mode="power" == R31（3 seed × 6 情景逐订单；
   gate on μ=0 dynamic + gate off fixed 双配置，含 platform_profit 会计
   一致）——R32 核心锚点；
2. WTP 行级记账：wtp 主结果（4 个费率文件）中所有 C 的 wtp ≥ fee、
   所有 B 的 wtp < fee，且 n_applied == #{wtp ≥ fee} 行级重算一致；
3. 组合塌缩可复算（继承限制）：wtp 模式下 C/B 标签由 (order_id, fee)
   决定、跨 seed 相同——小世界两个 seed 的标签序列对比（如实记录的
   协议限制实例，非缺陷修复）；
4. P9 主结果可复算：n_applied 随 fee 单调递减（5→10→20→40 同情景跨
   文件）；fee=5 合计利润 -21.44；
5. 数据完整性：4 个 wtp 主结果 JSON 6 情景齐备、CSV 行数一致。

全部输出 [O]；模式/fee/μ [S]。标准库 only。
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


def check_anchor_w(r31, r32) -> list[str]:
    """锚点 W：demand_mode="power" == R31（双配置，3 seed × 6 情景逐订单）。"""
    lines = []
    common = _common()
    keys = ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
            "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate")
    ok = True
    for gate, mode in ((True, "dynamic"), (False, "fixed")):
        for seed in (20260909, 20260910, 20260911):
            for scenario in r32.SCENARIOS:
                a = r31.run_scenario(scenario=scenario, seed=seed,
                                     margin_gate=gate, b_comp_mode=mode, **common)
                b = r32.run_scenario(scenario=scenario, seed=seed,
                                     margin_gate=gate, demand_mode="power",
                                     b_comp_mode=mode, **common)
                if not _equiv(a, b, lines, scenario, keys):
                    ok = False
    lines.insert(0, ("[PASS] 锚点W (power==R31，gate on dyn + gate off fixed 双配置，"
                     "3 seed × 6 情景逐订单)" if ok else "[FAIL] 锚点W 破坏"))
    return lines


def check_wtp_labels(r32) -> list[str]:
    """WTP 行级记账：C ⟺ wtp ≥ fee；n_applied 重算一致；跨 seed 标签相同。"""
    lines = []
    ok = True
    for fee in (5, 10, 20, 40):
        d = json.loads(Path(f"r32_results_wtp_fee{fee}.json").read_text(encoding="utf-8"))
        for r in d["results"]:
            s = r["summary"]
            n_c_recomputed = 0
            for o in r["orders"]:
                if o["wtp"] is None:
                    ok = False
                    lines.append(f"  [FAIL] fee{fee} {r['scenario']} 订单{o['order_id']} wtp 缺失")
                    continue
                if o["kind"] == "C":
                    n_c_recomputed += 1
                    if o["wtp"] < fee - 1e-9:
                        ok = False
                        lines.append(f"  [FAIL] fee{fee} C 订单{o['order_id']} wtp={o['wtp']} < fee")
                elif o["wtp"] >= fee + 1e-9:
                    ok = False
                    lines.append(f"  [FAIL] fee{fee} B 订单{o['order_id']} wtp={o['wtp']} ≥ fee")
            if s["n_applied"] != n_c_recomputed:
                ok = False
                lines.append(f"  [FAIL] fee{fee} {r['scenario']} n_applied 与行级不一致")
    # 跨 seed 标签相同（协议塌缩继承的可复算表述）：小世界两个 seed 生成对比
    common = _common()
    for scenario in (r32.SCENARIOS[0],):
        a = r32.run_scenario(scenario=scenario, seed=20260909, margin_gate=True,
                             demand_mode="wtp", b_comp_mode="dynamic", **common)
        b = r32.run_scenario(scenario=scenario, seed=20260910, margin_gate=True,
                             demand_mode="wtp", b_comp_mode="dynamic", **common)
        la = [(o["kind"], o["wtp"]) for o in a["orders"]]
        lb = [(o["kind"], o["wtp"]) for o in b["orders"]]
        if la[:min(len(la), len(lb))] != lb[:min(len(la), len(lb))]:
            ok = False
            lines.append("  [FAIL] wtp 标签跨 seed 不相同（与塌缩记录矛盾）")
    lines.insert(0, ("[PASS] WTP 行级记账（C⟺w≥fee；n_applied 一致；跨 seed 标签相同=塌缩继承）"
                     if ok else "[FAIL] WTP 记账异常"))
    return lines


def check_p9_results() -> list[str]:
    """P9 主结果可复算：n_applied 单调递减；fee=5 合计 -21.44。"""
    lines = []
    ok = True
    applied = {}
    tot5 = None
    for fee in (5, 10, 20, 40):
        d = json.loads(Path(f"r32_results_wtp_fee{fee}.json").read_text(encoding="utf-8"))
        applied[fee] = {r["scenario"]: r["summary"]["n_applied"] for r in d["results"]}
        if fee == 5:
            tot5 = sum(r["summary"]["platform_profit"] for r in d["results"])
    for sc in applied[5]:
        seq = [applied[f][sc] for f in (5, 10, 20, 40)]
        if any(seq[i] < seq[i + 1] for i in range(3)):
            ok = False
            lines.append(f"  [FAIL] {sc} n_applied 非单调递减: {seq}")
    if abs(tot5 - (-21.44)) > 0.01:
        ok = False
        lines.append(f"  [FAIL] fee=5 合计 {tot5} != -21.44")
    lines.insert(0, (f"[PASS] P9 结果可复算（n_applied 单调递减；fee=5 合计 {tot5:.2f}）"
                     if ok else "[FAIL] P9 结果异常"))
    return lines


def check_data_completeness() -> list[str]:
    """数据完整性：4 个 wtp 主结果 6 情景齐备，CSV 行数一致。"""
    lines = []
    ok = True
    for fee in (5, 10, 20, 40):
        path = f"r32_results_wtp_fee{fee}.json"
        csv = f"r32_results_wtp_fee{fee}.csv"
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        if len(d["results"]) != 6:
            ok = False
            lines.append(f"  [FAIL] {path} 情景数 {len(d['results'])} != 6")
        total = sum(len(r["orders"]) for r in d["results"])
        n_lines = len(Path(csv).read_text(encoding="utf-8").splitlines())
        if n_lines != total + 1:
            ok = False
            lines.append(f"  [FAIL] {csv} 行数 {n_lines} != {total}+1")
    lines.insert(0, ("[PASS] 数据完整（4 费率 × 6 情景；CSV 行数一致）"
                     if ok else "[FAIL] 数据不完整"))
    return lines


def main() -> None:
    print("== R32 复现审查 ==")
    r31 = _load("r31_gate_markup", "r31_gate_markup.py")
    r32 = _load("r32_wtp_demand", "r32_wtp_demand.py")
    checks = [
        ("锚点W (power) == R31 双配置", check_anchor_w(r31, r32)),
        ("WTP 行级记账 + 塌缩继承", check_wtp_labels(r32)),
        ("P9 结果可复算", check_p9_results()),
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
    print("REVIEW PASSED: all R32 checks")


if __name__ == "__main__":
    main()
