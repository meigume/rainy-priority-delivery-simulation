"""R15 对抗扫描：事件触发重估结论的鲁棒性检验。

四个部分（输出全部 [O]；变体设计为 [S]）：

1. 多种子 × 超时：seed {20260909, 20260910, 20260911} ×
   {low_peak, medium_peak, high_peak} × T ∈ {0,2,4,6,8,10}——
   主张 A："high_peak T=6/8 C 净提速为正且跨 seed 成立"；
   主张 B："低载世界 T>0 全体交税（净提速为负）"；
   主张 C："T 敏感性非单调（世界轨迹发散）"。
2. 超时极端：T ∈ {15, 20} × {low_peak, high_peak}。
3. 跨图复验（协议外，标注）：patch generate_road_network 换 3 张新图，
   high_peak × T=6 与同图 T=0（R13 语义）对比——救援是否跨图成立。
4. 近距汇总（还 R13-B 的债）：T=6 下各情景 c_saving 拒单的
   max_saving_pred 均值（低载应贴着 delta=1 = "近失"）与 b_risk
   拒单的 min_risk_hat 均值（高载应远离 alpha=0.1 = "远失"）。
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
T_SWEEP = (0.0, 2.0, 4.0, 6.0, 8.0, 10.0)
EXT_GRAPH_SEEDS = (20260001, 20260002, 20260003)
DELTA = 1.0
ALPHA = 0.10


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _run(module, scenario, seed, t):
    r = module.run_scenario(
        scenario=scenario, seed=seed, n_riders=module.N_RIDERS,
        slack=module.SLACK, delta=1.0, alpha=0.10, m=module.M_DEFAULT,
        detour_cap=module.A_DETOUR_CAP_DEFAULT, eta_mode="dynamic",
        prep_max=module.PREP_MAX_DEFAULT, demand_rain=module.DEMAND_RAIN_DEFAULT,
        supply_rain=module.SUPPLY_RAIN_DEFAULT, nc_max=module.NC_MAX_DEFAULT,
        priority_fee=module.PRIORITY_FEE_DEFAULT,
        elasticity=module.DEMAND_ELASTICITY_DEFAULT, wait_timeout=t)
    sm = r["summary"]
    reasons = Counter()
    nm_sav = []
    nm_brisk = []
    for row in r["orders"]:
        if row["kind"] != "C":
            continue
        if row["inserted"]:
            reasons["inserted"] += 1
        else:
            reasons[row["reject_reason"]] += 1
            if row["max_saving_pred"] is not None:
                nm_sav.append(row["max_saving_pred"])
            if row["min_risk_hat"] is not None:
                nm_brisk.append(row["min_risk_hat"])
    return {
        "scenario": sm["scenario"], "seed": seed, "T": t,
        "insertion_rate": sm["insertion_rate"],
        "c_speedup_mean": sm["c_speedup_mean"],
        "b_eta0_risk_treat": sm["b_eta0_risk_treat"],
        "platform_profit": sm["platform_profit"],
        "n_c_windowed": sm["treatment"]["n_c_windowed"],
        "c_windowed_insert_rate": sm["treatment"]["c_windowed_insert_rate"],
        "no_candidate": reasons["no_candidate"], "c_saving": reasons["c_saving"],
        "b_risk": reasons["b_risk"], "mixed": reasons["mixed"],
        "inserted": reasons["inserted"],
        "nm_saving_max_mean": (sum(nm_sav) / len(nm_sav) if nm_sav else None),
        "nm_brisk_min_mean": (sum(nm_brisk) / len(nm_brisk) if nm_brisk else None),
    }


def main() -> int:
    module = _load("r15_event_reeval", "r15_event_reeval.py")
    rows = []

    print("== part 1: multi-seed x T ==")
    for seed in SEEDS:
        for sc_name in SCEN_SEL:
            scenario = next(s for s in module.SCENARIOS if s.name == sc_name)
            for t in T_SWEEP:
                rows.append(_run(module, scenario, seed, t))
    # 主张 A：high_peak T=6/8 跨 seed 净提速
    for sc_name in SCEN_SEL:
        for t in (6.0, 8.0):
            spds = [r["c_speedup_mean"] for r in rows
                    if r["scenario"] == sc_name and r["T"] == t]
            b0s = [r["b_eta0_risk_treat"] for r in rows
                   if r["scenario"] == sc_name and r["T"] == t]
            b0_0 = [r["b_eta0_risk_treat"] for r in rows
                    if r["scenario"] == sc_name and r["T"] == 0.0]
            print(f"  {sc_name} T={t:.0f}: speedup={['%.1f' % s for s in spds]} | "
                  f"b0={['%.2f' % b for b in b0s]} (T=0: {['%.2f' % b for b in b0_0]})")
    # 主张 B：低载世界 T>0 交税
    for sc_name in ("low_peak", "medium_offpeak", "high_offpeak"):
        for t in (2.0, 6.0, 10.0):
            spds = [r["c_speedup_mean"] for r in rows
                    if r["scenario"] == sc_name and r["T"] == t
                    and r["seed"] in SEEDS]
            if spds:
                print(f"  {sc_name} T={t:.0f}: speedup across seeds={['%.1f' % s for s in spds]}")
    # 主张 C：T 非单调（high_peak 单 seed 的 T 曲线）
    for seed in SEEDS:
        seq = [(r["T"], r["c_speedup_mean"]) for r in rows
               if r["scenario"] == "high_peak" and r["seed"] == seed]
        print(f"  high_peak seed={seed} T-curve: {['T%.0f:%.1f' % (t, s) for t, s in seq]}")

    print("== part 2: timeout extremes ==")
    for sc_name in ("low_peak", "high_peak"):
        scenario = next(s for s in module.SCENARIOS if s.name == sc_name)
        for t in (15.0, 20.0):
            row = _run(module, scenario, 20260909, t)
            rows.append(row)
            print(f"  {sc_name} T={t:.0f}: ins={row['insertion_rate']*100:.1f}% "
                  f"spd={row['c_speedup_mean']:+.1f} b0={row['b_eta0_risk_treat']*100:.1f}%")

    print("== part 3: cross-graph (out-of-domain) high_peak T=6 vs T=0 ==")
    original = module.generate_road_network
    for gi, gs in enumerate(EXT_GRAPH_SEEDS):
        g = module.generate_road_network(gs)
        module.generate_road_network = lambda _gs, g=g: g
        try:
            for t in (0.0, 6.0):
                row = _run(module, module.SCENARIOS[5], 20260909, t)
                rows.append({**row, "graph_seed": gs, "is_ext": True})
                print(f"  graph={gs} T={t:.0f}: ins={row['insertion_rate']*100:.1f}% "
                      f"spd={row['c_speedup_mean']:+.1f} b0={row['b_eta0_risk_treat']*100:.1f}%")
        finally:
            module.generate_road_network = original

    print("== part 4: near-miss summary (T=6, seed 20260909) ==")
    for scenario in module.SCENARIOS:
        row = _run(module, scenario, 20260909, 6.0)
        rows.append(row)
        csav = row["c_saving"]
        bris = row["b_risk"]
        nm_s = row["nm_saving_max_mean"]
        nm_b = row["nm_brisk_min_mean"]
        print(f"  {scenario.name:<15} c_saving={csav:>3} (max_saving mean={nm_s if nm_s is None else round(nm_s,2)}) "
              f"| b_risk={bris:>3} (min_risk mean={nm_b if nm_b is None else round(nm_b,3)})")

    fields = list(dict.fromkeys(["scenario", "seed", "T", "insertion_rate",
                                 "c_speedup_mean", "b_eta0_risk_treat",
                                 "platform_profit", "n_c_windowed",
                                 "c_windowed_insert_rate", "no_candidate",
                                 "c_saving", "b_risk", "mixed", "inserted",
                                 "nm_saving_max_mean", "nm_brisk_min_mean"]))
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=Path("."),
                            prefix=".r15-adv-", suffix=".tmp", delete=False) as handle:
        temp = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fields})
    temp.replace("r15_adversarial_results.csv")
    json.dump({"rows": rows}, open("r15_adversarial_results.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=float)
    print("saved r15_adversarial_results.csv / .json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
