"""R1 随机路况单元的独立复现审查。

审查器不重写模型逻辑，而是从订单级输出的坐标、路段乘数与常量完整重算
每个单元：预测指标、准入、实际到达、B 风险、C 实际节省与未兑现，再与
作者输出逐项比对。另做一次交叉验证：用 V2（n_candidates=1）对同一批
seed/情景/单元重跑，逐单元对比数值——R1 等价于 V2 的单候选退化，
这是对模型规格一致性最强的独立检查。

检查覆盖：
1. 版本参数清单与模块常量一致；
2. 每单元：预测（期望乘数）与实际（随机乘数）全部解析重算；
3. 准入与拒绝原因重算；未准入单元的处理到达/风险 = 基准（A 不绕行）；
4. B 风险由实际到达重算；C 实际节省 = 两模式到达差；未兑现定义重算；
5. 与 V2 (n_candidates=1) 交叉验证：同 seed/情景下逐单元数值一致；
6. 边界：有限数、非负时间、概率在 [0,1]、n_admitted 不越界。
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import sys
from pathlib import Path
from typing import Any

SEEDS = (20260909, 20260910, 20260911)
EPS = 1e-9

MANIFEST = {
    "V0": 0.4,
    "DISC_R": 5.5,
    "TAIL_A": 0.55,
    "TAIL_B": 0.45,
    "SLACK": 10.0,
    "n_units": 240,
    "n_candidates": 1,
    "delta": 1.0,
    "alpha": 0.10,
    "scenarios": [
        ("low", 0.05, False), ("low", 0.05, True),
        ("medium", 0.35, False), ("medium", 0.35, True),
        ("high", 0.70, False), ("high", 0.70, True),
    ],
}


def _finite(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise AssertionError(f"{label} 不是数值: {value!r}")
    number = float(value)
    if not math.isfinite(number):
        raise AssertionError(f"{label} 不是有限数: {value!r}")
    return number


def _prob(value: Any, label: str) -> float:
    number = _finite(value, label)
    if not -EPS <= number <= 1 + EPS:
        raise AssertionError(f"{label} 越界 [0,1]: {number}")
    return min(1.0, max(0.0, number))


def _dist(x1: float, y1: float, x2: float, y2: float) -> float:
    return math.hypot(x1 - x2, y1 - y2)


def _load(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _check_manifest(module: Any) -> None:
    for name in ("V0", "DISC_R", "TAIL_A", "TAIL_B", "SLACK"):
        if abs(float(getattr(module, name)) - MANIFEST[name]) > EPS:
            raise AssertionError(f"模块常量 {name} 偏离参数清单: {getattr(module, name)}")
    scenarios = [(s.rain, s.rain_severity, s.peak) for s in module.SCENARIOS]
    if scenarios != MANIFEST["scenarios"]:
        raise AssertionError(f"SCENARIOS 偏离参数清单: {scenarios}")


def _check_batch(result: dict, module: Any) -> None:
    rows = result["orders"]
    delta, alpha, slack = result["delta"], result["alpha"], result["slack"]
    severity = {s.name: s.rain_severity for s in module.SCENARIOS}[result["scenario"]]
    v0 = module.V0

    fp = result.get("draw_fingerprint")
    if not isinstance(fp, str) or len(fp) != 64:
        raise AssertionError("draw_fingerprint 缺失或格式错误")
    if len(rows) != result["n_units"]:
        raise AssertionError(f"订单行数 {len(rows)} != n_units {result['n_units']}")
    ids = [row["unit_id"] for row in rows]
    if sorted(ids) != list(range(result["n_units"])):
        raise AssertionError("unit_id 不连续或重复")

    summary = result["summary"]
    n_admitted = 0
    for row in rows:
        cm_x, cm_y = _finite(row["cm_x"], "cm_x"), _finite(row["cm_y"], "cm_y")
        cc_x, cc_y = _finite(row["cc_x"], "cc_x"), _finite(row["cc_y"], "cc_y")
        a_x, a_y = _finite(row["a_x"], "a_x"), _finite(row["a_y"], "a_y")
        b_x, b_y = _finite(row["b_x"], "b_x"), _finite(row["b_y"], "b_y")
        t_ready = _finite(row["t_ready"], "t_ready")
        u_ab, u_am, u_mc = _finite(row["u_ab"], "u_ab"), _finite(row["u_am"], "u_am"), _finite(row["u_mc"], "u_mc")

        km_a_cm = _dist(a_x, a_y, cm_x, cm_y)
        km_cm_cc = _dist(cm_x, cm_y, cc_x, cc_y)
        km_cc_b = _dist(cc_x, cc_y, b_x, b_y)
        km_a_b = _dist(a_x, a_y, b_x, b_y)
        for km, label in ((km_a_cm, "km_a_cm"), (km_cm_cc, "km_cm_cc"), (km_cc_b, "km_cc_b"), (km_a_b, "km_a_b")):
            if abs(_finite(row[label], label) - km) > EPS:
                raise AssertionError(f"unit {row['unit_id']} {label} 与坐标不一致")

        mult = lambda u: 1.0 + severity * (module.TAIL_A + module.TAIL_B * u)  # noqa: E731
        em = 1.0 + severity * (module.TAIL_A + module.TAIL_B * 0.5)
        eta_b = km_a_b / v0 * em
        a_cm_p = km_a_cm / v0 * em
        cm_cc_p = km_cm_cc / v0 * em
        cc_b_p = km_cc_b / v0 * em
        t_b_treat_pred = max(t_ready, a_cm_p) + cm_cc_p + cc_b_p
        risk_pred = 1.0 if t_b_treat_pred > eta_b + slack else 0.0
        servers = []
        j = 0
        while f"s{j}_x" in row:
            servers.append((j, _finite(row[f"s{j}_x"], "sx"), _finite(row[f"s{j}_y"], "sy"),
                            _finite(row[f"s{j}_free_at"], "free_at"), _finite(row[f"s{j}_u_icm"], "u_icm")))
            j += 1
        if not servers:
            raise AssertionError("没有非 A 骑手")
        best_server, c_base_pred = -1, math.inf
        for s_idx, sx, sy, free_at, _u in servers:
            complete = max(t_ready, free_at + _dist(sx, sy, cm_x, cm_y) / v0 * em) + cm_cc_p
            if complete < c_base_pred:
                c_base_pred, best_server = complete, s_idx
        c_treat_pred = max(t_ready, a_cm_p) + cm_cc_p
        saving_pred = c_base_pred - c_treat_pred
        admitted = risk_pred <= alpha and saving_pred >= delta - EPS
        if row["server_chosen"] != best_server:
            raise AssertionError(f"unit {row['unit_id']} 基准服务器选择不一致")
        if abs(_finite(row["eta_b"], "eta_b") - eta_b) > EPS:
            raise AssertionError(f"unit {row['unit_id']} ETA 不一致")
        if abs(_finite(row["pred_risk"], "pred_risk") - risk_pred) > EPS:
            raise AssertionError(f"unit {row['unit_id']} 预测 B 风险不一致")
        if abs(_finite(row["pred_saving"], "pred_saving") - saving_pred) > EPS:
            raise AssertionError(f"unit {row['unit_id']} 预测 C 节省不一致")
        if row["admitted"] != admitted:
            raise AssertionError(f"unit {row['unit_id']} 准入不一致")
        if admitted:
            reason = None
        elif risk_pred > alpha and saving_pred < delta - EPS:
            reason = "both"
        elif risk_pred > alpha:
            reason = "b_risk"
        else:
            reason = "c_saving"
        if row["rejection_reason"] != reason:
            raise AssertionError(f"unit {row['unit_id']} 拒绝原因不一致: {row['rejection_reason']} != {reason}")

        # 实际：随机乘数
        a_cm_act = km_a_cm / v0 * mult(u_am)
        cm_cc_act = km_cm_cc / v0 * mult(u_mc)
        cc_b_act = km_cc_b / v0 * mult(u_ab)
        t_b_base_act = km_a_b / v0 * mult(u_ab)
        srv = next(s for s in servers if s[0] == best_server)
        c_base_act = max(t_ready, srv[3] + _dist(srv[1], srv[2], cm_x, cm_y) / v0 * mult(srv[4])) + cm_cc_act
        if admitted:
            t_b_treat_act = max(t_ready, a_cm_act) + cm_cc_act + cc_b_act
            c_treat_act = max(t_ready, a_cm_act) + cm_cc_act
        else:
            t_b_treat_act = t_b_base_act
            c_treat_act = c_base_act
        speedup_actual = c_base_act - c_treat_act
        b_risk_base = 1.0 if t_b_base_act > eta_b + slack else 0.0
        b_risk_treat = b_risk_base if not admitted else (1.0 if t_b_treat_act > eta_b + slack else 0.0)
        unfulfilled = 1.0 if admitted and speedup_actual < delta else 0.0
        for key, value in (("t_b_base_act", t_b_base_act), ("t_b_treat_act", t_b_treat_act),
                           ("c_base_act", c_base_act), ("c_treat_act", c_treat_act),
                           ("speedup_actual", speedup_actual), ("b_risk_base", b_risk_base),
                           ("b_risk_treat", b_risk_treat), ("unfulfilled", unfulfilled)):
            if abs(_finite(row[key], key) - value) > EPS:
                raise AssertionError(f"unit {row['unit_id']} {key} 不一致")
        if admitted:
            n_admitted += 1
        for key in ("t_b_base_act", "t_b_treat_act", "c_base_act", "c_treat_act"):
            if _finite(row[key], key) < -EPS:
                raise AssertionError(f"unit {row['unit_id']} {key} 为负")

    if summary["n_admitted"] != n_admitted:
        raise AssertionError(f"summary.n_admitted={summary['n_admitted']} != 实际 {n_admitted}")
    admitted_rows = [row for row in rows if row["admitted"]]
    expected_ins = sum(row["b_risk_treat"] for row in admitted_rows) / len(admitted_rows) if admitted_rows else 0.0
    if abs(_prob(summary["b_risk_inserted"], "b_risk_inserted") - expected_ins) > 1e-8:
        raise AssertionError("summary.b_risk_inserted 不是准入单元实际到达事件比例")
    expected_unful = sum(row["unfulfilled"] for row in admitted_rows) / len(admitted_rows) if admitted_rows else 0.0
    if abs(_prob(summary["c_unfulfilled_rate"], "c_unfulfilled_rate") - expected_unful) > 1e-8:
        raise AssertionError("summary.c_unfulfilled_rate 与实际不符")
    for name, value in summary.items():
        if "rate" in name:
            _prob(value, f"summary.{name}")


def _cross_check_v2(result: dict, v2: Any) -> None:
    """R1 == V2(n_candidates=1)：同 seed/情景逐单元数值一致。"""
    delta = result["delta"]
    v2_result = v2.run_batch(
        scenario=next(s for s in v2.SCENARIOS if s.name == result["scenario"]),
        seed=result["seed"], n_units=result["n_units"], n_candidates=1,
        delta=result["delta"], alpha=result["alpha"])
    r1_by_id = {row["unit_id"]: row for row in result["orders"]}
    v2_by_id = {row["unit_id"]: row for row in v2_result["orders"]}
    if set(r1_by_id) != set(v2_by_id):
        raise AssertionError("R1 与 V2 单元 ID 集合不一致")
    for unit_id, row in r1_by_id.items():
        vrow = v2_by_id[unit_id]
        pairs = [
            ("eta_b", "c0_eta_b"), ("t_b_base_act", "c0_b_base_arrival"),
            ("t_b_treat_act", "c0_b_treat_arrival"),
            ("b_risk_base", "c0_b_risk_base"), ("b_risk_treat", "c0_b_risk_treat"),
            ("c_base_act", "c_base_arrival"), ("c_treat_act", "c_treat_arrival"),
            ("speedup_actual", "c_speedup_actual"), ("server_chosen", "server_chosen"),
        ]
        for r1_key, v2_key in pairs:
            if abs(_finite(row[r1_key], r1_key) - _finite(vrow[v2_key], v2_key)) > EPS:
                raise AssertionError(
                    f"交叉验证不一致 unit={unit_id} {r1_key} vs {v2_key}: "
                    f"{row[r1_key]} != {vrow[v2_key]}")
        if row["admitted"] != vrow["admitted"]:
            raise AssertionError(f"交叉验证不一致 unit={unit_id} admitted")
        if not row["admitted"]:
            # 拒绝原因：V2 单候选把"双败"归入 b_risk；R1/R0 口径独立为 both
            r1_reason = row["rejection_reason"]
            v2_reason = vrow["rejection_reason"]
            if v2_reason == "mixed":
                expected = "both"
            elif v2_reason == "b_risk":
                expected = "both" if vrow["c0_pred_c_saving"] < delta - EPS else "b_risk"
            elif v2_reason == "c_saving":
                expected = "c_saving"
            else:
                raise AssertionError(f"V2 拒绝原因非法: {v2_reason!r}")
            if r1_reason != expected:
                raise AssertionError(
                    f"交叉验证不一致 unit={unit_id} reason: {r1_reason} != {v2_reason}（映射后 {expected}）")


def check_seed(module: Any, v2: Any, seed: int) -> None:
    for scenario in module.SCENARIOS:
        result = module.run_scenario(
            scenario=scenario, seed=seed, n_units=MANIFEST["n_units"],
            slack=MANIFEST["SLACK"], delta=MANIFEST["delta"], alpha=MANIFEST["alpha"])
        _check_batch(result, module)
        _cross_check_v2(result, v2)
        print(f"PASS seed={seed} scenario={scenario.name} (incl. V2 cross-check)")


def main() -> int:
    parser = argparse.ArgumentParser(description="复现审查 R1 随机路况单元，并与 V2 单候选交叉验证")
    parser.add_argument("module", type=Path, help="r1_stochastic_unit.py 路径")
    parser.add_argument("--v2", type=Path, default=Path(__file__).with_name("v2_spatial_simulation.py"),
                        help="v2_spatial_simulation.py 路径（交叉验证）")
    parser.add_argument("--seed", type=int, action="append", dest="seeds")
    args = parser.parse_args()
    module = _load(args.module, "r1_stochastic_unit_under_review")
    v2 = _load(args.v2, "v2_spatial_simulation_for_crosscheck")
    _check_manifest(module)
    seeds = tuple(args.seeds or SEEDS)
    for seed in seeds:
        check_seed(module, v2, seed)
    print(f"PASS all seeds={len(seeds)} manifest=consistent v2_cross_check=consistent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
