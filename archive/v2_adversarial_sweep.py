"""V2 对抗网格：在预先声明的合成域内寻找可行单元与主动失败单元。

网格：6 情景 × alpha∈{1%,5%,10%} × delta∈{0.5,1.0,2.0}，固定 seed。
单元格可行定义（[S] 研究者设定）：
    n_admitted > 0 且 b_risk_inserted <= alpha 且 c_speedup_mean_admitted >= delta。

另输出三个审计示例（全字段）：
- 可行例：准入、实际 C 节省 >= delta、所选 B 实际未逾期；
- 主动失败例：被 B 风险约束（首选）或 C 节省约束拒绝；
- 未兑现例：准入但实际 C 节省 < delta（预测乐观）。

示例只是 [O] 观察，不挑 seed、不删失败；网格结果全部写入 CSV。
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import itertools
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile


def _load(path: Path):
    spec = importlib.util.spec_from_file_location("v2_spatial_simulation", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def sweep(module, seed: int, n_units: int, n_candidates: int):
    rows, cells = [], []
    for scenario, alpha, delta in itertools.product(
        module.SCENARIOS, (0.01, 0.05, 0.10), (0.5, 1.0, 2.0)
    ):
        result = module.run_batch(scenario=scenario, seed=seed, n_units=n_units,
                                  n_candidates=n_candidates, delta=delta, alpha=alpha)
        s = result["summary"]
        feasible = (
            s["n_admitted"] > 0
            and s["b_risk_inserted"] <= alpha
            and s["c_speedup_mean_admitted"] >= delta
        )
        cell = {
            "scenario": scenario.name, "alpha": alpha, "delta": delta,
            "n_units": s["n_units"], "n_admitted": s["n_admitted"],
            "admission_rate": s["admission_rate"],
            "b_risk_baseline_all": s["b_risk_baseline_all"],
            "b_risk_treatment_all": s["b_risk_treatment_all"],
            "b_risk_inserted": s["b_risk_inserted"],
            "c_speedup_mean_admitted": s["c_speedup_mean_admitted"],
            "c_unfulfilled_speedup_rate": s["c_unfulfilled_speedup_rate"],
            "system_incr_mean_admitted": s["system_incr_mean_admitted"],
            "rejection_b_risk": s["rejection_b_risk"],
            "rejection_c_saving": s["rejection_c_saving"],
            "rejection_mixed": s["rejection_mixed"],
            "feasible_cell": feasible,
        }
        cells.append(cell)
        rows.extend((cell, row) for row in result["orders"])
    return cells, rows


def _audit(cell, row) -> str:
    n_cand = 2
    lines = [
        f"scenario={cell['scenario']} alpha={cell['alpha']} delta={cell['delta']} "
        f"unit_id={row['unit_id']}",
        f"admitted={row['admitted']} rejection_reason={row['rejection_reason']} "
        f"chosen={row['chosen']} server_chosen={row['server_chosen']}",
        f"cm=({row['cm_x']:.3f},{row['cm_y']:.3f}) cc=({row['cc_x']:.3f},{row['cc_y']:.3f}) "
        f"t_ready={row['t_ready']:.3f}",
    ]
    for i in range(n_cand):
        lines.append(
            f"c{i}: A=({row[f'c{i}_a_x']:.3f},{row[f'c{i}_a_y']:.3f}) "
            f"B=({row[f'c{i}_b_x']:.3f},{row[f'c{i}_b_y']:.3f}) "
            f"eta_b={row[f'c{i}_eta_b']:.3f} pred_risk={row[f'c{i}_pred_b_risk']:.3f} "
            f"pred_saving={row[f'c{i}_pred_c_saving']:.3f} pred_incr={row[f'c{i}_pred_incr']:.3f} "
            f"eligible={row[f'c{i}_eligible']} b_base={row[f'c{i}_b_base_arrival']:.3f} "
            f"b_treat={row[f'c{i}_b_treat_arrival']:.3f} b_risk_base={row[f'c{i}_b_risk_base']:.3f} "
            f"b_risk_treat={row[f'c{i}_b_risk_treat']:.3f}"
        )
    for j in range(3):
        lines.append(f"s{j}: pos=({row[f's{j}_x']:.3f},{row[f's{j}_y']:.3f}) "
                     f"free_at={row[f's{j}_free_at']:.3f}")
    lines.append(
        f"C: base_arrival={row['c_base_arrival']:.3f} treat_arrival={row['c_treat_arrival']:.3f} "
        f"speedup_pred={row['c_speedup_pred']} speedup_actual={row['c_speedup_actual']:.3f} "
        f"incr_pred={row['chosen_incr_pred']} incr_actual={row['chosen_incr_actual']} "
        f"b_risk_base_chosen={row['b_risk_base_chosen']} b_risk_treat_chosen={row['b_risk_treat_chosen']}"
    )
    return "\n".join(lines)


def find_examples(rows):
    feasible = failure = unfulfilled = None
    for cell, row in rows:
        if row["admitted"] and row["c_speedup_actual"] >= cell["delta"] \
                and row["b_risk_treat_chosen"] == 0.0 and feasible is None:
            feasible = (cell, row)
        if not row["admitted"] and row["rejection_reason"] == "b_risk" and failure is None:
            failure = (cell, row)
        if row["admitted"] and row["c_speedup_actual"] < cell["delta"] and unfulfilled is None:
            unfulfilled = (cell, row)
    return feasible, failure, unfulfilled


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=Path(__file__).with_name("v2_spatial_simulation.py"))
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--units", type=int, default=240)
    parser.add_argument("--candidates", type=int, default=2)
    parser.add_argument("--csv", type=Path, default=Path(__file__).with_name("v2_adversarial_results.csv"))
    args = parser.parse_args()
    module = _load(args.module)
    cells, rows = sweep(module, seed=args.seed, n_units=args.units, n_candidates=args.candidates)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=args.csv.parent,
                            prefix=".v2-adversarial-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=list(cells[0]))
        writer.writeheader()
        writer.writerows(cells)
    temporary.replace(args.csv)
    feasible_cells = [c for c in cells if c["feasible_cell"]]
    print(f"grid_cells={len(cells)} feasible_cells={len(feasible_cells)} units={len(rows)}")
    print(f"high_peak_failures={sum(c['scenario'] == 'high_peak' and not c['feasible_cell'] for c in cells)}")
    example_feasible, example_failure, example_unfulfilled = find_examples(rows)
    print("--- 可行例（准入且实际兑现且所选 B 未逾期） ---")
    print(_audit(*example_feasible) if example_feasible else "未找到")
    print("--- 主动失败例（B 风险约束拒绝） ---")
    print(_audit(*example_failure) if example_failure else "未找到")
    print("--- 未兑现例（准入但实际节省 < delta） ---")
    print(_audit(*example_unfulfilled) if example_unfulfilled else "未找到")


if __name__ == "__main__":
    main()
