"""R30 对抗扫描：挑战"盈亏门槛改善利润"结论的边界。

主结论（[O]）：margin_gate 拦掉边际亏损的插单（合计利润 fixed -69.03 →
-37.43，dynamic -56.18 → -33.81），medium_peak 插单全拦（利润归零），
high_peak 拦长绕行保短绕行；并发现**救援型插单**（comp_marg<0：插入把
预计迟到 B 拉回承诺内，边际补偿为负）。

对抗检验（全部 [O]；fee/B_COMP/口径 [S]）：
1. 费率扫描（fee ∈ {5,10,20,40}，门槛开/关，dynamic 会计，大世界，
   medium_peak + high_peak）：门槛的利润改善是否随费率保持；高费率下
   门槛世界能否盈利（P14 强版本）；弹性下申请数随 fee 萎缩的代价；
2. 补偿基准扫描（B_COMP ∈ {0,5,10,20}，门槛开，dynamic）：门槛是否随
   B_COMP 收紧（插单率单调不增）；B_COMP=0 时门槛退化为 fee vs 绕行；
3. 3-seed 稳定性（全 6 情景，门槛开/关，dynamic）：门槛改善是否跨 seed；
4. 救援型插单记账（大世界主结果行级）：comp_marg<0 的被接受插单份额
   （fixed vs dynamic 口径）+ 迟到 B 的基线归因（门槛拦不掉基线迟到）。

标准库 only；输出 JSON。
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import statistics
import sys
from pathlib import Path


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _common():
    """小世界配置（== R29 对抗惯例）。"""
    return dict(n_riders=8, m=30, detour_cap=1e18, eta_mode="dynamic",
                prep_max=0.0, demand_rain=0.0, supply_rain=0.0,
                nc_max=1, priority_fee=5.0, elasticity=1.0,
                wait_timeout=6.0, patience=4.0, topo="radial",
                peak_a=2.0, peak_sigma=30.0, supply_a=2.0, supply_sigma=30.0,
                supply_lag=0.0, temp_a=0.5, temp_window=30.0,
                split_rate=0.5, opp_cost=0.4, stop_eps=0.0,
                predictor_enabled=True, pred_min_load=1.0, load_lookahead=6.0,
                weight_mode="time", threshold_mode="fixed")


def _run(r30, scenario, seed, *, fee=5.0, gate=True, mode="dynamic",
         common=None):
    """大世界跑单情景（参数 = 主结果默认，仅覆盖 fee/门槛/口径）。"""
    return r30.run_scenario(scenario=scenario, seed=seed, priority_fee=fee,
                            margin_gate=gate, b_comp_mode=mode,
                            **(common or {}))


def scan_fee(r30) -> list[dict]:
    """费率扫描：fee × 门槛开/关（大世界默认参数，dynamic 会计）。

    run_scenario 的默认参数即主结果配置（大世界），这里只覆盖
    priority_fee / margin_gate / b_comp_mode。
    """
    rows = []
    for fee in (5.0, 10.0, 20.0, 40.0):
        row = {"fee": fee}
        for sc_idx, sc_name in ((3, "medium_peak"), (5, "high_peak")):
            off = _run(r30, r30.SCENARIOS[sc_idx], 20260909,
                       fee=fee, gate=False)
            on = _run(r30, r30.SCENARIOS[sc_idx], 20260909,
                      fee=fee, gate=True)
            so, sn = off["summary"], on["summary"]
            row[sc_name] = {
                "profit_gate_off": so["platform_profit"],
                "profit_gate_on": sn["platform_profit"],
                "delta": sn["platform_profit"] - so["platform_profit"],
                "n_inserted_off": so["treatment"]["n_inserted"],
                "n_inserted_on": sn["treatment"]["n_inserted"],
                "n_margin_refused": sn["treatment"]["n_margin_refused"],
                "n_applied_on": sn["n_applied"],
                "insert_margin_mean": sn["treatment"]["insert_margin_mean"],
            }
        rows.append(row)
    return rows


def scan_comp_base(r30) -> list[dict]:
    """B_COMP 基准扫描（门槛开，dynamic 口径；大世界 medium_peak + high_peak）。

    小世界插单本就稀少（无可拦对象，扫描空转），故用大世界。
    B_COMP 同时进入门槛（_marginal_comp）与会计（_b_comp_cost），均为
    模块全局读取，monkeypatch r30.B_COMP 生效。
    """
    rows = []
    for b_comp in (0.0, 5.0, 10.0, 20.0):
        r30.B_COMP = b_comp
        row = {"b_comp": b_comp}
        for sc_idx, sc_name in ((3, "medium_peak"), (5, "high_peak")):
            on = _run(r30, r30.SCENARIOS[sc_idx], 20260909,
                      gate=True, mode="dynamic")
            st = on["summary"]["treatment"]
            row[sc_name] = {
                "n_inserted": st["n_inserted"],
                "n_margin_refused": st["n_margin_refused"],
                "profit": on["summary"]["platform_profit"],
                "insert_margin_mean": st["insert_margin_mean"],
            }
        rows.append(row)
    r30.B_COMP = 10.0  # 还原
    return rows


def scan_seeds(r30) -> dict:
    """3-seed × 6 情景：门槛开/关利润差（dynamic 会计，小世界）。"""
    out = {}
    common = _common()
    for sc in r30.SCENARIOS:
        deltas, profits_on = [], []
        for seed in (20260909, 20260910, 20260911):
            off = r30.run_scenario(scenario=sc, seed=seed,
                                   margin_gate=False, b_comp_mode="dynamic",
                                   **common)
            on = r30.run_scenario(scenario=sc, seed=seed,
                                  margin_gate=True, b_comp_mode="dynamic",
                                  **common)
            deltas.append(on["summary"]["platform_profit"]
                          - off["summary"]["platform_profit"])
            profits_on.append(on["summary"]["platform_profit"])
        out[sc.name] = {
            "deltas": deltas,
            "nonnegative_all": all(d >= 0 for d in deltas),
            "profits_gate_on": profits_on,
            "any_profit_on": any(p > 0 for p in profits_on),
        }
    return out


def rescue_accounting(r30) -> dict:
    """救援型插单记账 + 迟到基线归因（读大世界主结果，不重跑）。

    comp_marg 从行级恢复：comp_marg = fee − 3×detour_km − insert_margin。
    comp_marg < 0 = 救援型插单（插入预测把 B 拉回承诺内）。
    """
    out = {}
    for label, path in (("fixed", "r30_results_gate.json"),
                        ("dynamic", "r30_results_gate_dyn.json")):
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        per = {}
        for r in d["results"]:
            s = r["summary"]
            fee = s["priority_fee"]
            ins = [o for o in r["orders"] if o["kind"] == "C" and o["inserted"]]
            rescue = [o for o in ins
                      if fee - 3.0 * o["insert_detour_km"] - o["insert_margin"] < -1e-9]
            late_b = [o for o in r["orders"] if o["kind"] == "B"
                      and o["delivered_at"] < 1e12
                      and o["delivered_at"] > o["eta"] + s["slack"]]
            per[r["scenario"]] = {
                "n_inserted": len(ins),
                "n_rescue": len(rescue),
                "rescue_ids": [o["order_id"] for o in rescue],
                "late_b_treatment": len(late_b),
                "b_risk_baseline": s["baseline"]["b_risk"],
                "b_risk_treatment": s["treatment"]["b_risk"],
            }
        out[label] = per
    return out


def _self_check(r30=None) -> None:
    if r30 is None:
        r30 = _load("r30_margin_gate", "r30_margin_gate.py")
    # B_COMP=0：门槛退化为 fee vs 绕行——被接受插单的边际应恰为 fee−3×km
    # （大世界 high_peak：已知存在 ~1.6km 短绕行插单，保证检查非空）
    r30.B_COMP = 0.0
    on = r30.run_scenario(scenario=r30.SCENARIOS[5], seed=20260909,
                          margin_gate=True, b_comp_mode="dynamic")
    r30.B_COMP = 10.0
    fee = on["summary"]["priority_fee"]
    checked = 0
    for o in on["orders"]:
        if o["kind"] == "C" and o["inserted"]:
            expect = fee - 3.0 * o["insert_detour_km"]
            assert abs(o["insert_margin"] - expect) < 1e-9, \
                f"B_COMP=0 边际应恰为 fee−3×km: {o['insert_margin']} vs {expect}"
            assert o["insert_margin"] >= -1e-9, "门槛放行了负边际插单"
            checked += 1
    assert checked >= 1, "自检配置下应至少有 1 单被接受（检查不应为空）"
    print(f"self-check: ok (B_COMP=0 门槛==fee vs 绕行；验证 {checked} 单被接受边际)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true")
    parser.add_argument("--json", metavar="PATH",
                        default="r30_adversarial_results.json")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    r30 = _load("r30_margin_gate", "r30_margin_gate.py")
    out = {
        "model_spec_id": "r30-margin-gate-1.0 (adversarial)",
        "fee_scan": scan_fee(r30),
        "comp_base_scan": scan_comp_base(r30),
        "seed_stability": scan_seeds(r30),
        "rescue_accounting": rescue_accounting(r30),
    }
    Path(args.json).write_text(json.dumps(out, ensure_ascii=False, indent=2),
                               encoding="utf-8")
    print(f"adversarial results written to {args.json}")
    print("\n== 费率扫描（大世界，dynamic 会计，门槛开 vs 关）==")
    for row in out["fee_scan"]:
        for sc in ("medium_peak", "high_peak"):
            d = row[sc]
            print(f"  fee={row['fee']:>4} {sc:12s}: 利润 {d['profit_gate_off']:+8.2f} → "
                  f"{d['profit_gate_on']:+8.2f} (Δ{d['delta']:+8.2f}) "
                  f"插单 {d['n_inserted_off']}→{d['n_inserted_on']}"
                  f"（拦{d['n_margin_refused']}）申请{d['n_applied_on']}"
                  f" 平均边际{d['insert_margin_mean']:+6.2f}")
    print("\n== B_COMP 基准扫描（门槛开，dynamic；大世界）==")
    for row in out["comp_base_scan"]:
        mp, hp = row["medium_peak"], row["high_peak"]
        print(f"  B_COMP={row['b_comp']:>4}: MP 插{mp['n_inserted']} 拦{mp['n_margin_refused']} "
              f"利润{mp['profit']:+7.2f} | HP 插{hp['n_inserted']} 拦{hp['n_margin_refused']} "
              f"利润{hp['profit']:+7.2f}")
    print("\n== 3-seed × 6 情景（门槛开 vs 关 利润差；小世界）==")
    for sc, d in out["seed_stability"].items():
        print(f"  {sc:14s} Δ={[round(x, 2) for x in d['deltas']]} "
              f"全非负={d['nonnegative_all']} 门槛世界有盈利={d['any_profit_on']}")
    print("\n== 救援型插单记账 + 迟到归因（大世界主结果）==")
    for mode, per in out["rescue_accounting"].items():
        for sc, d in per.items():
            if d["n_inserted"] or d["late_b_treatment"]:
                print(f"  [{mode}] {sc:12s}: 插{d['n_inserted']} 救援{d['n_rescue']}"
                      f"（{d['rescue_ids']}）迟到B {d['late_b_treatment']}"
                      f"（基线 b_risk={d['b_risk_baseline']:.3f}）")


if __name__ == "__main__":
    main()
