"""R0 几何单元的独立复现审查。

审查器不重写模型逻辑，而是从订单级输出的坐标与常量完整重算每个单元：
ETA、绕行到达、C 基准（服务器 argmin）、C 处理到达、提速、承诺余量、
B 风险、可行性与拒绝原因，再与作者输出逐项比对。R0 是确定性世界，
因此“预测=实际”且未兑现率为 0 是结构性质，审查会验证该结构。

检查覆盖：
1. 版本参数清单与模块常量一致（V0、DISC_R、TAIL、SLACK、情景、种子）；
2. 每单元：所有时间量由坐标与期望乘数解析重算；
3. 基准 C 服务器 = 最早可完成 C 的非 A 骑手（确定性 argmin）；
4. b_risk 为 0/1 且由实际（=预测）到达重算；slack_used 重算；
5. feasible 当且仅当 b_risk=0 且 speedup >= delta；拒绝原因一致；
6. 确定性结构：所有可行单元 speedup >= delta（无未兑现）；
7. 边界：有限数、非负时间、概率在 [0,1]、n_feasible 不越界。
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


def _check_batch(result: dict, module: Any) -> None:
    rows = result["orders"]
    delta, slack = result["delta"], result["slack"]
    severity = {s.name: s.rain_severity for s in module.SCENARIOS}[result["scenario"]]
    em = module.TAIL_A + module.TAIL_B * 0.5
    em = 1.0 + severity * em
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
    n_feasible = 0
    for row in rows:
        cm_x, cm_y = _finite(row["cm_x"], "cm_x"), _finite(row["cm_y"], "cm_y")
        cc_x, cc_y = _finite(row["cc_x"], "cc_x"), _finite(row["cc_y"], "cc_y")
        a_x, a_y = _finite(row["a_x"], "a_x"), _finite(row["a_y"], "a_y")
        b_x, b_y = _finite(row["b_x"], "b_x"), _finite(row["b_y"], "b_y")
        t_ready = _finite(row["t_ready"], "t_ready")

        km_a_cm = _dist(a_x, a_y, cm_x, cm_y)
        km_cm_cc = _dist(cm_x, cm_y, cc_x, cc_y)
        km_cc_b = _dist(cc_x, cc_y, b_x, b_y)
        km_a_b = _dist(a_x, a_y, b_x, b_y)
        if abs(_finite(row["km_a_cm"], "km_a_cm") - km_a_cm) > EPS or \
           abs(_finite(row["km_cm_cc"], "km_cm_cc") - km_cm_cc) > EPS or \
           abs(_finite(row["km_cc_b"], "km_cc_b") - km_cc_b) > EPS or \
           abs(_finite(row["km_a_b"], "km_a_b") - km_a_b) > EPS:
            raise AssertionError(f"unit {row['unit_id']} 里程字段与坐标不一致")

        eta_b = km_a_b / v0 * em
        a_cm = km_a_cm / v0 * em
        cm_cc = km_cm_cc / v0 * em
        cc_b = km_cc_b / v0 * em
        t_b_treat = max(t_ready, a_cm) + cm_cc + cc_b
        if abs(_finite(row["eta_b"], "eta_b") - eta_b) > EPS:
            raise AssertionError(f"unit {row['unit_id']} ETA 不一致")
        if abs(_finite(row["t_b_base"], "t_b_base") - eta_b) > EPS:
            raise AssertionError(f"unit {row['unit_id']} B 基准到达不一致")
        if abs(_finite(row["t_b_treat"], "t_b_treat") - t_b_treat) > EPS:
            raise AssertionError(f"unit {row['unit_id']} B 处理到达不一致")

        # 基准 C 服务器：确定性 argmin（逐服务器重算）
        servers = []
        j = 0
        while f"s{j}_x" in row:
            servers.append((j, _finite(row[f"s{j}_x"], "sx"), _finite(row[f"s{j}_y"], "sy"),
                            _finite(row[f"s{j}_free_at"], "free_at")))
            j += 1
        if not servers:
            raise AssertionError("没有非 A 骑手")
        best_server, c_base = -1, math.inf
        for s_idx, sx, sy, free_at in servers:
            complete = max(t_ready, free_at + _dist(sx, sy, cm_x, cm_y) / v0 * em) + cm_cc
            if complete < c_base:
                c_base, best_server = complete, s_idx
        if row["server_chosen"] != best_server:
            raise AssertionError(f"unit {row['unit_id']} 基准服务器选择不一致")
        if abs(_finite(row["c_base_arrival"], "c_base") - c_base) > EPS:
            raise AssertionError(f"unit {row['unit_id']} C 基准到达不一致")

        c_treat = max(t_ready, a_cm) + cm_cc
        if abs(_finite(row["c_treat_arrival"], "c_treat") - c_treat) > EPS:
            raise AssertionError(f"unit {row['unit_id']} C 处理到达不一致")
        speedup = c_base - c_treat
        if abs(_finite(row["speedup"], "speedup") - speedup) > EPS:
            raise AssertionError(f"unit {row['unit_id']} C 提速不一致")
        slack_used = (eta_b + slack) - t_b_treat
        if abs(_finite(row["slack_used"], "slack_used") - slack_used) > EPS:
            raise AssertionError(f"unit {row['unit_id']} 承诺余量不一致")
        b_risk = 1.0 if t_b_treat > eta_b + slack else 0.0
        if abs(_finite(row["b_risk"], "b_risk") - b_risk) > EPS:
            raise AssertionError(f"unit {row['unit_id']} B 风险不一致")
        detour = km_a_cm + km_cm_cc + km_cc_b - km_a_b
        if abs(_finite(row["detour_excess_km"], "detour") - detour) > EPS:
            raise AssertionError(f"unit {row['unit_id']} 绕行超额里程不一致")
        waiting = max(0.0, t_ready - a_cm)
        if abs(_finite(row["waiting_min"], "waiting") - waiting) > EPS:
            raise AssertionError(f"unit {row['unit_id']} 备餐等待不一致")

        b_ok = b_risk == 0.0
        c_ok = speedup >= delta - EPS
        feasible = b_ok and c_ok
        if row["feasible"] != feasible:
            raise AssertionError(f"unit {row['unit_id']} 可行性不一致")
        if feasible:
            reason = None
        elif not b_ok and not c_ok:
            reason = "both"
        elif not b_ok:
            reason = "b_risk"
        else:
            reason = "c_saving"
        if row["rejection_reason"] != reason:
            raise AssertionError(f"unit {row['unit_id']} 拒绝原因不一致: {row['rejection_reason']} != {reason}")
        if feasible:
            n_feasible += 1
            if speedup < delta - EPS:
                raise AssertionError(f"unit {row['unit_id']} 确定性世界出现未兑现")
        for key in ("t_b_base", "t_b_treat", "c_base_arrival", "c_treat_arrival"):
            if _finite(row[key], key) < -EPS:
                raise AssertionError(f"unit {row['unit_id']} {key} 为负")

    if summary["n_feasible"] != n_feasible:
        raise AssertionError(f"summary.n_feasible={summary['n_feasible']} != 实际 {n_feasible}")
    if abs(_prob(summary["feasible_rate"], "feasible_rate") - n_feasible / len(rows)) > 1e-8:
        raise AssertionError("summary.feasible_rate 与实际不符")
    for name, value in summary.items():
        if "rate" in name:
            _prob(value, f"summary.{name}")


def check_seed(module: Any, seed: int) -> None:
    for scenario in module.SCENARIOS:
        result = module.run_scenario(
            scenario=scenario, seed=seed, n_units=MANIFEST["n_units"],
            slack=MANIFEST["SLACK"], delta=MANIFEST["delta"])
        _check_batch(result, module)
        print(f"PASS seed={seed} scenario={scenario.name}")


def _load_module(path: Path) -> Any:
    spec = importlib.util.spec_from_file_location("r0_geometry_unit_under_review", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模拟器: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main() -> int:
    parser = argparse.ArgumentParser(description="复现审查 R0 确定性几何单元")
    parser.add_argument("module", type=Path, help="r0_geometry_unit.py 路径")
    parser.add_argument("--seed", type=int, action="append", dest="seeds")
    args = parser.parse_args()
    module = _load_module(args.module)
    _check_manifest(module)
    seeds = tuple(args.seeds or SEEDS)
    for seed in seeds:
        check_seed(module, seed)
    print(f"PASS all seeds={len(seeds)} manifest=consistent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
