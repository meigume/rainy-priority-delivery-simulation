"""一键验证：跑全部版本的 self-check 与复现审查。

用法：python run_all_checks.py
失败时返回非零退出码（供 CI 使用）。
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

PY = sys.executable
ROOT = Path(__file__).parent

SELF_CHECKS = [
    "priority_simulation.py",
    "v2_spatial_simulation.py",
    "r0_geometry_unit.py",
    "r1_stochastic_unit.py",
    "r2_selection_unit.py",
    "r3_mc_prediction_unit.py",
    "r4_system_simulation.py",
    "r6_rider_burden.py",
    "r7_compensation_institutions.py",
    "r8_dynamic_eta.py",
    "r9_prep_time.py",
    "r10_rain_elasticity.py",
    "r11_batching.py",
    "r12_pricing.py",
    "r13_road_network.py",
    "r13b_network_criticality.py",
    "r14_insertion_window.py",
    "r15_event_reeval.py",
    "r16_pool_eligibility.py",
    "r17_customer_patience.py",
    "r18_street_network.py",
    "r19_daily_demand.py",
    "r20_supply_rhythm.py",
    "r21_surge_capacity.py",
    "r22_rider_income.py",
    "r23_matching_timing.py",
    "r18b_ext.py",
    "r24_forward_waiting.py",
    "r25_load_aware.py",
    "r26_future_load.py",
    "r27_time_weighted.py",
    "r28_threshold_opt.py",
    "r29_dynamic_comp.py",
    "r30_margin_gate.py",
    "r31_gate_markup.py",
    "r32_wtp_demand.py",
    "versions/r33/r33_benchmark.py",
]

REVIEWS = [
    ["reproduction_review.py", "priority_simulation.py"],
    ["v2_reproduction_review.py", "v2_spatial_simulation.py"],
    ["r0_reproduction_review.py", "r0_geometry_unit.py"],
    ["r1_reproduction_review.py", "r1_stochastic_unit.py"],
    ["r2_reproduction_review.py", "r2_selection_unit.py"],
    ["r3_reproduction_review.py", "r3_mc_prediction_unit.py"],
    ["r4_reproduction_review.py", "r4_system_simulation.py"],
    ["r6_reproduction_review.py", "r6_rider_burden.py"],
    ["r7_reproduction_review.py", "r7_compensation_institutions.py"],
    ["r8_reproduction_review.py", "r8_dynamic_eta.py"],
    ["r9_reproduction_review.py", "r9_prep_time.py"],
    ["r10_reproduction_review.py", "r10_rain_elasticity.py"],
    ["r11_reproduction_review.py", "r11_batching.py"],
    ["r12_reproduction_review.py", "r12_pricing.py"],
    ["r13_reproduction_review.py", "r13_road_network.py"],
    ["r13b_reproduction_review.py"],
    ["r14_reproduction_review.py", "r14_insertion_window.py"],
    ["r15_reproduction_review.py", "r15_event_reeval.py"],
    ["r16_reproduction_review.py", "r16_pool_eligibility.py"],
    ["r17_reproduction_review.py", "r17_customer_patience.py"],
    ["r18_reproduction_review.py", "r18_street_network.py"],
    ["r19_reproduction_review.py", "r19_daily_demand.py"],
    ["r20_reproduction_review.py", "r20_supply_rhythm.py"],
    ["r21_reproduction_review.py", "r21_surge_capacity.py"],
    ["r22_reproduction_review.py", "r22_rider_income.py"],
    ["r23_reproduction_review.py", "r23_matching_timing.py"],
    ["r18b_ext_reproduction_review.py"],
    ["r24_reproduction_review.py"],
    ["r25_reproduction_review.py"],
    ["r26_reproduction_review.py"],
    ["r27_reproduction_review.py"],
    ["r28_reproduction_review.py"],
    ["r29_reproduction_review.py"],
    ["r30_reproduction_review.py"],
    ["r31_reproduction_review.py"],
    ["r32_reproduction_review.py"],
    ["versions/r33/test_r33_accounting.py"],
    ["versions/r33/test_r33_engine.py"],
    ["versions/r33/r33_reproduction_review.py"],
    ["versions/r34/test_r34_insertion.py"],
    ["versions/r34/test_r34_dynamic.py"],
    ["versions/r34/test_r34_formal.py"],
    ["versions/r34/test_r34_analyze.py"],
]


def run(cmd: list[str]) -> int:
    proc = subprocess.run([PY, *cmd], cwd=ROOT, capture_output=True, text=True)
    tail = "\n".join(proc.stdout.strip().splitlines()[-1:])
    print(f"[{'OK ' if proc.returncode == 0 else 'FAIL'}] {' '.join(cmd)}  |  {tail}")
    if proc.returncode != 0:
        print(proc.stderr[-2000:])
    return proc.returncode


def _restore_working_copies() -> None:
    """CI 冷启动时根目录缺少版本工作副本（.gitignore 不追踪 [rv][0-9]*.py，
    R28 起新版本只提交 versions/ 归档）——从 versions/<ver>/ 还原缺失的
    代码与数据文件到根目录。只补缺失、绝不覆盖：根目录是开发工作区，
    本地在改的工作副本不被归档副本冲掉。"""
    for ver_dir in sorted(ROOT.glob("versions/*/")):
        if ver_dir.name in ("r33", "r34"):
            # R33/R34 直接从版本目录运行，避免在根目录制造重复测试与大体积结果副本。
            continue
        for src in sorted(ver_dir.iterdir()):
            if src.suffix not in (".py", ".json", ".csv"):
                continue
            dst = ROOT / src.name
            if not dst.exists():
                shutil.copyfile(src, dst)


def main() -> int:
    failed = 0
    _restore_working_copies()
    print("== self-checks ==")
    for script in SELF_CHECKS:
        failed += run([script, "--self-check"])
    print("== reproduction reviews ==")
    for review in REVIEWS:
        failed += run(review)
    if failed:
        print(f"\nFAILED: {failed} 项未通过")
        return 1
    print("\nALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
