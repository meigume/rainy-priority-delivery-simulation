"""R2 对抗网格：平台选择的归因分析。

主网格：6 情景 × alpha∈{1%,5%,10%} × delta∈{0.5,1,2} 分钟 ×
slack∈{5,10,15,20} 分钟，n_candidates=2，固定 seed。

每个格点同时运行 n_candidates=1（等价 R1，无选择）、2、3，
报告三者指标——直接回答 R2 的核心归因问题：
**选择规则（候选数从 1 增加到 3）把 B 风险推高还是压低？**

单元格可行定义（n=2，与 V1/V2 口径一致）：
    n_admitted > 0 且 b_risk_inserted <= alpha 且 c_speedup_mean_admitted >= delta。

另输出三个审计示例：可行例、主动失败例、未兑现例。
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
    spec = importlib.util.spec_from_file_location("r2_selection_unit", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _run(module, scenario, seed, n_units, n_cand, slack, delta, alpha):
    return module.run_scenario(scenario=scenario, seed=seed, n_units=n_units,
                               n_candidates=n_cand, slack=slack, delta=delta, alpha=alpha)


def sweep(module, seed: int, n_units: int):
    cells, rows = [], []
    for scenario, alpha, delta, slack in itertools.product(
        module.SCENARIOS, (0.01, 0.05, 0.10), (0.5, 1.0, 2.0), (5.0, 10.0, 15.0, 20.0)
    ):
        results = {n: _run(module, scenario, seed, n_units, n, slack, delta, alpha)["summary"]
                   for n in (1, 2, 3)}
        s2 = results[2]
        cell = {
            "scenario": scenario.name, "alpha": alpha, "delta": delta, "slack": slack,
            "n_units": s2["n_units"],
            "n1_admission_rate": results[1]["admission_rate"],
            "n1_b_risk_inserted": results[1]["b_risk_inserted"],
            "n1_c_speedup": results[1]["c_speedup_mean_admitted"],
            "n1_unfulfilled": results[1]["c_unfulfilled_rate"],
            "n2_admission_rate": results[2]["admission_rate"],
            "n2_b_risk_inserted": results[2]["b_risk_inserted"],
            "n2_b_risk_treatment_all": results[2]["b_risk_treatment_all"],
            "n2_c_speedup": results[2]["c_speedup_mean_admitted"],
            "n2_unfulfilled": results[2]["c_unfulfilled_rate"],
            "n2_mean_eligible": results[2]["mean_eligible"],
            "n2_reject_b_risk": results[2]["reject_b_risk"],
            "n2_reject_c_saving": results[2]["reject_c_saving"],
            "n2_reject_mixed": results[2]["reject_mixed"],
            "n3_admission_rate": results[3]["admission_rate"],
            "n3_b_risk_inserted": results[3]["b_risk_inserted"],
            "n3_c_speedup": results[3]["c_speedup_mean_admitted"],
            "n3_unfulfilled": results[3]["c_unfulfilled_rate"],
            "feasible_cell": (
                s2["n_admitted"] > 0
                and s2["b_risk_inserted"] <= alpha
                and s2["c_speedup_mean_admitted"] >= delta
            ),
        }
        cells.append(cell)
        r2_orders = _run(module, scenario, seed, n_units, 2, slack, delta, alpha)["orders"]
        rows.extend((cell, row) for row in r2_orders)
    return cells, rows


def _audit(cell, row) -> str:
    return "\n".join([
        f"scenario={cell['scenario']} alpha={cell['alpha']} delta={cell['delta']} "
        f"slack={cell['slack']} unit_id={row['unit_id']}",
        f"cm=({row['cm_x']:.3f},{row['cm_y']:.3f}) cc=({row['cc_x']:.3f},{row['cc_y']:.3f}) "
        f"t_ready={row['t_ready']:.3f}",
        f"c0: A=({row['c0_a_x']:.3f},{row['c0_a_y']:.3f}) B=({row['c0_b_x']:.3f},{row['c0_b_y']:.3f}) "
        f"eta={row['c0_eta_b']:.3f} risk={row['c0_pred_b_risk']:.3f} saving={row['c0_pred_c_saving']:.3f} "
        f"incr={row['c0_pred_incr']:.3f} elig={row['c0_eligible']} "
        f"b_treat={row['c0_b_treat_arrival']:.3f} b_risk_treat={row['c0_b_risk_treat']:.3f}",
        f"c1: A=({row['c1_a_x']:.3f},{row['c1_a_y']:.3f}) B=({row['c1_b_x']:.3f},{row['c1_b_y']:.3f}) "
        f"eta={row['c1_eta_b']:.3f} risk={row['c1_pred_b_risk']:.3f} saving={row['c1_pred_c_saving']:.3f} "
        f"incr={row['c1_pred_incr']:.3f} elig={row['c1_eligible']} "
        f"b_treat={row['c1_b_treat_arrival']:.3f} b_risk_treat={row['c1_b_risk_treat']:.3f}",
        f"chosen={row['chosen']} admitted={row['admitted']} reason={row['rejection_reason']} "
        f"c_base={row['c_base_arrival']:.3f} c_treat={row['c_treat_arrival']:.3f} "
        f"speedup={row['c_speedup_actual']:.3f} unfulfilled={row['unfulfilled']:.3f} "
        f"b_risk_treat_chosen={row['b_risk_treat_chosen']}",
    ])


def find_examples(rows):
    feasible = fail = unfulfilled = None
    for cell, row in rows:
        if row["admitted"] and row["c_speedup_actual"] >= cell["delta"] \
                and row["b_risk_treat_chosen"] == 0.0 and feasible is None:
            feasible = (cell, row)
        if not row["admitted"] and row["rejection_reason"] == "mixed" and fail is None:
            fail = (cell, row)
        if row["admitted"] and row["unfulfilled"] == 1.0 and unfulfilled is None:
            unfulfilled = (cell, row)
    return feasible, fail, unfulfilled


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=Path(__file__).with_name("r2_selection_unit.py"))
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--units", type=int, default=240)
    parser.add_argument("--csv", type=Path, default=Path(__file__).with_name("r2_adversarial_results.csv"))
    args = parser.parse_args()
    module = _load(args.module)
    cells, rows = sweep(module, seed=args.seed, n_units=args.units)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=args.csv.parent,
                            prefix=".r2-adversarial-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=list(cells[0]))
        writer.writeheader()
        writer.writerows(cells)
    temporary.replace(args.csv)
    feasible_cells = [c for c in cells if c["feasible_cell"]]
    print(f"grid_cells={len(cells)} feasible_cells(n=2)={len(feasible_cells)} units={len(rows)}")
    # 选择归因汇总：n=1 vs n=2 vs n=3 的 B 风险（跨全部格点均值与"选择降低风险"的格点数）
    n_worse = sum(1 for c in cells if c["n2_b_risk_inserted"] > c["n1_b_risk_inserted"] + 1e-9)
    n_better = sum(1 for c in cells if c["n2_b_risk_inserted"] < c["n1_b_risk_inserted"] - 1e-9)
    n3_worse = sum(1 for c in cells if c["n3_b_risk_inserted"] > c["n2_b_risk_inserted"] + 1e-9)
    print(f"selection_attribution: n1->n2 b_risk 下降格点={n_better} 上升格点={n_worse} "
          f"不变={len(cells)-n_better-n_worse}; n2->n3 上升格点={n3_worse}")
    feasible, fail, unfulfilled = find_examples(rows)
    print("--- 可行例（准入、实际兑现、所选 B 未逾期） ---")
    print(_audit(*feasible) if feasible else "未找到")
    print("--- 主动失败例（候选混合失败被拒） ---")
    print(_audit(*fail) if fail else "未找到")
    print("--- 未兑现例（准入但实际提速 < delta） ---")
    print(_audit(*unfulfilled) if unfulfilled else "未找到")


if __name__ == "__main__":
    main()
