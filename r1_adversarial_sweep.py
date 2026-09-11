"""R1 对抗网格：随机路况域内的边界扫描与示例。

网格：6 情景 × alpha∈{1%,5%,10%} × delta∈{0.5,1,2} 分钟 ×
slack∈{5,10,15,20} 分钟，固定 seed。单元格可行定义（与 V2 一致）：
    n_admitted > 0 且 b_risk_inserted <= alpha 且 c_speedup_mean_admitted >= delta。

另输出三个审计示例（全字段）：
- 可行例：准入、实际 C 提速 >= delta、所选 B 实际未逾期；
- 主动失败例：被 B 风险约束拒绝；
- 未兑现例：准入但实际 C 提速 < delta（R1 第一次出现预测/实际裂缝）。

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
    spec = importlib.util.spec_from_file_location("r1_stochastic_unit", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def sweep(module, seed: int, n_units: int):
    rows, cells = [], []
    for scenario, alpha, delta, slack in itertools.product(
        module.SCENARIOS, (0.01, 0.05, 0.10), (0.5, 1.0, 2.0), (5.0, 10.0, 15.0, 20.0)
    ):
        result = module.run_scenario(scenario=scenario, seed=seed, n_units=n_units,
                                     slack=slack, delta=delta, alpha=alpha)
        s = result["summary"]
        cell = {
            "scenario": scenario.name, "alpha": alpha, "delta": delta, "slack": slack,
            "n_units": s["n_units"], "n_admitted": s["n_admitted"],
            "admission_rate": s["admission_rate"],
            "b_risk_base_rate": s["b_risk_base_rate"],
            "b_risk_treat_rate": s["b_risk_treat_rate"],
            "b_risk_inserted": s["b_risk_inserted"],
            "c_speedup_mean_admitted": s["c_speedup_mean_admitted"],
            "c_unfulfilled_rate": s["c_unfulfilled_rate"],
            "pred_optimism_admitted": s["pred_optimism_admitted"],
            "reject_b_risk": s["reject_b_risk"],
            "reject_c_saving": s["reject_c_saving"],
            "reject_both": s["reject_both"],
            "feasible_cell": (
                s["n_admitted"] > 0
                and s["b_risk_inserted"] <= alpha
                and s["c_speedup_mean_admitted"] >= delta
            ),
        }
        cells.append(cell)
        rows.extend((cell, row) for row in result["orders"])
    return cells, rows


def _audit(cell, row) -> str:
    return "\n".join([
        f"scenario={cell['scenario']} alpha={cell['alpha']} delta={cell['delta']} "
        f"slack={cell['slack']} unit_id={row['unit_id']}",
        f"cm=({row['cm_x']:.3f},{row['cm_y']:.3f}) cc=({row['cc_x']:.3f},{row['cc_y']:.3f}) "
        f"A=({row['a_x']:.3f},{row['a_y']:.3f}) B=({row['b_x']:.3f},{row['b_y']:.3f}) "
        f"t_ready={row['t_ready']:.3f}",
        f"u: ab={row['u_ab']:.3f} am={row['u_am']:.3f} mc={row['u_mc']:.3f} "
        f"detour_excess={row['detour_excess_km']:.3f} km",
        f"eta_b={row['eta_b']:.3f} pred_risk={row['pred_risk']:.3f} "
        f"pred_saving={row['pred_saving']:.3f}",
        f"act: b_base={row['t_b_base_act']:.3f} b_treat={row['t_b_treat_act']:.3f} "
        f"c_base={row['c_base_act']:.3f} c_treat={row['c_treat_act']:.3f} "
        f"speedup={row['speedup_actual']:.3f} slack_used={row['slack_used_act']:.3f}",
        f"b_risk_base={row['b_risk_base']:.3f} b_risk_treat={row['b_risk_treat']:.3f} "
        f"admitted={row['admitted']} unfulfilled={row['unfulfilled']:.3f} "
        f"rejection_reason={row['rejection_reason']}",
    ])


def find_examples(rows):
    feasible = fail_b = unfulfilled = None
    for cell, row in rows:
        if row["admitted"] and row["speedup_actual"] >= cell["delta"] \
                and row["b_risk_treat"] == 0.0 and feasible is None:
            feasible = (cell, row)
        if not row["admitted"] and row["rejection_reason"] == "b_risk" and fail_b is None:
            fail_b = (cell, row)
        if row["admitted"] and row["unfulfilled"] == 1.0 and unfulfilled is None:
            unfulfilled = (cell, row)
    return feasible, fail_b, unfulfilled


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=Path(__file__).with_name("r1_stochastic_unit.py"))
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--units", type=int, default=240)
    parser.add_argument("--csv", type=Path, default=Path(__file__).with_name("r1_adversarial_results.csv"))
    args = parser.parse_args()
    module = _load(args.module)
    cells, rows = sweep(module, seed=args.seed, n_units=args.units)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=args.csv.parent,
                            prefix=".r1-adversarial-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=list(cells[0]))
        writer.writeheader()
        writer.writerows(cells)
    temporary.replace(args.csv)
    feasible_cells = [c for c in cells if c["feasible_cell"]]
    print(f"grid_cells={len(cells)} feasible_cells={len(feasible_cells)} units={len(rows)}")
    fail_cells = [c for c in cells if not c["feasible_cell"]]
    if fail_cells:
        by_key = {}
        for c in fail_cells:
            by_key.setdefault((c["scenario"], c["alpha"], c["slack"]), []).append(c["delta"])
        print(f"failed_cells={len(fail_cells)} 分布（scenario, alpha, slack -> deltas）:")
        for (sc, a, sl), ds in sorted(by_key.items()):
            print(f"  {sc:14s} alpha={a} slack={sl} -> delta={sorted(ds)}")
    feasible, fail_b, unfulfilled = find_examples(rows)
    print("--- 可行例（准入、实际兑现、所选 B 未逾期） ---")
    print(_audit(*feasible) if feasible else "未找到")
    print("--- 主动失败例（B 风险约束拒绝） ---")
    print(_audit(*fail_b) if fail_b else "未找到")
    print("--- 未兑现例（准入但实际提速 < delta） ---")
    print(_audit(*unfulfilled) if unfulfilled else "未找到")


if __name__ == "__main__":
    main()
