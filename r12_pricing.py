"""R12 价格内生化：优先费决定谁申请优先——把 R7 的账做成闭环。

优化阶段第五版（见 docs/r12-editorial-decision.md 与 PUBLICATIONS.md）：

- R7 的账（优先费 5 元盖不住成本）停在"账摊开"：申请比例固定 20%、
  优先费固定。R12 把价格内生化——优先费影响申请意愿：
    p_priority(fee) = 0.20 × (FEE_REF / fee)^elasticity
  fee 越高申请的人越少（幂函数需求曲线，[S]）；fee = FEE_REF = 5 时
  p = 0.20，与 R11 完全一致（等价铁证）。
- 平台利润（汇总口径）：
    收入 = fee × 插单成功的 C 数
    支出 = 绕行补偿（3 元/km × detour_km）+ B 迟到补偿（10 元/单）
- 验证问题：利润峰与"不亏"的 fee 区间；需求弹性如何移动最优价。
- 其余全部继承 R11（合单、备餐、弹性、动态 ETA、负担、拒绝权）。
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
A_DETOUR_CAP_DEFAULT = 20.0  # [S] A 拒绝插单的期望绕行时间阈值（分钟）
ETA_MODES = ("frozen", "dynamic")  # [S] frozen = R6 现状；dynamic = 承诺随链重估
PREP_MAX_DEFAULT = 5.0  # [S] 备餐时间上限（分钟）；0 = 无备餐（= R8）
DEMAND_RAIN_DEFAULT = 0.5  # [S] 需求弹性：λ_eff = λ × (1 + demand_rain × severity)
SUPPLY_RAIN_DEFAULT = 0.3  # [S] 供给弹性：N_eff = max(1, round(N × (1 - supply_rain × severity)))
NC_MAX_DEFAULT = 2  # [S] 合单上限：A 同时携带的 C 数（1 = 单次插单，= R10）
FEE_REF = 5.0                # [S] 基准优先费（元）：fee=FEE_REF 时 p=0.20（= R11）
PRIORITY_FEE_DEFAULT = 5.0   # [S] 默认优先费（元）
DEMAND_ELASTICITY_DEFAULT = 1.0  # [S] 需求弹性 e：p = 0.20 × (FEE_REF/fee)^e
DETOUR_FEE = 3.0             # [S] 插单绕行补偿（元/km，平台付，继承 R7）
B_COMP = 10.0                # [S] B 迟到补偿（元，平台付，继承 R7）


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
    eta0: float = math.inf        # 初始承诺（派单时设定，动态模式下不再更新）
    prep_time: float = 0.0       # [S] 备餐分钟（订单派生流；实际 = u * PREP_MAX）
    t_ready: float = math.inf   # 餐可取时刻 = arrival + prep_time
    wait_min: float = 0.0       # 骑手在商家的等餐分钟（实际）
    insert_n_carried_before: int = 0  # 合单（R11）：插入时 A 已携带的 C 数
    deferrals: int = 0           # 承诺被推迟的次数（动态模式）
    defer_min: float = 0.0       # 承诺被推迟的总分钟（动态模式）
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
    insert_detour_km: float | None = None      # A 的绕行增量（A->CM + CM->CC）
    insert_detour_min: float | None = None     # A 的期望绕行分钟
    insert_b_delay_min: float | None = None    # 被插 B 的期望推迟分钟
    legs: list = field(default_factory=list)   # [{kind,start,duration,km}]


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
    km_total: float = 0.0        # 累计里程（完成段）
    min_busy: float = 0.0        # 累计工作分钟
    n_insertions: int = 0        # 被插单次数
    insert_extra_km: float = 0.0     # 插单绕行累计 km
    insert_extra_min: float = 0.0    # 插单绕行累计期望分钟
    n_refusals: int = 0              # 拒绝插单提议次数
    waiting_order: 'Order | None' = None   # 等餐中（R9：骑手在商家等餐）
    n_carried_c: int = 0               # 合单中（R11）：已接入且未送完的 C 数
    wait_start: float = 0.0             # 等餐开始时刻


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
                    p_priority: float = P_PRIORITY,
                    lam: float | None = None,
                    priority_fee: float | None = None,
                    elasticity: float = DEMAND_ELASTICITY_DEFAULT) -> list[Order]:
    """泊松订单流；priority_fee 非 None 时 p_priority 由需求曲线内生：
    p = 基准 × (FEE_REF / fee)^elasticity（fee=FEE_REF 时 = 基准）。"""
    if priority_fee is not None and priority_fee > 0:
        p_priority = p_priority * (FEE_REF / priority_fee) ** elasticity
    """泊松订单流；lam 为 None 时用情景默认（R10：可传弹性后的有效值）。"""
    if not 0 < p_priority < 1:
        raise ValueError("p_priority must be in (0,1)")
    rng = random.Random(seed)
    orders: list[Order] = []
    order_id = 0
    t = 0.0
    while True:
        t += rng.expovariate(lam if lam is not None else scenario.lam)
        if t >= horizon:
            break
        kind = "C" if rng.random() < p_priority else "B"
        merchant = Point(rng.uniform(0, L), rng.uniform(0, L))
        customer = Point(rng.uniform(0, L), rng.uniform(0, L))
        leg_rng = _derived(seed, "legs", order_id)
        prep_rng = _derived(seed, "prep", order_id)
        orders.append(Order(order_id, kind, t, merchant, customer,
                            leg_rng.random(), leg_rng.random(), leg_rng.random()))
        orders[-1].prep_time = prep_rng.random()  # u ∈ [0,1)；实际备餐 = u * PREP_MAX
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


def _reestimate(riders: list[Rider], now: float, em: float) -> tuple[int, float]:
    """动态 ETA：按期望时间线重估所有骑手链上未完成 B 的承诺。

    返回 (deferrals, defer_min)：本次重估产生的承诺推迟统计
    （仅统计 B 订单：新 ETA 比旧 ETA 晚则记一次推迟与推迟分钟）。
    """
    deferrals = defer_min = 0
    for rider in riders:
        if not rider.legs:
            continue
        t = now
        prev = rider.legs[0].end_pos
        if rider.seg_start_pos is not None and rider.seg_duration > 0:
            frac = max(0.0, min(1.0, (now - rider.seg_start_time) / rider.seg_duration))
            t += (1.0 - frac) * rider.legs[0].duration
            prev = rider.legs[0].end_pos
        else:
            t += rider.legs[0].duration
        if rider.legs[0].kind in ("pickup", "ins_cm") and rider.legs[0].order.t_ready > t:
            t = rider.legs[0].order.t_ready  # 等餐（R9）
        for leg in rider.legs[1:]:
            t += leg.end_pos.dist(prev) / V0 * em
            prev = leg.end_pos
            if leg.kind in ("pickup", "ins_cm") and leg.order.t_ready > t:
                t = leg.order.t_ready  # 等餐（R9）
            if leg.kind in ("deliver", "ins_b") and leg.order.kind == "B" \
                    and leg.order.delivered_at >= 1e12:
                new_eta = t
                if new_eta > leg.order.eta + 1e-9:
                    leg.order.deferrals += 1
                    leg.order.defer_min += new_eta - leg.order.eta
                    deferrals += 1
                    defer_min += new_eta - leg.order.eta
                leg.order.eta = new_eta
    return deferrals, defer_min


def _insert_pred(seed: int, order_id: int, rider_id: int, m: int,
                   n_extra: int = 1) -> list[list[float]]:
    """预测流：每组 (2 + n_extra) 个乘数 = C 取送段(am, mc) + 下游每段 1 个。
    NC=1 时 n_extra=1（B 段）→ 与 R10 的 3 乘数协议一致。"""
    rng = _derived(seed, "insert", order_id, rider_id)
    return [[rng.random() for _ in range(2 + n_extra)] for _ in range(m)]


def _est_prefix(rider: Rider, now: float, em: float, bi: int) -> float:
    """期望到 legs[bi-1].end_pos 的时间（bi>=1；legs[0] 用实际进度，中间段用期望）。"""
    t = 0.0
    prev = rider.legs[0].end_pos
    if rider.seg_start_pos is not None and rider.seg_duration > 0:
        frac = max(0.0, min(1.0, (now - rider.seg_start_time) / rider.seg_duration))
        t += (1.0 - frac) * rider.legs[0].duration
        prev = rider.legs[0].end_pos
    else:
        t += rider.legs[0].duration
    for leg in rider.legs[1:bi]:
        t += leg.end_pos.dist(prev) / V0 * em
        prev = leg.end_pos
    return t


def _downstream_to_b(rider: Rider, bi: int, from_pos: Point, em: float) -> float:
    """从 from_pos 出发到 B 顾客的期望时间（只含 B 段，B 之后的链不影响 B）。

    插入 C2 后 B 段重算：起点变为 C2 顾客；B 先送完，其后订单不增加
    B 的风险（R10 语义：t_ab 只到 B）。
    """
    return rider.legs[bi].end_pos.dist(from_pos) / V0 * em


def _evaluate_insert(seed: int, order: Order, rider: Rider, riders: list[Rider],
                     now: float, scenario: Scenario, slack: float, delta: float,
                     alpha: float, m: int, em: float) -> tuple:
    """候选 A 的合单评估：返回 (risk_hat, saving_pred, incr_pred,
    detour_km, detour_min_pred, b_delay_pred, c_insert_pred, n_carried_before)。

    插入位置：链中第一个 B 段（deliver/ins_b）之前；若 B 段在 0 位则
    替换当前段（中断 B 送餐，R8 语义）；否则在链中间插入（不中断
    进行中段）。MC 只对新 C 的取送段抽样，下游（B 段重算 + 后续）用期望。
    FIFO 保证先接入的 C 不受后来合单影响（稀释为零，代价由 B 与 A 承担）。
    """
    bi = -1
    for i, leg in enumerate(rider.legs):
        if leg.kind in ("deliver", "ins_b") and leg.order.kind == "B":
            bi = i
            break
    if bi < 0:
        return (1.0, -1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0)
    if bi == 0:
        origin = _current_pos(rider, now)
        t_prefix = 0.0
    else:
        origin = rider.legs[bi - 1].end_pos
        t_prefix = _est_prefix(rider, now, em, bi)
    km_am = origin.dist(order.merchant)
    km_mc = order.merchant.dist(order.customer)
    b_eta = rider.legs[bi].order.eta
    risk_sum = 0.0
    for draws in _insert_pred(seed, order.order_id, rider.rider_id, m, 1):
        u_am, u_mc, u_ab = draws[0], draws[1], draws[2]
        t_am = km_am / V0 * _mult(scenario.rain_severity, u_am)
        t_mc = km_mc / V0 * _mult(scenario.rain_severity, u_mc)
        t_ab = rider.legs[bi].end_pos.dist(order.customer) / V0 * _mult(scenario.rain_severity, u_ab)
        start_mc = max(now + t_prefix + t_am, order.t_ready)
        t_b = start_mc + t_mc + t_ab
        risk_sum += 1.0 if t_b > b_eta + slack else 0.0
    risk_hat = risk_sum / m
    e_am = km_am / V0 * em
    e_mc = km_mc / V0 * em
    start_mc_e = max(now + t_prefix + e_am, order.t_ready)
    c_insert = start_mc_e + e_mc
    b_after = start_mc_e + e_mc + _downstream_to_b(rider, bi, order.customer, em)
    b_before = now + _est_remaining(rider, now, em)
    c_normal = min(_est_delivery(r, order, now, em) for r in riders)
    detour_km = km_am + km_mc
    detour_min = e_am + e_mc
    n_carried = sum(1 for leg in rider.legs if leg.kind in ("ins_cm", "ins_cc"))
    return (risk_hat, c_normal - c_insert,
            (b_after + c_insert) - (b_before + c_normal),
            detour_km, detour_min, b_after - b_before, c_insert, n_carried)


def _insert_order(order: Order, rider: Rider, now: float, scenario: Scenario,
                  detour_km: float, detour_min: float, b_delay: float) -> None:
    """执行合单：把 C 的取送段插入链中 B 段之前；B 段重算（起点变为 C 顾客）。"""
    s = scenario.rain_severity
    bi = -1
    for i, leg in enumerate(rider.legs):
        if leg.kind in ("deliver", "ins_b") and leg.order.kind == "B":
            bi = i
            break
    assert bi >= 0, "插入位置必须存在 B 段"
    if bi == 0:
        a_pos = _current_pos(rider, now)
        origin = a_pos
    else:
        origin = rider.legs[bi - 1].end_pos
    b_order = rider.legs[bi].order
    leg_cm = Leg("ins_cm", order, order.merchant,
                 origin.dist(order.merchant) / V0 * _mult(s, order.u_extra),
                 origin.dist(order.merchant))
    leg_cc = Leg("ins_cc", order, order.customer,
                 order.merchant.dist(order.customer) / V0 * _mult(s, order.u_deliver),
                 order.merchant.dist(order.customer))
    # B 段重算：起点变为 C 顾客（乘数用 B 的送餐乘数）
    rider.legs[bi] = Leg("ins_b", b_order, b_order.customer,
                         order.customer.dist(b_order.customer) / V0 * _mult(s, b_order.u_deliver),
                         order.customer.dist(b_order.customer))
    rider.legs.insert(bi, leg_cc)
    rider.legs.insert(bi, leg_cm)
    if bi == 0:
        rider.seg_start_time = now
        rider.seg_start_pos = Point(origin.x, origin.y)
        rider.seg_duration = rider.legs[0].duration
    rider.n_insertions += 1
    rider.n_carried_c += 1
    rider.insert_extra_km += detour_km
    rider.insert_extra_min += detour_min
    order.inserted = True
    order.rider = rider.rider_id
    order.assigned_at = now
    order.insert_b_order_id = b_order.order_id
    order.insert_detour_km = detour_km
    order.insert_detour_min = detour_min
    order.insert_b_delay_min = b_delay


def run_world(orders: list[Order], riders_init: list[Rider], scenario: Scenario, seed: int, *,
              insertion: bool, slack: float, delta: float, alpha: float, m: int,
              detour_cap: float, eta_mode: str = "frozen",
              prep_max: float = PREP_MAX_DEFAULT,
              nc_max: int = NC_MAX_DEFAULT) -> tuple[list[Order], list[Rider]]:
    """跑一个世界；A_DETOUR_CAP=inf 时无拒绝；eta_mode="frozen" 时承诺
    冻结（与 R6 等价），"dynamic" 时骑手链变化即重估 B 承诺。
    返回 (orders, riders)——骑手对象携带负担统计。"""
    em = _e_mult(scenario.rain_severity)
    riders = [Rider(r.rider_id, Point(r.pos.x, r.pos.y)) for r in riders_init]
    for o in orders:
        o.prep_time = o.prep_time * prep_max  # u -> 实际备餐分钟
        o.t_ready = o.arrival + o.prep_time
        o.wait_min = 0.0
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

    def finalize_leg(rider: Rider, at: float) -> None:
        leg = rider.legs.pop(0)
        rider.pos = leg.end_pos
        rider.km_total += leg.km
        rider.min_busy += leg.duration
        o = leg.order
        o.legs.append({"kind": leg.kind, "start": rider.seg_start_time,
                       "duration": leg.duration, "km": leg.km})
        if leg.kind in ("pickup", "ins_cm"):
            if o.t_ready > at + 1e-9:
                # 等餐（R9）：骑手在商家等待，餐好事件触发取餐完成
                rider.waiting_order = o
                rider.wait_start = at
                rider.seg_start_pos = None
                rider.seg_duration = 0.0
                push(rider, o.t_ready)
                return
            o.pickup_done = at
        if leg.kind in ("deliver", "ins_cc", "ins_b"):
            o.delivered_at = at
        if leg.kind == "ins_cc":
            rider.n_carried_c = max(0, rider.n_carried_c - 1)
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
                              if r.seg_start_pos is not None and r.legs
                              and r.n_carried_c < nc_max
                              and (
                                  # 正在送 B（R10 语义：NC=1 时唯一候选类型）
                                  (r.legs[0].kind in ("deliver", "ins_b")
                                   and r.legs[0].order.kind == "B")
                                  or
                                  # 合单：正在送已接入的 C，且 B 仍在链上（NC>1 才可能）
                                  (r.legs[0].kind == "ins_cc"
                                   and any(lg.kind in ("deliver", "ins_b")
                                           and lg.order.kind == "B" for lg in r.legs))
                              )]
                evals = []
                for r in candidates:
                    out = _evaluate_insert(seed, order, r, riders, now, scenario,
                                           slack, delta, alpha, m, em)
                    risk_hat, saving_pred, incr_pred = out[0], out[1], out[2]
                    if risk_hat <= alpha and saving_pred >= delta - 1e-12:
                        evals.append((incr_pred, r.rider_id, r, out))
                # 平台按预测增量排序询问；A 在期望绕行超阈值时拒绝
                accepted = None
                for _, _, r, out in sorted(evals, key=lambda e: (e[0], e[1])):
                    detour_min = out[4]
                    if detour_min > detour_cap:
                        riders[r.rider_id].n_refusals += 1
                        continue
                    accepted = (r, out)
                    break
                if accepted is not None:
                    r, out = accepted
                    _insert_order(order, r, now, scenario, out[3], out[4], out[5])
                    order.insert_risk_hat = out[0]
                    order.insert_saving_pred = out[1]
                    order.insert_incr_pred = out[2]
                    order.insert_n_carried_before = out[7]
                    order.insert_a_x = _current_pos(r, now).x
                    order.insert_a_y = _current_pos(r, now).y
                    push(r, now + r.seg_duration)
                    if eta_mode == "dynamic":
                        _reestimate(riders, now, em)
                elif evals:
                    # 有合格候选但全部被 A 拒绝
                    order.reject_reason = "rider_refused"
                elif candidates:
                    # 无合格候选：约束失败（原因口径与 R4 一致）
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
                order.eta0 = order.eta
                s = scenario.rain_severity
                rider.legs.append(Leg("pickup", order, order.merchant,
                                      rider.pos.dist(order.merchant) / V0 * _mult(s, order.u_pickup),
                                      rider.pos.dist(order.merchant)))
                rider.legs.append(Leg("deliver", order, order.customer,
                                      order.merchant.dist(order.customer) / V0 * _mult(s, order.u_deliver),
                                      order.merchant.dist(order.customer)))
                if rider.seg_start_pos is None and len(rider.legs) == 2:
                    launch(rider, now)
                if eta_mode == "dynamic":
                    _reestimate(riders, now, em)
            continue
        now = next_done
        _, _, rider_id = heapq.heappop(events)
        rider = riders[rider_id]
        if rider.waiting_order is not None:
            # 等餐完成（R9）：餐已好，取餐完成
            o = rider.waiting_order
            rider.waiting_order = None
            o.wait_min = now - rider.wait_start
            o.pickup_done = now
            rider.seg_start_pos = None
            rider.seg_duration = 0.0
            if rider.legs:
                launch(rider, now)
            continue
        if not rider.legs or rider.seg_start_pos is None:
            continue
        if abs(rider.seg_start_time + rider.seg_duration - now) > 1e-6:
            continue
        finalize_leg(rider, now)
    return orders, riders


def _summary(orders: list[Order], slack: float) -> dict:
    b_orders = [o for o in orders if o.kind == "B" and o.delivered_at < math.inf]
    b_all = [o for o in orders if o.kind == "B"]
    c_all = [o for o in orders if o.kind == "C"]
    durations = [o.delivered_at - o.arrival for o in orders if o.delivered_at < math.inf]
    return {
        "n_orders": len(orders), "n_b": len(b_orders), "n_c": len(c_all),
        "b_risk": (sum(1 for o in b_orders if o.delivered_at > o.eta + slack) / len(b_orders)
                   if b_orders else 0.0),
        "b_eta0_risk": (sum(1 for o in b_orders if o.delivered_at > o.eta0 + slack) / len(b_orders)
                        if b_orders else 0.0),
        "promise_deferral_mean": (sum(o.deferrals for o in b_all) / len(b_all) if b_all else 0.0),
        "promise_defer_min_mean": (sum(o.defer_min for o in b_all) / len(b_all) if b_all else 0.0),
        "wait_mean": (sum(o.wait_min for o in orders if o.delivered_at < math.inf)
                      / sum(1 for o in orders if o.delivered_at < math.inf) if orders else 0.0),
        "sys_total_mean": sum(durations) / len(durations) if durations else 0.0,
        "sys_total_p95": _percentile(durations, 0.95) if durations else 0.0,
        "sys_total_p99": _percentile(durations, 0.99) if durations else 0.0,
        "n_inserted": sum(1 for o in c_all if o.inserted),
        "n_refused": sum(1 for o in c_all if o.reject_reason == "rider_refused"),
    }


def _rider_summary(riders: list[Rider]) -> dict:
    km = [r.km_total for r in riders]
    busy = [r.min_busy for r in riders]
    extra_km = [r.insert_extra_km for r in riders if r.n_insertions > 0]
    extra_min = [r.insert_extra_min for r in riders if r.n_insertions > 0]
    return {
        "rider_km_mean": sum(km) / len(km) if km else 0.0,
        "rider_km_p95": _percentile(km, 0.95),
        "rider_min_mean": sum(busy) / len(busy) if busy else 0.0,
        "rider_min_p95": _percentile(busy, 0.95),
        "n_inserted_riders": len(extra_km),
        "insert_extra_km_p50": _percentile(extra_km, 0.50),
        "insert_extra_km_p95": _percentile(extra_km, 0.95),
        "insert_extra_min_p50": _percentile(extra_min, 0.50),
        "insert_extra_min_p95": _percentile(extra_min, 0.95),
        "n_refusals_total": sum(r.n_refusals for r in riders),
    }


def run_scenario(*, scenario: Scenario = SCENARIOS[0], seed: int = 20260909,
                 n_riders: int = N_RIDERS, slack: float = SLACK, delta: float = 1.0,
                 alpha: float = 0.10, m: int = M_DEFAULT,
                 detour_cap: float = A_DETOUR_CAP_DEFAULT,
                 eta_mode: str = "dynamic",
                 prep_max: float = PREP_MAX_DEFAULT,
                 demand_rain: float = DEMAND_RAIN_DEFAULT,
                 supply_rain: float = SUPPLY_RAIN_DEFAULT,
                 nc_max: int = NC_MAX_DEFAULT,
                 priority_fee: float = PRIORITY_FEE_DEFAULT,
                 elasticity: float = DEMAND_ELASTICITY_DEFAULT) -> dict:
    if slack <= 0 or delta < 0 or not 0 <= alpha <= 1 or m < 2 or detour_cap <= 0:
        raise ValueError("参数越界")
    if eta_mode not in ETA_MODES:
        raise ValueError(f"eta_mode must be in {ETA_MODES}")
    if demand_rain <= -1 or supply_rain < 0 or supply_rain >= 1:
        raise ValueError("demand_rain > -1, 0 <= supply_rain < 1")
    sev = scenario.rain_severity
    lam_eff = scenario.lam * (1.0 + demand_rain * sev)
    n_eff = max(1, round(n_riders * (1.0 - supply_rain * sev)))
    orders_b = generate_orders(scenario, seed, lam=lam_eff,
                                priority_fee=priority_fee, elasticity=elasticity)
    orders_t = generate_orders(scenario, seed, lam=lam_eff,
                                priority_fee=priority_fee, elasticity=elasticity)
    riders = generate_riders(n_eff, seed)
    baseline, _ = run_world(orders_b, riders, scenario, seed,
                            insertion=False, slack=slack, delta=delta, alpha=alpha, m=m,
                            detour_cap=detour_cap, eta_mode=eta_mode, prep_max=prep_max,
                            nc_max=nc_max)
    riders_t = generate_riders(n_eff, seed)
    treatment, riders_t = run_world(orders_t, riders_t, scenario, seed,
                                    insertion=True, slack=slack, delta=delta, alpha=alpha, m=m,
                                    detour_cap=detour_cap, eta_mode=eta_mode, prep_max=prep_max,
                                    nc_max=nc_max)
    b_by_id = {o.order_id: o for o in baseline}
    rows = []
    for o in treatment:
        bo = b_by_id[o.order_id]
        rows.append({
            "order_id": o.order_id, "kind": o.kind, "arrival": o.arrival,
            "merchant_x": o.merchant.x, "merchant_y": o.merchant.y,
            "customer_x": o.customer.x, "customer_y": o.customer.y,
            "eta": o.eta, "eta0": o.eta0,
            "deferrals": o.deferrals, "defer_min": o.defer_min,
            "prep_time": o.prep_time, "t_ready": o.t_ready, "wait_min": o.wait_min,
            "rider": o.rider, "assigned_at": o.assigned_at,
            "pickup_done": o.pickup_done, "delivered_at": o.delivered_at,
            "inserted": o.inserted, "reject_reason": o.reject_reason,
            "insert_risk_hat": o.insert_risk_hat,
            "insert_saving_pred": o.insert_saving_pred,
            "insert_incr_pred": o.insert_incr_pred,
            "insert_a_x": o.insert_a_x,
            "insert_a_y": o.insert_a_y,
            "insert_detour_km": o.insert_detour_km,
            "insert_detour_min": o.insert_detour_min,
            "insert_n_carried_before": o.insert_n_carried_before,
            "insert_b_delay_min": o.insert_b_delay_min,
            "insert_b_order_id": o.insert_b_order_id,
            "baseline_delivered": bo.delivered_at,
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
        "slack": slack, "delta": delta, "alpha": alpha, "m": m, "detour_cap": detour_cap,
        "eta_mode": eta_mode, "prep_max": prep_max,
        "lambda": scenario.lam, "lam_eff": lam_eff, "n_eff": n_eff,
        "demand_rain": demand_rain, "supply_rain": supply_rain,
        "nc_max": nc_max,
        "priority_fee": priority_fee,
        "elasticity": elasticity,
        "baseline": sb, "treatment": st,
        "insertion_rate": st["n_inserted"] / st["n_c"] if st["n_c"] else 0.0,
        "refusal_rate": st["n_refused"] / st["n_c"] if st["n_c"] else 0.0,
        "b_eta0_risk_treat": st["b_eta0_risk"],
        "promise_deferral_mean": st["promise_deferral_mean"],
        "promise_defer_min_mean": st["promise_defer_min_mean"],
        "c_speedup_mean": sum(c_speedups) / len(c_speedups) if c_speedups else 0.0,
        "c_unfulfilled_rate": unfulfilled,
        "sys_total_delta": st["sys_total_mean"] - sb["sys_total_mean"],
        "b_risk_delta": st["b_risk"] - sb["b_risk"],
        "platform_profit": (
            priority_fee * sum(1 for o in treatment if o.kind == "C" and o.inserted)
            - DETOUR_FEE * sum(o.insert_detour_km for o in treatment
                               if o.kind == "C" and o.inserted and o.insert_detour_km)
            - B_COMP * sum(1 for o in treatment
                           if o.kind == "B" and o.delivered_at < 1e12
                           and o.delivered_at > o.eta + slack)
        ),
        "n_applied": sum(1 for o in treatment if o.kind == "C"),
        "rider": _rider_summary(riders_t),
    }
    return {
        "model_spec_id": "r12-pricing-1.0",
        "scenario": scenario.name, "seed": seed, "n_riders": n_riders,
        "draw_fingerprint": _fingerprint(orders_b, scenario, seed),
        "orders": rows,
        "summary": summary,
    }


def simulate_all(**kwargs: object) -> dict[str, object]:
    return {
        "metadata": {
            "model": "system flow + burden + refusal + dynamic ETA + prep + elasticity + batching + pricing",
            "common_random_numbers": "order-level (same as R4)",
            "metrics": {
                "B": "delivered_at > ETA + SLACK",
                "C": "speedup = baseline_delivered - treatment_delivered",
                "A": "km_total, min_busy, insert_extra_km/min (recorded burden)",
                "refusal": "A refuses insertion when expected detour > detour_cap",
            },
            "r4": "same world with detour_cap=inf (must match exactly)",
        },
        "results": [run_scenario(scenario=scenario, **kwargs) for scenario in SCENARIOS],
    }


def _write_csv(path: str, results: list[dict]) -> None:
    output = Path(path)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=output.parent,
                            prefix=".r6-sim-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=[k for k in results[0]["orders"][0] if k != "legs"])
        writer.writeheader()
        for result in results:
            for row in result["orders"]:
                writer.writerow({k: v for k, v in row.items() if k != "legs"})
    temporary.replace(output)


def _self_check() -> None:
    # fee=5 应与 R11 等价（p=0.20，需求曲线回到基准）——用 R11 模块交叉验证
    spec = importlib.util.spec_from_file_location("r11_batching", "r11_batching.py")
    r11 = importlib.util.module_from_spec(spec)
    sys.modules["r11_batching"] = r11
    spec.loader.exec_module(r11)
    for sc in (SCENARIOS[2], SCENARIOS[5]):
        a = run_scenario(scenario=sc, seed=7, n_riders=8, m=30, detour_cap=1e18,
                         eta_mode="dynamic", prep_max=0.0,
                         demand_rain=0.0, supply_rain=0.0, nc_max=1,
                         priority_fee=FEE_REF, elasticity=1.0)
        b = r11.run_scenario(scenario=sc, seed=7, n_riders=8, m=30, detour_cap=1e18,
                             eta_mode="dynamic", prep_max=0.0,
                             demand_rain=0.0, supply_rain=0.0, nc_max=1)
        sa, sb = a["summary"], b["summary"]
        for k in ("insertion_rate", "b_risk_delta", "c_speedup_mean", "c_unfulfilled_rate",
                  "promise_deferral_mean", "promise_defer_min_mean"):
            if abs(sa[k] - sb[k]) > 1e-8:
                raise AssertionError(f"fee=5 与 R11 不一致 {k}: {sa[k]} != {sb[k]}")
        for ra, rb in zip(a["orders"], b["orders"]):
            for k in ("inserted", "delivered_at", "pickup_done", "baseline_delivered",
                      "reject_reason", "eta", "kind"):
                if ra[k] != rb[k]:
                    raise AssertionError(f"fee=5 订单 {ra['order_id']} {k} 不一致")
    # 需求曲线生效：fee 升高 → 申请（C）减少
    low = run_scenario(scenario=SCENARIOS[2], seed=7, n_riders=8, m=30, detour_cap=1e18,
                       eta_mode="dynamic", prep_max=5.0, nc_max=2,
                       priority_fee=2.5, elasticity=1.0)
    high = run_scenario(scenario=SCENARIOS[2], seed=7, n_riders=8, m=30, detour_cap=1e18,
                        eta_mode="dynamic", prep_max=5.0, nc_max=2,
                        priority_fee=15.0, elasticity=1.0)
    assert low["summary"]["n_applied"] > high["summary"]["n_applied"], "费升申请应减少"
    print("self-check: ok (R12 pricing; fee=5 == R11, demand curve responds to fee)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--riders", type=int, default=N_RIDERS)
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--slack", type=float, default=SLACK)
    parser.add_argument("--delta", type=float, default=1.0)
    parser.add_argument("--alpha", type=float, default=0.10)
    parser.add_argument("--m", type=int, default=M_DEFAULT)
    parser.add_argument("--cap", type=float, default=A_DETOUR_CAP_DEFAULT)
    parser.add_argument("--eta-mode", type=str, default="dynamic", choices=ETA_MODES)
    parser.add_argument("--prep-max", type=float, default=PREP_MAX_DEFAULT)
    parser.add_argument("--demand-rain", type=float, default=DEMAND_RAIN_DEFAULT)
    parser.add_argument("--supply-rain", type=float, default=SUPPLY_RAIN_DEFAULT)
    parser.add_argument("--nc-max", type=int, default=NC_MAX_DEFAULT)
    parser.add_argument("--fee", type=float, default=PRIORITY_FEE_DEFAULT)
    parser.add_argument("--elasticity", type=float, default=DEMAND_ELASTICITY_DEFAULT)
    parser.add_argument("--csv", metavar="PATH")
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    output = simulate_all(n_riders=args.riders, seed=args.seed, slack=args.slack,
                          delta=args.delta, alpha=args.alpha, m=args.m, detour_cap=args.cap,
                          eta_mode=args.eta_mode, prep_max=args.prep_max,
                          demand_rain=args.demand_rain, supply_rain=args.supply_rain,
                          nc_max=args.nc_max,
                          priority_fee=args.fee, elasticity=args.elasticity)
    if args.csv:
        _write_csv(args.csv, output["results"])
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    import importlib.util as _iu
    import sys as _sys
    _spec = _iu.spec_from_file_location("r11_batching", "r11_batching.py")
    _m = _iu.module_from_spec(_spec)
    _sys.modules["r11_batching"] = _m
    _spec.loader.exec_module(_m)
    main()
