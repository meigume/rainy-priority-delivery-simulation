"""R33 逐订单守恒、行程成本手工复算、随机配对与确定性复现审查。"""

import json
import math
from pathlib import Path

from r33_benchmark import _hash, aggregate, run_cell, source_hash


def close(a, b):
    assert math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-8), (a, b)


def compare_replay(expected, actual, path="cell", differences=None):
    """离散决策严格相等；跨平台连续数值仅容许浮点舍入误差。"""
    if differences is None:
        differences = []
    assert type(expected) is type(actual), (path, type(expected), type(actual))
    if isinstance(expected, dict):
        assert expected.keys() == actual.keys(), path
        for key in expected:
            # 指纹在各世界内严格校验；原始输入逐字段比较，不比较浮点文本哈希。
            if key != "input_fingerprint":
                compare_replay(expected[key], actual[key], f"{path}.{key}", differences)
    elif isinstance(expected, list):
        assert len(expected) == len(actual), path
        for i, (left, right) in enumerate(zip(expected, actual)):
            compare_replay(left, right, f"{path}[{i}]", differences)
    elif isinstance(expected, float):
        assert math.isfinite(expected) and math.isfinite(actual), path
        assert math.isclose(expected, actual, rel_tol=1e-12, abs_tol=1e-10), (path, expected, actual)
        if expected != actual:
            differences.append((abs(expected - actual), path))
    else:
        assert expected == actual, (path, expected, actual)
    return differences


def check_fingerprints(cell):
    digest = _hash(cell["inputs"])
    assert cell["input_fingerprint"] == digest
    for world in cell["worlds"].values():
        assert world["input_fingerprint"] == digest


def check_replay_comparator():
    compare_replay({"time": 1.0, "count": 2, "cancelled": False},
                   {"time": 1.0 + 1e-13, "count": 2, "cancelled": False})
    for changed in ({"time": 1.01, "count": 2, "cancelled": False},
                    {"time": 1.0, "count": 3, "cancelled": False},
                    {"time": 1.0, "count": 2, "cancelled": True}):
        try:
            compare_replay({"time": 1.0, "count": 2, "cancelled": False}, changed)
        except AssertionError:
            continue
        raise AssertionError("复现比较器错误接受了数值或终态变化")


def main():
    check_replay_comparator()
    folder = Path(__file__).parent
    data = json.loads(folder.joinpath("r33_results.json").read_text(encoding="utf-8"))
    assert len(data["cells"]) == 54
    for name, digest in data["source_hashes"].items():
        assert source_hash(folder.joinpath(name)) == digest, name
    assert source_hash(folder.parent.joinpath("r32/r32_wtp_demand.py")) == data["frozen_parent_sha256"]
    cfg = data["config"]
    saw_cancel = saw_insert = saw_interruption = saw_fallback = False
    for cell in data["cells"]:
        check_fingerprints(cell)
        base = cell["worlds"]["ordinary"]
        base_ids = {o["order_id"]: o for o in base["orders"]}
        assert len(base_ids) == len(base["orders"])
        for policy, world in cell["worlds"].items():
            assert world["input_fingerprint"] == cell["input_fingerprint"]
            rows, riders = world["orders"], world["riders"]
            assert {o["order_id"] for o in rows} == base_ids.keys()
            for o in rows:
                assert o["common_deadline"] == base_ids[o["order_id"]]["common_deadline"]
                assert o["kind"] == base_ids[o["order_id"]]["kind"]
                assert not (o["cancelled"] and o["delivered_at"] is not None)
                if o["delivered_at"] is not None:
                    assert o["delivered_at"] >= o["arrival"] + o["direct_service_min"] - 1e-8
                if o["cancelled"]:
                    assert o["rider"] == -1 and o["delivered_at"] is None
                saw_cancel |= o["cancelled"]
                saw_insert |= o["inserted"]
                saw_fallback |= bool(o["reject_reason"] and not o["inserted"] and o["delivered_at"] is not None)
                saw_interruption |= any(lg["kind"] == "interrupted" for lg in o["legs"])
            for kind in ("ALL", "B", "C"):
                cohort = [o for o in rows if kind == "ALL" or o["kind"] == kind]
                completed = [o for o in cohort if o["delivered_at"] is not None]
                failed = len(cohort) - len(completed)
                m = world["metrics"]["cohorts"][kind]
                assert m["n_arrived"] == len(cohort) == m["n_delivered"] + m["n_cancelled"] + m["n_unfinished"]
                assert m["n_failed"] == failed
                elapsed_sum = sum(o["delivered_at"] - o["arrival"] for o in completed)
                close(m["elapsed_sum"], elapsed_sum)
                for penalty in data["failure_penalties_min"]:
                    value = m["failure_adjusted_loss_mean_by_penalty"][f"{penalty:g}"]
                    if cohort:
                        close(value, (elapsed_sum + penalty * failed) / len(cohort))
                    else:
                        assert value is None
            for field, key in (("travel_km", "km"), ("travel_min", "duration")):
                close(sum(r[field] for r in riders), sum(lg[key] for o in rows for lg in o["legs"]))
            close(sum(r["wait_min"] for r in riders), sum(o["wait_min"] for o in rows))
            charged = sum(o["kind"] == "C" and o["inserted"] and o["delivered_at"] is not None for o in rows)
            cash = world["metrics"]["cash"]
            close(cash["net_fee_revenue"], cfg["fee"] * charged)
            close(cash["gross_fee_collected"], cash["net_fee_revenue"] + cash["refunded_fee"])
            close(cash["rider_share"], cfg["split_rate"] * cfg["fee"] * charged)
            allowance = cfg["distance_rate"] * sum(o["insert_gross_km"] for o in rows)
            compensation = cfg["compensation_rate"] / cfg["slack"] * sum(
                max(0, o["delivered_at"] - o["common_deadline"])
                for o in rows if o["kind"] == "B" and o["delivered_at"] is not None)
            close(cash["platform_partial_balance"], cfg["fee"] * charged * (1 - cfg["split_rate"])
                  - allowance - compensation)
            if policy != "ordinary":
                delta = cell["comparisons"][policy]
                close(delta["platform_partial_balance_delta"], cash["platform_partial_balance"]
                      - base["metrics"]["cash"]["platform_partial_balance"])
                for kind in ("ALL", "B", "C"):
                    for penalty in data["failure_penalties_min"]:
                        bm = base["metrics"]["cohorts"][kind]["failure_adjusted_loss_mean_by_penalty"][f"{penalty:g}"]
                        tm = world["metrics"]["cohorts"][kind]["failure_adjusted_loss_mean_by_penalty"][f"{penalty:g}"]
                        paired = delta["cohorts"][kind]["failure_adjusted_loss_delta_by_penalty"][str(penalty)]
                        if bm is None:
                            assert paired is None
                        else:
                            close(paired, tm - bm)
    assert saw_cancel and saw_insert and saw_interruption and saw_fallback
    assert aggregate(data["cells"]) == data["aggregate"]
    # 三个不同种子/拓扑/天气单元完整复现，不仅比较摘要。
    for i in (0, 26, 53):
        original = data["cells"][i]
        replay = run_cell(original["seed"], original["topo"], original["peak"], original["rain_severity"])
        replay = json.loads(json.dumps(replay, allow_nan=False))
        check_fingerprints(replay)
        differences = compare_replay(original, replay, f"cell[{i}]")
        largest = max(differences, default=(0.0, "none"))
        print(f"REPLAY {i}: float_differences={len(differences)}, max_abs={largest[0]:.3g}, path={largest[1]}")
    print("R33 REVIEW PASSED: 54 cells / 162 worlds, row/resource/cash conservation + 3 full replays")


if __name__ == "__main__":
    main()
