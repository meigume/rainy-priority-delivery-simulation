"""R13-B 路网临界性重读：拒绝原因分解 + 关键节点攻击（纯重读，不改配送协议）。

优化阶段第六版的路网补遗（见 docs/r13b-editorial-decision.md 与
PUBLICATIONS.md 的 P-r13b）：

- 不做任何新的配送模拟。Tier A 直接重读 r13_results.json 里每个 C
  订单的拒绝原因（reject_reason），回答"路网插单失败到底被什么卡住"：
  - no_candidate：当时没有在途送 B 的骑手（= "顺路稀有"）；
  - c_saving：有候选但 C 的预测提速 < delta（= "提速不值"）；
  - b_risk：候选合格但 B 风险 > alpha（= "没余量"）；
  - rider_refused / mixed：A 拒绝或混合约束。
- 协议观察（[O] 发现）：r13_road_network._derived 的派生 key 未拼入
  seed（`":".join(str(p) for p in parts)` 只含 parts）——任意世界
  seed 派生同一路网 seed 1047512493（24 节点、52 边），R13 的
  6 情景 × 多 seed 复现共用同一张图；legs/prep/insert 派生流亦跨
  seed 塌缩（CRN 不受影响：同一 seed 内基准/处理仍共享同一派生流）。
  本文件不修改该实现（协议冻结），只记录该事实。
- Tier B 网络层"关键节点攻击"（方法借电网蓄意攻击与路网渗流文献，
  [F] 见 evidence）：对 R13 同一路网生成器（generate_road_network +
  同一参数 N_NODES=40, EDGE_R=1.6）在声明的图 seed 列表
  GRAPH_SEEDS（首项 = R13 实际图）下生成的图，按初始介数降序逐个
  移除节点（对照组随机移除），测 最大连通分量 S / 全局效率 E /
  连通率 P 随移除比例 f 的衰减，回答"RGG 路网族是否存在拔一个就崩
  的承重墙节点"。注意：Tier B 是网络层重算，不重跑配送世界。
- 证据标签：Tier A/B 输出全部 [O]；攻击设计（初始介数排序、随机
  对照组、效率指标、网格、GRAPH_SEEDS 列表）为 [S]；真实街网中心性
  基线为 [F]。
- 配送随机协议完全未改：r13_road_network.py 只被导入取图/取函数，
  配送世界一个都不跑；R13 的 [O] 数字原样保留。

确定性：Tier B 全部随机性来自固定 seed（ATTACK_SEED + 图序号），
无未播种随机；GRAPH_SEEDS 为声明列表，不挑 seed（首项为 R13 实际
图，其余为连续声明的合成 seed）。
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import math
import random
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

L = 8.0
N_GRAPHS = 24                 # [S] 分析图数（含 R13 实际图）
GRAPH_SEEDS = (1047512493,) + tuple(20260001 + i for i in range(N_GRAPHS - 1))
                              # [S] 声明的图 seed 列表：首项 = R13 实际路网
ATTACK_SEED = 2026090901      # [S] 随机攻击对照组种子（固定，不挑）
F_GRID = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)  # [S] 移除比例网格
R13_JSON = "r13_results.json"
R13_PY = "r13_road_network.py"
MODEL_SPEC_ID = "r13b-network-criticality-1.0"
HUB_RATIO_THRESHOLD = 0.85    # [S] 判定枢纽结构的 f50E 比率阈值（<=0.85 视为有枢纽）
HUB_GAP_THRESHOLD = 0.05      # [S] 判定枢纽结构的 f=0.2 处 E 差距阈值

_sha_cache: dict[str, str] = {}


def _sha256(path: str) -> str:
    """文件 SHA-256（LF 规范化：\r\n → \n）。

    Git 在 Windows 检出为 CRLF、Linux 为 LF，直接哈希文件字节会得到
    平台相关的值（CI 与本地不一致）。统一按 LF 规范形式哈希，使记录
    跨平台可复现。
    """
    if path not in _sha_cache:
        data = Path(path).read_bytes().replace(b"\r\n", b"\n")
        _sha_cache[path] = hashlib.sha256(data).hexdigest()
    return _sha_cache[path]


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


def gini(values: list[float]) -> float:
    values = sorted(values)
    n = len(values)
    if n == 0:
        return 0.0
    cum = 0.0
    for i, v in enumerate(values):
        cum += (2 * (i + 1) - n - 1) * v
    mean = sum(values) / n
    if mean <= 0:
        return 0.0
    return cum / (n * n * mean)


# ---------------- Tier A：拒绝原因分解（重读 r13_results.json） ----------------

def tier_a(r13_results: dict) -> list[dict]:
    from collections import Counter
    rows_out = []
    for result in r13_results["results"]:
        sm = result["summary"]
        reasons: Counter = Counter()
        for row in result["orders"]:
            if row["kind"] != "C":
                continue
            if row["inserted"]:
                reasons["inserted"] += 1
            else:
                r = row["reject_reason"]
                reasons["unrecorded" if r is None else r] += 1
        n_c = sum(1 for row in result["orders"] if row["kind"] == "C")
        n_inserted = reasons["inserted"]
        rows_out.append({
            "scenario": sm["scenario"], "n_c": n_c, "n_inserted": n_inserted,
            "insertion_rate": n_inserted / n_c if n_c else 0.0,
            "no_candidate": reasons["no_candidate"],
            "c_saving": reasons["c_saving"],
            "b_risk": reasons["b_risk"],
            "mixed": reasons["mixed"],
            "rider_refused": reasons["rider_refused"],
            "unrecorded": reasons["unrecorded"],
        })
    return rows_out


# ---------------- 协议观察：_derived 跨 seed 塌缩 ----------------

def protocol_observation(module) -> dict:
    """记录 _derived 的派生 key 未拼 seed 的事实（[O]）。"""
    seeds = []
    for world_seed in (20260909, 20260910, 20260911, 20260932):
        gs = module._derived(world_seed, "roadnet").randrange(0, 1 << 30)
        seeds.append({"world_seed": world_seed, "graph_seed": gs})
    legs_same = (module._derived(20260909, "legs", 5).randrange(0, 1 << 30)
                 == module._derived(20260910, "legs", 5).randrange(0, 1 << 30))
    insert_same = (module._derived(20260909, "insert", 5, 3).randrange(0, 1 << 30)
                   == module._derived(20260910, "insert", 5, 3).randrange(0, 1 << 30))
    return {"roadnet_seeds": seeds,
            "legs_stream_seed_invariant": legs_same,
            "insert_stream_seed_invariant": insert_same,
            "note": "R13 的 6 情景 × 多 seed 复现共用同一路网（graph_seed 1047512493）；"
                    "派生流（legs/prep/insert）跨 seed 相同。CRN 不受影响。",
            "evidence": "r13b_network_criticality.py protocol_observation（重算 _derived）"}


# ---------------- Tier B：关键节点攻击（网络层重算） ----------------

def _induced_metrics(g, removed: set) -> tuple[float, float, float]:
    """在移除 removed 后的诱导子图上算 S/E/P（按原始节点数归一）。"""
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


def _attack_curve(g, order: list, grid=F_GRID) -> dict:
    base_s, base_e, base_p = _induced_metrics(g, set())
    removed: set = set()
    k_prev = 0
    curve = []
    n0 = len(g.nodes)
    for f in grid:
        k = int(round(f * n0))
        for i in range(k_prev, min(k, len(order))):
            removed.add(order[i])
        k_prev = k
        s, e, p = _induced_metrics(g, removed)
        curve.append({"f": f, "k": k, "S": s, "E": e, "P": p})
    return {"base": {"S": base_s, "E": base_e, "P": base_p}, "curve": curve}


def _f50(curve: dict, key: str):
    """指标降到 0.5×base 的最小移除比例（线性插值）。"""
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


def _graph_stats(g) -> dict:
    n = len(g.nodes)
    deg = [0] * n
    for u, v, _w in g.edges:
        deg[u] += 1
        deg[v] += 1
    mean_deg = sum(deg) / n if n else 0.0
    std_deg = math.sqrt(sum((d - mean_deg) ** 2 for d in deg) / n) if n else 0.0
    bet = list(g.betweenness)
    mean_bet = sum(bet) / n if n else 0.0
    return {
        "n": n, "m": len(g.edges), "avg_deg": mean_deg,
        "deg_cv": std_deg / mean_deg if mean_deg else 0.0,
        "bet_gini": gini(bet),
        "bet_max_mean": (max(bet) / mean_bet) if mean_bet > 0 else 0.0,
    }


def _analyze_graph(module, graph_seed: int, graph_index: int) -> dict:
    g = module.generate_road_network(graph_seed)
    n = len(g.nodes)
    stats = _graph_stats(g)
    bet = list(g.betweenness)
    targeted = sorted(range(n), key=lambda i: -bet[i])
    rng = random.Random(ATTACK_SEED + graph_index)
    random_order = list(range(n))
    rng.shuffle(random_order)
    ct = _attack_curve(g, targeted)
    cr = _attack_curve(g, random_order)
    f50e_t = _f50(ct, "E")
    f50e_r = _f50(cr, "E")
    f50s_t = _f50(ct, "S")
    f50s_r = _f50(cr, "S")
    e0 = ct["base"]["E"]
    e_t20 = next(pt["E"] for pt in ct["curve"] if abs(pt["f"] - 0.2) < 1e-9)
    e_r20 = next(pt["E"] for pt in cr["curve"] if abs(pt["f"] - 0.2) < 1e-9)
    ratio_e = (f50e_t / f50e_r) if (f50e_t is not None and f50e_r and f50e_r > 0) else None
    ratio_s = (f50s_t / f50s_r) if (f50s_t is not None and f50s_r and f50s_r > 0) else None
    return {
        "graph_seed": graph_seed, "is_r13_graph": graph_index == 0,
        **stats,
        "e0": e0,
        "f50E_targeted": f50e_t, "f50E_random": f50e_r,
        "f50S_targeted": f50s_t, "f50S_random": f50s_r,
        "ratioE": ratio_e, "ratioS": ratio_s,
        "E_targeted_at_0.2": e_t20, "E_random_at_0.2": e_r20,
        "gapE_at_0.2": e_r20 - e_t20,
        "curves": {"targeted": ct, "random": cr},
    }


def _mean(vals: list) -> float:
    return sum(vals) / len(vals) if vals else 0.0


def tier_b(module, n_graphs: int = N_GRAPHS) -> dict:
    seeds = GRAPH_SEEDS[:n_graphs]
    graphs = [_analyze_graph(module, gs, i) for i, gs in enumerate(seeds)]
    agg = {}
    for key in ("n", "m", "avg_deg", "deg_cv", "bet_gini", "bet_max_mean", "e0",
                "f50E_targeted", "f50E_random", "f50S_targeted", "f50S_random",
                "ratioE", "ratioS", "E_targeted_at_0.2", "E_random_at_0.2",
                "gapE_at_0.2"):
        vals = [g[key] for g in graphs if g[key] is not None]
        agg[f"{key}_mean"] = _mean(vals)
        agg[f"{key}_min"] = min(vals) if vals else None
        agg[f"{key}_max"] = max(vals) if vals else None
    mean_ratio = agg["ratioE_mean"]
    mean_gap = agg["gapE_at_0.2_mean"]
    if mean_ratio is None:
        verdict = "indeterminate"
    elif mean_ratio <= HUB_RATIO_THRESHOLD and mean_gap >= HUB_GAP_THRESHOLD:
        verdict = "hub_present"
    else:
        verdict = "hub_poor"
    agg["hub_verdict"] = verdict
    return {"graphs": graphs, "aggregate": agg}


# ---------------- 自检与主流程 ----------------

def _self_check(module) -> None:
    # 1) Tier A：分类总数 = n_c；插单率与汇总一致；无未记录拒绝原因
    r13 = json.loads(Path(R13_JSON).read_text(encoding="utf-8"))
    ta = tier_a(r13)
    for row in ta:
        total = row["n_inserted"] + row["no_candidate"] + row["c_saving"] \
            + row["b_risk"] + row["mixed"] + row["rider_refused"] + row["unrecorded"]
        assert total == row["n_c"], f"{row['scenario']} 分类总数不一致"
        assert row["unrecorded"] == 0, f"{row['scenario']} 存在未记录拒绝原因"
        sm = next(r["summary"] for r in r13["results"] if r["summary"]["scenario"] == row["scenario"])
        assert abs(row["insertion_rate"] - sm["insertion_rate"]) < 1e-9, \
            f"{row['scenario']} 插单率与汇总不一致"
    # 2) 协议观察：_derived 跨 seed 塌缩（记录为 [O] 事实）
    po = protocol_observation(module)
    assert po["legs_stream_seed_invariant"] is True and po["insert_stream_seed_invariant"] is True
    assert len({s["graph_seed"] for s in po["roadnet_seeds"]}) == 1, "路网 seed 未塌缩"
    assert po["roadnet_seeds"][0]["graph_seed"] == 1047512493
    # 3) Tier B 图身份：R13 实际图（graph_seed 1047512493）与主运行记录一致
    g0 = _analyze_graph(module, 1047512493, 0)
    assert g0["n"] == 24 and g0["m"] == 52, f"R13 主图身份不符: {g0['n']} 节点 {g0['m']} 边"
    stored_bet = r13["results"][0]["summary"]["graph_betweenness"]
    gg = module.generate_road_network(1047512493)
    assert len(stored_bet) == len(gg.betweenness)
    for a, b in zip(stored_bet, gg.betweenness):
        assert abs(a - b) < 1e-12, "介数与 R13 记录不一致"
    # 4) 确定性：同一图两次攻击完全一致
    g1 = _analyze_graph(module, 1047512493, 0)
    g2 = _analyze_graph(module, 1047512493, 0)
    for key in ("e0", "f50E_targeted", "f50E_random", "ratioE"):
        assert g1[key] == g2[key], f"确定性破坏: {key}"
    # 5) 单调性：S/E/P 随 f 只降不升；S(0)=1；E(0)>0
    for side in ("targeted", "random"):
        curve = g1["curves"][side]
        assert abs(curve["base"]["S"] - 1.0) < 1e-12, "初始图应连通"
        assert curve["base"]["E"] > 0.0
        prev_s = prev_e = prev_p = math.inf
        for pt in curve["curve"]:
            assert pt["S"] <= prev_s + 1e-12 and pt["E"] <= prev_e + 1e-12 \
                and pt["P"] <= prev_p + 1e-12, "曲线不单调"
            prev_s, prev_e, prev_p = pt["S"], pt["E"], pt["P"]
    # 6) 攻击顺序：targeted 按初始介数降序
    bet = list(gg.betweenness)
    order = sorted(range(len(bet)), key=lambda i: -bet[i])
    assert all(bet[order[i]] >= bet[order[i + 1]] - 1e-12 for i in range(len(order) - 1))
    # 7) 图族多样性：声明的图 seed 列表内图互不相同（非塌缩）
    ns = {len(module.generate_road_network(gs).nodes) for gs in GRAPH_SEEDS[:4]}
    assert len(ns) >= 2, f"图族塌缩（节点数都相同）: {ns}"
    print("self-check: ok (r13b network criticality; reject decomposition + attack curves + seed-collapse observation)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-graphs", type=int, default=N_GRAPHS)
    parser.add_argument("--csv", metavar="PATH")
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    module = _load("r13_road_network", R13_PY)
    if args.self_check:
        _self_check(module)
        return
    r13 = json.loads(Path(R13_JSON).read_text(encoding="utf-8"))
    ta = tier_a(r13)
    po = protocol_observation(module)
    tb = tier_b(module, args.n_graphs)
    verdict_txt = {
        "hub_present": "枢纽结构存在：定向移除显著快于随机——路网存在承重墙节点",
        "hub_poor": "枢纽结构弱：定向与随机移除接近——RGG 无承重墙节点，风险放大是负载/几何效应",
        "indeterminate": "无法判定",
    }[tb["aggregate"]["hub_verdict"]]
    output = {
        "model_spec_id": MODEL_SPEC_ID,
        "r13_results_sha256": _sha256(R13_JSON),
        "r13_code_sha256": _sha256(R13_PY),
        "n_graphs": args.n_graphs, "attack_seed": ATTACK_SEED,
        "f_grid": list(F_GRID), "graph_seeds": list(GRAPH_SEEDS[:args.n_graphs]),
        "protocol_observation": po,
        "tier_a": ta,
        "tier_b": tb,
        "hub_verdict": tb["aggregate"]["hub_verdict"],
        "hub_verdict_text": verdict_txt,
    }
    if args.csv:
        _write_csv(args.csv, ta, tb)
    print(json.dumps(output, ensure_ascii=False, indent=2, default=float))


def _write_csv(path: str, ta: list[dict], tb: dict) -> None:
    output = Path(path)
    fieldnames = ["kind", "scenario", "n_c", "n_inserted", "insertion_rate",
                  "no_candidate", "c_saving", "b_risk", "mixed", "rider_refused",
                  "unrecorded",
                  "graph_seed", "is_r13_graph", "n_nodes", "n_edges", "avg_deg",
                  "deg_cv", "bet_gini", "bet_max_mean", "e0", "f50E_targeted",
                  "f50E_random", "f50S_targeted", "f50S_random", "ratioE", "ratioS",
                  "E_targeted_at_0.2", "E_random_at_0.2", "gapE_at_0.2"]
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=output.parent,
                            prefix=".r13b-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in ta:
            writer.writerow({"kind": "tier_a", **row})
        for g in tb["graphs"]:
            writer.writerow({"kind": "tier_b", "scenario": "",
                             "graph_seed": g["graph_seed"],
                             "is_r13_graph": g["is_r13_graph"],
                             "n_nodes": g["n"], "n_edges": g["m"],
                             **{k: v for k, v in g.items() if k in fieldnames}})
    temporary.replace(output)


if __name__ == "__main__":
    main()
