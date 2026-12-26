"""R0 几何单元：确定性路况下的 (A,B,C) 插单几何边界。

研究蓝图第一级（见 docs/r0-editorial-decision.md 与 PUBLICATIONS.md）：

- 单 A、单 B、单 C：没有平台选择（候选恒为 1），没有订单流。
- 路况确定性：路段时间 = 距离/V0 * 期望雨天乘数 E_mult(severity)，
  没有随机扰动（u 固定为期望 0.5）。因此预测 = 实际：
  “未兑现率=0”是确定性结构，不是机制胜利——R1 引入随机后才会出现
  预测与实际的裂缝。
- 准入：B 风险 <= alpha（确定性下退化为 T_B_treat <= ETA + SLACK）
  且 C 节省 >= delta；拒绝原因区分 b_risk / c_saving / both。
- 核心输出：几何边界量——绕行超额里程 detour_excess_km、
  承诺余量使用量 slack_used、C 提速 speedup、备餐等待 waiting_min
  的联合分布；这是 R1 之后一切 B 风险变化的确定性基线。
- 与 V2 的关系：V2 是“随机路况 + 2 候选 A + 平台选择”的合体；
  R0 是去掉后两者的退化版，单独把几何机制钉死。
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


V0 = 0.4        # [S] 合成基础速度 km/min（24 km/h），与 V2 一致
DISC_R = 5.5    # [S] 非 A 骑手围绕 C 商家的抽样半径 km，与 V2 一致
TAIL_A = 0.55   # [S] 雨天乘数结构系数（仅用于期望乘数，R0 无随机）
TAIL_B = 0.45   # [S] 雨天乘数结构系数
SLACK = 10.0    # [S] B 保护窗口（分钟），R0 中为扫描参数，默认与 V2 一致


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
class Server:
    """非 A 骑手：当前位置与最早空闲时刻（R0 中无随机路段乘数）。"""
    pos: Point
    free_at: float


@dataclass(frozen=True)
class Unit:
    """一个确定性 (A,B,C) 几何单元的全部抽取（无随机路段乘数）。"""
    unit_id: int
    cm: Point
    cc: Point
    t_ready: float
    a: Point
    b: Point
    servers: tuple[Server, ...]


def _e_mult(severity: float) -> float:
    """期望雨天乘数（R0 的确定性时间用其期望；R1 将改为随机乘数）。"""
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
    """几何生成与 V2 一致（C 商家为原点）；R0 只保留确定性字段。"""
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
        dx, dy = _polar(rng, rng.uniform(0.3, 1.2))  # [S] A 距 C 商家 0.3–1.2 km
        a = Point(dx, dy)
        dx, dy = _polar(rng, rng.uniform(0.8, 2.5))  # [S] B 顾客在 A 前方 0.8–2.5 km
        b = Point(a.x + dx, a.y + dy)
        servers = []
        for _ in range(n_idle):
            r = DISC_R * math.sqrt(rng.random())
            dx, dy = _polar(rng, r)
            servers.append(Server(Point(dx, dy), 0.0))
        for _ in range(n_busy):
            r = DISC_R * math.sqrt(rng.random())
            dx, dy = _polar(rng, r)
            free_at = rng.uniform(3.0, 8.0) if scenario.peak else rng.uniform(2.0, 6.0)
            servers.append(Server(Point(dx, dy), free_at))
        units.append(Unit(unit_id, cm, cc, t_ready, a, b, tuple(servers)))
    return units


def _fingerprint(units: list[Unit]) -> str:
    payload = []
    for unit in units:
        srv = ",".join(f"{s.pos.x:.6f}:{s.pos.y:.6f}:{s.free_at:.6f}" for s in unit.servers)
        payload.append(
            f"{unit.unit_id}|{unit.cm.x:.6f}|{unit.cm.y:.6f}|{unit.cc.x:.6f}|{unit.cc.y:.6f}|"
            f"{unit.t_ready:.6f}|{unit.a.x:.6f}|{unit.a.y:.6f}|{unit.b.x:.6f}|{unit.b.y:.6f}|{srv}"
        )
    return hashlib.sha256(";".join(payload).encode("utf-8")).hexdigest()


def evaluate(unit: Unit, scenario: Scenario, slack: float, delta: float) -> dict:
    """确定性单元求值：预测 = 实际，输出全部几何边界量。"""
    em = _e_mult(scenario.rain_severity)
    v0 = V0
    km_a_cm = unit.a.dist(unit.cm)
    km_cm_cc = unit.cm.dist(unit.cc)
    km_cc_b = unit.cc.dist(unit.b)
    km_a_b = unit.a.dist(unit.b)
    eta_b = km_a_b / v0 * em
    a_cm = km_a_cm / v0 * em
    cm_cc = km_cm_cc / v0 * em
    cc_b = km_cc_b / v0 * em
    t_b_base = eta_b
    t_b_treat = max(unit.t_ready, a_cm) + cm_cc + cc_b
    # 基准 C：非 A 骑手中最早可完成 C 者（确定性 argmin）
    best_server, c_base = -1, math.inf
    for j, srv in enumerate(unit.servers):
        complete = max(unit.t_ready, srv.free_at + srv.pos.dist(unit.cm) / v0 * em) + cm_cc
        if complete < c_base:
            c_base, best_server = complete, j
    c_treat = max(unit.t_ready, a_cm) + cm_cc
    speedup = c_base - c_treat
    slack_used = (eta_b + slack) - t_b_treat
    b_risk = 1.0 if t_b_treat > eta_b + slack else 0.0
    b_ok = b_risk == 0.0
    c_ok = speedup >= delta - 1e-12
    feasible = b_ok and c_ok
    if feasible:
        reason = None
    elif not b_ok and not c_ok:
        reason = "both"
    elif not b_ok:
        reason = "b_risk"
    else:
        reason = "c_saving"
    return {
        "unit_id": unit.unit_id, "scenario": scenario.name,
        "cm_x": unit.cm.x, "cm_y": unit.cm.y, "cc_x": unit.cc.x, "cc_y": unit.cc.y,
        "a_x": unit.a.x, "a_y": unit.a.y, "b_x": unit.b.x, "b_y": unit.b.y,
        "t_ready": unit.t_ready, "eta_b": eta_b,
        "km_a_cm": km_a_cm, "km_cm_cc": km_cm_cc, "km_cc_b": km_cc_b, "km_a_b": km_a_b,
        "t_b_base": t_b_base, "t_b_treat": t_b_treat,
        "c_base_arrival": c_base, "c_treat_arrival": c_treat,
        "speedup": speedup, "slack_used": slack_used,
        "b_risk": b_risk, "feasible": feasible, "rejection_reason": reason,
        "server_chosen": best_server,
        "detour_excess_km": km_a_cm + km_cm_cc + km_cc_b - km_a_b,
        "waiting_min": max(0.0, unit.t_ready - a_cm),
    } | {f"s{j}_x": srv.pos.x for j, srv in enumerate(unit.servers)} \
      | {f"s{j}_y": srv.pos.y for j, srv in enumerate(unit.servers)} \
      | {f"s{j}_free_at": srv.free_at for j, srv in enumerate(unit.servers)}


def _summarize(rows: list[dict], n_servers: int) -> dict:
    n_units = len(rows)
    feasible = [row for row in rows if row["feasible"]]
    rejected = [row for row in rows if not row["feasible"]]
    reasons = {name: sum(1 for row in rejected if row["rejection_reason"] == name)
               for name in ("b_risk", "c_saving", "both")}
    speedup_all = [row["speedup"] for row in rows]
    speedup_feasible = [row["speedup"] for row in feasible]
    slack_used = [row["slack_used"] for row in rows]
    detour = [row["detour_excess_km"] for row in rows]
    waiting = [row["waiting_min"] for row in rows]
    return {
        "n_units": n_units, "n_feasible": len(feasible),
        "feasible_rate": len(feasible) / n_units if n_units else 0.0,
        "reject_b_risk": reasons["b_risk"], "reject_c_saving": reasons["c_saving"],
        "reject_both": reasons["both"],
        "b_risk_rate": sum(row["b_risk"] for row in rows) / n_units if n_units else 0.0,
        "speedup_mean": sum(speedup_all) / len(speedup_all) if speedup_all else 0.0,
        "speedup_p50": _percentile(speedup_all, 0.50),
        "speedup_p95": _percentile(speedup_all, 0.95),
        "speedup_mean_feasible": sum(speedup_feasible) / len(speedup_feasible) if speedup_feasible else 0.0,
        "slack_used_p50": _percentile(slack_used, 0.50),
        "slack_used_p95": _percentile(slack_used, 0.95),
        "detour_excess_km_mean": sum(detour) / len(detour) if detour else 0.0,
        "detour_excess_km_p95": _percentile(detour, 0.95),
        "waiting_min_mean": sum(waiting) / len(waiting) if waiting else 0.0,
        "n_servers": n_servers,
    }


def run_scenario(*, scenario: Scenario = SCENARIOS[0], seed: int = 20260909,
                 n_units: int = 240, slack: float = SLACK, delta: float = 1.0) -> dict:
    """作者/复现窄接口：一批确定性 (A,B,C) 单元的几何求值。"""
    if slack <= 0 or delta < 0:
        raise ValueError("slack must be positive and delta non-negative")
    units = generate_units(scenario, n_units, seed)
    rows = [evaluate(unit, scenario, slack, delta) for unit in units]
    return {
        "model_spec_id": "r0-geometry-unit-1.0",
        "scenario": scenario.name, "seed": seed, "n_units": n_units,
        "slack": slack, "delta": delta, "n_candidates": 1,
        "draw_fingerprint": _fingerprint(units),
        "orders": rows,
        "summary": _summarize(rows, len(units[0].servers) if units else 0),
    }


def simulate_all(**kwargs: object) -> dict[str, object]:
    return {
        "metadata": {
            "model": "deterministic (A,B,C) geometry unit; prediction = actual",
            "common_random_numbers": True,
            "metrics": {
                "B": "T_B_treat <= ETA + SLACK (deterministic 0/1)",
                "C": "baseline arrival - treatment arrival (same C)",
            },
            "v1/v2": "historical; R0 is the deterministic base layer of the R0-R7 blueprint",
        },
        "results": [run_scenario(scenario=scenario, **kwargs) for scenario in SCENARIOS],
    }


def _write_csv(path: str, results: list[dict]) -> None:
    output = Path(path)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=output.parent,
                            prefix=".r0-sim-", suffix=".tmp", delete=False) as handle:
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
    assert any(row["feasible"] for row in rows), "自检批次应包含可行单元"
    assert any(not row["feasible"] for row in rows), "自检批次应包含被拒单元"
    em = _e_mult(SCENARIOS[0].rain_severity)
    for row in rows:
        # 解析重算：eta、绕行到达、C 基准（argmin）、C 处理、提速、余量、风险
        a_cm = row["km_a_cm"] / V0 * em
        cm_cc = row["km_cm_cc"] / V0 * em
        cc_b = row["km_cc_b"] / V0 * em
        eta = row["km_a_b"] / V0 * em
        assert abs(row["eta_b"] - eta) < 1e-9
        assert abs(row["t_b_treat"] - (max(row["t_ready"], a_cm) + cm_cc + cc_b)) < 1e-9
        assert abs(row["c_treat_arrival"] - (max(row["t_ready"], a_cm) + cm_cc)) < 1e-9
        assert abs(row["slack_used"] - ((eta + result["slack"]) - row["t_b_treat"])) < 1e-9
        assert abs(row["speedup"] - (row["c_base_arrival"] - row["c_treat_arrival"])) < 1e-9
        assert row["b_risk"] in {0.0, 1.0}
        assert row["b_risk"] == (1.0 if row["t_b_treat"] > eta + result["slack"] else 0.0)
        expected_feasible = row["b_risk"] == 0.0 and row["speedup"] >= result["delta"] - 1e-12
        assert row["feasible"] is expected_feasible
        if row["feasible"]:
            assert row["rejection_reason"] is None
            assert row["speedup"] >= result["delta"] - 1e-12  # 确定性结构：可行即兑现
        else:
            assert row["rejection_reason"] in {"b_risk", "c_saving", "both"}
    for name, value in result["summary"].items():
        if "rate" in name:
            assert 0.0 <= value <= 1.0 + 1e-9, f"summary.{name} 越界: {value}"
    print("self-check: ok (R0 deterministic geometry unit; prediction = actual)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--units", type=int, default=240)
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--slack", type=float, default=SLACK)
    parser.add_argument("--delta", type=float, default=1.0)
    parser.add_argument("--csv", metavar="PATH")
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    output = simulate_all(n_units=args.units, seed=args.seed, slack=args.slack, delta=args.delta)
    if args.csv:
        _write_csv(args.csv, output["results"])
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
