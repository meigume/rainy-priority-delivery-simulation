"""核验 R33 计数、退款/分成/补偿恒等式以及失败订单的口径。"""

import copy
import unittest

from r33_accounting import evaluate_world


PARAMS = dict(horizon=120., fee=10., split_rate=.4, distance_rate=2.,
              time_rate=.1, compensation_rate=10., slack=5.)


def order(identifier, kind, delivered, *, cancelled=False, inserted=False,
          gross_km=0., deadline=25., direct=15.):
    return dict(order_id=identifier, kind=kind, arrival=0., delivered_at=delivered,
                cancelled=cancelled, inserted=inserted, common_deadline=deadline,
                direct_service_min=direct, wait_min=0., insert_gross_km=gross_km,
                insert_gross_min=3. * gross_km)


class AccountingChecks(unittest.TestCase):
    def setUp(self):
        self.rows = [order("b1", "B", 30.),
                     order("c1", "C", 20., inserted=True, gross_km=2.),
                     order("c2", "C", None, cancelled=True, inserted=True, gross_km=1.),
                     order("c3", "C", None), order("c4", "C", 40.)]
        self.riders = [dict(rider_id="r1", travel_km=10., travel_min=30., wait_min=10.)]

    def test_hand_accounted_cash_resources_and_counts(self):
        result = evaluate_world(self.rows, self.riders, **PARAMS)
        all_orders = result["cohorts"]["ALL"]
        self.assertEqual([all_orders[key] for key in
                          ("n_arrived", "n_delivered", "n_cancelled", "n_unfinished")],
                         [5, 3, 1, 1])
        self.assertEqual(all_orders["completion_rate"], .6)
        self.assertEqual(all_orders["n_delivered_late"], 2)
        self.assertEqual(all_orders["common_deadline_violation_rate"], .8)
        self.assertEqual(all_orders["delivered_mean"], 30.)
        self.assertEqual(all_orders["delivered_p95"], 39.)
        self.assertAlmostEqual(all_orders["delivered_p99"], 39.8)
        self.assertEqual(all_orders["excess_mean"], 15.)
        self.assertEqual(all_orders["failure_adjusted_loss_mean_by_penalty"],
                         {"30": 30., "60": 42., "120": 66.})
        self.assertEqual(all_orders["failure_adjusted_excess_mean_by_penalty"]["60"], 33.)
        cash = result["cash"]
        self.assertEqual(cash["n_chargeable_C"], 1)
        self.assertEqual(cash["gross_fee_collected"], 40.)
        self.assertEqual(cash["refunded_fee"], 30.)
        self.assertEqual(cash["net_fee_revenue"], 10.)
        self.assertEqual(cash["rider_share"], 4.)
        self.assertEqual(cash["insertion_allowance"], 6.)
        self.assertEqual(cash["compensation"], 10.)
        self.assertEqual(cash["platform_partial_balance"], -10.)
        self.assertEqual(cash["rider_topup"], 10.)
        self.assertEqual(cash["gross_fee_collected"], cash["refunded_fee"] + cash["net_fee_revenue"])
        self.assertEqual(cash["net_fee_revenue"], cash["platform_partial_balance"]
                         + cash["rider_topup"] + cash["compensation"])
        self.assertEqual(result["resources"]["active_min"], 40.)
        self.assertEqual(result["resources"]["completed_orders_per_km"], .3)
        self.assertEqual(result["resources"]["completed_per_active_hour"], 4.5)
        self.assertEqual(result["cost_proxy"]["operating_cost_proxy"], 24.)

    def test_cancellation_does_not_hide_cost_in_failure_adjusted_metric(self):
        original = [order("b1", "B", 10.), order("c1", "C", 50.)]
        cancelled = [order("b1", "B", 10.), order("c1", "C", None, cancelled=True)]
        base = evaluate_world(original, [], **PARAMS)["cohorts"]["ALL"]
        treatment = evaluate_world(cancelled, [], **PARAMS)["cohorts"]["ALL"]
        # 只观察完成订单的均值会从 30 降到 10；用 60 分钟失败替代值则从 30 升到 35。
        self.assertLess(treatment["delivered_mean"], base["delivered_mean"])
        self.assertGreater(treatment["failure_adjusted_loss_mean_by_penalty"]["60"],
                           base["failure_adjusted_loss_mean_by_penalty"]["60"])

    def test_empty_cohort_and_zero_resource_denominators(self):
        result = evaluate_world([], [], **PARAMS)
        for cohort in result["cohorts"].values():
            self.assertEqual(cohort["n_arrived"], 0)
            for key in ("completion_rate", "delivered_mean", "delivered_p95", "delivered_p99",
                        "common_deadline_violation_rate", "excess_mean"):
                self.assertIsNone(cohort[key])
            self.assertTrue(all(value is None for value in
                                cohort["failure_adjusted_loss_mean_by_penalty"].values()))
        self.assertIsNone(result["resources"]["completed_orders_per_km"])
        self.assertIsNone(result["resources"]["completed_per_active_hour"])
        self.assertEqual(result["cash"]["net_fee_revenue"], 0.)

    def test_inputs_preserved_and_no_failed_request_fee(self):
        before = copy.deepcopy(self.rows)
        evaluate_world(self.rows, self.riders, **PARAMS)
        self.assertEqual(self.rows, before)
        failed = evaluate_world([order("c", "C", None, cancelled=True)], [], **PARAMS)
        self.assertEqual(failed["cash"]["refunded_fee"], 10.)
        self.assertEqual(failed["cash"]["net_fee_revenue"], 0.)

    def test_drain_tail_delivery_is_included(self):
        rows = [order("b1", "B", 10.), order("c1", "C", 150.)]
        result = evaluate_world(rows, [], **PARAMS)["cohorts"]["ALL"]
        self.assertEqual(result["n_delivered"], 2)
        self.assertEqual(result["n_delivered_by_horizon"], 1)
        self.assertEqual(result["n_unfinished"], 0)
        self.assertEqual(result["delivered_mean"], 80.)

    def test_invalid_parameters(self):
        invalid = [("fee", -1.), ("fee", float("nan")), ("time_rate", float("inf")),
                   ("split_rate", 1.1), ("horizon", 0.), ("slack", 0.),
                   ("distance_rate", -1.), ("compensation_rate", -1.), ("fee", True),
                   ("penalties", (-1.,))]
        for key, value in invalid:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                evaluate_world([], [], **dict(PARAMS, **{key: value}))

    def test_invalid_orders_and_riders(self):
        bad_lists = [self.rows + [self.rows[0]],
                     [dict(self.rows[0], cancelled=True)],
                     [dict(self.rows[0], arrival=121.)],
                     [dict(self.rows[0], arrival=120.)],
                     [dict(self.rows[0], arrival=40.)],
                     [dict(self.rows[0], kind="A")],
                     [dict(self.rows[0], insert_gross_km=-1.)],
                     [dict(self.rows[0], cancelled=1)], [{}]]
        for rows in bad_lists:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                evaluate_world(rows, [], **PARAMS)
        with self.assertRaises(ValueError):
            evaluate_world([], self.riders + self.riders, **PARAMS)
        with self.assertRaises(ValueError):
            evaluate_world([], [dict(self.riders[0], wait_min=float("nan"))], **PARAMS)


if __name__ == "__main__":
    unittest.main()
