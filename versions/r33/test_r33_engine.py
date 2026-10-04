"""R33 路径单位、资源守恒、共同需求与排空验证。"""

import copy
import unittest

import r33_engine as e
from r33_benchmark import paired_comparison, run_cell


class EngineChecks(unittest.TestCase):
    def setUp(self):
        e._G = e._build_network([e.Point(i, 0) for i in range(4)],
                               [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0)])

    def order(self, oid, kind, merchant, customer, arrival=0):
        o = e.Order(oid, kind, arrival, e._G.nodes[merchant], e._G.nodes[customer],
                    0.0, 0.0, 0.0)
        o.merchant_node, o.customer_node = merchant, customer
        o.t_ready = arrival
        return o

    def test_tail_pickup_matches_real_route(self):
        orders = [self.order(0, "B", 0, 1), self.order(1, "B", 2, 3, .1)]
        ri = e.Rider(0, e._G.nodes[0], pos_node=0)
        out, riders = e.run_world(orders, [ri], e.Scenario("dry", 0, False), 1,
                                 insertion=False, slack=10, delta=1, alpha=.1,
                                 m=10, detour_cap=20, prep_max=0)
        # 0→1→2→3 是3公里，不能把链尾取餐写成0→2而误计4公里。
        self.assertAlmostEqual(riders[0].km_total, 3)
        self.assertAlmostEqual(out[1].delivered_at, 7.5)
        self.assertAlmostEqual(out[1].eta0, 7.5)

    def test_interruption_records_partial_and_target_distance(self):
        b = self.order(0, "B", 0, 3)
        c = self.order(1, "C", 1, 2, 2.5)
        b.eta = b.reference_eta = 7.5
        b_leg = e.Leg("deliver", b, b.customer, 7.5, 3, end_node=3)
        rider = e.Rider(0, b.merchant, pos_node=0, cur_u=0, cur_v=3,
                        legs=[b_leg], seg_start_time=0, seg_start_pos=b.merchant,
                        seg_duration=7.5)
        scenario = e.Scenario("dry", 0, False)
        # 骑手走了1公里，而非2.5公里；去商家1应只需0公里。
        pred = e._evaluate_insert(1, c, rider, [rider], 2.5, scenario,
                                  10, 0, 1, 10, 1.0, "dynamic")
        self.assertAlmostEqual(pred[3], 1.0)
        self.assertAlmostEqual(pred[5], 0.0)
        self.assertAlmostEqual(e._downstream_to_b(rider, 0, 2, 1), 2.5)
        e._insert_order(c, rider, 2.5, scenario, pred[3], pred[4], pred[5])
        self.assertAlmostEqual(rider.km_total, 1.0)
        self.assertAlmostEqual(rider.min_busy, 2.5)
        self.assertAlmostEqual(sum(l.km for l in rider.legs) + rider.km_total, 3.0)
        self.assertEqual(b.legs[0]["kind"], "interrupted")

    def test_estimate_includes_preparation(self):
        o = self.order(0, "B", 0, 1)
        o.t_ready = 10
        r = e.Rider(0, o.merchant, pos_node=0)
        self.assertAlmostEqual(e._est_delivery(r, o, 0, 1), 12.5)

    def test_platform_gate_deducts_rider_share(self):
        template = [self.order(0, "B", 0, 3), self.order(1, "C", 1, 2, 2.5)]
        ri = [e.Rider(0, e._G.nodes[0], pos_node=0)]
        kw = dict(insertion=True, slack=10, delta=1, alpha=.1, m=10,
                  detour_cap=20, prep_max=0, nc_max=1, priority_fee=5,
                  split_rate=.5, opp_cost=0, b_comp_mode="dynamic")
        ungated, _ = e.run_world(copy.deepcopy(template), ri, e.Scenario("dry", 0, False),
                                 1, margin_gate=False, **kw)
        gated, _ = e.run_world(copy.deepcopy(template), ri, e.Scenario("dry", 0, False),
                               1, margin_gate=True, **kw)
        # 手算：5元收费−2.5元分成−1公里×3元补贴=−0.5，门槛应拒绝。
        self.assertTrue(ungated[1].inserted)
        self.assertFalse(gated[1].inserted)
        self.assertEqual(gated[1].reject_reason, "margin_refused")
        self.assertIsNotNone(gated[1].delivered_at)  # 回退普通配送，不是订单失败

    def test_seed_and_weather_pairing(self):
        dry = run_cell(20261004, "radial", True, 0)
        rainy = run_cell(20261004, "radial", True, .7)
        other = run_cell(20261005, "radial", True, 0)
        self.assertEqual(dry["input_fingerprint"], rainy["input_fingerprint"])
        self.assertNotEqual(dry["input_fingerprint"], other["input_fingerprint"])
        for cell in (dry, rainy, other):
            ordinary = cell["worlds"]["ordinary"]
            for world in cell["worlds"].values():
                self.assertEqual(world["input_fingerprint"], ordinary["input_fingerprint"])
                for b, t in zip(ordinary["orders"], world["orders"]):
                    self.assertEqual(b["common_deadline"], t["common_deadline"])
                counts = world["metrics"]["cohorts"]["ALL"]
                self.assertEqual(counts["n_arrived"], counts["n_delivered"]
                                 + counts["n_cancelled"] + counts["n_unfinished"])
                self.assertEqual(counts["n_unfinished"], 0)
                self.assertTrue(all(o["delivered_at"] is None or
                                    o["delivered_at"] >= o["arrival"] + o["direct_service_min"] - 1e-8
                                    for o in world["orders"]))

    def test_no_C_means_policy_equivalence(self):
        template = [self.order(0, "B", 0, 3), self.order(1, "B", 1, 2, 1)]
        ri = [e.Rider(0, e._G.nodes[0], pos_node=0)]
        kw = dict(slack=10, delta=1, alpha=.1, m=10, detour_cap=20, prep_max=0)
        base, _ = e.run_world(copy.deepcopy(template), ri, e.Scenario("dry", 0, False),
                              1, insertion=False, **kw)
        treat, _ = e.run_world(copy.deepcopy(template), ri, e.Scenario("dry", 0, False),
                               1, insertion=True, wait_timeout=6, patience=4, **kw)
        self.assertEqual([o.delivered_at for o in base], [o.delivered_at for o in treat])

    def test_failed_penalty_flip(self):
        base = {"orders": [dict(order_id=0, kind="C", arrival=0, delivered_at=100)]}
        treat = {"orders": [dict(order_id=0, kind="C", arrival=0, delivered_at=None)]}
        # 使用真实导出对象以保留资源/账本字段，再替换订单做手算。
        cell = run_cell(20261004, "radial", False, 0)
        base["metrics"] = cell["worlds"]["ordinary"]["metrics"]
        treat["metrics"] = base["metrics"]
        result = paired_comparison(base, treat)["cohorts"]["C"]
        self.assertEqual(result["failure_penalty_break_even_min"], 100)
        self.assertEqual(result["failure_adjusted_loss_delta_by_penalty"]["60.0"], -40)
        self.assertEqual(result["failure_adjusted_loss_delta_by_penalty"]["120.0"], 20)


if __name__ == "__main__":
    unittest.main()
