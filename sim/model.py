from __future__ import annotations

from dataclasses import dataclass, field
import heapq
import math
import random
from statistics import NormalDist

POLICIES = ("normal", "insert", "exclusive", "exclusive_ratio", "exclusive_ready", "exclusive_system")


def dist(a, b):
    """街道按棋盘走：曼哈顿距离，不能穿楼飞过去。"""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


CONFIG = dict(
    n_riders=24,
    area=8.0,
    speed=0.35,          # 公里/分钟，约 21 公里/小时
    capacity=3,          # 普通骑手最多同时带几单
    horizon=210.0,       # 下单截止时间，之后只送完不再进新单
    base_rate=0.65,      # 每分钟下单量
    max_jobs=5,          # 每名骑手尚未送达的订单上限
    rain=0.0,            # 0=无雨，1=暴雨
    demand_uplift=0.0,   # 下雨带来的需求放大
    prep_min=4.0,
    prep_max=16.0,       # 出餐时间实际值下单时未知
    prep_sigma=0.0,      # >0 时改用对数正态（长尾），0=均匀分布
    patience=0.0,        # 超过承诺多少分钟顾客会取消；0=不取消
    promise_buffer=8.0,
    fee=5.0,
    comp=5.0,
    rider_share=0.5,
    cost_per_km=0.8,
    gate=0.30,           # 空闲骑手占比低于此值时停售
    claim=5.0,           # 对外宣传的提速口径（分钟），用于统计"兑现率"
    ready_tol=5.0,       # 兑现型停售：这单比"空车独送"多等超过此值就不卖
    sys_tol=15.0,        # 系统型停售：这一卖让全车队合计多等的分钟上限
    dispatch="self",     # 派单目标：self=只让这一单最快；system=让全车队总耗时最小
    delta=1.0,           # 插队模式：要求的预测提速
    budget=2.0,          # 插队模式：允许给别人造成的预测延误
)


@dataclass
class Stop:
    oid: int
    pickup: bool


@dataclass
class Order:
    oid: int
    applicant: bool
    shop: tuple
    home: tuple
    t_arrive: float
    prep: float                  # 实际出餐分钟数（下单时未知）
    prep_est: float = 0.0        # 平台估计（只用这个做预测）
    ready: float = math.inf      # 实际可取餐时刻
    promise: float = math.inf
    assigned: int = -1
    delivered: float = math.inf
    sold: bool = False
    cancelled: bool = False
    mode: str = "normal"


@dataclass
class Rider:
    rid: int
    pos: tuple
    queue: list = field(default_factory=list)
    carried: set = field(default_factory=set)
    arrive_at: float = math.inf
    version: int = 0
    exclusive_oid: int = -1
    km: float = 0.0
    wait_min: float = 0.0


def rain_factor(cfg):
    return 1.0 + 0.55 * cfg["rain"]


def travel(cfg, a, b):
    return dist(a, b) * rain_factor(cfg) / cfg["speed"]


# ---------------------------------------------------------------- 输入生成

def make_orders(cfg, seed, rate):
    rng = random.Random(seed)
    orders, t, oid = [], 0.0, 0
    median = (cfg["prep_min"] + cfg["prep_max"]) / 2
    while True:
        t += rng.expovariate(rate)
        if t >= cfg["horizon"]:
            break
        shop = (rng.uniform(0, cfg["area"]), rng.uniform(0, cfg["area"]))
        home = (rng.uniform(0, cfg["area"]), rng.uniform(0, cfg["area"]))
        u = rng.random()
        if cfg["prep_sigma"] > 0:
            # 用同一分位点改变出餐分布，保持到达、地点和申请身份不变。
            z = NormalDist().inv_cdf(max(1e-15, u))
            prep = median * math.exp(cfg["prep_sigma"] * z)
            prep = min(max(prep, cfg["prep_min"] / 2), cfg["prep_max"] * 4)
            est = median          # 平台按中位数估，偏乐观
        else:
            prep = cfg["prep_min"] + u * (cfg["prep_max"] - cfg["prep_min"])
            est = median
        orders.append(Order(oid=oid, applicant=rng.random() < 0.25, shop=shop, home=home,
                            t_arrive=t, prep=prep, prep_est=est, ready=t + prep))
        oid += 1
    return orders


def make_riders(cfg, seed):
    rng = random.Random(seed + 7919)
    return [Rider(rid=i, pos=(rng.uniform(0, cfg["area"]), rng.uniform(0, cfg["area"])))
            for i in range(cfg["n_riders"])]


# ---------------------------------------------------------------- 预测

def simulate_queue(rider, queue, orders, now, cfg):
    """用平台估计值往后推，返回 {订单号: 预计送达}。"""
    t, pos = now, rider.pos
    minutes_per_km = rain_factor(cfg) / cfg["speed"]
    out = {}
    for stop in queue:
        order = orders[stop.oid]
        node = order.shop if stop.pickup else order.home
        t += dist(pos, node) * minutes_per_km
        if stop.pickup:
            t = max(t, order.t_arrive + order.prep_est)
        else:
            out[stop.oid] = t
        pos = node
    return out


def feasible_seq(rider, seq, cfg):
    carried = set(rider.carried)
    for stop in seq:
        if stop.pickup:
            carried.add(stop.oid)
            if len(carried) > cfg["capacity"]:
                return False
        elif stop.oid in carried:
            carried.remove(stop.oid)
        else:
            return False
    return not carried


def insertions(rider, pickup, drop, cfg):
    base = rider.queue
    # 锁住已经开始的第一段行程。
    for i in range(int(bool(base)), len(base) + 1):
        for j in range(i, len(base) + 1):
            route = base[:i] + [pickup] + base[i:j] + [drop] + base[j:]
            if feasible_seq(rider, route, cfg):
                yield route


def optimize(rider, route, orders, now, cfg):
    """对选中的普通路线做相邻交换，队首不动。"""
    cost = sum(simulate_queue(rider, route, orders, now, cfg).values())
    while True:
        for i in range(1, len(route) - 1):
            alt = route.copy()
            alt[i], alt[i+1] = alt[i+1], alt[i]
            if not feasible_seq(rider, alt, cfg):
                continue
            value = sum(simulate_queue(rider, alt, orders, now, cfg).values())
            if value < cost - 1e-9:
                route, cost = alt, value
                break
        else:
            return route


def choose(riders, order, orders, now, cfg, policy):
    oid = order.oid
    pickup, drop = Stop(oid, True), Stop(oid, False)
    mode = policy if order.applicant else "normal"
    if mode == "exclusive_ratio" and sum(not r.queue for r in riders) < cfg["gate"] * len(riders):
        mode = "normal"
    ordinary = special = None
    for rider in riders:
        if rider.exclusive_oid >= 0 or len(rider.queue) + len(rider.carried) >= 2 * cfg["max_jobs"]:
            continue
        ref = simulate_queue(rider, rider.queue, orders, now, cfg)
        before = sum(ref.values())
        if mode != "normal":
            tail = rider.queue + [pickup, drop]
            end = simulate_queue(rider, tail, orders, now, cfg)[oid]
            if mode.startswith("exclusive") and (special is None or end < special[0] - 1e-9):
                # 追加到末尾不改变既有任务的预测时间。
                special = (end, rider, tail, end, end)
            if mode in ("exclusive", "exclusive_ratio"):
                continue
        for route in insertions(rider, pickup, drop, cfg):
            pred = simulate_queue(rider, route, orders, now, cfg)
            extra = sum(pred.values()) - before
            score = pred[oid] if cfg["dispatch"] == "self" else extra
            candidate = (score, rider, route, pred[oid], extra)
            if ordinary is None or score < ordinary[0] - 1e-9:
                ordinary = candidate
            if (mode == "insert" and end - pred[oid] >= cfg["delta"]
                    and all(pred[k] - ref[k] <= cfg["budget"] for k in ref)
                    and (special is None or score < special[0] - 1e-9)):
                special = candidate

    if ordinary and cfg["dispatch"] == "reroute":
        _, rider, route, _, _ = ordinary
        route = optimize(rider, route, orders, now, cfg)
        pred = simulate_queue(rider, route, orders, now, cfg)
        extra = sum(pred.values()) - sum(simulate_queue(rider, rider.queue, orders, now, cfg).values())
        ordinary = (extra, rider, route, pred[oid], extra)
    if special and mode == "exclusive_ready":
        solo = simulate_queue(special[1], [pickup, drop], orders, now, cfg)[oid]
        if special[3] - solo > cfg["ready_tol"]:
            special = None
    if special and mode == "exclusive_system" and special[4] - ordinary[4] > cfg["sys_tol"]:
        special = None
    if special:
        return special, "insert" if mode == "insert" else "exclusive"
    return ordinary, "normal"


def advance(rider, elapsed, cfg, orders):
    """在事件之间先横后纵移动。到店后等餐的时间另计。"""
    if not rider.queue:
        return
    stop = rider.queue[0]
    order = orders[stop.oid]
    dest = order.shop if stop.pickup else order.home
    remaining = elapsed * cfg["speed"] / rain_factor(cfg)
    pos = list(rider.pos)
    for axis in (0, 1):
        diff = dest[axis] - pos[axis]
        step = min(abs(diff), remaining)
        pos[axis] = dest[axis] if step == abs(diff) else pos[axis] + math.copysign(step, diff)
        rider.km += step
        remaining -= step
    rider.pos = tuple(pos)
    if stop.pickup:
        rider.wait_min += remaining * rain_factor(cfg) / cfg["speed"]


def run(policy, cfg, seed):
    if policy not in POLICIES or cfg["dispatch"] not in ("self", "system", "reroute"):
        raise ValueError("未知的服务或派单规则")
    if min(cfg["n_riders"], cfg["max_jobs"], cfg["capacity"], cfg["speed"]) <= 0:
        raise ValueError("骑手数、任务上限、载量和速度必须为正")
    rate = cfg["base_rate"] * (1 + cfg["demand_uplift"] * cfg["rain"])
    orders = make_orders(cfg, seed, rate)
    riders = make_riders(cfg, seed)
    events, pool = [], []
    # 同时事件先送达，再取消，最后接收新请求。
    arrive, cancel, request = range(3)

    def schedule(rider):
        rider.version += 1
        if not rider.queue:
            rider.arrive_at = math.inf
            return
        stop = rider.queue[0]
        order = orders[stop.oid]
        dest = order.shop if stop.pickup else order.home
        eta = now + travel(cfg, rider.pos, dest)
        rider.arrive_at = max(eta, order.ready) if stop.pickup else eta
        heapq.heappush(events, (rider.arrive_at, arrive, rider.rid, rider.version))

    for order in orders:
        heapq.heappush(events, (order.t_arrive, request, order.oid, 0))
    last = 0.0
    while events:
        now, kind, ident, version = heapq.heappop(events)
        if kind == arrive and riders[ident].version != version:
            continue
        if kind == cancel and math.isfinite(orders[ident].delivered):
            continue
        for rider in riders:
            advance(rider, now - last, cfg, orders)
        last = now
        if kind == request:
            pool.append(orders[ident])
        elif kind == cancel:
            order = orders[ident]
            rider = riders[order.assigned]
            order.cancelled = True
            head = rider.queue[0].oid == ident
            rider.queue = [s for s in rider.queue if s.oid != ident]
            rider.carried.discard(ident)
            if rider.exclusive_oid == ident:
                rider.exclusive_oid = -1
            if head:
                schedule(rider)
        else:
            rider = riders[ident]
            stop = rider.queue.pop(0)
            order = orders[stop.oid]
            if stop.pickup:
                if order.mode == "exclusive":
                    assert not rider.carried and rider.queue == [Stop(order.oid, False)]
                rider.pos = order.shop
                rider.carried.add(stop.oid)
                assert len(rider.carried) <= cfg["capacity"] and now >= order.ready
            else:
                rider.pos = order.home
                rider.carried.remove(stop.oid)
                order.delivered = now
                if rider.exclusive_oid == stop.oid:
                    rider.exclusive_oid = -1
            schedule(rider)

        while pool:
            order = pool[0]
            candidate, mode = choose(riders, order, orders, now, cfg, policy)
            if candidate is None:
                break
            pool.pop(0)
            _, rider, route, pred, _ = candidate
            assert rider.exclusive_oid < 0
            if mode == "exclusive":
                rider.exclusive_oid = order.oid
            order.assigned = rider.rid
            order.mode = mode
            order.sold = mode != "normal"
            order.promise = pred + cfg["promise_buffer"]
            if cfg["patience"] > 0:
                heapq.heappush(events, (order.promise + cfg["patience"], cancel, order.oid, 0))
            if rider.queue:
                assert rider.queue[0] == route[0]
                rider.queue = route
            else:
                rider.queue = route
                schedule(rider)

    assert not pool and all(not r.queue and not r.carried and r.exclusive_oid < 0 for r in riders)
    assert all(o.cancelled != math.isfinite(o.delivered) and o.assigned >= 0 for o in orders)
    return orders, riders
