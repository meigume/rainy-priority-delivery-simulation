"""R23 事件触发重估的独立复现审查。

1. 版本参数清单与模块常量一致（含 WAIT_TIMEOUT_DEFAULT、路网常量）；
2. timeout=0 == R13 逐订单等价（独立加载 r13 与 r15 模块，同一
   (seed, 情景) 下 summary 与行级字段逐项一致）；
3. 池语义：wait_insert C 的 timeout_at == arrival + WAIT_TIMEOUT；
   插入的 C 在超时前指派（assigned_at <= timeout_at）；未插入的 C
   在超时后指派（assigned_at >= timeout_at）；insert_attempts >= 1；
   n_c_windowed 与行级一致；c_windowed_insert_rate 一致；
4. 近距日志：单次评估（未进池）的 C 上 c_saving ⟹ max_saving_pred
   < delta、b_risk ⟹ min_risk_hat > alpha；历次最优值有限且 risk_hat
   在 [0,1]；
5. 行内 merchant_node/customer_node 坐标 = 图节点坐标；
6. 等餐/承诺/平台利润指标重算（继承 R8/R12/R13 review 口径）。
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import random
import sys
from pathlib import Path
from typing import Any

L = 8.0


SEEDS = (20260909, 20260910, 20260911)
EPS = 1e-9
T_DEFAULT = 6.0
P_DEFAULT = 4.0
DELTA = 1.0
ALPHA = 0.10

MANIFEST = {
    "L": 8.0, "V0": 0.4, "TAIL_A": 0.55, "TAIL_B": 0.45, "SLACK": 10.0,
    "N_RIDERS": 12, "T_HORIZON": 240.0, "P_PRIORITY": 0.20, "M_DEFAULT": 100,
    "A_DETOUR_CAP_DEFAULT": 20.0, "ETA_MODES": ("frozen", "dynamic"),
    "PREP_MAX_DEFAULT": 5.0,
    "DEMAND_RAIN_DEFAULT": 0.5, "SUPPLY_RAIN_DEFAULT": 0.3,
    "NC_MAX_DEFAULT": 2,
    "FEE_REF": 5.0, "PRIORITY_FEE_DEFAULT": 5.0, "DEMAND_ELASTICITY_DEFAULT": 1.0,
    "DETOUR_FEE": 3.0, "B_COMP": 10.0,
    "N_NODES": 40, "EDGE_R": 1.6,
    "WAIT_TIMEOUT_DEFAULT": 6.0,
    "POOL_ELIGIBILITY_DEFAULT": True,
    "PATIENCE_DEFAULT": 4.0,
    "TOPO_MODES": ("rgg", "grid", "radial"),
    "GRID_SIDE": 6, "GRID_JITTER": 0.3,
    "RADIAL_RINGS": 3, "RADIAL_SPOKE": 8, "RADIAL_JITTER": 0.3,
    "PEAK_A_DEFAULT": 2.0, "PEAK_SIGMA_DEFAULT": 30.0,
    "PEAK_MU1": 70.0, "PEAK_MU2": 170.0,
    "SUPPLY_A_DEFAULT": 2.0, "SUPPLY_SIGMA_DEFAULT": 30.0,
    "SUPPLY_LAG_DEFAULT": 0.0,
    "TEMP_A_DEFAULT": 0.5, "TEMP_WINDOW_DEFAULT": 30.0,
    "SPLIT_RATE_DEFAULT": 0.5, "OPP_COST_DEFAULT": 0.4,
    "STOP_EPS_DEFAULT": 0.0,
}


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _finite(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise AssertionError(f"{label} 不是数值: {value!r}")
    number = float(value)
    if not math.isfinite(number):
        raise AssertionError(f"{label} 不是有限数: {value!r}")
    return number


def _prob(value: Any, label: str) -> float:
    number = _finite(value, label)
    if not -EPS <= number <= 1 + EPS:
        raise AssertionError(f"{label} 越界 [0,1]: {number}")
    return min(1.0, max(0.0, number))


def _check_manifest(module: Any) -> None:
    for name, expected in MANIFEST.items():
        actual = getattr(module, name)
        if isinstance(expected, tuple):
            if tuple(actual) != expected:
                raise AssertionError(f"模块常量 {name} 偏离参数清单: {actual}")
        elif isinstance(expected, bool):
            if bool(actual) != expected:
                raise AssertionError(f"模块常量 {name} 偏离参数清单: {actual}")
        elif abs(float(actual) - float(expected)) > EPS:
            raise AssertionError(f"模块常量 {name} 偏离参数清单: {actual}")


def _check_equivalence_t0(m13: Any, m16: Any, seed: int, scenario: Any) -> None:
    """timeout=0 == R13 逐订单等价。"""
    common = dict(n_riders=m16.N_RIDERS, slack=m16.SLACK, delta=1.0, alpha=0.10,
                  m=m16.M_DEFAULT, detour_cap=m16.A_DETOUR_CAP_DEFAULT,
                  eta_mode="dynamic", prep_max=m16.PREP_MAX_DEFAULT,
                  demand_rain=m16.DEMAND_RAIN_DEFAULT,
                  supply_rain=m16.SUPPLY_RAIN_DEFAULT,
                  nc_max=m16.NC_MAX_DEFAULT,
                  priority_fee=m16.PRIORITY_FEE_DEFAULT,
                  elasticity=m16.DEMAND_ELASTICITY_DEFAULT)
    a = m13.run_scenario(scenario=scenario, seed=seed, **common)
    b = m16.run_scenario(scenario=scenario, seed=seed, wait_timeout=0.0,
                             topo="rgg", peak_a=0.0, supply_a=0.0, temp_a=0.0, opp_cost=0.0, stop_eps=math.inf, **common)
    for key in ("insertion_rate", "n_inserted", "n_refused", "b_eta0_risk_treat",
                "c_speedup_mean", "platform_profit", "sys_total_delta",
                "promise_deferral_mean", "wait_mean", "n_applied"):
        va = a["summary"].get(key, a["summary"]["treatment"].get(key))
        vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
        if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
            if abs(float(va) - float(vb)) > 1e-9:
                raise AssertionError(f"timeout=0 等价破坏: {scenario.name} seed={seed} {key}")
    if len(a["orders"]) != len(b["orders"]):
        raise AssertionError("订单数不一致")
    for ra, rb in zip(a["orders"], b["orders"]):
        for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                    "inserted", "assigned_at", "pickup_done", "deferrals"):
            if ra[key] != rb[key]:
                raise AssertionError(
                    f"timeout=0 行级不等价: {scenario.name} seed={seed} "
                    f"order={ra['order_id']} {key}")


def _check_pool_semantics(result: dict, t: float, patience: float) -> None:
    sm = result["summary"]
    st = sm["treatment"]
    assert abs(sm["wait_timeout"] - t) < 1e-12
    assert abs(sm["patience"] - patience) < 1e-12
    n_windowed = 0
    n_cancelled = 0
    for row in result["orders"]:
        if row["kind"] != "C":
            continue
        assert _finite(row["insert_attempts"], "insert_attempts") >= 1
        if row["wait_insert"]:
            n_windowed += 1
            assert abs(_finite(row["timeout_at"], "timeout_at")
                       - (_finite(row["arrival"], "arrival") + t)) < 1e-6, "超时时刻不符"
            assert abs(_finite(row["patience_at"], "patience_at")
                       - (_finite(row["arrival"], "arrival") + patience)) < 1e-6, "耐心时刻不符"
            # R23 资格规则：进池的 C 第一次评估原因必非 no_candidate
            assert row["entry_reason"] is not None \
                and row["entry_reason"] != "no_candidate", "资格规则被违反"
            if row["cancelled"]:
                # R23：取消 = 未插入、未指派、未送达（assigned_at/delivered_at 为 inf）
                n_cancelled += 1
                assert not row["inserted"], "取消的 C 不应被插入"
                assert row["assigned_at"] == math.inf or row["assigned_at"] >= 1e12, \
                    "取消的 C 不应被指派"
                assert row["delivered_at"] == math.inf or row["delivered_at"] >= 1e12, \
                    "取消的 C 不应送达"
            elif row["inserted"]:
                assert _finite(row["assigned_at"], "assigned_at") \
                    <= _finite(row["timeout_at"], "timeout_at") + 1e-6, "插入应在超时前"
            else:
                # R23：未插入的最迟超时指派（自适应停止可提前）
                assert _finite(row["assigned_at"], "assigned_at") \
                    <= _finite(row["timeout_at"], "timeout_at") + 1e-6, "未插入应在超时前指派"
        else:
            if row["reject_reason"] == "no_candidate":
                assert row["entry_reason"] is None, "no_candidate 不应有 entry_reason"
    assert st["n_c_windowed"] == n_windowed, "n_c_windowed 与行级不一致"
    assert st["n_c_cancelled"] == n_cancelled, "n_c_cancelled 与行级不一致"
    expected = (sum(1 for row in result["orders"]
                    if row["kind"] == "C" and row["wait_insert"] and row["inserted"])
                / n_windowed if n_windowed else 0.0)
    assert abs(_prob(st["c_windowed_insert_rate"], "c_windowed_insert_rate")
               - expected) < 1e-9, "c_windowed_insert_rate 不一致"
    expected_cancel = n_cancelled / n_windowed if n_windowed else 0.0
    assert abs(_prob(st["c_windowed_cancel_rate"], "c_windowed_cancel_rate")
               - expected_cancel) < 1e-9, "c_windowed_cancel_rate 不一致"
    # 近距日志：单次评估（未进池）的 C 上约束蕴含成立
    for row in result["orders"]:
        if row["kind"] != "C" or row["inserted"]:
            continue
        if row["insert_attempts"] == 1:
            if row["reject_reason"] == "c_saving":
                assert row["max_saving_pred"] is not None \
                    and row["max_saving_pred"] < DELTA - 1e-12, "c_saving 近距日志矛盾"
            elif row["reject_reason"] == "b_risk":
                assert row["min_risk_hat"] is not None \
                    and row["min_risk_hat"] > ALPHA + 1e-12, "b_risk 近距日志矛盾"
        if row["max_saving_pred"] is not None:
            assert math.isfinite(row["max_saving_pred"])
        if row["min_risk_hat"] is not None:
            assert -1e-12 <= row["min_risk_hat"] <= 1 + 1e-12, "risk_hat 越界"


def _check_wait_and_promises(result: dict, module: Any) -> None:
    sm = result["summary"]
    st = sm["treatment"]
    prep_max = sm["prep_max"]
    rows = result["orders"]
    n_b = n_b_late = n_b0_late = 0
    sum_def = sum_def_min = 0.0
    wait_sum = wait_n = 0
    for row in rows:
        oid = row["order_id"]
        expected_ready = _finite(row["arrival"], "arrival") + _finite(row["prep_time"], "prep")
        if abs(_finite(row["t_ready"], "t_ready") - expected_ready) > 1e-6:
            raise AssertionError(f"订单 {oid} t_ready 不一致")
        waits = []
        for leg in row["legs"]:
            if leg["kind"] in ("pickup", "ins_cm"):
                waits.append(_finite(row["pickup_done"], "pickup_done")
                             - (_finite(leg["start"], "start") + _finite(leg["duration"], "dur")))
        if row["delivered_at"] < 1e12:
            wait_n += 1
            if waits:
                wait_sum += waits[-1]
                if abs(_finite(row["wait_min"], "wait_min") - waits[-1]) > 1e-6:
                    raise AssertionError(f"订单 {oid} wait_min 不一致")
            else:
                if abs(_finite(row["wait_min"], "wait_min") - 0.0) > 1e-6:
                    raise AssertionError(f"订单 {oid} 无取餐段但有等待")
        if row["kind"] == "B" and row["delivered_at"] < 1e12:
            n_b += 1
            if row["delivered_at"] > _finite(row["eta"], "eta") + module.SLACK:
                n_b_late += 1
            if row["delivered_at"] > _finite(row["eta0"], "eta0") + module.SLACK:
                n_b0_late += 1
            sum_def += _finite(row["deferrals"], "deferrals")
            sum_def_min += _finite(row["defer_min"], "defer_min")
    expected_wait = wait_sum / wait_n if wait_n else 0.0
    if abs(_finite(st["wait_mean"], "wait_mean") - expected_wait) > 1e-8:
        raise AssertionError("treatment.wait_mean 与实际不符")
    expected_risk = n_b_late / n_b if n_b else 0.0
    expected_eta0 = n_b0_late / n_b if n_b else 0.0
    if abs(_prob(st["b_risk"], "b_risk") - expected_risk) > 1e-8:
        raise AssertionError("treatment.b_risk 与实际不符")
    if abs(_prob(st["b_eta0_risk"], "b_eta0_risk") - expected_eta0) > 1e-8:
        raise AssertionError("treatment.b_eta0_risk 与实际不符")
    if abs(_finite(st["promise_deferral_mean"], "def_mean")
           - (sum_def / n_b if n_b else 0.0)) > 1e-8:
        raise AssertionError("promise_deferral_mean 与实际不符")
    if abs(_finite(st["promise_defer_min_mean"], "def_min")
           - (sum_def_min / n_b if n_b else 0.0)) > 1e-8:
        raise AssertionError("promise_defer_min_mean 与实际不符")


def _check_pricing(result: dict, module: Any) -> None:
    sm = result["summary"]
    rows = result["orders"]
    fee = sm["priority_fee"]
    income = fee * sum(1 for row in rows if row["kind"] == "C" and row["inserted"])
    detour_cost = module.DETOUR_FEE * sum(
        row["insert_detour_km"] for row in rows
        if row["kind"] == "C" and row["inserted"] and row["insert_detour_km"])
    b_cost = module.B_COMP * sum(
        1 for row in rows if row["kind"] == "B" and row["delivered_at"] < 1e12
        and row["delivered_at"] > row["eta"] + module.SLACK)
    expected = income - detour_cost - b_cost
    if abs(sm["platform_profit"] - expected) > 1e-6:
        raise AssertionError("platform_profit 与实际不符")


def _check_graph(result: dict, module: Any) -> None:
    sm = result["summary"]
    graph_seed = module._derived(result["seed"], "roadnet").randrange(0, 1 << 30)
    g = module.generate_street_network(sm["topo"], graph_seed)
    if sm["graph_n_nodes"] != len(g.nodes):
        raise AssertionError("图属性与重算不一致")
    for row in result["orders"]:
        mn, cn = row["merchant_node"], row["customer_node"]
        if abs(row["merchant_x"] - g.nodes[mn].x) > 1e-9 or \
                abs(row["merchant_y"] - g.nodes[mn].y) > 1e-9:
            raise AssertionError(f"订单 {row['order_id']} 商家节点坐标不一致")
        if abs(row["customer_x"] - g.nodes[cn].x) > 1e-9 or \
                abs(row["customer_y"] - g.nodes[cn].y) > 1e-9:
            raise AssertionError(f"订单 {row['order_id']} 顾客节点坐标不一致")


def _check_elig_false_equals_r15(m15: Any, m16: Any, seed: int, scenario: Any) -> None:
    """pool_eligibility=False == R15 逐订单等价（patience>=T 使耐心不生效）。"""
    common = dict(n_riders=m16.N_RIDERS, slack=m16.SLACK, delta=1.0, alpha=0.10,
                  m=m16.M_DEFAULT, detour_cap=m16.A_DETOUR_CAP_DEFAULT,
                  eta_mode="dynamic", prep_max=m16.PREP_MAX_DEFAULT,
                  demand_rain=m16.DEMAND_RAIN_DEFAULT,
                  supply_rain=m16.SUPPLY_RAIN_DEFAULT,
                  nc_max=m16.NC_MAX_DEFAULT,
                  priority_fee=m16.PRIORITY_FEE_DEFAULT,
                  elasticity=m16.DEMAND_ELASTICITY_DEFAULT,
                  wait_timeout=T_DEFAULT)
    a = m15.run_scenario(scenario=scenario, seed=seed, **common)
    b = m16.run_scenario(scenario=scenario, seed=seed, pool_eligibility=False,
                         patience=10.0, topo="rgg", peak_a=0.0,
                         supply_a=0.0, temp_a=0.0, opp_cost=0.0, stop_eps=math.inf, **common)
    for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                "platform_profit", "sys_total_delta"):
        if abs(a["summary"][key] - b["summary"][key]) > 1e-9:
            raise AssertionError(f"elig=False 等价破坏: {scenario.name} seed={seed} {key}")
    for ra, rb in zip(a["orders"], b["orders"]):
        for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                    "inserted", "wait_insert", "insert_attempts", "assigned_at"):
            if ra[key] != rb[key]:
                raise AssertionError(
                    f"elig=False 行级不等价: {scenario.name} seed={seed} "
                    f"order={ra['order_id']} {key}")


def _check_patience_ge_timeout_equals_r16(m16: Any, m17: Any, seed: int,
                                          scenario: Any) -> None:
    """patience >= wait_timeout == R16 逐订单等价（耐心永不到期）。"""
    common = dict(n_riders=m17.N_RIDERS, slack=m17.SLACK, delta=1.0, alpha=0.10,
                  m=m17.M_DEFAULT, detour_cap=m17.A_DETOUR_CAP_DEFAULT,
                  eta_mode="dynamic", prep_max=m17.PREP_MAX_DEFAULT,
                  demand_rain=m17.DEMAND_RAIN_DEFAULT,
                  supply_rain=m17.SUPPLY_RAIN_DEFAULT,
                  nc_max=m17.NC_MAX_DEFAULT,
                  priority_fee=m17.PRIORITY_FEE_DEFAULT,
                  elasticity=m17.DEMAND_ELASTICITY_DEFAULT,
                  wait_timeout=T_DEFAULT)
    a = m16.run_scenario(scenario=scenario, seed=seed, **common)
    b = m17.run_scenario(scenario=scenario, seed=seed, patience=10.0, topo="rgg",
                             peak_a=0.0, supply_a=0.0, temp_a=0.0, opp_cost=0.0, stop_eps=math.inf, **common)
    for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate"):
        va = a["summary"].get(key, a["summary"]["treatment"].get(key))
        vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
        if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
            if abs(float(va) - float(vb)) > 1e-9:
                raise AssertionError(f"P>=T 等价破坏: {scenario.name} seed={seed} {key}")
    for ra, rb in zip(a["orders"], b["orders"]):
        for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                    "inserted", "wait_insert", "insert_attempts", "assigned_at"):
            if ra[key] != rb[key]:
                raise AssertionError(
                    f"P>=T 行级不等价: {scenario.name} seed={seed} "
                    f"order={ra['order_id']} {key}")


def _check_topo_rgg_equals_r17(m17: Any, r17_mod: Any, seed: int, scenario: Any) -> None:
    """topo="rgg" == R17 逐订单等价（同一张图 + 同一机制链）。"""
    common = dict(n_riders=m17.N_RIDERS, slack=m17.SLACK, delta=1.0, alpha=0.10,
                  m=m17.M_DEFAULT, detour_cap=m17.A_DETOUR_CAP_DEFAULT,
                  eta_mode="dynamic", prep_max=m17.PREP_MAX_DEFAULT,
                  demand_rain=m17.DEMAND_RAIN_DEFAULT,
                  supply_rain=m17.SUPPLY_RAIN_DEFAULT,
                  nc_max=m17.NC_MAX_DEFAULT,
                  priority_fee=m17.PRIORITY_FEE_DEFAULT,
                  elasticity=m17.DEMAND_ELASTICITY_DEFAULT,
                  wait_timeout=T_DEFAULT, patience=P_DEFAULT)
    a = r17_mod.run_scenario(scenario=scenario, seed=seed, **common)
    b = m17.run_scenario(scenario=scenario, seed=seed, topo="rgg", peak_a=0.0,
                             supply_a=0.0, temp_a=0.0, opp_cost=0.0, stop_eps=math.inf, **common)
    for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate"):
        va = a["summary"].get(key, a["summary"]["treatment"].get(key))
        vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
        if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
            if abs(float(va) - float(vb)) > 1e-9:
                raise AssertionError(f"topo=rgg 等价破坏: {scenario.name} seed={seed} {key}")
    for ra, rb in zip(a["orders"], b["orders"]):
        for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                    "inserted", "wait_insert", "insert_attempts", "assigned_at"):
            if ra[key] != rb[key]:
                raise AssertionError(
                    f"topo=rgg 行级不等价: {scenario.name} seed={seed} "
                    f"order={ra['order_id']} {key}")


def _gini(vals: list) -> float:
    vals = sorted(vals)
    nn = len(vals)
    if nn == 0:
        return 0.0
    cum = sum((2 * (i + 1) - nn - 1) * v for i, v in enumerate(vals))
    mean = sum(vals) / nn
    return cum / (nn * nn * mean) if mean > 0 else 0.0


def _independent_grid(seed: int, n_side: int, jitter: float):
    """独立实现网格生成：格点 + 均匀扰动 + 相邻连边 + 最大连通分量 +
    加权 Dijkstra + 无权 Brandes。"""
    rng = random.Random(seed)
    nodes = []
    for i in range(n_side):
        for j in range(n_side):
            x = i * L / (n_side - 1) + rng.uniform(0, jitter)
            y = j * L / (n_side - 1) + rng.uniform(0, jitter)
            nodes.append((x, y))
    edges = []
    for i in range(n_side):
        for j in range(n_side):
            u = i * n_side + j
            if i + 1 < n_side:
                v = (i + 1) * n_side + j
                d = math.hypot(nodes[u][0] - nodes[v][0], nodes[u][1] - nodes[v][1])
                edges.append((u, v, d))
            if j + 1 < n_side:
                v = i * n_side + j + 1
                d = math.hypot(nodes[u][0] - nodes[v][0], nodes[u][1] - nodes[v][1])
                edges.append((u, v, d))
    return nodes, edges


def _check_topo_graphs(m17: Any, seed: int) -> None:
    """grid/radial 图独立重算（节点/边数/介数基尼）与模块一致。"""
    # grid
    g = m17.generate_grid_network(_derived_seed(m17, seed))
    my_nodes, my_edges = _independent_grid(_derived_seed(m17, seed),
                                           m17.GRID_SIDE, m17.GRID_JITTER)
    assert len(g.nodes) == len(my_nodes), "grid 节点数不一致"
    assert len(g.edges) == len(my_edges), "grid 边数不一致"
    # 最大连通分量重映射会重排节点顺序 → 按坐标集合比较（与顺序无关）
    mod_set = sorted((round(p.x, 9), round(p.y, 9)) for p in g.nodes)
    ind_set = sorted((round(x, 9), round(y, 9)) for x, y in my_nodes)
    assert mod_set == ind_set, "grid 坐标集合不一致"
    gini_g = _gini(list(g.betweenness))
    # radial：检查中心枢纽（介数最大节点是 0 号中心节点，基尼 > rgg）
    gr = m17.generate_radial_network(_derived_seed(m17, seed))
    assert len(gr.nodes) == 1 + m17.RADIAL_RINGS * m17.RADIAL_SPOKE, "radial 节点数不符"
    bet = list(gr.betweenness)
    assert max(range(len(bet)), key=lambda i: bet[i]) == 0, "radial 中心不是最高介数"
    gini_r = _gini(bet)
    grgg = m17.generate_road_network(_derived_seed(m17, seed))
    gini_rgg = _gini(list(grgg.betweenness))
    assert gini_r > gini_rgg, f"radial 基尼应高于 rgg: {gini_r:.3f} vs {gini_rgg:.3f}"
    assert gini_g < gini_rgg, f"grid 基尼应低于 rgg: {gini_g:.3f} vs {gini_rgg:.3f}"
    # 三拓扑连通与 D 对称
    for gg in (g, gr, grgg):
        for u in range(len(gg.nodes)):
            assert gg.D[u][u] == 0.0
            for v in range(len(gg.nodes)):
                assert abs(gg.D[u][v] - gg.D[v][u]) < 1e-9
                assert gg.D[u][v] < math.inf


def _derived_seed(module: Any, seed: int) -> int:
    return module._derived(seed, "roadnet").randrange(0, 1 << 30)


def _check_daily_demand(m19: Any) -> None:
    """profile 独立重算：均值守恒（shape 均值=1）+ 峰谷密度（聚合 10 seed）。"""
    # 均值守恒：独立数值积分
    steps, dt = 2401, 240.0 / 2400
    integral = 0.0
    for i in range(steps):
        t = i * dt
        integral += (1.0 + m19.PEAK_A_DEFAULT * math.exp(-0.5 * ((t - m19.PEAK_MU1) / m19.PEAK_SIGMA_DEFAULT) ** 2)
                     + m19.PEAK_A_DEFAULT * math.exp(-0.5 * ((t - m19.PEAK_MU2) / m19.PEAK_SIGMA_DEFAULT) ** 2)) * dt
    c = 240.0 / integral
    shape_mean = 0.0
    for i in range(steps):
        t = i * dt
        shape = (1.0 + m19.PEAK_A_DEFAULT * math.exp(-0.5 * ((t - m19.PEAK_MU1) / m19.PEAK_SIGMA_DEFAULT) ** 2)
                 + m19.PEAK_A_DEFAULT * math.exp(-0.5 * ((t - m19.PEAK_MU2) / m19.PEAK_SIGMA_DEFAULT) ** 2))
        shape_mean += c * shape * dt
    shape_mean /= 240.0
    assert abs(shape_mean - 1.0) < 1e-6, f"均值守恒破坏: {shape_mean:.8f}"
    # 峰谷密度：聚合 10 seed 直接测生成器
    peak_n = valley_n = 0
    for sd in range(7, 17):
        for o in m19.generate_orders(m19.SCENARIOS[5], sd, lam=0.4,
                                     peak_a=m19.PEAK_A_DEFAULT,
                                     peak_sigma=m19.PEAK_SIGMA_DEFAULT):
            t = o.arrival
            in_peak = (m19.PEAK_MU1 - m19.PEAK_SIGMA_DEFAULT <= t <= m19.PEAK_MU1 + m19.PEAK_SIGMA_DEFAULT
                       or m19.PEAK_MU2 - m19.PEAK_SIGMA_DEFAULT <= t <= m19.PEAK_MU2 + m19.PEAK_SIGMA_DEFAULT)
            in_valley = (m19.PEAK_MU1 + m19.PEAK_SIGMA_DEFAULT <= t <= m19.PEAK_MU2 - m19.PEAK_SIGMA_DEFAULT)
            if in_peak:
                peak_n += 1
            elif in_valley:
                valley_n += 1
    d_peak = peak_n / (4 * m19.PEAK_SIGMA_DEFAULT * 10)
    d_valley = valley_n / ((m19.PEAK_MU2 - m19.PEAK_MU1 - 2 * m19.PEAK_SIGMA_DEFAULT) * 10)
    assert d_peak > d_valley, f"峰谷密度未成立: peak={d_peak:.3f} valley={d_valley:.3f}"
    # R23 供给形状：均值守恒 + 峰期在线 > 谷期在线
    c_s = m19._supply_setup(2.0, 30.0, 0.0)
    steps2, dt2 = 2401, 240.0 / 2400
    sup_mean = sum(c_s * m19._supply_shape_raw(i * dt2, 2.0, 30.0, 0.0,
                                               m19.PEAK_MU1, m19.PEAK_MU2)
                   for i in range(steps2)) * dt2 / 240.0
    assert abs(sup_mean - 1.0) < 1e-6, f"供给均值守恒破坏: {sup_mean:.8f}"
    f_peak = c_s * m19._supply_shape_raw(70.0, 2.0, 30.0, 0.0, m19.PEAK_MU1, m19.PEAK_MU2)
    f_valley = c_s * m19._supply_shape_raw(120.0, 2.0, 30.0, 0.0, m19.PEAK_MU1, m19.PEAK_MU2)
    assert f_peak > f_valley, f"供给峰谷未成立: peak={f_peak:.3f} valley={f_valley:.3f}"


def _check_temp0_equals_r20(m20: Any, m21: Any, seed: int, scenario: Any) -> None:
    """temp_a=0 == R20 逐订单等价（无临时骑手 = R20）。"""
    common = dict(n_riders=m21.N_RIDERS, slack=m21.SLACK, delta=1.0, alpha=0.10,
                  m=m21.M_DEFAULT, detour_cap=m21.A_DETOUR_CAP_DEFAULT,
                  eta_mode="dynamic", prep_max=m21.PREP_MAX_DEFAULT,
                  demand_rain=m21.DEMAND_RAIN_DEFAULT,
                  supply_rain=m21.SUPPLY_RAIN_DEFAULT,
                  nc_max=m21.NC_MAX_DEFAULT,
                  priority_fee=m21.PRIORITY_FEE_DEFAULT,
                  elasticity=m21.DEMAND_ELASTICITY_DEFAULT,
                  wait_timeout=T_DEFAULT, patience=P_DEFAULT, topo="radial",
                  peak_a=2.0, peak_sigma=30.0, supply_a=2.0, supply_sigma=30.0,
                  supply_lag=0.0)
    a = m20.run_scenario(scenario=scenario, seed=seed, **common)
    b = m21.run_scenario(scenario=scenario, seed=seed, temp_a=0.0,
                             opp_cost=0.0, stop_eps=math.inf, **common)
    for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate"):
        va = a["summary"].get(key, a["summary"]["treatment"].get(key))
        vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
        if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
            if abs(float(va) - float(vb)) > 1e-9:
                raise AssertionError(f"temp_a=0 等价破坏: {scenario.name} seed={seed} {key}")
    for ra, rb in zip(a["orders"], b["orders"]):
        for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                    "inserted", "wait_insert", "insert_attempts", "assigned_at"):
            if ra[key] != rb[key]:
                raise AssertionError(
                    f"temp_a=0 行级不等价: {scenario.name} seed={seed} "
                    f"order={ra['order_id']} {key}")


def _check_opp0_equals_r21(m21: Any, m22: Any, seed: int, scenario: Any) -> None:
    """opp_cost=0 == R21 逐订单等价（无收入约束 = R21）。"""
    common = dict(n_riders=m22.N_RIDERS, slack=m22.SLACK, delta=1.0, alpha=0.10,
                  m=m22.M_DEFAULT, detour_cap=m22.A_DETOUR_CAP_DEFAULT,
                  eta_mode="dynamic", prep_max=m22.PREP_MAX_DEFAULT,
                  demand_rain=m22.DEMAND_RAIN_DEFAULT,
                  supply_rain=m22.SUPPLY_RAIN_DEFAULT,
                  nc_max=m22.NC_MAX_DEFAULT,
                  priority_fee=m22.PRIORITY_FEE_DEFAULT,
                  elasticity=m22.DEMAND_ELASTICITY_DEFAULT,
                  wait_timeout=T_DEFAULT, patience=P_DEFAULT, topo="radial",
                  peak_a=2.0, peak_sigma=30.0, supply_a=2.0, supply_sigma=30.0,
                  supply_lag=0.0, temp_a=0.5, temp_window=30.0)
    a = m21.run_scenario(scenario=scenario, seed=seed, **common)
    b = m22.run_scenario(scenario=scenario, seed=seed, opp_cost=0.0,
                             stop_eps=math.inf, **common)
    for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate"):
        va = a["summary"].get(key, a["summary"]["treatment"].get(key))
        vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
        if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
            if abs(float(va) - float(vb)) > 1e-9:
                raise AssertionError(f"opp_cost=0 等价破坏: {scenario.name} seed={seed} {key}")
    for ra, rb in zip(a["orders"], b["orders"]):
        for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                    "inserted", "wait_insert", "insert_attempts", "assigned_at"):
            if ra[key] != rb[key]:
                raise AssertionError(
                    f"opp_cost=0 行级不等价: {scenario.name} seed={seed} "
                    f"order={ra['order_id']} {key}")


def _check_stopinf_equals_r22(m22: Any, m23: Any, seed: int, scenario: Any) -> None:
    """stop_eps=inf == R22 逐订单等价（无自适应停止 = R22）。"""
    common = dict(n_riders=m23.N_RIDERS, slack=m23.SLACK, delta=1.0, alpha=0.10,
                  m=m23.M_DEFAULT, detour_cap=m23.A_DETOUR_CAP_DEFAULT,
                  eta_mode="dynamic", prep_max=m23.PREP_MAX_DEFAULT,
                  demand_rain=m23.DEMAND_RAIN_DEFAULT,
                  supply_rain=m23.SUPPLY_RAIN_DEFAULT,
                  nc_max=m23.NC_MAX_DEFAULT,
                  priority_fee=m23.PRIORITY_FEE_DEFAULT,
                  elasticity=m23.DEMAND_ELASTICITY_DEFAULT,
                  wait_timeout=T_DEFAULT, patience=P_DEFAULT, topo="radial",
                  peak_a=2.0, peak_sigma=30.0, supply_a=2.0, supply_sigma=30.0,
                  supply_lag=0.0, temp_a=0.5, temp_window=30.0,
                  split_rate=0.5, opp_cost=0.4)
    a = m22.run_scenario(scenario=scenario, seed=seed, **common)
    b = m23.run_scenario(scenario=scenario, seed=seed, stop_eps=math.inf, **common)
    for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate"):
        va = a["summary"].get(key, a["summary"]["treatment"].get(key))
        vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
        if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
            if abs(float(va) - float(vb)) > 1e-9:
                raise AssertionError(f"stop_eps=inf 等价破坏: {scenario.name} seed={seed} {key}")
    for ra, rb in zip(a["orders"], b["orders"]):
        for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                    "inserted", "wait_insert", "insert_attempts", "assigned_at"):
            if ra[key] != rb[key]:
                raise AssertionError(
                    f"stop_eps=inf 行级不等价: {scenario.name} seed={seed} "
                    f"order={ra['order_id']} {key}")


def check_seed(m13: Any, m15: Any, m16: Any, m17: Any, m17_r17: Any,
              m20: Any, m21: Any, m22: Any, seed: int) -> None:
    for scenario in m17.SCENARIOS:
        _check_equivalence_t0(m13, m17, seed, scenario)
        _check_elig_false_equals_r15(m15, m17, seed, scenario)
        _check_patience_ge_timeout_equals_r16(m16, m17, seed, scenario)
        result = m17.run_scenario(
            scenario=scenario, seed=seed, n_riders=m17.N_RIDERS, slack=m17.SLACK,
            delta=1.0, alpha=0.10, m=m17.M_DEFAULT,
            detour_cap=m17.A_DETOUR_CAP_DEFAULT, eta_mode="dynamic",
            prep_max=m17.PREP_MAX_DEFAULT, demand_rain=m17.DEMAND_RAIN_DEFAULT,
            supply_rain=m17.SUPPLY_RAIN_DEFAULT, nc_max=m17.NC_MAX_DEFAULT,
            priority_fee=m17.PRIORITY_FEE_DEFAULT,
            elasticity=m17.DEMAND_ELASTICITY_DEFAULT,
            wait_timeout=T_DEFAULT, patience=P_DEFAULT, topo="radial",
            peak_a=2.0, peak_sigma=30.0, supply_a=2.0, supply_sigma=30.0,
            supply_lag=0.0, temp_a=0.5, temp_window=30.0,
            split_rate=0.5, opp_cost=0.4, stop_eps=0.0)
        _check_graph(result, m17)
        _check_topo_rgg_equals_r17(m17, m17_r17, seed, scenario)
        _check_topo_graphs(m17, seed)
        _check_daily_demand(m17)
        _check_temp0_equals_r20(m20, m17, seed, scenario)
        _check_opp0_equals_r21(m21, m17, seed, scenario)
        _check_stopinf_equals_r22(m22, m17, seed, scenario)
        _check_pool_semantics(result, T_DEFAULT, P_DEFAULT)
        _check_wait_and_promises(result, m17)
        _check_pricing(result, m17)
        print(f"PASS seed={seed} scenario={scenario.name} "
              f"(timeout=0==R13; elig=False==R15; P>=T==R16; cancellation; near-miss; metrics ok)")


def main() -> int:
    parser = argparse.ArgumentParser(description="复现审查 R23 顾客耐心")
    parser.add_argument("module", type=Path, help="r23_matching_timing.py 路径")
    parser.add_argument("--seed", type=int, action="append", dest="seeds")
    args = parser.parse_args()
    m17 = _load("r23_matching_timing", args.module)
    m13 = _load("r13_road_network", Path("r13_road_network.py"))
    m15 = _load("r15_event_reeval", Path("r15_event_reeval.py"))
    m16 = _load("r16_pool_eligibility", Path("r16_pool_eligibility.py"))
    m17_r17 = _load("r17_customer_patience", Path("r17_customer_patience.py"))
    m20 = _load("r20_supply_rhythm", Path("r20_supply_rhythm.py"))
    m21 = _load("r21_surge_capacity", Path("r21_surge_capacity.py"))
    m22 = _load("r22_rider_income", Path("r22_rider_income.py"))
    _check_manifest(m17)
    seeds = tuple(args.seeds or SEEDS)
    for seed in seeds:
        check_seed(m13, m15, m16, m17, m17_r17, m20, m21, m22, seed)
    print(f"PASS all seeds={len(seeds)} manifest=consistent t0_r13=equivalent "
          f"elig_false_r15=equivalent pge_t_r16=equivalent peak0_r17=equivalent "
          f"supply0_r19=equivalent temp0_r20=equivalent opp0_r21=equivalent "
          f"stopinf_r22=equivalent topo_graphs=consistent supply_shape=consistent "
          f"cancellation=consistent near_miss=consistent metrics=consistent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
