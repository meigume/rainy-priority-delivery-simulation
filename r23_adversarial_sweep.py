"""R23 对抗扫描：匹配时机规则的鲁棒性检验。

三个部分（输出全部 [O]；变体设计为 [S]）：

1. stop_eps 扫描：high_peak（radial, 双峰, temp=0.5, n=12）×
   stop_eps ∈ {0, 0.5, 1.0, inf} × 3 seed（有耐心 patience=4）——
   主张 A："自适应停止越激进（eps 小），插入率越低、B 风险越高"。
2. 混沌消解（无耐心 patience=inf）：fixed T（stop_eps=inf）vs
   adapt（stop_eps=0）× T ∈ {4,6,8} × 3 seed——主张 B："无耐心下
   自适应压缩跨 T 方差（消解 R15 混沌）但以插入率/B 风险为代价"；
   主张 C："有耐心下固定 T 跨 T 方差已被 R17 自然压平"。
3. 停止时点分布：adapt 下被自适应停止指派的 C 的平均等待时长 vs
   fixed 下（超时指派）——自适应是否提前放弃。
"""

from __future__ import annotations

import csv
import importlib.util
import json
import math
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


def _run(module, seed, T, se, patience):
    r = module.run_scenario(scenario=module.SCENARIOS[5], seed=seed, n_riders=12,
                            wait_timeout=T, patience=patience, topo="radial",
                            peak_a=2.0, peak_sigma=30.0, supply_a=2.0,
                            supply_sigma=30.0, supply_lag=0.0,
                            temp_a=0.5, temp_window=30.0,
                            split_rate=0.5, opp_cost=0.4, stop_eps=se)
    sm = r["summary"]
    # 停止时点：wait_insert 且未插入未取消的 C 的平均等待（assigned_at - arrival）
    waits = [row["assigned_at"] - row["arrival"] for row in r["orders"]
             if row["kind"] == "C" and row["wait_insert"] and not row["inserted"]
             and not row["cancelled"] and row["assigned_at"] < 1e12]
    return {"seed": seed, "T": T, "stop_eps": se, "patience": patience,
            "insertion_rate": sm["insertion_rate"],
            "b_eta0_risk_treat": sm["b_eta0_risk_treat"],
            "c_speedup_mean": sm["c_speedup_mean"],
            "wait_mean": (sum(waits) / len(waits) if waits else None)}


def main() -> int:
    module = _load("r23_matching_timing", "r23_matching_timing.py")
    rows = []

    print("== part 1: stop_eps scan (patience=4) ==")
    for se in (0.0, 0.5, 1.0, math.inf):
        inss, b0s = [], []
        for seed in SEEDS:
            row = _run(module, seed, 6.0, se, 4.0)
            rows.append(row)
            inss.append(row["insertion_rate"])
            b0s.append(row["b_eta0_risk_treat"])
        print(f"  eps={se:>4}: ins={['%.0f' % (i*100) for i in inss]} b0={['%.0f' % (b*100) for b in b0s]}")

    print("== part 2: chaos tests ==")
    for pat, ptag in ((4.0, "patience=4"), (1e9, "patience=inf")):
        for se, stag in ((math.inf, "fixed"), (0.0, "adapt")):
            print(f"  {ptag} {stag}:")
            for T in (4.0, 6.0, 8.0):
                inss, b0s = [], []
                for seed in SEEDS:
                    row = _run(module, seed, T, se, pat)
                    rows.append(row)
                    inss.append(row["insertion_rate"])
                    b0s.append(row["b_eta0_risk_treat"])
                print(f"    T={T:.0f}: ins={['%.0f' % (i*100) for i in inss]} b0={['%.0f' % (b*100) for b in b0s]}")

    print("== part 3: stop timing (patience=4, T=6) ==")
    for se, stag in ((math.inf, "fixed"), (0.0, "adapt")):
        waits = []
        for seed in SEEDS:
            row = _run(module, seed, 6.0, se, 4.0)
            rows.append(row)
            if row["wait_mean"] is not None:
                waits.append(row["wait_mean"])
        print(f"  {stag}: wait_mean={['%.1f' % w for w in waits]}")

    fields = list(dict.fromkeys(["seed", "T", "stop_eps", "patience",
                                 "insertion_rate", "b_eta0_risk_treat",
                                 "c_speedup_mean", "wait_mean"]))
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=Path("."),
                            prefix=".r23-adv-", suffix=".tmp", delete=False) as handle:
        temp = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fields})
    temp.replace("r23_adversarial_results.csv")
    json.dump({"rows": rows}, open("r23_adversarial_results.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=float)
    print("saved r23_adversarial_results.csv / .json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
