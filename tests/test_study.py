import csv
import json
import statistics
import sys
import unittest
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experiments.audit import CONTRASTS, TOL, check_table, inputs, replay
from r34_dynamic import run_world
from r34_inputs import make_inputs


class ReplayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks, _ = inputs()

    def test_four_contrasts(self):
        rows = [r for task in self.tasks for r in task[3].values()]
        self.assertEqual(len(rows), 7200)
        check_table("world_differences.csv", rows)
        for task in self.tasks:
            ref = task[3]
            self.assertEqual(set(ref), set(CONTRASTS))
            for key in ("ALL_mean_delay", "B_mean_delay", "C_mean_delay", "B_deadline_rate_delta",
                        "ALL_p95_delta", "travel_km_delta", "active_min_delta"):
                self.assertAlmostEqual(ref["I1-T0"][key], ref["I0-T0"][key] + ref["I1-I0"][key],
                                       delta=TOL)

    def test_extreme_replay(self):
        # 真实极端单元逐单重跑，另核对所有轨迹的首尾和中间时钟。
        case = next(task for task in self.tasks if task[-1])
        rows, events, pairs = replay(case)
        self.assertEqual({r["contrast"]: r for r in pairs}, case[3])
        tracks = defaultdict(list)
        for e in events:
            tracks[e["policy"], e["order_id"]].append(e)
        for row in rows:
            for policy in ("I0", "I1"):
                path = tracks[policy, row["order_id"]]
                self.assertEqual(path[0]["event"], "arrival")
                self.assertEqual(path[-1]["event"], "delivery")
                self.assertEqual(path[0]["eta"], row["initial_" + policy.lower()])
                self.assertEqual(path[-1]["eta"], row["delivered_" + policy.lower()])
                self.assertTrue(all(a["at"] <= b["at"] for a, b in zip(path, path[1:])))
        self.assertAlmostEqual(statistics.mean(r["delta"] for r in rows), case[3]["I1-I0"]["C_mean_delay"])

        # 关闭后续到达，直接重跑订单前缀，独立验证冻结路线的事后推演。
        unit, settings, config = case[:3]
        net, orders, nodes, _ = make_inputs(**settings, **{
            k: unit[k] for k in ("seed", "graph_seed", "topology", "peak")})
        focal = max((r for r in rows if r["accepted"]), key=lambda r: r["delta"])
        prefix = [o for o in orders if o.request.arrival <= focal["arrival"]]
        for policy in ("I0", "I1"):
            result = run_world(net, prefix, nodes, policy=policy, severity=unit["severity"], **config)
            actual = next(o["delivered_at"] for o in result["orders"] if o["order_id"] == focal["order_id"])
            frozen = (focal["delivered_i1"] - focal["later_priority_i1"] - focal["later_other_i1"]
                      if policy == "I1" else focal["delivered_i0"] - focal["later_i0"])
            self.assertAlmostEqual(actual, frozen, delta=TOL)

    def test_dry_route_forecast(self):
        case = next(t for t in self.tasks if not t[0]["severity"] and t[3]["I1-I0"]["accepted_priority"])
        rows, _, _ = replay(case)
        self.assertTrue(any(r["accepted"] for r in rows))
        for row in rows:
            self.assertAlmostEqual(row["error_gap"], 0, delta=TOL)

    def test_published_decomposition(self):
        by_unit = defaultdict(list)
        seen = set()
        with (ROOT / "results/orders.csv").open(encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                key = (r["unit_id"], r["order_id"])
                self.assertNotIn(key, seen)
                seen.add(key)
                v = {k: float(value) for k, value in r.items() if k != "unit_id"}
                self.assertIn(v["accepted"], (0, 1))
                self.assertEqual(v["predicted_gain"] >= 1 - TOL, bool(v["accepted"]))
                self.assertAlmostEqual(v["delta"], v["delivered_i1"] - v["delivered_i0"], delta=TOL)
                self.assertAlmostEqual(v["delta"], v["state_gap"] - v["predicted_gain"]
                                       + v["error_gap"] + v["later_gap"], delta=TOL)
                self.assertAlmostEqual(v["later_gap"], v["later_priority_i1"] + v["later_other_i1"]
                                       - v["later_i0"], delta=TOL)
                by_unit[r["unit_id"]].append(v)
        self.assertEqual(len(by_unit), len(self.tasks))
        totals = json.loads((ROOT / "results/audit.json").read_text(encoding="utf-8"))
        self.assertEqual(len(seen), totals["applications"]["n"])
        self.assertEqual(sum(sum(v["accepted"] for v in rows) for rows in by_unit.values()),
                         totals["accepted"]["n"])
        for task in self.tasks:
            reference = task[3]["I1-I0"]
            rows = by_unit[reference["unit_id"]]
            self.assertEqual(len(rows), int(reference["n_C"]))
            self.assertEqual(sum(r["accepted"] for r in rows), int(reference["accepted_priority"]))
            self.assertAlmostEqual(statistics.mean(r["delta"] for r in rows),
                                   float(reference["C_mean_delay"]), delta=TOL)


if __name__ == "__main__":
    unittest.main()
