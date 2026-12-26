"""R9 备餐时间的独立复现审查。

1. 版本参数清单与模块常量一致（含 PREP_MAX_DEFAULT、ETA_MODES）；
2. PREP_MAX=0 与 R8 逐订单一致（无备餐 = R8，交叉验证）；
3. 等餐重算：wait_min = pickup_done -（取餐段开始 + 取餐段时长）；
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
                 "P_PRIORITY", "M_DEFAULT", "A_DETOUR_CAP_DEFAULT", "PREP_MAX_DEFAULT"):
        if abs(float(getattr(module, name)) - MANIFEST[name]) > EPS:
            raise AssertionError(f"模块常量 {name} 偏离参数清单: {getattr(module, name)}")
    if tuple(module.ETA_MODES) != MANIFEST["ETA_MODES"]:
        raise AssertionError(f"ETA_MODES 偏离参数清单: {module.ETA_MODES}")


def _check_prep0_r8(result: dict, r8: Any) -> None:
    """PREP_MAX=0 == R8：逐订单行为字段与汇总一致。"""
    sm = result["summary"]
    scenario = next(s for s in r8.SCENARIOS if s.name == result["scenario"])
    r8_result = r8.run_scenario(scenario=scenario, seed=result["seed"],
                                n_riders=result["n_riders"], slack=sm["slack"],
                                delta=sm["delta"], alpha=sm["alpha"], m=sm["m"],
                                detour_cap=sm["detour_cap"], eta_mode=sm["eta_mode"])
    a_by_id = {row["order_id"]: row for row in result["orders"]}
    b_by_id = {row["order_id"]: row for row in r8_result["orders"]}
    for oid, row in a_by_id.items():
        vrow = b_by_id[oid]
        for key in ("inserted", "delivered_at", "pickup_done", "baseline_delivered",
                    "reject_reason", "rider", "eta"):
            if row[key] != vrow[key]:
                raise AssertionError(f"R9(PREP=0) 与 R8 不一致 {oid} {key}: {row[key]} != {vrow[key]}")
    sa, sb = result["summary"], r8_result["summary"]
    for key in ("insertion_rate", "b_risk_delta", "c_speedup_mean", "c_unfulfilled_rate",
                "promise_deferral_mean", "promise_defer_min_mean"):
        if abs(_finite(sa[key], key) - _finite(sb[key], key)) > 1e-8:
            raise AssertionError(f"R9(PREP=0) 与 R8 汇总不一致 {key}: {sa[key]} != {sb[key]}")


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


def check_seed(module: Any, r8: Any, seed: int) -> None:
    for scenario in module.SCENARIOS:
        result = module.run_scenario(
            scenario=scenario, seed=seed, n_riders=module.N_RIDERS, slack=module.SLACK,
            delta=1.0, alpha=0.10, m=module.M_DEFAULT, detour_cap=1e18,
            eta_mode="dynamic", prep_max=0.0)
        _check_prep0_r8(result, r8)
        _check_wait_and_promises(result, module)
        result5 = module.run_scenario(
            scenario=scenario, seed=seed, n_riders=module.N_RIDERS, slack=module.SLACK,
            delta=1.0, alpha=0.10, m=module.M_DEFAULT, detour_cap=module.A_DETOUR_CAP_DEFAULT,
            eta_mode="dynamic", prep_max=module.PREP_MAX_DEFAULT)
        _check_wait_and_promises(result5, module)
        print(f"PASS seed={seed} scenario={scenario.name} (PREP=0==R8; wait/promise recomputed)")


def main() -> int:
    parser = argparse.ArgumentParser(description="复现审查 R9 备餐时间")
    parser.add_argument("module", type=Path, help="r9_prep_time.py 路径")
    parser.add_argument("--r8", type=Path, default=Path(__file__).with_name("r8_dynamic_eta.py"))
    parser.add_argument("--seed", type=int, action="append", dest="seeds")
    args = parser.parse_args()
    module = _load(args.module, "r9_prep_time_under_review")
    r8 = _load(args.r8, "r8_dynamic_eta_for_crosscheck")
    _check_manifest(module)
    seeds = tuple(args.seeds or SEEDS)
    for seed in seeds:
        check_seed(module, r8, seed)
    print(f"PASS all seeds={len(seeds)} manifest=consistent prep0_r8=consistent wait=consistent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
