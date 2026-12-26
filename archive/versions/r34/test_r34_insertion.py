"""R34手算、独立排列oracle与输入边界测试；不运行动态仿真。"""
import itertools
import unittest
from dataclasses import replace

from r34_insertion import Request, Stop, RouteState, evaluate, enumerate_candidates, choose


def matrix(points):
    return tuple(tuple(abs(a - b) for b in points) for a in points)


def request(oid, kind, merchant, customer, ready=0):
    return Request(oid, kind, merchant, customer, 0, ready)


def oracle_route(route, stops, requests, times, now, capacity):
    """独立求值，不调用内核：事件标记按取/送更改装载并累计时间。"""
    held = set(route.carried)
    at, previous = now, None
    completed, travel, waiting = {}, 0, 0
    for stop in stops:
        item = requests[stop.order_id]
        node = item.merchant if stop.pickup else item.customer
        length = times[previous][node] if previous is not None else route.start_times[node]
        travel += length
        at += length
        previous = node
        if stop.pickup:
            assert stop.order_id not in held
            held.add(stop.order_id)
            if len(held) > capacity:
                return None
            delay = max(0, item.ready - at)
            at += delay
            waiting += delay
        else:
            assert stop.order_id in held and stop.order_id not in completed
            held.remove(stop.order_id)
            completed[stop.order_id] = at
    assert not held
    return completed, travel, waiting


def oracle_candidates(routes, requests, new, times, now, capacity):
    """枚举完整排列再筛旧序、取送先后与锁定前缀，与插入位置循环独立。"""
    all_requests = requests | {new.order_id: new}
    old_completed = {}
    base_resources = {}
    for route in routes:
        completed, travel, waiting = oracle_route(route, route.stops, requests, times, now, capacity)
        old_completed.update(completed)
        base_resources[route.rider_id] = travel, waiting
    found = {}
    pick, drop = Stop(new.order_id, True), Stop(new.order_id, False)
    for route in routes:
        for sequence in itertools.permutations(route.stops + (pick, drop)):
            if sequence.index(pick) >= sequence.index(drop):
                continue
            if tuple(s for s in sequence if s.order_id != new.order_id) != route.stops:
                continue
            if sequence[:route.locked_prefix] != route.stops[:route.locked_prefix]:
                continue
            outcome = oracle_route(route, sequence, all_requests, times, now, capacity)
            if outcome is None:
                continue
            completed, travel, waiting = outcome
            full = old_completed | completed
            key = route.rider_id, sequence.index(pick), sequence.index(drop)
            bt, bw = base_resources[route.rider_id]
            found[key] = (sequence, tuple(sorted(full.items())), sum(full.values()), travel - bt, waiting - bw)
    return found


class InsertionTests(unittest.TestCase):
    def test_three_hand_calculated_cases(self):
        for old_position, endpoint, expected in ((10, 1, -20), (1, 2, 0), (1, 3, 2)):
            times = matrix((0, old_position, endpoint))
            old, new = request(0, "B", 0, 1), request(1, "C", 0, 2)
            state = RouteState(0, times[0], (Stop(0, False),), (0,))
            candidates = enumerate_candidates((state,), {0: old}, new, times, now=0, capacity=2)
            tail = next(c for c in candidates if (c.pickup_index, c.delivery_index) == (1, 2))
            front = next(c for c in candidates if (c.pickup_index, c.delivery_index) == (0, 1))
            self.assertEqual(front.objective - tail.objective, expected)

    def test_all_downstream_orders_in_cost(self):
        times = matrix((0, 1, 2, 3))
        requests = {0: request(0, "B", 0, 1), 1: request(1, "B", 0, 2)}
        new = request(2, "C", 0, 3)
        state = RouteState(0, times[0], (Stop(0, False), Stop(1, False)), (0, 1))
        candidates = enumerate_candidates((state,), requests, new, times, now=0, capacity=3)
        tail = next(c for c in candidates if c.pickup_index == 2 and c.delivery_index == 3)
        front = next(c for c in candidates if c.pickup_index == 0 and c.delivery_index == 1)
        self.assertEqual(dict(front.completed), {0: 5, 1: 6, 2: 3})
        self.assertEqual(front.objective - tail.objective, 4)

    def test_capacity_is_onboard_not_queue_length(self):
        times = matrix((0, 1, 2))
        old = request(0, "B", 0, 1)
        new = request(1, "C", 0, 2)
        state = RouteState(0, times[0], (Stop(0, False),), (0,))
        candidates = enumerate_candidates((state,), {0: old}, new, times, now=0, capacity=1)
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0].pickup_index, 1)
        # 三个排队订单可依次取送，capacity=1不应把队列长度当承载。
        requests = {i: request(i, "B", 0, 1) for i in range(3)}
        stops = tuple(Stop(i, p) for i in range(3) for p in (True, False))
        state = RouteState(0, times[0], stops)
        self.assertTrue(enumerate_candidates((state,), requests, request(3, "C", 0, 2), times, now=0, capacity=1))

    def test_prep_wait_and_locked_pickup(self):
        times = matrix((0, 1, 2))
        old, new = request(0, "B", 0, 2, ready=5), request(1, "C", 0, 1)
        state = RouteState(0, times[0], (Stop(0, True), Stop(0, False)), locked_prefix=1)
        forecast = evaluate(state, state.stops, {0: old}, times, 2, 2)
        self.assertEqual(dict(forecast.completed)[0], 7)
        self.assertEqual(forecast.waiting, 3)
        candidates = enumerate_candidates((state,), {0: old}, new, times, now=2, capacity=2)
        self.assertTrue(all(c.stops[0] == Stop(0, True) and c.pickup_index >= 1 for c in candidates))

    def test_virtual_start_keeps_edge_progress(self):
        times = matrix((0, 1, 2))
        state = RouteState(0, (0.25, 0.75, 1.75))
        decision = choose((state,), {}, request(0, "C", 1, 2), times, now=5, capacity=1)
        self.assertEqual(dict(decision.chosen.completed)[0], 6.75)
        self.assertEqual(decision.chosen.travel_delta, 1.75)

    def test_priority_cost_and_fallback(self):
        times = matrix((-1, 0, 3))
        state = RouteState(0, times[1], (Stop(0, False),), (0,))
        old, new = request(0, "B", 1, 0), request(1, "C", 1, 2)
        accepted = choose((state,), {0: old}, new, times, now=0, capacity=2,
                          priority=True, delta=1, budget=6)
        self.assertTrue(accepted.priority_accepted)
        self.assertEqual(accepted.normal.objective, 6)
        self.assertEqual(accepted.chosen.objective, 10)
        self.assertEqual(accepted.new_speedup, 2)
        self.assertEqual(accepted.old_B_delays, ((0, 6),))
        fallback = choose((state,), {0: old}, new, times, now=0, capacity=2,
                          priority=True, delta=1, budget=5)
        self.assertFalse(fallback.priority_accepted)
        self.assertEqual(fallback.chosen, fallback.normal)

    def test_no_special_treatment_for_B(self):
        times = matrix((-1, 0, 3))
        state = RouteState(0, times[1], (Stop(0, False),), (0,))
        decision = choose((state,), {0: request(0, "B", 1, 0)}, request(1, "B", 1, 2),
                          times, now=0, capacity=2, priority=True)
        self.assertFalse(decision.priority_accepted)
        self.assertEqual(decision.chosen, decision.normal)

    def test_empty_and_tie_are_deterministic(self):
        times = matrix((0, 1))
        routes = (RouteState(9, times[0]), RouteState(2, times[0]))
        decision = choose(routes, {}, request(0, "C", 0, 1), times, now=0, capacity=1)
        self.assertEqual(decision.chosen.rider_id, 2)
        self.assertEqual(decision.n_candidates, 2)
        self.assertEqual(decision.chosen, choose(tuple(reversed(routes)), {}, request(0, "C", 0, 1), times,
                                               now=0, capacity=1).chosen)

    def test_full_permutation_oracle(self):
        # 81个坐标组合×2容量，旧链有完整取送，独立枚举6!排列再筛选。
        count = 0
        for positions in itertools.product(range(3), repeat=4):
            times = matrix((0,) + positions)
            requests = {0: request(0, "B", 1, 2, ready=2), 1: request(1, "C", 3, 4, ready=1)}
            new = request(2, "C", 0, 4, ready=3)
            state = RouteState(4, times[0], (Stop(0, True), Stop(1, True), Stop(0, False), Stop(1, False)))
            for capacity in (2, 3):
                actual = enumerate_candidates((state,), requests, new, times, now=0, capacity=capacity)
                expected = oracle_candidates((state,), requests, new, times, 0, capacity)
                self.assertEqual({(c.rider_id, c.pickup_index, c.delivery_index):
                                  (c.stops, c.completed, c.objective, c.travel_delta, c.wait_delta)
                                  for c in actual}, expected)
                count += 1
        self.assertEqual(count, 162)

    def test_multirider_decisions_and_externalities_oracle(self):
        times = matrix((-1, 0, 2))
        count = 0
        for start0, start1, old0, old1, merchant, customer in itertools.product(range(3), repeat=6):
            requests = {0: request(0, "B", start0, old0), 1: request(1, "B", start1, old1)}
            new = request(2, "C", merchant, customer)
            routes = (RouteState(0, times[start0], (Stop(0, False),), (0,)),
                      RouteState(1, times[start1], (Stop(1, False),), (1,)))
            expected = oracle_candidates(routes, requests, new, times, 0, 2)
            for mode in ("tail", "insert"):
                pool = {k: v for k, v in expected.items() if mode == "insert" or k[1:] == (1, 2)}
                key = min(pool, key=lambda k: (pool[k][2],) + k)
                reference = dict(pool[key][1])
                eligible = {k: v for k, v in expected.items()
                            if reference[2] - dict(v[1])[2] >= 1
                            and all(dict(v[1])[i] - reference[i] <= 2 for i in requests)}
                winner = min(eligible, key=lambda k: (eligible[k][2],) + k) if eligible else key
                decision = choose(routes, requests, new, times, now=0, capacity=2,
                                  mode=mode, priority=True, delta=1, budget=2)
                self.assertEqual(decision.normal.completed, pool[key][1])
                self.assertEqual(decision.chosen.completed, expected[winner][1])
                self.assertEqual(decision.priority_accepted, bool(eligible))
                self.assertEqual(decision.old_B_delays,
                                 tuple((i, dict(expected[winner][1])[i] - reference[i]) for i in requests))
                if mode == "insert":
                    self.assertLessEqual(decision.normal.objective, decision.chosen.objective)
                count += 1
        self.assertEqual(count, 1458)

    def test_directed_travel_and_inputs_unchanged(self):
        # 顺时针有向环的最短时间；不能偷偷把d(u,v)当成d(v,u)。
        times = tuple(tuple((j - i) % 4 for j in range(4)) for i in range(4))
        requests = {0: request(0, "B", 0, 2, ready=3)}
        new = request(1, "C", 1, 3, ready=4)
        state = RouteState(0, times[0], (Stop(0, True), Stop(0, False)))
        before = (dict(requests), state, times, new)
        actual = enumerate_candidates((state,), requests, new, times, now=0, capacity=2)
        expected = oracle_candidates((state,), requests, new, times, 0, 2)
        self.assertEqual({(c.rider_id, c.pickup_index, c.delivery_index):
                          (c.stops, c.completed, c.objective, c.travel_delta, c.wait_delta)
                          for c in actual}, expected)
        choose((state,), requests, new, times, now=0, capacity=2, priority=True)
        self.assertEqual(before, (requests, state, times, new))

    def test_bad_inputs_fail_before_candidate_filter(self):
        times = matrix((0, 1))
        new = request(1, "C", 0, 1)
        state = RouteState(0, times[0])
        for kwargs in ({"capacity": 0}, {"capacity": True}, {"now": float("nan")},
                       {"times": ((0, -1), (1, 0))}, {"times": ((0, 1),)},
                       {"new": replace(new, arrival=1, ready=1)}, {"delta": float("inf")},
                       {"budget": -1}, {"mode": "other"}, {"priority": 1},
                       {"routes": (replace(state, locked_prefix=1),)},
                       {"routes": (replace(state, start_times=(0, float("nan"))),)},
                       {"new": replace(new, merchant=True)}, {"new": replace(new, kind="X")}):
            args = dict(routes=(state,), requests={}, new=new, times=times, now=0, capacity=2)
            args.update(kwargs)
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                choose(**args)

    def test_broken_route_state_is_not_silently_filtered(self):
        times = matrix((0, 1))
        old, new = request(0, "B", 0, 1), request(1, "C", 0, 1)
        invalid = (RouteState(0, times[0], (Stop(0, False),)),
                   RouteState(0, times[0], (Stop(0, True), Stop(0, False)), (0,)),
                   RouteState(0, times[0], (), (0,)),
                   RouteState(0, times[0], (Stop(0, False),), (0, 0)))
        for state in invalid:
            with self.assertRaises(ValueError):
                enumerate_candidates((state,), {0: old}, new, times, now=0, capacity=2)
        state = RouteState(0, times[0], (Stop(0, False),), (0,))
        with self.assertRaises(ValueError):
            enumerate_candidates((state, replace(state, rider_id=1)), {0: old}, new, times, now=0, capacity=2)
        with self.assertRaises(ValueError):
            enumerate_candidates((RouteState(0, times[0]),), {0: old}, new, times, now=0, capacity=2)


if __name__ == "__main__":
    unittest.main()
