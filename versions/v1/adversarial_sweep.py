"""在预先声明的合成域内寻找可行点和明确失败区间。"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import itertools
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile


def _load(path: Path):
    spec = importlib.util.spec_from_file_location("priority_simulation", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def sweep(module):
    rows = []
    for scenario, alpha, delta, n_orders, n_riders in itertools.product(
        module.SCENARIOS, (0.01, 0.05, 0.10), (0.5, 1.0, 2.0), (80, 160), (8, 18)
    ):
        result = module.simulate_scenario(
            scenario, n_orders=n_orders, n_riders=n_riders,
            seed=20260909, delta=delta, alpha=alpha,
        )
        feasible = (
            result["n_admitted"] > 0
            and result["C_actual_savings_minutes"] > 0
            and result["priority_B_actual_timeout_probability"] <= alpha
        )
        rows.append({
            "scenario": scenario.name, "alpha": alpha, "delta": delta,
            "n_orders": n_orders, "n_riders": n_riders,
            "n_admitted": result["n_admitted"],
            "actual_b_risk": result["priority_B_actual_timeout_probability"],
            "c_savings_minutes": result["C_actual_savings_minutes"],
            "c_unfulfilled_speedup_rate": result["C_unfulfilled_speedup_rate"],
            "feasible_candidate": feasible,
        })
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=Path(__file__).with_name("priority_simulation.py"))
    parser.add_argument("--csv", type=Path, default=Path(__file__).with_name("adversarial_results.csv"))
    args = parser.parse_args()
    rows = sweep(_load(args.module))
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=args.csv.parent,
                            prefix=".adversarial-sweep-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(args.csv)
    candidates = [row for row in rows if row["feasible_candidate"]]
    print(f"grid_rows={len(rows)} feasible_candidates={len(candidates)}")
    print("example_feasible=" + repr(candidates[0] if candidates else None))
    print("high_peak_failures=" + str(sum(row["scenario"] == "high_peak" and not row["feasible_candidate"] for row in rows)))


if __name__ == "__main__":
    main()
