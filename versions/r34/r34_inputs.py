"""仅复用冻结R33的外生路网、订单、骑手生成器，不复用其调度事件链。"""
from dataclasses import asdict
from pathlib import Path
import hashlib
import json
import math
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "r33"))
import r33_engine as parent

from r34_dynamic import InputOrder, Network
from r34_insertion import Request


def fingerprint(value):
    payload = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def make_inputs(*, seed, graph_seed, topology, peak=False, horizon=240.0,
                n_riders=8, prep_max=5.0, priority_fraction=None):
    if type(seed) is not int or type(graph_seed) is not int or type(n_riders) is not int or n_riders < 1:
        raise ValueError("种子与骑手数错误")
    if type(peak) is not bool or not math.isfinite(horizon) or horizon <= 0 or not math.isfinite(prep_max) or prep_max < 0:
        raise ValueError("输入域错误")
    graph = parent.generate_street_network(topology, graph_seed)
    saved = parent._G
    try:
        parent._G = graph
        # 主配置复用R33的固定5元WTP标签；更改占比只供已声明敏感性。
        if priority_fraction is None:
            template = parent.generate_orders(parent.Scenario("r34", 0.0, peak), seed,
                                              horizon=horizon, priority_fee=5.0,
                                              demand_mode="wtp", peak_a=2.0)
        else:
            template = parent.generate_orders(parent.Scenario("r34", 0.0, peak), seed,
                                              horizon=horizon, p_priority=priority_fraction,
                                              priority_fee=None, demand_mode="power", peak_a=2.0)
        initial = parent.generate_riders(n_riders, parent._derived(seed, "r34-riders").randrange(1 << 30))
    finally:
        parent._G = saved
    network = Network(tuple(tuple(row) for row in graph.D), tuple(graph.edges))
    orders = tuple(InputOrder(Request(o.order_id, o.kind, o.merchant_node, o.customer_node,
                                     o.arrival, o.arrival + prep_max * o.prep_time),
                              o.u_pickup, o.u_deliver) for o in template)
    rider_nodes = tuple(r.pos_node for r in initial)
    manifest = dict(seed=seed, graph_seed=graph_seed, topology=topology, peak=peak,
                    horizon=horizon, n_riders=n_riders, prep_max=prep_max,
                    priority_fraction=priority_fraction,
                    graph=dict(nodes=[(p.x, p.y) for p in graph.nodes], edges=graph.edges, distances=graph.D),
                    orders=[asdict(o) for o in orders], rider_nodes=list(rider_nodes))
    return network, orders, rider_nodes, manifest
