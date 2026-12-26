"""R7 对抗网格：制度与报酬的系统层归因。

网格：6 情景 × 制度{dispatch, grab, ban} × alpha∈{1%,5%,10%}
× CAP∈{10,20,∞}（delta=1.0），固定 seed。核心归因问题：

1. 制度差异：dispatch vs grab 在哪些格点产生不同结果（合格候选池
   大小决定"谁选"是否重要）；
2. 骑手收益：插单对骑手单位在线净收入的影响（处理 vs 基准）；
3. 平台利润：优先费能否覆盖插单补偿与 B 延误补偿（Δ 符号）。

可行性格点（dispatch）：n_inserted > 0 且 treatment.b_risk <= alpha
且 c_speedup_mean >= delta。
示例：插单可行例（含收入明细）、平台亏损格点例、A 拒绝例。
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import itertools
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

CAPS = (10.0, 20.0, float("inf"))


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def sweep(module, seed: int, n_riders: int, m: int):
    cells, rows = [], []
    for scenario, inst, alpha, cap in itertools.product(
        module.SCENARIOS, module.INSTITUTIONS, (0.01, 0.05, 0.10), CAPS
    ):
        r = module.run_scenario(scenario=scenario, seed=seed, n_riders=n_riders,
                                slack=module.SLACK, delta=1.0, alpha=alpha, m=m,
                                detour_cap=cap, institution=inst)
        s = r["summary"]
        b, t = s["baseline"], s["treatment"]
        cell = {
            "scenario": scenario.name, "institution": inst, "alpha": alpha, "cap": cap,
            "n_orders": b["n_orders"], "n_inserted": t["n_inserted"],
            "insertion_rate": s["insertion_rate"],
            "b_risk_baseline": b["b_risk"], "b_risk_treatment": t["b_risk"],
            "c_speedup_mean": s["c_speedup_mean"],
            "c_unfulfilled_rate": s["c_unfulfilled_rate"],
            "sys_total_delta": s["sys_total_delta"],
            "rider_hourly_base": b["rider_net_hourly_mean"],
            "rider_hourly_treat": t["rider_net_hourly_mean"],
            "rider_hourly_delta": s["rider_hourly_delta"],
            "platform_profit_delta": s["platform_profit_delta"],
            "platform_in": t["platform_in"], "platform_out": t["platform_out"],
            "feasible_cell": (
                t["n_inserted"] > 0 and t["b_risk"] <= alpha
                and s["c_speedup_mean"] >= 1.0
            ),
        }
        cells.append(cell)
        rows.extend((cell, row) for row in r["orders"])
    return cells, rows


def _audit(cell, row) -> str:
    return "\n".join([
        f"scenario={cell['scenario']} inst={cell['institution']} alpha={cell['alpha']} "
        f"cap={cell['cap']} order_id={row['order_id']} kind={row['kind']}",
        f"rider={row['rider']} inserted={row['inserted']} reject={row['reject_reason']}",
        f"delivered={row['delivered_at']:.1f} baseline={row['baseline_delivered']:.1f} "
        f"order_km={row['order_km']:.2f} rider_income={row['rider_income']:.2f} "
        f"b_comp={row['b_comp']:.2f}",
        f"A 负担: detour_km={row['insert_detour_km']} detour_min={row['insert_detour_min']}",
    ])


def find_examples(rows):
    feasible = refused = None
    for cell, row in rows:
        if row["kind"] == "C" and row["inserted"] and row["delivered_at"] < 1e12 \
                and row["baseline_delivered"] < 1e12 \
                and row["baseline_delivered"] - row["delivered_at"] >= 1.0 \
                and feasible is None:
            feasible = (cell, row)
        if row["kind"] == "C" and row["reject_reason"] == "rider_refused" and refused is None:
            refused = (cell, row)
    return feasible, refused


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=Path(__file__).with_name("r7_compensation_institutions.py"))
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--riders", type=int, default=12)
    parser.add_argument("--m", type=int, default=100)
    parser.add_argument("--csv", type=Path, default=Path(__file__).with_name("r7_adversarial_results.csv"))
    args = parser.parse_args()
    module = _load(args.module, "r7_compensation_institutions")
    cells, rows = sweep(module, seed=args.seed, n_riders=args.riders, m=args.m)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=args.csv.parent,
                            prefix=".r7-adversarial-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=list(cells[0]))
        writer.writeheader()
        writer.writerows(cells)
    temporary.replace(args.csv)
    feasible = [c for c in cells if c["feasible_cell"]]
    print(f"grid_cells={len(cells)} feasible_cells(dispatch)={len([c for c in feasible if c['institution']=='dispatch'])} units={len(rows)}")
    # 制度差异：dispatch vs grab 的插单率差异
    diffs = 0
    by_key = {}
    for c in cells:
        by_key.setdefault((c["scenario"], c["alpha"], c["cap"]), {})[c["institution"]] = c
    for k, v in by_key.items():
        if "dispatch" in v and "grab" in v and abs(v["dispatch"]["insertion_rate"] - v["grab"]["insertion_rate"]) > 1e-6:
            diffs += 1
    print(f"dispatch vs grab 插单率不同的格点数：{diffs} / {len(by_key)}")
    # 平台亏损格点（dispatch, alpha=10%, CAP=20）
    losses = [c for c in by_key.values() if c.get("dispatch")
              and c["dispatch"]["platform_profit_delta"] < -1e-6]
    print(f"平台利润 Δ<0 的格点数（dispatch）：{len(losses)} / {len(by_key)}")
    print("--- 制度归因表（medium_offpeak, alpha=10%, CAP=20） ---")
    print(f"{'制度':>10s} {'插单率':>6s} {'C提速':>6s} {'B风险Δ':>7s} {'骑手时薪Δ':>8s} {'平台利润Δ':>8s}")
    for inst in module.INSTITUTIONS:
        c = by_key[("medium_offpeak", 0.10, 20.0)][inst]
        print(f"{inst:>10s} {c['insertion_rate']:>6.3f} {c['c_speedup_mean']:>6.2f} "
              f"{c['b_risk_treatment'] - c['b_risk_baseline']:>+7.4f} "
              f"{c['rider_hourly_delta']:>+8.2f} {c['platform_profit_delta']:>+8.1f}")
    feasible_ex, refused = find_examples(rows)
    print("--- 插单可行例（含收入） ---")
    print(_audit(*feasible_ex) if feasible_ex else "未找到")
    print("--- A 拒绝例 ---")
    print(_audit(*refused) if refused else "未找到")


if __name__ == "__main__":
    main()
