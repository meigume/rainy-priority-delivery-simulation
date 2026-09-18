"""R19 对抗扫描：双峰需求结论的鲁棒性检验。

三个部分（输出全部 [O]；变体设计为 [S]）：

1. a/σ 扫描：high_peak（radial）× a ∈ {0,1,2,3} × σ ∈ {20,30,40}——
   主张 A："双峰提高插入率、抬升 high_peak B 风险"是否随 a 单调
   （需求越集中，效应越强）。
2. 峰位扰动：μ ∈ {(70,170) 默认, (60,180), (80,160)} × high_peak——
   主张 B："双峰效应不依赖峰位"。
3. 拓扑交互：high_peak × 双峰(a=2) × topo ∈ {rgg, grid, radial} ×
   3 seed——主张 C："双峰抬 B 风险、提插入率"跨拓扑成立（还是
   radial 特有）。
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


def _run(module, scenario, seed, a, sigma, topo, mu1=70.0, mu2=170.0):
    # 临时改峰位
    old_mu1, old_mu2 = module.PEAK_MU1, module.PEAK_MU2
    module.PEAK_MU1, module.PEAK_MU2 = mu1, mu2
    try:
        r = module.run_scenario(scenario=scenario, seed=seed, wait_timeout=6.0,
                                patience=4.0, topo=topo, peak_a=a, peak_sigma=sigma)
    finally:
        module.PEAK_MU1, module.PEAK_MU2 = old_mu1, old_mu2
    sm = r["summary"]
    return {"scenario": sm["scenario"], "seed": seed, "a": a, "sigma": sigma,
            "topo": topo, "mu1": mu1, "mu2": mu2,
            "insertion_rate": sm["insertion_rate"],
            "c_speedup_mean": sm["c_speedup_mean"],
            "b_eta0_risk_treat": sm["b_eta0_risk_treat"],
            "platform_profit": sm["platform_profit"],
            "n_orders": sm["n_applied"]}


def main() -> int:
    module = _load("r19_daily_demand", "r19_daily_demand.py")
    rows = []
    hp = module.SCENARIOS[5]

    print("== part 1: a/sigma scan (high_peak, radial) ==")
    for a in (0.0, 1.0, 2.0, 3.0):
        for sigma in (20.0, 30.0, 40.0):
            row = _run(module, hp, 20260909, a, sigma, "radial")
            rows.append(row)
            print(f"  a={a:.0f} sigma={sigma:.0f}: ins={row['insertion_rate']*100:5.1f}% "
                  f"spd={row['c_speedup_mean']:+7.1f} b0={row['b_eta0_risk_treat']*100:5.1f}%")

    print("== part 2: peak-position perturbation (high_peak, radial, a=2) ==")
    for mu1, mu2 in ((70.0, 170.0), (60.0, 180.0), (80.0, 160.0)):
        row = _run(module, hp, 20260909, 2.0, 30.0, "radial", mu1, mu2)
        rows.append(row)
        print(f"  mu=({mu1:.0f},{mu2:.0f}): ins={row['insertion_rate']*100:5.1f}% "
              f"spd={row['c_speedup_mean']:+7.1f} b0={row['b_eta0_risk_treat']*100:5.1f}%")

    print("== part 3: topo interaction (high_peak, a=2 vs a=0, 3 seeds) ==")
    for topo in ("rgg", "grid", "radial"):
        for a in (0.0, 2.0):
            ins, b0 = [], []
            for seed in SEEDS:
                row = _run(module, hp, seed, a, 30.0, topo)
                rows.append(row)
                ins.append(row["insertion_rate"])
                b0.append(row["b_eta0_risk_treat"])
            print(f"  {topo:<7} a={a:.0f}: ins={['%.1f' % (i*100) for i in ins]} "
                  f"b0={['%.0f' % (b*100) for b in b0]}")

    fields = list(dict.fromkeys(["scenario", "seed", "a", "sigma", "topo",
                                 "mu1", "mu2", "insertion_rate",
                                 "c_speedup_mean", "b_eta0_risk_treat",
                                 "platform_profit", "n_orders"]))
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=Path("."),
                            prefix=".r19-adv-", suffix=".tmp", delete=False) as handle:
        temp = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fields})
    temp.replace("r19_adversarial_results.csv")
    json.dump({"rows": rows}, open("r19_adversarial_results.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=float)
    print("saved r19_adversarial_results.csv / .json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
