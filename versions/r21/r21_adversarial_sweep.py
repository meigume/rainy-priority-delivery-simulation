"""R21 对抗扫描：峰期临时增援结论的鲁棒性检验。

三个部分（输出全部 [O]；变体设计为 [S]）：

1. 剂量-反应：high_peak（radial, 双峰需求, n=12）× temp_a ∈
   {0, 0.25, 0.5, 0.75, 1.0} × 供给模式 {fix, sync, lag30} × 3 seed
   ——主张 A："B 风险随增援剂量单调下降、插入率同步下降"（增援救 B
   但杀付费价值）是否跨模式成立。
2. 窗口宽度：temp_a=0.5 × temp_window ∈ {15, 30, 60} × {sync, lag30}
   ——主张 B："增援效果对窗口宽度稳健"。
3. 价值权衡汇总：B 风险 vs 插入率（增援的"救 B 杀价值"权衡曲线）。
"""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

SEEDS = (20260909, 20260910, 20260911)
MODES = ((0.0, 0.0, "fix"), (2.0, 0.0, "sync"), (6.0, 30.0, "lag30"))


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _run(module, seed, sa, lag, ta, tw):
    r = module.run_scenario(scenario=module.SCENARIOS[5], seed=seed, n_riders=12,
                            wait_timeout=6.0, patience=4.0, topo="radial",
                            peak_a=2.0, peak_sigma=30.0,
                            supply_a=sa, supply_sigma=30.0, supply_lag=lag,
                            temp_a=ta, temp_window=tw)
    sm = r["summary"]
    return {"seed": seed, "sa": sa, "lag": lag, "temp_a": ta, "temp_window": tw,
            "insertion_rate": sm["insertion_rate"],
            "b_eta0_risk_treat": sm["b_eta0_risk_treat"],
            "c_speedup_mean": sm["c_speedup_mean"],
            "platform_profit": sm["platform_profit"]}


def main() -> int:
    module = _load("r21_surge_capacity", "r21_surge_capacity.py")
    rows = []

    print("== part 1: dose-response (temp_a 0..1.0, 3 seeds) ==")
    for sa, lag, stag in MODES:
        for ta in (0.0, 0.25, 0.5, 0.75, 1.0):
            b0s, inss = [], []
            for seed in SEEDS:
                row = _run(module, seed, sa, lag, ta, 30.0)
                rows.append(row)
                b0s.append(row["b_eta0_risk_treat"])
                inss.append(row["insertion_rate"])
            print(f"  {stag} temp={ta:.2f}: b0={['%.0f' % (b*100) for b in b0s]} "
                  f"ins={['%.0f' % (i*100) for i in inss]}")

    print("== part 2: window width (temp=0.5) ==")
    for sa, lag, stag in ((2.0, 0.0, "sync"), (6.0, 30.0, "lag30")):
        for tw in (15.0, 30.0, 60.0):
            b0s = []
            for seed in SEEDS:
                row = _run(module, seed, sa, lag, 0.5, tw)
                rows.append(row)
                b0s.append(row["b_eta0_risk_treat"])
            print(f"  {stag} window={tw:>3}: b0={['%.0f' % (b*100) for b in b0s]}")

    fields = list(dict.fromkeys(["seed", "sa", "lag", "temp_a", "temp_window",
                                 "insertion_rate", "b_eta0_risk_treat",
                                 "c_speedup_mean", "platform_profit"]))
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=Path("."),
                            prefix=".r21-adv-", suffix=".tmp", delete=False) as handle:
        temp = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fields})
    temp.replace("r21_adversarial_results.csv")
    json.dump({"rows": rows}, open("r21_adversarial_results.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=float)
    print("saved r21_adversarial_results.csv / .json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
