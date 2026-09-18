"""R3 对抗网格：MC 预测 vs 期望预测的归因对比。

主网格：6 情景 × alpha∈{1%,5%,10%} × delta∈{0.5,1,2} 分钟 ×
slack∈{5,10,15,20} 分钟，n_candidates=2，M=200，固定 seed。

每个格点同时运行 R2（期望预测）与 R3（MC 预测），对比实际 B 破线率、
准入率、未兑现率与预测校准——直接回答 R3 的核心问题：
**MC 预测能否修好期望预测的乐观问题（尤其是 alpha=1% 大雨格点）？**

单元格可行定义（R3，与既有口径一致）：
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


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def sweep(r3, r2, seed: int, n_units: int, m: int):
    cells, rows = [], []
    for scenario, alpha, delta, slack in itertools.product(
        r3.SCENARIOS, (0.01, 0.05, 0.10), (0.5, 1.0, 2.0), (5.0, 10.0, 15.0, 20.0)
    ):
        s3 = r3.run_scenario(scenario=scenario, seed=seed, n_units=n_units,
                             n_candidates=2, slack=slack, delta=delta, alpha=alpha, m=m)["summary"]
        s2 = r2.run_scenario(scenario=scenario, seed=seed, n_units=n_units,
                             n_candidates=2, slack=slack, delta=delta, alpha=alpha)["summary"]
        cell = {
            "scenario": scenario.name, "alpha": alpha, "delta": delta, "slack": slack,
            "n_units": s3["n_units"],
            "r2_admission_rate": s2["admission_rate"],
            "r2_b_risk_inserted": s2["b_risk_inserted"],
            "r2_unfulfilled": s2["c_unfulfilled_rate"],
            "r3_admission_rate": s3["admission_rate"],
            "r3_b_risk_inserted": s3["b_risk_inserted"],
            "r3_b_risk_treatment_all": s3["b_risk_treatment_all"],
            "r3_risk_hat_mean": s3["risk_hat_mean_admitted"],
            "r3_c_speedup": s3["c_speedup_mean_admitted"],
            "r3_unfulfilled": s3["c_unfulfilled_rate"],
            "r3_optimism": s3["pred_optimism_admitted"],
            "r3_mean_eligible": s3["mean_eligible"],
            "r3_reject_b_risk": s3["reject_b_risk"],
            "r3_reject_c_saving": s3["reject_c_saving"],
            "r3_reject_mixed": s3["reject_mixed"],
            "r2_feasible": (
                s2["n_admitted"] > 0 and s2["b_risk_inserted"] <= alpha
                and s2["c_speedup_mean_admitted"] >= delta
            ),
            "feasible_cell": (
                s3["n_admitted"] > 0 and s3["b_risk_inserted"] <= alpha
                and s3["c_speedup_mean_admitted"] >= delta
            ),
        }
        cells.append(cell)
        orders = r3.run_scenario(scenario=scenario, seed=seed, n_units=n_units,
                                 n_candidates=2, slack=slack, delta=delta, alpha=alpha, m=m)["orders"]
        rows.extend((cell, row) for row in orders)
    return cells, rows


def _audit(cell, row) -> str:
    return "\n".join([
        f"scenario={cell['scenario']} alpha={cell['alpha']} delta={cell['delta']} "
        f"slack={cell['slack']} unit_id={row['unit_id']}",
        f"cm=({row['cm_x']:.3f},{row['cm_y']:.3f}) cc=({row['cc_x']:.3f},{row['cc_y']:.3f}) "
        f"t_ready={row['t_ready']:.3f}",
        f"c0: A=({row['c0_a_x']:.3f},{row['c0_a_y']:.3f}) B=({row['c0_b_x']:.3f},{row['c0_b_y']:.3f}) "
        f"eta={row['c0_eta_b']:.3f} risk_hat={row['c0_risk_hat']:.4f} saving_hat={row['c0_saving_hat']:.3f} "
        f"incr_hat={row['c0_incr_hat']:.3f} elig={row['c0_eligible']} "
        f"b_treat={row['c0_b_treat_arrival']:.3f} b_risk_treat={row['c0_b_risk_treat']:.3f}",
        f"c1: A=({row['c1_a_x']:.3f},{row['c1_a_y']:.3f}) B=({row['c1_b_x']:.3f},{row['c1_b_y']:.3f}) "
        f"eta={row['c1_eta_b']:.3f} risk_hat={row['c1_risk_hat']:.4f} saving_hat={row['c1_saving_hat']:.3f} "
        f"incr_hat={row['c1_incr_hat']:.3f} elig={row['c1_eligible']} "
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
        if not row["admitted"] and row["rejection_reason"] == "b_risk" and fail is None:
            fail = (cell, row)
        if row["admitted"] and row["unfulfilled"] == 1.0 and unfulfilled is None:
            unfulfilled = (cell, row)
    return feasible, fail, unfulfilled


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=Path(__file__).with_name("r3_mc_prediction_unit.py"))
    parser.add_argument("--r2", type=Path, default=Path(__file__).with_name("r2_selection_unit.py"))
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--units", type=int, default=240)
    parser.add_argument("--m", type=int, default=200)
    parser.add_argument("--csv", type=Path, default=Path(__file__).with_name("r3_adversarial_results.csv"))
    args = parser.parse_args()
    r3 = _load(args.module, "r3_mc_prediction_unit")
    r2 = _load(args.r2, "r2_selection_unit")
    cells, rows = sweep(r3, r2, seed=args.seed, n_units=args.units, m=args.m)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=args.csv.parent,
                            prefix=".r3-adversarial-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=list(cells[0]))
        writer.writeheader()
        writer.writerows(cells)
    temporary.replace(args.csv)
    feasible_cells = [c for c in cells if c["feasible_cell"]]
    r2_feasible = [c for c in cells if c["r2_feasible"]]
    print(f"grid_cells={len(cells)} r3_feasible={len(feasible_cells)} r2_feasible={len(r2_feasible)} units={len(rows)}")
    # 核心归因：R2 失败而 R3 通过的格点（MC 修好的）；R3 仍失败的
    fixed = [c for c in cells if not c["r2_feasible"] and c["feasible_cell"]]
    still_fail = [c for c in cells if not c["feasible_cell"]]
    newly_fail = [c for c in cells if c["r2_feasible"] and not c["feasible_cell"]]
    print(f"MC 修好的格点（R2 失败→R3 可行）={len(fixed)}；R3 仍失败={len(still_fail)}；"
          f"R2 可行但 R3 失败={len(newly_fail)}")
    if still_fail:
        by_key = {}
        for c in still_fail:
            by_key.setdefault((c["scenario"], c["alpha"], c["slack"]), 0)
            by_key[(c["scenario"], c["alpha"], c["slack"])] += 1
        print("R3 失败格点分布（scenario, alpha, slack -> 计数）:")
        for (sc, a, sl), n in sorted(by_key.items()):
            print(f"  {sc:14s} alpha={a} slack={sl} -> {n}")
    feasible, fail, unfulfilled = find_examples(rows)
    print("--- 可行例（准入、实际兑现、所选 B 未逾期） ---")
    print(_audit(*feasible) if feasible else "未找到")
    print("--- 主动失败例（B 风险约束拒绝） ---")
    print(_audit(*fail) if fail else "未找到")
    print("--- 未兑现例（准入但实际提速 < delta） ---")
    print(_audit(*unfulfilled) if unfulfilled else "未找到")


if __name__ == "__main__":
    main()
