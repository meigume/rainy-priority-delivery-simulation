"""R14 对抗扫描：窗口结论对 W 极端值/多种子/降雨弹性的鲁棒性。

三个部分（输出全部 [O]；变体设计为 [S]）：

1. W 极端值：W ∈ {15, 20} × 6 情景——"窗口处处有害"是否延续；
2. 多种子稳健性：seed {20260909, 20260910, 20260911} ×
   {low_peak, medium_peak, high_peak} × W ∈ {0, 2, 4}：
   - 关键主张 A："W≥4 使 C 净提速为负/恶化"是否跨 seed 成立；
   - 关键主张 B："medium_peak 的 W=2 是唯一亮点（提速↑、B 风险↓）"
     是否跨 seed 成立（还是单 seed 噪声）；
   - 关键主张 C："窗口不系统提升插单率"是否跨 seed 成立；
3. 与降雨弹性交互：demand_rain ∈ {0.0, 0.5} × W ∈ {0, 4} ×
   {medium_peak, high_peak}——负结果是否依赖降雨需求弹性。
"""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

SEEDS = (20260909, 20260910, 20260911)
SCEN_SEL = ("low_peak", "medium_peak", "high_peak")
W_MAIN = (0.0, 2.0, 4.0)


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _reject_counts(result: dict) -> dict:
    from collections import Counter
    reasons: Counter = Counter()
    for row in result["orders"]:
        if row["kind"] != "C":
            continue
        if row["inserted"]:
            reasons["inserted"] += 1
        else:
            reasons[row["reject_reason"]] += 1
    return dict(reasons)


def _run(module, scenario, seed, w, demand_rain):
    r = module.run_scenario(
        scenario=scenario, seed=seed, n_riders=module.N_RIDERS,
        slack=module.SLACK, delta=1.0, alpha=0.10, m=module.M_DEFAULT,
        detour_cap=module.A_DETOUR_CAP_DEFAULT, eta_mode="dynamic",
        prep_max=module.PREP_MAX_DEFAULT, demand_rain=demand_rain,
        supply_rain=module.SUPPLY_RAIN_DEFAULT, nc_max=module.NC_MAX_DEFAULT,
        priority_fee=module.PRIORITY_FEE_DEFAULT,
        elasticity=module.DEMAND_ELASTICITY_DEFAULT, insert_window=w)
    sm = r["summary"]
    return {
        "scenario": sm["scenario"], "seed": seed, "W": w,
        "demand_rain": demand_rain,
        "insertion_rate": sm["insertion_rate"],
        "c_speedup_mean": sm["c_speedup_mean"],
        "b_eta0_risk_treat": sm["b_eta0_risk_treat"],
        "platform_profit": sm["platform_profit"],
        "sys_total_delta": sm["sys_total_delta"],
        "n_c_windowed": sm["treatment"]["n_c_windowed"],
        "c_windowed_insert_rate": sm["treatment"]["c_windowed_insert_rate"],
        **_reject_counts(r),
    }


def main() -> int:
    module = _load("r14_insertion_window", "r14_insertion_window.py")
    rows = []

    print("== part 1: W extremes ==")
    for scenario in module.SCENARIOS:
        for w in (15.0, 20.0):
            row = _run(module, scenario, 20260909, w, module.DEMAND_RAIN_DEFAULT)
            rows.append(row)
            print(f"  {scenario.name:<15} W={w:>4} ins={row['insertion_rate']*100:5.1f}% "
                  f"spd={row['c_speedup_mean']:7.2f} b0={row['b_eta0_risk_treat']*100:5.1f}%")

    print("== part 2: multi-seed stability ==")
    for seed in SEEDS:
        for sc_name in SCEN_SEL:
            scenario = next(s for s in module.SCENARIOS if s.name == sc_name)
            for w in W_MAIN:
                row = _run(module, scenario, seed, w, module.DEMAND_RAIN_DEFAULT)
                rows.append(row)
    # 跨 seed 汇总：W=0 vs W=4 的 C 净提速方向
    for sc_name in SCEN_SEL:
        for w in (0.0, 4.0):
            spds = [r["c_speedup_mean"] for r in rows
                    if r["scenario"] == sc_name and r["W"] == w
                    and r["seed"] in SEEDS and r["demand_rain"] == module.DEMAND_RAIN_DEFAULT]
            print(f"  {sc_name:<15} W={w:.0f} c_speedup across seeds: "
                  f"{['%.2f' % s for s in spds]}")
    for sc_name in SCEN_SEL:
        for w in (0.0, 2.0):
            b0s = [r["b_eta0_risk_treat"] for r in rows
                   if r["scenario"] == sc_name and r["W"] == w
                   and r["seed"] in SEEDS and r["demand_rain"] == module.DEMAND_RAIN_DEFAULT]
            print(f"  {sc_name:<15} W={w:.0f} b_eta0_risk across seeds: "
                  f"{['%.3f' % b for b in b0s]}")

    print("== part 3: rain-elasticity interaction ==")
    for sc_name in ("medium_peak", "high_peak"):
        scenario = next(s for s in module.SCENARIOS if s.name == sc_name)
        for dr in (0.0, 0.5):
            for w in (0.0, 4.0):
                row = _run(module, scenario, 20260909, w, dr)
                rows.append(row)
                print(f"  {sc_name:<15} demand_rain={dr} W={w:.0f} "
                      f"ins={row['insertion_rate']*100:5.1f}% spd={row['c_speedup_mean']:7.2f} "
                      f"b0={row['b_eta0_risk_treat']*100:5.1f}% csav={row.get('c_saving',0)} "
                      f"bris={row.get('b_risk',0)}")

    fields = list(dict.fromkeys(["scenario", "seed", "W", "demand_rain",
                                 "insertion_rate", "c_speedup_mean",
                                 "b_eta0_risk_treat", "platform_profit",
                                 "sys_total_delta", "n_c_windowed",
                                 "c_windowed_insert_rate",
                                 "no_candidate", "c_saving", "b_risk",
                                 "mixed", "rider_refused", "inserted"]))
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=Path("."),
                            prefix=".r14-adv-", suffix=".tmp", delete=False) as handle:
        temp = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, 0) for k in fields})
    temp.replace("r14_adversarial_results.csv")
    json.dump({"rows": rows}, open("r14_adversarial_results.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=float)
    print("saved r14_adversarial_results.csv / .json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
