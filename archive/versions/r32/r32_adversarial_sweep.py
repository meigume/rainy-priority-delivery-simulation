"""R32 对抗扫描：WTP 需求下的费率景观与联合设计（P9 第一阶段检验）。

主结论（[O]）：wtp 模式恢复收入端响应（n_applied(fee) = #{w ≥ fee} 真分布），
费率景观由幂律退化的"平收入"变为 Laffer 形态。对抗检验（全部 [O]；
fee/μ/模式 [S]）：
1. gate off 对比（大世界，wtp，medium_peak + high_peak）：门槛在 WTP 世界
   的价值（收入活了之后门槛还拦什么）；
2. WTP 尺度敏感性（μ ∈ {0.5×, 2×} 校准值 × fee {5,10,20}）：定价最优是否
   随分布尺度移动——指数 WTP 的理论预言 revenue-max fee ≈ μ；
3. 3-seed 稳定性（小世界，fee {5,10,20}）：利润排序是否跨 seed；
   注意继承协议塌缩：wtp 标签跨 seed 相同，3-seed 只反映到达过程/节点/
   雨水实现的差异（如实说明）；
4. B 替代检查（读行级）：wtp 下 n_b(fee) = 总到达 − n_applied(fee) 随 fee
   上升（高费率引来重负荷的机制在 WTP 世界是否保持）。

标准库 only；输出 JSON。
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _common():
    """小世界配置（== R29-R31 对抗惯例）。"""
    return dict(n_riders=8, m=30, detour_cap=1e18, eta_mode="dynamic",
                prep_max=0.0, demand_rain=0.0, supply_rain=0.0,
                nc_max=1, elasticity=1.0,
                wait_timeout=6.0, patience=4.0, topo="radial",
                peak_a=2.0, peak_sigma=30.0, supply_a=2.0, supply_sigma=30.0,
                supply_lag=0.0, temp_a=0.5, temp_window=30.0,
                split_rate=0.5, opp_cost=0.4, stop_eps=0.0,
                predictor_enabled=True, pred_min_load=1.0, load_lookahead=6.0,
                weight_mode="time", threshold_mode="fixed",
                demand_mode="wtp", b_comp_mode="dynamic")


def _run_big(r32, scenario, seed, *, fee=5.0, gate=True, mu_scale=1.0):
    return r32.run_scenario(scenario=scenario, seed=seed, priority_fee=fee,
                            margin_gate=gate, b_comp_mode="dynamic",
                            demand_mode="wtp",
                            wtp_mu=(None if mu_scale == 1.0
                                    else r32.WTP_MU_DEFAULT * mu_scale))


def scan_gate_off(r32) -> list[dict]:
    """gate on/off 对比（大世界，wtp，dynamic 会计）。"""
    rows = []
    for fee in (5.0, 10.0, 20.0):
        row = {"fee": fee}
        for sc_idx, sc_name in ((3, "medium_peak"), (5, "high_peak")):
            off = _run_big(r32, r32.SCENARIOS[sc_idx], 20260909, fee=fee, gate=False)
            on = _run_big(r32, r32.SCENARIOS[sc_idx], 20260909, fee=fee, gate=True)
            so, sn = off["summary"], on["summary"]
            row[sc_name] = {
                "profit_off": so["platform_profit"],
                "profit_on": sn["platform_profit"],
                "n_inserted_off": so["treatment"]["n_inserted"],
                "n_inserted_on": sn["treatment"]["n_inserted"],
                "income_on": fee * sn["treatment"]["n_inserted"],
                "n_applied_on": sn["n_applied"],
            }
        rows.append(row)
    return rows


def scan_wtp_mu(r32) -> list[dict]:
    """WTP 尺度敏感性：μ ∈ {0.5×, 1×, 2×}（大世界，gate on，dynamic）。"""
    rows = []
    for scale in (0.5, 1.0, 2.0):
        row = {"mu_scale": scale,
               "mu": (None if scale == 1.0 else r32.WTP_MU_DEFAULT * scale)}
        for sc_idx, sc_name in ((3, "medium_peak"), (5, "high_peak")):
            cells = {}
            for fee in (5.0, 10.0, 20.0):
                r = _run_big(r32, r32.SCENARIOS[sc_idx], 20260909,
                             fee=fee, mu_scale=scale)
                s = r["summary"]
                cells[str(int(fee))] = {
                    "profit": s["platform_profit"],
                    "n_applied": s["n_applied"],
                    "n_inserted": s["treatment"]["n_inserted"],
                    "income": fee * s["treatment"]["n_inserted"],
                }
            row[sc_name] = cells
        rows.append(row)
    return rows


def scan_seeds(r32) -> dict:
    """3-seed × fee {5,10,20}（小世界，gate on，dynamic）。

    继承协议塌缩：wtp 标签跨 seed 相同（组合种子不变量），3-seed 差异
    只来自到达过程/节点/雨水实现——如实记录。
    """
    out = {}
    common = _common()
    for sc_idx, sc_name in ((3, "medium_peak"), (5, "high_peak")):
        per_fee = {}
        for fee in (5.0, 10.0, 20.0):
            profits = []
            for seed in (20260909, 20260910, 20260911):
                r = r32.run_scenario(scenario=r32.SCENARIOS[sc_idx], seed=seed,
                                     priority_fee=fee, margin_gate=True,
                                     **common)
                profits.append(r["summary"]["platform_profit"])
            per_fee[str(int(fee))] = profits
        out[sc_name] = per_fee
    return out


def b_substitution() -> dict:
    """B 替代检查（读 wtp fee 扫描主结果行级/汇总）。"""
    out = {}
    for fee in (5, 10, 20, 40):
        d = json.loads(Path(f"r32_results_wtp_fee{fee}.json").read_text(encoding="utf-8"))
        per = {}
        for r in d["results"]:
            s = r["summary"]
            per[r["scenario"]] = {
                "n_applied": s["n_applied"],
                "n_b": s["treatment"]["n_b"],
                "n_c": s["treatment"]["n_c"],
                "late_b": sum(1 for o in r["orders"]
                              if o["kind"] == "B" and o["delivered_at"] < 1e12
                              and o["delivered_at"] > o["eta"] + s["slack"]),
            }
        out[str(fee)] = per
    return out


def _self_check(r32=None) -> None:
    if r32 is None:
        r32 = _load("r32_wtp_demand", "r32_wtp_demand.py")
    # 理论收入势曲线：fee·exp(−fee/μ) 在 fee=μ 处最大（指数 WTP 的闭式性质）
    import math as _m
    mu = r32.WTP_MU_DEFAULT
    fees = [1.0, mu, 5.0, 10.0, 20.0]
    pot = [f * _m.exp(-f / mu) for f in fees]
    assert pot[1] >= max(pot) - 1e-12, \
        f"收入势峰值应在 fee=μ={mu:.2f}: {list(zip(fees, pot))}"
    # gate-off 记账一致性：一个 cell 的 profit == fee×插单 − 3×km − 补偿重算
    r = _run_big(r32, r32.SCENARIOS[5], 20260909, fee=10.0, gate=False)
    s = r["summary"]
    rows = r["orders"]
    comp = 10.0 * sum(max(0.0, o["delivered_at"] - o["eta"] - 10.0) / 10.0
                      for o in rows if o["kind"] == "B" and o["delivered_at"] < 1e12
                      and o["delivered_at"] > o["eta"] + 10.0)
    expect = 10.0 * s["treatment"]["n_inserted"] - 3.0 * sum(
        o["insert_detour_km"] for o in rows
        if o["kind"] == "C" and o["inserted"] and o["insert_detour_km"]) - comp
    assert abs(s["platform_profit"] - expect) < 1e-6, \
        f"gate off 记账不一致: {s['platform_profit']} vs {expect}"
    print(f"self-check: ok（收入势峰在 fee=μ；gate-off 记账重算一致 "
          f"profit={s['platform_profit']:.2f}）")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true")
    parser.add_argument("--json", metavar="PATH",
                        default="r32_adversarial_results.json")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    r32 = _load("r32_wtp_demand", "r32_wtp_demand.py")
    out = {
        "model_spec_id": "r32-wtp-demand-1.0 (adversarial)",
        "gate_off_scan": scan_gate_off(r32),
        "wtp_mu_scan": scan_wtp_mu(r32),
        "seed_stability": scan_seeds(r32),
        "b_substitution": b_substitution(),
    }
    Path(args.json).write_text(json.dumps(out, ensure_ascii=False, indent=2),
                               encoding="utf-8")
    print(f"adversarial results written to {args.json}")
    print("\n== gate on/off 对比（大世界，wtp，dynamic）==")
    for row in out["gate_off_scan"]:
        for sc in ("medium_peak", "high_peak"):
            d = row[sc]
            print(f"  fee={row['fee']:>4} {sc:12s}: 利润 {d['profit_off']:+8.2f} → "
                  f"{d['profit_on']:+8.2f} 插单 {d['n_inserted_off']}→{d['n_inserted_on']}"
                  f"（申请{d['n_applied_on']}）")
    print("\n== WTP 尺度敏感性（μ 缩放 × fee；大世界，gate on）==")
    for row in out["wtp_mu_scan"]:
        mu = row["mu"] if row["mu"] is not None else "校准值"
        for sc in ("medium_peak", "high_peak"):
            cells = " | ".join(
                f"fee{f}: 利润{d['profit']:+8.2f} 申请{d['n_applied']}"
                for f, d in row[sc].items())
            print(f"  μ={mu if isinstance(mu, str) else round(mu, 2)} {sc:12s}: {cells}")
    print("\n== 3-seed（小世界；wtp 标签跨 seed 相同=塌缩继承）==")
    for sc, per_fee in out["seed_stability"].items():
        for fee, ps in per_fee.items():
            print(f"  {sc:12s} fee{fee}: {[round(x, 2) for x in ps]}")
    print("\n== B 替代检查（wtp 主结果；n_b 随 fee 上升 = 高费率引来重负荷）==")
    for fee, per in out["b_substitution"].items():
        for sc in ("medium_peak", "high_peak"):
            d = per[sc]
            print(f"  fee{fee:>3} {sc:12s}: 申请{d['n_applied']} B={d['n_b']} "
                  f"迟到B={d['late_b']}")


if __name__ == "__main__":
    main()
