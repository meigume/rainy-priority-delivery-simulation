"""主结果读取前检验图簇重采样、缺失指标和雨强配对定义。"""
import unittest
from r34_analyze import METRICS, cluster_interval, estimate_groups, rain_interactions


class AnalysisTests(unittest.TestCase):
    def test_constant_and_reproducible_graph_cluster_interval(self):
        rows = [dict(graph_index=g, value=2.5) for g in range(10) for _ in range(10)]
        result = cluster_interval(rows, "value", seed=42)
        self.assertEqual(result["estimate"], 2.5)
        self.assertEqual((result["ci_low"], result["ci_high"]), (2.5, 2.5))
        self.assertEqual((result["n_worlds"], result["n_valid"], result["n_graphs"]), (100, 100, 10))
        self.assertEqual(result, cluster_interval(rows, "value", seed=42))

    def test_resample_graphs_not_individual_worlds(self):
        rows = [dict(graph_index=g, value=10 * g) for g in (0, 1) for _ in range(100)]
        result = cluster_interval(rows, "value", seed=31)
        self.assertEqual(result["estimate"], 5)
        # 两图簇重采样的0和10端点不能因200条重复而被错误压窄。
        self.assertEqual((result["ci_low"], result["ci_high"]), (0, 10))
        self.assertEqual(result["n_graphs"], 2)

    def test_undefined_C_omits_metric_not_world_or_other_values(self):
        rows = [dict(graph_index=0, value=None), dict(graph_index=0, value=2),
                dict(graph_index=1, value=4), dict(graph_index=1, value=6)]
        result = cluster_interval(rows, "value", seed=19)
        self.assertEqual(result["estimate"], 4)
        self.assertEqual(result["n_worlds"], 4)
        self.assertEqual(result["n_valid"], 3)
        empty = cluster_interval([dict(graph_index=0, value=None)], "value", seed=1)
        self.assertIsNone(empty["estimate"])
        self.assertIsNone(empty["ci_low"])

    def test_rain_interaction_is_within_same_exogenous_world(self):
        rows = []
        for graph in (0, 1):
            for repeat in (0, 1):
                for rain in (0.0, 0.7):
                    value = graph + repeat + (2 if rain else 0)
                    row = dict(topology="grid", graph_index=graph, repeat=repeat, peak=True,
                               severity=rain, contrast="I1-I0", n_arrived=5, n_B=4, n_C=1)
                    row.update({metric: value for metric in METRICS})
                    rows.append(row)
        interaction = rain_interactions(rows)
        self.assertEqual(len(interaction), 4)
        self.assertTrue(all(r["ALL_mean_delay"] == 2 for r in interaction))
        inference = dict(seed=42, bootstrap_repetitions=50, confidence=0.95)
        grouped = estimate_groups(interaction, inference)
        self.assertEqual(len(grouped), len(METRICS))
        self.assertTrue(all(g["estimate"] == 2 for g in grouped))
        rows[-1]["n_arrived"] = 6
        with self.assertRaises(AssertionError):
            rain_interactions(rows)


if __name__ == "__main__":
    unittest.main()
