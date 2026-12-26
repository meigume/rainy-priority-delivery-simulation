"""R34动态开发层：候选内核与实际行驶分离，任务版本使过期事件失效。"""
from __future__ import annotations
from dataclasses import asdict, dataclass, field
import heapq
import math

from r34_insertion import Request, RouteState, Stop, choose


@dataclass(frozen=True)
class Position:
    u: int
    v: int
    offset: float = 0.0  # 沿无向边u->v的公里数；u=v代表节点。


@dataclass(frozen=True)
class Network:
    distances: tuple[tuple[float, ...], ...]
    edges: tuple[tuple[int, int, float], ...]

    def __post_init__(self):
        n = len(self.distances)
        if not n or any(len(row) != n for row in self.distances):
            raise ValueError("路网距离必须是非空方阵")
        adjacency = [[] for _ in range(n)]
        seen = set()
        for u, v, length in self.edges:
            if type(u) is not int or type(v) is not int or not 0 <= u < n or not 0 <= v < n or u == v:
                raise ValueError("路网边端点错误")
            if isinstance(length, bool) or not math.isfinite(length) or length <= 0 or tuple(sorted((u, v))) in seen:
                raise ValueError("边长度或重复边错误")
            seen.add(tuple(sorted((u, v))))
            adjacency[u].append((v, length))
            adjacency[v].append((u, length))
        for source, row in enumerate(self.distances):
            actual = [math.inf] * n
            actual[source] = 0.0
            queue = [(0.0, source)]
            while queue:
                distance, u = heapq.heappop(queue)
                if distance > actual[u]:
                    continue
                for v, length in adjacency[u]:
                    if distance + length < actual[v]:
                        actual[v] = distance + length
                        heapq.heappush(queue, (actual[v], v))
            if any(isinstance(value, bool) or not math.isfinite(value) or value < 0
                   or not math.isclose(value, expected, rel_tol=1e-10, abs_tol=1e-10)
                   for value, expected in zip(row, actual)):
                raise ValueError("路网距离与边最短路不一致或不连通")
        object.__setattr__(self, "_adjacency", tuple(tuple(sorted(a)) for a in adjacency))

    def validate_position(self, point):
        n = len(self.distances)
        if type(point.u) is not int or type(point.v) is not int or not 0 <= point.u < n or not 0 <= point.v < n:
            raise ValueError("位置节点错误")
        if not math.isfinite(point.offset):
            raise ValueError("位置偏移不是有限数")
        if point.u == point.v:
            if point.offset != 0:
                raise ValueError("节点位置不应带偏移")
            return
        lengths = [w for v, w in self._adjacency[point.u] if v == point.v]
        if not lengths or not 0 <= point.offset <= lengths[0]:
            raise ValueError("位置不在有效边上")

    def start_distances(self, point):
        if point.u == point.v:
            return self.distances[point.u]
        length = next(w for v, w in self._adjacency[point.u] if v == point.v)
        return tuple(min(point.offset + a, length - point.offset + b)
                     for a, b in zip(self.distances[point.u], self.distances[point.v]))

    def path(self, point, target):
        """返回(起点位置,边端点,公里)片段；可沿当前边回头，不穿越虚构直边。"""
        pieces = []
        if point.u == point.v:
            node = point.u
        else:
            length = next(w for v, w in self._adjacency[point.u] if v == point.v)
            _, node, partial = min((point.offset + self.distances[point.u][target], point.u, point.offset),
                                   (length - point.offset + self.distances[point.v][target], point.v, length - point.offset))
            if partial > 0:
                pieces.append((point, node, partial))
        for _ in range(len(self.distances)):
            if node == target:
                return tuple(pieces)
            options = [(v, length) for v, length in self._adjacency[node]
                       if math.isclose(length + self.distances[v][target], self.distances[node][target],
                                       rel_tol=1e-10, abs_tol=1e-10)]
            if not options:
                raise AssertionError("无法恢复最短路")
            other, length = min(options)
            pieces.append((Position(node, node), other, length))
            node = other
        raise AssertionError("最短路恢复出现环")


@dataclass(frozen=True)
class InputOrder:
    request: Request
    pickup_u: float
    delivery_u: float


@dataclass(frozen=True)
class Flight:
    started: float
    duration: float
    pieces: tuple
    stop: Stop

    @property
    def length(self):
        return sum(piece[2] for piece in self.pieces)


@dataclass
class MovingRider:
    rider_id: int
    point: Position
    stops: tuple[Stop, ...] = ()
    carried: set[int] = field(default_factory=set)
    flight: Flight | None = None
    wait_started: float | None = None
    version: int = 0
    travel_km: float = 0.0
    travel_min: float = 0.0
    wait_min: float = 0.0


def position_at(flight, now):
    if now < flight.started - 1e-9 or now > flight.started + flight.duration + 1e-8:
        raise ValueError("时间不在行程内")
    if flight.duration == 0:
        if flight.pieces:
            return Position(flight.pieces[-1][1], flight.pieces[-1][1])
        raise ValueError("零距离行程位置由骑手节点提供")
    remaining = flight.length * max(0.0, min(1.0, (now - flight.started) / flight.duration))
    for start, end, length in flight.pieces:
        if remaining >= length - 1e-12:
            remaining -= length
            continue
        if start.u == start.v:
            return Position(start.u, end, max(0.0, remaining))
        offset = start.offset + remaining if end == start.v else start.offset - remaining
        return Position(start.u, start.v, offset)
    endpoint = flight.pieces[-1][1]
    return Position(endpoint, endpoint)


def _number(value, name, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0 or (positive and value == 0):
        raise ValueError(f"{name}必须为有限{'正' if positive else '非负'}数")


def run_world(network, orders, rider_nodes, *, policy, severity=0.0, speed=0.4,
              capacity=3, delta=1.0, budget=2.0, slack=10.0, common_deadlines=None,
              audit=True):
    """固定资源、无取消、全接单；预测只用已知备餐、当前位置和期望旅行时间。"""
    if policy not in ("T0", "T1", "I0", "I1"):
        raise ValueError("策略错误")
    for name, value in (("severity", severity), ("delta", delta), ("budget", budget), ("slack", slack)):
        _number(value, name)
    _number(speed, "speed", positive=True)
    if type(capacity) is not int or capacity < 1 or not rider_nodes:
        raise ValueError("容量或初始骑手错误")
    n = len(network.distances)
    for node in rider_nodes:
        network.validate_position(Position(node, node))
    seen = set()
    for item in orders:
        request = item.request
        if type(request.order_id) is not int or request.order_id < 0 or request.order_id in seen or request.kind not in ("B", "C"):
            raise ValueError("订单ID或类别错误")
        seen.add(request.order_id)
        for node in (request.merchant, request.customer):
            if type(node) is not int or not 0 <= node < n:
                raise ValueError("订单节点错误")
        for name, value in (("arrival", request.arrival), ("ready", request.ready),
                            ("pickup_u", item.pickup_u), ("delivery_u", item.delivery_u)):
            _number(value, name)
        if request.ready < request.arrival or max(item.pickup_u, item.delivery_u) > 1:
            raise ValueError("备餐或旅行抽样错误")
    if common_deadlines is not None:
        if set(common_deadlines) != seen:
            raise ValueError("共同承诺订单集合不一致")
        for deadline in common_deadlines.values():
            _number(deadline, "共同承诺")
    inputs = {o.request.order_id: o for o in orders}  # 实际实现层私有；不传给选择器。
    riders = [MovingRider(i, Position(node, node)) for i, node in enumerate(rider_nodes)]
    rows, known, events, legs, decisions = {}, {}, [], [], []
    event_sequence, stale_events = 0, 0
    expected_factor = 1 + severity * (0.55 + 0.45 / 2)
    times = tuple(tuple(km / speed * expected_factor for km in row) for row in network.distances)

    def push(at, rank, payload):
        nonlocal event_sequence
        heapq.heappush(events, (at, rank, event_sequence, payload))
        event_sequence += 1

    def actual_factor(oid, pickup):
        item = inputs[oid]
        return 1 + severity * (0.55 + 0.45 * (item.pickup_u if pickup else item.delivery_u))

    def snapshot(rider, now):
        point = position_at(rider.flight, now) if rider.flight and rider.flight.duration else rider.point
        start = tuple(km / speed * expected_factor for km in network.start_distances(point))
        return RouteState(rider.rider_id, start, rider.stops, tuple(sorted(rider.carried)),
                          1 if rider.wait_started is not None else 0)

    def launch(rider, now):
        if not rider.stops:
            return
        stop = rider.stops[0]
        item = known[stop.order_id]
        target = item.merchant if stop.pickup else item.customer
        pieces = network.path(rider.point, target)
        distance = sum(p[2] for p in pieces)
        duration = distance / speed * actual_factor(stop.order_id, stop.pickup)
        rider.flight = Flight(now, duration, pieces, stop)
        rider.version += 1
        push(now + duration, 0, ("travel", rider.rider_id, rider.version))

    def record_travel(rider, now, interrupted):
        flight = rider.flight
        elapsed = min(flight.duration, max(0.0, now - flight.started))
        km = flight.length * elapsed / flight.duration if flight.duration else 0.0
        start_point = flight.pieces[0][0] if flight.pieces else rider.point
        rider.point = position_at(flight, now) if flight.duration else rider.point
        rider.travel_km += km
        rider.travel_min += elapsed
        legs.append(dict(rider_id=rider.rider_id, order_id=flight.stop.order_id,
                         pickup=flight.stop.pickup, start=flight.started, end=now,
                         travel_min=elapsed, km=km, wait_min=0.0, interrupted=interrupted,
                         start_position=asdict(start_point), end_position=asdict(rider.point),
                         planned_pieces=[(asdict(p), target, length) for p, target, length in flight.pieces]))
        rider.flight = None

    def finish_stop(rider, now):
        stop = rider.stops[0]
        rider.stops = rider.stops[1:]
        if stop.pickup:
            if stop.order_id in rider.carried:
                raise AssertionError("重复取餐")
            rider.carried.add(stop.order_id)
            if len(rider.carried) > capacity:
                raise AssertionError("实际承载超限")
            rows[stop.order_id]["picked_at"] = now
        else:
            rider.carried.remove(stop.order_id)
            rows[stop.order_id]["delivered_at"] = now
            del known[stop.order_id]
        launch(rider, now)

    for item in sorted(orders, key=lambda o: (o.request.arrival, o.request.order_id)):
        push(item.request.arrival, 1, ("arrival", item.request.order_id))
    while events:
        now, _, _, payload = heapq.heappop(events)
        kind = payload[0]
        if kind == "arrival":
            request = inputs[payload[1]].request
            states = tuple(snapshot(r, now) for r in riders)
            decision = choose(states, known, request, times, now=now, capacity=capacity,
                              mode="tail" if policy[0] == "T" else "insert", priority=policy[1] == "1",
                              delta=delta, budget=budget)
            known[request.order_id] = request
            deadline = (dict(decision.normal.completed)[request.order_id] + slack if common_deadlines is None
                        else common_deadlines[request.order_id])
            rows[request.order_id] = dict(order_id=request.order_id, kind=request.kind, arrival=request.arrival,
                                          rider_id=decision.chosen.rider_id, common_deadline=deadline,
                                          picked_at=None, delivered_at=None, priority_accepted=decision.priority_accepted)
            if audit:
                decisions.append(dict(order_id=request.order_id, at=now, chosen_rider=decision.chosen.rider_id,
                                      normal_rider=decision.normal.rider_id, objective=decision.chosen.objective,
                                      normal_objective=decision.normal.objective, new_speedup=decision.new_speedup,
                                      old_B_delays=list(decision.old_B_delays), priority_accepted=decision.priority_accepted,
                                      candidate_count=decision.n_candidates, eligible_count=decision.n_priority_eligible,
                                      chosen_completed=list(decision.chosen.completed), normal_completed=list(decision.normal.completed),
                                      stops=[(s.order_id, s.pickup) for s in decision.chosen.stops]))
            rider = riders[decision.chosen.rider_id]
            old_head = rider.stops[0] if rider.stops else None
            if rider.flight and decision.chosen.stops[0] != old_head:
                record_travel(rider, now, True)
                rider.version += 1  # 原行程事件不可能结束新任务。
            rider.stops = decision.chosen.stops
            if rider.flight is None and rider.wait_started is None:
                launch(rider, now)
        else:
            _, rid, version = payload
            rider = riders[rid]
            if version != rider.version:
                stale_events += 1
                continue
            if kind == "travel":
                if rider.flight is None:
                    raise AssertionError("有效行程事件却没有行程")
                stop = rider.stops[0]
                record_travel(rider, now, False)
                request = known[stop.order_id]
                target = request.merchant if stop.pickup else request.customer
                rider.point = Position(target, target)
                if stop.pickup and request.ready > now:
                    rider.wait_started = now
                    rider.version += 1
                    push(request.ready, 0, ("ready", rid, rider.version))
                else:
                    finish_stop(rider, now)
            elif kind == "ready":
                if rider.wait_started is None or not rider.stops[0].pickup:
                    raise AssertionError("等餐事件状态错误")
                stop = rider.stops[0]
                waiting = now - rider.wait_started
                rider.wait_min += waiting
                legs.append(dict(rider_id=rid, order_id=stop.order_id, pickup=True,
                                 start=rider.wait_started, end=now, travel_min=0.0, km=0.0,
                                 wait_min=waiting, interrupted=False))
                rider.wait_started = None
                finish_stop(rider, now)
            else:
                raise AssertionError("未知事件")
    if known or any(r.stops or r.carried or r.flight or r.wait_started is not None for r in riders):
        raise AssertionError("队列未排空")
    for row in rows.values():
        if row["picked_at"] is None or row["delivered_at"] is None or row["picked_at"] < row["arrival"]:
            raise AssertionError("订单终态或取送顺序错误")
        if row["delivered_at"] < row["picked_at"]:
            raise AssertionError("送达早于取餐")
    return dict(policy=policy, orders=[rows[i] for i in sorted(rows)],
                riders=[dict(rider_id=r.rider_id, travel_km=r.travel_km,
                             travel_min=r.travel_min, wait_min=r.wait_min) for r in riders],
                legs=legs, decisions=decisions, stale_events=stale_events)
