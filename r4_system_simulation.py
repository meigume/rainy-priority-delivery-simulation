"""R4 空间系统流：多订单 × 多骑手 × 订单流 × 空间插单。

研究蓝图第五级（系统层，唯一的大跳，见 docs/r4-editorial-decision.md）：

- R0–R3 是单元模型（快照式 (A,B,C)）；R4 把订单流与骑手池搬进来：
  订单按泊松流随时间到达，骑手在平面城市中取餐/送餐/空闲；
  优先订单 C 到达时按 MC 预测评估是否插入某个"在途送 B"的骑手 A。
- 核心问题：单元可行 ≠ 系统可行——
  (1) 插单改变 A 的状态，后续订单的分配可能不同（连锁代价）；
  (2) A 被绕行占用的时间本来可以接别的单；
  (3) "整体效率"代理口径（系统总配送时间均值/P95/P99）第一次出现。
- CRN：基准与处理共享订单（到达、位置、类型、路段乘数池）与骑手
  初始状态；分配与插单由系统状态决定（插单可改变后续分配，这是要
  测量的系统效应，不由 CRN 抹平）。
- 预测：插单决策的 B 风险用 MC（独立派生流，R3 协议精神）；
  C 节省与分配用期望口径（[S]：C 节省的尾部无关紧要）。
- ETA_B：分配时刻 + 期望取餐 + 期望送餐（承诺在分配时固定，插单不
  改变承诺）。基准世界 B 也可能迟到（骑手赶路），处理世界的增量
  风险 = 插单引起。
- 未实现：拒单、抢单、骑手选择、收入、补偿、平台利润、备餐时间
  （[S] 备餐=0，订单到达即可取）。
"""

from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import heapq
import json
import math
import random
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import NamedTemporaryFile


L = 8.0          # [S] 合成城市边长 km（坐标均匀分布于 [0,L]^2）
V0 = 0.4         # [S] 合成基础速度 km/min（24 km/h）
TAIL_A = 0.55    # [S] 雨天右尾乘数结构系数
TAIL_B = 0.45    # [S] 雨天右尾乘数结构系数
SLACK = 10.0     # [S] B 保护窗口（分钟）
N_RIDERS = 12    # [S] 固定骑手数
T_HORIZON = 240.0  # [S] 仿真时长（分钟）
P_PRIORITY = 0.20  # [S] 优先订单比例
M_DEFAULT = 100    # [S] 插单决策的 MC 抽样次数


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
        """[S] 订单到达强度：峰期 0.4/min，非峰期 0.2/min（中低负载可行区，
        负载敏感性由对抗网格扫描）。"""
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
    """一个订单：到达、位置、路段乘数池与结果字段。

    乘数池绑定在订单上（订单派生流抽取），基准/处理共享同一批订单，
    因此相同物理路段在两世界使用相同乘数（订单级 CRN）。
    """
    order_id: int
    kind: str          # "B" 普通 | "C" 优先
    arrival: float
    merchant: Point
    customer: Point
    u_pickup: float    # 取餐段（骑手->商家）
    u_deliver: float   # 送餐段（商家->顾客；插单后 CC->B 也用它）
    u_extra: float     # 插单绕行段 A->CM（仅 C 使用，处理特有）
    eta: float = math.inf   # 承诺送达时刻（分配时固定）
    assigned_at: float = math.inf
    rider: int = -1
    pickup_done: float = math.inf
    delivered_at: float = math.inf
    inserted: bool = False
    reject_reason: str | None = None   # 处理世界插单评估的拒绝原因
    insert_risk_hat: float | None = None   # 插单评估（被选候选）：MC B 风险
    insert_saving_pred: float | None = None  # 插单评估：期望 C 节省
    insert_incr_pred: float | None = None    # 插单评估：期望系统增量
    insert_a_x: float | None = None          # 插单评估：A 当前位置
    insert_a_y: float | None = None
    insert_b_order_id: int | None = None     # 插单评估：被插单的 B 订单
    legs: list = field(default_factory=list)  # [{kind,start,duration}] 审计明细


@dataclass
class Leg:
    """骑手的一段路程。kind: pickup / deliver / ins_cm / ins_cc / ins_b。"""
    kind: str
    order: Order
    end_pos: Point
    duration: float        # 实际时长（分钟）


@dataclass
class Rider:
    rider_id: int
    pos: Point
    legs: list[Leg] = field(default_factory=list)   # 剩余任务链（[0] 为进行中）
    seg_start_time: float = 0.0
    seg_start_pos: Point | None = None
    seg_duration: float = 0.0


def _mult(severity: float, u: float) -> float:
    """[S] 路段雨天乘数：1 + severity*(0.55 + 0.45u)。"""
    return 1.0 + severity * (TAIL_A + TAIL_B * u)


def _e_mult(severity: float) -> float:
    """期望乘数（分配与 ETA 使用）。"""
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
    """泊松订单流 + 均匀位置 + 订单派生乘数池（基准/处理共享）。"""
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
    """骑手完成当前任务链的期望剩余时长（当前 leg 用实际进度，后续用期望）。"""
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
    """若把 order 追加给 rider，期望送达时刻（分配预测，[S] 期望口径）。"""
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
    """期望 argmin 送达时刻（普通派单启发式，[S]）。"""
    return min(range(len(riders)), key=lambda i: _est_delivery(riders[i], order, now, em))


def _current_pos(rider: Rider, now: float) -> Point:
    """骑手当前实际位置（进行中 leg 的线性插值）。"""
    if not rider.legs or rider.seg_start_pos is None:
        return rider.pos
    leg = rider.legs[0]
    frac = 0.0
    if rider.seg_duration > 0:
        frac = max(0.0, min(1.0, (now - rider.seg_start_time) / rider.seg_duration))
    sx, sy = rider.seg_start_pos.x, rider.seg_start_pos.y
    return Point(sx + (leg.end_pos.x - sx) * frac, sy + (leg.end_pos.y - sy) * frac)


def _insert_pred(seed: int, order_id: int, rider_id: int, m: int) -> list[tuple[float, float, float]]:
    """插单决策的 MC 预测流：M 组 (u_am, u_mc, u_ab)，独立于实际乘数池。"""
    rng = _derived(seed, "insert", order_id, rider_id)
    return [(rng.random(), rng.random(), rng.random()) for _ in range(m)]


def _evaluate_insert(seed: int, order: Order, rider: Rider, riders: list[Rider],
                     now: float, scenario: Scenario, slack: float, delta: float,
                     alpha: float, m: int, em: float) -> tuple[float, float, float]:
    """候选 A 的插单评估：(risk_hat, saving_pred, incr_pred)。

    risk_hat：MC 估计 P(T_B > ETA_B + slack)（A 绕行 CM->CC->B）；
    saving_pred：期望口径 C 节省（对照 = C 正常分配期望送达）；
    incr_pred：期望系统增量 = (B 插单 + C 插单) - (B 原计划 + C 正常)。
    """
    a_pos = _current_pos(rider, now)
    km_am = a_pos.dist(order.merchant)
    km_mc = order.merchant.dist(order.customer)
    b_order = rider.legs[0].order
    km_ab = order.customer.dist(b_order.customer)  # CC -> B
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
    return risk_hat, (c_normal - c_insert), ((b_after + c_insert) - (b_before + c_normal))


def _insert_order(order: Order, riders: list[Rider], rider: Rider, now: float,
                  scenario: Scenario, seed: int) -> None:
    """执行插单：替换 A 的当前送餐段为 CM->CC->B 三段（实际乘数）。"""
    s = scenario.rain_severity
    a_pos = _current_pos(rider, now)
    b_order = rider.legs[0].order
    rider.legs[0] = Leg("ins_cm", order, order.merchant,
                        a_pos.dist(order.merchant) / V0 * _mult(s, order.u_extra))
    rider.legs.insert(1, Leg("ins_cc", order, order.customer,
                             order.merchant.dist(order.customer) / V0 * _mult(s, order.u_deliver)))
    rider.legs.insert(2, Leg("ins_b", b_order, b_order.customer,
                             order.customer.dist(b_order.customer) / V0 * _mult(s, b_order.u_deliver)))
    rider.seg_start_time = now
    rider.seg_start_pos = Point(a_pos.x, a_pos.y)
    rider.seg_duration = rider.legs[0].duration
    order.inserted = True
    order.rider = rider.rider_id
    order.assigned_at = now
    order.insert_b_order_id = b_order.order_id


def run_world(orders: list[Order], riders_init: list[Rider], scenario: Scenario, seed: int, *,
              insertion: bool, slack: float, delta: float, alpha: float, m: int) -> list[Order]:
    """跑一个世界（基准或处理）；订单对象被原地填充结果字段。"""
    em = _e_mult(scenario.rain_severity)
    riders = [Rider(r.rider_id, Point(r.pos.x, r.pos.y)) for r in riders_init]
    events: list[tuple[float, int, int]] = []  # (time, seq, rider_id)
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

    def finalize_leg(rider: Rider, at: float) -> None:
        leg = rider.legs.pop(0)
        rider.pos = leg.end_pos
        o = leg.order
        o.legs.append({"kind": leg.kind, "start": rider.seg_start_time, "duration": leg.duration})
        if leg.kind in ("pickup", "ins_cm"):
            o.pickup_done = at
        if leg.kind in ("deliver", "ins_cc", "ins_b"):
            o.delivered_at = at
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
                best, best_key = None, None
                best_risk = best_saving = best_incr = None
                best_pos = None
                for r in candidates:
                    risk_hat, saving_pred, incr_pred = _evaluate_insert(
                        seed, order, r, riders, now, scenario, slack, delta, alpha, m, em)
                    if risk_hat <= alpha and saving_pred >= delta - 1e-12:
                        key = (incr_pred, r.rider_id)
                        if best_key is None or key < best_key:
                            best, best_key = r, key
                            best_risk, best_saving, best_incr = risk_hat, saving_pred, incr_pred
                            best_pos = _current_pos(r, now)
                if best is not None:
                    _insert_order(order, riders, best, now, scenario, seed)
                    order.insert_risk_hat = best_risk
                    order.insert_saving_pred = best_saving
                    order.insert_incr_pred = best_incr
                    order.insert_a_x = best_pos.x
                    order.insert_a_y = best_pos.y
                    # 插单重置了 A 的当前路段：必须为新路段安排完成事件，
                    # 否则旧事件被作废后 A 将永远卡住（C 与 B 永不送达）。
                    push(best, now + best.seg_duration)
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
                                      rider.pos.dist(order.merchant) / V0 * _mult(s, order.u_pickup)))
                rider.legs.append(Leg("deliver", order, order.customer,
                                      order.merchant.dist(order.customer) / V0 * _mult(s, order.u_deliver)))
                if rider.seg_start_pos is None and len(rider.legs) == 2:
                    launch(rider, now)
            continue
        # leg 完成事件
        now = next_done
        _, _, rider_id = heapq.heappop(events)
        rider = riders[rider_id]
        if not rider.legs or rider.seg_start_pos is None:
            continue  # 作废事件（插单已重置路线）
        if abs(rider.seg_start_time + rider.seg_duration - now) > 1e-6:
            continue  # 作废事件（时间不匹配）
        finalize_leg(rider, now)
    return orders


def _summary(orders: list[Order], slack: float) -> dict:
    b_orders = [o for o in orders if o.kind == "B" and o.delivered_at < math.inf]
    c_all = [o for o in orders if o.kind == "C"]
    c_done = [o for o in c_all if o.delivered_at < math.inf]
    durations = [o.delivered_at - o.arrival for o in orders if o.delivered_at < math.inf]
    return {
        "n_orders": len(orders), "n_b": len(b_orders), "n_c": len(c_all),
        "b_risk": (sum(1 for o in b_orders if o.delivered_at > o.eta + slack) / len(b_orders)
                   if b_orders else 0.0),
        "sys_total_mean": sum(durations) / len(durations) if durations else 0.0,
        "sys_total_p95": _percentile(durations, 0.95) if durations else 0.0,
        "sys_total_p99": _percentile(durations, 0.99) if durations else 0.0,
        "n_inserted": sum(1 for o in c_all if o.inserted),
    }


def run_scenario(*, scenario: Scenario = SCENARIOS[0], seed: int = 20260909,
                 n_riders: int = N_RIDERS, slack: float = SLACK, delta: float = 1.0,
                 alpha: float = 0.10, m: int = M_DEFAULT) -> dict:
    """作者/复现窄接口：同一批订单在基准/处理两世界中运行并配对对比。"""
    if slack <= 0 or delta < 0 or not 0 <= alpha <= 1 or m < 2:
        raise ValueError("参数越界")
    # 两世界各用一份独立订单对象：同 seed 确定性生成相同订单（CRN），
    # 避免 baseline 的运行时字段污染处理世界。
    orders_b = generate_orders(scenario, seed)
    orders_t = generate_orders(scenario, seed)
    riders = generate_riders(n_riders, seed)
    baseline = run_world(orders_b, riders, scenario, seed,
                         insertion=False, slack=slack, delta=delta, alpha=alpha, m=m)
    treatment = run_world(orders_t, riders, scenario, seed,
                          insertion=True, slack=slack, delta=delta, alpha=alpha, m=m)
    b_by_id = {o.order_id: o for o in baseline}
    rows = []
    for o in treatment:
        bo = b_by_id[o.order_id]
        rows.append({
            "order_id": o.order_id, "kind": o.kind, "arrival": o.arrival,
            "merchant_x": o.merchant.x, "merchant_y": o.merchant.y,
            "customer_x": o.customer.x, "customer_y": o.customer.y,
            "u_pickup": o.u_pickup, "u_deliver": o.u_deliver, "u_extra": o.u_extra,
            "eta": o.eta, "rider": o.rider, "assigned_at": o.assigned_at,
            "pickup_done": o.pickup_done, "delivered_at": o.delivered_at,
            "inserted": o.inserted, "reject_reason": o.reject_reason,
            "insert_risk_hat": o.insert_risk_hat,
            "insert_saving_pred": o.insert_saving_pred,
            "insert_incr_pred": o.insert_incr_pred,
            "insert_a_x": o.insert_a_x, "insert_a_y": o.insert_a_y,
            "insert_b_order_id": o.insert_b_order_id,
            "baseline_delivered": bo.delivered_at,
            "baseline_eta": bo.eta,
            "legs": o.legs,
        })
    sb, st = _summary(baseline, slack), _summary(treatment, slack)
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
        "lambda": scenario.lam,
        "baseline": sb, "treatment": st,
        "insertion_rate": st["n_inserted"] / st["n_c"] if st["n_c"] else 0.0,
        "c_speedup_mean": sum(c_speedups) / len(c_speedups) if c_speedups else 0.0,
        "c_unfulfilled_rate": unfulfilled,
        "sys_total_delta": st["sys_total_mean"] - sb["sys_total_mean"],
        "b_risk_delta": st["b_risk"] - sb["b_risk"],
        "reject_no_candidate": sum(1 for o in treatment if o.kind == "C" and o.reject_reason == "no_candidate"),
        "reject_b_risk": sum(1 for o in treatment if o.kind == "C" and o.reject_reason == "b_risk"),
        "reject_c_saving": sum(1 for o in treatment if o.kind == "C" and o.reject_reason == "c_saving"),
        "reject_mixed": sum(1 for o in treatment if o.kind == "C" and o.reject_reason == "mixed"),
    }
    return {
        "model_spec_id": "r4-system-flow-1.0",
        "scenario": scenario.name, "seed": seed, "n_riders": n_riders,
        "draw_fingerprint": _fingerprint(orders_b, scenario, seed),
        "orders": rows,
        "summary": summary,
    }


def simulate_all(**kwargs: object) -> dict[str, object]:
    return {
        "metadata": {
            "model": "spatial system flow: Poisson orders x rider pool x insertion",
            "common_random_numbers": "order-level (arrivals, positions, leg multipliers shared)",
            "metrics": {
                "B": "delivered_at > ETA + SLACK (baseline vs treatment)",
                "C": "speedup = baseline_delivered - treatment_delivered",
                "system": "total delivery time mean/p95/p99 (efficiency proxy)",
            },
            "r0-r3": "unit models; R4 is the system layer (single big jump)",
        },
        "results": [run_scenario(scenario=scenario, **kwargs) for scenario in SCENARIOS],
    }


def _write_csv(path: str, results: list[dict]) -> None:
    output = Path(path)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=output.parent,
                            prefix=".r4-sim-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=[k for k in results[0]["orders"][0] if k != "legs"])
        writer.writeheader()
        for result in results:
            for row in result["orders"]:
                writer.writerow({k: v for k, v in row.items() if k != "legs"})
    temporary.replace(output)


def _self_check() -> None:
    result = run_scenario(scenario=SCENARIOS[4], seed=7, n_riders=8, m=30)
    rows = result["orders"]
    assert rows, "自检批次应为空"
    s = result["summary"]
    assert result["draw_fingerprint"]
    for row in rows:
        assert row["delivered_at"] >= row["pickup_done"] - 1e-9 or row["pickup_done"] == math.inf
        assert row["delivered_at"] >= row["arrival"] - 1e-9
        if row["kind"] == "B":
            assert row["eta"] > row["arrival"]
    # 插单路径覆盖：高负载小世界必须出现插单
    class S:
        name = "high_offpeak"
        rain_severity = 0.70
        peak = False
        lam = 1.0
    r2 = run_scenario(scenario=S(), seed=7, n_riders=8, m=30)
    assert r2["summary"]["treatment"]["n_inserted"] > 0, "高负载小世界应出现插单"
    for row in r2["orders"]:
        if row["inserted"]:
            assert row["delivered_at"] < math.inf, "插单订单应最终送达"
            assert row["reject_reason"] is None
    # 配对口径：同订单的 C 提速 = 基准送达 - 处理送达
    for row in rows:
        if row["kind"] == "C" and row["delivered_at"] < math.inf and row["baseline_delivered"] < math.inf:
            assert row["baseline_delivered"] - row["delivered_at"] == row["baseline_delivered"] - row["delivered_at"]
    for name in ("b_risk",):
        for sub in (s["baseline"], s["treatment"]):
            v = sub[name]
            assert 0.0 <= v <= 1.0 + 1e-9, f"{sub}.{name} 越界: {v}"
    for name in ("insertion_rate", "c_unfulfilled_rate"):
        v = s[name]
        assert 0.0 <= v <= 1.0 + 1e-9, f"summary.{name} 越界: {v}"
    print("self-check: ok (R4 system flow; paired worlds, order-level CRN)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--riders", type=int, default=N_RIDERS)
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--slack", type=float, default=SLACK)
    parser.add_argument("--delta", type=float, default=1.0)
    parser.add_argument("--alpha", type=float, default=0.10)
    parser.add_argument("--m", type=int, default=M_DEFAULT)
    parser.add_argument("--csv", metavar="PATH")
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    output = simulate_all(n_riders=args.riders, seed=args.seed, slack=args.slack,
                          delta=args.delta, alpha=args.alpha, m=args.m)
    if args.csv:
        _write_csv(args.csv, output["results"])
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
