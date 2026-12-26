"""雨天优先配送模拟的最小复现与反事实检查。

作者模拟器只需要暴露一个窄接口：

    run_simulation(seed: int, mode: str) -> Mapping

其中 ``mode`` 为 ``baseline`` 或 ``priority``。返回值至少包含：

* ``orders``：订单级 mapping，含 ``id``、``kind``、``actual_arrival``、
  ``promised_eta``；C 还应含 ``admitted``，B 还应能识别；
* ``delta``、``alpha``：可在结果顶层提供，或复制到每个 C；
* ``summary``：可选的汇总；若提供 B 的实际风险或 C 的实际提速，脚本会复算；
* ``draw_fingerprint``：两种模式必须相同，证明使用了共同随机数。

脚本不重写模拟逻辑，只检查作者返回的可审计结果。字段别名只为兼容
轻微命名差异；缺少关键证据时应失败，而不是给出“通过”。
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any


SEEDS = (20260909, 20260910, 20260911)
EPS = 1e-9


def _value(row: Mapping[str, Any], *names: str, required: bool = True) -> Any:
    for name in names:
        if name in row:
            return row[name]
    if required:
        raise AssertionError(f"缺少字段 {names}; 可审计检查不能猜测")
    return None


def _orders(result: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    raw = _value(result, "orders", "order_results")
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
        raise AssertionError("orders 必须是订单级 mapping 序列")
    rows = [row for row in raw if isinstance(row, Mapping)]
    if len(rows) != len(raw):
        raise AssertionError("orders 中存在非 mapping 记录")
    if not rows:
        raise AssertionError("orders 为空，无法检查成对比较")
    return rows


def _index(result: Mapping[str, Any]) -> dict[Any, Mapping[str, Any]]:
    rows = _orders(result)
    out: dict[Any, Mapping[str, Any]] = {}
    for row in rows:
        key = _value(row, "id", "order_id")
        if key in out:
            raise AssertionError(f"订单 id 重复: {key!r}")
        out[key] = row
    return out


def _kind(row: Mapping[str, Any]) -> str:
    return str(_value(row, "kind", "order_type", "type")).upper()


def _finite_number(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise AssertionError(f"{label} 不是数值: {value!r}")
    number = float(value)
    if not math.isfinite(number):
        raise AssertionError(f"{label} 不是有限数: {value!r}")
    return number


def _prob(value: Any, label: str) -> float:
    number = _finite_number(value, label)
    if not -EPS <= number <= 1 + EPS:
        raise AssertionError(f"{label} 越界 [0,1]: {number}")
    return min(1.0, max(0.0, number))


def _bool(value: Any, label: str) -> bool:
    if not isinstance(value, bool):
        raise AssertionError(f"{label} 必须是 bool: {value!r}")
    return value


def _summary(result: Mapping[str, Any]) -> Mapping[str, Any]:
    summary = result.get("summary", result.get("metrics", {}))
    if not isinstance(summary, Mapping):
        raise AssertionError("summary/metrics 必须是 mapping")
    return summary


def _check_bounds(label: str, result: Mapping[str, Any]) -> None:
    """检查订单时间、概率和汇总率，阻止 NaN/负时间/越界率污染结论。"""
    rows = _orders(result)
    for row in rows:
        key = _value(row, "id", "order_id")
        actual = _finite_number(
            _value(row, "actual_arrival", "actual_delivery_time", "delivery_time"),
            f"{label} {key} actual_arrival",
        )
        if actual < -EPS:
            raise AssertionError(f"{label} {key} 实际到达时间为负: {actual}")
        promised = _value(row, "promised_eta", "eta", required=False)
        if promised is not None and _finite_number(promised, f"{label} {key} promised_eta") < -EPS:
            raise AssertionError(f"{label} {key} 承诺时间为负")
        for field in ("late_rate", "on_time_rate", "b_actual_risk", "actual_b_risk"):
            if field in row:
                _prob(row[field], f"{label} {key} {field}")
    for name, value in _summary(result).items():
        if any(token in str(name).lower() for token in ("rate", "prob", "risk")):
            _prob(value, f"{label} summary.{name}")
        elif str(name).lower().startswith("n_") or "count" in str(name).lower():
            number = _finite_number(value, f"{label} summary.{name}")
            if number < -EPS or number != int(number):
                raise AssertionError(f"{label} summary.{name} 必须是非负整数: {value!r}")
        elif any(token in str(name).lower() for token in ("time", "duration", "speedup", "revenue", "income", "cost")):
            _finite_number(value, f"{label} summary.{name}")
    summary = _summary(result)
    if "n_orders" in summary and "n_admitted" in summary and summary["n_admitted"] > summary["n_orders"]:
        raise AssertionError(f"{label} n_admitted 大于 n_orders")


def _check_fingerprints(baseline: Mapping[str, Any], priority: Mapping[str, Any]) -> None:
    base_fp = _value(baseline, "draw_fingerprint", "random_fingerprint")
    priority_fp = _value(priority, "draw_fingerprint", "random_fingerprint")
    if base_fp != priority_fp:
        raise AssertionError(
            "普通/优先未使用共同随机数: "
            f"baseline={base_fp!r}, priority={priority_fp!r}"
        )


def _check_paired_orders(
    baseline: Mapping[str, Any], priority: Mapping[str, Any]
) -> dict[Any, tuple[Mapping[str, Any], Mapping[str, Any]]]:
    base = _index(baseline)
    treatment = _index(priority)
    if set(base) != set(treatment):
        raise AssertionError("普通/优先订单集合不一致，不能做固定 seed 成对比较")
    base_c = {key for key, row in base.items() if _kind(row) == "C"}
    priority_c = {key for key, row in treatment.items() if _kind(row) == "C"}
    if base_c != priority_c:
        raise AssertionError("C 订单在普通/优先结果中不一致，不能计算实际提速")
    return {key: (base[key], treatment[key]) for key in base}


def _check_admission(
    pair: Mapping[Any, tuple[Mapping[str, Any], Mapping[str, Any]]],
    priority_result: Mapping[str, Any],
) -> None:
    """逐个核对 C 的两项准入条件；不接受只报一个综合分数。"""
    c_count = 0
    for key, (base, priority) in pair.items():
        if _kind(priority) != "C":
            continue
        c_count += 1
        admitted = _bool(_value(priority, "admitted", "priority_admitted"), f"C {key} admitted")
        improvement = _finite_number(
            _value(
                priority,
                "predicted_time_saved",
                "predicted_speedup",
                "predicted_improvement",
            ),
            f"C {key} predicted improvement",
        )
        delta_raw = _value(priority, "delta", "min_speedup", required=False)
        if delta_raw is None:
            delta_raw = _value(priority_result, "delta", "min_speedup")
        delta = _finite_number(delta_raw, f"C {key} delta")
        risk = _prob(
            _value(
                priority,
                "predicted_b_risk",
                "predicted_b_late_probability",
                "b_predicted_risk",
            ),
            f"C {key} predicted B risk",
        )
        alpha_raw = _value(priority, "alpha", "risk_limit", required=False)
        if alpha_raw is None:
            alpha_raw = _value(priority_result, "alpha", "risk_limit")
        alpha = _prob(alpha_raw, f"C {key} alpha")
        eligible = improvement + EPS >= delta and risk <= alpha + EPS
        if admitted != eligible:
            raise AssertionError(
                f"C {key} 准入不符合两项条件: admitted={admitted}, "
                f"improvement={improvement} >= delta={delta}, risk={risk} <= alpha={alpha}"
            )
        # baseline 仅用于确认订单身份；不能把普通结果当成优先预测值。
        if _kind(base) != "C":
            raise AssertionError(f"订单 {key} 在普通/优先结果中的类型不一致")
    if not c_count:
        raise AssertionError("没有 C 订单，准入条件未被实际执行")


def _check_actual_b_risk(priority: Mapping[str, Any]) -> None:
    """B 风险必须由实际到达事件计算，不能拿预测风险充当结果。"""
    rows = _orders(priority)
    b_rows = [row for row in rows if _kind(row) == "B"]
    if not b_rows:
        raise AssertionError("优先结果没有 B 订单，无法检查 B 风险")
    observed = []
    for row in b_rows:
        key = _value(row, "id", "order_id")
        actual = _finite_number(_value(row, "actual_arrival", "actual_delivery_time"), f"B {key} actual")
        eta = _finite_number(_value(row, "promised_eta", "eta"), f"B {key} promised_eta")
        observed.append(actual > eta + 10.0)
    expected = sum(observed) / len(observed)
    summary = _summary(priority)
    reported = _value(
        summary,
        "actual_b_risk",
        "b_actual_risk",
        "actual_b_late_probability",
        required=False,
    )
    if reported is None:
        raise AssertionError("summary 缺少 actual_b_risk；不能用 predicted_b_risk 代替实际到达风险")
    if abs(_prob(reported, "summary.actual_b_risk") - expected) > 1e-8:
        raise AssertionError(
            f"B 实际风险不等于实际到达事件比例: reported={reported}, expected={expected}"
        )
def _check_c_speedup(
    pair: Mapping[Any, tuple[Mapping[str, Any], Mapping[str, Any]]],
    priority_result: Mapping[str, Any],
) -> None:
    """C 提速按同一订单的实际到达差计算，不能用 baseline 值替换。"""
    c_rows = []
    for key, (base, priority) in pair.items():
        if _kind(priority) != "C":
            continue
        base_time = _finite_number(_value(base, "actual_arrival", "actual_delivery_time"), f"C {key} baseline actual")
        priority_time = _finite_number(
            _value(priority, "actual_arrival", "actual_delivery_time"), f"C {key} priority actual"
        )
        actual_speedup = base_time - priority_time
        reported = _value(
            priority,
            "actual_speedup",
            "actual_time_saved",
            "c_actual_speedup",
            required=False,
        )
        if reported is not None and abs(_finite_number(reported, f"C {key} actual speedup") - actual_speedup) > 1e-8:
            raise AssertionError(f"C {key} 提速不是普通/优先实际到达时间之差")
        admitted = _bool(_value(priority, "admitted", "priority_admitted"), f"C {key} admitted")
        if admitted and abs(actual_speedup) <= EPS and reported is not None and _finite_number(reported, f"C {key} reported speedup") > EPS:
            raise AssertionError(f"C {key} 报告正提速但实际到达未提前")
        c_rows.append(actual_speedup)
    if not c_rows:
        raise AssertionError("没有 C 订单，无法检查实际提速")
    reported_mean = _value(
        _summary(priority_result),
        "c_actual_speedup_mean",
        "actual_c_speedup_mean",
        required=False,
    )
    if reported_mean is not None:
        expected_mean = sum(c_rows) / len(c_rows)
        if abs(_finite_number(reported_mean, "summary.c_actual_speedup_mean") - expected_mean) > 1e-8:
            raise AssertionError("汇总 C 实际提速不是订单级实际到达差的均值")


def check_pair(run_simulation: Callable[..., Mapping[str, Any]], seed: int) -> None:
    baseline = run_simulation(seed=seed, mode="baseline")
    priority = run_simulation(seed=seed, mode="priority")
    if not isinstance(baseline, Mapping) or not isinstance(priority, Mapping):
        raise AssertionError("run_simulation 必须返回 mapping")
    _check_bounds("baseline", baseline)
    _check_bounds("priority", priority)
    _check_fingerprints(baseline, priority)
    pair = _check_paired_orders(baseline, priority)
    _check_admission(pair, priority)
    _check_actual_b_risk(priority)
    _check_c_speedup(pair, priority)


def _load_runner(path: Path) -> Callable[..., Mapping[str, Any]]:
    spec = importlib.util.spec_from_file_location("priority_simulation_under_review", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模拟器: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    runner = getattr(module, "run_simulation", None)
    if not callable(runner):
        raise AttributeError(f"{path} 未暴露 run_simulation(seed=..., mode=...)")
    return runner


def main() -> int:
    parser = argparse.ArgumentParser(description="复现雨天优先配送模拟的成对与边界检查")
    parser.add_argument("module", type=Path, help="priority_simulation.py 路径")
    parser.add_argument("--seed", type=int, action="append", dest="seeds", help="只检查指定 seed，可重复")
    args = parser.parse_args()
    runner = _load_runner(args.module)
    seeds = tuple(args.seeds or SEEDS)
    for seed in seeds:
        check_pair(runner, seed)
        print(f"PASS seed={seed}")
    print(f"PASS all seeds={len(seeds)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
