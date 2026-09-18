"""V2 空间插单单元仿真：最小决策单元 (A,B,C)。

V1（priority_simulation.py）是无空间的 B/C 队列插入机制检查器；
V2 重做最小空间决策单元：A 已取 B 餐在途时，是否让 A 绕行 C 商家
取餐、先送 C 再送 B。V1 的结论不延续到 V2（见 docs/v2-editorial-decision.md），
本文件是 V2 的主模型。

模型要点（未标注 [F]/[A] 的均为 [S] 合成假设）：
- 平面欧氏几何，以 C 商家为原点；距离单位 km，无边界效应。
- 基准：A 直送 B；C 由非 A 骑手中“最早可完成 C”者承接（忙碌骑手按
  free_at 等待，C 从不打断在途订单）。
- 处理：先按预测（期望旅行时间）筛选候选 A：预测 B 风险 <= alpha
  且预测 C 节省 >= delta；再在通过者中选择预期系统增量配送时间
  最小者绕行 pos_a -> pos_cm -> pos_cc -> pos_b。
- 路段旅行时间 = 距离/V0 * 雨天乘数；乘数按路段抽取并缓存，
  同路段（A->B、CM->CC）在基准/处理中共用同一乘数（common random numbers）。
- B 的承诺 ETA = 期望直送时间；B 风险 = P(T_B > ETA + 10 分钟)。
- 预测只用期望乘数，预测 B 风险退化为 0/1 指示（多次抽样估计留给 V3）。
- 不实现：抢单、拒单、退款、补偿、价格内生化、骑手收入、平台利润。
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
DISC_R = 5.5    # [S] 非 A 骑手围绕 C 商家的抽样半径 km（近似城市尺度）
TAIL_A = 0.55   # [S] 雨天右尾乘数结构系数（沿用 V1）
TAIL_B = 0.45   # [S] 雨天右尾乘数结构系数（沿用 V1）
SLACK = 10.0    # [S] B 保护窗口（分钟），与 V1 一致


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
    """候选 A 的空间与随机抽取：A 位置、B 顾客位置、A->B 与 A->CM 路段乘数。"""
    pos_a: Point
    pos_b: Point
    u_ab: float
    u_am: float


@dataclass(frozen=True)
class ServerDraw:
    """非 A 骑手：当前位置、最早空闲时刻、I->CM 路段乘数。"""
    pos: Point
    free_at: float
    u_icm: float


@dataclass(frozen=True)
class UnitDraw:
    """一个 (A,B,C) 机会的全部共享随机抽取（基准/处理共用，CRN）。"""
    unit_id: int
    cm: Point
    cc: Point
    t_ready: float
    u_mc: float
    candidates: tuple[CandidateDraw, ...]
    servers: tuple[ServerDraw, ...]


def _mult(severity: float, u: float) -> float:
    """[S] 路段雨天乘数：1 + severity*(0.55 + 0.45u)，结构沿用 V1。"""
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


def generate_batch(scenario: Scenario, n_units: int, n_candidates: int, seed: int) -> list[UnitDraw]:
    """生成一批 (A,B,C) 机会；基准/处理必须复用同一批抽取。"""
    if n_units < 1 or not 1 <= n_candidates <= 3:
        raise ValueError("n_units must be positive and n_candidates in [1,3]")
    rng = random.Random(seed)
    n_idle, n_busy = (0, 2) if scenario.peak else (2, 1)  # [S] 峰期无空闲骑手
    units: list[UnitDraw] = []
    for unit_id in range(n_units):
        cm = Point(0.0, 0.0)
        dx, dy = _polar(rng, rng.uniform(0.5, 2.0))  # [S] C 顾客距商家 0.5–2 km
        cc = Point(dx, dy)
        t_ready = rng.uniform(0.0, 5.0)              # [S] C 餐备好时刻（分钟）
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
        units.append(UnitDraw(unit_id, cm, cc, t_ready, u_mc, tuple(candidates), tuple(servers)))
    return units


def _fingerprint(units: list[UnitDraw]) -> str:
    payload = []
    for unit in units:
        cand = ",".join(
            f"{c.pos_a.x:.6f}:{c.pos_a.y:.6f}:{c.pos_b.x:.6f}:{c.pos_b.y:.6f}:{c.u_ab:.6f}:{c.u_am:.6f}"
            for c in unit.candidates
        )
        srv = ",".join(f"{s.pos.x:.6f}:{s.pos.y:.6f}:{s.free_at:.6f}:{s.u_icm:.6f}" for s in unit.servers)
        payload.append(
            f"{unit.unit_id}|{unit.cm.x:.6f}|{unit.cm.y:.6f}|{unit.cc.x:.6f}|{unit.cc.y:.6f}|"
            f"{unit.t_ready:.6f}|{unit.u_mc:.6f}|{cand}|{srv}"
        )
    return hashlib.sha256(";".join(payload).encode("utf-8")).hexdigest()


def predict_unit(unit: UnitDraw, scenario: Scenario, delta: float, alpha: float) -> dict:
    """预测阶段：只用期望旅行时间，输出每候选的准入指标与平台选择。"""
    s = scenario.rain_severity
    em = _e_mult(s)
    cm_cc = unit.cm.dist(unit.cc) / V0 * em
    best_server, best_base = -1, math.inf
    for j, srv in enumerate(unit.servers):
        travel = srv.pos.dist(unit.cm) / V0 * em
        complete = max(unit.t_ready, srv.free_at + travel) + cm_cc
        if complete < best_base:
            best_base, best_server = complete, j
    preds = []
    for i, cand in enumerate(unit.candidates):
        eta_b = cand.pos_a.dist(cand.pos_b) / V0 * em
        a_cm = cand.pos_a.dist(unit.cm) / V0 * em
        cc_b = unit.cc.dist(cand.pos_b) / V0 * em
        t_b_base = eta_b
        t_c_treat = max(unit.t_ready, a_cm) + cm_cc
        t_b_treat = max(unit.t_ready, a_cm) + cm_cc + cc_b
        risk = 1.0 if t_b_treat > eta_b + SLACK else 0.0  # 期望口径下退化为 0/1
        saving = best_base - t_c_treat
        incr = (t_b_treat + t_c_treat) - (t_b_base + best_base)
        preds.append({
            "i": i, "eta_b": eta_b, "risk": risk, "saving": saving,
            "incr": incr, "eligible": risk <= alpha and saving >= delta,
        })
    eligible = [p for p in preds if p["eligible"]]
    if eligible:
        chosen = min(eligible, key=lambda p: (p["incr"], p["i"]))["i"]
        reason = None
    else:
        chosen = None
        if all(p["risk"] > alpha for p in preds):
            reason = "b_risk"
        elif all(p["saving"] < delta for p in preds):
            reason = "c_saving"
        else:
            reason = "mixed"
    return {"best_base": best_base, "best_server": best_server,
            "preds": preds, "chosen": chosen, "rejection_reason": reason}


def outcome_unit(unit: UnitDraw, scenario: Scenario, chosen: int | None, server_j: int) -> dict:
    """实际阶段：用扰动乘数计算全部到达时间；同一乘数在两种模式下复用。"""
    s = scenario.rain_severity
    cm_cc = unit.cm.dist(unit.cc) / V0 * _mult(s, unit.u_mc)
    b_base = [c.pos_a.dist(c.pos_b) / V0 * _mult(s, c.u_ab) for c in unit.candidates]
    srv = unit.servers[server_j]
    icm = srv.pos.dist(unit.cm) / V0 * _mult(s, srv.u_icm)
    c_base = max(unit.t_ready, srv.free_at + icm) + cm_cc
    b_treat = list(b_base)
    if chosen is None:
        c_treat = c_base
    else:
        cand = unit.candidates[chosen]
        a_cm = cand.pos_a.dist(unit.cm) / V0 * _mult(s, cand.u_am)
        cc_b = unit.cc.dist(cand.pos_b) / V0 * _mult(s, cand.u_ab)
        b_treat[chosen] = max(unit.t_ready, a_cm) + cm_cc + cc_b
        c_treat = max(unit.t_ready, a_cm) + cm_cc
    return {"b_base": b_base, "b_treat": b_treat, "c_base": c_base, "c_treat": c_treat}


def _row_for(unit: UnitDraw, scenario: Scenario, delta: float, alpha: float) -> dict:
    pred = predict_unit(unit, scenario, delta, alpha)
    out = outcome_unit(unit, scenario, pred["chosen"], pred["best_server"])
    row: dict = {
        "unit_id": unit.unit_id, "scenario": scenario.name,
        "admitted": pred["chosen"] is not None,
        "rejection_reason": pred["rejection_reason"],
        "chosen": pred["chosen"],
        "cm_x": unit.cm.x, "cm_y": unit.cm.y,
        "cc_x": unit.cc.x, "cc_y": unit.cc.y,
        "t_ready": unit.t_ready,
        "server_chosen": pred["best_server"],
        "c_base_arrival": out["c_base"], "c_treat_arrival": out["c_treat"],
        "c_speedup_pred": None, "c_speedup_actual": out["c_base"] - out["c_treat"],
        "chosen_incr_pred": None, "chosen_incr_actual": None,
        "b_base_arrival_chosen": None, "b_treat_arrival_chosen": None,
        "b_risk_base_chosen": None, "b_risk_treat_chosen": None,
    }
    if pred["chosen"] is not None:
        p = pred["preds"][pred["chosen"]]
        row["c_speedup_pred"] = p["saving"]
        row["chosen_incr_pred"] = p["incr"]
        row["chosen_incr_actual"] = (
            (out["b_treat"][pred["chosen"]] + out["c_treat"])
            - (out["b_base"][pred["chosen"]] + out["c_base"])
        )
        row["b_base_arrival_chosen"] = out["b_base"][pred["chosen"]]
        row["b_treat_arrival_chosen"] = out["b_treat"][pred["chosen"]]
        row["b_risk_base_chosen"] = 1.0 if out["b_base"][pred["chosen"]] > p["eta_b"] + SLACK else 0.0
        row["b_risk_treat_chosen"] = 1.0 if out["b_treat"][pred["chosen"]] > p["eta_b"] + SLACK else 0.0
    for i, p in enumerate(pred["preds"]):
        c = unit.candidates[i]
        row[f"c{i}_a_x"], row[f"c{i}_a_y"] = c.pos_a.x, c.pos_a.y
        row[f"c{i}_b_x"], row[f"c{i}_b_y"] = c.pos_b.x, c.pos_b.y
        row[f"c{i}_u_ab"], row[f"c{i}_u_am"] = c.u_ab, c.u_am
        row[f"c{i}_eta_b"] = p["eta_b"]
        row[f"c{i}_pred_b_risk"] = p["risk"]
        row[f"c{i}_pred_c_saving"] = p["saving"]
        row[f"c{i}_pred_incr"] = p["incr"]
        row[f"c{i}_eligible"] = p["eligible"]
        row[f"c{i}_b_base_arrival"] = out["b_base"][i]
        row[f"c{i}_b_treat_arrival"] = out["b_treat"][i]
        row[f"c{i}_b_risk_base"] = 1.0 if out["b_base"][i] > p["eta_b"] + SLACK else 0.0
        row[f"c{i}_b_risk_treat"] = 1.0 if out["b_treat"][i] > p["eta_b"] + SLACK else 0.0
    for j, srv in enumerate(unit.servers):
        row[f"s{j}_x"], row[f"s{j}_y"] = srv.pos.x, srv.pos.y
        row[f"s{j}_free_at"], row[f"s{j}_u_icm"] = srv.free_at, srv.u_icm
    row["u_mc"] = unit.u_mc
    return row


def _summarize(rows: list[dict], n_candidates: int, n_servers: int,
               delta: float, alpha: float) -> dict:
    n_units = len(rows)
    admitted = [row for row in rows if row["admitted"]]
    b_risk_base_all = [row[f"c{i}_b_risk_base"] for row in rows for i in range(n_candidates)]
    b_risk_treat_all = [row[f"c{i}_b_risk_treat"] for row in rows for i in range(n_candidates)]
    b_risk_inserted = [row["b_risk_treat_chosen"] for row in admitted]
    b_treat_arrivals = [row[f"c{i}_b_treat_arrival"] for row in rows for i in range(n_candidates)]
    b_base_arrivals = [row[f"c{i}_b_base_arrival"] for row in rows for i in range(n_candidates)]
    c_treat_arrivals = [row["c_treat_arrival"] for row in rows]
    c_base_arrivals = [row["c_base_arrival"] for row in rows]
    c_speed_all = [row["c_speedup_actual"] for row in rows]
    c_speed_admitted = [row["c_speedup_actual"] for row in admitted]
    unfulfilled = sum(1 for row in admitted if row["c_speedup_actual"] < delta) / len(admitted) if admitted else 0.0
    system_incr = [row["chosen_incr_actual"] for row in admitted]
    rejected = [row for row in rows if not row["admitted"]]
    reasons = {reason: sum(1 for row in rejected if row["rejection_reason"] == reason)
               for reason in ("b_risk", "c_saving", "mixed")}
    return {
        "n_units": n_units, "n_admitted": len(admitted),
        "admission_rate": len(admitted) / n_units if n_units else 0.0,
        "b_risk_baseline_all": sum(b_risk_base_all) / len(b_risk_base_all) if b_risk_base_all else 0.0,
        "b_risk_treatment_all": sum(b_risk_treat_all) / len(b_risk_treat_all) if b_risk_treat_all else 0.0,
        "b_risk_inserted": sum(b_risk_inserted) / len(b_risk_inserted) if b_risk_inserted else 0.0,
        "c_speedup_mean_all": sum(c_speed_all) / len(c_speed_all) if c_speed_all else 0.0,
        "c_speedup_mean_admitted": sum(c_speed_admitted) / len(c_speed_admitted) if c_speed_admitted else 0.0,
        "c_unfulfilled_speedup_rate": unfulfilled,
        "system_incr_mean_admitted": sum(system_incr) / len(system_incr) if system_incr else 0.0,
        "rejection_b_risk": reasons["b_risk"], "rejection_c_saving": reasons["c_saving"],
        "rejection_mixed": reasons["mixed"],
        "b_base_mean": sum(b_base_arrivals) / len(b_base_arrivals) if b_base_arrivals else 0.0,
        "b_treat_mean": sum(b_treat_arrivals) / len(b_treat_arrivals) if b_treat_arrivals else 0.0,
        "c_base_mean": sum(c_base_arrivals) / len(c_base_arrivals) if c_base_arrivals else 0.0,
        "c_treat_mean": sum(c_treat_arrivals) / len(c_treat_arrivals) if c_treat_arrivals else 0.0,
        "b_treat_p95": _percentile(b_treat_arrivals, 0.95),
        "b_treat_p99": _percentile(b_treat_arrivals, 0.99),
        "c_treat_p95": _percentile(c_treat_arrivals, 0.95),
        "c_treat_p99": _percentile(c_treat_arrivals, 0.99),
        "n_candidates": n_candidates, "n_servers": n_servers,
    }


def run_batch(*, scenario: Scenario = SCENARIOS[0], seed: int = 20260909, n_units: int = 240,
              n_candidates: int = 2, delta: float = 1.0, alpha: float = 0.10) -> dict:
    """作者/复现窄接口：一批独立 (A,B,C) 机会，每单含基准与处理两套到达。"""
    if delta < 0 or not 0 <= alpha <= 1:
        raise ValueError("delta must be non-negative and alpha in [0,1]")
    units = generate_batch(scenario, n_units, n_candidates, seed)
    rows = [_row_for(unit, scenario, delta, alpha) for unit in units]
    return {
        "model_spec_id": "v2-spatial-unit-1.0",
        "scenario": scenario.name, "seed": seed, "n_units": n_units,
        "n_candidates": n_candidates, "delta": delta, "alpha": alpha,
        "draw_fingerprint": _fingerprint(units),
        "orders": rows,
        "summary": _summarize(rows, n_candidates, len(units[0].servers) if units else 0, delta, alpha),
    }


def simulate_all(**kwargs: object) -> dict[str, object]:
    return {
        "metadata": {
            "model": "spatial (A,B,C) insertion unit with paired baseline/treatment",
            "common_random_numbers": True,
            "metrics": {
                "B": "actual arrival > promised ETA + 10 minutes (chosen A's B)",
                "C": "baseline arrival - treatment arrival (same C in both modes)",
            },
            "v1": "superseded as historical queue-only model; see docs/v2-editorial-decision.md",
        },
        "results": [run_batch(scenario=scenario, **kwargs) for scenario in SCENARIOS],
    }


def _write_csv(path: str, results: list[dict]) -> None:
    output = Path(path)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=output.parent,
                            prefix=".v2-sim-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=list(results[0]["orders"][0]))
        writer.writeheader()
        for result in results:
            writer.writerows(result["orders"])
    temporary.replace(output)


def _self_check() -> None:
    result = run_batch(scenario=SCENARIOS[0], seed=7, n_units=120, n_candidates=2)
    rows = result["orders"]
    assert len(rows) == 120
    assert result["draw_fingerprint"]
    assert any(row["admitted"] for row in rows), "自检批次应包含准入单元"
    assert any(not row["admitted"] for row in rows), "自检批次应包含被拒单元"
    for row in rows:
        assert row["admitted"] is (row["chosen"] is not None)
        assert row["rejection_reason"] in {None, "b_risk", "c_saving", "mixed"}
        assert abs(row["c_speedup_actual"] - (row["c_base_arrival"] - row["c_treat_arrival"])) < 1e-9
        n_cand = result["n_candidates"]
        if row["admitted"]:
            chosen = row["chosen"]
            assert row[f"c{chosen}_eligible"]
            assert row[f"c{chosen}_pred_b_risk"] <= result["alpha"] + 1e-9
            assert row[f"c{chosen}_pred_c_saving"] >= result["delta"] - 1e-9
            eligibles = [i for i in range(n_cand) if row[f"c{i}_eligible"]]
            assert chosen == min(eligibles, key=lambda i: (row[f"c{i}_pred_incr"], i))
            assert row["b_risk_treat_chosen"] in {0.0, 1.0}
        else:
            eligibles = [i for i in range(n_cand) if row[f"c{i}_eligible"]]
            assert not eligibles
            assert row["c_speedup_actual"] == 0.0
            assert abs(row["c_treat_arrival"] - row["c_base_arrival"]) < 1e-9
    for name, value in result["summary"].items():
        if ("risk" in name or "rate" in name) and "rejection" not in name:
            assert 0.0 <= value <= 1.0 + 1e-9, f"summary.{name} 越界: {value}"
    print("self-check: ok (V2 spatial (A,B,C) unit; paired baseline/treatment)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--units", type=int, default=240)
    parser.add_argument("--candidates", type=int, default=2)
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--delta", type=float, default=1.0)
    parser.add_argument("--alpha", type=float, default=0.10)
    parser.add_argument("--csv", metavar="PATH")
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    output = simulate_all(n_units=args.units, n_candidates=args.candidates, seed=args.seed,
                          delta=args.delta, alpha=args.alpha)
    if args.csv:
        _write_csv(args.csv, output["results"])
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
