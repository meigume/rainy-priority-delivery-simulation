"""R6 对抗网格：拒绝权（A_DETOUR_CAP）的系统层归因。

网格：6 情景 × CAP∈{5,10,15,20,inf} 分钟 × alpha∈{1%,5%,10%}
（slack=10、delta=1.0），固定 seed。核心归因问题：
**拒绝权如何改变可行带？**——插单率、拒绝率、C 提速、B 风险、
A 负担随 CAP 的变化（CAP=inf 即 R4 的无拒绝基线）。

单元格可行定义（与系统层口径一致）：
    n_inserted > 0 且 treatment.b_risk <= alpha 且 c_speedup_mean >= delta。

另输出三个审计示例：插单可行例（含 A 负担明细）、rider_refused 拒绝例、
未兑现例。示例只是 [O] 观察，不挑 seed、不删失败。
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import itertools
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

CAPS = (5.0, 10.0, 15.0, 20.0, float("inf"))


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
    for scenario, cap, alpha in itertools.product(
        module.SCENARIOS, CAPS, (0.01, 0.05, 0.10)
    ):
        r = module.run_scenario(scenario=scenario, seed=seed, n_riders=n_riders,
                                slack=module.SLACK, delta=1.0, alpha=alpha, m=m,
                                detour_cap=cap)
        s = r["summary"]
        b, t = s["baseline"], s["treatment"]
        rd = s["rider"]
        cell = {
            "scenario": scenario.name, "cap": cap, "alpha": alpha,
            "n_orders": b["n_orders"], "n_inserted": t["n_inserted"],
            "insertion_rate": s["insertion_rate"],
            "refusal_rate": s["refusal_rate"],
            "b_risk_baseline": b["b_risk"], "b_risk_treatment": t["b_risk"],
            "b_risk_delta": s["b_risk_delta"],
            "c_speedup_mean": s["c_speedup_mean"],
            "c_unfulfilled_rate": s["c_unfulfilled_rate"],
            "sys_total_delta": s["sys_total_delta"],
            "a_extra_km_p50": rd["insert_extra_km_p50"],
            "a_extra_min_p50": rd["insert_extra_min_p50"],
            "a_extra_min_p95": rd["insert_extra_min_p95"],
            "a_km_mean": rd["rider_km_mean"],
            "n_refusals": rd["n_refusals_total"],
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
        f"scenario={cell['scenario']} cap={cell['cap']} alpha={cell['alpha']} "
        f"order_id={row['order_id']} kind={row['kind']} arrival={row['arrival']:.1f}",
        f"rider={row['rider']} inserted={row['inserted']} reject={row['reject_reason']}",
        f"eta={row['eta']:.1f} delivered={row['delivered_at']:.1f} "
        f"baseline_delivered={row['baseline_delivered']:.1f}",
        f"A 负担: detour_km={row['insert_detour_km']} detour_min={row['insert_detour_min']} "
        f"b_delay={row['insert_b_delay_min']}",
        f"legs={[(lg['kind'], round(lg['start'],1), round(lg['duration'],1), round(lg['km'],2)) for lg in row['legs']]}",
    ])


def find_examples(rows):
    feasible = refused = unfulfilled = None
    for cell, row in rows:
        if row["kind"] == "C" and row["inserted"] and row["delivered_at"] < 1e12 \
                and row["baseline_delivered"] < 1e12:
            speedup = row["baseline_delivered"] - row["delivered_at"]
            if speedup >= 1.0 and feasible is None:
                feasible = (cell, row)
            if speedup < 1.0 and unfulfilled is None:
                unfulfilled = (cell, row)
        if row["kind"] == "C" and row["reject_reason"] == "rider_refused" and refused is None:
            refused = (cell, row)
    return feasible, refused, unfulfilled


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=Path(__file__).with_name("r6_rider_burden.py"))
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--riders", type=int, default=12)
    parser.add_argument("--m", type=int, default=100)
    parser.add_argument("--csv", type=Path, default=Path(__file__).with_name("r6_adversarial_results.csv"))
    args = parser.parse_args()
    module = _load(args.module, "r6_rider_burden")
    cells, rows = sweep(module, seed=args.seed, n_riders=args.riders, m=args.m)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=args.csv.parent,
                            prefix=".r6-adversarial-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=list(cells[0]))
        writer.writeheader()
        writer.writerows(cells)
    temporary.replace(args.csv)
    feasible_cells = [c for c in cells if c["feasible_cell"]]
    print(f"grid_cells={len(cells)} feasible_cells={len(feasible_cells)} units={len(rows)}")
    # CAP 归因表：中雨非峰 × alpha=10% 的 CAP 扫描
    print("--- 拒绝权归因（medium_offpeak, alpha=10%, delta=1.0） ---")
    print(f"{'CAP':>6s} {'插单率':>6s} {'拒绝率':>6s} {'B风险Δ':>7s} {'C提速':>6s} {'A额外min p50':>10s} {'A额外km p50':>10s} {'可行':>4s}")
    for cap in CAPS:
        match = [c for c in cells if c["scenario"] == "medium_offpeak"
                 and c["cap"] == cap and abs(c["alpha"] - 0.10) < 1e-9]
        if not match:
            continue
        c = match[0]
        print(f"{cap:>6g} {c['insertion_rate']:>6.3f} {c['refusal_rate']:>6.3f} "
              f"{c['b_risk_delta']:>+7.4f} {c['c_speedup_mean']:>6.2f} "
              f"{c['a_extra_min_p50']:>10.1f} {c['a_extra_km_p50']:>10.2f} {c['feasible_cell']!s:>4s}")
    feasible, refused, unfulfilled = find_examples(rows)
    print("--- 插单可行例（含 A 负担） ---")
    print(_audit(*feasible) if feasible else "未找到")
    print("--- A 拒绝例（rider_refused） ---")
    print(_audit(*refused) if refused else "未找到")
    print("--- 未兑现例 ---")
    print(_audit(*unfulfilled) if unfulfilled else "未找到")


if __name__ == "__main__":
    main()
