"""R20 对抗扫描：供给日内波动结论的鲁棒性检验。

三个部分（输出全部 [O]；变体设计为 [S]）：

1. 需求×供给交互：high_peak（radial, n=12）× 需求 a ∈ {0,2} ×
   供给 {fix, sync, lag30} × 3 seed——主张 A："供给波动（同相/滞后）
   恶化 B 风险"在需求恒定（a=0）时也成立，还是只在与双峰需求叠加
   时成立。
2. 滞后扫描：high_peak（radial, n=12）× lag ∈ {0,15,30,60} ×
   3 seed——主张 B："滞后越久，峰期 B 风险越高"（[F] 骑手响应慢）。
3. 多 seed 汇总表（fix/sync/lag30 的 B 风险分布）。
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


def _run(module, seed, peak_a, sa, lag):
    r = module.run_scenario(scenario=module.SCENARIOS[5], seed=seed, n_riders=12,
                            wait_timeout=6.0, patience=4.0, topo="radial",
                            peak_a=peak_a, peak_sigma=30.0,
                            supply_a=sa, supply_sigma=30.0, supply_lag=lag)
    sm = r["summary"]
    return {"seed": seed, "peak_a": peak_a, "sa": sa, "lag": lag,
            "insertion_rate": sm["insertion_rate"],
            "b_eta0_risk_treat": sm["b_eta0_risk_treat"],
            "c_speedup_mean": sm["c_speedup_mean"],
            "platform_profit": sm["platform_profit"]}


def main() -> int:
    module = _load("r20_supply_rhythm", "r20_supply_rhythm.py")
    rows = []

    print("== part 1: demand x supply interaction (high_peak, n=12) ==")
    for peak_a in (0.0, 2.0):
        for sa, lag, tag in ((0.0, 0.0, "fix"), (2.0, 0.0, "sync"), (6.0, 30.0, "lag30")):
            b0s = []
            for seed in SEEDS:
                row = _run(module, seed, peak_a, sa, lag)
                rows.append(row)
                b0s.append(row["b_eta0_risk_treat"])
            print(f"  peak_a={peak_a:.0f} {tag}: b0={['%.0f' % (b*100) for b in b0s]}")

    print("== part 2: lag sweep (high_peak, n=12, peak_a=2, sa=6) ==")
    for lag in (0.0, 15.0, 30.0, 60.0):
        b0s = []
        for seed in SEEDS:
            row = _run(module, seed, 2.0, 6.0, lag)
            rows.append(row)
            b0s.append(row["b_eta0_risk_treat"])
        print(f"  lag={lag:>4}: b0={['%.0f' % (b*100) for b in b0s]}")

    fields = list(dict.fromkeys(["seed", "peak_a", "sa", "lag",
                                 "insertion_rate", "b_eta0_risk_treat",
                                 "c_speedup_mean", "platform_profit"]))
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=Path("."),
                            prefix=".r20-adv-", suffix=".tmp", delete=False) as handle:
        temp = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fields})
    temp.replace("r20_adversarial_results.csv")
    json.dump({"rows": rows}, open("r20_adversarial_results.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=float)
    print("saved r20_adversarial_results.csv / .json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
