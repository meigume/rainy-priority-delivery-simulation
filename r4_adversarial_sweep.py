"""R4 对抗网格：系统层边界与负载敏感性。

主网格：6 情景 × alpha∈{1%,5%,10%} × delta∈{0.5,1,2} 分钟（slack=10）。
负载敏感性：默认 alpha/delta 下 λ 四档（offpeak/peak =
{0.15/0.3, 0.2/0.4, 0.3/0.6, 0.5/1.0}）——负载是系统层的灵魂变量
（V5 的 x 轴），R4 先把它的影响画出。

单元格可行定义（与单元层口径一致）：
    n_inserted > 0 且 treatment.b_risk <= alpha 且 c_speedup_mean >= delta。

另输出三个审计示例：插单可行例、插单拒绝例、未兑现例。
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


def _mk(name: str, sev: float, peak: bool, lam: float):
    return type("S", (), {"name": name, "rain_severity": sev, "peak": peak, "lam": lam})()


def sweep(module, seed: int, n_riders: int, m: int):
    cells, rows = [], []
    for scenario, alpha, delta in itertools.product(
        module.SCENARIOS, (0.01, 0.05, 0.10), (0.5, 1.0, 2.0)
    ):
        r = module.run_scenario(scenario=scenario, seed=seed, n_riders=n_riders,
                                slack=module.SLACK, delta=delta, alpha=alpha, m=m)
        s = r["summary"]
        b, t = s["baseline"], s["treatment"]
        cell = {
            "scenario": scenario.name, "alpha": alpha, "delta": delta,
            "slack": module.SLACK, "lam": scenario.lam,
            "n_orders": b["n_orders"], "n_inserted": t["n_inserted"],
            "insertion_rate": s["insertion_rate"],
            "b_risk_baseline": b["b_risk"], "b_risk_treatment": t["b_risk"],
            "b_risk_delta": s["b_risk_delta"],
            "c_speedup_mean": s["c_speedup_mean"],
            "c_unfulfilled_rate": s["c_unfulfilled_rate"],
            "sys_total_delta": s["sys_total_delta"],
            "sys_total_mean_base": b["sys_total_mean"],
            "reject_no_candidate": s["reject_no_candidate"],
            "reject_b_risk": s["reject_b_risk"],
            "reject_c_saving": s["reject_c_saving"],
            "reject_mixed": s["reject_mixed"],
            "feasible_cell": (
                t["n_inserted"] > 0 and t["b_risk"] <= alpha
                and s["c_speedup_mean"] >= delta
            ),
        }
        cells.append(cell)
        rows.extend((cell, row) for row in r["orders"])
    return cells, rows


def load_sensitivity(module, seed: int, n_riders: int, m: int) -> list[dict]:
    out = []
    for scenario, (lo, lp) in itertools.product(
        module.SCENARIOS, ((0.15, 0.3), (0.2, 0.4), (0.3, 0.6), (0.5, 1.0))
    ):
        lam = lo if not scenario.peak else lp
        sc = _mk(scenario.name, scenario.rain_severity, scenario.peak, lam)
        r = module.run_scenario(scenario=sc, seed=seed, n_riders=n_riders,
                                slack=module.SLACK, delta=1.0, alpha=0.10, m=m)
        s = r["summary"]
        b, t = s["baseline"], s["treatment"]
        out.append({
            "scenario": scenario.name, "lam": lam,
            "n_orders": b["n_orders"], "insertion_rate": s["insertion_rate"],
            "b_risk_baseline": b["b_risk"], "b_risk_treatment": t["b_risk"],
            "b_risk_delta": s["b_risk_delta"],
            "c_speedup_mean": s["c_speedup_mean"],
            "c_unfulfilled_rate": s["c_unfulfilled_rate"],
            "sys_total_mean_base": b["sys_total_mean"],
            "sys_total_p95_base": b["sys_total_p95"],
            "sys_total_delta": s["sys_total_delta"],
        })
    return out


def _audit(cell, row) -> str:
    return "\n".join([
        f"scenario={cell['scenario']} alpha={cell['alpha']} delta={cell['delta']} "
        f"order_id={row['order_id']} kind={row['kind']} arrival={row['arrival']:.1f}",
        f"rider={row['rider']} inserted={row['inserted']} reject={row['reject_reason']}",
        f"eta={row['eta']:.1f} pickup_done={row['pickup_done']:.1f} "
        f"delivered={row['delivered_at']:.1f} baseline_delivered={row['baseline_delivered']:.1f}",
        f"legs={[(lg['kind'], round(lg['start'],1), round(lg['duration'],1)) for lg in row['legs']]}",
    ])


def find_examples(rows):
    feasible = fail = unfulfilled = None
    for cell, row in rows:
        if row["kind"] == "C" and row["inserted"] and row["delivered_at"] < 1e12 \
                and row["baseline_delivered"] < 1e12:
            speedup = row["baseline_delivered"] - row["delivered_at"]
            if speedup >= cell["delta"] and feasible is None:
                feasible = (cell, row)
            if speedup < cell["delta"] and unfulfilled is None:
                unfulfilled = (cell, row)
        if row["kind"] == "C" and not row["inserted"] and row["reject_reason"] == "b_risk" \
                and fail is None:
            fail = (cell, row)
    return feasible, fail, unfulfilled


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=Path(__file__).with_name("r4_system_simulation.py"))
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--riders", type=int, default=12)
    parser.add_argument("--m", type=int, default=100)
    parser.add_argument("--csv", type=Path, default=Path(__file__).with_name("r4_adversarial_results.csv"))
    args = parser.parse_args()
    module = _load(args.module, "r4_system_simulation")
    cells, rows = sweep(module, seed=args.seed, n_riders=args.riders, m=args.m)
    load_rows = load_sensitivity(module, seed=args.seed, n_riders=args.riders, m=args.m)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=args.csv.parent,
                            prefix=".r4-adversarial-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=list(cells[0]))
        writer.writeheader()
        writer.writerows(cells)
    temporary.replace(args.csv)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=args.csv.parent,
                            prefix=".r4-load-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=list(load_rows[0]))
        writer.writeheader()
        writer.writerows(load_rows)
    temporary.replace(Path(args.csv).with_name("r4_load_sensitivity.csv"))
    feasible_cells = [c for c in cells if c["feasible_cell"]]
    print(f"grid_cells={len(cells)} feasible_cells={len(feasible_cells)} units={len(rows)}")
    # 系统层 vs 单元层量级：C 提速分布
    spds = [c["c_speedup_mean"] for c in cells if c["n_inserted"] > 0]
    if spds:
        print(f"系统层 C 提速（有插单格点）: min={min(spds):.2f} mean={sum(spds)/len(spds):.2f} max={max(spds):.2f}")
    print("--- 负载敏感性（alpha=10%, delta=1.0） ---")
    for lr in load_rows:
        print(f"  {lr['scenario']:14s} lam={lr['lam']:.2f} n={lr['n_orders']:3d} "
              f"ins={lr['insertion_rate']:.3f} b_risk {lr['b_risk_baseline']:.3f}->{lr['b_risk_treatment']:.3f} "
              f"c_spd={lr['c_speedup_mean']:+.1f} sys {lr['sys_total_mean_base']:.0f}(d={lr['sys_total_delta']:+.1f})")
    feasible, fail, unfulfilled = find_examples(rows)
    print("--- 插单可行例（插单、兑现、B 未破线） ---")
    print(_audit(*feasible) if feasible else "未找到")
    print("--- 插单拒绝例（B 风险约束拒绝） ---")
    print(_audit(*fail) if fail else "未找到")
    print("--- 未兑现例（插单但提速 < delta） ---")
    print(_audit(*unfulfilled) if unfulfilled else "未找到")


if __name__ == "__main__":
    main()
