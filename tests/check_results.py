import csv
import hashlib
import json
from collections import defaultdict
from itertools import product
from statistics import fmean
import unittest

from sim.run import ROOT, batch


def load(name):
    with (ROOT / "results" / name).open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            yield {k: (float(v) if v else None) if k not in ("scenario", "dispatch", "policy") else v
                   for k, v in row.items()}


class PublishedResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design = json.loads((ROOT / "results/design.json").read_text(encoding="utf-8"))
        cls.groups = defaultdict(list)
        for row in load("frontier.csv"):
            cls.groups[cls.key(row)].append(row)
        cls.summary = list(load("summary.csv"))

    @staticmethod
    def key(row):
        return tuple(row[k] for k in ("scenario", "riders", "dispatch", "policy"))

    def test_design(self):
        digest = hashlib.sha256()
        for name in ("model.py", "run.py"):
            digest.update(name.encode())
            digest.update((ROOT / "sim" / name).read_text(encoding="utf-8").encode())
        self.assertEqual(digest.hexdigest(), self.design["code_sha256"])
        d = self.design
        cells = set(product(d["scenarios"], d["riders"], d["dispatch"], d["policies"][1:]))
        self.assertEqual(set(self.groups), cells)
        self.assertEqual({self.key(r) for r in self.summary}, cells)
        self.assertEqual(len(cells), len(self.summary))
        for group in self.groups.values():
            self.assertEqual([r["seed"] for r in group], d["seeds"])

    def test_report_and_website(self):
        payload = (ROOT / "website/data.js").read_text(encoding="utf-8").strip()
        self.assertEqual(json.loads(payload.removeprefix("window.FRONTIER=").removesuffix(";")), self.summary)
        for row in self.summary:
            group = self.groups[self.key(row)]
            for col in group[0]:
                if col in ("scenario", "dispatch", "policy", "seed"):
                    continue
                values = [r[col] for r in group if r[col] is not None]
                if not values:
                    self.assertIsNone(row[col])
                    continue
                value = max(values) if col == "max_time" else fmean(values)
                self.assertAlmostEqual(value, row[col], delta=1.1e-6)
            self.assertEqual(sum(r["buyer"] is not None for r in group), row["buyer_batches"])
            for r in group:
                self.assertLessEqual(r["hits"], r["faster"])
                self.assertLessEqual(r["faster"], r["paired_sold"])
                self.assertLessEqual(r["paired_sold"], r["sold"])
                self.assertLessEqual(r["sold"], r["applicants"])
                self.assertAlmostEqual(r["loss120"] - r["loss30"],
                                       90*(r["base_cancel"]-r["cancel"])/r["orders"], delta=1.1e-6)
                if r["scenario"] != "cancel":
                    self.assertEqual(r["paired"], r["orders"])
                    self.assertAlmostEqual(r["all"], r["base_time"]-r["time"], delta=2e-6)

    def test_replay(self):
        # 重新生成各类环境的真实批次，并校验极端耗时所在的那一批。
        worst = max((row for group in self.groups.values() for row in group), key=lambda r: r["max_time"])
        keys = [(s, n, method, 11+i) for i, (s, n, method) in enumerate(zip(
            self.design["scenarios"], self.design["riders"], self.design["dispatch"]*3))]
        keys.append((worst["scenario"], int(worst["riders"]), worst["dispatch"], int(worst["seed"])))
        for key in keys:
            for actual in batch(key):
                saved = next(r for r in self.groups[self.key(actual)] if r["seed"] == actual["seed"])
                for name, value in actual.items():
                    if isinstance(value, float):
                        self.assertAlmostEqual(value, saved[name], delta=1e-6, msg=f"{key} {name}")
                    else:
                        self.assertEqual(value, saved[name])
