"""R3 蒙特卡洛预测单元的独立复现审查。

审查器不重写模型逻辑，但必须独立重放"预测抽样协议"：
预测乘数由派生随机流 Random(sha256(f"{seed}:{unit_id}:r3-pred")[:8])
按固定顺序抽取（逐候选 ab/am、共享 mc、逐服务器 icm），
审查脚本独立实现该协议后重算 risk_hat/saving_hat/incr_hat，
再与作者输出逐项比对。

检查覆盖：
1. 版本参数清单与模块常量一致（V0、DISC_R、TAIL、SLACK、情景、种子、M）；
2. 逐单元：MC 预测指标由协议重放重算；eligible/选择/拒绝原因重算；
3. 实际结果从坐标与实际乘数解析重算（同 R2 协议）；
4. B 风险由实际到达重算；C 节省与未兑现重算；
5. 与 R2 交叉验证：主随机流一致 → 指纹相同、选择无关字段
   （几何、eta、c_base、各候选 b_base/b_risk_base、服务器选择）逐单元一致；
   选择相关字段允许不同（MC 预测 vs 期望预测）；
6. 边界：有限数、概率在 [0,1]、n_admitted 不越界。
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import math
import random
import sys
from pathlib import Path
from typing import Any

SEEDS = (20260909, 20260910, 20260911)
EPS = 1e-9

MANIFEST = {
    "V0": 0.4,
    "DISC_R": 5.5,
    "TAIL_A": 0.55,
    "TAIL_B": 0.45,
    "SLACK": 10.0,
    "n_units": 240,
    "n_candidates": 2,
    "delta": 1.0,
    "alpha": 0.10,
    "m": 200,
    "scenarios": [
        ("low", 0.05, False), ("low", 0.05, True),
        ("medium", 0.35, False), ("medium", 0.35, True),
        ("high", 0.70, False), ("high", 0.70, True),
    ],
}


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


def _dist(x1: float, y1: float, x2: float, y2: float) -> float:
    return math.hypot(x1 - x2, y1 - y2)


def _pred_rng(seed: int, unit_id: int) -> random.Random:
    digest = hashlib.sha256(f"{seed}:{unit_id}:r3-pred".encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "little"))


def _mc_draws(seed: int, unit_id: int, m: int, n_candidates: int, n_servers: int) -> dict:
    """独立重放预测抽样协议（与模型文档一致）。"""
    rng = _pred_rng(seed, unit_id)
    ab = [[rng.random() for _ in range(m)] for _ in range(n_candidates)]
    am = [[rng.random() for _ in range(m)] for _ in range(n_candidates)]
    mc = [rng.random() for _ in range(m)]
    icm = [[rng.random() for _ in range(m)] for _ in range(n_servers)]
    return {"ab": ab, "am": am, "mc": mc, "icm": icm}


def _load(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _check_manifest(module: Any) -> None:
    for name in ("V0", "DISC_R", "TAIL_A", "TAIL_B", "SLACK"):
        if abs(float(getattr(module, name)) - MANIFEST[name]) > EPS:
            raise AssertionError(f"模块常量 {name} 偏离参数清单: {getattr(module, name)}")
    scenarios = [(s.rain, s.rain_severity, s.peak) for s in module.SCENARIOS]
    if scenarios != MANIFEST["scenarios"]:
        raise AssertionError(f"SCENARIOS 偏离参数清单: {scenarios}")


def _check_batch(result: dict, module: Any) -> None:
    rows = result["orders"]
    n_cand = result["n_candidates"]
    delta, alpha, slack, m = result["delta"], result["alpha"], result["slack"], result["m"]
    severity = {s.name: s.rain_severity for s in module.SCENARIOS}[result["scenario"]]
    v0 = module.V0
    em = 1.0 + severity * (module.TAIL_A + module.TAIL_B * 0.5)
    mult = lambda u: 1.0 + severity * (module.TAIL_A + module.TAIL_B * u)  # noqa: E731

    fp = result.get("draw_fingerprint")
    if not isinstance(fp, str) or len(fp) != 64:
        raise AssertionError("draw_fingerprint 缺失或格式错误")
    if len(rows) != result["n_units"]:
        raise AssertionError(f"订单行数 {len(rows)} != n_units {result['n_units']}")
    ids = [row["unit_id"] for row in rows]
    if sorted(ids) != list(range(result["n_units"])):
        raise AssertionError("unit_id 不连续或重复")

    summary = result["summary"]
    n_admitted = 0
    n_servers = 0
    for row in rows:
        unit_id = row["unit_id"]
        cm_x, cm_y = _finite(row["cm_x"], "cm_x"), _finite(row["cm_y"], "cm_y")
        cc_x, cc_y = _finite(row["cc_x"], "cc_x"), _finite(row["cc_y"], "cc_y")
        t_ready = _finite(row["t_ready"], "t_ready")
        u_mc = _finite(row["u_mc"], "u_mc")
        assert row["admitted"] is (row["chosen"] is not None)
        assert row["rejection_reason"] in {None, "b_risk", "c_saving", "mixed"}

        servers = []
        j = 0
        while f"s{j}_x" in row:
            servers.append((j, _finite(row[f"s{j}_x"], "sx"), _finite(row[f"s{j}_y"], "sy"),
                            _finite(row[f"s{j}_free_at"], "free_at"), _finite(row[f"s{j}_u_icm"], "u_icm")))
            j += 1
        if not servers:
            raise AssertionError("没有非 A 骑手")
        n_servers = len(servers)
        cm_cc_km = _dist(cm_x, cm_y, cc_x, cc_y)
        cm_cc_pred = cm_cc_km / v0 * em
        best_server, c_base_exp = -1, math.inf
        for s_idx, sx, sy, free_at, _u in servers:
            complete = max(t_ready, free_at + _dist(sx, sy, cm_x, cm_y) / v0 * em) + cm_cc_pred
            if complete < c_base_exp:
                c_base_exp, best_server = complete, s_idx
        if row["server_chosen"] != best_server:
            raise AssertionError(f"unit {unit_id} 基准服务器选择不一致")

        # 独立重放 MC 预测协议
        draws = _mc_draws(result["seed"], unit_id, m, n_cand, len(servers))
        preds = []
        for i in range(n_cand):
            a_x, a_y = _finite(row[f"c{i}_a_x"], "a_x"), _finite(row[f"c{i}_a_y"], "a_y")
            b_x, b_y = _finite(row[f"c{i}_b_x"], "b_x"), _finite(row[f"c{i}_b_y"], "b_y")
            km_a_b = _dist(a_x, a_y, b_x, b_y)
            km_a_cm = _dist(a_x, a_y, cm_x, cm_y)
            km_cc_b = _dist(cc_x, cc_y, b_x, b_y)
            eta_b = km_a_b / v0 * em
            srv = servers[best_server]
            km_icm = _dist(srv[1], srv[2], cm_x, cm_y)
            risk_sum = saving_sum = incr_sum = 0.0
            for k in range(m):
                a_cm = km_a_cm / v0 * mult(draws["am"][i][k])
                cm_cc = cm_cc_km / v0 * mult(draws["mc"][k])
                cc_b = km_cc_b / v0 * mult(draws["ab"][i][k])
                t_b_treat = max(t_ready, a_cm) + cm_cc + cc_b
                risk_sum += 1.0 if t_b_treat > eta_b + slack else 0.0
                icm = km_icm / v0 * mult(draws["icm"][best_server][k])
                c_base = max(t_ready, srv[3] + icm) + cm_cc
                c_treat = max(t_ready, a_cm) + cm_cc
                saving_sum += c_base - c_treat
                incr_sum += (t_b_treat + c_treat) - (eta_b + c_base)
            risk_hat, saving_hat, incr_hat = risk_sum / m, saving_sum / m, incr_sum / m
            eligible = risk_hat <= alpha and saving_hat >= delta - EPS
            for key, value in (("eta_b", eta_b), ("risk_hat", risk_hat),
                               ("saving_hat", saving_hat), ("incr_hat", incr_hat)):
                if abs(_finite(row[f"c{i}_{key}"], f"c{i}_{key}") - value) > 1e-9:
                    raise AssertionError(f"unit {unit_id} c{i} {key} 不一致")
            if row[f"c{i}_eligible"] != eligible:
                raise AssertionError(f"unit {unit_id} c{i} eligible 不一致")
            preds.append({"i": i, "eta_b": eta_b, "eligible": eligible})

        eligible = [p for p in preds if p["eligible"]]
        if row["admitted"]:
            chosen = row["chosen"]
            expected = min(eligible, key=lambda p: (row[f"c{p['i']}_incr_hat"], p["i"]))["i"]
            if chosen != expected:
                raise AssertionError(f"unit {unit_id} 平台选择不一致: {chosen} != {expected}")
            if not preds[chosen]["eligible"]:
                raise AssertionError(f"unit {unit_id} chosen 不在 eligible 集合")
            n_admitted += 1
        else:
            if eligible:
                raise AssertionError(f"unit {unit_id} 未准入但存在 eligible 候选")
            if all(row[f"c{p['i']}_risk_hat"] > alpha for p in preds):
                expected_reason = "b_risk"
            elif all(row[f"c{p['i']}_saving_hat"] < delta - EPS for p in preds):
                expected_reason = "c_saving"
            else:
                expected_reason = "mixed"
            if row["rejection_reason"] != expected_reason:
                raise AssertionError(
                    f"unit {unit_id} 拒绝原因不一致: {row['rejection_reason']} != {expected_reason}")

        # 实际：从坐标与实际乘数解析重算（同 R2 协议）
        cm_cc_act = cm_cc_km / v0 * mult(u_mc)
        b_base = []
        for i in range(n_cand):
            a_x, a_y = _finite(row[f"c{i}_a_x"], "a_x"), _finite(row[f"c{i}_a_y"], "a_y")
            b_x, b_y = _finite(row[f"c{i}_b_x"], "b_x"), _finite(row[f"c{i}_b_y"], "b_y")
            b_base.append(_dist(a_x, a_y, b_x, b_y) / v0 * mult(_finite(row[f"c{i}_u_ab"], "u_ab")))
        srv = servers[best_server]
        c_base_act = max(t_ready, srv[3] + _dist(srv[1], srv[2], cm_x, cm_y) / v0 * mult(srv[4])) + cm_cc_act
        b_treat = list(b_base)
        chosen = row["chosen"]
        if chosen is None:
            c_treat_act = c_base_act
        else:
            a_x, a_y = _finite(row[f"c{chosen}_a_x"], "a_x"), _finite(row[f"c{chosen}_a_y"], "a_y")
            b_x, b_y = _finite(row[f"c{chosen}_b_x"], "b_x"), _finite(row[f"c{chosen}_b_y"], "b_y")
            a_cm = _dist(a_x, a_y, cm_x, cm_y) / v0 * mult(_finite(row[f"c{chosen}_u_am"], "u_am"))
            cc_b = _dist(cc_x, cc_y, b_x, b_y) / v0 * mult(_finite(row[f"c{chosen}_u_ab"], "u_ab"))
            b_treat[chosen] = max(t_ready, a_cm) + cm_cc_act + cc_b
            c_treat_act = max(t_ready, a_cm) + cm_cc_act
        speedup_actual = c_base_act - c_treat_act
        for key, value in (("c_base_arrival", c_base_act), ("c_treat_arrival", c_treat_act),
                           ("c_speedup_actual", speedup_actual)):
            if abs(_finite(row[key], key) - value) > EPS:
                raise AssertionError(f"unit {unit_id} {key} 不一致")
        if row["unfulfilled"] != (1.0 if chosen is not None and speedup_actual < delta else 0.0):
            raise AssertionError(f"unit {unit_id} unfulfilled 不一致")
        for i in range(n_cand):
            for key, value in (("b_base_arrival", b_base[i]), ("b_treat_arrival", b_treat[i])):
                if abs(_finite(row[f"c{i}_{key}"], f"c{i}_{key}") - value) > EPS:
                    raise AssertionError(f"unit {unit_id} c{i} {key} 不一致")
            risk_base = 1.0 if b_base[i] > preds[i]["eta_b"] + slack else 0.0
            risk_treat = 1.0 if b_treat[i] > preds[i]["eta_b"] + slack else 0.0
            if abs(_finite(row[f"c{i}_b_risk_base"], "risk_base") - risk_base) > EPS or \
               abs(_finite(row[f"c{i}_b_risk_treat"], "risk_treat") - risk_treat) > EPS:
                raise AssertionError(f"unit {unit_id} c{i} B 风险不一致")
            if chosen is None or i != chosen:
                if abs(b_treat[i] - b_base[i]) > EPS:
                    raise AssertionError(f"unit {unit_id} c{i} 未受影响 B 被重排")
        if chosen is not None:
            p = preds[chosen]
            expected_risk = 1.0 if b_treat[chosen] > p["eta_b"] + slack else 0.0
            if abs(_finite(row["b_risk_treat_chosen"], "b_risk_chosen") - expected_risk) > EPS:
                raise AssertionError(f"unit {unit_id} 所选 B 处理风险不一致")
            if abs(_finite(row["chosen_incr_actual"], "incr_actual")
                   - ((b_treat[chosen] + c_treat_act) - (b_base[chosen] + c_base_act))) > EPS:
                raise AssertionError(f"unit {unit_id} 实际系统增量不一致")
        for key in ("c_base_arrival", "c_treat_arrival"):
            if _finite(row[key], key) < -EPS:
                raise AssertionError(f"unit {unit_id} {key} 为负")

    if summary["n_admitted"] != n_admitted:
        raise AssertionError(f"summary.n_admitted={summary['n_admitted']} != 实际 {n_admitted}")
    admitted_rows = [row for row in rows if row["admitted"]]
    expected_ins = sum(row["b_risk_treat_chosen"] for row in admitted_rows) / len(admitted_rows) if admitted_rows else 0.0
    if abs(_prob(summary["b_risk_inserted"], "b_risk_inserted") - expected_ins) > 1e-8:
        raise AssertionError("summary.b_risk_inserted 与实际不符")
    expected_unful = sum(row["unfulfilled"] for row in admitted_rows) / len(admitted_rows) if admitted_rows else 0.0
    if abs(_prob(summary["c_unfulfilled_rate"], "c_unfulfilled_rate") - expected_unful) > 1e-8:
        raise AssertionError("summary.c_unfulfilled_rate 与实际不符")
    for name, value in summary.items():
        if "rate" in name:
            _prob(value, f"summary.{name}")


def _cross_check_r2(result: dict, r2: Any) -> None:
    """与 R2 交叉验证：主随机流一致 → 指纹与选择无关字段逐单元一致。

    选择相关字段（admitted/chosen/b_treat/b_risk_treat）允许不同——
    那正是"期望预测 vs MC 预测"的差异所在。
    """
    r2_result = r2.run_scenario(
        scenario=next(s for s in r2.SCENARIOS if s.name == result["scenario"]),
        seed=result["seed"], n_units=result["n_units"], n_candidates=result["n_candidates"],
        slack=result["slack"], delta=result["delta"], alpha=result["alpha"])
    if result["draw_fingerprint"] != r2_result["draw_fingerprint"]:
        raise AssertionError("R3 与 R2 的 draw_fingerprint 不一致（主随机流应相同）")
    r3_by_id = {row["unit_id"]: row for row in result["orders"]}
    r2_by_id = {row["unit_id"]: row for row in r2_result["orders"]}
    selection_free_keys = [
        "c0_eta_b", "c0_b_base_arrival", "c0_b_risk_base",
        "c1_eta_b", "c1_b_base_arrival", "c1_b_risk_base",
        "c_base_arrival", "server_chosen",
    ]
    for unit_id, row in r3_by_id.items():
        vrow = r2_by_id[unit_id]
        for key in selection_free_keys:
            if abs(_finite(row[key], key) - _finite(vrow[key], key)) > EPS:
                raise AssertionError(
                    f"与 R2 交叉验证不一致 unit={unit_id} {key}: {row[key]} != {vrow[key]}")


def check_seed(module: Any, r2: Any, seed: int) -> None:
    for scenario in module.SCENARIOS:
        result = module.run_scenario(
            scenario=scenario, seed=seed, n_units=MANIFEST["n_units"],
            n_candidates=MANIFEST["n_candidates"], slack=MANIFEST["SLACK"],
            delta=MANIFEST["delta"], alpha=MANIFEST["alpha"], m=MANIFEST["m"])
        _check_batch(result, module)
        _cross_check_r2(result, r2)
        print(f"PASS seed={seed} scenario={scenario.name} (MC protocol replay + R2 cross-check)")


def main() -> int:
    parser = argparse.ArgumentParser(description="复现审查 R3 蒙特卡洛预测单元")
    parser.add_argument("module", type=Path, help="r3_mc_prediction_unit.py 路径")
    parser.add_argument("--r2", type=Path, default=Path(__file__).with_name("r2_selection_unit.py"))
    parser.add_argument("--seed", type=int, action="append", dest="seeds")
    args = parser.parse_args()
    module = _load(args.module, "r3_mc_prediction_unit_under_review")
    r2 = _load(args.r2, "r2_selection_unit_for_crosscheck")
    _check_manifest(module)
    seeds = tuple(args.seeds or SEEDS)
    for seed in seeds:
        check_seed(module, r2, seed)
    print(f"PASS all seeds={len(seeds)} manifest=consistent mc_protocol=replayed r2_selection_free=consistent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
