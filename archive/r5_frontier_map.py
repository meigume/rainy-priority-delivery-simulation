"""V5 可行域边界图：负载 × 雨天 × 风险标准的系统层扫描。

复用 R4 系统流模型（r4_system_simulation.py，模型规格不变），
把系统负载作为主扫描轴（蓝图 V5 的 x 轴）：

- x 轴：λ（订单到达强度），并报告负载率 = λ × E[任务时长] / N_RIDERS，
  其中 E[任务时长] ≈ 2 × 0.5214·L / V0 × E_mult（[S] 解析近似，
  与 R4 参数一致）。
- 分层：6 情景（雨 × 峰，峰期只改 λ 默认，V5 直接扫 λ）×
  alpha∈{1%,5%,10%} × delta∈{0.5,1,2} 分钟。
- 区域分类（每格点，互斥）：
    reject            无插单发生（全部被拒或无候选）
    b_risk_break      处理世界 B 风险 > alpha（附 baseline 是否已破
                       ——区分"承诺崩溃"与"插单引起"）
    low_fulfillment   准入但 C 未兑现率 > 10%
    feasible          可行且兑现（C 均值提速 >= delta）
- 输出：r5_frontier_map.csv（逐格点）+ 文本边界表（stdout）。
- 稳定性：关键格点 3 seed 分类复核（--stability 模式）。

V5 是分析层：不改变 R4 模型；结论只能随 R4 的版本元组与本扫描协议
被复现。示例与失败区域全部保留。
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

LAM_GRID = (0.15, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0)  # [S] 到达强度扫描档
ALPHA_GRID = (0.01, 0.05, 0.10)
DELTA_GRID = (0.5, 1.0, 2.0)
UNFULFILLED_THRESHOLD = 0.10  # [S] "低兑现"阈值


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


def classify(summary: dict, alpha: float, delta: float, unfulfilled_threshold: float) -> tuple[str, bool]:
    """返回 (region, baseline_break)。region 互斥分类。"""
    s = summary
    t, b = s["treatment"], s["baseline"]
    if t["n_inserted"] == 0:
        return "reject", False
    baseline_break = b["b_risk"] > alpha
    if t["b_risk"] > alpha:
        return "b_risk_break", baseline_break
    if s["c_unfulfilled_rate"] > unfulfilled_threshold:
        return "low_fulfillment", baseline_break
    if s["c_speedup_mean"] >= delta:
        return "feasible", baseline_break
    return "low_fulfillment", baseline_break


def load_rate(module, sev: float, lam: float, n_riders: int) -> float:
    """负载率 = λ × E[任务时长] / N；E[任务] ≈ 2×平均距离/V0×E_mult。"""
    avg_dist = 0.5214 * module.L  # [S] 均匀方形两点平均距离近似
    em = 1.0 + sev * (module.TAIL_A + module.TAIL_B * 0.5)
    task = 2.0 * avg_dist / module.V0 * em
    return lam * task / n_riders


def scan(module, seed: int, n_riders: int, m: int) -> list[dict]:
    rows = []
    for scenario in module.SCENARIOS:
        for lam in LAM_GRID:
            sc = _mk(scenario.name, scenario.rain_severity, scenario.peak, lam)
            for alpha in ALPHA_GRID:
                for delta in DELTA_GRID:
                    r = module.run_scenario(scenario=sc, seed=seed, n_riders=n_riders,
                                            slack=module.SLACK, delta=delta, alpha=alpha, m=m)
                    s = r["summary"]
                    region, baseline_break = classify(s, alpha, delta, UNFULFILLED_THRESHOLD)
                    rows.append({
                        "scenario": scenario.name, "rain": scenario.rain,
                        "peak": scenario.peak, "lam": lam,
                        "load_rate": round(load_rate(module, scenario.rain_severity, lam, n_riders), 3),
                        "alpha": alpha, "delta": delta,
                        "n_orders": s["baseline"]["n_orders"],
                        "insertion_rate": s["insertion_rate"],
                        "b_risk_baseline": s["baseline"]["b_risk"],
                        "b_risk_treatment": s["treatment"]["b_risk"],
                        "b_risk_baseline_break": baseline_break,
                        "c_speedup_mean": s["c_speedup_mean"],
                        "c_unfulfilled_rate": s["c_unfulfilled_rate"],
                        "sys_total_delta": s["sys_total_delta"],
                        "region": region,
                    })
    return rows


def print_frontier(rows: list[dict], module, n_riders: int) -> None:
    """文本边界表：每情景一个 λ × alpha 分类矩阵（delta=1.0 主表）。"""
    print("=== V5 边界表（delta=1.0 分钟；区域：F=可行且兑现 L=低兑现 R=拒绝 B=B风险失控） ===")
    for scenario in module.SCENARIOS:
        print(f"\n--- {scenario.name}（雨={scenario.rain}, 峰={scenario.peak}） ---")
        print(f"{'负载(λ)':>10s} {'负载率':>6s} | " + " | ".join(f"a={a:.0%}" for a in ALPHA_GRID))
        for lam in LAM_GRID:
            lr = load_rate(module, scenario.rain_severity, lam, n_riders)
            cells = []
            for alpha in ALPHA_GRID:
                match = [r for r in rows if r["scenario"] == scenario.name and r["lam"] == lam
                         and abs(r["alpha"] - alpha) < 1e-9 and abs(r["delta"] - 1.0) < 1e-9]
                if not match:
                    cells.append("?")
                    continue
                r = match[0]
                tag = {"feasible": "F", "low_fulfillment": "L", "reject": "R",
                       "b_risk_break": "B"}[r["region"]]
                cells.append(tag)
            print(f"{lam:>8.2f} {lr:>6.2f} | " + " | ".join(f"{c:>6s}" for c in cells))


def stability_check(module, seed_extra: tuple[int, ...], n_riders: int, m: int) -> None:
    """关键格点 3 seed 分类稳定性：每区域取主扫描中的代表格点复核。"""
    main_seed = 20260909
    rows = scan(module, main_seed, n_riders, m)
    reps = {}
    for r in rows:
        reps.setdefault(r["region"], r)
    print(f"稳定性复核：{len(reps)} 个区域代表格点 × 3 seed")
    for region, rep in reps.items():
        labels = []
        for seed in seed_extra:
            sc = _mk(rep["scenario"], 0.35 if "medium" in rep["scenario"] else
                     (0.70 if "high" in rep["scenario"] else 0.05),
                     "peak" in rep["scenario"], rep["lam"])
            r = module.run_scenario(scenario=sc, seed=seed, n_riders=n_riders,
                                    slack=module.SLACK, delta=rep["delta"],
                                    alpha=rep["alpha"], m=m)
            r2, _ = classify(r["summary"], rep["alpha"], rep["delta"], UNFULFILLED_THRESHOLD)
            labels.append(r2)
        stable = all(x == region for x in labels)
        print(f"  {region:16s} 主分类={region} 复核={labels} {'稳定' if stable else '不稳定'}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=Path(__file__).with_name("r4_system_simulation.py"))
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--riders", type=int, default=12)
    parser.add_argument("--m", type=int, default=100)
    parser.add_argument("--csv", type=Path, default=Path(__file__).with_name("r5_frontier_map.csv"))
    parser.add_argument("--stability", action="store_true",
                        help="关键格点 3 seed 分类复核（不写 CSV）")
    args = parser.parse_args()
    module = _load(args.module, "r4_system_simulation")
    if args.stability:
        stability_check(module, (20260910, 20260911), args.riders, args.m)
        return
    rows = scan(module, args.seed, args.riders, args.m)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=args.csv.parent,
                            prefix=".r5-frontier-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(args.csv)
    from collections import Counter
    counts = Counter(r["region"] for r in rows)
    print(f"grid_cells={len(rows)} 区域分布: " +
          ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    print_frontier(rows, module, args.riders)
    print("\ndelta 敏感性（delta 从 0.5→2.0 时区域变化的格点数）:")
    changes = 0
    for r in rows:
        for other in rows:
            if (r["scenario"], r["lam"], r["alpha"]) == (other["scenario"], other["lam"], other["alpha"]) \
                    and r["delta"] != other["delta"] and r["region"] != other["region"]:
                changes += 1
                break
    print(f"  {changes} / {len(rows)} 格点在 delta 变化时区域改变")


if __name__ == "__main__":
    main()
