"""R33：统一订单截面、失败订单敏感性和分开的合同账本/资源核算。"""

import math


def _number(value, name, *, positive=False):
    # bool 在 Python 中属于 int，但不应被当作时间或价格。
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} 必须是有限数值")
    if not math.isfinite(value) or value < 0 or (positive and value == 0):
        raise ValueError(f"{name} 必须有限且{'大于零' if positive else '非负'}")
    return float(value)


def _mean(values):
    return sum(values) / len(values) if values else None


def _percentile(values, quantile):
    # 采用排序样本相邻位置的线性插值；小样本亦适用，空样本不可估计。
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * quantile
    lower = math.floor(position)
    upper = math.ceil(position)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def _validated_rows(rows, horizon):
    validated = []
    seen = set()
    required = ("order_id", "kind", "arrival", "delivered_at", "cancelled",
                "inserted", "common_deadline", "direct_service_min", "wait_min",
                "insert_gross_km", "insert_gross_min")
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or any(key not in row for key in required):
            raise ValueError(f"订单 {index} 缺少必要字段或不是字典")
        identifier = row["order_id"]
        try:
            if identifier is None or identifier in seen:
                raise ValueError(f"订单标识重复或为空：{identifier}")
            seen.add(identifier)
        except TypeError as exc:
            raise ValueError("order_id 必须可哈希") from exc
        if row["kind"] not in ("B", "C"):
            raise ValueError(f"订单 {identifier} 的 kind 必须是 B 或 C")
        if type(row["cancelled"]) is not bool or type(row["inserted"]) is not bool:
            raise ValueError(f"订单 {identifier} 状态必须是布尔值")
        copy = dict(row)
        for key in ("arrival", "common_deadline", "direct_service_min", "wait_min",
                    "insert_gross_km", "insert_gross_min"):
            copy[key] = _number(row[key], f"订单 {identifier} {key}")
        if copy["arrival"] >= horizon:
            raise ValueError(f"订单 {identifier} 不在订单生成期内到达")
        if row["delivered_at"] is not None:
            copy["delivered_at"] = _number(row["delivered_at"], "delivered_at")
            if copy["delivered_at"] < copy["arrival"]:
                raise ValueError(f"订单 {identifier} 送达时间早于到达时间")
            if copy["cancelled"]:
                raise ValueError(f"订单 {identifier} 不能同时已取消和已送达")
        validated.append(copy)
    return validated


def _validated_riders(riders):
    validated = []
    seen = set()
    for index, rider in enumerate(riders):
        required = ("rider_id", "travel_km", "travel_min", "wait_min")
        if not isinstance(rider, dict) or any(key not in rider for key in required):
            raise ValueError(f"骑手 {index} 缺少必要字段或不是字典")
        identifier = rider["rider_id"]
        try:
            if identifier is None or identifier in seen:
                raise ValueError(f"骑手标识重复或为空：{identifier}")
            seen.add(identifier)
        except TypeError as exc:
            raise ValueError("rider_id 必须可哈希") from exc
        copy = dict(rider)
        for key in ("travel_km", "travel_min", "wait_min"):
            copy[key] = _number(rider[key], f"骑手 {identifier} {key}")
        validated.append(copy)
    return validated


def _cohort(rows, penalties, horizon):
    delivered = [row for row in rows if row["delivered_at"] is not None]
    cancelled = [row for row in rows if row["cancelled"]]
    unfinished = [row for row in rows
                  if row["delivered_at"] is None and not row["cancelled"]]
    elapsed = [row["delivered_at"] - row["arrival"] for row in delivered]
    excess = [elapsed[index] - row["direct_service_min"]
              for index, row in enumerate(delivered)]
    delivered_late = sum(row["delivered_at"] > row["common_deadline"]
                         for row in delivered)
    count = len(rows)
    failed = len(cancelled) + len(unfinished)
    return {
        "n_arrived": count,
        "n_delivered": len(delivered),
        "n_delivered_by_horizon": sum(row["delivered_at"] <= horizon for row in delivered),
        "n_cancelled": len(cancelled),
        "n_unfinished": len(unfinished),
        "n_failed": failed,
        "completion_rate": len(delivered) / count if count else None,
        "n_delivered_late": delivered_late,
        "n_common_deadline_violations": failed + delivered_late,
        "common_deadline_violation_rate": (failed + delivered_late) / count if count else None,
        "delivered_mean": _mean(elapsed),
        "delivered_p95": _percentile(elapsed, .95),
        "delivered_p99": _percentile(elapsed, .99),
        "elapsed_sum": sum(elapsed),
        "excess_sum": sum(excess),
        "excess_mean": _mean(excess),
        "excess_p95": _percentile(excess, .95),
        "excess_p99": _percentile(excess, .99),
        "order_wait_min_sum": sum(row["wait_min"] for row in rows),
        "failure_adjusted_loss_mean_by_penalty": {
            f"{penalty:g}": (sum(elapsed) + penalty * failed) / count if count else None
            for penalty in penalties
        },
        "failure_adjusted_excess_mean_by_penalty": {
            f"{penalty:g}": (sum(excess) + penalty * failed) / count if count else None
            for penalty in penalties
        },
    }


def evaluate_world(rows: list[dict], riders: list[dict], *, horizon: float,
                   fee: float, split_rate: float, distance_rate: float,
                   time_rate: float, compensation_rate: float, slack: float,
                   penalties: tuple[float, ...] = (30., 60., 120.)) -> dict:
    """返回单世界核算；跨世界共同订单配对和失败惩罚临界值由调用方计算。

    horizon 为订单生成截止，允许尾部继续排空；末次状态仍未送达订单计入
    取消或未完成。惩罚是以分钟表示的失败替代值敏感性
    参数，不是观察到的真实损失。现金按合同插入毛路径支付，资源按全部
    骑手实际行驶/等待累计，二者不能相加为重复计算的“总成本”。
    """
    horizon = _number(horizon, "horizon", positive=True)
    slack = _number(slack, "slack", positive=True)
    fee = _number(fee, "fee")
    split_rate = _number(split_rate, "split_rate")
    if split_rate > 1:
        raise ValueError("split_rate 必须处于 0 至 1")
    distance_rate = _number(distance_rate, "distance_rate")
    time_rate = _number(time_rate, "time_rate")
    compensation_rate = _number(compensation_rate, "compensation_rate")
    penalties = tuple(_number(value, "penalty") for value in penalties)
    rows = _validated_rows(rows, horizon)
    riders = _validated_riders(riders)
    cohorts = {kind: _cohort(rows if kind == "ALL" else
                            [row for row in rows if row["kind"] == kind], penalties, horizon)
               for kind in ("ALL", "B", "C")}
    travel_km = sum(rider["travel_km"] for rider in riders)
    travel_min = sum(rider["travel_min"] for rider in riders)
    wait_min = sum(rider["wait_min"] for rider in riders)
    active_min = travel_min + wait_min
    completed = cohorts["ALL"]["n_delivered"]
    resources = {
        "travel_km": travel_km,
        "travel_min": travel_min,
        "wait_min": wait_min,
        "active_min": active_min,
        "completed_orders_per_km": completed / travel_km if travel_km else None,
        "completed_per_active_hour": completed / (active_min / 60) if active_min else None,
        "insert_gross_km": sum(row["insert_gross_km"] for row in rows),
        "insert_gross_min": sum(row["insert_gross_min"] for row in rows),
    }
    n_requests = cohorts["C"]["n_arrived"]
    n_chargeable = sum(row["kind"] == "C" and row["inserted"]
                       and row["delivered_at"] is not None for row in rows)
    gross_fee = fee * n_requests
    refunded_fee = fee * (n_requests - n_chargeable)
    net_fee = gross_fee - refunded_fee
    rider_share = net_fee * split_rate
    allowance = distance_rate * resources["insert_gross_km"]
    compensation = compensation_rate / slack * sum(
        max(0., row["delivered_at"] - row["common_deadline"])
        for row in rows if row["kind"] == "B" and row["delivered_at"] is not None)
    cash = {
        "n_chargeable_C": n_chargeable,
        "gross_fee_collected": gross_fee,
        "refunded_fee": refunded_fee,
        "net_fee_revenue": net_fee,
        "rider_share": rider_share,
        "insertion_allowance": allowance,
        "compensation": compensation,
        "platform_partial_balance": net_fee - rider_share - allowance - compensation,
        "rider_topup": rider_share + allowance,
    }
    cost_proxy = {
        "distance_component": distance_rate * travel_km,
        "time_component": time_rate * active_min,
        "operating_cost_proxy": distance_rate * travel_km + time_rate * active_min,
    }
    return {
        "horizon": horizon,
        "cohorts": cohorts,
        "resources": resources,
        "cash": cash,
        "cost_proxy": cost_proxy,
        "notes": [
            "horizon 是订单生成截止，完成与未完成采用末次状态；资源包括截止后排空尾部。",
            "共同截止时间由调用方固定为普通配送世界初始 ETA 加 slack；未送达均算失败。",
            "完成订单 elapsed 为到达至送达分钟；excess 为 elapsed 减直接服务分钟，允许为负。",
            "失败惩罚单位为分钟，是失败替代值敏感性参数，不是真实损失；零值不意味着失败免费。",
            "订单级等待只用于描述，骑手等待仅计一次进入资源；active_min 不含在线空闲时间。",
            "插入毛路径补贴按合同支付，不能解释为相对基准的净绕路负担。",
            "platform_partial_balance 是局部现金余额，未计基础配送收入、食品退款、安全损失及全部容量成本。",
            "资源成本代理和合同支付分别报告；骑手分成及补偿属于转移，不重复加入资源成本。",
            "distance_rate 单位为货币每公里，time_rate 单位为货币每分钟；代理单价不代表完整社会成本。",
            "completed_orders_per_km 是实际完成数除实际里程，不是 FOODMATCH 的每公里装载订单数。",
        ],
    }
