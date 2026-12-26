"""R34纯候选内核：冻结旧顺序，枚举取送插入，计入全部旧单。"""
from dataclasses import dataclass
import math

TOL = 1e-9


@dataclass(frozen=True)
class Request:
    order_id: int
    kind: str
    merchant: int
    customer: int
    arrival: float
    ready: float


@dataclass(frozen=True)
class Stop:
    order_id: int
    pickup: bool


@dataclass(frozen=True)
class RouteState:
    rider_id: int
    start_times: tuple[float, ...]
    stops: tuple[Stop, ...] = ()
    carried: tuple[int, ...] = ()
    locked_prefix: int = 0


@dataclass(frozen=True)
class Forecast:
    completed: tuple[tuple[int, float], ...]
    travel: float
    waiting: float


@dataclass(frozen=True)
class Candidate:
    rider_id: int
    pickup_index: int
    delivery_index: int
    stops: tuple[Stop, ...]
    completed: tuple[tuple[int, float], ...]
    objective: float
    travel_delta: float
    wait_delta: float

    @property
    def key(self):
        return self.objective, self.rider_id, self.pickup_index, self.delivery_index


@dataclass(frozen=True)
class Decision:
    normal: Candidate
    chosen: Candidate
    priority_accepted: bool
    n_candidates: int
    n_priority_eligible: int
    old_B_delays: tuple[tuple[int, float], ...]
    new_speedup: float


class CapacityError(ValueError):
    """仅用于过滤物理承载不可行的插入；不吞掉其他输入错误。"""


def _finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(f"{name}必须是有限非负数")


def _identifier(value, name):
    if type(value) is not int or value < 0:
        raise ValueError(f"{name}必须是非负整数")


def evaluate(route, stops, requests, times, now, capacity):
    """预测路线；传入已校验的矩阵。此函数仍检查取送状态和容量。"""
    onboard = set(route.carried)
    if len(onboard) != len(route.carried):
        raise ValueError("已携带订单重复")
    if len(onboard) > capacity:
        raise CapacityError("初始承载超限")
    picked = set(onboard)
    done, completed = set(), {}
    t, travel, waiting, previous = now, 0.0, 0.0, None
    for stop in stops:
        if type(stop.pickup) is not bool:
            raise ValueError("停靠取送标志必须是bool")
        request = requests[stop.order_id]
        target = request.merchant if stop.pickup else request.customer
        duration = route.start_times[target] if previous is None else times[previous][target]
        t += duration
        travel += duration
        previous = target
        if stop.pickup:
            if stop.order_id in picked:
                raise ValueError("重复取餐或已取餐再次取餐")
            waiting += max(0.0, request.ready - t)
            t = max(t, request.ready)
            picked.add(stop.order_id)
            onboard.add(stop.order_id)
            if len(onboard) > capacity:
                raise CapacityError("途中承载超限")
        else:
            if stop.order_id not in onboard or stop.order_id in done:
                raise ValueError("送餐先于取餐或重复送餐")
            onboard.remove(stop.order_id)
            done.add(stop.order_id)
            completed[stop.order_id] = t
    if onboard or picked != done:
        raise ValueError("路线未包含全部送达")
    return Forecast(tuple(sorted(completed.items())), travel, waiting)


def _validate(routes, requests, new, times, now, capacity):
    _finite(now, "当前时间")
    if type(capacity) is not int or capacity < 1:
        raise ValueError("capacity必须为正整数")
    if not routes or not times:
        raise ValueError("骑手与时间矩阵不能为空")
    n = len(times)
    for i, row in enumerate(times):
        if len(row) != n:
            raise ValueError("时间矩阵必须为方阵")
        for value in row:
            _finite(value, "旅行时间")
        if row[i] != 0:
            raise ValueError("矩阵对角必须为零")
    _identifier(new.order_id, "新订单ID")
    if new.order_id in requests:
        raise ValueError("新订单已在旧请求中")
    for key, request in list(requests.items()) + [(new.order_id, new)]:
        _identifier(request.order_id, "订单ID")
        if key != request.order_id or request.kind not in ("B", "C"):
            raise ValueError("请求key/类别错误")
        for node in (request.merchant, request.customer):
            if type(node) is not int or not 0 <= node < n:
                raise ValueError("订单节点越界")
        _finite(request.arrival, "到达时间")
        _finite(request.ready, "备餐时间")
        if request.arrival > now or request.ready < request.arrival:
            raise ValueError("含未来订单或备餐早于下单")
    rider_ids, assigned = set(), set()
    for route in routes:
        _identifier(route.rider_id, "骑手ID")
        if route.rider_id in rider_ids:
            raise ValueError("骑手ID重复")
        rider_ids.add(route.rider_id)
        if len(route.start_times) != n:
            raise ValueError("当前位置时间向量长度错误")
        for value in route.start_times:
            _finite(value, "当前位置旅行时间")
        if type(route.locked_prefix) is not int or not 0 <= route.locked_prefix <= len(route.stops):
            raise ValueError("锁定前缀错误")
        for oid in route.carried:
            _identifier(oid, "已携带订单ID")
        for stop in route.stops:
            _identifier(stop.order_id, "停靠订单ID")
        ids = set(route.carried) | {s.order_id for s in route.stops}
        if not ids <= requests.keys() or assigned & ids:
            raise ValueError("未知订单或订单分属多个骑手")
        assigned |= ids
        evaluate(route, route.stops, requests, times, now, capacity)
    if assigned != requests.keys():
        raise ValueError("旧订单不在车队路线中")


def enumerate_candidates(routes, requests, new, times, *, now, capacity):
    """所有候选含相同车队订单集合，旧单相对顺序保持。"""
    _validate(routes, requests, new, times, now, capacity)
    all_requests = dict(requests)
    all_requests[new.order_id] = new
    baselines = {r.rider_id: evaluate(r, r.stops, requests, times, now, capacity) for r in routes}
    base_completed = {oid: t for prediction in baselines.values() for oid, t in prediction.completed}
    candidates = []
    for route in routes:
        n = len(route.stops)
        # ponytail: O(n²)插入位置、每次O(n)求值；先保留全枚举审计，再凭运行时证据优化。
        for pickup in range(route.locked_prefix, n + 1):
            with_pickup = route.stops[:pickup] + (Stop(new.order_id, True),) + route.stops[pickup:]
            for delivery in range(pickup + 1, n + 2):
                sequence = with_pickup[:delivery] + (Stop(new.order_id, False),) + with_pickup[delivery:]
                try:
                    forecast = evaluate(route, sequence, all_requests, times, now, capacity)
                except CapacityError:
                    continue
                completed = dict(base_completed)
                completed.update(forecast.completed)
                baseline = baselines[route.rider_id]
                candidates.append(Candidate(route.rider_id, pickup, delivery, sequence,
                                            tuple(sorted(completed.items())), sum(completed.values()),
                                            forecast.travel - baseline.travel,
                                            forecast.waiting - baseline.waiting))
    return tuple(candidates)


def choose(routes, requests, new, times, *, now, capacity,
           mode="insert", priority=False, delta=1.0, budget=1.0):
    """同一状态的普通反事实与服务约束；不含概率、收入或未来信息。"""
    if mode not in ("tail", "insert") or type(priority) is not bool:
        raise ValueError("路线规则或优先开关错误")
    _finite(delta, "提速门槛")
    _finite(budget, "B延误预算")
    candidates = enumerate_candidates(routes, requests, new, times, now=now, capacity=capacity)
    lengths = {r.rider_id: len(r.stops) for r in routes}
    ordinary = candidates if mode == "insert" else tuple(
        c for c in candidates if c.pickup_index == lengths[c.rider_id]
        and c.delivery_index == lengths[c.rider_id] + 1)
    if not ordinary:
        raise ValueError("没有普通回退候选，输入状态或容量策略需处理")
    normal = min(ordinary, key=lambda c: c.key)
    reference = dict(normal.completed)
    eligible = []
    if priority and new.kind == "C":
        for candidate in candidates:
            completed = dict(candidate.completed)
            if reference[new.order_id] - completed[new.order_id] < delta - TOL:
                continue
            if any(completed[oid] - reference[oid] > budget + TOL
                   for oid, request in requests.items() if request.kind == "B"):
                continue
            eligible.append(candidate)
    chosen = min(eligible, key=lambda c: c.key) if eligible else normal
    completed = dict(chosen.completed)
    delays = tuple((oid, completed[oid] - reference[oid]) for oid in sorted(requests)
                   if requests[oid].kind == "B")
    return Decision(normal, chosen, bool(eligible), len(candidates), len(eligible), delays,
                    reference[new.order_id] - completed[new.order_id])
