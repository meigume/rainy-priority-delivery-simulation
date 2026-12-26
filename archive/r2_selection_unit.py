"""R2 平台选择单元：R1 的随机路况 + 多候选 A + 平台选择规则。

研究蓝图第三级（见 docs/r2-editorial-decision.md 与 PUBLICATIONS.md）：

- R1 是单候选随机单元；R2 只加一个新机制：候选 A 变为 2–3 个，
  每个候选有自己的 B 订单，平台在其中做选择。
- 平台选择规则（与 V2 一致）：
  1) 只考虑满足“预测 B 风险 <= alpha 且预测 C 节省 >= delta”的候选；
  2) 在这些合格候选中选“预期系统增量配送时间最小”者；
  3) 无合格候选则 C 回退基准（非 A 骑手承接），所有 B 直送（不重排）。
- 归因问题：选人这件事本身会不会把 B 风险再推高一截？
  可分离性（B 侧由 slack/alpha/情景决定、C 侧由 delta 决定）
  是否被平台选择打破？
- 与 V2 的关系：R2 等价于 V2 的 n_candidates=k（默认 2），随机抽取
  顺序、选择规则与输出字段与 V2 完全一致；R2(n_candidates=1) 退化为
  R1。两者分别用于交叉验证。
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


V0 = 0.4        # [S] 合成基础速度 km/min（24 km/h）
DISC_R = 5.5    # [S] 非 A 骑手围绕 C 商家的抽样半径 km
TAIL_A = 0.55   # [S] 雨天右尾乘数结构系数
TAIL_B = 0.45   # [S] 雨天右尾乘数结构系数
SLACK = 10.0    # [S] B 保护窗口（分钟）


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
    """候选 A：位置、B 顾客、A->B 与 A->CM 路段乘数。"""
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
    candidates: tuple[CandidateDraw, ...]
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


def generate_units(scenario: Scenario, n_units: int, n_candidates: int, seed: int) -> list[Unit]:
    """随机抽取顺序与 V2 (n_candidates=k) 完全一致，供交叉验证。"""
    if n_units < 1 or not 1 <= n_candidates <= 3:
        raise ValueError("n_units positive, n_candidates in [1,3]")
    rng = random.Random(seed)
    n_idle, n_busy = (0, 2) if scenario.peak else (2, 1)  # [S] 峰期无空闲骑手
    units: list[Unit] = []
    for unit_id in range(n_units):
        cm = Point(0.0, 0.0)
        dx, dy = _polar(rng, rng.uniform(0.5, 2.0))  # [S] C 顾客距商家 0.5–2 km
        cc = Point(dx, dy)
        t_ready = rng.uniform(0.0, 5.0)              # [S] C 餐备好时刻
        u_mc = rng.random()                          # CM->CC 路段乘数（两模式共用）
        candidates = []
        for _ in range(n_candidates):
            dx, dy = _polar(rng, rng.uniform(0.3, 1.2))  # [S] A 距 C 商家 0.3–1.2 km
            pos_a = Point(dx, dy)
            dx, dy = _polar(rng, rng.uniform(0.8, 2.5))  # [S] B 顾客在 A 前方 0.8–2.5 km
            pos_b = Point(pos_a.x + dx, pos_a.y + dy)
            candidates.append(CandidateDraw(pos_a, pos_b, rng.random(), rng.random()))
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
        units.append(Unit(unit_id, cm, cc, t_ready, u_mc, tuple(candidates), tuple(servers)))
    return units


def _fingerprint(units: list[Unit]) -> str:
    payload = []
    for unit in units:
        cand = ",".join(
            f"{c.pos_a.x:.6f}:{c.pos_a.y:.6f}:{c.pos_b.x:.6f}:{c.pos_b.y:.6f}:{c.u_ab:.6f}:{c.u_am:.6f}"
            for c in unit.candidates)
        srv = ",".join(f"{s.pos.x:.6f}:{s.pos.y:.6f}:{s.free_at:.6f}:{s.u_icm:.6f}" for s in unit.servers)
        payload.append(
            f"{unit.unit_id}|{unit.cm.x:.6f}|{unit.cm.y:.6f}|{unit.cc.x:.6f}|{unit.cc.y:.6f}|"
            f"{unit.t_ready:.6f}|{unit.u_mc:.6f}|{cand}|{srv}"
        )
    return hashlib.sha256(";".join(payload).encode("utf-8")).hexdigest()


def evaluate(unit: Unit, scenario: Scenario, slack: float, delta: float, alpha: float) -> dict:
    """预测（期望乘数）选 A；实际（随机乘数）算结果。"""
    s = scenario.rain_severity
    em = _e_mult(s)
    v0 = V0
    cm_cc_pred = unit.cm.dist(unit.cc) / v0 * em
    # 基准 C 服务器：最早可完成 C 者（期望口径，与候选无关）
    best_server, c_base_pred = -1, math.inf
    for j, srv in enumerate(unit.servers):
        travel = srv.pos.dist(unit.cm) / v0 * em
        complete = max(unit.t_ready, srv.free_at + travel) + cm_cc_pred
        if complete < c_base_pred:
            c_base_pred, best_server = complete, j

    preds = []
    for i, cand in enumerate(unit.candidates):
        km_a_b = cand.pos_a.dist(cand.pos_b)
        km_a_cm = cand.pos_a.dist(unit.cm)
        km_cc_b = unit.cc.dist(cand.pos_b)
        eta_b = km_a_b / v0 * em
        a_cm = km_a_cm / v0 * em
        cc_b = km_cc_b / v0 * em
        t_c_treat = max(unit.t_ready, a_cm) + cm_cc_pred
        t_b_treat = max(unit.t_ready, a_cm) + cm_cc_pred + cc_b
        risk = 1.0 if t_b_treat > eta_b + slack else 0.0
        saving = c_base_pred - t_c_treat
        incr = (t_b_treat + t_c_treat) - (eta_b + c_base_pred)
        preds.append({
            "i": i, "eta_b": eta_b, "risk": risk, "saving": saving, "incr": incr,
            "km_a_b": km_a_b, "km_a_cm": km_a_cm, "km_cc_b": km_cc_b,
            "eligible": risk <= alpha and saving >= delta - 1e-12,
        })

    eligible = [p for p in preds if p["eligible"]]
    if eligible:
        chosen = min(eligible, key=lambda p: (p["incr"], p["i"]))["i"]
        reason = None
    else:
        chosen = None
        if all(p["risk"] > alpha for p in preds):
            reason = "b_risk"
        elif all(p["saving"] < delta - 1e-12 for p in preds):
            reason = "c_saving"
        else:
            reason = "mixed"

    # 实际：随机乘数；同路段（A_i->B_i、CM->CC）与预测共用同一 u
    mult = lambda u: _mult(s, u)  # noqa: E731
    cm_cc_act = unit.cm.dist(unit.cc) / v0 * mult(unit.u_mc)
    b_base = [c.pos_a.dist(c.pos_b) / v0 * mult(c.u_ab) for c in unit.candidates]
    srv = unit.servers[best_server]
    c_base_act = max(unit.t_ready, srv.free_at + srv.pos.dist(unit.cm) / v0 * mult(srv.u_icm)) + cm_cc_act
    b_treat = list(b_base)
    if chosen is None:
        c_treat_act = c_base_act
        speedup_actual = 0.0
    else:
        cand = unit.candidates[chosen]
        a_cm = cand.pos_a.dist(unit.cm) / v0 * mult(cand.u_am)
        cc_b = unit.cc.dist(cand.pos_b) / v0 * mult(cand.u_ab)
        b_treat[chosen] = max(unit.t_ready, a_cm) + cm_cc_act + cc_b
        c_treat_act = max(unit.t_ready, a_cm) + cm_cc_act
        speedup_actual = c_base_act - c_treat_act
    unfulfilled = 1.0 if chosen is not None and speedup_actual < delta else 0.0

    row: dict = {
        "unit_id": unit.unit_id, "scenario": scenario.name,
        "cm_x": unit.cm.x, "cm_y": unit.cm.y, "cc_x": unit.cc.x, "cc_y": unit.cc.y,
        "t_ready": unit.t_ready, "u_mc": unit.u_mc,
        "admitted": chosen is not None, "rejection_reason": reason,
        "chosen": chosen, "server_chosen": best_server,
        "c_base_arrival": c_base_act, "c_treat_arrival": c_treat_act,
        "c_speedup_actual": speedup_actual, "unfulfilled": unfulfilled,
        "c_speedup_pred": preds[chosen]["saving"] if chosen is not None else None,
        "chosen_incr_pred": preds[chosen]["incr"] if chosen is not None else None,
        "chosen_incr_actual": None,
        "b_base_arrival_chosen": None, "b_treat_arrival_chosen": None,
        "b_risk_base_chosen": None, "b_risk_treat_chosen": None,
    }
    if chosen is not None:
        row["chosen_incr_actual"] = (
            (b_treat[chosen] + c_treat_act) - (b_base[chosen] + c_base_act))
        row["b_base_arrival_chosen"] = b_base[chosen]
        row["b_treat_arrival_chosen"] = b_treat[chosen]
        row["b_risk_base_chosen"] = 1.0 if b_base[chosen] > preds[chosen]["eta_b"] + slack else 0.0
        row["b_risk_treat_chosen"] = 1.0 if b_treat[chosen] > preds[chosen]["eta_b"] + slack else 0.0
    for i, p in enumerate(preds):
        c = unit.candidates[i]
        row[f"c{i}_a_x"], row[f"c{i}_a_y"] = c.pos_a.x, c.pos_a.y
        row[f"c{i}_b_x"], row[f"c{i}_b_y"] = c.pos_b.x, c.pos_b.y
        row[f"c{i}_u_ab"], row[f"c{i}_u_am"] = c.u_ab, c.u_am
        row[f"c{i}_eta_b"] = p["eta_b"]
        row[f"c{i}_pred_b_risk"] = p["risk"]
        row[f"c{i}_pred_c_saving"] = p["saving"]
        row[f"c{i}_pred_incr"] = p["incr"]
        row[f"c{i}_eligible"] = p["eligible"]
        row[f"c{i}_b_base_arrival"] = b_base[i]
        row[f"c{i}_b_treat_arrival"] = b_treat[i]
        row[f"c{i}_b_risk_base"] = 1.0 if b_base[i] > p["eta_b"] + slack else 0.0
        row[f"c{i}_b_risk_treat"] = 1.0 if b_treat[i] > p["eta_b"] + slack else 0.0
    for j, srv in enumerate(unit.servers):
        row[f"s{j}_x"], row[f"s{j}_y"] = srv.pos.x, srv.pos.y
        row[f"s{j}_free_at"], row[f"s{j}_u_icm"] = srv.free_at, srv.u_icm
    return row


def _summarize(rows: list[dict], n_candidates: int, n_servers: int, delta: float) -> dict:
    n_units = len(rows)
    admitted = [row for row in rows if row["admitted"]]
    rejected = [row for row in rows if not row["admitted"]]
    reasons = {name: sum(1 for row in rejected if row["rejection_reason"] == name)
               for name in ("b_risk", "c_saving", "mixed")}
    b_base_all = [row[f"c{i}_b_risk_base"] for row in rows for i in range(n_candidates)]
    b_treat_all = [row[f"c{i}_b_risk_treat"] for row in rows for i in range(n_candidates)]
    b_ins = [row["b_risk_treat_chosen"] for row in admitted]
    speedup_act = [row["c_speedup_actual"] for row in rows]
    speedup_adm = [row["c_speedup_actual"] for row in admitted]
    speedup_pred_adm = [row["c_speedup_pred"] for row in admitted]
    mean_eligible = [sum(1 for i in range(n_candidates) if row[f"c{i}_eligible"]) for row in rows]
    return {
        "n_units": n_units, "n_admitted": len(admitted),
        "admission_rate": len(admitted) / n_units if n_units else 0.0,
        "b_risk_baseline_all": sum(b_base_all) / len(b_base_all) if b_base_all else 0.0,
        "b_risk_treatment_all": sum(b_treat_all) / len(b_treat_all) if b_treat_all else 0.0,
        "b_risk_inserted": sum(b_ins) / len(b_ins) if b_ins else 0.0,
        "c_speedup_mean_all": sum(speedup_act) / len(speedup_act) if speedup_act else 0.0,
        "c_speedup_mean_admitted": sum(speedup_adm) / len(speedup_adm) if speedup_adm else 0.0,
        "c_unfulfilled_rate": sum(row["unfulfilled"] for row in admitted) / len(admitted) if admitted else 0.0,
        "pred_optimism_admitted": (
            sum(speedup_pred_adm) / len(speedup_pred_adm) - sum(speedup_adm) / len(speedup_adm)
            if speedup_adm else 0.0
        ),
        "reject_b_risk": reasons["b_risk"], "reject_c_saving": reasons["c_saving"],
        "reject_mixed": reasons["mixed"],
        "mean_eligible": sum(mean_eligible) / len(mean_eligible) if mean_eligible else 0.0,
        "n_candidates": n_candidates, "n_servers": n_servers,
    }


def run_scenario(*, scenario: Scenario = SCENARIOS[0], seed: int = 20260909,
                 n_units: int = 240, n_candidates: int = 2, slack: float = SLACK,
                 delta: float = 1.0, alpha: float = 0.10) -> dict:
    """作者/复现窄接口：一批多候选选择单元。"""
    if slack <= 0 or delta < 0 or not 0 <= alpha <= 1 or not 1 <= n_candidates <= 3:
        raise ValueError("参数越界: slack>0, delta>=0, alpha in [0,1], n_candidates in [1,3]")
    units = generate_units(scenario, n_units, n_candidates, seed)
    rows = [evaluate(unit, scenario, slack, delta, alpha) for unit in units]
    return {
        "model_spec_id": "r2-selection-unit-1.0",
        "scenario": scenario.name, "seed": seed, "n_units": n_units,
        "n_candidates": n_candidates, "slack": slack, "delta": delta, "alpha": alpha,
        "draw_fingerprint": _fingerprint(units),
        "orders": rows,
        "summary": _summarize(rows, n_candidates, len(units[0].servers) if units else 0, delta),
    }


def simulate_all(**kwargs: object) -> dict[str, object]:
    return {
        "metadata": {
            "model": "stochastic (A,B,C) unit with platform selection among eligible riders",
            "common_random_numbers": True,
            "metrics": {
                "B": "actual arrival > ETA + SLACK (chosen A's B)",
                "C": "actual speedup = baseline arrival - treatment arrival",
                "selection": "min predicted system incremental time among eligible candidates",
            },
            "r1": "single-candidate base; R2 adds only the platform selection rule",
        },
        "results": [run_scenario(scenario=scenario, **kwargs) for scenario in SCENARIOS],
    }


def _write_csv(path: str, results: list[dict]) -> None:
    output = Path(path)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=output.parent,
                            prefix=".r2-sim-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=list(results[0]["orders"][0]))
        writer.writeheader()
        for result in results:
            writer.writerows(result["orders"])
    temporary.replace(output)


def _self_check() -> None:
    result = run_scenario(scenario=SCENARIOS[0], seed=7, n_units=120, n_candidates=2)
    rows = result["orders"]
    assert len(rows) == 120
    assert result["draw_fingerprint"]
    assert any(row["admitted"] for row in rows), "自检批次应包含准入单元"
    assert any(not row["admitted"] for row in rows), "自检批次应包含被拒单元"
    em = _e_mult(SCENARIOS[0].rain_severity)
    for row in rows:
        n_cand = result["n_candidates"]
        assert row["admitted"] is (row["chosen"] is not None)
        assert row["rejection_reason"] in {None, "b_risk", "c_saving", "mixed"}
        if row["admitted"]:
            chosen = row["chosen"]
            assert row[f"c{chosen}_eligible"]
            assert row[f"c{chosen}_pred_b_risk"] <= result["alpha"] + 1e-9
            assert row[f"c{chosen}_pred_c_saving"] >= result["delta"] - 1e-9
            eligibles = [i for i in range(n_cand) if row[f"c{i}_eligible"]]
            assert chosen == min(eligibles, key=lambda i: (row[f"c{i}_pred_incr"], i))
            assert row["b_risk_treat_chosen"] in {0.0, 1.0}
            assert abs(row["chosen_incr_actual"] - (
                (row[f"c{chosen}_b_treat_arrival"] + row["c_treat_arrival"])
                - (row[f"c{chosen}_b_base_arrival"] + row["c_base_arrival"]))) < 1e-9
        else:
            assert not any(row[f"c{i}_eligible"] for i in range(n_cand))
            assert row["c_speedup_actual"] == 0.0
            assert abs(row["c_treat_arrival"] - row["c_base_arrival"]) < 1e-9
            assert row["rejection_reason"] is not None
        assert abs(row["c_speedup_actual"] - (row["c_base_arrival"] - row["c_treat_arrival"])) < 1e-9
        assert row["unfulfilled"] in {0.0, 1.0}
        assert row["unfulfilled"] == (1.0 if row["admitted"] and row["c_speedup_actual"] < result["delta"] else 0.0)
    for name, value in result["summary"].items():
        if "rate" in name:
            assert 0.0 <= value <= 1.0 + 1e-9, f"summary.{name} 越界: {value}"
    print("self-check: ok (R2 selection unit; eligible filter + min predicted incremental)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--units", type=int, default=240)
    parser.add_argument("--candidates", type=int, default=2)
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
    output = simulate_all(n_units=args.units, n_candidates=args.candidates, seed=args.seed,
                          slack=args.slack, delta=args.delta, alpha=args.alpha)
    if args.csv:
        _write_csv(args.csv, output["results"])
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
