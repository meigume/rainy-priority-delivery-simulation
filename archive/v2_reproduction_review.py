"""V2 空间插单单元仿真的独立复现审查。

审查器不重写模型逻辑，而是从订单级输出中的坐标、随机抽取和常量
完整重算每个单元：预测指标、准入与选择、实际到达、B 风险、C 实际节省，
再与作者输出逐项比对。常量与参数清单硬编码在本脚本中；模块若偏离
该清单，直接失败——参数或模型规则的任何变化都会使旧结论失效。

检查覆盖：
1. 版本参数清单与模块常量一致（V0、右尾结构、SLACK、情景、种子）；
2. 每单元：候选 A 的预测 ETA/B 风险/C 节省/增量时间由坐标重算；
3. 准入：admitted 当且仅当存在 eligible 候选；chosen 为 eligible 中
   预测增量时间最小者（并列取下标小者）；
4. 拒绝原因由逐候选预测指标重算；
5. 实际到达由坐标与路段乘数重算（同路段乘数在基准/处理中共用，CRN）；
6. B 风险必须由实际到达事件重算，不能取预测值；
7. C 实际节省 = 同一 C 的 c_base_arrival - c_treat_arrival；
8. 边界：有限数、非负时间、概率在 [0,1]、拒绝原因合法、n_admitted 不越界。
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

# 版本参数清单（与 docs/v2-editorial-decision.md 的版本元组一致）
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


def _check_manifest(module: Any) -> None:
    for name in ("V0", "DISC_R", "TAIL_A", "TAIL_B", "SLACK"):
        if abs(float(getattr(module, name)) - MANIFEST[name]) > EPS:
            raise AssertionError(f"模块常量 {name} 偏离参数清单: {getattr(module, name)}")
    scenarios = [(s.rain, s.rain_severity, s.peak) for s in module.SCENARIOS]
    if scenarios != MANIFEST["scenarios"]:
        raise AssertionError(f"SCENARIOS 偏离参数清单: {scenarios}")


def _e_mult(severity: float, module: Any) -> float:
    return 1.0 + severity * (module.TAIL_A + module.TAIL_B * 0.5)


def _check_batch(result: dict, module: Any) -> None:
    rows = result["orders"]
    n_cand = result["n_candidates"]
    delta, alpha = result["delta"], result["alpha"]
    severity = {s.name: s.rain_severity for s in module.SCENARIOS}[result["scenario"]]
    em = _e_mult(severity, module)
    v0 = module.V0
    slack = module.SLACK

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
        assert isinstance(row["admitted"], bool)
        assert row["rejection_reason"] in {None, "b_risk", "c_saving", "mixed"}
        assert (row["admitted"]) == (row["chosen"] is not None)
        cm_x, cm_y = _finite(row["cm_x"], "cm_x"), _finite(row["cm_y"], "cm_y")
        cc_x, cc_y = _finite(row["cc_x"], "cc_x"), _finite(row["cc_y"], "cc_y")
        t_ready = _finite(row["t_ready"], "t_ready")
        u_mc = _finite(row["u_mc"], "u_mc")

        # 基准 C 服务器：最早可完成 C 的非 A 骑手（期望口径，逐服务器重算）
        best_server, best_base = -1, math.inf
        servers = []
        j = 0
        while f"s{j}_x" in row:
            servers.append((j, _finite(row[f"s{j}_x"], "sx"), _finite(row[f"s{j}_y"], "sy"),
                            _finite(row[f"s{j}_free_at"], "free_at"), _finite(row[f"s{j}_u_icm"], "u_icm")))
            j += 1
        if not servers:
            raise AssertionError("没有非 A 骑手")
        cm_cc_exp = _dist(cm_x, cm_y, cc_x, cc_y) / v0 * em
        for s_idx, sx, sy, free_at, _u in servers:
            complete = max(t_ready, free_at + _dist(sx, sy, cm_x, cm_y) / v0 * em) + cm_cc_exp
            if complete < best_base:
                best_base, best_server = complete, s_idx
        if row["server_chosen"] != best_server:
            raise AssertionError(f"unit {row['unit_id']} 基准服务器选择不一致")

        preds = []
        for i in range(n_cand):
            a_x, a_y = _finite(row[f"c{i}_a_x"], "a_x"), _finite(row[f"c{i}_a_y"], "a_y")
            b_x, b_y = _finite(row[f"c{i}_b_x"], "b_x"), _finite(row[f"c{i}_b_y"], "b_y")
            u_ab, u_am = _finite(row[f"c{i}_u_ab"], "u_ab"), _finite(row[f"c{i}_u_am"], "u_am")
            eta_b = _dist(a_x, a_y, b_x, b_y) / v0 * em
            a_cm = _dist(a_x, a_y, cm_x, cm_y) / v0 * em
            cc_b = _dist(cc_x, cc_y, b_x, b_y) / v0 * em
            t_c_treat = max(t_ready, a_cm) + cm_cc_exp
            t_b_treat = max(t_ready, a_cm) + cm_cc_exp + cc_b
            risk = 1.0 if t_b_treat > eta_b + slack else 0.0
            saving = best_base - t_c_treat
            incr = (t_b_treat + t_c_treat) - (eta_b + best_base)
            if abs(_finite(row[f"c{i}_eta_b"], "eta_b") - eta_b) > EPS:
                raise AssertionError(f"unit {row['unit_id']} c{i} ETA 不一致")
            if abs(_finite(row[f"c{i}_pred_b_risk"], "pred_risk") - risk) > EPS:
                raise AssertionError(f"unit {row['unit_id']} c{i} 预测 B 风险不一致")
            if abs(_finite(row[f"c{i}_pred_c_saving"], "pred_saving") - saving) > EPS:
                raise AssertionError(f"unit {row['unit_id']} c{i} 预测 C 节省不一致")
            if abs(_finite(row[f"c{i}_pred_incr"], "pred_incr") - incr) > EPS:
                raise AssertionError(f"unit {row['unit_id']} c{i} 预测增量时间不一致")
            eligible = bool(risk <= alpha + EPS and saving >= delta - EPS)
            if row[f"c{i}_eligible"] != eligible:
                raise AssertionError(f"unit {row['unit_id']} c{i} eligible 不一致")
            preds.append({"i": i, "eta_b": eta_b, "risk": risk, "saving": saving, "incr": incr,
                          "eligible": eligible})
        eligible = [p for p in preds if p["eligible"]]
        if row["admitted"]:
            chosen = row["chosen"]
            expected_chosen = min(eligible, key=lambda p: (p["incr"], p["i"]))["i"]
            if chosen != expected_chosen:
                raise AssertionError(
                    f"unit {row['unit_id']} 平台选择不一致: chosen={chosen}, 应为 {expected_chosen}")
            n_admitted += 1
            p = preds[chosen]
            if p["eta_b"] != preds[chosen]["eta_b"] or not p["eligible"]:
                raise AssertionError(f"unit {row['unit_id']} chosen 不在 eligible 集合中")
        else:
            if eligible:
                raise AssertionError(f"unit {row['unit_id']} 未准入但存在 eligible 候选")
            if all(p["risk"] > alpha + EPS for p in preds):
                expected_reason = "b_risk"
            elif all(p["saving"] < delta - EPS for p in preds):
                expected_reason = "c_saving"
            else:
                expected_reason = "mixed"
            if row["rejection_reason"] != expected_reason:
                raise AssertionError(
                    f"unit {row['unit_id']} 拒绝原因不一致: {row['rejection_reason']} != {expected_reason}")

        # 实际到达：由坐标、常量与路段乘数重算（CRN：两模式共用乘数）
        mult = lambda u: 1.0 + severity * (module.TAIL_A + module.TAIL_B * u)  # noqa: E731
        cm_cc_act = _dist(cm_x, cm_y, cc_x, cc_y) / v0 * mult(u_mc)
        b_base = []
        for i in range(n_cand):
            a_x, a_y = _finite(row[f"c{i}_a_x"], "a_x"), _finite(row[f"c{i}_a_y"], "a_y")
            b_x, b_y = _finite(row[f"c{i}_b_x"], "b_x"), _finite(row[f"c{i}_b_y"], "b_y")
            b_base.append(_dist(a_x, a_y, b_x, b_y) / v0 * mult(_finite(row[f"c{i}_u_ab"], "u_ab")))
        chosen_server = next(s for s in servers if s[0] == row["server_chosen"])
        s_idx, sx, sy, free_at, u_icm = chosen_server
        c_base = max(t_ready, free_at + _dist(sx, sy, cm_x, cm_y) / v0 * mult(u_icm)) + cm_cc_act
        b_treat = list(b_base)
        chosen = row["chosen"]
        if chosen is not None:
            a_x, a_y = _finite(row[f"c{chosen}_a_x"], "a_x"), _finite(row[f"c{chosen}_a_y"], "a_y")
            b_x, b_y = _finite(row[f"c{chosen}_b_x"], "b_x"), _finite(row[f"c{chosen}_b_y"], "b_y")
            a_cm = _dist(a_x, a_y, cm_x, cm_y) / v0 * mult(_finite(row[f"c{chosen}_u_am"], "u_am"))
            cc_b = _dist(cc_x, cc_y, b_x, b_y) / v0 * mult(_finite(row[f"c{chosen}_u_ab"], "u_ab"))
            b_treat[chosen] = max(t_ready, a_cm) + cm_cc_act + cc_b
            c_treat = max(t_ready, a_cm) + cm_cc_act
        else:
            c_treat = c_base
        if abs(_finite(row["c_base_arrival"], "c_base") - c_base) > EPS:
            raise AssertionError(f"unit {row['unit_id']} C 基准到达不一致")
        if abs(_finite(row["c_treat_arrival"], "c_treat") - c_treat) > EPS:
            raise AssertionError(f"unit {row['unit_id']} C 处理到达不一致")
        if abs(_finite(row["c_speedup_actual"], "c_speedup") - (c_base - c_treat)) > EPS:
            raise AssertionError(f"unit {row['unit_id']} C 实际节省不是两模式到达差")
        for i in range(n_cand):
            if abs(_finite(row[f"c{i}_b_base_arrival"], "b_base") - b_base[i]) > EPS:
                raise AssertionError(f"unit {row['unit_id']} c{i} B 基准到达不一致")
            if abs(_finite(row[f"c{i}_b_treat_arrival"], "b_treat") - b_treat[i]) > EPS:
                raise AssertionError(f"unit {row['unit_id']} c{i} B 处理到达不一致")
            risk_base = 1.0 if b_base[i] > preds[i]["eta_b"] + slack else 0.0
            risk_treat = 1.0 if b_treat[i] > preds[i]["eta_b"] + slack else 0.0
            if abs(_finite(row[f"c{i}_b_risk_base"], "risk_base") - risk_base) > EPS:
                raise AssertionError(f"unit {row['unit_id']} c{i} B 基准风险不一致")
            if abs(_finite(row[f"c{i}_b_risk_treat"], "risk_treat") - risk_treat) > EPS:
                raise AssertionError(f"unit {row['unit_id']} c{i} B 处理风险不一致")
            if not row["admitted"] or i != chosen:
                if abs(b_treat[i] - b_base[i]) > EPS:
                    raise AssertionError(f"unit {row['unit_id']} c{i} 未受影响 B 被重排")
        if row["admitted"]:
            p = preds[chosen]
            if abs(_finite(row["b_risk_treat_chosen"], "b_risk_chosen") - (1.0 if b_treat[chosen] > p["eta_b"] + slack else 0.0)) > EPS:
                raise AssertionError(f"unit {row['unit_id']} 所选 B 处理风险不一致")
            if abs(_finite(row["chosen_incr_actual"], "incr_actual")
                   - ((b_treat[chosen] + c_treat) - (b_base[chosen] + c_base))) > EPS:
                raise AssertionError(f"unit {row['unit_id']} 实际系统增量时间不一致")

        # 边界：时间有限且非负
        for key in ("c_base_arrival", "c_treat_arrival"):
            if _finite(row[key], key) < -EPS:
                raise AssertionError(f"unit {row['unit_id']} {key} 为负")

    if summary["n_admitted"] != n_admitted:
        raise AssertionError(f"summary.n_admitted={summary['n_admitted']} != 实际 {n_admitted}")
    if summary["admission_rate"] != n_admitted / len(rows):
        raise AssertionError("summary.admission_rate 与实际不符")
    # 汇总 B 风险与 C 节省由订单级重算
    b_risk_inserted = [row["b_risk_treat_chosen"] for row in rows if row["admitted"]]
    expected = sum(b_risk_inserted) / len(b_risk_inserted) if b_risk_inserted else 0.0
    if abs(_prob(summary["b_risk_inserted"], "b_risk_inserted") - expected) > 1e-8:
        raise AssertionError("summary.b_risk_inserted 不是所选 B 实际到达事件比例")
    c_speed_admitted = [row["c_speedup_actual"] for row in rows if row["admitted"]]
    expected_mean = sum(c_speed_admitted) / len(c_speed_admitted) if c_speed_admitted else 0.0
    if abs(_finite(summary["c_speedup_mean_admitted"], "c_speed_mean") - expected_mean) > 1e-8:
        raise AssertionError("summary.c_speedup_mean_admitted 不是订单级实际节省均值")
    expected_unfulfilled = (
        sum(1 for row in rows if row["admitted"] and row["c_speedup_actual"] < delta) / len(c_speed_admitted)
        if c_speed_admitted else 0.0
    )
    if abs(_prob(summary["c_unfulfilled_speedup_rate"], "unfulfilled") - expected_unfulfilled) > 1e-8:
        raise AssertionError("summary.c_unfulfilled_speedup_rate 与实际不符")
    for name, value in summary.items():
        if ("risk" in name or "rate" in name) and "rejection" not in name:
            _prob(value, f"summary.{name}")


def check_seed(module: Any, seed: int) -> None:
    for scenario in module.SCENARIOS:
        result = module.run_batch(
            scenario=scenario, seed=seed, n_units=MANIFEST["n_units"],
            n_candidates=MANIFEST["n_candidates"], delta=MANIFEST["delta"],
            alpha=MANIFEST["alpha"])
        _check_batch(result, module)
        print(f"PASS seed={seed} scenario={scenario.name}")


def _load_module(path: Path) -> Any:
    spec = importlib.util.spec_from_file_location("v2_spatial_simulation_under_review", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模拟器: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main() -> int:
    parser = argparse.ArgumentParser(description="复现审查 V2 空间插单单元仿真")
    parser.add_argument("module", type=Path, help="v2_spatial_simulation.py 路径")
    parser.add_argument("--seed", type=int, action="append", dest="seeds")
    args = parser.parse_args()
    module = _load_module(args.module)
    _check_manifest(module)
    for seed in tuple(args.seeds or SEEDS):
        check_seed(module, seed)
    print(f"PASS all seeds={len(tuple(args.seeds or SEEDS))} manifest=consistent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
