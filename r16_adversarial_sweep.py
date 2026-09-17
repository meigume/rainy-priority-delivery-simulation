"""R16 对抗扫描：进池资格结论的鲁棒性检验。

三个部分（输出全部 [O]；变体设计为 [S]）：

1. R15 vs R16 系统对比：seed {20260909, 20260910, 20260911} ×
   {low_peak, medium_peak, high_peak} × T ∈ {4, 6, 8}——
   每格跑 R16(elig=True) 与 R15(elig=False，同一代码路径)，
   统计"R16 净提速更优"的格点比例；主张 A："资格过滤系统性改善
   低载（少交税）"；主张 B："high_peak 救援丢失是普遍现象还是
   单 seed 轨迹噪声"。
2. delta 跨 seed 确认：{low_peak, medium_peak} × T=6 ×
   delta ∈ {0.5, 1.0} × 3 seed——主张 C："delta 微调无效"是否
   跨 seed 成立（首评提速为负，松门槛够不到）。
3. no_candidate 被救率：R15（elig=False）语义下，entry_reason ==
   "no_candidate" 进池的 C 有多少最终被插入——若接近 0，则资格
   过滤的取舍（放弃它们）代价可忽略；若显著 >0，则过滤有损失。
"""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile

SEEDS = (20260909, 20260910, 20260911)
SCEN_SEL = ("low_peak", "medium_peak", "high_peak")
T_SWEEP = (4.0, 6.0, 8.0)


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _run(module, scenario, seed, t, delta=1.0, elig=True):
    r = module.run_scenario(
        scenario=scenario, seed=seed, n_riders=module.N_RIDERS,
        slack=module.SLACK, delta=delta, alpha=0.10, m=module.M_DEFAULT,
        detour_cap=module.A_DETOUR_CAP_DEFAULT, eta_mode="dynamic",
        prep_max=module.PREP_MAX_DEFAULT, demand_rain=module.DEMAND_RAIN_DEFAULT,
        supply_rain=module.SUPPLY_RAIN_DEFAULT, nc_max=module.NC_MAX_DEFAULT,
        priority_fee=module.PRIORITY_FEE_DEFAULT,
        elasticity=module.DEMAND_ELASTICITY_DEFAULT,
        wait_timeout=t, pool_eligibility=elig)
    sm = r["summary"]
    st = sm["treatment"]
    reasons = Counter()
    entry = Counter()
    saved_noc = 0
    for row in r["orders"]:
        if row["kind"] != "C":
            continue
        if row["inserted"]:
            reasons["inserted"] += 1
        else:
            reasons[row["reject_reason"]] += 1
        if row["entry_reason"]:
            entry[row["entry_reason"]] += 1
            if row["entry_reason"] == "no_candidate" and row["inserted"]:
                saved_noc += 1
    return {
        "scenario": sm["scenario"], "seed": seed, "T": t, "delta": delta,
        "elig": elig,
        "insertion_rate": sm["insertion_rate"],
        "c_speedup_mean": sm["c_speedup_mean"],
        "b_eta0_risk_treat": sm["b_eta0_risk_treat"],
        "n_c_windowed": st["n_c_windowed"],
        "no_candidate": reasons["no_candidate"], "c_saving": reasons["c_saving"],
        "b_risk": reasons["b_risk"], "inserted": reasons["inserted"],
        "entry_noc": entry["no_candidate"], "entry_csav": entry["c_saving"],
        "entry_brisk": entry["b_risk"],
        "saved_noc": saved_noc,
    }


def main() -> int:
    module = _load("r16_pool_eligibility", "r16_pool_eligibility.py")
    rows = []

    print("== part 1: R15 vs R16 systematic ==")
    better = 0
    total = 0
    for seed in SEEDS:
        for sc_name in SCEN_SEL:
            scenario = next(s for s in module.SCENARIOS if s.name == sc_name)
            for t in T_SWEEP:
                r15 = _run(module, scenario, seed, t, elig=False)
                r16 = _run(module, scenario, seed, t, elig=True)
                rows += [r15, r16]
                total += 1
                better += 1 if r16["c_speedup_mean"] > r15["c_speedup_mean"] else 0
                print(f"  {sc_name:<14} seed={seed} T={t:.0f}: "
                      f"R15 spd={r15['c_speedup_mean']:+.1f}({r15['insertion_rate']*100:.0f}%) "
                      f"-> R16 spd={r16['c_speedup_mean']:+.1f}({r16['insertion_rate']*100:.0f}%) "
                      f"win {r15['n_c_windowed']}->{r16['n_c_windowed']}")
    print(f"  R16 净提速更优格点: {better}/{total}")
    # high_peak 专属
    hp_better = sum(1 for r in rows if r["scenario"] == "high_peak" and r["elig"]
                    and r["c_speedup_mean"] > next(
                        x["c_speedup_mean"] for x in rows
                        if x["scenario"] == "high_peak" and x["seed"] == r["seed"]
                        and x["T"] == r["T"] and not x["elig"]))
    hp_total = sum(1 for r in rows if r["scenario"] == "high_peak" and r["elig"])
    print(f"  high_peak R16 更优: {hp_better}/{hp_total}")

    print("== part 2: delta across seeds ==")
    for seed in SEEDS:
        for sc_name in ("low_peak", "medium_peak"):
            scenario = next(s for s in module.SCENARIOS if s.name == sc_name)
            for delta in (0.5, 1.0):
                row = _run(module, scenario, seed, 6.0, delta=delta, elig=True)
                rows.append(row)
                print(f"  {sc_name} seed={seed} d={delta:.1f}: "
                      f"ins={row['insertion_rate']*100:.1f}% spd={row['c_speedup_mean']:+.2f} "
                      f"csav={row['c_saving']}")

    print("== part 3: no_candidate salvage rate (R15 semantics) ==")
    for scenario in module.SCENARIOS:
        for seed in SEEDS:
            row = _run(module, scenario, seed, 6.0, elig=False)
            rows.append(row)
    for sc_name in [s.name for s in module.SCENARIOS]:
        sub = [r for r in rows if r["scenario"] == sc_name and not r["elig"]
               and r["T"] == 6.0 and r["seed"] in SEEDS]
        total_noc = sum(r["entry_noc"] for r in sub)
        saved = sum(r["saved_noc"] for r in sub)
        print(f"  {sc_name:<15} no_candidate 进池={total_noc:>3} 被救={saved:>2} "
              f"被救率={saved / total_noc if total_noc else 0:.1%}")

    fields = list(dict.fromkeys(["scenario", "seed", "T", "delta", "elig",
                                 "insertion_rate", "c_speedup_mean",
                                 "b_eta0_risk_treat", "n_c_windowed",
                                 "no_candidate", "c_saving", "b_risk", "inserted",
                                 "entry_noc", "entry_csav", "entry_brisk", "saved_noc"]))
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=Path("."),
                            prefix=".r16-adv-", suffix=".tmp", delete=False) as handle:
        temp = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fields})
    temp.replace("r16_adversarial_results.csv")
    json.dump({"rows": rows}, open("r16_adversarial_results.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=float)
    print("saved r16_adversarial_results.csv / .json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
