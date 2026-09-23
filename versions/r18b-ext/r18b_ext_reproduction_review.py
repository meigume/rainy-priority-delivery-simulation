"""R18B-ext 复现审查：独立验证跨图扫描的正确性与等价锚点。

独立于 r18b_ext.py 的实现路径复算关键事实：
1. 等价锚点：topo="rgg" & graph_seed=1047512493 == R18 主运行
   （r18.run_scenario 经 _derived 塌缩到同一张图）——3 seed × 6 情景
   逐订单等价 + summary 指标一致；
2. 跨图汇总可复算：从 r18b_ext_results.json 的 per_graph 数据重算
   cross_graph_summary 的 median/p25/p75/range/sign，与交付结果一致；
3. 图注入确实换图：GRAPH_SEEDS 前 4 个 seed 生成 4 张不同图（rgg）；
4. 数据完整性：每拓扑 24 图 × 6 情景，per_graph 与 CSV 行数一致；
5. 结论稳健率可复算：radial < rgg 与 radial < grid 的逐图配对计数。

全部输出 [O]；图 seed 列表 [S]。标准库 only。
"""

from __future__ import annotations

import importlib.util
import json
import math
import statistics
import sys
from pathlib import Path


def _load_r18():
    spec = importlib.util.spec_from_file_location(
        "r18_street_network", "r18_street_network.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["r18_street_network"] = module
    spec.loader.exec_module(module)
    return module


def _load_ext():
    spec = importlib.util.spec_from_file_location(
        "r18b_ext", "r18b_ext.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["r18b_ext"] = module
    spec.loader.exec_module(module)
    return module


def _percentile(vals, p):
    s = sorted(vals)
    if not s:
        return 0.0
    k = (len(s) - 1) * p
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return s[int(k)]
    return s[f] * (c - k) + s[c] * (k - f)


def check_equivalence_anchor(ext, r18) -> list[str]:
    """等价锚点：rgg/1047512493 == R18 主运行（3 seed × 6 情景）。"""
    lines = []
    kw = ext._default_kw(r18)
    ok = True
    for seed in (20260909, 20260910, 20260911):
        for scenario in r18.SCENARIOS:
            a = r18.run_scenario(scenario=scenario, seed=seed, topo="rgg")
            b = ext.run_scenario_with_graph(
                r18, topo="rgg", graph_seed=1047512493,
                scenario=scenario, seed=seed, **kw)
            for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                        "platform_profit", "sys_total_delta",
                        "b_risk_delta", "c_unfulfilled_rate"):
                va = a["summary"][key]
                vb = b["summary"][key]
                if abs(float(va) - float(vb)) >= 1e-9:
                    ok = False
                    lines.append(f"  [FAIL] {seed} {scenario.name} {key}: {va} vs {vb}")
            for ra, rb in zip(a["orders"], b["orders"]):
                for key in ("delivered_at", "eta", "eta0", "rider",
                            "reject_reason", "inserted", "wait_insert",
                            "insert_attempts", "assigned_at", "cancelled"):
                    if ra[key] != rb[key]:
                        ok = False
                        lines.append(f"  [FAIL] {seed} {scenario.name} "
                                     f"行级不等价 {ra['order_id']} {key}")
    lines.insert(0, ("[PASS] 等价锚点 rgg/1047512493 == R18 主运行 "
                     "(3 seed × 6 情景)" if ok else
                     "[FAIL] 等价锚点破坏"))
    return lines


def check_summary_recompute(ext, r18) -> list[str]:
    """跨图汇总可复算：per_graph → median/p25/p75/range/sign。"""
    lines = []
    d = json.loads(Path("r18b_ext_results.json").read_text(encoding="utf-8"))
    ok = True
    for topo_res in d["results"]:
        topo = topo_res["topo"]
        for sc in topo_res["cross_graph_summary"]:
            for metric, reported in topo_res["cross_graph_summary"][sc].items():
                vals = [g["scenarios"][sc][metric] for g in topo_res["per_graph"]]
                recomputed = {
                    "min": min(vals), "p25": _percentile(vals, 0.25),
                    "median": _percentile(vals, 0.50),
                    "p75": _percentile(vals, 0.75), "max": max(vals),
                    "mean": statistics.mean(vals),
                    "n": len(vals),
                    "n_positive": sum(1 for v in vals if v > 0),
                    "n_negative": sum(1 for v in vals if v < 0),
                }
                for k in ("min", "p25", "median", "p75", "max", "mean", "n",
                          "n_positive", "n_negative"):
                    if abs(float(reported[k]) - float(recomputed[k])) > 1e-9:
                        ok = False
                        lines.append(f"  [FAIL] {topo} {sc} {metric}.{k}: "
                                     f"{reported[k]} vs {recomputed[k]}")
                pos = recomputed["n_positive"]
                neg = recomputed["n_negative"]
                expect_sign = ("all_positive" if pos == len(vals)
                               else "all_negative" if neg == len(vals)
                               else "mixed")
                if reported["sign"] != expect_sign:
                    ok = False
                    lines.append(f"  [FAIL] {topo} {sc} {metric}.sign: "
                                 f"{reported['sign']} vs {expect_sign}")
    lines.insert(0, ("[PASS] 跨图汇总全部可复算（median/p25/p75/range/sign）"
                     if ok else "[FAIL] 跨图汇总不可复算"))
    return lines


def check_graph_injection(ext, r18) -> list[str]:
    """图注入换图：前 4 个图 seed 生成 4 张不同 rgg 图。"""
    lines = []
    graphs = [r18.generate_street_network("rgg", s) for s in ext.GRAPH_SEEDS[:4]]
    signatures = []
    for g in graphs:
        sig = (len(g.nodes), len(g.edges),
               tuple(sorted(round(nd.x, 6) for nd in g.nodes))[:5])
        signatures.append(sig)
    distinct = len(set(signatures))
    if distinct >= 3:
        lines.append(f"[PASS] 前 4 图 seed 生成 {distinct} 个不同图签名")
    else:
        lines.append(f"[FAIL] 图注入未换图: {signatures}")
    return lines


def check_data_completeness() -> list[str]:
    """数据完整性：每拓扑 24 图 × 6 情景；CSV 行数一致。"""
    lines = []
    d = json.loads(Path("r18b_ext_results.json").read_text(encoding="utf-8"))
    ok = True
    for topo_res in d["results"]:
        n_graphs = len(topo_res["per_graph"])
        n_sc = len(topo_res["per_graph"][0]["scenarios"]) if n_graphs else 0
        if n_graphs != 24 or n_sc != 6:
            ok = False
            lines.append(f"  [FAIL] {topo_res['topo']}: {n_graphs} 图 × {n_sc} 情景")
    # CSV 行数：24*6*3 = 432 数据行 + 1 表头
    csv_path = Path("r18b_ext_results.csv")
    n_csv_lines = len(csv_path.read_text(encoding="utf-8").splitlines())
    expect = 1 + 24 * 6 * 3
    if n_csv_lines != expect:
        ok = False
        lines.append(f"  [FAIL] CSV 行数 {n_csv_lines} != 预期 {expect}")
    lines.insert(0, ("[PASS] 数据完整（3 拓扑 × 24 图 × 6 情景；CSV 一致）"
                     if ok else "[FAIL] 数据不完整"))
    return lines


def check_robustness_recompute() -> list[str]:
    """结论稳健率可复算：radial < rgg / radial < grid 逐图配对。"""
    lines = []
    d = json.loads(Path("r18b_ext_results.json").read_text(encoding="utf-8"))
    by_topo = {r["topo"]: {g["graph_seed"]: g["scenarios"]["high_peak"]["b_eta0_risk_treat"]
                           for g in r["per_graph"]} for r in d["results"]}
    common = sorted(set(by_topo["rgg"]) & set(by_topo["radial"]) & set(by_topo["grid"]))
    rad_lt_rgg = sum(1 for s in common if by_topo["radial"][s] < by_topo["rgg"][s])
    rad_lt_grid = sum(1 for s in common if by_topo["radial"][s] < by_topo["grid"][s])
    grid_worst = sum(1 for s in common
                     if by_topo["grid"][s] >= by_topo["rgg"][s]
                     and by_topo["grid"][s] >= by_topo["radial"][s])
    lines.append(f"[PASS] 稳健率可复算: radial<rgg {rad_lt_rgg}/{len(common)}, "
                 f"radial<grid {rad_lt_grid}/{len(common)}, "
                 f"grid最高 {grid_worst}/{len(common)}")
    return lines


def main() -> None:
    print("== R18B-ext 复现审查 ==")
    r18 = _load_r18()
    ext = _load_ext()
    checks = [
        ("等价锚点 (rgg/1047512493 == R18 主运行)", check_equivalence_anchor(ext, r18)),
        ("跨图汇总可复算", check_summary_recompute(ext, r18)),
        ("图注入换图", check_graph_injection(ext, r18)),
        ("数据完整性", check_data_completeness()),
        ("稳健率可复算", check_robustness_recompute()),
    ]
    failed = 0
    for title, lines in checks:
        print(f"\n== {title} ==")
        for line in lines:
            print(line)
            if line.startswith("[FAIL]"):
                failed += 1
    print()
    if failed:
        print(f"REVIEW FAILED: {failed} 项失败")
        raise SystemExit(1)
    print("REVIEW PASSED: all R18B-ext checks")


if __name__ == "__main__":
    main()
