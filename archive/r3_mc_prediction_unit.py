"""R3 蒙特卡洛预测单元：决策前多次抽样估计 B 风险与 C 提速。

研究蓝图第四级（见 docs/r3-editorial-decision.md 与 PUBLICATIONS.md）：

- R1/R2 的准入预测用期望旅行时间，预测 B 风险退化为 0/1——网格反复
  显示它在 alpha=1% 大雨情景下乐观（实际 B 破线越过承诺界）。
- R3 只换预测工具：决策前对每个候选做 M 次路段乘数抽样，估计
    P_hat[T_B > ETA + SLACK]（B 风险的概率估计）
    E_hat[C 提速]（C 节省的期望估计）
    E_hat[系统增量配送时间]（选择目标）
- 预测抽样与单元几何解耦：用派生随机流
    pred_rng = Random(sha256(f"{seed}:{unit_id}:r3-pred")[:8])
  按固定顺序抽取，供审查脚本独立重放。
- 实际运行使用与预测**独立**的实际路段乘数（单元生成时抽取，主随机流
  与 R2 完全一致，基准/处理共享，CRN 保持）——预测与实际真正分离。
- 验证：MC 预测能否修好 alpha=1% 大雨的乐观问题；校准（预测风险均值
  vs 实际破线率）；未兑现率；准入率变化（更保守还是更宽松）。
- 平台选择规则与 R2 相同：合格候选（risk_hat<=alpha 且 saving_hat>=delta）
  中选 E_hat[增量] 最小者。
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
M_DEFAULT = 200  # [S] 决策前蒙特卡洛抽样次数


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
    """候选 A：位置、B 顾客、A->B 与 A->CM 的实际路段乘数。"""
    pos_a: Point
    pos_b: Point
    u_ab: float
    u_am: float


@dataclass(frozen=True)
class ServerDraw:
    """非 A 骑手：位置、最早空闲时刻、I->CM 实际乘数。"""
    pos: Point
    free_at: float
    u_icm: float


@dataclass(frozen=True)
class Unit:
    """一个 (A,B,C) 机会的几何与实际乘数（基准/处理共用，CRN）。
    预测乘数不在单元内：由派生随机流按协议生成，审查可重放。"""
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
    """期望乘数（仅用于 B 承诺 ETA）。"""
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


def _pred_rng(seed: int, unit_id: int) -> random.Random:
    """预测抽样随机流：与单元几何/实际乘数解耦，审查可重放。"""
    digest = hashlib.sha256(f"{seed}:{unit_id}:r3-pred".encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "little"))


def generate_units(scenario: Scenario, n_units: int, n_candidates: int, seed: int) -> list[Unit]:
    """主随机流与 R2 完全一致（几何 + 实际乘数），供交叉验证。"""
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
        u_mc = rng.random()                          # CM->CC 实际乘数（两模式共用）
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


def _draw_prediction(unit: Unit, batch_seed: int, m: int, n_candidates: int) -> dict:
    """按固定顺序抽取 M 组预测乘数并返回分组列表。

    抽取顺序：候选 i=0..n-1 各抽 ab、am 两路（每路 m 个），
    然后共享 u_mc（m 个），然后逐服务器 u_icm（m 个）。审查脚本独立重放。
    """
    rng = _pred_rng(batch_seed, unit.unit_id)
    ab = [[rng.random() for _ in range(m)] for _ in range(n_candidates)]
    am = [[rng.random() for _ in range(m)] for _ in range(n_candidates)]
    mc = [rng.random() for _ in range(m)]
    icm = [[rng.random() for _ in range(m)] for _ in range(len(unit.servers))]
    return {"ab": ab, "am": am, "mc": mc, "icm": icm}


def predict_mc(unit: Unit, scenario: Scenario, slack: float, delta: float, alpha: float,
               batch_seed: int, m: int) -> dict:
    """决策前蒙特卡洛预测：返回逐候选 risk_hat/saving_hat/incr_hat/eligible 与选择。"""
    s = scenario.rain_severity
    em = _e_mult(s)
    v0 = V0
    cm_cc_km = unit.cm.dist(unit.cc)
    cm_cc_pred = cm_cc_km / v0 * em
    # 基准 C 服务器：期望 argmin（与 R1/R2 相同的系统决策）
    best_server, c_base_exp = -1, math.inf
    for j, srv in enumerate(unit.servers):
        travel = srv.pos.dist(unit.cm) / v0 * em
        complete = max(unit.t_ready, srv.free_at + travel) + cm_cc_pred
        if complete < c_base_exp:
            c_base_exp, best_server = complete, j

    draws = _draw_prediction(unit, batch_seed, m, len(unit.candidates))
    preds = []
    for i, cand in enumerate(unit.candidates):
        km_a_b = cand.pos_a.dist(cand.pos_b)
        km_a_cm = cand.pos_a.dist(unit.cm)
        km_cc_b = unit.cc.dist(cand.pos_b)
        eta_b = km_a_b / v0 * em
        srv = unit.servers[best_server]
        km_icm = srv.pos.dist(unit.cm)
        risk_sum = saving_sum = incr_sum = 0.0
        for k in range(m):
            a_cm = km_a_cm / v0 * _mult(s, draws["am"][i][k])
            cm_cc = cm_cc_km / v0 * _mult(s, draws["mc"][k])
            cc_b = km_cc_b / v0 * _mult(s, draws["ab"][i][k])
            t_b_treat = max(unit.t_ready, a_cm) + cm_cc + cc_b
            risk_sum += 1.0 if t_b_treat > eta_b + slack else 0.0
            icm = km_icm / v0 * _mult(s, draws["icm"][best_server][k])
            c_base = max(unit.t_ready, srv.free_at + icm) + cm_cc
            c_treat = max(unit.t_ready, a_cm) + cm_cc
            saving_sum += c_base - c_treat
            incr_sum += (t_b_treat + c_treat) - (eta_b + c_base)
        risk_hat = risk_sum / m
        saving_hat = saving_sum / m
        incr_hat = incr_sum / m
        preds.append({
            "i": i, "eta_b": eta_b, "risk_hat": risk_hat, "saving_hat": saving_hat,
            "incr_hat": incr_hat, "km_a_b": km_a_b, "km_a_cm": km_a_cm, "km_cc_b": km_cc_b,
            "eligible": risk_hat <= alpha and saving_hat >= delta - 1e-12,
        })

    eligible = [p for p in preds if p["eligible"]]
    if eligible:
        chosen = min(eligible, key=lambda p: (p["incr_hat"], p["i"]))["i"]
        reason = None
    else:
        chosen = None
        if all(p["risk_hat"] > alpha for p in preds):
            reason = "b_risk"
        elif all(p["saving_hat"] < delta - 1e-12 for p in preds):
            reason = "c_saving"
        else:
            reason = "mixed"
    return {"best_server": best_server, "preds": preds, "chosen": chosen,
            "rejection_reason": reason}


def evaluate(unit: Unit, scenario: Scenario, slack: float, delta: float, alpha: float,
             batch_seed: int, m: int) -> dict:
    """MC 预测决定准入；独立实际乘数决定结果（与 R2 相同的实际协议）。"""
    pred = predict_mc(unit, scenario, slack, delta, alpha, batch_seed, m)
    s = scenario.rain_severity
    v0 = V0
    mult = lambda u: _mult(s, u)  # noqa: E731
    chosen = pred["chosen"]
    best_server = pred["best_server"]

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
        "admitted": chosen is not None, "rejection_reason": pred["rejection_reason"],
        "chosen": chosen, "server_chosen": best_server,
        "c_base_arrival": c_base_act, "c_treat_arrival": c_treat_act,
        "c_speedup_actual": speedup_actual, "unfulfilled": unfulfilled,
        "c_speedup_pred": pred["preds"][chosen]["saving_hat"] if chosen is not None else None,
        "chosen_incr_pred": pred["preds"][chosen]["incr_hat"] if chosen is not None else None,
        "chosen_incr_actual": None,
        "b_base_arrival_chosen": None, "b_treat_arrival_chosen": None,
        "b_risk_base_chosen": None, "b_risk_treat_chosen": None,
    }
    if chosen is not None:
        row["chosen_incr_actual"] = (
            (b_treat[chosen] + c_treat_act) - (b_base[chosen] + c_base_act))
        row["b_base_arrival_chosen"] = b_base[chosen]
        row["b_treat_arrival_chosen"] = b_treat[chosen]
        row["b_risk_base_chosen"] = 1.0 if b_base[chosen] > pred["preds"][chosen]["eta_b"] + slack else 0.0
        row["b_risk_treat_chosen"] = 1.0 if b_treat[chosen] > pred["preds"][chosen]["eta_b"] + slack else 0.0
    for i, p in enumerate(pred["preds"]):
        c = unit.candidates[i]
        row[f"c{i}_a_x"], row[f"c{i}_a_y"] = c.pos_a.x, c.pos_a.y
        row[f"c{i}_b_x"], row[f"c{i}_b_y"] = c.pos_b.x, c.pos_b.y
        row[f"c{i}_u_ab"], row[f"c{i}_u_am"] = c.u_ab, c.u_am
        row[f"c{i}_eta_b"] = p["eta_b"]
        row[f"c{i}_risk_hat"] = p["risk_hat"]
        row[f"c{i}_saving_hat"] = p["saving_hat"]
        row[f"c{i}_incr_hat"] = p["incr_hat"]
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
    risk_hat_adm = [row[f"c{row['chosen']}_risk_hat"] for row in admitted]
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
        "risk_hat_mean_admitted": sum(risk_hat_adm) / len(risk_hat_adm) if risk_hat_adm else 0.0,
        "reject_b_risk": reasons["b_risk"], "reject_c_saving": reasons["c_saving"],
        "reject_mixed": reasons["mixed"],
        "mean_eligible": sum(mean_eligible) / len(mean_eligible) if mean_eligible else 0.0,
        "n_candidates": n_candidates, "n_servers": n_servers,
    }


def run_scenario(*, scenario: Scenario = SCENARIOS[0], seed: int = 20260909,
                 n_units: int = 240, n_candidates: int = 2, slack: float = SLACK,
                 delta: float = 1.0, alpha: float = 0.10, m: int = M_DEFAULT) -> dict:
    """作者/复现窄接口：MC 预测 + 独立实际冲击的单元批。"""
    if slack <= 0 or delta < 0 or not 0 <= alpha <= 1 or not 1 <= n_candidates <= 3 or m < 2:
        raise ValueError("参数越界: slack>0, delta>=0, alpha in [0,1], n_candidates in [1,3], m>=2")
    units = generate_units(scenario, n_units, n_candidates, seed)
    rows = [evaluate(unit, scenario, slack, delta, alpha, seed, m) for unit in units]
    return {
        "model_spec_id": "r3-mc-prediction-unit-1.0",
        "scenario": scenario.name, "seed": seed, "n_units": n_units,
        "n_candidates": n_candidates, "slack": slack, "delta": delta, "alpha": alpha,
        "m": m,
        "draw_fingerprint": _fingerprint(units),
        "orders": rows,
        "summary": _summarize(rows, n_candidates, len(units[0].servers) if units else 0, delta),
    }


def simulate_all(**kwargs: object) -> dict[str, object]:
    return {
        "metadata": {
            "model": "stochastic (A,B,C) unit; MCMC pre-decision prediction, independent actual draws",
            "common_random_numbers": True,
            "metrics": {
                "B": "actual arrival > ETA + SLACK (chosen A's B)",
                "C": "actual speedup = baseline arrival - treatment arrival",
                "prediction": "P_hat[T_B>ETA+SLACK] and E_hat[speedup] from M pre-decision draws",
            },
            "r2": "expected-time prediction; R3 replaces only the prediction tool",
        },
        "results": [run_scenario(scenario=scenario, **kwargs) for scenario in SCENARIOS],
    }


def _write_csv(path: str, results: list[dict]) -> None:
    output = Path(path)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=output.parent,
                            prefix=".r3-sim-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=list(results[0]["orders"][0]))
        writer.writeheader()
        for result in results:
            writer.writerows(result["orders"])
    temporary.replace(output)


def _self_check() -> None:
    result = run_scenario(scenario=SCENARIOS[0], seed=7, n_units=60, n_candidates=2, m=20)
    rows = result["orders"]
    assert len(rows) == 60
    assert result["draw_fingerprint"]
    assert any(row["admitted"] for row in rows), "自检批次应包含准入单元"
    assert any(not row["admitted"] for row in rows), "自检批次应包含被拒单元"
    for row in rows:
        n_cand = result["n_candidates"]
        assert row["admitted"] is (row["chosen"] is not None)
        assert row["rejection_reason"] in {None, "b_risk", "c_saving", "mixed"}
        if row["admitted"]:
            chosen = row["chosen"]
            assert row[f"c{chosen}_eligible"]
            assert row[f"c{chosen}_risk_hat"] <= result["alpha"] + 1e-9
            assert row[f"c{chosen}_saving_hat"] >= result["delta"] - 1e-9
            eligibles = [i for i in range(n_cand) if row[f"c{i}_eligible"]]
            assert chosen == min(eligibles, key=lambda i: (row[f"c{i}_incr_hat"], i))
            assert 0.0 <= row[f"c{chosen}_risk_hat"] <= 1.0
        else:
            assert not any(row[f"c{i}_eligible"] for i in range(n_cand))
            assert row["c_speedup_actual"] == 0.0
        assert abs(row["c_speedup_actual"] - (row["c_base_arrival"] - row["c_treat_arrival"])) < 1e-9
        assert row["unfulfilled"] in {0.0, 1.0}
    for name, value in result["summary"].items():
        if "rate" in name:
            assert 0.0 <= value <= 1.0 + 1e-9, f"summary.{name} 越界: {value}"
    print("self-check: ok (R3 MC-prediction unit; pre-decision draws, independent actuals)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--units", type=int, default=240)
    parser.add_argument("--candidates", type=int, default=2)
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--slack", type=float, default=SLACK)
    parser.add_argument("--delta", type=float, default=1.0)
    parser.add_argument("--alpha", type=float, default=0.10)
    parser.add_argument("--m", type=int, default=M_DEFAULT)
    parser.add_argument("--csv", metavar="PATH")
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    output = simulate_all(n_units=args.units, n_candidates=args.candidates, seed=args.seed,
                          slack=args.slack, delta=args.delta, alpha=args.alpha, m=args.m)
    if args.csv:
        _write_csv(args.csv, output["results"])
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
