"""R2 平台选择单元的独立复现审查。

审查器不重写模型逻辑，而是从订单级输出的坐标、路段乘数与常量完整重算
每个单元：逐候选预测、eligible 过滤、平台选择、实际到达、B 风险、
C 实际节省与未兑现，再与作者输出逐项比对。交叉验证两层：
1. R2(n_candidates=2) == V2(n_candidates=2)：同 seed/情景逐单元
   逐字段数值一致（生成顺序、选择规则、输出字段同构）；
2. R2(n_candidates=1) == R1：同格点汇总等价（数值容差 1e-8），
   拒绝原因按单候选双败口径映射（R2 的 b_risk ↔ R1 的 both 条件）。

检查覆盖：版本参数清单；逐候选预测与 eligible；选择 argmin；
实际到达解析重算；B 风险由实际到达重算；C 节省与未兑现；边界。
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
    "n_candidates": 2,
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
    n_cand = result["n_candidates"]
    delta, alpha, slack = result["delta"], result["alpha"], result["slack"]
    severity = {s.name: s.rain_severity for s in module.SCENARIOS}[result["scenario"]]
    v0 = module.V0
    em = 1.0 + severity * (module.TAIL_A + module.TAIL_B * 0.5)
    mult = lambda u: 1.0 + severity * (module.TAIL_A + module.TAIL_B * u)  # noqa: E731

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
        t_ready = _finite(row["t_ready"], "t_ready")
        u_mc = _finite(row["u_mc"], "u_mc")
        assert row["admitted"] is (row["chosen"] is not None)
        assert row["rejection_reason"] in {None, "b_risk", "c_saving", "mixed"}

        cm_cc_pred = _dist(cm_x, cm_y, cc_x, cc_y) / v0 * em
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
            complete = max(t_ready, free_at + _dist(sx, sy, cm_x, cm_y) / v0 * em) + cm_cc_pred
            if complete < c_base_pred:
                c_base_pred, best_server = complete, s_idx
        if row["server_chosen"] != best_server:
            raise AssertionError(f"unit {row['unit_id']} 基准服务器选择不一致")

        preds = []
        for i in range(n_cand):
            a_x, a_y = _finite(row[f"c{i}_a_x"], "a_x"), _finite(row[f"c{i}_a_y"], "a_y")
            b_x, b_y = _finite(row[f"c{i}_b_x"], "b_x"), _finite(row[f"c{i}_b_y"], "b_y")
            u_ab, u_am = _finite(row[f"c{i}_u_ab"], "u_ab"), _finite(row[f"c{i}_u_am"], "u_am")
            km_a_b = _dist(a_x, a_y, b_x, b_y)
            km_a_cm = _dist(a_x, a_y, cm_x, cm_y)
            km_cc_b = _dist(cc_x, cc_y, b_x, b_y)
            eta_b = km_a_b / v0 * em
            a_cm = km_a_cm / v0 * em
            cc_b = km_cc_b / v0 * em
            t_c_treat = max(t_ready, a_cm) + cm_cc_pred
            t_b_treat = max(t_ready, a_cm) + cm_cc_pred + cc_b
            risk = 1.0 if t_b_treat > eta_b + slack else 0.0
            saving = c_base_pred - t_c_treat
            incr = (t_b_treat + t_c_treat) - (eta_b + c_base_pred)
            eligible = risk <= alpha and saving >= delta - EPS
            for key, value in (("eta_b", eta_b), ("pred_b_risk", risk),
                               ("pred_c_saving", saving), ("pred_incr", incr)):
                if abs(_finite(row[f"c{i}_{key}"], f"c{i}_{key}") - value) > EPS:
                    raise AssertionError(f"unit {row['unit_id']} c{i} {key} 不一致")
            if row[f"c{i}_eligible"] != eligible:
                raise AssertionError(f"unit {row['unit_id']} c{i} eligible 不一致")
            preds.append({"i": i, "eta_b": eta_b, "eligible": eligible,
                          "km_a_b": km_a_b, "km_a_cm": km_a_cm, "km_cc_b": km_cc_b})

        eligible = [p for p in preds if p["eligible"]]
        if row["admitted"]:
            chosen = row["chosen"]
            expected = min(eligible, key=lambda p: (p["i"] and row[f"c{p['i']}_pred_incr"], p["i"]))["i"]
            expected = min(eligible, key=lambda p: (row[f"c{p['i']}_pred_incr"], p["i"]))["i"]
            if chosen != expected:
                raise AssertionError(f"unit {row['unit_id']} 平台选择不一致: {chosen} != {expected}")
            if not preds[chosen]["eligible"]:
                raise AssertionError(f"unit {row['unit_id']} chosen 不在 eligible 集合")
            n_admitted += 1
        else:
            if eligible:
                raise AssertionError(f"unit {row['unit_id']} 未准入但存在 eligible 候选")
            if all(p["eligible"] is False and row[f"c{p['i']}_pred_b_risk"] > alpha for p in preds):
                expected_reason = "b_risk"
            elif all(row[f"c{p['i']}_pred_c_saving"] < delta - EPS for p in preds):
                expected_reason = "c_saving"
            else:
                expected_reason = "mixed"
            if row["rejection_reason"] != expected_reason:
                raise AssertionError(
                    f"unit {row['unit_id']} 拒绝原因不一致: {row['rejection_reason']} != {expected_reason}")

        # 实际：随机乘数
        cm_cc_act = _dist(cm_x, cm_y, cc_x, cc_y) / v0 * mult(u_mc)
        b_base = []
        for i in range(n_cand):
            a_x, a_y = _finite(row[f"c{i}_a_x"], "a_x"), _finite(row[f"c{i}_a_y"], "a_y")
            b_x, b_y = _finite(row[f"c{i}_b_x"], "b_x"), _finite(row[f"c{i}_b_y"], "b_y")
            b_base.append(_dist(a_x, a_y, b_x, b_y) / v0 * mult(_finite(row[f"c{i}_u_ab"], "u_ab")))
        srv = next(s for s in servers if s[0] == best_server)
        c_base_act = max(t_ready, srv[3] + _dist(srv[1], srv[2], cm_x, cm_y) / v0 * mult(srv[4])) + cm_cc_act
        b_treat = list(b_base)
        chosen = row["chosen"]
        if chosen is None:
            c_treat_act = c_base_act
        else:
            a_x, a_y = _finite(row[f"c{chosen}_a_x"], "a_x"), _finite(row[f"c{chosen}_a_y"], "a_y")
            b_x, b_y = _finite(row[f"c{chosen}_b_x"], "b_x"), _finite(row[f"c{chosen}_b_y"], "b_y")
            a_cm = _dist(a_x, a_y, cm_x, cm_y) / v0 * mult(_finite(row[f"c{chosen}_u_am"], "u_am"))
            cc_b = _dist(cc_x, cc_y, b_x, b_y) / v0 * mult(_finite(row[f"c{chosen}_u_ab"], "u_ab"))
            b_treat[chosen] = max(t_ready, a_cm) + cm_cc_act + cc_b
            c_treat_act = max(t_ready, a_cm) + cm_cc_act
        speedup_actual = c_base_act - c_treat_act
        for key, value in (("c_base_arrival", c_base_act), ("c_treat_arrival", c_treat_act),
                           ("c_speedup_actual", speedup_actual)):
            if abs(_finite(row[key], key) - value) > EPS:
                raise AssertionError(f"unit {row['unit_id']} {key} 不一致")
        if row["unfulfilled"] != (1.0 if chosen is not None and speedup_actual < delta else 0.0):
            raise AssertionError(f"unit {row['unit_id']} unfulfilled 不一致")
        for i in range(n_cand):
            for key, value in (("b_base_arrival", b_base[i]), ("b_treat_arrival", b_treat[i])):
                if abs(_finite(row[f"c{i}_{key}"], f"c{i}_{key}") - value) > EPS:
                    raise AssertionError(f"unit {row['unit_id']} c{i} {key} 不一致")
            risk_base = 1.0 if b_base[i] > preds[i]["eta_b"] + slack else 0.0
            risk_treat = 1.0 if b_treat[i] > preds[i]["eta_b"] + slack else 0.0
            if abs(_finite(row[f"c{i}_b_risk_base"], "risk_base") - risk_base) > EPS or \
               abs(_finite(row[f"c{i}_b_risk_treat"], "risk_treat") - risk_treat) > EPS:
                raise AssertionError(f"unit {row['unit_id']} c{i} B 风险不一致")
            if chosen is None or i != chosen:
                if abs(b_treat[i] - b_base[i]) > EPS:
                    raise AssertionError(f"unit {row['unit_id']} c{i} 未受影响 B 被重排")
        if chosen is not None:
            p = preds[chosen]
            expected_risk = 1.0 if b_treat[chosen] > p["eta_b"] + slack else 0.0
            if abs(_finite(row["b_risk_treat_chosen"], "b_risk_chosen") - expected_risk) > EPS:
                raise AssertionError(f"unit {row['unit_id']} 所选 B 处理风险不一致")
            if abs(_finite(row["chosen_incr_actual"], "incr_actual")
                   - ((b_treat[chosen] + c_treat_act) - (b_base[chosen] + c_base_act))) > EPS:
                raise AssertionError(f"unit {row['unit_id']} 实际系统增量不一致")
        for key in ("c_base_arrival", "c_treat_arrival"):
            if _finite(row[key], key) < -EPS:
                raise AssertionError(f"unit {row['unit_id']} {key} 为负")

    if summary["n_admitted"] != n_admitted:
        raise AssertionError(f"summary.n_admitted={summary['n_admitted']} != 实际 {n_admitted}")
    admitted_rows = [row for row in rows if row["admitted"]]
    expected_ins = sum(row["b_risk_treat_chosen"] for row in admitted_rows) / len(admitted_rows) if admitted_rows else 0.0
    if abs(_prob(summary["b_risk_inserted"], "b_risk_inserted") - expected_ins) > 1e-8:
        raise AssertionError("summary.b_risk_inserted 与实际不符")
    expected_unful = sum(row["unfulfilled"] for row in admitted_rows) / len(admitted_rows) if admitted_rows else 0.0
    if abs(_prob(summary["c_unfulfilled_rate"], "c_unfulfilled_rate") - expected_unful) > 1e-8:
        raise AssertionError("summary.c_unfulfilled_rate 与实际不符")
    for name, value in summary.items():
        if "rate" in name:
            _prob(value, f"summary.{name}")


def _cross_check_v2(result: dict, v2: Any) -> None:
    """R2(n=2) == V2(n=2)：同 seed/情景逐单元逐字段一致。"""
    v2_result = v2.run_batch(
        scenario=next(s for s in v2.SCENARIOS if s.name == result["scenario"]),
        seed=result["seed"], n_units=result["n_units"], n_candidates=result["n_candidates"],
        delta=result["delta"], alpha=result["alpha"])
    r2_by_id = {row["unit_id"]: row for row in result["orders"]}
    v2_by_id = {row["unit_id"]: row for row in v2_result["orders"]}
    if set(r2_by_id) != set(v2_by_id):
        raise AssertionError("R2 与 V2 单元 ID 集合不一致")
    numeric_keys = [
        "c0_eta_b", "c0_pred_b_risk", "c0_pred_c_saving", "c0_pred_incr",
        "c0_b_base_arrival", "c0_b_treat_arrival", "c0_b_risk_base", "c0_b_risk_treat",
        "c1_eta_b", "c1_pred_b_risk", "c1_pred_c_saving", "c1_pred_incr",
        "c1_b_base_arrival", "c1_b_treat_arrival", "c1_b_risk_base", "c1_b_risk_treat",
        "c_base_arrival", "c_treat_arrival", "c_speedup_actual", "server_chosen",
    ]
    chosen_numeric_keys = ["b_risk_base_chosen", "b_risk_treat_chosen", "chosen_incr_actual"]
    bool_keys = ["c0_eligible", "c1_eligible"]
    for unit_id, row in r2_by_id.items():
        vrow = v2_by_id[unit_id]
        for key in numeric_keys:
            if abs(_finite(row[key], key) - _finite(vrow[key], key)) > EPS:
                raise AssertionError(
                    f"交叉验证不一致 unit={unit_id} {key}: {row[key]} != {vrow[key]}")
        for key in bool_keys:
            if row[key] != vrow[key]:
                raise AssertionError(f"交叉验证不一致 unit={unit_id} {key}: {row[key]} != {vrow[key]}")
        if row["admitted"]:
            for key in chosen_numeric_keys:
                if abs(_finite(row[key], key) - _finite(vrow[key], key)) > EPS:
                    raise AssertionError(
                        f"交叉验证不一致 unit={unit_id} {key}: {row[key]} != {vrow[key]}")
        if row["admitted"] != vrow["admitted"] or row["chosen"] != vrow["chosen"]:
            raise AssertionError(f"交叉验证不一致 unit={unit_id} admitted/chosen")
        if row["rejection_reason"] != vrow["rejection_reason"]:
            raise AssertionError(
                f"交叉验证不一致 unit={unit_id} reason: {row['rejection_reason']} != {vrow['rejection_reason']}")


def _cross_check_r1(result1: dict, r1: Any) -> None:
    """R2(n=1) == R1：同格点汇总等价（含拒绝原因双败口径映射）。"""
    scenario = next(s for s in r1.SCENARIOS if s.name == result1["scenario"])
    r1_result = r1.run_scenario(
        scenario=scenario, seed=result1["seed"], n_units=result1["n_units"],
        slack=result1["slack"], delta=result1["delta"], alpha=result1["alpha"])
    s1, s2 = result1["summary"], r1_result["summary"]
    key_map = {
        "n_admitted": "n_admitted", "admission_rate": "admission_rate",
        "b_risk_baseline_all": "b_risk_base_rate",
        "b_risk_treatment_all": "b_risk_treat_rate",
        "b_risk_inserted": "b_risk_inserted",
        "c_speedup_mean_admitted": "c_speedup_mean_admitted",
        "c_unfulfilled_rate": "c_unfulfilled_rate",
    }
    for r2_key, r1_key in key_map.items():
        if abs(_finite(s1[r2_key], r2_key) - _finite(s2[r1_key], r1_key)) > 1e-8:
            raise AssertionError(f"R2(n=1) 与 R1 汇总不一致 {r2_key}: {s1[r2_key]} != {s2[r1_key]}")
    r2_by_id = {row["unit_id"]: row for row in result1["orders"]}
    r1_by_id = {row["unit_id"]: row for row in r1_result["orders"]}
    field_map = {
        "c0_eta_b": "eta_b", "c0_pred_b_risk": "pred_risk", "c0_pred_c_saving": "pred_saving",
        "c0_b_base_arrival": "t_b_base_act", "c0_b_treat_arrival": "t_b_treat_act",
        "c0_b_risk_base": "b_risk_base", "c0_b_risk_treat": "b_risk_treat",
        "c_base_arrival": "c_base_act", "c_treat_arrival": "c_treat_act",
        "c_speedup_actual": "speedup_actual",
    }
    for unit_id, row in r2_by_id.items():
        rrow = r1_by_id[unit_id]
        for key, r1_key in field_map.items():
            if abs(_finite(row[key], key) - _finite(rrow[r1_key], r1_key)) > EPS:
                raise AssertionError(f"R2(n=1) 与 R1 单元 {unit_id} {key} 不一致")
        if row["admitted"] != rrow["admitted"]:
            raise AssertionError(f"R2(n=1) 与 R1 单元 {unit_id} admitted 不一致")
        # 拒绝原因：R1 单候选双败报 both；R2(n=1) 按 V2 语义报 b_risk
        r2_reason = row["rejection_reason"]
        r1_reason = rrow["rejection_reason"]
        if r1_reason == "both":
            expected = "b_risk" if rrow["pred_risk"] > result1["alpha"] else "c_saving"
            if r2_reason != expected:
                raise AssertionError(f"R2(n=1) 与 R1 拒绝原因不一致 unit={unit_id}: {r2_reason} != {r1_reason}")
        elif r2_reason != r1_reason:
            raise AssertionError(f"R2(n=1) 与 R1 拒绝原因不一致 unit={unit_id}: {r2_reason} != {r1_reason}")


def check_seed(module: Any, v2: Any, r1: Any, seed: int) -> None:
    for scenario in module.SCENARIOS:
        result = module.run_scenario(
            scenario=scenario, seed=seed, n_units=MANIFEST["n_units"],
            n_candidates=MANIFEST["n_candidates"], slack=MANIFEST["SLACK"],
            delta=MANIFEST["delta"], alpha=MANIFEST["alpha"])
        _check_batch(result, module)
        _cross_check_v2(result, v2)
        result1 = module.run_scenario(
            scenario=scenario, seed=seed, n_units=MANIFEST["n_units"], n_candidates=1,
            slack=MANIFEST["SLACK"], delta=MANIFEST["delta"], alpha=MANIFEST["alpha"])
        _check_batch(result1, module)
        _cross_check_r1(result1, r1)
        print(f"PASS seed={seed} scenario={scenario.name} (V2 n=2 + R1 n=1 cross-checks)")


def main() -> int:
    parser = argparse.ArgumentParser(description="复现审查 R2 平台选择单元（三层交叉验证）")
    parser.add_argument("module", type=Path, help="r2_selection_unit.py 路径")
    parser.add_argument("--v2", type=Path, default=Path(__file__).with_name("v2_spatial_simulation.py"))
    parser.add_argument("--r1", type=Path, default=Path(__file__).with_name("r1_stochastic_unit.py"))
    parser.add_argument("--seed", type=int, action="append", dest="seeds")
    args = parser.parse_args()
    module = _load(args.module, "r2_selection_unit_under_review")
    v2 = _load(args.v2, "v2_spatial_simulation_for_crosscheck")
    r1 = _load(args.r1, "r1_stochastic_unit_for_crosscheck")
    _check_manifest(module)
    seeds = tuple(args.seeds or SEEDS)
    for seed in seeds:
        check_seed(module, v2, r1, seed)
    print(f"PASS all seeds={len(seeds)} manifest=consistent v2=consistent r1=consistent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
