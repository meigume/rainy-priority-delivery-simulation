"""R6 骑手负担与拒绝权的独立复现审查。

1. 版本参数清单与模块常量一致；
2. CAP=inf（永不拒绝）与 R4 交叉验证：逐订单字段与汇总一致——
   R6 只是 R4 加负担记账与拒绝权，无拒绝时必须等价；
3. 负担重算：插单 C 的 insert_detour_km/min 由 A 位置与 C 商家/顾客
   坐标重算；全部订单 legs 的 km 总和 = 骑手总里程（守恒）；
4. 拒绝率重算（rider_refused 行数/总 C）；汇总与边界检查。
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
    "A_DETOUR_CAP_DEFAULT": 20.0,
    "lam": {"low_offpeak": 0.2, "low_peak": 0.4, "medium_offpeak": 0.2,
            "medium_peak": 0.4, "high_offpeak": 0.2, "high_peak": 0.4},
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
    for name in ("L", "V0", "TAIL_A", "TAIL_B", "SLACK", "N_RIDERS", "T_HORIZON",
                 "P_PRIORITY", "M_DEFAULT", "A_DETOUR_CAP_DEFAULT"):
        if abs(float(getattr(module, name)) - MANIFEST[name]) > EPS:
            raise AssertionError(f"模块常量 {name} 偏离参数清单: {getattr(module, name)}")


def _check_cross_r4(result: dict, r4: Any) -> None:
    """CAP=inf（无拒绝）必须与 R4 逐订单一致。"""
    scenario = next(s for s in r4.SCENARIOS if s.name == result["scenario"])
    sm = result["summary"]
    r4_result = r4.run_scenario(scenario=scenario, seed=result["seed"],
                                n_riders=result["n_riders"], slack=sm["slack"],
                                delta=sm["delta"], alpha=sm["alpha"], m=sm["m"])
    a_by_id = {row["order_id"]: row for row in result["orders"]}
    b_by_id = {row["order_id"]: row for row in r4_result["orders"]}
    if set(a_by_id) != set(b_by_id):
        raise AssertionError("R6(CAP=inf) 与 R4 订单集合不一致")
    for oid, row in a_by_id.items():
        vrow = b_by_id[oid]
        for key in ("kind", "arrival", "eta", "pickup_done", "delivered_at",
                    "inserted", "reject_reason", "baseline_delivered"):
            if row[key] != vrow[key]:
                raise AssertionError(f"R6(CAP=inf) 与 R4 不一致 {oid} {key}: {row[key]} != {vrow[key]}")
        for key in ("rider",):
            if row[key] != vrow[key]:
                raise AssertionError(f"R6(CAP=inf) 与 R4 不一致 {oid} {key}")
    sa, sb = result["summary"], r4_result["summary"]
    for key in ("insertion_rate", "b_risk_delta", "c_speedup_mean", "c_unfulfilled_rate",
                "sys_total_delta"):
        if abs(_finite(sa[key], key) - _finite(sb[key], key)) > 1e-8:
            raise AssertionError(f"R6(CAP=inf) 与 R4 汇总不一致 {key}: {sa[key]} != {sb[key]}")


def _check_burden(result: dict, module: Any) -> None:
    """负担重算：detour 由坐标重算；legs km 守恒；拒绝率重算。"""
    scenario = next(s for s in module.SCENARIOS if s.name == result["scenario"])
    em = 1.0 + scenario.rain_severity * (module.TAIL_A + module.TAIL_B * 0.5)
    rows = result["orders"]
    total_legs_km = 0.0
    n_refused = 0
    n_c = 0
    for row in rows:
        if row["kind"] == "C":
            n_c += 1
            if row["reject_reason"] == "rider_refused":
                n_refused += 1
        for leg in row["legs"]:
            total_legs_km += _finite(leg["km"], "leg km")
        if row["inserted"]:
            km_am = _dist(_finite(row["insert_a_x"], "ax"), _finite(row["insert_a_y"], "ay"),
                          _finite(row["merchant_x"], "mx"), _finite(row["merchant_y"], "my"))
            km_mc = _dist(_finite(row["merchant_x"], "mx"), _finite(row["merchant_y"], "my"),
                          _finite(row["customer_x"], "cx"), _finite(row["customer_y"], "cy"))
            if abs(_finite(row["insert_detour_km"], "detour_km") - (km_am + km_mc)) > 1e-6:
                raise AssertionError(f"插单 C {row['order_id']} detour_km 不一致")
            if abs(_finite(row["insert_detour_min"], "detour_min") - (km_am + km_mc) / module.V0 * em) > 1e-6:
                raise AssertionError(f"插单 C {row['order_id']} detour_min 不一致")
    rider = result["summary"]["rider"]
    if abs(total_legs_km - rider["rider_km_mean"] * result["n_riders"]) > 1e-6:
        raise AssertionError(f"legs km 总和 {total_legs_km:.3f} != 骑手总里程 "
                             f"{rider['rider_km_mean'] * result['n_riders']:.3f}")
    expected_refusal = n_refused / n_c if n_c else 0.0
    if abs(_prob(result["summary"]["refusal_rate"], "refusal_rate") - expected_refusal) > 1e-8:
        raise AssertionError("refusal_rate 与实际不符")


def check_seed(module: Any, r4: Any, seed: int) -> None:
    for scenario in module.SCENARIOS:
        result = module.run_scenario(
            scenario=scenario, seed=seed, n_riders=module.N_RIDERS, slack=module.SLACK,
            delta=1.0, alpha=0.10, m=module.M_DEFAULT, detour_cap=1e18)
        _check_cross_r4(result, r4)
        _check_burden(result, module)
        result20 = module.run_scenario(
            scenario=scenario, seed=seed, n_riders=module.N_RIDERS, slack=module.SLACK,
            delta=1.0, alpha=0.10, m=module.M_DEFAULT, detour_cap=module.A_DETOUR_CAP_DEFAULT)
        _check_burden(result20, module)
        print(f"PASS seed={seed} scenario={scenario.name} (CAP=inf==R4; burden recomputed)")


def main() -> int:
    parser = argparse.ArgumentParser(description="复现审查 R6 骑手负担与拒绝权")
    parser.add_argument("module", type=Path, help="r6_rider_burden.py 路径")
    parser.add_argument("--r4", type=Path, default=Path(__file__).with_name("r4_system_simulation.py"))
    parser.add_argument("--seed", type=int, action="append", dest="seeds")
    args = parser.parse_args()
    module = _load(args.module, "r6_rider_burden_under_review")
    r4 = _load(args.r4, "r4_system_simulation_for_crosscheck")
    _check_manifest(module)
    seeds = tuple(args.seeds or SEEDS)
    for seed in seeds:
        check_seed(module, r4, seed)
    print(f"PASS all seeds={len(seeds)} manifest=consistent r4_cross=consistent burden=consistent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
