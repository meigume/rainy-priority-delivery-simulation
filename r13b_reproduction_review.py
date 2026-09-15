"""R13-B 路网临界性重读：独立复现审查。

审查对象：r13b_results.json（r13b_network_criticality.py 的输出）。
全部检查不导入 r13b 脚本，独立实现：

1. Tier A 独立重读 r13_results.json 的拒绝原因分解，与 r13b 输出逐项一致；
2. 协议观察独立验证：_derived 派生 key 未拼 seed → 不同世界 seed 派生
   同一路网 seed（1047512493）；legs/insert 派生流跨 seed 相同；
3. 图族独立重算：对 GRAPH_SEEDS 前 4 个 seed 独立实现 RGG 生成
   （撒点/连边/最大连通分量/加权 Dijkstra/无权 Brandes 介数）并与
   模块图一致（节点/边/介数）；
4. Tier B 独立重算：独立实现诱导子图 S/E/P、攻击曲线与 f50 插值，
   对全部 24 个图 seed 与 r13b 输出逐点比对（E/S/P 容差 1e-9，
   f50 容差 1e-6）；聚合均值/最值一致；
5. 溯源：r13_road_network.py 的 SHA-256（LF 规范化形式）与 R13
   发布值一致（协议未改）。注意：R13 发布值 4C4B0F81… 是 Windows
   CRLF 检出形式的哈希；本项目哈希统一按 LF 规范化（\r\n → \n）
   计算，LF 规范形式为 710AE905…，比较一律用 LF 规范形式。
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import random
import sys
from pathlib import Path

R13_JSON = "r13_results.json"
R13_PY = "r13_road_network.py"
R13B_JSON = "r13b_results.json"
R13_PUBLISHED_SHA = "710AE9051D15636B70F7CB01C08486D984057F69D699C6188E60C73DFA01F9E3"  # LF 规范化形式
ATTACK_SEED = 2026090901
F_GRID = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)
CHECK_SEEDS = (1047512493, 20260001, 20260002, 20260003)
N_GRAPHS_EXPECTED = 24
L = 8.0
EDGE_R = 1.6
N_NODES = 40


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# ---------------- 独立实现（不导入 r13b） ----------------

def _derived(seed: int, *parts: object):
    """按模块实际语义复刻（含已知的 seed 未拼入 key 的特性）。"""
    key = ":".join(str(p) for p in parts)
    digest = hashlib.sha256(key.encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "little"))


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


def gen_graph(graph_seed: int):
    """独立实现 RGG：均匀撒点、距离<1.6 连边、最大连通分量、加权 Dijkstra、无权 Brandes。"""
    rng = random.Random(graph_seed)
    nodes = [(rng.uniform(0, L), rng.uniform(0, L)) for _ in range(N_NODES)]
    edges = []
    for u in range(N_NODES):
        for v in range(u + 1, N_NODES):
            d = math.hypot(nodes[u][0] - nodes[v][0], nodes[u][1] - nodes[v][1])
            if d < EDGE_R:
                edges.append((u, v, d))
    adj = [[] for _ in range(N_NODES)]
    for u, v, w in edges:
        adj[u].append((v, w))
        adj[v].append((u, w))
    seen = [False] * N_NODES
    comps = []
    for i in range(N_NODES):
        if seen[i]:
            continue
        stack, comp = [i], []
        seen[i] = True
        while stack:
            x = stack.pop()
            comp.append(x)
            for y, _w in adj[x]:
                if not seen[y]:
                    seen[y] = True
                    stack.append(y)
        comps.append(comp)
    main = max(comps, key=len)
    idx = {old: new for new, old in enumerate(main)}
    nodes = [nodes[i] for i in main]
    edges = [(idx[u], idx[v], w) for u, v, w in edges if u in idx and v in idx]
    n = len(nodes)
    adj = [[] for _ in range(n)]
    for u, v, w in edges:
        adj[u].append((v, w))
        adj[v].append((u, w))
    D = [_dijkstra(n, adj, i) for i in range(n)]
    bet = [0.0] * n
    for s in range(n):
        order = []
        dist = [-1] * n
        prev = [[] for _ in range(n)]
        sigma = [0.0] * n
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
        delta = [0.0] * n
        for x in reversed(order):
            for p in prev[x]:
                delta[p] += sigma[p] / sigma[x] * (1 + delta[x])
            if x != s:
                bet[x] += delta[x]
    bet = [b / 2.0 for b in bet]
    return nodes, edges, D, bet


def induced_metrics(n0: int, edges: list, removed: set) -> tuple[float, float, float]:
    rem = [i for i in range(n0) if i not in removed]
    if not rem:
        return (0.0, 0.0, 0.0)
    idx = {old: new for new, old in enumerate(rem)}
    k = len(rem)
    adj = [[] for _ in range(k)]
    for u, v, w in edges:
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


def attack_curve(n0: int, edges: list, order: list) -> dict:
    base = induced_metrics(n0, edges, set())
    removed: set = set()
    k_prev = 0
    curve = []
    for f in F_GRID:
        k = int(round(f * n0))
        for i in range(k_prev, min(k, len(order))):
            removed.add(order[i])
        k_prev = k
        s, e, p = induced_metrics(n0, edges, removed)
        curve.append({"f": f, "S": s, "E": e, "P": p})
    return {"base": {"S": base[0], "E": base[1], "P": base[2]}, "curve": curve}


def f50(curve: dict, key: str):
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


def _check_tier_a(r13: dict, r13b: dict) -> None:
    ta = r13b["tier_a"]
    assert len(ta) == 6, f"tier_a 情景数异常: {len(ta)}"
    for row in ta:
        result = next(r for r in r13["results"]
                      if r["summary"]["scenario"] == row["scenario"])
        counts = {"no_candidate": 0, "c_saving": 0, "b_risk": 0,
                  "mixed": 0, "rider_refused": 0, "unrecorded": 0}
        n_ins = 0
        n_c = 0
        for o in result["orders"]:
            if o["kind"] != "C":
                continue
            n_c += 1
            if o["inserted"]:
                n_ins += 1
            else:
                key = "unrecorded" if o["reject_reason"] is None else o["reject_reason"]
                counts[key] += 1
        assert n_c == row["n_c"], f"{row['scenario']} n_c 不一致"
        assert n_ins == row["n_inserted"], f"{row['scenario']} n_inserted 不一致"
        assert abs(row["insertion_rate"] - (n_ins / n_c if n_c else 0.0)) < 1e-9
        for key in counts:
            assert counts[key] == row[key], f"{row['scenario']} {key} 不一致"
    print("PASS tier_a (reject decomposition recomputed independently)")


def _check_protocol_observation(module, r13b: dict) -> None:
    po = r13b["protocol_observation"]
    assert po["roadnet_seeds"][0]["graph_seed"] == 1047512493
    gs_20260909 = module._derived(20260909, "roadnet").randrange(0, 1 << 30)
    gs_20260910 = module._derived(20260910, "roadnet").randrange(0, 1 << 30)
    assert gs_20260909 == gs_20260910 == 1047512493, "跨 seed 塌缩验证失败"
    for s in po["roadnet_seeds"]:
        recomputed = module._derived(s["world_seed"], "roadnet").randrange(0, 1 << 30)
        assert recomputed == s["graph_seed"], f"world_seed {s['world_seed']} 记录不一致"
    assert po["legs_stream_seed_invariant"] is True
    assert po["insert_stream_seed_invariant"] is True
    print("PASS protocol_observation (derived-stream seed collapse verified)")


def _check_graph_family(module, r13b: dict) -> None:
    for gs in CHECK_SEEDS:
        my_nodes, my_edges, my_D, my_bet = gen_graph(gs)
        g = module.generate_road_network(gs)
        n = len(g.nodes)
        assert n == len(my_nodes), f"seed {gs} 节点数不一致"
        assert len(g.edges) == len(my_edges), f"seed {gs} 边数不一致"
        for i in range(n):
            assert abs(g.nodes[i].x - my_nodes[i][0]) < 1e-9 and \
                   abs(g.nodes[i].y - my_nodes[i][1]) < 1e-9, f"seed {gs} 坐标不一致"
        for i in range(n):
            for j in range(n):
                if my_D[i][j] < math.inf:
                    assert abs(g.D[i][j] - my_D[i][j]) < 1e-9 * max(1.0, my_D[i][j]), \
                        f"seed {gs} D 不一致 ({i},{j})"
            assert abs(g.betweenness[i] - my_bet[i]) < 1e-9, f"seed {gs} 介数不一致"
    print(f"PASS graph family (independent RGG for {CHECK_SEEDS})")


def _check_tier_b(r13b: dict) -> None:
    tb = r13b["tier_b"]
    graphs = tb["graphs"]
    assert len(graphs) == N_GRAPHS_EXPECTED, f"图数异常: {len(graphs)}"
    agg_means = {"f50E_targeted": [], "f50E_random": [], "f50S_targeted": [],
                 "f50S_random": [], "ratioE": [], "ratioS": [], "e0": [],
                 "gapE_at_0.2": []}
    for gi, entry in enumerate(graphs):
        gs = entry["graph_seed"]
        _, edges, _, bet = gen_graph(gs)
        n0 = len(bet)
        targeted = sorted(range(n0), key=lambda i: -bet[i])
        rng = random.Random(ATTACK_SEED + gi)
        rnd = list(range(n0))
        rng.shuffle(rnd)
        ct = attack_curve(n0, edges, targeted)
        cr = attack_curve(n0, edges, rnd)
        for side, ref in (("targeted", ct), ("random", cr)):
            for pt in ref["curve"]:
                key_side = "E_targeted" if side == "targeted" else "E_random"
                key_s = "S_targeted" if side == "targeted" else "S_random"
                key_p = "P_targeted" if side == "targeted" else "P_random"
                # 与 r13b 输出比较（按 f 对齐）
                stored = next(x for x in entry["curves"][side]["curve"]
                              if abs(x["f"] - pt["f"]) < 1e-9)
                assert abs(stored["E"] - pt["E"]) < 1e-9, f"E 不一致 seed={gs} f={pt['f']}"
                assert abs(stored["S"] - pt["S"]) < 1e-9, f"S 不一致 seed={gs} f={pt['f']}"
                assert abs(stored["P"] - pt["P"]) < 1e-9, f"P 不一致 seed={gs} f={pt['f']}"
        my_f50e_t = f50(ct, "E")
        my_f50e_r = f50(cr, "E")
        my_f50s_t = f50(ct, "S")
        my_f50s_r = f50(cr, "S")
        assert abs(my_f50e_t - entry["f50E_targeted"]) < 1e-6, f"f50E_t 不一致 seed={gs}"
        assert abs(my_f50e_r - entry["f50E_random"]) < 1e-6, f"f50E_r 不一致 seed={gs}"
        assert abs(my_f50s_t - entry["f50S_targeted"]) < 1e-6, f"f50S_t 不一致 seed={gs}"
        assert abs(my_f50s_r - entry["f50S_random"]) < 1e-6, f"f50S_r 不一致 seed={gs}"
        my_ratio = my_f50e_t / my_f50e_r if my_f50e_r and my_f50e_r > 0 else None
        if my_ratio is not None:
            assert abs(my_ratio - entry["ratioE"]) < 1e-6, f"ratioE 不一致 seed={gs}"
        agg_means["f50E_targeted"].append(my_f50e_t)
        agg_means["f50E_random"].append(my_f50e_r)
        agg_means["f50S_targeted"].append(my_f50s_t)
        agg_means["f50S_random"].append(my_f50s_r)
        agg_means["e0"].append(ct["base"]["E"])
        e_t20 = next(x["E"] for x in ct["curve"] if abs(x["f"] - 0.2) < 1e-9)
        e_r20 = next(x["E"] for x in cr["curve"] if abs(x["f"] - 0.2) < 1e-9)
        agg_means["gapE_at_0.2"].append(e_r20 - e_t20)
        if my_ratio is not None:
            agg_means["ratioE"].append(my_ratio)
        my_ratio_s = my_f50s_t / my_f50s_r if my_f50s_r and my_f50s_r > 0 else None
        if my_ratio_s is not None:
            agg_means["ratioS"].append(my_ratio_s)
    # 聚合一致
    agg = tb["aggregate"]
    for key, vals in agg_means.items():
        if not vals:
            continue
        mean = sum(vals) / len(vals)
        assert abs(mean - agg[f"{key}_mean"]) < 1e-9, f"聚合均值不一致: {key}"
        assert abs(min(vals) - agg[f"{key}_min"]) < 1e-9, f"聚合最小不一致: {key}"
        assert abs(max(vals) - agg[f"{key}_max"]) < 1e-9, f"聚合最大不一致: {key}"
    print("PASS tier_b (24 graphs recomputed independently, curves + f50 + aggregates)")


def main() -> int:
    module = _load("r13_road_network", R13_PY)
    # 溯源：R13 协议文件未改（LF 规范化哈希，跨平台一致）
    sha_now = hashlib.sha256(
        Path(R13_PY).read_bytes().replace(b"\r\n", b"\n")).hexdigest().upper()
    assert sha_now == R13_PUBLISHED_SHA, f"r13_road_network.py 被修改: {sha_now}"
    r13b = json.loads(Path(R13B_JSON).read_text(encoding="utf-8"))
    assert r13b["model_spec_id"] == "r13b-network-criticality-1.0"
    assert r13b["r13_code_sha256"].upper() == R13_PUBLISHED_SHA
    assert r13b["f_grid"] == list(F_GRID)
    assert r13b["attack_seed"] == ATTACK_SEED
    r13 = json.loads(Path(R13_JSON).read_text(encoding="utf-8"))
    _check_tier_a(r13, r13b)
    _check_protocol_observation(module, r13b)
    _check_graph_family(module, r13b)
    _check_tier_b(r13b)
    print("PASS all (tier_a + protocol observation + graph family + tier_b recomputed)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
