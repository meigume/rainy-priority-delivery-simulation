"""R1 随机路况单元：R0 的几何 + 每路段随机雨天乘数（单候选 A）。

研究蓝图第二级（见 docs/r1-editorial-decision.md 与 PUBLICATIONS.md）：

- R0 是确定性世界（期望乘数，预测=实际）；R1 只加一个新机制——
  每路段旅行时间乘以随机乘数 m(u)=1+s*(0.55+0.45u)，u 按路段抽取。
- 仍为单 A、单 B、单 C：没有平台选择（R2 才加）。
- 基准/处理共享受同一批乘数（CRN）：A->B、CM->CC 为同一路段，
  在两种模式下用同一个 u；A->CM 只在处理中出现，服务器 I->CM 只在
  基准中出现。
- 准入仍用期望预测（预测 B 风险退化为 0/1，预测 C 节省 >= delta）；
  实际结果用随机乘数——“未兑现”第一次出现：已准入但实际提速 < delta。
- 验证：确定性可行在随机下变成什么；B 基准风险第一次可能非零
  （承诺 ETA 是期望值，天气差时即使不插单也可能破线）；
  slack/alpha/delta 的可分离性是否被随机性打破；预测 vs 实际的裂缝规模。
- 与 V2 的关系：R1 等价于 V2 在 n_candidates=1 时的退化（无平台选择），
  随机抽取顺序与 V2 完全一致，供交叉验证。
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile


V0 = 0.4        # [S] 合成基础速度 km/min（24 km/h），与 V0/V2 一致
DISC_R = 5.5    # [S] 非 A 骑手围绕 C 商家的抽样半径 km
TAIL_A = 0.55   # [S] 雨天右尾乘数结构系数（沿用 V1/V2）
TAIL_B = 0.45   # [S] 雨天右尾乘数结构系数
SLACK = 10.0    # [S] B 保护窗口（分钟），默认与 V2 一致


@dataclass(frozen=True)
class Scenario:
    rain: str
    rain_severity: float
    peak: bool

    @property
    def name(self) -> str:
        return f"{self.rain}_{'peak' if self.peak else 'offpeak'}"


SCENARIOS = (
    Scenario("low", 0.05, False), Scenario("low", 0.05, True),
    Scenario("medium", 0.35, False), Scenario("medium", 0.35, True),
    Scenario("high", 0.70, False), Scenario("high", 0.70, True),
)


@dataclass(frozen=True)
class Point:
    x: float
    y: float

    def dist(self, other: "Point") -> float:
        return math.hypot(self.x - other.x, self.y - other.y)


@dataclass(frozen=True)
class CandidateDraw:
    """唯一候选 A：位置、B 顾客、A->B 与 A->CM 路段乘数。"""
    pos_a: Point
    pos_b: Point
    u_ab: float
    u_am: float


@dataclass(frozen=True)
class ServerDraw:
    """非 A 骑手：位置、最早空闲时刻、I->CM 路段乘数。"""
    pos: Point
    free_at: float
    u_icm: float


@dataclass(frozen=True)
class Unit:
    """一个 (A,B,C) 机会的全部共享随机抽取（基准/处理共用，CRN）。"""
    unit_id: int
    cm: Point
    cc: Point
    t_ready: float
    u_mc: float
    cand: CandidateDraw
    servers: tuple[ServerDraw, ...]


def _mult(severity: float, u: float) -> float:
    """[S] 路段雨天乘数：1 + severity*(0.55 + 0.45u)。"""
    return 1.0 + severity * (TAIL_A + TAIL_B * u)


def _e_mult(severity: float) -> float:
    """期望乘数（u 的期望为 0.5），预测时使用。"""
    return 1.0 + severity * (TAIL_A + TAIL_B * 0.5)


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    values = sorted(values)
    position = (len(values) - 1) * p
    lower, upper = math.floor(position), math.ceil(position)
    if lower == upper:
        return values[lower]
    weight = position - lower
    return values[lower] * (1 - weight) + values[upper] * weight


def _polar(rng: random.Random, radius: float) -> tuple[float, float]:
    angle = rng.random() * 2.0 * math.pi
    return math.cos(angle) * radius, math.sin(angle) * radius


def generate_units(scenario: Scenario, n_units: int, seed: int) -> list[Unit]:
    """随机抽取顺序与 V2 (n_candidates=1) 完全一致，供交叉验证。"""
    if n_units < 1:
        raise ValueError("n_units must be positive")
    rng = random.Random(seed)
    n_idle, n_busy = (0, 2) if scenario.peak else (2, 1)  # [S] 峰期无空闲骑手
    units: list[Unit] = []
    for unit_id in range(n_units):
        cm = Point(0.0, 0.0)
        dx, dy = _polar(rng, rng.uniform(0.5, 2.0))  # [S] C 顾客距商家 0.5–2 km
        cc = Point(dx, dy)
        t_ready = rng.uniform(0.0, 5.0)              # [S] C 餐备好时刻
        u_mc = rng.random()                          # CM->CC 路段乘数（两模式共用）
        dx, dy = _polar(rng, rng.uniform(0.3, 1.2))  # [S] A 距 C 商家 0.3–1.2 km
        pos_a = Point(dx, dy)
        dx, dy = _polar(rng, rng.uniform(0.8, 2.5))  # [S] B 顾客在 A 前方 0.8–2.5 km
        pos_b = Point(pos_a.x + dx, pos_a.y + dy)
        cand = CandidateDraw(pos_a, pos_b, rng.random(), rng.random())
        servers = []
        for _ in range(n_idle):
            r = DISC_R * math.sqrt(rng.random())
            dx, dy = _polar(rng, r)
            servers.append(ServerDraw(Point(dx, dy), 0.0, rng.random()))
        for _ in range(n_busy):
            r = DISC_R * math.sqrt(rng.random())
            dx, dy = _polar(rng, r)
            free_at = rng.uniform(3.0, 8.0) if scenario.peak else rng.uniform(2.0, 6.0)
            servers.append(ServerDraw(Point(dx, dy), free_at, rng.random()))
        units.append(Unit(unit_id, cm, cc, t_ready, u_mc, cand, tuple(servers)))
    return units


def _fingerprint(units: list[Unit]) -> str:
    payload = []
    for unit in units:
        srv = ",".join(
            f"{s.pos.x:.6f}:{s.pos.y:.6f}:{s.free_at:.6f}:{s.u_icm:.6f}" for s in unit.servers)
        c = unit.cand
        payload.append(
            f"{unit.unit_id}|{unit.cm.x:.6f}|{unit.cm.y:.6f}|{unit.cc.x:.6f}|{unit.cc.y:.6f}|"
            f"{unit.t_ready:.6f}|{unit.u_mc:.6f}|{c.pos_a.x:.6f}|{c.pos_a.y:.6f}|"
            f"{c.pos_b.x:.6f}|{c.pos_b.y:.6f}|{c.u_ab:.6f}|{c.u_am:.6f}|{srv}"
        )
    return hashlib.sha256(";".join(payload).encode("utf-8")).hexdigest()


def evaluate(unit: Unit, scenario: Scenario, slack: float, delta: float, alpha: float) -> dict:
    """预测（期望乘数）决定准入；实际（随机乘数）决定结果。"""
    s = scenario.rain_severity
    em = _e_mult(s)
    v0 = V0
    c = unit.cand
    km_a_cm = c.pos_a.dist(unit.cm)
    km_cm_cc = unit.cm.dist(unit.cc)
    km_cc_b = unit.cc.dist(c.pos_b)
    km_a_b = c.pos_a.dist(c.pos_b)
    eta_b = km_a_b / v0 * em
    cm_cc_pred = km_cm_cc / v0 * em
    a_cm_pred = km_a_cm / v0 * em
    cc_b_pred = km_cc_b / v0 * em
    t_b_base_pred = eta_b
    t_b_treat_pred = max(unit.t_ready, a_cm_pred) + cm_cc_pred + cc_b_pred
    # 基准 C 服务器：最早可完成 C 者（期望口径）
    best_server, c_base_pred = -1, math.inf
    for j, srv in enumerate(unit.servers):
        travel = srv.pos.dist(unit.cm) / v0 * em
        complete = max(unit.t_ready, srv.free_at + travel) + cm_cc_pred
        if complete < c_base_pred:
            c_base_pred, best_server = complete, j
    c_treat_pred = max(unit.t_ready, a_cm_pred) + cm_cc_pred
    saving_pred = c_base_pred - c_treat_pred
    risk_pred = 1.0 if t_b_treat_pred > eta_b + slack else 0.0
    admitted = risk_pred <= alpha and saving_pred >= delta - 1e-12
    if admitted:
        reason = None
    elif risk_pred > alpha and saving_pred < delta - 1e-12:
        reason = "both"
    elif risk_pred > alpha:
        reason = "b_risk"
    else:
        reason = "c_saving"

    # 实际：随机乘数；同路段（A->B、CM->CC）与预测/基准共用同一 u
    mult = lambda u: _mult(s, u)  # noqa: E731
    a_cm_act = km_a_cm / v0 * mult(c.u_am)
    cm_cc_act = km_cm_cc / v0 * mult(unit.u_mc)
    cc_b_act = km_cc_b / v0 * mult(c.u_ab)
    t_b_base_act = km_a_b / v0 * mult(c.u_ab)
    srv = unit.servers[best_server]
    c_base_act = max(unit.t_ready, srv.free_at + srv.pos.dist(unit.cm) / v0 * mult(srv.u_icm)) + cm_cc_act
    # 未准入单元 A 不绕行：处理到达/风险/提速等于基准（同 V2 语义）
    if admitted:
        t_b_treat_act = max(unit.t_ready, a_cm_act) + cm_cc_act + cc_b_act
        c_treat_act = max(unit.t_ready, a_cm_act) + cm_cc_act
    else:
        t_b_treat_act = t_b_base_act
        c_treat_act = c_base_act
    speedup_actual = c_base_act - c_treat_act
    b_risk_base = 1.0 if t_b_base_act > eta_b + slack else 0.0
    b_risk_treat = b_risk_base if not admitted else (1.0 if t_b_treat_act > eta_b + slack else 0.0)
    unfulfilled = 1.0 if admitted and speedup_actual < delta else 0.0
    return {
        "unit_id": unit.unit_id, "scenario": scenario.name,
        "cm_x": unit.cm.x, "cm_y": unit.cm.y, "cc_x": unit.cc.x, "cc_y": unit.cc.y,
        "a_x": c.pos_a.x, "a_y": c.pos_a.y, "b_x": c.pos_b.x, "b_y": c.pos_b.y,
        "t_ready": unit.t_ready, "u_ab": c.u_ab, "u_am": c.u_am, "u_mc": unit.u_mc,
        "km_a_cm": km_a_cm, "km_cm_cc": km_cm_cc, "km_cc_b": km_cc_b, "km_a_b": km_a_b,
        "eta_b": eta_b,
        "pred_saving": saving_pred, "pred_risk": risk_pred,
        "admitted": admitted, "rejection_reason": reason,
        "t_b_base_act": t_b_base_act, "t_b_treat_act": t_b_treat_act,
        "c_base_act": c_base_act, "c_treat_act": c_treat_act,
        "speedup_actual": speedup_actual,
        "b_risk_base": b_risk_base, "b_risk_treat": b_risk_treat,
        "unfulfilled": unfulfilled, "server_chosen": best_server,
        "detour_excess_km": km_a_cm + km_cm_cc + km_cc_b - km_a_b,
        "slack_used_act": (eta_b + slack) - t_b_treat_act,
    } | {f"s{j}_x": srv.pos.x for j, srv in enumerate(unit.servers)} \
      | {f"s{j}_y": srv.pos.y for j, srv in enumerate(unit.servers)} \
      | {f"s{j}_free_at": srv.free_at for j, srv in enumerate(unit.servers)} \
      | {f"s{j}_u_icm": srv.u_icm for j, srv in enumerate(unit.servers)}


def _summarize(rows: list[dict], n_servers: int, delta: float) -> dict:
    n_units = len(rows)
    admitted = [row for row in rows if row["admitted"]]
    rejected = [row for row in rows if not row["admitted"]]
    reasons = {name: sum(1 for row in rejected if row["rejection_reason"] == name)
               for name in ("b_risk", "c_saving", "both")}
    speedup_act = [row["speedup_actual"] for row in rows]
    speedup_adm = [row["speedup_actual"] for row in admitted]
    speedup_pred_adm = [row["pred_saving"] for row in admitted]
    slack_act = [row["slack_used_act"] for row in rows]
    return {
        "n_units": n_units, "n_admitted": len(admitted),
        "admission_rate": len(admitted) / n_units if n_units else 0.0,
        "b_risk_base_rate": sum(row["b_risk_base"] for row in rows) / n_units if n_units else 0.0,
        "b_risk_treat_rate": sum(row["b_risk_treat"] for row in rows) / n_units if n_units else 0.0,
        "b_risk_inserted": sum(row["b_risk_treat"] for row in admitted) / len(admitted) if admitted else 0.0,
        "c_speedup_mean_all": sum(speedup_act) / len(speedup_act) if speedup_act else 0.0,
        "c_speedup_mean_admitted": sum(speedup_adm) / len(speedup_adm) if speedup_adm else 0.0,
        "c_unfulfilled_rate": sum(row["unfulfilled"] for row in admitted) / len(admitted) if admitted else 0.0,
        "pred_optimism_admitted": (
            sum(speedup_pred_adm) / len(speedup_pred_adm) - sum(speedup_adm) / len(speedup_adm)
            if speedup_adm else 0.0
        ),
        "reject_b_risk": reasons["b_risk"], "reject_c_saving": reasons["c_saving"],
        "reject_both": reasons["both"],
        "slack_used_act_p50": _percentile(slack_act, 0.50),
        "slack_used_act_p05": _percentile(slack_act, 0.05),
        "n_servers": n_servers,
    }


def run_scenario(*, scenario: Scenario = SCENARIOS[0], seed: int = 20260909,
                 n_units: int = 240, slack: float = SLACK, delta: float = 1.0,
                 alpha: float = 0.10) -> dict:
    """作者/复现窄接口：一批随机路况 (A,B,C) 单元。"""
    if slack <= 0 or delta < 0 or not 0 <= alpha <= 1:
        raise ValueError("slack positive, delta non-negative, alpha in [0,1]")
    units = generate_units(scenario, n_units, seed)
    rows = [evaluate(unit, scenario, slack, delta, alpha) for unit in units]
    return {
        "model_spec_id": "r1-stochastic-unit-1.0",
        "scenario": scenario.name, "seed": seed, "n_units": n_units,
        "slack": slack, "delta": delta, "alpha": alpha, "n_candidates": 1,
        "draw_fingerprint": _fingerprint(units),
        "orders": rows,
        "summary": _summarize(rows, len(units[0].servers) if units else 0, delta),
    }


def simulate_all(**kwargs: object) -> dict[str, object]:
    return {
        "metadata": {
            "model": "stochastic (A,B,C) unit; expected-time admission, randomized leg draws",
            "common_random_numbers": True,
            "metrics": {
                "B": "actual arrival > ETA + SLACK (baseline vs treatment)",
                "C": "actual speedup = baseline arrival - treatment arrival; unfulfilled if admitted and < delta",
            },
            "r0": "deterministic base layer; R1 adds only per-leg random rain multipliers",
        },
        "results": [run_scenario(scenario=scenario, **kwargs) for scenario in SCENARIOS],
    }


def _write_csv(path: str, results: list[dict]) -> None:
    output = Path(path)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=output.parent,
                            prefix=".r1-sim-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=list(results[0]["orders"][0]))
        writer.writeheader()
        for result in results:
            writer.writerows(result["orders"])
    temporary.replace(output)


def _self_check() -> None:
    result = run_scenario(scenario=SCENARIOS[0], seed=7, n_units=120)
    rows = result["orders"]
    assert len(rows) == 120
    assert result["draw_fingerprint"]
    assert any(row["admitted"] for row in rows), "自检批次应包含准入单元"
    assert any(not row["admitted"] for row in rows), "自检批次应包含被拒单元"
    em = _e_mult(SCENARIOS[0].rain_severity)
    for row in rows:
        a_cm = row["km_a_cm"] / V0 * em
        cm_cc = row["km_cm_cc"] / V0 * em
        cc_b = row["km_cc_b"] / V0 * em
        eta = row["km_a_b"] / V0 * em
        assert abs(row["eta_b"] - eta) < 1e-9
        t_b_treat_pred = max(row["t_ready"], a_cm) + cm_cc + cc_b
        risk_pred = 1.0 if t_b_treat_pred > eta + result["slack"] else 0.0
        assert abs(row["pred_risk"] - risk_pred) < 1e-9
        admitted = risk_pred <= result["alpha"] and row["pred_saving"] >= result["delta"] - 1e-12
        assert row["admitted"] is admitted
        assert row["b_risk_base"] in {0.0, 1.0} and row["b_risk_treat"] in {0.0, 1.0}
        assert abs(row["speedup_actual"] - (row["c_base_act"] - row["c_treat_act"])) < 1e-9
        assert row["unfulfilled"] == (1.0 if row["admitted"] and row["speedup_actual"] < result["delta"] else 0.0)
        assert row["rejection_reason"] in {None, "b_risk", "c_saving", "both"}
        assert row["admitted"] is (row["rejection_reason"] is None)
    for name, value in result["summary"].items():
        if "rate" in name:
            assert 0.0 <= value <= 1.0 + 1e-9, f"summary.{name} 越界: {value}"
    print("self-check: ok (R1 stochastic unit; expected admission, randomized actuals, CRN)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--units", type=int, default=240)
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--slack", type=float, default=SLACK)
    parser.add_argument("--delta", type=float, default=1.0)
    parser.add_argument("--alpha", type=float, default=0.10)
    parser.add_argument("--csv", metavar="PATH")
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    output = simulate_all(n_units=args.units, seed=args.seed, slack=args.slack,
                          delta=args.delta, alpha=args.alpha)
    if args.csv:
        _write_csv(args.csv, output["results"])
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
