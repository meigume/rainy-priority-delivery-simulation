import unittest
from statistics import fmean

from sim.model import CONFIG, POLICIES, make_orders, run
from sim.run import RAIN, batch, measure


class DedicatedDelivery(unittest.TestCase):
    def test_inputs_and_replay(self):
        cfg = dict(CONFIG, **RAIN)
        original = make_orders(cfg, 11, 0.845)
        tail = make_orders(dict(cfg, prep_sigma=0.8), 11, 0.845)
        self.assertEqual([(o.t_arrive, o.shop, o.home, o.applicant) for o in original],
                         [(o.t_arrive, o.shop, o.home, o.applicant) for o in tail])
        self.assertNotEqual(original[0].prep, tail[0].prep)
        key = ("low", 24, "system", 11)
        self.assertEqual(batch(key), batch(key))

    def test_exclusive_lock(self):
        # 一名骑手的高负荷实验。锁定期间连第二份专送也不能成交。
        cfg = dict(CONFIG, n_riders=1, horizon=50, base_rate=1)
        orders, riders = run("exclusive", cfg, 11)
        self.assertGreater(sum(o.sold for o in orders), 1)
        for i, order in enumerate(orders):
            if order.sold:
                self.assertGreaterEqual(order.delivered, max(o.delivered for o in orders[:i]) if i else 0)
                for later in orders[i+1:]:
                    self.assertGreater(later.promise, order.delivered)
        self.assertEqual(riders[0].exclusive_oid, -1)
        self.assertTrue(all(o.applicant == o.sold for o in orders))

    def test_gates(self):
        cfg = dict(CONFIG, **RAIN, gate=1, ready_tol=0, sys_tol=0)
        counts = [sum(o.sold for o in run(p, cfg, 11)[0]) for p in POLICIES]
        self.assertEqual(counts[0], 0)
        self.assertGreater(counts[1], 0)
        for count in counts[3:]:
            self.assertLess(count, counts[2])

    def test_cancel_and_accounting(self):
        cfg = dict(CONFIG, **RAIN, n_riders=14, patience=20, prep_sigma=0.8)
        base = run("normal", cfg, 13)
        test = run("exclusive", cfg, 13)
        row = measure(base, test, cfg)
        self.assertGreater(row["cancel"], 0)
        self.assertGreater(row["wait"], -sum(r.wait_min for r in base[1]))
        self.assertEqual(row["fees"], 5 * row["sold"])
        self.assertEqual(row["refunds"], row["comp"])
        self.assertEqual(row["cash"], row["fees"]/2 - 2*row["refunds"])
        for minutes in (30, 120):
            def cost(orders):
                return fmean(minutes if o.cancelled else o.delivered - o.t_arrive for o in orders)
            self.assertAlmostEqual(row[f"loss{minutes}"], cost(base[0])-cost(test[0]))

    def test_invalid(self):
        for cfg in (dict(CONFIG, capacity=0), dict(CONFIG, dispatch="unknown")):
            with self.assertRaises(ValueError):
                run("normal", cfg, 11)
        with self.assertRaises(ValueError):
            run("missing", CONFIG, 11)
