"""最小雨天优先插单仿真；首轮只裁决合成模型内的可行域。"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Iterable


@dataclass(frozen=True)
class Scenario:
    rain: str
    rain_severity: float
    peak: bool

    @property
    def name(self) -> str:
        return f"{self.rain}_{'peak' if self.peak else 'offpeak'}"


@dataclass
class Order:
    order_id: int
    release: float
    service: float
    deadline: float
    priority: bool
    kind: str = "B"
    rider: int = -1
    start: float = math.inf
    completion: float = math.inf


SCENARIOS = (
    Scenario("low", 0.05, False), Scenario("low", 0.05, True),
    Scenario("medium", 0.35, False), Scenario("medium", 0.35, True),
    Scenario("high", 0.70, False), Scenario("high", 0.70, True),
)


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    values = sorted(values)
    position = (len(values) - 1) * p
    lower, upper = math.floor(position), math.ceil(position)
    if lower == upper:
        return values[lower]
    weight = position - lower
    return values[lower] * (1 - weight) + values[upper] * weight


def generate_orders(scenario: Scenario, n_orders: int, priority_share: float, seed: int, horizon: float = 120.0) -> list[Order]:
    """生成共享的订单、服务时间和 C 标记；两种模式必须复用它。"""
    if n_orders < 1 or not 0 < priority_share < 1:
        raise ValueError("n_orders must be positive and priority_share must be in (0, 1)")
    rng = random.Random(seed)
    peak_load, peak_service = (0.72, 1.22) if scenario.peak else (1.0, 1.0)
    orders = []
    for order_id in range(n_orders):
        release_draw, service_draw, tail_draw = rng.random(), rng.random(), rng.random()
        priority = rng.random() < priority_share
        release = horizon * peak_load * release_draw
        rain_multiplier = 1.0 + scenario.rain_severity * (0.55 + 0.45 * tail_draw)
        service = (7.0 + 11.0 * service_draw) * rain_multiplier * peak_service
        deadline = release + (23.0 if scenario.peak else 25.0)
        orders.append(Order(order_id, release, service, deadline, priority, "C" if priority else "B"))
    return sorted(orders, key=lambda order: (order.release, order.order_id))


def _started_prefix(queue: list[Order], now: float) -> int:
    return sum(order.start < now for order in queue)


def _preview(queue: list[Order], now: float, incoming: Order, insert_at: int):
    prefix = _started_prefix(queue, now)
    candidate = list(queue)
    candidate.insert(insert_at, incoming)
    cursor = max(now, queue[prefix - 1].completion if prefix else now)
    updates, incoming_completion = [], math.inf
    for order in candidate[prefix:]:
        start = max(cursor, order.release)
        completion = start + order.service
        updates.append((order, start, completion))
        if order is incoming:
            incoming_completion = completion
        cursor = completion
    return incoming_completion, cursor, updates


def _dispatch(orders: Iterable[Order], n_riders: int, priority_insertion: bool) -> list[Order]:
    if n_riders < 1:
        raise ValueError("n_riders must be positive")
    queues: list[list[Order]] = [[] for _ in range(n_riders)]
    for order in orders:
        candidates = []
        for rider, queue in enumerate(queues):
            prefix = _started_prefix(queue, order.release)
            insert_at = len(queue)
            if priority_insertion and order.priority:
                insert_at = next((i for i in range(prefix, len(queue)) if not queue[i].priority), len(queue))
            completion, queue_end, updates = _preview(queue, order.release, order, insert_at)
            candidates.append((completion, queue_end, rider, insert_at, updates))
        _, _, rider, insert_at, updates = min(candidates)
        queue = queues[rider]
        queue.insert(insert_at, order)
        order.rider = rider
        for updated, start, completion in updates:
            updated.start, updated.completion = start, completion
    return [order for queue in queues for order in queue]


def _fingerprint(orders: list[Order]) -> str:
    payload = "|".join(f"{o.order_id}:{o.release:.8f}:{o.service:.8f}:{o.deadline:.8f}:{int(o.priority)}" for o in orders)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _expected_orders(base: list[Order], scenario: Scenario) -> list[Order]:
    # [S] 预测只用期望服务时长，不读取该 seed 的实际完成时间。
    mean_service = (7.0 + 11.0 * 0.5) * (1.0 + scenario.rain_severity * 0.775)
    if scenario.peak:
        mean_service *= 1.22
    return [replace(order, service=mean_service, start=math.inf, completion=math.inf) for order in base]


def run_simulation(*, seed: int, mode: str, scenario: Scenario = SCENARIOS[3], n_orders: int = 240,
                   n_riders: int = 18, priority_share: float = 0.20, delta: float = 1.0,
                   alpha: float = 0.10) -> dict[str, object]:
    """作者/复现窄接口：同一随机世界下运行 baseline 或 priority。"""
    if mode not in {"baseline", "priority"}:
        raise ValueError("mode must be baseline or priority")
    if delta < 0 or not 0 <= alpha <= 1:
        raise ValueError("delta must be non-negative and alpha must be in [0, 1]")
    base = generate_orders(scenario, n_orders, priority_share, seed)
    baseline = _dispatch([replace(order, priority=False) for order in base], n_riders, False)

    # 预测准入使用无随机扰动的期望服务时长；实际处理再使用完整随机订单。
    expected = _expected_orders(base, scenario)
    expected_baseline = _dispatch([replace(order, priority=False) for order in expected], n_riders, False)
    expected_priority = _dispatch([replace(order) for order in expected], n_riders, True)
    expected_base = {order.order_id: order for order in expected_baseline}
    expected_treat = {order.order_id: order for order in expected_priority}
    expected_b = [order for order in expected_priority if order.kind == "B"]
    predicted_b_risk = sum(order.completion > order.deadline + 10.0 for order in expected_b) / len(expected_b) if expected_b else 0.0
    predicted, admitted_ids = {}, set()
    for order in base:
        saved = expected_base[order.order_id].completion - expected_treat[order.order_id].completion
        predicted[order.order_id] = (saved, predicted_b_risk)
        if order.kind == "C" and saved >= delta and predicted_b_risk <= alpha:
            admitted_ids.add(order.order_id)

    treatment_input = [replace(order, priority=order.order_id in admitted_ids) for order in base]
    treatment = _dispatch(treatment_input, n_riders, True)
    baseline_by_id, treatment_by_id = {o.order_id: o for o in baseline}, {o.order_id: o for o in treatment}
    selected = treatment_by_id if mode == "priority" else baseline_by_id
    rows = []
    for original in base:
        saved, risk = predicted[original.order_id]
        actual_speedup = baseline_by_id[original.order_id].completion - treatment_by_id[original.order_id].completion
        rows.append({
            "id": original.order_id, "kind": original.kind, "release": original.release,
            "promised_eta": original.deadline, "actual_arrival": selected[original.order_id].completion,
            "admitted": original.order_id in admitted_ids if mode == "priority" else False,
            "delta": delta, "alpha": alpha, "predicted_time_saved": saved,
            "predicted_b_risk": predicted_b_risk,
            "actual_speedup": actual_speedup if mode == "priority" else 0.0,
        })
    b_rows, c_rows = [row for row in rows if row["kind"] == "B"], [row for row in rows if row["kind"] == "C"]
    actual_b_risk = sum(float(row["actual_arrival"]) > float(row["promised_eta"]) + 10.0 for row in b_rows) / len(b_rows) if b_rows else 0.0
    actual_durations = [float(row["actual_arrival"]) - float(row["release"]) for row in rows]
    admitted_c = [row for row in c_rows if bool(row["admitted"])]
    unfulfilled_rate = (
        sum(float(row["actual_speedup"]) < delta for row in admitted_c) / len(admitted_c)
        if admitted_c else 0.0
    )
    return {
        "scenario": scenario.name, "mode": mode, "seed": seed, "draw_fingerprint": _fingerprint(base),
        "orders": rows,
        "summary": {
            "actual_b_risk": actual_b_risk,
            "c_actual_speedup_mean": sum(float(row["actual_speedup"]) for row in c_rows) / len(c_rows) if c_rows else 0.0,
            "c_unfulfilled_speedup_rate": unfulfilled_rate,
            "mean_completion_minutes": sum(actual_durations) / len(actual_durations) if actual_durations else 0.0,
            "p95_completion_minutes": _percentile(actual_durations, 0.95) if actual_durations else 0.0,
            "p99_completion_minutes": _percentile(actual_durations, 0.99) if actual_durations else 0.0,
            "n_orders": len(rows), "n_admitted": len(admitted_ids),
        },
    }


def simulate_scenario(scenario: Scenario, *, n_orders: int = 240, n_riders: int = 18,
                      priority_share: float = 0.20, seed: int = 20260909,
                      delta: float = 1.0, alpha: float = 0.10) -> dict[str, object]:
    baseline = run_simulation(seed=seed, mode="baseline", scenario=scenario, n_orders=n_orders, n_riders=n_riders, priority_share=priority_share, delta=delta, alpha=alpha)
    priority = run_simulation(seed=seed, mode="priority", scenario=scenario, n_orders=n_orders, n_riders=n_riders, priority_share=priority_share, delta=delta, alpha=alpha)
    b_rows, p_rows = baseline["orders"], priority["orders"]
    b_by_id, p_by_id = {row["id"]: row for row in b_rows}, {row["id"]: row for row in p_rows}
    c_rows = [row for row in p_rows if row["kind"] == "C"]
    b_orders, p_orders = [row for row in b_rows if row["kind"] == "B"], [row for row in p_rows if row["kind"] == "B"]
    b_timeout = sum(float(row["actual_arrival"]) > float(row["promised_eta"]) + 10 for row in b_orders) / len(b_orders)
    p_timeout = sum(float(row["actual_arrival"]) > float(row["promised_eta"]) + 10 for row in p_orders) / len(p_orders)
    savings = [float(b_by_id[row["id"]]["actual_arrival"]) - float(p_by_id[row["id"]]["actual_arrival"]) for row in c_rows]
    return {
        "scenario": scenario.name, "rain": scenario.rain, "peak": scenario.peak, "seed": seed,
        "n_orders": n_orders, "n_riders": n_riders, "priority_share": priority_share,
        "delta": delta, "alpha": alpha, "ordinary_B_actual_timeout_probability": b_timeout,
        "priority_B_actual_timeout_probability": p_timeout, "ordinary_timeout_delta": p_timeout - b_timeout,
        "C_actual_savings_minutes": sum(savings) / len(savings) if savings else 0.0,
        "C_unfulfilled_speedup_rate": priority["summary"]["c_unfulfilled_speedup_rate"],
        "C_actual_savings_total_minutes": sum(savings), "n_admitted": priority["summary"]["n_admitted"],
        "admission_rule": "predicted_C_saving>=delta and predicted_B_risk<=alpha",
    }


def simulate_all(**kwargs: object) -> dict[str, object]:
    return {
        "metadata": {
            "model": "discrete-event rider queue with predicted priority insertion",
            "common_random_numbers": True,
            "metrics": {"B": "actual arrival > promised ETA + 10 minutes", "C": "baseline arrival - priority arrival"},
        },
        "results": [simulate_scenario(scenario, **kwargs) for scenario in SCENARIOS],
    }


def _write_csv(path: str, results: list[dict[str, object]]) -> None:
    if results:
        output = Path(path)
        with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=output.parent,
                                prefix=".priority-sim-", suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            writer = csv.DictWriter(handle, fieldnames=list(results[0]))
            writer.writeheader()
            writer.writerows(results)
        temporary.replace(output)


def _self_check() -> None:
    result = run_simulation(seed=7, mode="priority", n_orders=80, n_riders=8)
    assert result["orders"] and result["draw_fingerprint"]
    assert all(row["kind"] in {"B", "C"} for row in result["orders"])
    assert 0 <= result["summary"]["actual_b_risk"] <= 1
    assert len(simulate_all(n_orders=80, n_riders=8, seed=7)["results"]) == 6
    print("self-check: ok (paired order-level baseline/priority interface)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--orders", type=int, default=160)
    parser.add_argument("--riders", type=int, default=18)
    parser.add_argument("--priority-share", type=float, default=0.20)
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--delta", type=float, default=1.0)
    parser.add_argument("--alpha", type=float, default=0.10)
    parser.add_argument("--csv", metavar="PATH")
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    output = simulate_all(n_orders=args.orders, n_riders=args.riders, priority_share=args.priority_share, seed=args.seed, delta=args.delta, alpha=args.alpha)
    if args.csv:
        _write_csv(args.csv, output["results"])
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
