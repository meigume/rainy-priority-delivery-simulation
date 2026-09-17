"""R17 对抗扫描：顾客耐心/取消结论的鲁棒性检验。

三个部分（输出全部 [O]；变体设计为 [S]）：

1. 多种子 × 耐心：seed {20260909, 20260910, 20260911} ×
   {low_peak, medium_peak, high_peak} × P ∈ {2, 4, 6}（T=6）——
   主张 A："取消率高（60-90%）且跨 seed 稳定"；主张 B："取消使
   系统变松（幸存 C 提速↑、B 风险↓）是否跨 seed 成立"。
2. 耐心极端：P ∈ {1, 10}（T=6）——P=1 几乎立即取消、P=10 无取消
   （=R16）。
3. 取消损失分解：被取消的 C 的 baseline 提速（若送达本可省多少）
   与近距数据（历次最大提速）——取消的是"本可救回"的还是"本就
   无望"的 C；平台利润在取消 vs 无取消（R16）之间的系统差异。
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


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _run(module, scenario, seed, p):
    r = module.run_scenario(
        scenario=scenario, seed=seed, n_riders=module.N_RIDERS,
        slack=module.SLACK, delta=1.0, alpha=0.10, m=module.M_DEFAULT,
        detour_cap=module.A_DETOUR_CAP_DEFAULT, eta_mode="dynamic",
        prep_max=module.PREP_MAX_DEFAULT, demand_rain=module.DEMAND_RAIN_DEFAULT,
        supply_rain=module.SUPPLY_RAIN_DEFAULT, nc_max=module.NC_MAX_DEFAULT,
        priority_fee=module.PRIORITY_FEE_DEFAULT,
        elasticity=module.DEMAND_ELASTICITY_DEFAULT,
        wait_timeout=6.0, patience=p)
    sm = r["summary"]
    st = sm["treatment"]
    cancel_loss = []   # 被取消 C 的 baseline 提速（baseline_delivered - ?，无 treatment delivered）
    cancel_nm_sav = []  # 被取消 C 的历次最大提速预测
    for row in r["orders"]:
        if row["kind"] == "C" and row["cancelled"]:
            if row["baseline_delivered"] < 1e12:
                cancel_loss.append(row["baseline_delivered"])  # 若送达本可省（近似：baseline 送达时刻本身）
            if row["max_saving_pred"] is not None:
                cancel_nm_sav.append(row["max_saving_pred"])
    return {
        "scenario": sm["scenario"], "seed": seed, "P": p,
        "insertion_rate": sm["insertion_rate"],
        "c_speedup_mean": sm["c_speedup_mean"],
        "b_eta0_risk_treat": sm["b_eta0_risk_treat"],
        "platform_profit": sm["platform_profit"],
        "n_c": st["n_c"], "n_cancelled": st["n_c_cancelled"],
        "cancel_rate": st["c_cancel_rate"],
        "n_inserted": st["n_inserted"],
        "cancel_baseline_mean": (sum(cancel_loss) / len(cancel_loss) if cancel_loss else None),
        "cancel_nm_sav_mean": (sum(cancel_nm_sav) / len(cancel_nm_sav) if cancel_nm_sav else None),
    }


def main() -> int:
    module = _load("r17_customer_patience", "r17_customer_patience.py")
    rows = []

    print("== part 1: multi-seed x patience ==")
    for seed in SEEDS:
        for sc_name in SCEN_SEL:
            scenario = next(s for s in module.SCENARIOS if s.name == sc_name)
            for p in (2.0, 4.0, 6.0):
                row = _run(module, scenario, seed, p)
                rows.append(row)
    for sc_name in SCEN_SEL:
        for p in (2.0, 4.0, 6.0):
            sub = [r for r in rows if r["scenario"] == sc_name and r["P"] == p]
            cancels = [r["cancel_rate"] for r in sub]
            spds = [r["c_speedup_mean"] for r in sub]
            b0s = [r["b_eta0_risk_treat"] for r in sub]
            print(f"  {sc_name:<13} P={p:.0f}: cancel={['%.0f%%' % (c*100) for c in cancels]} "
                  f"spd={['%.1f' % s for s in spds]} b0={['%.2f' % b for b in b0s]}")

    print("== part 2: patience extremes ==")
    for sc_name in ("low_peak", "medium_peak", "high_peak"):
        scenario = next(s for s in module.SCENARIOS if s.name == sc_name)
        for p in (1.0, 10.0):
            row = _run(module, scenario, 20260909, p)
            rows.append(row)
            print(f"  {sc_name:<13} P={p:>4}: ins={row['insertion_rate']*100:.1f}% "
                  f"spd={row['c_speedup_mean']:+.1f} cancel={row['cancel_rate']*100:.0f}% "
                  f"b0={row['b_eta0_risk_treat']*100:.0f}% profit={row['platform_profit']:.0f}")

    print("== part 3: cancel-loss decomposition (P=4, seed 20260909) ==")
    for scenario in module.SCENARIOS:
        row = _run(module, scenario, 20260909, 4.0)
        rows.append(row)
        print(f"  {scenario.name:<15} cancel={row['n_cancelled']:>3}/{row['n_c']:>2} "
              f"(baseline_deliver_mean={row['cancel_baseline_mean'] if row['cancel_baseline_mean'] is None else round(row['cancel_baseline_mean'],1)}) "
              f"nm_sav_mean={row['cancel_nm_sav_mean'] if row['cancel_nm_sav_mean'] is None else round(row['cancel_nm_sav_mean'],1)}")

    fields = list(dict.fromkeys(["scenario", "seed", "P", "insertion_rate",
                                 "c_speedup_mean", "b_eta0_risk_treat",
                                 "platform_profit", "n_c", "n_cancelled",
                                 "cancel_rate", "n_inserted",
                                 "cancel_baseline_mean", "cancel_nm_sav_mean"]))
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=Path("."),
                            prefix=".r17-adv-", suffix=".tmp", delete=False) as handle:
        temp = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fields})
    temp.replace("r17_adversarial_results.csv")
    json.dump({"rows": rows}, open("r17_adversarial_results.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=float)
    print("saved r17_adversarial_results.csv / .json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
