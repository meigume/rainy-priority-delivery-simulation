"""R34动态层开发检查：在途／等餐／零事件／守恒，不是正式结果。"""
from dataclasses import replace
import math
import unittest

from r34_dynamic import Network, Position, Flight, InputOrder, position_at, run_world
from r34_insertion import Request, Stop
from r34_inputs import make_inputs, fingerprint


def line(points):
    return Network(tuple(tuple(abs(a - b) for b in points) for a in points),
                   tuple((i, i + 1, points[i + 1] - points[i]) for i in range(len(points) - 1)))


def order(oid, kind, merchant, customer, arrival=0, ready=None, u=0.5):
    return InputOrder(Request(oid, kind, merchant, customer, arrival, arrival if ready is None else ready), u, u)


def check_world(test, world, n_orders):
    test.assertEqual(len(world["orders"]), n_orders)
    test.assertTrue(all(o["delivered_at"] is not None for o in world["orders"]))
    for rider in world["riders"]:
        legs = [l for l in world["legs"] if l["rider_id"] == rider["rider_id"]]
        for key, legkey in (("travel_km", "km"), ("travel_min", "travel_min"), ("wait_min", "wait_min")):
            test.assertAlmostEqual(rider[key], sum(l[legkey] for l in legs), places=8)
        for left, right in zip(legs, legs[1:]):
            test.assertLessEqual(left["end"], right["start"] + 1e-8)
        for leg in legs:
            test.assertGreaterEqual(leg["end"], leg["start"])
            test.assertAlmostEqual(leg["end"] - leg["start"], leg["travel_min"] + leg["wait_min"], places=8)
    for row in world["orders"]:
        test.assertLessEqual(row["arrival"], row["picked_at"])
        test.assertLessEqual(row["picked_at"], row["delivered_at"])
    for decision in world["decisions"]:
        if decision["priority_accepted"]:
            test.assertGreaterEqual(decision["new_speedup"], 0)
        if world["policy"] == "I1":
            test.assertGreaterEqual(decision["objective"] + 1e-8, decision["normal_objective"])


class DynamicTests(unittest.TestCase):
    def test_single_order_prep_and_resource_hand_calculation(self):
        graph = line((0, 1, 3))
        world = run_world(graph, (order(0, "B", 1, 2, arrival=2, ready=5),), (0,),
                          policy="T0", speed=1)
        row = world["orders"][0]
        self.assertEqual((row["picked_at"], row["delivered_at"]), (5, 7))
        self.assertEqual(world["riders"][0], dict(rider_id=0, travel_km=3, travel_min=3, wait_min=2))
        check_world(self, world, 1)

    def test_interruption_records_progress_and_invalidates_event(self):
        graph = line((-1, 0, 3))
        orders = (order(0, "B", 1, 0), order(1, "C", 1, 2, arrival=0.2))
        world = run_world(graph, orders, (1,), policy="I1", speed=1, delta=1, budget=10)
        rows = {o["order_id"]: o for o in world["orders"]}
        self.assertAlmostEqual(rows[1]["delivered_at"], 3.4)
        self.assertAlmostEqual(rows[0]["delivered_at"], 7.4)
        interrupted = [l for l in world["legs"] if l["interrupted"]]
        self.assertEqual(len(interrupted), 1)
        self.assertAlmostEqual(interrupted[0]["km"], 0.2)
        self.assertGreater(world["stale_events"], 0)
        check_world(self, world, 2)

    def test_stale_travel_cannot_finish_new_wait(self):
        graph = line((-1, 0, 3))
        orders = (order(0, "B", 1, 0), order(1, "C", 1, 2, arrival=0.2, ready=1.5))
        world = run_world(graph, orders, (1,), policy="I1", speed=1, delta=0.1, budget=20)
        rows = {o["order_id"]: o for o in world["orders"]}
        self.assertEqual(rows[1]["picked_at"], 1.5)
        self.assertEqual(rows[1]["delivered_at"], 4.5)
        self.assertGreater(world["stale_events"], 0)
        check_world(self, world, 2)

    def test_locked_prep_is_not_abandoned(self):
        graph = line((0, 1, 3))
        orders = (order(0, "B", 0, 2, ready=4), order(1, "C", 0, 1, arrival=1))
        world = run_world(graph, orders, (0,), policy="I1", speed=1, delta=0.1, budget=10)
        rows = {o["order_id"]: o for o in world["orders"]}
        self.assertEqual(rows[0]["picked_at"], 4)
        self.assertGreaterEqual(rows[1]["picked_at"], 4)
        self.assertEqual(world["riders"][0]["wait_min"], 4)
        check_world(self, world, 2)

    def test_head_kept_does_not_redraw_or_restart_trip(self):
        graph = line((0, 1, 3))
        orders = (order(0, "B", 0, 2), order(1, "B", 0, 1, arrival=1),
                  order(2, "B", 0, 1, arrival=2))
        world = run_world(graph, orders, (0,), policy="T0", speed=1, severity=0.5)
        first = world["orders"][0]
        self.assertAlmostEqual(first["delivered_at"], 3 * (1 + 0.5 * (0.55 + 0.45 / 2)))
        self.assertFalse(any(l["interrupted"] for l in world["legs"]))
        check_world(self, world, 3)

    def test_zero_distance_and_same_time_event_order(self):
        graph = line((0, 1))
        orders = tuple(order(i, "C" if i % 2 else "B", 0, 0) for i in range(5))
        world = run_world(graph, tuple(reversed(orders)), (0,), policy="I1", speed=1)
        self.assertEqual([o["delivered_at"] for o in world["orders"]], [0] * 5)
        self.assertEqual(world["riders"][0]["travel_km"], 0)
        check_world(self, world, 5)

    def test_edge_position_both_directions(self):
        graph = line((0, 1, 2))
        point = Position(0, 1, 0.4)
        self.assertEqual(graph.start_distances(point), (0.4, 0.6, 1.6))
        for target, expected in ((0, 0.4), (2, 1.6)):
            pieces = graph.path(point, target)
            flight = Flight(0, expected, pieces, Stop(0, False))
            self.assertAlmostEqual(flight.length, expected)
            at = position_at(flight, 0.1)
            self.assertAlmostEqual(at.offset, 0.3 if target == 0 else 0.5)
            self.assertEqual(position_at(flight, expected), Position(target, target))
        graph.validate_position(point)
        with self.assertRaises(ValueError):
            graph.validate_position(Position(0, 2, 0.1))

    def test_actual_future_u_not_seen_by_decision(self):
        graph = line((-1, 0, 3))
        first = order(0, "B", 1, 0)
        new = order(1, "C", 1, 2, arrival=0.2, u=0)
        left = run_world(graph, (first, new), (1,), policy="I1", speed=1, severity=0.7, budget=20)
        right = run_world(graph, (first, replace(new, pickup_u=1, delivery_u=1)), (1,),
                          policy="I1", speed=1, severity=0.7, budget=20)
        self.assertEqual(left["decisions"], right["decisions"])
        self.assertNotEqual(left["orders"][1]["delivered_at"], right["orders"][1]["delivered_at"])

    def test_tail_zero_rain_predictions_are_realized(self):
        graph = line((0, 1, 2, 4))
        orders = (order(0, "B", 1, 3, ready=3), order(1, "C", 2, 0, arrival=1, ready=4),
                  order(2, "B", 0, 3, arrival=4), order(3, "C", 3, 1, arrival=4))
        world = run_world(graph, orders, (0, 3), policy="T0", speed=1)
        for row, decision in zip(world["orders"], world["decisions"]):
            self.assertEqual(row["delivered_at"], dict(decision["chosen_completed"])[row["order_id"]])
        check_world(self, world, 4)

    def test_common_deadlines_and_no_mutation(self):
        graph = line((0, 1, 2))
        orders = (order(0, "B", 0, 1), order(1, "C", 0, 2, arrival=0.1))
        before = repr((graph, orders))
        reference = run_world(graph, orders, (0,), policy="T0")
        deadlines = {o["order_id"]: o["common_deadline"] for o in reference["orders"]}
        worlds = [run_world(graph, orders, (0,), policy=p, common_deadlines=deadlines) for p in ("T0", "T1", "I0", "I1")]
        for world in worlds:
            self.assertEqual({o["order_id"]: o["common_deadline"] for o in world["orders"]}, deadlines)
            check_world(self, world, 2)
        self.assertEqual(before, repr((graph, orders)))
        self.assertEqual(worlds[0], run_world(graph, orders, (0,), policy="T0", common_deadlines=deadlines))

    def test_no_C_and_zero_old_cases_policy_degeneracy(self):
        graph = line((0, 1))
        orders = (order(0, "B", 0, 1), order(1, "B", 1, 0, arrival=0.2))
        for base, treatment in (("T0", "T1"), ("I0", "I1")):
            left = run_world(graph, orders, (0,), policy=base)
            right = run_world(graph, orders, (0,), policy=treatment)
            self.assertEqual(left["orders"], right["orders"])
            self.assertEqual(left["riders"], right["riders"])
        check_world(self, run_world(graph, (), (0,), policy="I1"), 0)

    def test_frozen_generators_and_small_paired_worlds(self):
        fingerprints = set()
        worlds = 0
        for topo in ("rgg", "grid", "radial"):
            for graph_seed in (2026100401, 2026100402):
                network, orders, nodes, manifest = make_inputs(seed=20261004, graph_seed=graph_seed,
                                                               topology=topo, peak=True, horizon=25, n_riders=2)
                fingerprints.add(fingerprint(manifest))
                reference = run_world(network, orders, nodes, policy="T0", severity=0.35)
                deadlines = {o["order_id"]: o["common_deadline"] for o in reference["orders"]}
                for policy in ("T0", "T1", "I0", "I1"):
                    result = run_world(network, orders, nodes, policy=policy, severity=0.35,
                                       common_deadlines=deadlines)
                    check_world(self, result, len(orders))
                    worlds += 1
                replay = make_inputs(seed=20261004, graph_seed=graph_seed, topology=topo,
                                     peak=True, horizon=25, n_riders=2)
                self.assertEqual(manifest, replay[3])
        self.assertEqual(len(fingerprints), 6)
        self.assertEqual(worlds, 24)

    def test_own_task_direct_time_is_reference_not_universal_bound(self):
        from r34_benchmark import add_metrics, CONFIG
        graph = line((0, 1, 2, 3))
        orders = (order(0, "B", 0, 3, u=1), order(1, "C", 0, 2, arrival=0.1, u=0))
        config = dict(CONFIG, speed=1)
        world = run_world(graph, orders, (0,), policy="I0", severity=1, **config)
        self.assertAlmostEqual(world["orders"][0]["delivered_at"], 5.2775)
        add_metrics(world, graph, orders, 10, 1, config)
        self.assertEqual(world["metrics"]["n_negative_direct_excess"], 1)
        check_world(self, world, 2)

    def test_review_detects_input_log_and_objective_corruption(self):
        import copy
        from r34_benchmark import run_cell, CONFIG
        from r34_review import review_cell
        cell = run_cell(seed=20261004, graph_seed=2026100401, topology="radial", severity=0.35, horizon=25, n_riders=2)
        review_cell(cell, CONFIG)
        for change in ("inputs", "leg", "objective", "deadline"):
            broken = copy.deepcopy(cell)
            if change == "inputs":
                broken["inputs"]["horizon"] += 1
            elif change == "leg":
                broken["worlds"]["T0"]["legs"][0]["km"] += 0.1
            elif change == "objective":
                broken["worlds"]["T0"]["decisions"][0]["normal_objective"] += 1
            else:
                broken["worlds"]["I0"]["orders"][0]["common_deadline"] += 1
            with self.subTest(change=change), self.assertRaises(AssertionError):
                review_cell(broken, CONFIG)

    def test_invalid_inputs_fail(self):
        graph = line((0, 1))
        item = order(0, "B", 0, 1)
        for kwargs in ({"policy": "other"}, {"capacity": True}, {"capacity": 0},
                       {"severity": float("nan")}, {"speed": 0}, {"rider_nodes": ()},
                       {"common_deadlines": {}}, {"orders": (item, item)},
                       {"orders": (replace(item, pickup_u=2),)}):
            args = dict(network=graph, orders=(item,), rider_nodes=(0,), policy="T0")
            args.update(kwargs)
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                run_world(**args)
        with self.assertRaises(ValueError):
            Network(((0, 2), (2, 0)), ((0, 1, 1),))
        with self.assertRaises(ValueError):
            Network(((0, math.inf), (math.inf, 0)), ())


if __name__ == "__main__":
    unittest.main()
