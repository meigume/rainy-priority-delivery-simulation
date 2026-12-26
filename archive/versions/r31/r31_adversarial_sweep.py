"""R31 对抗扫描：挑战"门槛加成改善实现利润"与联合设计交互的边界。

主结论（[O]）：gate_markup（要求预测边际 ≥ μ）在 μ=0 == R30；μ>0 时
插单更少、单均预测盈余更高。对抗检验（全部 [O]；μ/fee/e [S]）：
1. fee×μ 联合网格（大世界，medium_peak + high_peak，dynamic）：加成的
   价值是否随费率变化；联合最优格点是否不同于任何单轴最优（P15 交互）；
2. 噪声鲁棒性（读主结果行级）：实现利润 − Σ预测边际 的缺口随 μ 的变化
   （加成是否减少预测-实现缺口的暴露）；
3. 3-seed 稳定性（小世界，medium_peak + high_peak）：μ 效应方向是否跨
   seed 稳健；
4. 需求弹性退化检验（大世界，gate off）：e ∈ {0.5, 2} × fee {5,20} 对比
   e=1（R30 数据）——e=1 时 C 费收入对 fee 近似不变（单位弹性退化，
   [S] 需求模型限制），e≠1 时定性改变——重新解读 R12/R30 的费率结论。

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
    """小世界配置（== R30/R29 对抗惯例）。"""
    return dict(n_riders=8, m=30, detour_cap=1e18, eta_mode="dynamic",
                prep_max=0.0, demand_rain=0.0, supply_rain=0.0,
                nc_max=1, priority_fee=5.0, elasticity=1.0,
                wait_timeout=6.0, patience=4.0, topo="radial",
                peak_a=2.0, peak_sigma=30.0, supply_a=2.0, supply_sigma=30.0,
                supply_lag=0.0, temp_a=0.5, temp_window=30.0,
                split_rate=0.5, opp_cost=0.4, stop_eps=0.0,
                predictor_enabled=True, pred_min_load=1.0, load_lookahead=6.0,
                weight_mode="time", threshold_mode="fixed")


def _run_big(r30, scenario, seed, *, fee=5.0, mu=0.0, elas=1.0):
    """大世界跑单情景（参数 = 主结果默认，仅覆盖 fee/μ/弹性）。"""
    return r30.run_scenario(scenario=scenario, seed=seed, priority_fee=fee,
                            margin_gate=True, gate_markup=mu,
                            elasticity=elas, b_comp_mode="dynamic")


def scan_fee_mu_grid(r30) -> list[dict]:
    """fee×μ 联合网格（大世界，dynamic 会计）。"""
    rows = []
    for fee in (5.0, 10.0, 20.0):
        row = {"fee": fee}
        for sc_idx, sc_name in ((3, "medium_peak"), (5, "high_peak")):
            cells = {}
            for mu in (0.0, 2.0, 5.0):
                r = _run_big(r30, r30.SCENARIOS[sc_idx], 20260909, fee=fee, mu=mu)
                s = r["summary"]
                cells[str(mu)] = {
                    "profit": s["platform_profit"],
                    "n_inserted": s["treatment"]["n_inserted"],
                    "insert_margin_mean": s["treatment"]["insert_margin_mean"],
                    "n_applied": s["n_applied"],
                }
            row[sc_name] = cells
        rows.append(row)
    return rows


def noise_robustness() -> dict:
    """实现利润 − Σ预测边际 的缺口：μ=0（R30 数据）vs μ>0（R31 数据）。

    gap = platform_profit − Σ_accepted insert_margin
        = Σ预测边际补偿 − 实现总补偿（含基线迟到部分，故只能作描述性
    对比，不能归因单笔插单）。
    """
    files = (("mu0(R30 dyn)", "r30_results_gate_dyn.json"),
             ("mu1 dyn", "r31_results_mu1.json"),
             ("mu2 dyn", "r31_results_mu2.json"),
             ("mu5 dyn", "r31_results_mu5.json"))
    out = {}
    for label, path in files:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        per = {}
        for r in d["results"]:
            rows = r["orders"]
            gap = r["summary"]["platform_profit"] - sum(
                o["insert_margin"] for o in rows
                if o["kind"] == "C" and o["inserted"] and o["insert_margin"] is not None)
            per[r["scenario"]] = {
                "profit": r["summary"]["platform_profit"],
                "n_inserted": r["summary"]["treatment"]["n_inserted"],
                "gap": gap,
            }
        out[label] = per
    return out


def fixed_sparsity() -> dict:
    """fixed 阶梯口径的 margin 稀疏性：μ∈{1,2,5} 与 μ=0 接受集合是否相同。

    fixed 补偿的边际 ∈ {−10, 0, +10}（阶跃）→ margin 取值稀疏，不存在
    (0, μ] 的中间地带 → 加成在 fixed 口径下无咬合（dynamic 连续才有）。
    读 fixed 口径主结果（r31_results_mu*_fixed.json + R30 gate-on fixed）。
    """
    files = (("mu0(R30 fixed)", "r30_results_gate.json"),
             ("mu1 fixed", "r31_results_mu1_fixed.json"),
             ("mu2 fixed", "r31_results_mu2_fixed.json"),
             ("mu5 fixed", "r31_results_mu5_fixed.json"))
    out = {}
    for label, path in files:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        per = {}
        for r in d["results"]:
            st = r["summary"]["treatment"]
            margins = sorted(round(o["insert_margin"], 2) for o in r["orders"]
                             if o["kind"] == "C" and o["inserted"])
            per[r["scenario"]] = {"n_inserted": st["n_inserted"],
                                  "margins": margins}
        out[label] = per
    return out


def scan_seeds(r31) -> dict:
    """3-seed：μ 效应方向（小世界，medium_peak + high_peak，dynamic）。"""
    out = {}
    common = _common()
    for sc_idx, sc_name in ((3, "medium_peak"), (5, "high_peak")):
        deltas = {}
        for mu in (2.0, 5.0):
            ds = []
            for seed in (20260909, 20260910, 20260911):
                base = r31.run_scenario(scenario=r31.SCENARIOS[sc_idx], seed=seed,
                                        margin_gate=True, gate_markup=0.0,
                                        b_comp_mode="dynamic", **common)
                mk = r31.run_scenario(scenario=r31.SCENARIOS[sc_idx], seed=seed,
                                      margin_gate=True, gate_markup=mu,
                                      b_comp_mode="dynamic", **common)
                ds.append(mk["summary"]["platform_profit"]
                          - base["summary"]["platform_profit"])
            deltas[str(mu)] = ds
        out[sc_name] = deltas
    return out


def scan_elasticity(r30) -> list[dict]:
    """需求弹性退化检验（大世界，gate off，dynamic 会计）。

    e=1（默认）时 n_applied ∝ 1/fee → C 费总收入近似 fee 不变（单位弹性
    退化）；e≠1 时定性改变。e=1 的格点取自 R30 对抗数据。
    """
    rows = []
    for elas in (0.5, 2.0):
        row = {"elasticity": elas}
        for fee in (5.0, 20.0):
            for sc_idx, sc_name in ((3, "medium_peak"), (5, "high_peak")):
                r = r30.run_scenario(scenario=r30.SCENARIOS[sc_idx], seed=20260909,
                                     priority_fee=fee, elasticity=elas,
                                     margin_gate=False, b_comp_mode="dynamic")
                s = r["summary"]
                row[f"{sc_name}_fee{int(fee)}"] = {
                    "profit": s["platform_profit"],
                    "n_applied": s["n_applied"],
                    "income": s["priority_fee"] * s["treatment"]["n_inserted"],
                }
        rows.append(row)
    return rows


def _self_check(r31=None) -> None:
    if r31 is None:
        r31 = _load("r31_gate_markup", "r31_gate_markup.py")
    # 大世界 high_peak：μ=5 的插单数 ≤ μ=0，且被接受边际 ≥ μ
    b = _run_big(r31, r31.SCENARIOS[5], 20260909, mu=0.0)
    m = _run_big(r31, r31.SCENARIOS[5], 20260909, mu=5.0)
    nb = b["summary"]["treatment"]["n_inserted"]
    nm = m["summary"]["treatment"]["n_inserted"]
    assert nm <= nb, f"μ=5 插单数 ({nm}) 不应超过 μ=0 ({nb})"
    for o in m["orders"]:
        if o["kind"] == "C" and o["inserted"]:
            assert o["insert_margin"] >= 5.0 - 1e-9, \
                f"μ=5 放行了边际 < 5 的插单: {o['insert_margin']}"
    print(f"self-check: ok (μ=0→5 插单 {nb}→{nm}；被接受边际全部 ≥ μ)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true")
    parser.add_argument("--json", metavar="PATH",
                        default="r31_adversarial_results.json")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    r31 = _load("r31_gate_markup", "r31_gate_markup.py")
    out = {
        "model_spec_id": "r31-gate-markup-1.0 (adversarial)",
        "fee_mu_grid": scan_fee_mu_grid(r31),
        "noise_robustness": noise_robustness(),
        "fixed_sparsity": fixed_sparsity(),
        "seed_stability": scan_seeds(r31),
        "elasticity_scan": scan_elasticity(r31),
    }
    Path(args.json).write_text(json.dumps(out, ensure_ascii=False, indent=2),
                               encoding="utf-8")
    print(f"adversarial results written to {args.json}")
    print("\n== fee×μ 联合网格（大世界，dynamic 会计）==")
    for row in out["fee_mu_grid"]:
        for sc in ("medium_peak", "high_peak"):
            cells = " | ".join(
                f"μ={mu}: 利润{d['profit']:+8.2f} 插{d['n_inserted']}"
                f" 单均边际{d['insert_margin_mean']:+6.2f}"
                for mu, d in row[sc].items())
            print(f"  fee={row['fee']:>4} {sc:12s}: {cells}")
    print("\n== 噪声鲁棒性（实现利润 − Σ预测边际）==")
    for label, per in out["noise_robustness"].items():
        cells = {sc: d for sc, d in per.items()
                 if d["n_inserted"] or abs(d["profit"]) > 0.01}
        line = " | ".join(f"{sc}: 利润{d['profit']:+8.2f} 缺口{d['gap']:+8.2f}"
                          for sc, d in cells.items())
        print(f"  {label:9s}: {line}")
    print("\n== fixed 阶梯稀疏性（margin 取值稀疏 → 加成无咬合）==")
    sp = out["fixed_sparsity"]
    base = sp["mu0(R30 fixed)"]
    for label in ("mu1 fixed", "mu2 fixed", "mu5 fixed"):
        same = all(sp[label][sc]["n_inserted"] == base[sc]["n_inserted"]
                   for sc in base)
        print(f"  {label}: 接受集合与 μ=0 相同 = {same}")
    print("\n== 3-seed：μ 效应方向（小世界，μ 加成相对 μ=0 的利润差）==")
    for sc, deltas in out["seed_stability"].items():
        for mu, ds in deltas.items():
            print(f"  {sc:12s} μ={mu}: Δ={[round(x, 2) for x in ds]}")
    print("\n== 需求弹性退化检验（gate off；C 收入 = fee×插入数）==")
    for row in out["elasticity_scan"]:
        e = row["elasticity"]
        for sc in ("medium_peak", "high_peak"):
            c5 = row[f"{sc}_fee5"]
            c20 = row[f"{sc}_fee20"]
            print(f"  e={e} {sc:12s}: fee5 申请{c5['n_applied']} 收入{c5['income']:.0f} "
                  f"| fee20 申请{c20['n_applied']} 收入{c20['income']:.0f}")


if __name__ == "__main__":
    main()
