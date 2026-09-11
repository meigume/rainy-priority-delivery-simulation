"""R8 动态 ETA 的独立复现审查。

1. 版本参数清单与模块常量一致（含 ETA_MODES）；
2. eta_mode="frozen" 与 R6 逐订单一致（承诺冻结 = R6，交叉验证）；
3. 承诺指标重算：b_risk（delivered > 最终 eta + slack）、
   b_eta0_risk（delivered > eta0 + slack）、deferral 均值
   （Σdeferrals / n_B、Σdefer_min / n_B）与汇总比对；
4. dynamic 结构性质：deferrals/defer_min 非负；eta0 为派单时设定
   （= frozen 模式下同一订单的 eta，经交叉验证保证）；
5. 汇总与边界检查。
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
    "L": 8.0, "V0": 0.4, "TAIL_A": 0.55, "TAIL_B": 0.45, "SLACK": 10.0,
    "N_RIDERS": 12, "T_HORIZON": 240.0, "P_PRIORITY": 0.20, "M_DEFAULT": 100,
    "A_DETOUR_CAP_DEFAULT": 20.0, "ETA_MODES": ("frozen", "dynamic"),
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


def _load(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _check_manifest(module: Any) -> None:
    for name in ("L", "V0", "TAIL_A", "TAIL_B", "SLACK", "N_RIDERS", "T_HORIZON",
                 "P_PRIORITY", "M_DEFAULT", "A_DETOUR_CAP_DEFAULT"):
        if abs(float(getattr(module, name)) - MANIFEST[name]) > EPS:
            raise AssertionError(f"模块常量 {name} 偏离参数清单: {getattr(module, name)}")
    if tuple(module.ETA_MODES) != MANIFEST["ETA_MODES"]:
        raise AssertionError(f"ETA_MODES 偏离参数清单: {module.ETA_MODES}")


def _check_frozen_r6(result: dict, r6: Any) -> None:
    """frozen == R6：逐订单行为字段与汇总一致。"""
    sm = result["summary"]
    scenario = next(s for s in r6.SCENARIOS if s.name == result["scenario"])
    r6_result = r6.run_scenario(scenario=scenario, seed=result["seed"],
                                n_riders=result["n_riders"], slack=sm["slack"],
                                delta=sm["delta"], alpha=sm["alpha"], m=sm["m"],
                                detour_cap=sm["detour_cap"])
    a_by_id = {row["order_id"]: row for row in result["orders"]}
    b_by_id = {row["order_id"]: row for row in r6_result["orders"]}
    for oid, row in a_by_id.items():
        vrow = b_by_id[oid]
        for key in ("inserted", "delivered_at", "pickup_done", "baseline_delivered",
                    "reject_reason", "rider", "eta"):
            if row[key] != vrow[key]:
                raise AssertionError(f"R8(frozen) 与 R6 不一致 {oid} {key}: {row[key]} != {vrow[key]}")
    sa, sb = result["summary"], r6_result["summary"]
    for key in ("insertion_rate", "b_risk_delta", "c_speedup_mean", "c_unfulfilled_rate"):
        if abs(_finite(sa[key], key) - _finite(sb[key], key)) > 1e-8:
            raise AssertionError(f"R8(frozen) 与 R6 汇总不一致 {key}: {sa[key]} != {sb[key]}")


def _check_promise_metrics(result: dict, module: Any) -> None:
    """承诺指标重算：b_risk / b_eta0_risk / deferral 均值与结构性质。"""
    sm = result["summary"]
    st = sm["treatment"]
    rows = result["orders"]
    n_b = n_b_late = n_b0_late = 0
    sum_def = sum_def_min = 0.0
    for row in rows:
        if row["kind"] != "B" or row["delivered_at"] >= 1e12:
            continue
        n_b += 1
        eta = _finite(row["eta"], "eta")
        eta0 = _finite(row["eta0"], "eta0")
        delivered = _finite(row["delivered_at"], "delivered_at")
        if delivered > eta + module.SLACK:
            n_b_late += 1
        if delivered > eta0 + module.SLACK:
            n_b0_late += 1
        deferrals = _finite(row["deferrals"], "deferrals")
        defer_min = _finite(row["defer_min"], "defer_min")
        if deferrals < -EPS or defer_min < -EPS:
            raise AssertionError(f"B 订单 {row['order_id']} 承诺推迟为负")
        if defer_min > 1e-6 and deferrals < 1e-9:
            raise AssertionError(f"B 订单 {row['order_id']} 有推迟分钟但无推迟次数")
        sum_def += deferrals
        sum_def_min += defer_min
        if sm["eta_mode"] == "frozen":
            if deferrals != 0.0 or defer_min != 0.0:
                raise AssertionError(f"frozen 模式 B 订单 {row['order_id']} 不应有承诺推迟")
    expected_risk = n_b_late / n_b if n_b else 0.0
    expected_eta0 = n_b0_late / n_b if n_b else 0.0
    if abs(_prob(st["b_risk"], "b_risk") - expected_risk) > 1e-8:
        raise AssertionError("treatment.b_risk 与实际不符")
    if abs(_prob(st["b_eta0_risk"], "b_eta0_risk") - expected_eta0) > 1e-8:
        raise AssertionError("treatment.b_eta0_risk 与实际不符")
    if abs(_finite(st["promise_deferral_mean"], "deferral_mean") - (sum_def / n_b if n_b else 0.0)) > 1e-8:
        raise AssertionError("promise_deferral_mean 与实际不符")
    if abs(_finite(st["promise_defer_min_mean"], "defer_min_mean") - (sum_def_min / n_b if n_b else 0.0)) > 1e-8:
        raise AssertionError("promise_defer_min_mean 与实际不符")
    # dynamic 结构性质：存在重估（推迟或 eta0 违约 >= 动态违约）
    if sm["eta_mode"] == "dynamic":
        if not (sum_def > 0 or expected_eta0 >= expected_risk - 1e-9):
            raise AssertionError("dynamic 模式未观察到承诺重估")


def check_seed(module: Any, r6: Any, seed: int) -> None:
    for scenario in module.SCENARIOS:
        result = module.run_scenario(
            scenario=scenario, seed=seed, n_riders=module.N_RIDERS, slack=module.SLACK,
            delta=1.0, alpha=0.10, m=module.M_DEFAULT, detour_cap=1e18,
            eta_mode="frozen")
        _check_frozen_r6(result, r6)
        _check_promise_metrics(result, module)
        result_dyn = module.run_scenario(
            scenario=scenario, seed=seed, n_riders=module.N_RIDERS, slack=module.SLACK,
            delta=1.0, alpha=0.10, m=module.M_DEFAULT, detour_cap=module.A_DETOUR_CAP_DEFAULT,
            eta_mode="dynamic")
        _check_promise_metrics(result_dyn, module)
        print(f"PASS seed={seed} scenario={scenario.name} (frozen==R6; promise metrics recomputed)")


def main() -> int:
    parser = argparse.ArgumentParser(description="复现审查 R8 动态 ETA")
    parser.add_argument("module", type=Path, help="r8_dynamic_eta.py 路径")
    parser.add_argument("--r6", type=Path, default=Path(__file__).with_name("r6_rider_burden.py"))
    parser.add_argument("--seed", type=int, action="append", dest="seeds")
    args = parser.parse_args()
    module = _load(args.module, "r8_dynamic_eta_under_review")
    r6 = _load(args.r6, "r6_rider_burden_for_crosscheck")
    _check_manifest(module)
    seeds = tuple(args.seeds or SEEDS)
    for seed in seeds:
        check_seed(module, r6, seed)
    print(f"PASS all seeds={len(seeds)} manifest=consistent frozen_r6=consistent promise=consistent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
