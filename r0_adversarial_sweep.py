"""R0 对抗网格：确定性几何域内的边界扫描与示例。

网格：6 情景 × SLACK∈{5,10,15,20} 分钟 × delta∈{0.5,1.0,2.0} 分钟，
固定 seed。单元格可行定义：至少一个单元同时满足 B 不破线且 C 提速达标
（确定性世界，feasible_rate > 0 即可行）。

另输出审计示例（全字段）：
- 可行例：两约束同时满足的单元；
- 主动失败例：B 确定性破线（b_risk 拒绝）与 C 不达标（c_saving 拒绝）；
- 双拒例：两约束同时不满足（R0 特有）。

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
    spec = importlib.util.spec_from_file_location("r0_geometry_unit", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def sweep(module, seed: int, n_units: int):
    rows, cells = [], []
    for scenario, slack, delta in itertools.product(
        module.SCENARIOS, (5.0, 10.0, 15.0, 20.0), (0.5, 1.0, 2.0)
    ):
        result = module.run_scenario(scenario=scenario, seed=seed, n_units=n_units,
                                     slack=slack, delta=delta)
        s = result["summary"]
        cell = {
            "scenario": scenario.name, "slack": slack, "delta": delta,
            "n_units": s["n_units"], "n_feasible": s["n_feasible"],
            "feasible_rate": s["feasible_rate"],
            "b_risk_rate": s["b_risk_rate"],
            "reject_b_risk": s["reject_b_risk"],
            "reject_c_saving": s["reject_c_saving"],
            "reject_both": s["reject_both"],
            "speedup_mean_feasible": s["speedup_mean_feasible"],
            "speedup_p50": s["speedup_p50"],
            "slack_used_p50": s["slack_used_p50"],
            "slack_used_p95": s["slack_used_p95"],
            "detour_excess_km_mean": s["detour_excess_km_mean"],
            "feasible_cell": s["n_feasible"] > 0,
        }
        cells.append(cell)
        rows.extend((cell, row) for row in result["orders"])
    return cells, rows


def _audit(cell, row) -> str:
    return "\n".join([
        f"scenario={cell['scenario']} slack={cell['slack']} delta={cell['delta']} "
        f"unit_id={row['unit_id']}",
        f"cm=({row['cm_x']:.3f},{row['cm_y']:.3f}) cc=({row['cc_x']:.3f},{row['cc_y']:.3f}) "
        f"A=({row['a_x']:.3f},{row['a_y']:.3f}) B=({row['b_x']:.3f},{row['b_y']:.3f}) "
        f"t_ready={row['t_ready']:.3f}",
        f"km: a_cm={row['km_a_cm']:.3f} cm_cc={row['km_cm_cc']:.3f} "
        f"cc_b={row['km_cc_b']:.3f} a_b={row['km_a_b']:.3f} "
        f"detour_excess={row['detour_excess_km']:.3f} km",
        f"eta_b={row['eta_b']:.3f} t_b_base={row['t_b_base']:.3f} "
        f"t_b_treat={row['t_b_treat']:.3f} slack_used={row['slack_used']:.3f} "
        f"b_risk={row['b_risk']:.3f} waiting={row['waiting_min']:.3f}",
        f"C: base={row['c_base_arrival']:.3f} treat={row['c_treat_arrival']:.3f} "
        f"speedup={row['speedup']:.3f} server_chosen={row['server_chosen']}",
        f"feasible={row['feasible']} rejection_reason={row['rejection_reason']}",
    ])


def find_examples(rows):
    feasible = fail_b = fail_c = fail_both = None
    for cell, row in rows:
        if row["feasible"] and feasible is None:
            feasible = (cell, row)
        elif not row["feasible"]:
            if row["rejection_reason"] == "b_risk" and fail_b is None:
                fail_b = (cell, row)
            elif row["rejection_reason"] == "c_saving" and fail_c is None:
                fail_c = (cell, row)
            elif row["rejection_reason"] == "both" and fail_both is None:
                fail_both = (cell, row)
    return feasible, fail_b, fail_c, fail_both


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=Path(__file__).with_name("r0_geometry_unit.py"))
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--units", type=int, default=240)
    parser.add_argument("--csv", type=Path, default=Path(__file__).with_name("r0_adversarial_results.csv"))
    args = parser.parse_args()
    module = _load(args.module)
    cells, rows = sweep(module, seed=args.seed, n_units=args.units)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=args.csv.parent,
                            prefix=".r0-adversarial-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=list(cells[0]))
        writer.writeheader()
        writer.writerows(cells)
    temporary.replace(args.csv)
    feasible_cells = [c for c in cells if c["feasible_cell"]]
    print(f"grid_cells={len(cells)} feasible_cells={len(feasible_cells)} units={len(rows)}")
    no_geometric_space = [c for c in cells if c["feasible_rate"] == 0.0]
    print(f"cells_with_zero_feasible={len(no_geometric_space)}")
    feasible, fail_b, fail_c, fail_both = find_examples(rows)
    print("--- 可行例（两约束同时满足） ---")
    print(_audit(*feasible) if feasible else "未找到")
    print("--- 主动失败例（B 确定性破线） ---")
    print(_audit(*fail_b) if fail_b else "未找到")
    print("--- 失败例（C 不达标） ---")
    print(_audit(*fail_c) if fail_c else "未找到")
    print("--- 双拒例（两约束同时不满足） ---")
    print(_audit(*fail_both) if fail_both else "未找到")


if __name__ == "__main__":
    main()
