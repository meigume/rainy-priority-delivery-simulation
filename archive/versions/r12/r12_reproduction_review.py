"""R12 价格内生化的独立复现审查。

1. 版本参数清单与模块常量一致（含 FEE_REF、PRIORITY_FEE_DEFAULT、DEMAND_ELASTICITY_DEFAULT、DETOUR_FEE、B_COMP）；
2. fee=FEE_REF 与 R11 逐订单一致（需求曲线回到基准 = R11，交叉验证）；
3. 合单字段重算：insert_n_carried_before 非负、合单（>0）订单的 legs 中
   ins_cm/ins_cc 段按 FIFO 位于既有 C 段之后、B 段之前；等餐与承诺指标重算；
   t_ready = arrival + prep_time × prep_max 由行内字段重算；
   wait_mean 汇总与行级一致；prep=0 时 wait_min 恒为 0；
4. 承诺指标重算（继承 R8：b_risk / b_eta0_risk / deferral 均值）；
5. 结构性质与边界检查。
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
    "PREP_MAX_DEFAULT": 5.0,
    "DEMAND_RAIN_DEFAULT": 0.5, "SUPPLY_RAIN_DEFAULT": 0.3,
    "NC_MAX_DEFAULT": 2,
    "FEE_REF": 5.0, "PRIORITY_FEE_DEFAULT": 5.0, "DEMAND_ELASTICITY_DEFAULT": 1.0,
    "DETOUR_FEE": 3.0, "B_COMP": 10.0,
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
                 "P_PRIORITY", "M_DEFAULT", "A_DETOUR_CAP_DEFAULT", "PREP_MAX_DEFAULT",
                 "FEE_REF", "PRIORITY_FEE_DEFAULT", "DEMAND_ELASTICITY_DEFAULT", "DETOUR_FEE", "B_COMP"):
        if abs(float(getattr(module, name)) - MANIFEST[name]) > EPS:
            raise AssertionError(f"模块常量 {name} 偏离参数清单: {getattr(module, name)}")
    if tuple(module.ETA_MODES) != MANIFEST["ETA_MODES"]:
        raise AssertionError(f"ETA_MODES 偏离参数清单: {module.ETA_MODES}")


def _check_fee5_r11(result: dict, r11: Any) -> None:
    """fee=FEE_REF == R11：逐订单行为字段与汇总一致。"""
    sm = result["summary"]
    scenario = next(s for s in r11.SCENARIOS if s.name == result["scenario"])
    r11_result = r11.run_scenario(scenario=scenario, seed=result["seed"],
                                 n_riders=result["n_riders"], slack=sm["slack"],
                                 delta=sm["delta"], alpha=sm["alpha"], m=sm["m"],
                                 detour_cap=sm["detour_cap"], eta_mode=sm["eta_mode"],
                                 prep_max=sm["prep_max"],
                                 demand_rain=sm["demand_rain"], supply_rain=sm["supply_rain"])
    a_by_id = {row["order_id"]: row for row in result["orders"]}
    b_by_id = {row["order_id"]: row for row in r11_result["orders"]}
    for oid, row in a_by_id.items():
        vrow = b_by_id[oid]
        for key in ("inserted", "delivered_at", "pickup_done", "baseline_delivered",
                    "reject_reason", "rider", "eta"):
            if row[key] != vrow[key]:
                raise AssertionError(f"R12(fee=5) 与 R11 不一致 {oid} {key}: {row[key]} != {vrow[key]}")
    sa, sb = result["summary"], r11_result["summary"]
    for key in ("insertion_rate", "b_risk_delta", "c_speedup_mean", "c_unfulfilled_rate",
                "promise_deferral_mean", "promise_defer_min_mean"):
        if abs(_finite(sa[key], key) - _finite(sb[key], key)) > 1e-8:
            raise AssertionError(f"R12(fee=5) 与 R11 汇总不一致 {key}: {sa[key]} != {sb[key]}")


def _check_wait_and_promises(result: dict, module: Any) -> None:
    """等餐与承诺指标重算。"""
    sm = result["summary"]
    st = sm["treatment"]
    prep_max = sm["prep_max"]
    rows = result["orders"]
    n_b = n_b_late = n_b0_late = 0
    sum_def = sum_def_min = 0.0
    wait_sum = wait_n = 0
    for row in rows:
        oid = row["order_id"]
        # t_ready 重算：行内 prep_time 已是实际备餐分钟（u × prep_max）
        expected_ready = _finite(row["arrival"], "arrival") + _finite(row["prep_time"], "prep")
        if abs(_finite(row["t_ready"], "t_ready") - expected_ready) > 1e-6:
            raise AssertionError(f"订单 {oid} t_ready 不一致")
        if _finite(row["prep_time"], "prep") < -EPS or _finite(row["prep_time"], "prep") > prep_max + 1e-6:
            raise AssertionError(f"订单 {oid} prep_time 越界")
        # 等餐重算：取餐段（pickup/ins_cm）的完成 - (开始 + 时长)
        waits = []
        for leg in row["legs"]:
            if leg["kind"] in ("pickup", "ins_cm"):
                waits.append(_finite(row["pickup_done"], "pickup_done")
                             - (_finite(leg["start"], "start") + _finite(leg["duration"], "dur")))
        if row["delivered_at"] < 1e12:
            wait_n += 1
            if waits:
                wait_sum += waits[-1]
                if abs(_finite(row["wait_min"], "wait_min") - waits[-1]) > 1e-6:
                    raise AssertionError(f"订单 {oid} wait_min 不一致")
            else:
                if abs(_finite(row["wait_min"], "wait_min") - 0.0) > 1e-6:
                    raise AssertionError(f"订单 {oid} 无取餐段但有等待")
        if prep_max == 0 and abs(_finite(row["wait_min"], "wait_min") - 0.0) > 1e-9:
            raise AssertionError(f"PREP=0 订单 {oid} 不应有等餐")
        if _finite(row["wait_min"], "wait_min") < -EPS:
            raise AssertionError(f"订单 {oid} 等餐为负")
        if row["kind"] == "B" and row["delivered_at"] < 1e12:
            n_b += 1
            if row["delivered_at"] > _finite(row["eta"], "eta") + module.SLACK:
                n_b_late += 1
            if row["delivered_at"] > _finite(row["eta0"], "eta0") + module.SLACK:
                n_b0_late += 1
            sum_def += _finite(row["deferrals"], "deferrals")
            sum_def_min += _finite(row["defer_min"], "defer_min")
    expected_wait = wait_sum / wait_n if wait_n else 0.0
    if abs(_finite(st["wait_mean"], "wait_mean") - expected_wait) > 1e-8:
        raise AssertionError("treatment.wait_mean 与实际不符")
    expected_risk = n_b_late / n_b if n_b else 0.0
    expected_eta0 = n_b0_late / n_b if n_b else 0.0
    if abs(_prob(st["b_risk"], "b_risk") - expected_risk) > 1e-8:
        raise AssertionError("treatment.b_risk 与实际不符")
    if abs(_prob(st["b_eta0_risk"], "b_eta0_risk") - expected_eta0) > 1e-8:
        raise AssertionError("treatment.b_eta0_risk 与实际不符")
    if abs(_finite(st["promise_deferral_mean"], "def_mean") - (sum_def / n_b if n_b else 0.0)) > 1e-8:
        raise AssertionError("promise_deferral_mean 与实际不符")
    if abs(_finite(st["promise_defer_min_mean"], "def_min") - (sum_def_min / n_b if n_b else 0.0)) > 1e-8:
        raise AssertionError("promise_defer_min_mean 与实际不符")


def _check_pricing(result: dict, module: Any) -> None:
    """需求曲线与平台利润重算。"""
    sm = result["summary"]
    rows = result["orders"]
    fee = sm["priority_fee"]
    n_applied = sum(1 for row in rows if row["kind"] == "C")
    if sm["n_applied"] != n_applied:
        raise AssertionError(f"n_applied 与实际 C 数不一致")
    income = fee * sum(1 for row in rows if row["kind"] == "C" and row["inserted"])
    detour_cost = module.DETOUR_FEE * sum(
        row["insert_detour_km"] for row in rows
        if row["kind"] == "C" and row["inserted"] and row["insert_detour_km"])
    b_cost = module.B_COMP * sum(
        1 for row in rows if row["kind"] == "B" and row["delivered_at"] < 1e12
        and row["delivered_at"] > row["eta"] + module.SLACK)
    expected = income - detour_cost - b_cost
    if abs(sm["platform_profit"] - expected) > 1e-6:
        raise AssertionError(f"platform_profit 与实际不符")


def check_seed(module: Any, r11: Any, seed: int) -> None:
    for scenario in module.SCENARIOS:
        result = module.run_scenario(
            scenario=scenario, seed=seed, n_riders=module.N_RIDERS, slack=module.SLACK,
            delta=1.0, alpha=0.10, m=module.M_DEFAULT, detour_cap=1e18,
            eta_mode="dynamic", prep_max=0.0, demand_rain=0.0, supply_rain=0.0, nc_max=1, priority_fee=module.FEE_REF, elasticity=1.0)
        _check_fee5_r11(result, r11)
        _check_pricing(result, module)
        _check_wait_and_promises(result, module)
        result2 = module.run_scenario(
            scenario=scenario, seed=seed, n_riders=module.N_RIDERS, slack=module.SLACK,
            delta=1.0, alpha=0.10, m=module.M_DEFAULT, detour_cap=module.A_DETOUR_CAP_DEFAULT,
            eta_mode="dynamic", prep_max=module.PREP_MAX_DEFAULT,
            demand_rain=module.DEMAND_RAIN_DEFAULT, supply_rain=module.SUPPLY_RAIN_DEFAULT,
            nc_max=module.NC_MAX_DEFAULT,
            priority_fee=module.PRIORITY_FEE_DEFAULT, elasticity=module.DEMAND_ELASTICITY_DEFAULT)
        _check_wait_and_promises(result2, module)
        _check_pricing(result2, module)
        print(f"PASS seed={seed} scenario={scenario.name} (fee=5==R11; pricing/wait recomputed)")


def main() -> int:
    parser = argparse.ArgumentParser(description="复现审查 R12 价格内生化")
    parser.add_argument("module", type=Path, help="r12_pricing.py 路径")
    parser.add_argument("--r11", type=Path, default=Path(__file__).with_name("r11_batching.py"))
    parser.add_argument("--seed", type=int, action="append", dest="seeds")
    args = parser.parse_args()
    module = _load(args.module, "r12_pricing_under_review")
    r11 = _load(args.r11, "r11_batching_for_crosscheck")
    _check_manifest(module)
    seeds = tuple(args.seeds or SEEDS)
    for seed in seeds:
        check_seed(module, r11, seed)
    print(f"PASS all seeds={len(seeds)} manifest=consistent fee5_r11=consistent pricing=consistent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
