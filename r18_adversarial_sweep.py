"""R18 对抗扫描：拓扑结论的鲁棒性检验。

三个部分（输出全部 [O]；变体设计为 [S]）：

1. 枢纽攻击统计（复用 R13-B 方法）：3 个图 seed × {rgg, grid, radial}
   的介数基尼、f50E 定向/随机比率、gapE@0.2——主张 A："radial 是
   强枢纽（f50E 比率 < rgg、gap 大）且跨 seed 稳定"；主张 B：
   "grid 弱于 rgg"。
2. 无取消（patience=inf）下的拓扑效果：high_peak × topo × 3 seed——
   主张 C："radial 的 B 风险优势在无取消时仍成立"（隔离取消效应，
   证明是拓扑本身的效果）。
3. 汇总：三拓扑在 main 情景（high_peak）的插入率/B 风险/提速分布。
"""

from __future__ import annotations

import csv
import importlib.util
import json
import math
import random
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

SEEDS = (20260909, 20260910, 20260911)
ATTACK_SEED = 2026090901
F_GRID = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _dijkstra(n: int, adj: list, src: int) -> list:
    dist = [math.inf] * n
    dist[src] = 0.0
    visited = [False] * n
    for _ in range(n):
        u = -1
        best = math.inf
        for i in range(n):
            if not visited[i] and dist[i] < best:
                best, u = dist[i], i
        if u < 0:
            break
        visited[u] = True
        for v, w in adj[u]:
            nd = dist[u] + w
            if nd < dist[v]:
                dist[v] = nd
    return dist


def _induced(g, removed):
    n0 = len(g.nodes)
    rem = [i for i in range(n0) if i not in removed]
    if not rem:
        return (0.0, 0.0, 0.0)
    idx = {old: new for new, old in enumerate(rem)}
    k = len(rem)
    adj = [[] for _ in range(k)]
    for u, v, w in g.edges:
        if u in idx and v in idx:
            iu, iv = idx[u], idx[v]
            adj[iu].append((iv, w))
            adj[iv].append((iu, w))
    D = [_dijkstra(k, adj, i) for i in range(k)]
    total = n0 * (n0 - 1) / 2.0
    e_sum = p_count = 0
    max_comp = 0
    for i in range(k):
        comp = sum(1 for j in range(k) if D[i][j] < math.inf)
        max_comp = max(max_comp, comp)
        for j in range(i + 1, k):
            if D[i][j] < math.inf:
                e_sum += 1.0 / D[i][j]
                p_count += 1
    return (max_comp / n0, e_sum / total, p_count / total)


def _attack_stats(g):
    n = len(g.nodes)
    bet = list(g.betweenness)
    targeted = sorted(range(n), key=lambda i: -bet[i])
    rng = random.Random(ATTACK_SEED)
    rnd = list(range(n))
    rng.shuffle(rnd)
    curves = {}
    for side, order in (("t", targeted), ("r", rnd)):
        removed = set()
        k_prev = 0
        base_e = _induced(g, set())[1]
        e0 = base_e
        f50 = None
        prev_f, prev_e = 0.0, e0
        for f in F_GRID:
            k = int(round(f * n))
            for i in range(k_prev, min(k, n)):
                removed.add(order[i])
            k_prev = k
            e = _induced(g, removed)[1]
            if f50 is None and e <= 0.5 * e0:
                if prev_e - e > 1e-12:
                    f50 = prev_f + (prev_e - 0.5 * e0) / (prev_e - e) * (f - prev_f)
                else:
                    f50 = f
            prev_f, prev_e = f, e
        curves[side] = {"f50": f50, "e0": e0}
    return curves


def _gini(vals):
    vals = sorted(vals)
    n = len(vals)
    if n == 0:
        return 0.0
    cum = sum((2 * (i + 1) - n - 1) * v for i, v in enumerate(vals))
    mean = sum(vals) / n
    return cum / (n * n * mean) if mean > 0 else 0.0


def main() -> int:
    module = _load("r18_street_network", "r18_street_network.py")
    rows = []

    print("== part 1: hub attack stats per topo (3 graph seeds) ==")
    for topo in ("rgg", "grid", "radial"):
        ginis, f50ts, f50rs, gaps = [], [], [], []
        for seed in SEEDS:
            gs = module._derived(seed, "roadnet").randrange(0, 1 << 30)
            g = module.generate_street_network(topo, gs)
            ginis.append(_gini(list(g.betweenness)))
            c = _attack_stats(g)
            f50t, f50r = c["t"]["f50"], c["r"]["f50"]
            f50ts.append(f50t)
            f50rs.append(f50r)
            gaps.append(c["t"]["e0"] - _induced(g, set())[1] * 0)
        # gapE@0.2
        gaps2 = []
        for seed in SEEDS:
            gs = module._derived(seed, "roadnet").randrange(0, 1 << 30)
            g = module.generate_street_network(topo, gs)
            n = len(g.nodes)
            bet = list(g.betweenness)
            targeted = sorted(range(n), key=lambda i: -bet[i])
            removed = set()
            for i in range(int(round(0.2 * n))):
                removed.add(targeted[i])
            e_t = _induced(g, removed)[1]
            rng = random.Random(ATTACK_SEED)
            rnd = list(range(n))
            rng.shuffle(rnd)
            removed2 = set()
            for i in range(int(round(0.2 * n))):
                removed2.add(rnd[i])
            e_r = _induced(g, removed2)[1]
            gaps2.append(e_r - e_t)
        ratio = [t / r for t, r in zip(f50ts, f50rs) if r]
        row = {"topo": topo,
               "gini_mean": sum(ginis) / len(ginis),
               "gini_min": min(ginis), "gini_max": max(ginis),
               "f50E_t_mean": sum(f50ts) / len(f50ts),
               "f50E_r_mean": sum(f50rs) / len(f50rs),
               "ratioE_mean": sum(ratio) / len(ratio) if ratio else None,
               "gapE0.2_mean": sum(gaps2) / len(gaps2)}
        rows.append(row)
        print(f"  {topo:<7} gini={row['gini_mean']:.3f} [{row['gini_min']:.3f},{row['gini_max']:.3f}] "
              f"f50E_t={row['f50E_t_mean']:.3f} f50E_r={row['f50E_r_mean']:.3f} "
              f"ratioE={row['ratioE_mean']:.3f} gap0.2={row['gapE0.2_mean']:.3f}")

    print("== part 2: no-cancel (patience=inf) topology effect on high_peak ==")
    for topo in ("rgg", "grid", "radial"):
        for seed in SEEDS:
            r = module.run_scenario(scenario=module.SCENARIOS[5], seed=seed,
                                    wait_timeout=6.0, patience=1e9, topo=topo)
            sm = r["summary"]
            rows.append({"scenario": "high_peak_nocancel", "seed": seed, "topo": topo,
                         "insertion_rate": sm["insertion_rate"],
                         "c_speedup_mean": sm["c_speedup_mean"],
                         "b_eta0_risk_treat": sm["b_eta0_risk_treat"],
                         "platform_profit": sm["platform_profit"]})
            print(f"  {topo:<7} s{str(seed)[-2:]}: ins={sm['insertion_rate']*100:5.1f}% "
                  f"spd={sm['c_speedup_mean']:+7.1f} b0={sm['b_eta0_risk_treat']*100:5.1f}% "
                  f"profit={sm['platform_profit']:7.1f}")

    fields = list(dict.fromkeys(["topo", "gini_mean", "gini_min", "gini_max",
                                 "f50E_t_mean", "f50E_r_mean", "ratioE_mean",
                                 "gapE0.2_mean", "scenario", "seed",
                                 "insertion_rate", "c_speedup_mean",
                                 "b_eta0_risk_treat", "platform_profit"]))
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=Path("."),
                            prefix=".r18-adv-", suffix=".tmp", delete=False) as handle:
        temp = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fields})
    temp.replace("r18_adversarial_results.csv")
    json.dump({"rows": rows}, open("r18_adversarial_results.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=float)
    print("saved r18_adversarial_results.csv / .json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
