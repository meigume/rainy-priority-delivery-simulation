"""预先构造的确定性反例：局部增加目标不推出动态世界耗时必然更大。"""
from pathlib import Path
import json
import math
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "versions" / "r34"))
from r34_dynamic import InputOrder, Network, run_world
from r34_insertion import Request


def main():
    coordinates = (-0.6, 0.0, 0.9)
    graph = Network(tuple(tuple(abs(a - b) for b in coordinates) for a in coordinates),
                    ((0, 1, 0.6), (1, 2, 0.9)))
    orders = (InputOrder(Request(0, "B", 1, 0, 0, 0), 0.5, 0.5),
              InputOrder(Request(1, "C", 1, 2, 0.05, 0.05), 0.5, 0.5),
              InputOrder(Request(2, "B", 2, 2, 1.05, 1.05), 0.5, 0.5))
    worlds = {p: run_world(graph, orders, (1,), policy=p, speed=1.0, severity=0.0,
                           capacity=3, delta=1.0, budget=2.0) for p in ("I0", "I1")}
    expected = {"I0": (0.6, 2.1, 2.1), "I1": (2.6, 1.0, 1.1)}
    for policy, times in expected.items():
        for row, target in zip(worlds[policy]["orders"], times):
            assert math.isclose(row["delivered_at"], target, abs_tol=1e-9)
    local = worlds["I1"]["decisions"][1]
    assert local["priority_accepted"]
    assert math.isclose(local["normal_objective"], 2.7, abs_tol=1e-9)
    assert math.isclose(local["objective"], 3.5, abs_tol=1e-9)
    final_delta = sum(r["delivered_at"] for r in worlds["I1"]["orders"]) - sum(r["delivered_at"] for r in worlds["I0"]["orders"])
    assert math.isclose(final_delta, -0.1, abs_tol=1e-9)
    resource_delta = worlds["I1"]["riders"][0]["travel_min"] - worlds["I0"]["riders"][0]["travel_min"]
    assert math.isclose(resource_delta, 0.5, abs_tol=1e-9)
    print(json.dumps(dict(status="PASS", deterministic=True, expected_delivery_times=expected,
                          local_objective_increase=local["objective"] - local["normal_objective"],
                          final_all_order_total_delay=final_delta, travel_min_delta=resource_delta,
                          ordinary_B_mean_delay=(2.6 - 0.6 + 1.1 - 2.1) / 2,
                          limitation="Constructed counterexample, not main-sample inference; shell check not math_computation archived."), indent=2))


if __name__ == "__main__":
    main()
