"""V4 重复模拟与置信区间：把 V5 窄带边界钉稳。

蓝图 V4（多 seed 置信区间），因依赖系统层模型（R4）后置于 V5 实现。
模型规格不变（复用 r4_system_simulation.py）；本脚本是统计层。

- 参数点：V5 边界带内可行格点 + 边界外对照 + alpha=1% 格点（8 个）。
- 每个参数点 N_SEEDS=200 组共同随机 seed（订单级 CRN 由 R4 保证）。
- 指标（跨 seed pooled，订单独立）：
    B 风险 = 破线 B 订单 / B 订单总数，及 95% 单侧 Wilson 上界；
    C 提速 = pooled 均值 / p5 / p95（分钟）；
    未兑现率 = 插单且提速 < delta 的 C / 插单 C；
    插单率 = 插单 C / C 订单。
- 判定"统计钉稳的可行"（每格点，协议 V4）：
    插单数 > 0 且 B 风险上界 <= alpha 且 C 提速 p5 >= delta；
    alpha=1% 只有风险上界 < 1% 才可称满足标准。
- 输出：v4_ci_results.csv（逐格点汇总）+ 判定表（stdout）。
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import math
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

N_SEEDS_DEFAULT = 200
Z_95 = 1.6448536269514722  # 标准正态 95% 单侧分位数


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


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    values = sorted(values)
    position = (len(values) - 1) * p
    lower, upper = math.floor(position), math.ceil(position)
    if lower == upper:
        return values[lower]
    weight = position - lower
    return values[lower] * (1 - weight) + values[upper] * weight


def wilson_upper(n_break: int, n: int, z: float = Z_95) -> float:
    """比例的 95% 单侧 Wilson 上界。"""
    if n == 0:
        return 0.0
    p = n_break / n
    denom = 1 + z * z / n
    center = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (center + half) / denom


# 参数点：V5 主扫描（seed 20260909）的边界带格点与对照
# (scenario, lam, alpha, delta, 说明)
POINTS = [
    ("medium_offpeak", 0.2, 0.05, 1.0, "可行带内（中雨中载）"),
    ("medium_offpeak", 0.2, 0.10, 0.5, "可行带内（中雨中载）"),
    ("high_offpeak", 0.2, 0.10, 1.0, "可行带内（大雨中载）"),
    ("medium_offpeak", 0.2, 0.01, 1.0, "alpha=1% 对照（V5: B）"),
    ("high_offpeak", 0.2, 0.01, 1.0, "alpha=1% 对照（V5: B）"),
    ("medium_offpeak", 0.3, 0.05, 1.0, "边界带右侧对照（V5: B）"),
    ("low_offpeak", 0.2, 0.05, 1.0, "低雨对照（V5: 无价值）"),
    ("high_peak", 0.4, 0.10, 1.0, "重载承诺崩溃对照（V5: B）"),
]


def run_point(module, scenario_name: str, lam: float, alpha: float, delta: float,
              n_seeds: int, n_riders: int, m: int) -> dict:
    scenario = next(s for s in module.SCENARIOS if s.name == scenario_name)
    n_b = n_b_break = 0
    n_c = n_c_ins = n_c_unful = 0
    speedups: list[float] = []
    sys_deltas: list[float] = []
    for i in range(n_seeds):
        seed = 20260909 + i
        sc = _mk(scenario.name, scenario.rain_severity, scenario.peak, lam)
        r = module.run_scenario(scenario=sc, seed=seed, n_riders=n_riders,
                                slack=module.SLACK, delta=delta, alpha=alpha, m=m)
        s = r["summary"]
        sys_deltas.append(s["sys_total_delta"])
        for row in r["orders"]:
            if row["kind"] == "B" and row["delivered_at"] < 1e12:
                n_b += 1
                if row["delivered_at"] > row["eta"] + module.SLACK:
                    n_b_break += 1
            elif row["kind"] == "C":
                n_c += 1
                if row["inserted"]:
                    n_c_ins += 1
                    if row["delivered_at"] < 1e12 and row["baseline_delivered"] < 1e12:
                        sp = row["baseline_delivered"] - row["delivered_at"]
                        speedups.append(sp)
                        if sp < delta:
                            n_c_unful += 1
    b_risk = n_b_break / n_b if n_b else 0.0
    return {
        "scenario": scenario_name, "lam": lam, "alpha": alpha, "delta": delta,
        "n_seeds": n_seeds, "n_b": n_b, "n_b_break": n_b_break,
        "b_risk": b_risk, "b_risk_upper": wilson_upper(n_b_break, n_b),
        "n_c": n_c, "n_c_inserted": n_c_ins,
        "insertion_rate": n_c_ins / n_c if n_c else 0.0,
        "c_speedup_mean": sum(speedups) / len(speedups) if speedups else 0.0,
        "c_speedup_p5": _percentile(speedups, 0.05),
        "c_speedup_p95": _percentile(speedups, 0.95),
        "c_unfulfilled_rate": n_c_unful / n_c_ins if n_c_ins else 0.0,
        "sys_total_delta_mean": sum(sys_deltas) / len(sys_deltas) if sys_deltas else 0.0,
    }


def verdict(point: dict) -> tuple[str, str]:
    """统计钉稳判定：pass / fail，附原因。"""
    if point["n_c_inserted"] == 0:
        return "fail", "无插单发生"
    if point["b_risk_upper"] > point["alpha"]:
        return "fail", f"B 风险上界 {point['b_risk_upper']:.4f} > alpha {point['alpha']}"
    if point["c_speedup_p5"] < point["delta"]:
        return "fail", f"C 提速 p5 {point['c_speedup_p5']:.2f} < delta {point['delta']}"
    return "pass", "统计钉稳可行"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=Path(__file__).with_name("r4_system_simulation.py"))
    parser.add_argument("--seeds", type=int, default=N_SEEDS_DEFAULT)
    parser.add_argument("--riders", type=int, default=12)
    parser.add_argument("--m", type=int, default=100)
    parser.add_argument("--csv", type=Path, default=Path(__file__).with_name("v4_ci_results.csv"))
    parser.add_argument("--point", action="append", dest="points",
                        help="只跑指定格点（scenario,lam,alpha,delta 逗号分隔），可重复")
    args = parser.parse_args()
    module = _load(args.module, "r4_system_simulation")
    points = []
    if args.points:
        for p in args.points:
            sc, lam, a, d = p.split(",")
            points.append((sc, float(lam), float(a), float(d), "指定"))
    else:
        points = POINTS
    rows = []
    for sc, lam, a, d, note in points:
        pt = run_point(module, sc, lam, a, d, args.seeds, args.riders, args.m)
        pt["note"] = note
        v, why = verdict(pt)
        pt["verdict"] = v
        pt["why"] = why
        rows.append(pt)
        print(f"{sc:14s} λ={lam:.2f} a={a:.0%} d={d:.1f} 插单率={pt['insertion_rate']:.3f} "
              f"B风险={pt['b_risk']:.4f}(上界{pt['b_risk_upper']:.4f}) "
              f"C提速均值={pt['c_speedup_mean']:.2f} p5={pt['c_speedup_p5']:.2f} "
              f"未兑现={pt['c_unfulfilled_rate']:.3f} 系统Δ={pt['sys_total_delta_mean']:+.2f} "
              f"→ {v}（{why}）")
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=args.csv.parent,
                            prefix=".v4-ci-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(args.csv)
    n_pass = sum(1 for r in rows if r["verdict"] == "pass")
    print(f"\n统计钉稳可行：{n_pass}/{len(rows)} 个格点（N={args.seeds} seed/格点）")


if __name__ == "__main__":
    main()
