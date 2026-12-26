"""R13-B 对抗扫描：结论对攻击变体/指标/图密度/跨图插单的鲁棒性。

三个部分（输出全部 [O]；变体设计为 [S]；R13B-ext 明确标注为
协议外变体，只回答"若路网随 seed 变化，R13 的插单塌缩结论是否
仍然成立"，不进入 R13 声明域）：

1. 攻击顺序变体（图 seed 1047512493 + 20260001..20260003）：
   - init_bet：初始介数降序（主协议）
   - recomp_bet：每步在诱导子图上重算介数再移除（动态攻击）
   - init_deg：初始度降序
   - rand5：5 个固定 seed 随机顺序的平均
   指标 E（全局效率）/ S（最大连通分量）/ P（连通率）各算 f50，
   报告各变体相对随机基线的比率——"枢纽结构弱"结论是否翻转。
2. 图密度探测（协议外，标注）：(N_NODES, EDGE_R) ∈ {(60,1.4),
   (30,1.8), (50,1.5)} × 图 seed 20260001..20260006，报告 ratioE/
   gap/hub 判定。
3. R13B-ext 跨图插单稳健性（协议外，标注）：patch 模块的
   generate_road_network 换图（订单/骑手/派生流协议不变），对 6 情景
   × 6 图（含 R13 实际图作为对照，应逐单复现 r13_results）跑
   run_scenario，比较插单率——"插单塌缩（0–5%）"是否跨图成立。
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

R13_PY = "r13_road_network.py"
R13_JSON = "r13_results.json"
R13B_JSON = "r13b_results.json"
ATTACK_SEED = 2026090901
F_GRID = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)
ORDER_SEEDS = (1047512493, 20260001, 20260002, 20260003)
DENSITY_PROBES = ((60, 1.4), (30, 1.8), (50, 1.5))
EXT_GRAPH_SEEDS = (20260001, 20260002, 20260003, 20260004, 20260005)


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


def _induced_metrics(g, removed: set) -> tuple[float, float, float]:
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
    seen = [False] * k
    max_comp = 0
    for s in range(k):
        if seen[s]:
            continue
        stack, cnt = [s], 0
        seen[s] = True
        while stack:
            x = stack.pop()
            cnt += 1
            for y, _w in adj[x]:
                if not seen[y]:
                    seen[y] = True
                    stack.append(y)
        max_comp = max(max_comp, cnt)
    D = [_dijkstra(k, adj, i) for i in range(k)]
    total_pairs = n0 * (n0 - 1) / 2.0
    e_sum = 0.0
    p_count = 0
    for i in range(k):
        for j in range(i + 1, k):
            if D[i][j] < math.inf:
                e_sum += 1.0 / D[i][j]
                p_count += 1
    return (max_comp / n0, e_sum / total_pairs, p_count / total_pairs)


def _bet_of(g, removed: set) -> list:
    """诱导子图上的（无权）介数中心性。"""
    n0 = len(g.nodes)
    rem = [i for i in range(n0) if i not in removed]
    idx = {old: new for new, old in enumerate(rem)}
    k = len(rem)
    adj = [[] for _ in range(k)]
    for u, v, w in g.edges:
        if u in idx and v in idx:
            iu, iv = idx[u], idx[v]
            adj[iu].append((iv, w))
            adj[iv].append((iu, w))
    bet = [0.0] * k
    for s in range(k):
        order = []
        dist = [-1] * k
        prev = [[] for _ in range(k)]
        sigma = [0.0] * k
        dist[s] = 0
        sigma[s] = 1.0
        queue = [s]
        for x in queue:
            order.append(x)
            for y, _w in adj[x]:
                if dist[y] < 0:
                    dist[y] = dist[x] + 1
                    queue.append(y)
                if dist[y] == dist[x] + 1:
                    sigma[y] += sigma[x]
                    prev[y].append(x)
        delta = [0.0] * k
        for x in reversed(order):
            for p in prev[x]:
                delta[p] += sigma[p] / sigma[x] * (1 + delta[x])
            if x != s:
                bet[x] += delta[x]
    return [bet[i] / 2.0 for i in range(k)]


def _attack_curve_variant(g, variant: str, rng: random.Random) -> dict:
    """变体攻击曲线。variant: init_bet | recomp_bet | init_deg | rand。"""
    n0 = len(g.nodes)
    bet0 = list(g.betweenness)
    deg0 = [0] * n0
    for u, v, _w in g.edges:
        deg0[u] += 1
        deg0[v] += 1
    removed: set = set()
    k_prev = 0
    curve = []
    for f in F_GRID:
        k = int(round(f * n0))
        # 从 k_prev 到 k：逐节点移除，顺序由变体决定
        while k_prev < k:
            if variant == "init_bet":
                nxt = max((i for i in range(n0) if i not in removed), key=lambda i: bet0[i])
            elif variant == "init_deg":
                nxt = max((i for i in range(n0) if i not in removed), key=lambda i: deg0[i])
            elif variant == "recomp_bet":
                bet = _bet_of(g, removed)
                rem_list = [i for i in range(n0) if i not in removed]
                nxt = rem_list[max(range(len(rem_list)), key=lambda j: bet[j])]
            else:  # rand
                cands = [i for i in range(n0) if i not in removed]
                nxt = cands[rng.randrange(len(cands))]
            removed.add(nxt)
            k_prev += 1
        s, e, p = _induced_metrics(g, removed)
        curve.append({"f": f, "S": s, "E": e, "P": p})
    base_s, base_e, base_p = _induced_metrics(g, set())
    return {"base": {"S": base_s, "E": base_e, "P": base_p}, "curve": curve}


def _f50(curve: dict, key: str):
    target = 0.5 * curve["base"][key]
    prev_f, prev_v = 0.0, curve["base"][key]
    for pt in curve["curve"]:
        v = pt[key]
        if v <= target + 1e-12:
            if prev_v - v > 1e-12:
                t = (prev_v - target) / (prev_v - v)
                return prev_f + t * (pt["f"] - prev_f)
            return pt["f"]
        prev_f, prev_v = pt["f"], v
    return None


def part1(module) -> list[dict]:
    rows = []
    for gi, gs in enumerate(ORDER_SEEDS):
        g = module.generate_road_network(gs)
        rand_curves = []
        for r_i in range(5):
            rng = random.Random(ATTACK_SEED + gi * 100 + r_i)
            rand_curves.append(_attack_curve_variant(g, "rand", rng))
        for variant in ("init_bet", "recomp_bet", "init_deg"):
            cv = _attack_curve_variant(g, variant, random.Random(0))
            row = {"graph_seed": gs, "variant": variant}
            for key in ("E", "S", "P"):
                f50_v = _f50(cv, key)
                f50_rand_avg = sum(_f50(rc, key) for rc in rand_curves) / len(rand_curves)
                row[f"f50_{key}"] = f50_v
                row[f"f50_{key}_rand"] = f50_rand_avg
                row[f"ratio_{key}"] = (f50_v / f50_rand_avg) if f50_rand_avg and f50_v is not None else None
            rows.append(row)
    return rows


def part2(module) -> list[dict]:
    rows = []
    for nn, er in DENSITY_PROBES:
        for i, gs in enumerate(20260001 + j for j in range(6)):
            g = module.generate_road_network(gs, n_nodes=nn, edge_r=er)
            n0 = len(g.nodes)
            bet = list(g.betweenness)
            targeted = sorted(range(n0), key=lambda x: -bet[x])
            rng = random.Random(ATTACK_SEED + i)
            rnd = list(range(n0))
            rng.shuffle(rnd)
            ct = _attack_curve_variant(g, "init_bet", None)  # 用 bet0 顺序
            cr = _attack_curve_variant(g, "rand", rng)
            f50e_t = _f50(ct, "E")
            f50e_r = _f50(cr, "E")
            e_t20 = next(x["E"] for x in ct["curve"] if abs(x["f"] - 0.2) < 1e-9)
            e_r20 = next(x["E"] for x in cr["curve"] if abs(x["f"] - 0.2) < 1e-9)
            rows.append({
                "probe": f"({nn},{er})", "graph_seed": gs, "n": n0,
                "f50E_targeted": f50e_t, "f50E_random": f50e_r,
                "ratioE": (f50e_t / f50e_r) if f50e_r and f50e_t is not None else None,
                "gapE_at_0.2": e_r20 - e_t20,
            })
    return rows


def part3(module) -> dict:
    """R13B-ext：换图重跑（协议外变体）。patch generate_road_network 只换图，
    订单/骑手/派生流协议全部不变。含 R13 实际图对照（应逐单复现）。"""
    r13 = json.loads(Path(R13_JSON).read_text(encoding="utf-8"))
    graphs = [module.generate_road_network(gs) for gs in (1047512493, *EXT_GRAPH_SEEDS)]
    original = module.generate_road_network
    rows = []
    control_ok = True
    for gi, g in enumerate(graphs):
        module.generate_road_network = lambda _gs, g=g: g
        try:
            for scenario in module.SCENARIOS:
                r = module.run_scenario(
                    scenario=scenario, seed=20260909, n_riders=module.N_RIDERS,
                    slack=module.SLACK, delta=1.0, alpha=0.10, m=module.M_DEFAULT,
                    detour_cap=module.A_DETOUR_CAP_DEFAULT, eta_mode="dynamic",
                    prep_max=module.PREP_MAX_DEFAULT,
                    demand_rain=module.DEMAND_RAIN_DEFAULT,
                    supply_rain=module.SUPPLY_RAIN_DEFAULT,
                    nc_max=module.NC_MAX_DEFAULT,
                    priority_fee=module.PRIORITY_FEE_DEFAULT,
                    elasticity=module.DEMAND_ELASTICITY_DEFAULT)
                sm = r["summary"]
                st = sm["treatment"]
                rows.append({
                    "graph_seed": (1047512493, *EXT_GRAPH_SEEDS)[gi],
                    "is_r13_control": gi == 0,
                    "scenario": sm["scenario"],
                    "n_c": st["n_c"], "n_inserted": st["n_inserted"],
                    "insertion_rate": sm["insertion_rate"],
                    "b_eta0_risk_treat": sm["b_eta0_risk_treat"],
                    "sys_total_mean": st["sys_total_mean"],
                })
                if gi == 0:
                    stored = next(x for x in r13["results"]
                                  if x["summary"]["scenario"] == sm["scenario"])
                    if stored["summary"]["insertion_rate"] != sm["insertion_rate"]:
                        control_ok = False
                        print(f"  [控制失败] {sm['scenario']}: 复现 {sm['insertion_rate']} "
                              f"vs 记录 {stored['summary']['insertion_rate']}")
        finally:
            module.generate_road_network = original
    return {"rows": rows, "control_ok": control_ok}


def main() -> int:
    module = _load("r13_road_network", R13_PY)
    print("== part 1: attack order variants ==")
    p1 = part1(module)
    for row in p1:
        print(f"  gs={row['graph_seed']} {row['variant']:<10} "
              f"ratioE={row['ratio_E']:.3f} ratioS={row['ratio_S']:.3f} ratioP={row['ratio_P']:.3f}")
    print("== part 2: density probes (outside declared domain) ==")
    p2 = part2(module)
    for probe in ("(60,1.4)", "(30,1.8)", "(50,1.5)"):
        sub = [r for r in p2 if r["probe"] == probe]
        ratio = sum(r["ratioE"] for r in sub if r["ratioE"]) / len(sub)
        gap = sum(r["gapE_at_0.2"] for r in sub) / len(sub)
        ns = [r["n"] for r in sub]
        print(f"  probe {probe}: n∈[{min(ns)},{max(ns)}] ratioE_mean={ratio:.3f} "
              f"gap_mean={gap:.3f} -> {'hub_present' if ratio <= 0.85 and gap >= 0.05 else 'hub_poor'}")
    print("== part 3: R13B-ext cross-graph insertion (outside declared domain) ==")
    p3 = part3(module)
    print(f"  控制（R13 实际图逐单复现）: {'OK' if p3['control_ok'] else 'FAILED'}")
    header = f"  {'scenario':<15}" + "".join(f"{'G'+str(i):>8}" for i in range(6))
    print(header)
    for sc in [s.name for s in module.SCENARIOS]:
        line = f"  {sc:<15}"
        for i in range(6):
            row = next(r for r in p3["rows"] if r["scenario"] == sc and r["graph_seed"] == (1047512493, *EXT_GRAPH_SEEDS)[i])
            line += f"{row['insertion_rate']*100:>7.1f}%"
        print(line)
    # 汇总判定：5 张新图的插单率分布
    rates = [r["insertion_rate"] for r in p3["rows"] if not r["is_r13_control"]]
    print(f"  新图插单率: min={min(rates)*100:.1f}% max={max(rates)*100:.1f}% "
          f"mean={sum(rates)/len(rates)*100:.1f}%")
    # 保存 CSV（分节：part1/part2 字段不同，取并集）
    fields = list(dict.fromkeys(["section", *p1[0].keys(), *p2[0].keys()]))
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=Path("."),
                            prefix=".r13b-adv-", suffix=".tmp", delete=False) as handle:
        temp = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in p1:
            writer.writerow({"section": "part1_order_variants", **row})
        for row in p2:
            writer.writerow({"section": "part2_density_probes", **row})
    temp.replace("r13b_adversarial_results.csv")
    json.dump({"part1": p1, "part2": p2, "part3": p3},
              open("r13b_adversarial_results.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=float)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
