"""R22 对抗扫描：收入敏感拒绝结论的鲁棒性检验。

三个部分（输出全部 [O]；变体设计为 [S]）：

1. 阈值位置：high_peak（radial, 双峰, temp=0.5, n=12）× opp_cost
   ∈ {0.4, 0.6, 0.8, 1.0} × split ∈ {0.3, 0.5} × 3 seed——主张 A：
   "收入拒绝是悬崖（默认不绑定，opp≥阈值全拒）"跨 seed 成立；
   主张 B：阈值大致在 opp 0.6–1.0（时薪 36–60 元）之间。
2. 与增援交互：opp=1.0（绑定区）× temp_a ∈ {0, 0.5, 1.0}——主张 C：
   "增援不能挽救收入拒绝导致的插入归零"（A 拒绝是行为约束，
   与运力无关）。
3. 收入拒绝的 C 画像：income_refused 的 C 的 insert_detour_min/
   insert_saving_pred 分布——被拒的是"绕行远/提速小"的 C 吗。
"""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

SEEDS = (20260909, 20260910, 20260911)


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _run(module, seed, opp, split, temp):
    r = module.run_scenario(scenario=module.SCENARIOS[5], seed=seed, n_riders=12,
                            wait_timeout=6.0, patience=4.0, topo="radial",
                            peak_a=2.0, peak_sigma=30.0, supply_a=2.0,
                            supply_sigma=30.0, supply_lag=0.0,
                            temp_a=temp, temp_window=30.0,
                            split_rate=split, opp_cost=opp)
    sm = r["summary"]
    ir_rows = [row for row in r["orders"] if row["income_refused"]]
    return {"seed": seed, "opp_cost": opp, "split_rate": split, "temp_a": temp,
            "insertion_rate": sm["insertion_rate"],
            "b_eta0_risk_treat": sm["b_eta0_risk_treat"],
            "income_refused": len(ir_rows),
            "ir_detour_min_mean": (sum(row["insert_detour_min"] for row in ir_rows
                                       if row["insert_detour_min"])
                                   / len(ir_rows) if ir_rows else None),
            "ir_saving_mean": (sum(row["max_saving_pred"] for row in ir_rows
                                   if row["max_saving_pred"] is not None)
                               / len(ir_rows) if ir_rows else None),
            "platform_profit": sm["platform_profit"]}


def main() -> int:
    module = _load("r22_rider_income", "r22_rider_income.py")
    rows = []

    print("== part 1: threshold location (3 seeds) ==")
    for opp in (0.4, 0.6, 0.8, 1.0):
        for split in (0.3, 0.5):
            irs, inss = [], []
            for seed in SEEDS:
                row = _run(module, seed, opp, split, 0.5)
                rows.append(row)
                irs.append(row["income_refused"])
                inss.append(row["insertion_rate"])
            print(f"  opp={opp} split={split}: ins={['%.0f' % (i*100) for i in inss]} "
                  f"income_refused={irs}")

    print("== part 2: surge interaction (opp=1.0, binding regime) ==")
    for temp in (0.0, 0.5, 1.0):
        inss, b0s = [], []
        for seed in SEEDS:
            row = _run(module, seed, 1.0, 0.3, temp)
            rows.append(row)
            inss.append(row["insertion_rate"])
            b0s.append(row["b_eta0_risk_treat"])
        print(f"  temp={temp:.1f}: ins={['%.0f' % (i*100) for i in inss]} b0={['%.0f' % (b*100) for b in b0s]}")

    print("== part 3: income-refused order profile (opp=1.0, split=0.3) ==")
    row = _run(module, 20260909, 1.0, 0.3, 0.5)
    rows.append(row)
    print(f"  income_refused={row['income_refused']} ir_detour_min_mean="
          f"{row['ir_detour_min_mean'] if row['ir_detour_min_mean'] is None else round(row['ir_detour_min_mean'],2)} "
          f"ir_saving_mean={row['ir_saving_mean'] if row['ir_saving_mean'] is None else round(row['ir_saving_mean'],2)}")

    fields = list(dict.fromkeys(["seed", "opp_cost", "split_rate", "temp_a",
                                 "insertion_rate", "b_eta0_risk_treat",
                                 "income_refused", "ir_detour_min_mean",
                                 "ir_saving_mean", "platform_profit"]))
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=Path("."),
                            prefix=".r22-adv-", suffix=".tmp", delete=False) as handle:
        temp = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fields})
    temp.replace("r22_adversarial_results.csv")
    json.dump({"rows": rows}, open("r22_adversarial_results.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=float)
    print("saved r22_adversarial_results.csv / .json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
