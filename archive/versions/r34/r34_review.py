"""R34归档审计：输入／源码绑定、逐段守恒、选择日志与开发世界重放。"""
from dataclasses import asdict
from pathlib import Path
import argparse
import json
import math
import sys

from r34_benchmark import CONFIG, POLICIES, add_metrics, paired, run_cell, source_hashes
from r34_dynamic import InputOrder, Network
from r34_insertion import Request
from r34_inputs import fingerprint


def equal(left, right, path="root"):
    if isinstance(left, bool) or isinstance(right, bool):
        assert type(left) is type(right) and left == right, path
    elif isinstance(left, (int, float)) and isinstance(right, (int, float)):
        if type(left) is int and type(right) is int:
            assert left == right, path
        else:
            assert math.isclose(left, right, rel_tol=1e-11, abs_tol=1e-9), (path, left, right)
    elif isinstance(left, dict):
        assert isinstance(right, dict) and left.keys() == right.keys(), path
        for key in left:
            equal(left[key], right[key], f"{path}.{key}")
    elif isinstance(left, (list, tuple)):
        assert isinstance(right, (list, tuple)) and len(left) == len(right), path
        for i, (a, b) in enumerate(zip(left, right)):
            equal(a, b, f"{path}[{i}]")
    else:
        assert left == right, (path, left, right)


def review_cell(cell, config):
    inputs = cell["inputs"]
    assert fingerprint(inputs) == cell["input_fingerprint"]
    network = Network(tuple(tuple(r) for r in inputs["graph"]["distances"]), tuple(tuple(e) for e in inputs["graph"]["edges"]))
    orders = tuple(InputOrder(Request(**o["request"]), o["pickup_u"], o["delivery_u"]) for o in inputs["orders"])
    order_map = {o.request.order_id: o for o in orders}
    ids = set(order_map)
    deadlines = {r["order_id"]: r["common_deadline"] for r in cell["worlds"]["T0"]["orders"]}
    reference_decisions = {d["order_id"]: d for d in cell["worlds"]["T0"]["decisions"]}
    assert reference_decisions.keys() == ids, "共同承诺缺少到达时参考决策"
    for oid in ids:
        equal(deadlines[oid], dict(reference_decisions[oid]["normal_completed"])[oid] + config["slack"])
    for policy in POLICIES:
        world = cell["worlds"][policy]
        assert world["policy"] == policy and world["input_fingerprint"] == cell["input_fingerprint"]
        assert {r["order_id"] for r in world["orders"]} == ids
        assert len(world["orders"]) == len(ids) == world["metrics"]["n_arrived"]
        assert world["metrics"]["n_failed"] == 0
        for row in world["orders"]:
            request = order_map[row["order_id"]].request
            assert row["arrival"] == request.arrival and row["kind"] == request.kind
            assert row["common_deadline"] == deadlines[row["order_id"]]
            assert row["picked_at"] >= request.ready - 1e-9
            assert row["delivered_at"] >= row["picked_at"]
        for leg in world["legs"]:
            assert leg["order_id"] in ids
            assert leg["start"] <= leg["end"]
            equal(leg["end"] - leg["start"], leg["travel_min"] + leg["wait_min"])
            item = order_map[leg["order_id"]]
            actual_u = item.pickup_u if leg["pickup"] else item.delivery_u
            equal(leg["travel_min"], leg["km"] / config["speed"] * (1 + cell["severity"] * (0.55 + 0.45 * actual_u)))
            if "planned_pieces" in leg:
                planned = sum(p[2] for p in leg["planned_pieces"])
                assert leg["km"] <= planned + 1e-8
                if not leg["interrupted"]:
                    equal(leg["km"], planned)
        # 不覆写读入归档的原指标；重新生成一份再比。
        regenerated = json.loads(json.dumps(world))
        add_metrics(regenerated, network, orders, inputs["horizon"], cell["severity"], config)
        equal(world["metrics"], regenerated["metrics"], f"{policy}.metrics")
        for decision in world["decisions"]:
            chosen, normal = dict(decision["chosen_completed"]), dict(decision["normal_completed"])
            assert chosen.keys() == normal.keys() and decision["order_id"] in chosen
            assert all(order_map[oid].request.arrival <= decision["at"] for oid in chosen)
            equal(decision["objective"], sum(chosen.values()))
            equal(decision["normal_objective"], sum(normal.values()))
            equal(decision["new_speedup"], normal[decision["order_id"]] - chosen[decision["order_id"]])
            expected_delays = [(oid, chosen[oid] - normal[oid]) for oid in sorted(chosen)
                               if oid != decision["order_id"] and order_map[oid].request.kind == "B"]
            equal(decision["old_B_delays"], expected_delays)
            if decision["priority_accepted"]:
                assert policy.endswith("1") and order_map[decision["order_id"]].request.kind == "C"
                assert decision["new_speedup"] >= config["delta"] - 1e-9
                assert all(delay <= config["budget"] + 1e-9 for _, delay in expected_delays)
            else:
                equal(chosen, normal)
            if policy == "I1":
                assert decision["objective"] >= decision["normal_objective"] - 1e-8
    expected_pairs = {"T1-T0": paired(cell["worlds"]["T0"], cell["worlds"]["T1"]),
                      "I0-T0": paired(cell["worlds"]["T0"], cell["worlds"]["I0"]),
                      "I1-I0": paired(cell["worlds"]["I0"], cell["worlds"]["I1"]),
                      "I1-T0": paired(cell["worlds"]["T0"], cell["worlds"]["I1"])}
    equal(cell["comparisons"], expected_pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    target = Path(args.output)
    if target.exists():
        raise FileExistsError("不覆盖已有审计")
    data = json.loads(Path(args.file).read_text(encoding="utf-8"))
    assert data["source_hashes"] == source_hashes(), "归档源码不是当前版本，不能为当前实现背书"
    for cell in data["cells"]:
        review_cell(cell, data["config"])
    indices = sorted({0, len(data["cells"]) - 1})
    for index in indices:
        cell = data["cells"][index]
        rerun = run_cell(seed=cell["seed"], graph_seed=cell["graph_seed"], topology=cell["topology"],
                         severity=cell["severity"], peak=cell["peak"], horizon=cell["horizon"],
                         n_riders=cell["n_riders"], prep_max=cell["inputs"]["prep_max"], config=data["config"])
        # 运行时间不是实验结果，不能按字节复现；其他输入输出逐字段检查。
        equal({k: v for k, v in cell.items() if k != "runtime_seconds"},
              {k: v for k, v in rerun.items() if k != "runtime_seconds"}, f"replay[{index}]")
    report = dict(status="PASS-DEVELOPMENT-REVIEW", cells=len(data["cells"]), worlds=4 * len(data["cells"]),
                  replay_indices=indices, source_hashes=data["source_hashes"],
                  archive_sha256=__import__("hashlib").sha256(Path(args.file).read_bytes()).hexdigest(),
                  reviewer_sha256=__import__("hashlib").sha256(Path(__file__).read_text(encoding="utf-8").encode()).hexdigest(),
                  python=sys.version, limitation="Author-side computational audit, not independent adversarial review or external validity.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, allow_nan=False, indent=2)
        handle.write("\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
