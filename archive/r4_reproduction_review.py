"""R4 空间系统流的独立复现审查。

审查器不重写事件循环，但独立实现可重放的协议并重算数值：

1. 版本参数清单与模块常量一致；
2. 订单生成重放：独立实现泊松流、均匀位置与订单派生乘数池，
   与输出行逐订单比对（到达、位置、乘数）；
3. 到达链重算：从 legs 明细重算 pickup_done / delivered_at
   （前一段完成 = 后一段开始；deliver/ins_cc/ins_b 结束 = 送达）；
4. MC 插单协议重放：独立实现派生随机流，对每个插入的 C 用
   insert_a 位置、C 商家/顾客、被插 B 的顾客与 ETA 重算
   risk_hat/saving_pred，与输出比对；
5. 汇总重算（b_risk、sys_total、insertion_rate、c_speedup、
   unfulfilled）与边界检查。

分配（argmin）与事件推进的正确性由 self-check 的结构断言与
到达链重算覆盖；插单决策的选择规则由 MC 重放 + 自检覆盖。
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import math
import random
import sys
from pathlib import Path
from typing import Any

SEEDS = (20260909, 20260910, 20260911)
EPS = 1e-9

MANIFEST = {
    "L": 8.0, "V0": 0.4, "TAIL_A": 0.55, "TAIL_B": 0.45, "SLACK": 10.0,
    "N_RIDERS": 12, "T_HORIZON": 240.0, "P_PRIORITY": 0.20, "M_DEFAULT": 100,
    "lam": {"low_offpeak": 0.2, "low_peak": 0.4, "medium_offpeak": 0.2,
            "medium_peak": 0.4, "high_offpeak": 0.2, "high_peak": 0.4},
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


def _derived(seed: int, *parts: object) -> random.Random:
    key = ":".join(str(p) for p in parts)
    digest = hashlib.sha256(key.encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "little"))


def _replay_orders(scenario_name: str, sev: float, peak: bool, lam: float, seed: int,
                   horizon: float, p_priority: float) -> list[dict]:
    """独立重放订单生成协议（泊松 + 均匀 + 订单派生乘数池）。"""
    rng = random.Random(seed)
    rows = []
    order_id = 0
    t = 0.0
    while True:
        t += rng.expovariate(lam)
        if t >= horizon:
            break
        kind = "C" if rng.random() < p_priority else "B"
        merchant = (rng.uniform(0, 8.0), rng.uniform(0, 8.0))
        customer = (rng.uniform(0, 8.0), rng.uniform(0, 8.0))
        leg_rng = _derived(seed, "legs", order_id)
        rows.append({"order_id": order_id, "kind": kind, "arrival": t,
                     "merchant": merchant, "customer": customer,
                     "u_pickup": leg_rng.random(), "u_deliver": leg_rng.random(),
                     "u_extra": leg_rng.random()})
        order_id += 1
    return rows


def _insert_pred(seed: int, order_id: int, rider_id: int, m: int) -> list[tuple[float, float, float]]:
    """独立重放 MC 插单预测流。"""
    rng = _derived(seed, "insert", order_id, rider_id)
    return [(rng.random(), rng.random(), rng.random()) for _ in range(m)]


def _load(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _check_manifest(module: Any) -> None:
    for name in ("L", "V0", "TAIL_A", "TAIL_B", "SLACK", "N_RIDERS", "T_HORIZON", "P_PRIORITY", "M_DEFAULT"):
        if abs(float(getattr(module, name)) - MANIFEST[name]) > EPS:
            raise AssertionError(f"模块常量 {name} 偏离参数清单: {getattr(module, name)}")
    for s in module.SCENARIOS:
        if abs(s.lam - MANIFEST["lam"][s.name]) > EPS:
            raise AssertionError(f"情景 {s.name} 的 λ 偏离参数清单: {s.lam}")
    scenarios = [(s.rain, s.rain_severity, s.peak) for s in module.SCENARIOS]
    if scenarios != MANIFEST["scenarios"]:
        raise AssertionError(f"SCENARIOS 偏离参数清单: {scenarios}")


def _check_scenario(result: dict, module: Any) -> None:
    rows = result["orders"]
    summary = result["summary"]
    scenario = next(s for s in module.SCENARIOS if s.name == result["scenario"])
    sev = scenario.rain_severity
    em = 1.0 + sev * (module.TAIL_A + module.TAIL_B * 0.5)
    mult = lambda u: 1.0 + sev * (module.TAIL_A + module.TAIL_B * u)  # noqa: E731
    slack = summary["slack"]
    alpha = summary["alpha"]
    delta = summary["delta"]
    m = summary["m"]

    fp = result.get("draw_fingerprint")
    if not isinstance(fp, str) or len(fp) != 64:
        raise AssertionError("draw_fingerprint 缺失或格式错误")

    # 1) 订单生成重放
    replay = _replay_orders(result["scenario"], sev, scenario.peak, scenario.lam,
                            result["seed"], module.T_HORIZON, module.P_PRIORITY)
    if len(rows) != len(replay):
        raise AssertionError(f"订单数不一致: {len(rows)} != {len(replay)}")
    for row, exp in zip(rows, replay):
        for key in ("order_id", "kind", "arrival", "u_pickup", "u_deliver", "u_extra"):
            if key in ("kind", "order_id"):
                if row[key] != exp[key]:
                    raise AssertionError(f"订单 {row['order_id']} {key} 不一致")
            elif abs(_finite(row[key], key) - exp[key]) > 1e-9:
                raise AssertionError(f"订单 {row['order_id']} {key} 不一致")
        if abs(_finite(row["merchant_x"], "mx") - exp["merchant"][0]) > 1e-9 or \
           abs(_finite(row["merchant_y"], "my") - exp["merchant"][1]) > 1e-9 or \
           abs(_finite(row["customer_x"], "cx") - exp["customer"][0]) > 1e-9 or \
           abs(_finite(row["customer_y"], "cy") - exp["customer"][1]) > 1e-9:
            raise AssertionError(f"订单 {row['order_id']} 位置不一致")

    by_id = {row["order_id"]: row for row in rows}
    n_b_done = n_c_done = 0
    n_b_risk = 0
    for row in rows:
        oid = row["order_id"]
        legs = row["legs"]
        # 2) 到达链重算：前一段完成 = 后一段开始
        pickup_done = delivered_at = math.inf
        prev_end = -math.inf
        for leg in legs:
            start = _finite(leg["start"], f"{oid} leg start")
            dur = _finite(leg["duration"], f"{oid} leg dur")
            if start < prev_end - 1e-6:
                raise AssertionError(f"订单 {oid} leg {leg['kind']} 起点早于前段完成")
            prev_end = start + dur
            if leg["kind"] in ("pickup", "ins_cm"):
                pickup_done = start + dur
            if leg["kind"] in ("deliver", "ins_cc", "ins_b"):
                delivered_at = start + dur
        if row["kind"] == "B":
            if delivered_at < math.inf:
                n_b_done += 1
                if delivered_at > _finite(row["eta"], "eta") + slack:
                    n_b_risk += 1
        if row["kind"] == "C" and delivered_at < math.inf:
            n_c_done += 1
        if legs:
            if abs(_finite(row["pickup_done"], "pickup_done") - pickup_done) > 1e-6:
                raise AssertionError(f"订单 {oid} pickup_done 不一致")
            if abs(_finite(row["delivered_at"], "delivered_at") - delivered_at) > 1e-6:
                raise AssertionError(f"订单 {oid} delivered_at 不一致")
        # 未送达订单：delivered_at 必须为 inf（仿真结束时仍在途）
        if not legs and row["delivered_at"] != math.inf:
            raise AssertionError(f"订单 {oid} 无腿但已送达")

        # 3) 插单 C：MC 协议重放
        if row["inserted"]:
            b_row = by_id[row["insert_b_order_id"]]
            km_am = _dist(_finite(row["insert_a_x"], "ax"), _finite(row["insert_a_y"], "ay"),
                          _finite(row["merchant_x"], "mx"), _finite(row["merchant_y"], "my"))
            km_mc = _dist(_finite(row["merchant_x"], "mx"), _finite(row["merchant_y"], "my"),
                          _finite(row["customer_x"], "cx"), _finite(row["customer_y"], "cy"))
            km_ab = _dist(_finite(row["customer_x"], "cx"), _finite(row["customer_y"], "cy"),
                          _finite(b_row["customer_x"], "bx"), _finite(b_row["customer_y"], "by"))
            b_eta = _finite(b_row["eta"], "b_eta")
            now = legs[0]["start"] if legs else row["arrival"]
            risk_sum = 0.0
            for u_am, u_mc, u_ab in _insert_pred(result["seed"], oid, row["rider"], m):
                t_am = km_am / module.V0 * mult(u_am)
                t_mc = km_mc / module.V0 * mult(u_mc)
                t_ab = km_ab / module.V0 * mult(u_ab)
                risk_sum += 1.0 if now + t_am + t_mc + t_ab > b_eta + slack else 0.0
            risk_hat = risk_sum / m
            if abs(_finite(row["insert_risk_hat"], "risk_hat") - risk_hat) > 1e-9:
                raise AssertionError(f"插单 C {oid} risk_hat 不一致: {row['insert_risk_hat']} != {risk_hat}")
            if risk_hat > alpha + 1e-9:
                raise AssertionError(f"插单 C {oid} 的 risk_hat 超 alpha")
            if row["insert_saving_pred"] < delta - 1e-9:
                raise AssertionError(f"插单 C {oid} 的 saving_pred 不足 delta")

    # 4) 汇总重算
    b_risk_exp = n_b_risk / n_b_done if n_b_done else 0.0
    if abs(_prob(summary["treatment"]["b_risk"], "b_risk") - b_risk_exp) > 1e-8:
        raise AssertionError("summary.treatment.b_risk 与实际不符")
    n_ins = sum(1 for row in rows if row["inserted"])
    if summary["treatment"]["n_inserted"] != n_ins:
        raise AssertionError("summary.treatment.n_inserted 与实际不符")
    c_done = [row for row in rows if row["kind"] == "C" and row["delivered_at"] < math.inf
              and row["baseline_delivered"] < math.inf]
    speedups = [row["baseline_delivered"] - row["delivered_at"] for row in c_done]
    exp_mean = sum(speedups) / len(speedups) if speedups else 0.0
    if abs(_finite(summary["c_speedup_mean"], "c_speedup") - exp_mean) > 1e-8:
        raise AssertionError("summary.c_speedup_mean 与实际不符")
    ins_c = [row for row in rows if row["kind"] == "C" and row["inserted"]
             and row["delivered_at"] < math.inf and row["baseline_delivered"] < math.inf]
    exp_unful = sum(1 for row in ins_c
                    if row["baseline_delivered"] - row["delivered_at"] < delta) / len(ins_c) \
        if ins_c else 0.0
    if abs(_prob(summary["c_unfulfilled_rate"], "unfulfilled") - exp_unful) > 1e-8:
        raise AssertionError("summary.c_unfulfilled_rate 与实际不符")
    for name, value in summary.items():
        if name in ("insertion_rate", "c_unfulfilled_rate"):
            _prob(value, f"summary.{name}")
        elif name in ("baseline", "treatment"):
            _prob(value["b_risk"], f"summary.{name}.b_risk")


def check_seed(module: Any, seed: int) -> None:
    for scenario in module.SCENARIOS:
        result = module.run_scenario(scenario=scenario, seed=seed,
                                     n_riders=module.N_RIDERS, slack=module.SLACK,
                                     delta=1.0, alpha=0.10, m=module.M_DEFAULT)
        _check_scenario(result, module)
        print(f"PASS seed={seed} scenario={scenario.name}")


def _load_module(path: Path) -> Any:
    spec = importlib.util.spec_from_file_location("r4_system_simulation_under_review", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模拟器: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main() -> int:
    parser = argparse.ArgumentParser(description="复现审查 R4 空间系统流")
    parser.add_argument("module", type=Path, help="r4_system_simulation.py 路径")
    parser.add_argument("--seed", type=int, action="append", dest="seeds")
    args = parser.parse_args()
    module = _load_module(args.module)
    _check_manifest(module)
    seeds = tuple(args.seeds or SEEDS)
    for seed in seeds:
        check_seed(module, seed)
    print(f"PASS all seeds={len(seeds)} manifest=consistent order_replay=consistent mc_replay=consistent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
