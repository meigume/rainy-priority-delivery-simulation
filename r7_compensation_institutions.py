"""R7 报酬与制度比较：把负担和钱放在同一张桌子上。

研究蓝图最后一级（见 docs/r7-editorial-decision.md 与 PUBLICATIONS.md）：

- R6 记录了 A 的负担并给了 A 拒绝权；R7 在同一个世界（继承 R6 的
  订单流、骑手池、MC 插单预测、负担记账与拒绝权）上加入钱，并比较
  三种制度：
    dispatch  平台分配插单：满足约束（B 安全、C 达标、绕行<=CAP）的
             候选中选预测系统增量最小者（R6 规则）；
    grab      骑手抢单：满足约束的候选中，选 A 个人净收益最大者
             （A 最大化自己）；
    ban       禁止插单：C 全部走普通分配（基准世界）。
- 报酬结构（全部 [S] 合成参数）：
    基础费 BASE_FEE=5 元/单；里程费 KM_FEE=2 元/km（按订单实际里程）；
    插单额外里程补偿 DETOUR_FEE=3 元/km（A 的绕行，平台付）；
    优先费 PRIORITY_FEE=5 元（插单 C 付），A 分成 PRIORITY_SHARE=60%；
    B 延误补偿 B_COMP=10 元（B 迟到 > ETA+SLACK 时平台付给 B）；
    骑手运营成本 COST_PER_KM=1 元/km。
- 指标：骑手单位在线净收入（元/小时）均值与分布；平台增量利润
  （处理 - 基准）；C 提速/未兑现；B 风险；系统总配送时间（效率代理）。
- 等价铁证：R7(dispatch, CAP=inf) 必须与 R6(CAP=inf) 逐订单一致
  （结算不改变世界行为）。
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import heapq
import importlib.util
import json
import math
import random
import sys
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import NamedTemporaryFile


L = 8.0
V0 = 0.4
TAIL_A = 0.55
TAIL_B = 0.45
SLACK = 10.0
N_RIDERS = 12
T_HORIZON = 240.0
P_PRIORITY = 0.20
M_DEFAULT = 100
A_DETOUR_CAP_DEFAULT = 20.0

BASE_FEE = 5.0        # [S] 元/单
KM_FEE = 2.0          # [S] 元/km（按订单实际里程）
DETOUR_FEE = 3.0      # [S] 元/km（插单额外里程补偿，平台付）
PRIORITY_FEE = 5.0    # [S] 元（优先费，插单 C 付）
PRIORITY_SHARE = 0.60  # [S] A 的优先费分成比例
B_COMP = 10.0         # [S] 元（B 迟到 > ETA+SLACK 的补偿，平台付）
COST_PER_KM = 1.0     # [S] 元/km（骑手运营成本）
INSTITUTIONS = ("dispatch", "grab", "ban")  # [S] 三种制度


@dataclass(frozen=True)
class Scenario:
    rain: str
    rain_severity: float
    peak: bool

    @property
    def name(self) -> str:
        return f"{self.rain}_{'peak' if self.peak else 'offpeak'}"

    @property
    def lam(self) -> float:
        return 0.4 if self.peak else 0.2


SCENARIOS = (
    Scenario("low", 0.05, False), Scenario("low", 0.05, True),
    Scenario("medium", 0.35, False), Scenario("medium", 0.35, True),
    Scenario("high", 0.70, False), Scenario("high", 0.70, True),
)


@dataclass(frozen=True)
class Point:
    x: float
    y: float

    def dist(self, other: "Point") -> float:
        return math.hypot(self.x - other.x, self.y - other.y)


@dataclass
class Order:
    order_id: int
    kind: str
    arrival: float
    merchant: Point
    customer: Point
    u_pickup: float
    u_deliver: float
    u_extra: float
    eta: float = math.inf
    assigned_at: float = math.inf
    rider: int = -1
    pickup_done: float = math.inf
    delivered_at: float = math.inf
    inserted: bool = False
    reject_reason: str | None = None
    insert_risk_hat: float | None = None
    insert_saving_pred: float | None = None
    insert_incr_pred: float | None = None
    insert_a_x: float | None = None
    insert_a_y: float | None = None
    insert_b_order_id: int | None = None
    insert_detour_km: float | None = None
    insert_detour_min: float | None = None
    insert_b_delay_min: float | None = None
    n_eligible_candidates: int = 0   # 插单评估：合格候选数
    order_km: float = 0.0          # 该订单的实际配送里程（骑手骑的）
    rider_income: float = 0.0      # 骑手从该订单获得的收入（含插单补偿/分成）
    b_comp: float = 0.0            # B 迟到补偿（平台支出，记在该订单上）
    legs: list = field(default_factory=list)


@dataclass
class Leg:
    kind: str
    order: Order
    end_pos: Point
    duration: float
    km: float


@dataclass
class Rider:
    rider_id: int
    pos: Point
    legs: list[Leg] = field(default_factory=list)
    seg_start_time: float = 0.0
    seg_start_pos: Point | None = None
    seg_duration: float = 0.0
    km_total: float = 0.0
    min_busy: float = 0.0
    n_insertions: int = 0
    insert_extra_km: float = 0.0
    insert_extra_min: float = 0.0
    n_refusals: int = 0
    income_total: float = 0.0      # 总收入（基础+里程+插单补偿+分成）
    cost_total: float = 0.0        # 运营成本


def _mult(severity: float, u: float) -> float:
    return 1.0 + severity * (TAIL_A + TAIL_B * u)


def _e_mult(severity: float) -> float:
    return 1.0 + severity * (TAIL_A + TAIL_B * 0.5)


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


def _derived(seed: int, *parts: object) -> random.Random:
    key = ":".join(str(p) for p in parts)
    digest = hashlib.sha256(key.encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "little"))


def generate_orders(scenario: Scenario, seed: int, horizon: float = T_HORIZON,
                    p_priority: float = P_PRIORITY) -> list[Order]:
    if not 0 < p_priority < 1:
        raise ValueError("p_priority must be in (0,1)")
    rng = random.Random(seed)
    orders: list[Order] = []
    order_id = 0
    t = 0.0
    while True:
        t += rng.expovariate(scenario.lam)
        if t >= horizon:
            break
        kind = "C" if rng.random() < p_priority else "B"
        merchant = Point(rng.uniform(0, L), rng.uniform(0, L))
        customer = Point(rng.uniform(0, L), rng.uniform(0, L))
        leg_rng = _derived(seed, "legs", order_id)
        orders.append(Order(order_id, kind, t, merchant, customer,
                            leg_rng.random(), leg_rng.random(), leg_rng.random()))
        order_id += 1
    return orders


def generate_riders(n_riders: int, seed: int) -> list[Rider]:
    rng = random.Random(seed)
    return [Rider(i, Point(rng.uniform(0, L), rng.uniform(0, L))) for i in range(n_riders)]


def _fingerprint(orders: list[Order], scenario: Scenario, seed: int) -> str:
    payload = [
        f"{o.order_id}:{o.kind}:{o.arrival:.6f}:{o.merchant.x:.6f}:{o.merchant.y:.6f}:"
        f"{o.customer.x:.6f}:{o.customer.y:.6f}:{o.u_pickup:.6f}:{o.u_deliver:.6f}:{o.u_extra:.6f}"
        for o in orders]
    return hashlib.sha256(
        (f"{scenario.name}:{seed}:" + ";".join(payload)).encode("utf-8")).hexdigest()


def _est_remaining(rider: Rider, now: float, em: float) -> float:
    if not rider.legs:
        return 0.0
    frac = 0.0
    if rider.seg_duration > 0:
        frac = max(0.0, min(1.0, (now - rider.seg_start_time) / rider.seg_duration))
    remaining = (1.0 - frac) * rider.legs[0].duration
    prev = rider.legs[0].end_pos
    for leg in rider.legs[1:]:
        remaining += leg.end_pos.dist(prev) / V0 * em
        prev = leg.end_pos
    return remaining


def _est_delivery(rider: Rider, order: Order, now: float, em: float) -> float:
    if rider.legs:
        chain_end = now + _est_remaining(rider, now, em)
        end_pos = rider.legs[-1].end_pos
    else:
        chain_end = now
        end_pos = rider.pos
    return (chain_end
            + end_pos.dist(order.merchant) / V0 * em
            + order.merchant.dist(order.customer) / V0 * em)


def _assign(order: Order, riders: list[Rider], now: float, em: float) -> int:
    return min(range(len(riders)), key=lambda i: _est_delivery(riders[i], order, now, em))


def _current_pos(rider: Rider, now: float) -> Point:
    if not rider.legs or rider.seg_start_pos is None:
        return rider.pos
    leg = rider.legs[0]
    frac = 0.0
    if rider.seg_duration > 0:
        frac = max(0.0, min(1.0, (now - rider.seg_start_time) / rider.seg_duration))
    sx, sy = rider.seg_start_pos.x, rider.seg_start_pos.y
    return Point(sx + (leg.end_pos.x - sx) * frac, sy + (leg.end_pos.y - sy) * frac)


def _insert_pred(seed: int, order_id: int, rider_id: int, m: int) -> list[tuple[float, float, float]]:
    rng = _derived(seed, "insert", order_id, rider_id)
    return [(rng.random(), rng.random(), rng.random()) for _ in range(m)]


def _evaluate_insert(seed: int, order: Order, rider: Rider, riders: list[Rider],
                     now: float, scenario: Scenario, slack: float, delta: float,
                     alpha: float, m: int, em: float) -> tuple:
    a_pos = _current_pos(rider, now)
    km_am = a_pos.dist(order.merchant)
    km_mc = order.merchant.dist(order.customer)
    b_order = rider.legs[0].order
    km_ab = order.customer.dist(b_order.customer)
    b_eta = b_order.eta
    risk_sum = 0.0
    for u_am, u_mc, u_ab in _insert_pred(seed, order.order_id, rider.rider_id, m):
        t_am = km_am / V0 * _mult(scenario.rain_severity, u_am)
        t_mc = km_mc / V0 * _mult(scenario.rain_severity, u_mc)
        t_ab = km_ab / V0 * _mult(scenario.rain_severity, u_ab)
        risk_sum += 1.0 if now + t_am + t_mc + t_ab > b_eta + slack else 0.0
    risk_hat = risk_sum / m
    e_am = km_am / V0 * em
    e_mc = km_mc / V0 * em
    e_ab = km_ab / V0 * em
    c_insert = now + e_am + e_mc
    b_after = now + e_am + e_mc + e_ab
    b_before = now + _est_remaining(rider, now, em)
    c_normal = min(_est_delivery(r, order, now, em) for r in riders)
    detour_km = km_am + km_mc
    detour_min = e_am + e_mc
    rider_gain = detour_km * DETOUR_FEE + PRIORITY_FEE * PRIORITY_SHARE - detour_km * COST_PER_KM
    return (risk_hat, c_normal - c_insert, (b_after + c_insert) - (b_before + c_normal),
            detour_km, detour_min, b_after - b_before, c_insert, rider_gain)


def _insert_order(order: Order, rider: Rider, now: float, scenario: Scenario,
                  detour_km: float, detour_min: float, b_delay: float) -> None:
    s = scenario.rain_severity
    a_pos = _current_pos(rider, now)
    b_order = rider.legs[0].order
    rider.legs[0] = Leg("ins_cm", order, order.merchant,
                        a_pos.dist(order.merchant) / V0 * _mult(s, order.u_extra),
                        a_pos.dist(order.merchant))
    rider.legs.insert(1, Leg("ins_cc", order, order.customer,
                             order.merchant.dist(order.customer) / V0 * _mult(s, order.u_deliver),
                             order.merchant.dist(order.customer)))
    rider.legs.insert(2, Leg("ins_b", b_order, b_order.customer,
                             order.customer.dist(b_order.customer) / V0 * _mult(s, b_order.u_deliver),
                             order.customer.dist(b_order.customer)))
    rider.seg_start_time = now
    rider.seg_start_pos = Point(a_pos.x, a_pos.y)
    rider.seg_duration = rider.legs[0].duration
    rider.n_insertions += 1
    rider.insert_extra_km += detour_km
    rider.insert_extra_min += detour_min
    order.inserted = True
    order.rider = rider.rider_id
    order.assigned_at = now
    order.insert_b_order_id = b_order.order_id
    order.insert_detour_km = detour_km
    order.insert_detour_min = detour_min
    order.insert_b_delay_min = b_delay
    # 结算：A 的插单收入（额外里程补偿 + 优先费分成）
    order.rider_income += detour_km * DETOUR_FEE + PRIORITY_FEE * PRIORITY_SHARE


def run_world(orders: list[Order], riders_init: list[Rider], scenario: Scenario, seed: int, *,
              insertion: bool, slack: float, delta: float, alpha: float, m: int,
              detour_cap: float, institution: str) -> tuple[list[Order], list[Rider]]:
    """跑一个世界。institution: dispatch / grab（仅 insertion=True 时生效）。"""
    em = _e_mult(scenario.rain_severity)
    riders = [Rider(r.rider_id, Point(r.pos.x, r.pos.y)) for r in riders_init]
    events: list[tuple[float, int, int]] = []
    seq = 0

    def push(rider: Rider, at: float) -> None:
        nonlocal seq
        heapq.heappush(events, (at, seq, rider.rider_id))
        seq += 1

    def launch(rider: Rider, at: float) -> None:
        rider.seg_start_time = at
        rider.seg_start_pos = Point(rider.pos.x, rider.pos.y)
        rider.seg_duration = rider.legs[0].duration
        push(rider, at + rider.seg_duration)

    def settle_order(rider: Rider, order: Order) -> None:
        # 基础费 + 里程费（该订单实际里程）；成本按该订单里程
        order.rider_income += BASE_FEE + KM_FEE * order.order_km
        rider.income_total += order.rider_income
        rider.cost_total += COST_PER_KM * order.order_km

    def finalize_leg(rider: Rider, at: float) -> None:
        leg = rider.legs.pop(0)
        rider.pos = leg.end_pos
        rider.km_total += leg.km
        rider.min_busy += leg.duration
        o = leg.order
        o.legs.append({"kind": leg.kind, "start": rider.seg_start_time,
                       "duration": leg.duration, "km": leg.km})
        if leg.kind in ("pickup", "ins_cm"):
            o.pickup_done = at
        if leg.kind in ("deliver", "ins_cc", "ins_b"):
            o.delivered_at = at
            o.order_km = sum(lg["km"] for lg in o.legs)
            settle_order(rider, o)
            if o.kind == "B" and o.delivered_at > o.eta + slack:
                o.b_comp = B_COMP
        rider.seg_start_pos = None
        rider.seg_duration = 0.0
        if rider.legs:
            launch(rider, at)

    order_idx = 0
    now = 0.0
    while order_idx < len(orders) or events:
        next_arrival = orders[order_idx].arrival if order_idx < len(orders) else math.inf
        next_done = events[0][0] if events else math.inf
        if next_arrival <= next_done:
            now = next_arrival
            order = orders[order_idx]
            order_idx += 1
            if insertion and order.kind == "C":
                candidates = [r for r in riders
                              if r.legs and r.legs[0].kind == "deliver" and r.legs[0].order.kind == "B"]
                evals = []
                for r in candidates:
                    out = _evaluate_insert(seed, order, r, riders, now, scenario,
                                           slack, delta, alpha, m, em)
                    if out[0] <= alpha and out[1] >= delta - 1e-12:
                        evals.append((r, out))
                order.n_eligible_candidates = len(evals)
                accepted = None
                if evals and institution == "dispatch":
                    # 平台分配：预测系统增量最小（并列 rider_id 小者），A 可拒绝
                    for r, out in sorted(evals, key=lambda e: (e[1][2], e[0].rider_id)):
                        if out[4] > detour_cap:
                            r.n_refusals += 1
                            continue
                        accepted = (r, out)
                        break
                elif evals and institution == "grab":
                    # 骑手抢单：A 个人净收益最大者（约束已过滤），A 仍可拒绝
                    for r, out in sorted(evals, key=lambda e: (-e[1][7], e[0].rider_id)):
                        if out[4] > detour_cap:
                            r.n_refusals += 1
                            continue
                        accepted = (r, out)
                        break
                if accepted is not None:
                    r, out = accepted
                    _insert_order(order, r, now, scenario, out[3], out[4], out[5])
                    order.insert_risk_hat = out[0]
                    order.insert_saving_pred = out[1]
                    order.insert_incr_pred = out[2]
                    order.insert_a_x = _current_pos(r, now).x
                    order.insert_a_y = _current_pos(r, now).y
                    push(r, now + r.seg_duration)
                elif evals:
                    order.reject_reason = "rider_refused"
                elif candidates:
                    outs = [_evaluate_insert(seed, order, r, riders, now, scenario,
                                             slack, delta, alpha, m, em) for r in candidates]
                    if all(o[1] < delta - 1e-12 for o in outs):
                        order.reject_reason = "c_saving"
                    elif all(o[0] > alpha for o in outs):
                        order.reject_reason = "b_risk"
                    else:
                        order.reject_reason = "mixed"
                else:
                    order.reject_reason = "no_candidate"
            if order.rider < 0:
                rid = _assign(order, riders, now, em)
                order.rider = rid
                order.assigned_at = now
                rider = riders[rid]
                order.eta = _est_delivery(rider, order, now, em)
                s = scenario.rain_severity
                rider.legs.append(Leg("pickup", order, order.merchant,
                                      rider.pos.dist(order.merchant) / V0 * _mult(s, order.u_pickup),
                                      rider.pos.dist(order.merchant)))
                rider.legs.append(Leg("deliver", order, order.customer,
                                      order.merchant.dist(order.customer) / V0 * _mult(s, order.u_deliver),
                                      order.merchant.dist(order.customer)))
                if rider.seg_start_pos is None and len(rider.legs) == 2:
                    launch(rider, now)
            continue
        now = next_done
        _, _, rider_id = heapq.heappop(events)
        rider = riders[rider_id]
        if not rider.legs or rider.seg_start_pos is None:
            continue
        if abs(rider.seg_start_time + rider.seg_duration - now) > 1e-6:
            continue
        finalize_leg(rider, now)
    return orders, riders


def _world_stats(orders: list[Order], riders: list[Rider], slack: float) -> dict:
    b_orders = [o for o in orders if o.kind == "B" and o.delivered_at < math.inf]
    durations = [o.delivered_at - o.arrival for o in orders if o.delivered_at < math.inf]
    platform_in = sum(PRIORITY_FEE for o in orders if o.kind == "C" and o.inserted)
    platform_out = sum(o.b_comp for o in orders) + sum(
        o.insert_detour_km * DETOUR_FEE for o in orders if o.inserted and o.insert_detour_km)
    incomes = [(r.income_total - r.cost_total) / (r.min_busy / 60.0) if r.min_busy > 0 else 0.0
               for r in riders]
    return {
        "n_orders": len(orders),
        "b_risk": (sum(1 for o in b_orders if o.delivered_at > o.eta + slack) / len(b_orders)
                   if b_orders else 0.0),
        "sys_total_mean": sum(durations) / len(durations) if durations else 0.0,
        "sys_total_p95": _percentile(durations, 0.95) if durations else 0.0,
        "n_inserted": sum(1 for o in orders if o.kind == "C" and o.inserted),
        "n_c": sum(1 for o in orders if o.kind == "C"),
        "platform_profit": platform_in - platform_out,
        "platform_in": platform_in,
        "platform_out": platform_out,
        "rider_net_hourly_mean": sum(incomes) / len(incomes) if incomes else 0.0,
        "rider_net_hourly_p10": _percentile(incomes, 0.10),
        "rider_net_hourly_p50": _percentile(incomes, 0.50),
        "rider_net_hourly_p90": _percentile(incomes, 0.90),
        "rider_income_total": sum(r.income_total for r in riders),
        "rider_cost_total": sum(r.cost_total for r in riders),
    }


def run_scenario(*, scenario: Scenario = SCENARIOS[0], seed: int = 20260909,
                 n_riders: int = N_RIDERS, slack: float = SLACK, delta: float = 1.0,
                 alpha: float = 0.10, m: int = M_DEFAULT,
                 detour_cap: float = A_DETOUR_CAP_DEFAULT,
                 institution: str = "dispatch") -> dict:
    if institution not in INSTITUTIONS:
        raise ValueError(f"institution must be in {INSTITUTIONS}")
    orders_b = generate_orders(scenario, seed)
    orders_t = generate_orders(scenario, seed)
    riders_b = generate_riders(n_riders, seed)
    riders_t = generate_riders(n_riders, seed)
    baseline, riders_b = run_world(orders_b, riders_b, scenario, seed,
                                   insertion=False, slack=slack, delta=delta, alpha=alpha,
                                   m=m, detour_cap=detour_cap, institution=institution)
    insert = institution != "ban"
    treatment, riders_t = run_world(orders_t, riders_t, scenario, seed,
                                    insertion=insert, slack=slack, delta=delta, alpha=alpha,
                                    m=m, detour_cap=detour_cap, institution=institution)
    b_by_id = {o.order_id: o for o in baseline}
    rows = []
    for o in treatment:
        bo = b_by_id[o.order_id]
        rows.append({
            "order_id": o.order_id, "kind": o.kind, "arrival": o.arrival,
            "merchant_x": o.merchant.x, "merchant_y": o.merchant.y,
            "customer_x": o.customer.x, "customer_y": o.customer.y,
            "eta": o.eta, "rider": o.rider, "assigned_at": o.assigned_at,
            "pickup_done": o.pickup_done, "delivered_at": o.delivered_at,
            "inserted": o.inserted, "reject_reason": o.reject_reason,
            "insert_detour_km": o.insert_detour_km,
            "insert_detour_min": o.insert_detour_min,
            "insert_b_delay_min": o.insert_b_delay_min,
            "insert_b_order_id": o.insert_b_order_id,
            "n_eligible_candidates": o.n_eligible_candidates,
            "order_km": o.order_km, "rider_income": o.rider_income,
            "b_comp": o.b_comp,
            "baseline_delivered": bo.delivered_at,
        })
    sb, st = _world_stats(baseline, riders_b, slack), _world_stats(treatment, riders_t, slack)
    c_speedups = [rows[i]["baseline_delivered"] - rows[i]["delivered_at"]
                  for i, o in enumerate(treatment) if o.kind == "C" and o.delivered_at < math.inf
                  and rows[i]["baseline_delivered"] < math.inf]
    inserted_orders = [o for o in treatment if o.kind == "C" and o.inserted]
    unfulfilled = sum(1 for o in inserted_orders
                      if b_by_id[o.order_id].delivered_at - o.delivered_at < delta) / len(inserted_orders) \
        if inserted_orders else 0.0
    summary = {
        "scenario": scenario.name, "seed": seed, "n_riders": n_riders,
        "slack": slack, "delta": delta, "alpha": alpha, "m": m,
        "detour_cap": detour_cap, "institution": institution,
        "lambda": scenario.lam,
        "baseline": sb, "treatment": st,
        "insertion_rate": st["n_inserted"] / st["n_c"] if st["n_c"] else 0.0,
        "c_speedup_mean": sum(c_speedups) / len(c_speedups) if c_speedups else 0.0,
        "c_unfulfilled_rate": unfulfilled,
        "sys_total_delta": st["sys_total_mean"] - sb["sys_total_mean"],
        "b_risk_delta": st["b_risk"] - sb["b_risk"],
        "platform_profit_delta": st["platform_profit"] - sb["platform_profit"],
        "rider_hourly_delta": st["rider_net_hourly_mean"] - sb["rider_net_hourly_mean"],
    }
    return {
        "model_spec_id": "r7-compensation-institutions-1.0",
        "scenario": scenario.name, "seed": seed, "n_riders": n_riders,
        "draw_fingerprint": _fingerprint(orders_b, scenario, seed),
        "orders": rows,
        "summary": summary,
    }


def simulate_all(**kwargs: object) -> dict[str, object]:
    return {
        "metadata": {
            "model": "system flow + rider burden + compensation + institutions",
            "common_random_numbers": "order-level (same as R4/R6)",
            "metrics": {
                "rider": "net hourly income (income - cost) / online minutes",
                "platform": "priority fees - detour compensation - B late compensation (incremental)",
                "institutions": "dispatch / grab / ban",
            },
            "r6": "same world with detour_cap and burden; R7 adds money and institutions",
        },
        "results": [run_scenario(scenario=scenario, **kwargs) for scenario in SCENARIOS],
    }


def _write_csv(path: str, results: list[dict]) -> None:
    output = Path(path)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=output.parent,
                            prefix=".r7-sim-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=list(results[0]["orders"][0]))
        writer.writeheader()
        for result in results:
            writer.writerows(result["orders"])
    temporary.replace(output)


def _self_check() -> None:
    # dispatch == R6：结算不改变世界行为（逐订单一致）
    spec = importlib.util.spec_from_file_location("r6_rider_burden", "r6_rider_burden.py")
    r6 = importlib.util.module_from_spec(spec)
    sys.modules["r6_rider_burden"] = r6
    spec.loader.exec_module(r6)
    for sc in (SCENARIOS[2], SCENARIOS[5]):
        a = run_scenario(scenario=sc, seed=7, n_riders=8, m=30, detour_cap=1e18,
                         institution="dispatch")
        b = r6.run_scenario(scenario=sc, seed=7, n_riders=8, m=30, detour_cap=1e18)
        for ra, rb in zip(a["orders"], b["orders"]):
            for k in ("inserted", "delivered_at", "pickup_done", "baseline_delivered",
                      "reject_reason", "rider"):
                if ra[k] != rb[k]:
                    raise AssertionError(f"R7(dispatch) 与 R6 不一致 {ra['order_id']} {k}")
        for k in ("insertion_rate", "c_speedup_mean", "b_risk_delta", "sys_total_delta"):
            if abs(a["summary"][k] - b["summary"][k]) > 1e-8:
                raise AssertionError(f"R7(dispatch) 与 R6 汇总不一致 {k}")
    # 制度区分：ban 无插单
    r_ban = run_scenario(scenario=SCENARIOS[2], seed=7, n_riders=8, m=30, institution="ban")
    assert r_ban["summary"]["treatment"]["n_inserted"] == 0
    assert r_ban["summary"]["insertion_rate"] == 0.0
    print("self-check: ok (R7 compensation + institutions; dispatch == R6, ban has no insertions)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--riders", type=int, default=N_RIDERS)
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--slack", type=float, default=SLACK)
    parser.add_argument("--delta", type=float, default=1.0)
    parser.add_argument("--alpha", type=float, default=0.10)
    parser.add_argument("--m", type=int, default=M_DEFAULT)
    parser.add_argument("--cap", type=float, default=A_DETOUR_CAP_DEFAULT)
    parser.add_argument("--institution", type=str, default="dispatch",
                        choices=INSTITUTIONS)
    parser.add_argument("--csv", metavar="PATH")
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    output = simulate_all(n_riders=args.riders, seed=args.seed, slack=args.slack,
                          delta=args.delta, alpha=args.alpha, m=args.m,
                          detour_cap=args.cap, institution=args.institution)
    if args.csv:
        _write_csv(args.csv, output["results"])
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
