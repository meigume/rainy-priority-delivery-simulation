"""R32 需求内生化：订单级支付意愿（WTP）需求流（theory-map P9 第一阶段）。

优化阶段第二十五版（见 docs/r32-editorial-decision.md 与 PUBLICATIONS.md）：

- R31 证明默认需求弹性 e=1 是**单位弹性退化**（申请数×fee 守恒，收入端对
  费率一阶不敏感）——R12/R29/R30/R31 的费率景观全部建立在这个 [S] 选择
  上，定价端结论（P15 联合设计）被锁死。需求内生化理论（P9）预言：把
  需求做成真分布对象后，费率才有真实收入响应。R32 加 `demand_mode`：
  - demand_mode="power"（默认）：幂律稀释 p = 0.2×(FEE_REF/fee)^e，
    == R31 逐订单原样（等价链锚点，复现审查强制检查）；
  - demand_mode="wtp"：**支付意愿需求流**——每个到达订单从独立派生流
    _derived(seed, "wtp", order_id) 抽 WTP：w = −μ·ln(1−u)（指数分布），
    申请优先当且仅当 w ≥ fee。需求曲线 n_applied(fee) ∝ exp(−fee/μ)，
    校准 μ = FEE_REF/ln(1/P_PRIORITY) 使 fee=FEE_REF 时申请率恰为
    P_PRIORITY=0.20（与全版本链的默认申请率连续）。指数 WTP 下收入势
    fee·exp(−fee/μ) 在 fee=μ 处取最大——定价最优与分布尺度参数重合，
    是 P9 的可证伪预言之一。
  - wtp 模式共享流抽签与 power 模式逐一对齐（C/B 标签抽签两种模式都
    消费：wtp 模式抽了弃用），同一到达序号在两种模式下有相同的商家/
    顾客节点——跨模式比较只需面对"谁申请"的差异。
  - wtp 模式下 elasticity 不生效（需求曲线由 WTP 分布给出）；power 模式
    下 wtp_mu 不生效。行级记 Order.wtp（power 模式为 None）。
  - **继承的协议限制（如实记录）**：_derived 派生流的 key 不含 seed（已知
    协议塌缩，修复需用户授权）——wtp 序列按 order_id 在所有 seed 间共享，
    故 wtp 模式的 C/B 标签跨 seed 相同（组合种子不变量），到达过程与
    节点仍随 seed 变化；跨 seed 的组合方差在 wtp 模式被压低。
- 继承 R31 全部机制（门槛加成 gate_markup、盈亏门槛 margin_gate、动态 B
  补偿、阈值优化、剩余时间加权负载、需求前瞻、前瞻预测器、自适应停止、
  骑手收入、峰期临时运力、供给波动、双峰需求、拓扑、进池资格、事件触发
  重估、顾客耐心、近距日志、定价、合单、备餐、弹性、动态 ETA、负担、
  拒绝权）。派生流协议未改（WTP 为新增独立流，不触碰共享流）。
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import heapq
import importlib.util
import json
import math
import random
import sys
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import NamedTemporaryFile


L = 8.0
V0 = 0.4
TAIL_A = 0.55
TAIL_B = 0.45
SLACK = 10.0
N_RIDERS = 12
T_HORIZON = 240.0
P_PRIORITY = 0.20
M_DEFAULT = 100
A_DETOUR_CAP_DEFAULT = 20.0  # [S] A 拒绝插单的期望绕行时间阈值（分钟）
ETA_MODES = ("frozen", "dynamic")  # [S] frozen = R6 现状；dynamic = 承诺随链重估
PREP_MAX_DEFAULT = 5.0  # [S] 备餐时间上限（分钟）；0 = 无备餐（= R8）
DEMAND_RAIN_DEFAULT = 0.5  # [S] 需求弹性：λ_eff = λ × (1 + demand_rain × severity)
SUPPLY_RAIN_DEFAULT = 0.3  # [S] 供给弹性：N_eff = max(1, round(N × (1 - supply_rain × severity)))
NC_MAX_DEFAULT = 2  # [S] 合单上限：A 同时携带的 C 数（1 = 单次插单，= R10）
FEE_REF = 5.0                # [S] 基准优先费（元）：fee=FEE_REF 时 p=0.20（= R11）
PRIORITY_FEE_DEFAULT = 5.0   # [S] 默认优先费（元）
DEMAND_ELASTICITY_DEFAULT = 1.0  # [S] 需求弹性 e：p = 0.20 × (FEE_REF/fee)^e
DETOUR_FEE = 3.0             # [S] 插单绕行补偿（元/km，平台付，继承 R7）
B_COMP = 10.0                # [S] B 迟到补偿（元，平台付，继承 R7）
B_COMP_MODE_DEFAULT = "fixed"  # [S] 补偿模式：fixed=固定 B_COMP（== R12/R28 原样）；
                               #    dynamic=B_COMP×(B实际延误/slack)（机制设计：补偿=真实延误成本）
MARGIN_GATE_DEFAULT = False  # [S] 盈亏门槛（R30）：True = 平台只在边际盈利时插单
                             #    （fee ≥ 3×绕行km + 边际补偿预测）；False == R29 原样
GATE_MARKUP_DEFAULT = 0.0    # [S] 门槛加成（R31）：要求 margin ≥ μ 才插单；
                             #    μ=0 == R30 原样；μ>0 = 安全边际（吸收预测噪声）
DEMAND_MODE_DEFAULT = "power"  # [S] 需求模式（R32）：power=幂律稀释（== R31 原样）；
                               #    wtp=订单级支付意愿（指数分布，P9 第一阶段）
DEMAND_MODES = ("power", "wtp")
WTP_MU_DEFAULT = FEE_REF / math.log(1.0 / P_PRIORITY)  # [S] WTP 尺度参数校准：
                               #    exp(-FEE_REF/μ) = P_PRIORITY（fee=FEE_REF 时申请率连续）
N_NODES = 40                 # [S] 路网节点数
EDGE_R = 1.6                 # [S] 随机几何图连边阈值（km）
TOPO_MODES = ("rgg", "grid", "radial")  # [S] 路网拓扑
GRID_SIDE = 6                # [S] 网格边长（节点数 = 36）
GRID_JITTER = 0.3            # [S] 网格节点扰动（km，使不同 seed 得不同城市）
RADIAL_RINGS = 3             # [S] 放射状环数
RADIAL_SPOKE = 8             # [S] 放射状每环节点数（总节点 = 1 + 24）
RADIAL_JITTER = 0.3          # [S] 放射状节点扰动（km）
PEAK_A_DEFAULT = 2.0      # [S] 双峰强度系数（f = c(1 + a·g1 + a·g2)，均值 1）
PEAK_SIGMA_DEFAULT = 30.0 # [S] 双峰宽度（分钟）
PEAK_MU1 = 70.0           # [S] 午峰位置（分钟，T_HORIZON=240 的 ~1/3 处）
PEAK_MU2 = 170.0          # [S] 晚峰位置（分钟，~2/3 处）
SUPPLY_A_DEFAULT = 2.0     # [S] 供给峰强系数（s = c(1 + a·g1 + a·g2)，均值 1；0 = 恒定）
SUPPLY_SIGMA_DEFAULT = 30.0  # [S] 供给峰宽（分钟）
SUPPLY_LAG_DEFAULT = 0.0   # [S] 供给滞后（分钟，相对需求峰；[F] 现实骑手响应慢）
TEMP_A_DEFAULT = 0.5       # [S] 临时骑手强度（n_temp = round(n_eff × TEMP_A)；0 = R20）
TEMP_WINDOW_DEFAULT = 30.0 # [S] 峰窗口半宽（分钟，临时骑手在线窗口 ±TEMP_WINDOW）
SPLIT_RATE_DEFAULT = 0.5   # [S] 优先费分成比例（A 拿到 priority_fee 的多少）
OPP_COST_DEFAULT = 0.4     # [S] A 的每分钟机会成本（元/分钟，~骑手时薪 24 元）
STOP_EPS_DEFAULT = 0.0     # [S] 自适应停止阈值：saving 增长 < 此值即停（inf = R22）
PREDICTOR_ENABLED_DEFAULT = True  # [S] 前瞻预测器开关：False == R23(stop_eps=0) 逐订单等价
FORE_LOOKAHEAD_DEFAULT = 6.0  # [S] 预测视野（分钟）：只看未来多久的骑手释放
PRED_NEIGHBOR_KM = 2.0    # [S] 预测邻域半径（km）：骑手未来终点距 C 商家/顾客节点在此内视为顺路
PRED_MIN_LOAD_DEFAULT = 1.0  # [S] 负载阈值：load=在途订单数/在线骑手数，低于此值关闭预测器
                              #    0 = 恒开（== R24 predictor=True）；inf = 恒关（== R23）
LOAD_LOOKAHEAD_DEFAULT = 6.0  # [S] 需求前瞻视野（分钟）：投影 now+L 时刻的未来负载；
                              #    0 = 不预测未来（== R25 逐订单等价）
LOAD_WEIGHT_MODE_DEFAULT = "time"  # [S] 负载权重：time=总剩余配送时间/在线骑手（默认）；
                                   #    count=在途订单数/在线骑手（== R25/R26 负载原样）
THRESHOLD_MODE_DEFAULT = "fixed"   # [S] 阈值模式：fixed=固定阈值（== R27 原样）；
                                   #    state=状态依赖 θ_eff=θ_base×(N_max/N_online)^α
THRESHOLD_ALPHA_DEFAULT = 0.5      # [S] 状态依赖指数（state 模式）：α>0 骑手越少阈值越高（更严）
WAIT_TIMEOUT_DEFAULT = 6.0   # [S] 等待超时（分钟）：池中 C 最久等待；0 = R13
POOL_ELIGIBILITY_DEFAULT = True  # [S] 进池资格：仅非 no_candidate 的 C 进池（False = R15）
PATIENCE_DEFAULT = 4.0          # [S] 顾客耐心上限（分钟）：池内等待超过则取消；>= WAIT_TIMEOUT = R16

_G: RoadNetwork | None = None   # 全局路网（run_scenario 生成）


def gdist(u: int, v: int) -> float:
    """图最短路径距离（R13）。"""
    assert _G is not None, "路网未初始化"
    return _G.D[u][v]


@dataclass(frozen=True)
class Scenario:
    rain: str
    rain_severity: float
    peak: bool

    @property
    def name(self) -> str:
        return f"{self.rain}_{'peak' if self.peak else 'offpeak'}"

    @property
    def lam(self) -> float:
        return 0.4 if self.peak else 0.2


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
class RoadNetwork:
    """随机几何图路网：节点、加权边、全对最短路 D、介数中心性。"""
    nodes: list          # list[Point] 节点坐标
    edges: list          # list[(u, v, length)] 无向加权边
    D: list              # list[list[float]] 全对最短路径长度
    betweenness: list    # list[float] 节点介数中心性


def _dijkstra(n: int, adj: list, src: int) -> list:
    dist = [math.inf] * n
    dist[src] = 0.0
    visited = [False] * n
    for _ in range(n):
        u = -1
        best = math.inf
        for i in range(n):
            if not visited[i] and dist[i] < best:
                best, u = dist[i], i
        if u < 0:
            break
        visited[u] = True
        for v, w in adj[u]:
            nd = dist[u] + w
            if nd < dist[v]:
                dist[v] = nd
    return dist


@dataclass
class Order:
    order_id: int
    kind: str
    arrival: float
    merchant: Point
    customer: Point
    u_pickup: float
    u_deliver: float
    u_extra: float
    merchant_node: int = -1   # 商家所在节点（R13）
    customer_node: int = -1   # 顾客所在节点（R13）
    eta: float = math.inf
    eta0: float = math.inf        # 初始承诺（派单时设定，动态模式下不再更新）
    prep_time: float = 0.0       # [S] 备餐分钟（订单派生流；实际 = u * PREP_MAX）
    t_ready: float = math.inf   # 餐可取时刻 = arrival + prep_time
    wait_min: float = 0.0       # 骑手在商家的等餐分钟（实际）
    insert_n_carried_before: int = 0  # 合单（R11）：插入时 A 已携带的 C 数
    deferrals: int = 0           # 承诺被推迟的次数（动态模式）
    defer_min: float = 0.0       # 承诺被推迟的总分钟（动态模式）
    assigned_at: float = math.inf
    rider: int = -1
    pickup_done: float = math.inf
    delivered_at: float = math.inf
    inserted: bool = False
    reject_reason: str | None = None
    insert_risk_hat: float | None = None
    insert_saving_pred: float | None = None
    insert_incr_pred: float | None = None
    insert_a_x: float | None = None
    insert_a_y: float | None = None
    insert_b_order_id: int | None = None
    insert_detour_km: float | None = None      # A 的绕行增量（A->CM + CM->CC）
    insert_detour_min: float | None = None     # A 的期望绕行分钟
    insert_b_delay_min: float | None = None    # 被插 B 的期望推迟分钟
    wait_insert: bool = False          # R16：进过插入等待池
    timeout_at: float = math.inf       # R16：等待截止时刻（= arrival + WAIT_TIMEOUT）
    insert_attempts: int = 0           # R16：插入评估次数（0=未评估；≥1 后每次重估 +1）
    min_risk_hat: float | None = None  # R16：历次评估 B 风险最小（近距分析）
    max_saving_pred: float | None = None  # R16：历次评估预测提速最大（近距分析）
    entry_reason: str | None = None    # R16：进池时的第一次评估原因（仅 wait_insert 有值）
    patience_at: float = math.inf   # R17：耐心到期时刻（= arrival + PATIENCE；仅 wait_insert）
    cancelled: bool = False         # R17：耐心到期取消（未指派未送达）
    income_refused: bool = False    # R22：因收入不值得被 A 拒绝（仍记 rider_refused）
    prev_max_saving: float | None = None  # R23：上次重估的 max_saving_pred（自适应停止）
    fw_waited: bool = False        # R24：因前瞻预测而继续等待过（记录用）
    fw_forecast_hits: int = 0      # R24：预测器判定"未来有机会"的次数
    margin_refused: bool = False   # R30：至少一次评估被盈亏门槛拦下（仍可能后续被接受）
    insert_margin: float | None = None  # R30：被接受插单的决策时边际利润（元）
    wtp: float | None = None       # R32：支付意愿（wtp 模式；power 模式 None）
    legs: list = field(default_factory=list)   # [{kind,start,duration,km}]


@dataclass
class Leg:
    kind: str
    order: Order
    end_pos: Point
    duration: float
    km: float
    end_node: int = -1     # 终点节点（R13）


@dataclass
class Rider:
    rider_id: int
    pos: Point
    pos_node: int = -1        # 当前所在节点（R13）
    cur_u: int = -1           # 进行中边的起点节点（R13）
    cur_v: int = -1           # 进行中边的终点节点（R13）
    legs: list[Leg] = field(default_factory=list)
    seg_start_time: float = 0.0
    seg_start_pos: Point | None = None
    seg_duration: float = 0.0
    km_total: float = 0.0        # 累计里程（完成段）
    min_busy: float = 0.0        # 累计工作分钟
    n_insertions: int = 0        # 被插单次数
    insert_extra_km: float = 0.0     # 插单绕行累计 km
    insert_extra_min: float = 0.0    # 插单绕行累计期望分钟
    n_refusals: int = 0              # 拒绝插单提议次数
    waiting_order: 'Order | None' = None   # 等餐中（R9：骑手在商家等餐）
    n_carried_c: int = 0               # 合单中（R11）：已接入且未送完的 C 数
    wait_start: float = 0.0             # 等餐开始时刻




def _mult(severity: float, u: float) -> float:
    return 1.0 + severity * (TAIL_A + TAIL_B * u)


def _e_mult(severity: float) -> float:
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


def _derived(seed: int, *parts: object) -> random.Random:
    key = ":".join(str(p) for p in parts)
    digest = hashlib.sha256(key.encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "little"))



def _build_network(nodes: list, edges: list) -> RoadNetwork:
    """从节点与边构建 RoadNetwork：最大连通分量、全对最短路、无权 Brandes
    介数（R13 generate_road_network 的通用化；rgg 路径产生相同结果）。"""
    adj = [[] for _ in range(len(nodes))]
    for u, v, w in edges:
        adj[u].append((v, w))
        adj[v].append((u, w))
    seen = [False] * len(nodes)
    comps = []
    for i in range(len(nodes)):
        if seen[i]:
            continue
        stack, comp = [i], []
        seen[i] = True
        while stack:
            x = stack.pop()
            comp.append(x)
            for y, _w in adj[x]:
                if not seen[y]:
                    seen[y] = True
                    stack.append(y)
        comps.append(comp)
    main = max(comps, key=len)
    idx = {old: new for new, old in enumerate(main)}
    nodes = [nodes[i] for i in main]
    edges = [(idx[u], idx[v], w) for u, v, w in edges if u in idx and v in idx]
    n = len(nodes)
    adj = [[] for _ in range(n)]
    for u, v, w in edges:
        adj[u].append((v, w))
        adj[v].append((u, w))
    D = [_dijkstra(n, adj, i) for i in range(n)]
    # 介数中心性（无权最短路径，简单 Brandes）
    bet = [0.0] * n
    for s in range(n):
        order = []
        dist = [-1] * n
        prev = [[] for _ in range(n)]
        sigma = [0.0] * n
        dist[s] = 0
        sigma[s] = 1.0
        queue = [s]
        for x in queue:
            order.append(x)
            for y, _w in adj[x]:
                if dist[y] < 0:
                    dist[y] = dist[x] + 1
                    queue.append(y)
                if dist[y] == dist[x] + 1:
                    sigma[y] += sigma[x]
                    prev[y].append(x)
        delta = [0.0] * n
        for x in reversed(order):
            for p in prev[x]:
                delta[p] += sigma[p] / sigma[x] * (1 + delta[x])
            if x != s:
                bet[x] += delta[x]
    bet = [b / 2.0 for b in bet]
    return RoadNetwork(nodes, edges, D, bet)


def generate_road_network(seed: int, n_nodes: int = N_NODES,
                          edge_r: float = EDGE_R) -> RoadNetwork:
    """随机几何图（RGG）——R18 的 topo="rgg" 分支（与 R13 相同）。"""
    rng = random.Random(seed)
    nodes = [Point(rng.uniform(0, L), rng.uniform(0, L)) for _ in range(n_nodes)]
    edges = []
    for u in range(n_nodes):
        for v in range(u + 1, n_nodes):
            d = nodes[u].dist(nodes[v])
            if d < edge_r:
                edges.append((u, v, d))
    return _build_network(nodes, edges)


def generate_grid_network(seed: int, n_side: int = GRID_SIDE,
                          jitter: float = GRID_JITTER) -> RoadNetwork:
    """网格路网（曼哈顿式）：n_side×n_side 格点、相邻格点连边；
    格点加均匀扰动（[S]）使不同 seed 得到不同城市。"""
    rng = random.Random(seed)
    nodes = []
    for i in range(n_side):
        for j in range(n_side):
            x = i * L / (n_side - 1) + rng.uniform(0, jitter)
            y = j * L / (n_side - 1) + rng.uniform(0, jitter)
            nodes.append(Point(x, y))
    edges = []
    for i in range(n_side):
        for j in range(n_side):
            u = i * n_side + j
            if i + 1 < n_side:
                v = (i + 1) * n_side + j
                edges.append((u, v, nodes[u].dist(nodes[v])))
            if j + 1 < n_side:
                v = i * n_side + j + 1
                edges.append((u, v, nodes[u].dist(nodes[v])))
    return _build_network(nodes, edges)


def generate_radial_network(seed: int, n_rings: int = RADIAL_RINGS,
                            m_spoke: int = RADIAL_SPOKE,
                            jitter: float = RADIAL_JITTER) -> RoadNetwork:
    """放射状路网：中心节点 + n_rings 个环 × m_spoke 个节点。
    中心连接所有节点（放射线）→ 跨角度流量必经中心 → 中心介数极高
    （强异质性）；环线连接同环相邻节点。节点加均匀扰动（[S]）。"""
    rng = random.Random(seed)
    cx = cy = L / 2.0
    nodes = [Point(cx, cy)]
    radii = [L * (k + 1) / (2 * (n_rings + 1)) for k in range(n_rings)]
    for k in range(n_rings):
        for s in range(m_spoke):
            ang = 2 * math.pi * s / m_spoke
            x = cx + radii[k] * math.cos(ang) + rng.uniform(0, jitter)
            y = cy + radii[k] * math.sin(ang) + rng.uniform(0, jitter)
            nodes.append(Point(x, y))
    edges = []
    # 放射线：中心到所有节点
    for s in range(n_rings * m_spoke):
        edges.append((0, 1 + s, nodes[0].dist(nodes[1 + s])))
    # 放射线：环 k 与环 k+1 同角度
    for k in range(n_rings - 1):
        for s in range(m_spoke):
            a = 1 + k * m_spoke + s
            b = 1 + (k + 1) * m_spoke + s
            edges.append((a, b, nodes[a].dist(nodes[b])))
    # 环线：同环相邻
    for k in range(n_rings):
        base = 1 + k * m_spoke
        for s in range(m_spoke):
            a = base + s
            b = base + (s + 1) % m_spoke
            edges.append((a, b, nodes[a].dist(nodes[b])))
    return _build_network(nodes, edges)


def generate_street_network(topo: str, seed: int, **kw) -> RoadNetwork:
    """路网拓扑分发器（R18）。"""
    if topo == "rgg":
        return generate_road_network(seed, **kw)
    if topo == "grid":
        return generate_grid_network(seed, **kw)
    if topo == "radial":
        return generate_radial_network(seed, **kw)
    raise ValueError(f"topo must be in {TOPO_MODES}")


def _gauss(t: float, mu: float, sigma: float) -> float:
    """高斯核（峰值 1）。"""
    z = (t - mu) / sigma
    return math.exp(-0.5 * z * z)


def _supply_setup(supply_a: float, supply_sigma: float, supply_lag: float,
                  mu1: float = PEAK_MU1, mu2: float = PEAK_MU2,
                  horizon: float = T_HORIZON, steps: int = 2401) -> float:
    """供给形状归一化：返回 c_s 使 s(t) 均值 = 1。supply_a<=0 时返回 1.0。"""
    if supply_a <= 0:
        return 1.0
    dt = horizon / (steps - 1)
    integral = 0.0
    for i in range(steps):
        t = i * dt
        integral += _supply_shape_raw(t, supply_a, supply_sigma, supply_lag,
                                       mu1, mu2) * dt
    return horizon / integral


def _supply_shape_raw(t: float, supply_a: float, supply_sigma: float,
                      supply_lag: float, mu1: float, mu2: float) -> float:
    """供给形状（未归一化）：1 + a·g(t-μ1-Δ) + a·g(t-μ2-Δ)。"""
    return (1.0 + supply_a * _gauss(t - supply_lag, mu1, supply_sigma)
            + supply_a * _gauss(t - supply_lag, mu2, supply_sigma))


def _supply_factor(t: float, c_s: float, supply_a: float, supply_sigma: float,
                   supply_lag: float, mu1: float = PEAK_MU1,
                   mu2: float = PEAK_MU2) -> float:
    """供给因子（均值 1）：c_s × 未归一化形状。"""
    return c_s * _supply_shape_raw(t, supply_a, supply_sigma, supply_lag, mu1, mu2)


def _profile_setup(lam_base: float, peak_a: float, peak_sigma: float,
                   mu1: float = PEAK_MU1, mu2: float = PEAK_MU2,
                   horizon: float = T_HORIZON, steps: int = 2401) -> tuple:
    """数值归一化：返回 (c, lam_max)。c 使平均强度 = lam_base（均值守恒）；
    lam_max = max_t λ(t)（thinning 用）。peak_a<=0 时返回 (1.0, lam_base)。"""
    if peak_a <= 0:
        return (1.0, lam_base)
    dt = horizon / (steps - 1)
    integral = 0.0
    max_shape = 0.0
    for i in range(steps):
        t = i * dt
        shape = 1.0 + peak_a * _gauss(t, mu1, peak_sigma) \
                + peak_a * _gauss(t, mu2, peak_sigma)
        integral += shape * dt
        max_shape = max(max_shape, shape)
    c = horizon / integral
    return (c, lam_base * c * max_shape)


def _shape(t: float, peak_a: float, peak_sigma: float,
           mu1: float = PEAK_MU1, mu2: float = PEAK_MU2) -> float:
    """双峰形状（未归一化）：1 + a·g1 + a·g2。"""
    return (1.0 + peak_a * _gauss(t, mu1, peak_sigma)
            + peak_a * _gauss(t, mu2, peak_sigma))


def generate_orders(scenario: Scenario, seed: int, horizon: float = T_HORIZON,
                    p_priority: float = P_PRIORITY,
                    lam: float | None = None,
                    priority_fee: float | None = None,
                    elasticity: float = DEMAND_ELASTICITY_DEFAULT,
                    peak_a: float = PEAK_A_DEFAULT,
                    peak_sigma: float = PEAK_SIGMA_DEFAULT,
                    demand_mode: str = DEMAND_MODE_DEFAULT,
                    wtp_mu: float | None = None) -> list[Order]:
    """非齐次泊松订单流（R19 双峰；peak_a=0 时退化为恒定 λ 并与 R17
    逐订单等价）；priority_fee 非 None 时需求内生：
    - demand_mode="power"（默认）：p = 基准 × (FEE_REF/fee)^elasticity
      （fee=FEE_REF 时 = 基准）——== R31 原样；
    - demand_mode="wtp"：每个到达从独立派生流抽支付意愿
      w = −μ·ln(1−u)（指数），申请当且仅当 w ≥ fee；μ=None 时用校准值
      WTP_MU_DEFAULT（fee=FEE_REF 时申请率 = P_PRIORITY）。共享流的
      C/B 标签抽签两种模式都消费（wtp 抽了弃用），保持跨模式节点对齐；
      elasticity 在 wtp 模式不生效。"""
    if demand_mode not in DEMAND_MODES:
        raise ValueError(f"demand_mode must be in {DEMAND_MODES}")
    mu_eff = WTP_MU_DEFAULT if wtp_mu is None else wtp_mu
    if demand_mode == "wtp" and (priority_fee is None or priority_fee <= 0):
        raise ValueError("wtp mode requires priority_fee > 0")
    if demand_mode == "power" and priority_fee is not None and priority_fee > 0:
        p_priority = p_priority * (FEE_REF / priority_fee) ** elasticity
    if not 0 < p_priority < 1:
        raise ValueError("p_priority must be in (0,1)")
    lam_base = lam if lam is not None else scenario.lam
    c, lam_max = _profile_setup(lam_base, peak_a, peak_sigma)
    use_thinning = peak_a > 0
    rng = random.Random(seed)
    orders: list[Order] = []
    order_id = 0
    t = 0.0
    while True:
        t += rng.expovariate(lam_max if use_thinning else lam_base)
        if t >= horizon:
            break
        if use_thinning and rng.random() >= (c * _shape(t, peak_a, peak_sigma)) * lam_base / lam_max:
            continue  # thinning 拒绝（峰外低强度区）
        kind_draw = rng.random()  # 两种模式都消费（wtp 抽了弃用），保持节点对齐
        if demand_mode == "power":
            is_c = kind_draw < p_priority
        else:
            u_w = _derived(seed, "wtp", order_id).random()
            w_o = -mu_eff * math.log(1.0 - u_w)
            is_c = w_o >= priority_fee
        kind = "C" if is_c else "B"
        m_node = rng.randrange(len(_G.nodes))
        c_node = rng.randrange(len(_G.nodes))
        merchant = _G.nodes[m_node]
        customer = _G.nodes[c_node]
        leg_rng = _derived(seed, "legs", order_id)
        prep_rng = _derived(seed, "prep", order_id)
        orders.append(Order(order_id, kind, t, merchant, customer,
                            leg_rng.random(), leg_rng.random(), leg_rng.random()))
        orders[-1].merchant_node = m_node
        orders[-1].customer_node = c_node
        orders[-1].prep_time = prep_rng.random()  # u ∈ [0,1)；实际备餐 = u * PREP_MAX
        if demand_mode == "wtp":
            orders[-1].wtp = w_o
        order_id += 1
    return orders


def generate_riders(n_riders: int, seed: int) -> list[Rider]:
    rng = random.Random(seed)
    riders = []
    for i in range(n_riders):
        node = rng.randrange(len(_G.nodes))
        riders.append(Rider(i, _G.nodes[node]))
        riders[-1].pos_node = node
    return riders


def _fingerprint(orders: list[Order], scenario: Scenario, seed: int) -> str:
    payload = [
        f"{o.order_id}:{o.kind}:{o.arrival:.6f}:{o.merchant.x:.6f}:{o.merchant.y:.6f}:"
        f"{o.customer.x:.6f}:{o.customer.y:.6f}:{o.u_pickup:.6f}:{o.u_deliver:.6f}:{o.u_extra:.6f}"
        for o in orders]
    return hashlib.sha256(
        (f"{scenario.name}:{seed}:" + ";".join(payload)).encode("utf-8")).hexdigest()


def _est_remaining(rider: Rider, now: float, em: float) -> float:
    if not rider.legs:
        return 0.0
    frac = 0.0
    if rider.seg_duration > 0:
        frac = max(0.0, min(1.0, (now - rider.seg_start_time) / rider.seg_duration))
    remaining = (1.0 - frac) * rider.legs[0].duration
    prev_node = rider.legs[0].end_node
    for leg in rider.legs[1:]:
        remaining += gdist(prev_node, leg.end_node) / V0 * em
        prev_node = leg.end_node
    return remaining


def _est_delivery(rider: Rider, order: Order, now: float, em: float) -> float:
    if rider.legs:
        chain_end = now + _est_remaining(rider, now, em)
        end_node = rider.legs[-1].end_node
    else:
        chain_end = now
        end_node = rider.pos_node
    return (chain_end
            + gdist(end_node, order.merchant_node) / V0 * em
            + gdist(order.merchant_node, order.customer_node) / V0 * em)


def _assign(order: Order, riders: list[Rider], now: float, em: float,
            online=None) -> int:
    """指派给预计送达最早的在线骑手；online(now) 返回可用骑手数上限
    （None = 全部在线，R19 语义）。"""
    n_online = online(now) if online is not None else len(riders)
    ids = [i for i in range(len(riders)) if i < n_online] or list(range(len(riders)))
    return min(ids, key=lambda i: _est_delivery(riders[i], order, now, em))


def _current_pos(rider: Rider, now: float) -> Point:
    if not rider.legs or rider.seg_start_pos is None:
        return rider.pos
    leg = rider.legs[0]
    frac = 0.0
    if rider.seg_duration > 0:
        frac = max(0.0, min(1.0, (now - rider.seg_start_time) / rider.seg_duration))
    sx, sy = rider.seg_start_pos.x, rider.seg_start_pos.y
    return Point(sx + (leg.end_pos.x - sx) * frac, sy + (leg.end_pos.y - sy) * frac)


def _reestimate(riders: list[Rider], now: float, em: float) -> tuple[int, float]:
    """动态 ETA：按期望时间线重估所有骑手链上未完成 B 的承诺。

    返回 (deferrals, defer_min)：本次重估产生的承诺推迟统计
    （仅统计 B 订单：新 ETA 比旧 ETA 晚则记一次推迟与推迟分钟）。
    """
    deferrals = defer_min = 0
    for rider in riders:
        if not rider.legs:
            continue
        t = now
        prev = rider.legs[0].end_pos
        if rider.seg_start_pos is not None and rider.seg_duration > 0:
            frac = max(0.0, min(1.0, (now - rider.seg_start_time) / rider.seg_duration))
            t += (1.0 - frac) * rider.legs[0].duration
            prev = rider.legs[0].end_pos
        else:
            t += rider.legs[0].duration
        if rider.legs[0].kind in ("pickup", "ins_cm") and rider.legs[0].order.t_ready > t:
            t = rider.legs[0].order.t_ready  # 等餐（R9）
        prev_node = rider.legs[0].end_node
        for leg in rider.legs[1:]:
            t += gdist(prev_node, leg.end_node) / V0 * em
            prev_node = leg.end_node
            if leg.kind in ("pickup", "ins_cm") and leg.order.t_ready > t:
                t = leg.order.t_ready  # 等餐（R9）
            if leg.kind in ("deliver", "ins_b") and leg.order.kind == "B" \
                    and leg.order.delivered_at >= 1e12:
                new_eta = t
                if new_eta > leg.order.eta + 1e-9:
                    leg.order.deferrals += 1
                    leg.order.defer_min += new_eta - leg.order.eta
                    deferrals += 1
                    defer_min += new_eta - leg.order.eta
                leg.order.eta = new_eta
    return deferrals, defer_min


def _insert_pred(seed: int, order_id: int, rider_id: int, m: int,
                   n_extra: int = 1) -> list[list[float]]:
    """预测流：每组 (2 + n_extra) 个乘数 = C 取送段(am, mc) + 下游每段 1 个。
    NC=1 时 n_extra=1（B 段）→ 与 R10 的 3 乘数协议一致。"""
    rng = _derived(seed, "insert", order_id, rider_id)
    return [[rng.random() for _ in range(2 + n_extra)] for _ in range(m)]


def _est_prefix(rider: Rider, now: float, em: float, bi: int) -> float:
    """期望到 legs[bi-1].end_pos 的时间（bi>=1；legs[0] 用实际进度，中间段用期望）。"""
    t = 0.0
    if rider.seg_start_pos is not None and rider.seg_duration > 0:
        frac = max(0.0, min(1.0, (now - rider.seg_start_time) / rider.seg_duration))
        t += (1.0 - frac) * rider.legs[0].duration
        prev_node = rider.legs[0].end_node
    else:
        t += rider.legs[0].duration
        prev_node = rider.legs[0].end_node
    for leg in rider.legs[1:bi]:
        t += gdist(prev_node, leg.end_node) / V0 * em
        prev_node = leg.end_node
    return t


def order_customer_node_of(rider: Rider, bi: int) -> int:
    """插入 C2 后 B 段的起点节点（= C2 顾客节点）。"""
    return rider.legs[bi].order.customer_node


def _downstream_to_b(rider: Rider, bi: int, from_node: int, em: float) -> float:
    """从 from_node 到 B 顾客节点的期望时间（只含 B 段）。

    插入 C2 后 B 段重算：起点变为 C2 顾客节点；B 先送完。
    """
    return gdist(order_customer_node_of(rider, bi), rider.legs[bi].end_node) / V0 * em


def _forecast_future_candidate(order: Order, riders: list[Rider],
                               now: float, fore_lookahead: float,
                               neighbor_km: float, online_count: int) -> bool:
    """R24 前瞻预测器（几何启发式，[S] 参数，输出 [O] 判定）。

    判断：未来 [now, now+fore_lookahead] 内是否有在线骑手释放后可能
    顺路经过 C 的商家/顾客邻域。

    实现：对每个在线骑手，估算其未来释放时间（当前段完成时刻
    seg_start_time + seg_duration；正在等餐的骑手以等餐结束时刻估算），
    若释放时间在预测视野内，且其当前腿终点（end_node 或进行中边
    终点 cur_v）落在 C 商家或顾客节点的 neighbor_km 邻域内 → 判定
    未来有机会。返回 True 表示"值得继续等待"。
    """
    if fore_lookahead <= 0:
        return False
    cm_node = order.merchant_node
    cc_node = order.customer_node
    horizon = now + fore_lookahead
    for r in riders[:online_count]:
        # 估算释放时间：有进行中段用其完成时刻；等餐中以等餐结束为准
        if r.waiting_order is not None:
            release = r.wait_start + r.waiting_order.prep_time  # 近似：餐好即释放
        elif r.seg_start_pos is not None and r.seg_duration > 0:
            release = r.seg_start_time + r.seg_duration
        else:
            continue
        if not (now <= release <= horizon):
            continue
        # 未来位置近似：当前进行中段的终点（或等餐骑手停留在商家）
        if r.waiting_order is not None:
            future_node = r.pos_node
        else:
            future_node = r.cur_v if r.cur_v >= 0 else r.pos_node
        if future_node < 0:
            continue
        d_cm = gdist(future_node, cm_node)
        d_cc = gdist(future_node, cc_node)
        if min(d_cm, d_cc) <= neighbor_km:
            return True
    return False


def _current_load(riders: list[Rider], online_count: int, *,
                  now: float = 0.0, weight_mode: str = "count") -> float:
    """R27 负载指标（[S] 定义，输出 [O]）。

    weight_mode="count"（R25/R26 原样）：在途订单数 / 在线骑手数。
    weight_mode="time"（R27）：总剩余配送时间 / 在线骑手数——
      对每个在线骑手累加 legs 剩余时间：
        - 进行中段：seg_duration × (1 - 已走比例)，已走比例 =
          (now - seg_start_time) / seg_duration（钳到 [0,1]）
        - 后续段：leg.duration
        - 正在等餐（waiting_order 非空）：按等餐剩余时间
          (wait_start + waiting_order.prep_time - now) 计
    度量"此刻每个在线骑手平均还要忙多久"——比单纯数订单更真实地
    反映忙碌度（刚出发 vs 马上送完的骑手区分开）。
    online_count=0 时返回 inf（无骑手可等，绝不启用预测器，直接放弃）。
    """
    if online_count <= 0:
        return math.inf
    if weight_mode != "time":
        in_flight = 0
        for r in riders[:online_count]:
            in_flight += len(r.legs)
        return in_flight / online_count
    total_remaining = 0.0
    for r in riders[:online_count]:
        if r.waiting_order is not None and r.wait_start > 0:
            # 等餐中：剩余 = 餐好时刻 - now（最少计 0）
            remain = r.wait_start + r.waiting_order.prep_time - now
            total_remaining += max(0.0, remain)
            continue
        if r.seg_start_pos is not None and r.seg_duration > 0 and r.legs:
            frac = max(0.0, min(1.0, (now - r.seg_start_time) / r.seg_duration))
            total_remaining += r.seg_duration * (1.0 - frac)
            for leg in r.legs[1:]:
                total_remaining += leg.duration
        else:
            for leg in r.legs:
                total_remaining += leg.duration
    return total_remaining / online_count


def _effective_threshold(load_now: float, n_online: int, n_base: int,
                         pred_min_load: float, threshold_mode: str,
                         threshold_alpha: float) -> float:
    """R28 有效阈值（[S] 定义，输出 [O]）：决定预测器开关的门槛。

    threshold_mode="fixed"：θ_eff = pred_min_load（== R25/R27 原样）。
    threshold_mode="state"：θ_eff = pred_min_load × (N_max/N_online)^α，
      N_max = max(N_online, n_base)——在线骑手越少（雨天供给收缩），插单
      外部成本越高，阈值越高（更严）；骑手充裕时阈值越低（更宽）。
    load_now 本身不进入 θ_eff（避免与判据 load_now >= θ_eff 恒等）。
    """
    if threshold_mode != "state":
        return pred_min_load
    n_online_safe = max(1, n_online)
    n_max = max(n_online_safe, max(1, n_base))
    return pred_min_load * (n_max / n_online_safe) ** threshold_alpha


def _marginal_comp(b_before: float, b_after: float, b_eta: float, slack: float,
                   b_comp: float, b_comp_mode: str) -> float:
    """R30 插单对 B 的边际补偿预测（[S] 定义，决策时口径与会计一致）。

    late = max(0, 预计送达 − 承诺 − slack)（与 _b_comp_cost 的"迟到"口径一致）。
    b_before/b_after = 插单前/后 B 的期望送达预测（救援情形下 b_after 可 < b_before：
    C 顺路且 B 段重抽乘数时插入可预测地缩短 B 送达）。
    dynamic：B_COMP × (late_after − late_before)/slack——按真实延误增量计价。
    fixed：B_COMP × (1{late_after>0} − 1{late_before>0}) ∈ {−B_COMP, 0, B_COMP}——
      已迟到 B 再被拖不增加固定赔付（边际免费）、预计迟到 B 被拉回承诺内
      记省下 B_COMP（负边际）：fixed 阶梯补偿的边际扭曲两端。
    """
    late_before = max(0.0, b_before - b_eta - slack)
    late_after = max(0.0, b_after - b_eta - slack)
    if b_comp_mode != "dynamic":
        return b_comp * ((1.0 if late_after > 0.0 else 0.0)
                         - (1.0 if late_before > 0.0 else 0.0))
    return b_comp * (late_after - late_before) / slack


def _b_comp_cost(treatment: list["Order"], slack: float, b_comp: float,
                 b_comp_mode: str) -> float:
    """R29 B 补偿成本（[S] 定义，输出 [O]）：平台付给迟到 B 的总补偿。

    b_comp_mode="fixed"：B_COMP × 迟到 B 数（迟到 = delivered_at > eta + slack）——
      == R12/R28 原样。
    b_comp_mode="dynamic"：B_COMP × Σ(max(0, delivered_at - eta - slack)/slack)——
      每个迟到 B 按其超出承诺的部分（delivered_at - eta - slack）每 slack 赔
      1 个 B_COMP（机制设计：补偿 = 真实延误成本；延误恰好=slack 不赔、超 1
      slack 赔 1、超 2 赔 2）。延误 ≤ slack 不赔（与"迟到"定义一致）。
    """
    if b_comp_mode != "dynamic":
        return b_comp * sum(
            1 for o in treatment
            if o.kind == "B" and o.delivered_at < 1e12
            and o.delivered_at > o.eta + slack)
    total = 0.0
    for o in treatment:
        if o.kind != "B" or o.delivered_at >= 1e12:
            continue
        over = o.delivered_at - o.eta - slack
        if over > 0:
            total += b_comp * (over / slack)
    return total


def _projected_load(t: float, in_flight_now: float, lam_eff: float,
                    c_shape: float, peak_a: float, peak_sigma: float,
                    lookahead: float, online_count: int) -> float:
    """R26 未来负载投影（[S] 定义，输出 [O]）——存量视角（与 R25 同量纲）。

    预测 now+L 时刻的负载，用"未来在途订单 / 未来在线骑手"：
      load_future = (in_flight_now + arrivals_window) / online(t)
      in_flight_now = 当前在途订单数（R25 负载的分子，存量）
      arrivals_window = 未来窗口 [now, t] 内新增订单期望 ≈ λ(t_mid) × L
                        （t_mid = now + L/2 中点，梯形/中点近似）
      λ(t) = lam_eff · c · _shape(t, peak_a, peak_sigma)
      online(t) = 投影在线骑手数（调用方传入，用 R20/R21 的 online(now+L)）
    与 R25 的 load=在途/在线 同一量纲：低载但将入峰（λ 上升）时，
    未来在途被窗口新增推高 → 预测器提前开启；高载将回落时同理关闭。
    online_count=0 时返回 inf（未来无骑手可等，绝不启用预测器）。
    """
    if online_count <= 0:
        return math.inf
    if lookahead <= 0:
        return in_flight_now / online_count if online_count > 0 else math.inf
    t_mid = t - lookahead / 2.0
    lam_mid = lam_eff * c_shape * _shape(t_mid, peak_a, peak_sigma)
    arrivals_window = lam_mid * lookahead
    projected_in_flight = in_flight_now + arrivals_window
    return projected_in_flight / online_count


def _evaluate_insert(seed: int, order: Order, rider: Rider, riders: list[Rider],
                     now: float, scenario: Scenario, slack: float, delta: float,
                     alpha: float, m: int, em: float,
                     b_comp_mode: str = B_COMP_MODE_DEFAULT) -> tuple:
    """候选 A 的合单评估：返回 (risk_hat, saving_pred, incr_pred,
    detour_km, detour_min_pred, b_delay_pred, c_insert_pred, n_carried_before,
    comp_marg_pred)。

    插入位置：链中第一个 B 段（deliver/ins_b）之前；若 B 段在 0 位则
    替换当前段（中断 B 送餐，R8 语义）；否则在链中间插入（不中断
    进行中段）。MC 只对新 C 的取送段抽样，下游（B 段重算 + 后续）用期望。
    FIFO 保证先接入的 C 不受后来合单影响（稀释为零，代价由 B 与 A 承担）。
    comp_marg_pred（R30）：插单对 B 的边际补偿预测（_marginal_comp，口径
    b_comp_mode），供盈亏门槛使用。
    """
    bi = -1
    for i, leg in enumerate(rider.legs):
        if leg.kind in ("deliver", "ins_b") and leg.order.kind == "B":
            bi = i
            break
    if bi < 0:
        return (1.0, -1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0)
    cm_node = order.merchant_node
    cc_node = order.customer_node
    b_node = rider.legs[bi].end_node
    if bi == 0:
        # A 在边 (cur_u, cur_v) 上：到 CM 取 min(已走+D[u][CM], 剩余+D[v][CM])
        seg_len = rider.seg_duration if rider.seg_duration > 0 else rider.legs[0].duration
        frac = 0.0
        if rider.seg_duration > 0:
            frac = max(0.0, min(1.0, (now - rider.seg_start_time) / rider.seg_duration))
        gone = frac * seg_len
        remain = (1.0 - frac) * seg_len
        km_am = min(gone + gdist(rider.cur_u, cm_node),
                    remain + gdist(rider.cur_v, cm_node))
        t_prefix = 0.0
    else:
        km_am = gdist(rider.legs[bi - 1].end_node, cm_node)
        t_prefix = _est_prefix(rider, now, em, bi)
    km_mc = gdist(cm_node, cc_node)
    b_eta = rider.legs[bi].order.eta
    risk_sum = 0.0
    for draws in _insert_pred(seed, order.order_id, rider.rider_id, m, 1):
        u_am, u_mc, u_ab = draws[0], draws[1], draws[2]
        t_am = km_am / V0 * _mult(scenario.rain_severity, u_am)
        t_mc = km_mc / V0 * _mult(scenario.rain_severity, u_mc)
        t_ab = gdist(cc_node, b_node) / V0 * _mult(scenario.rain_severity, u_ab)
        start_mc = max(now + t_prefix + t_am, order.t_ready)
        t_b = start_mc + t_mc + t_ab
        risk_sum += 1.0 if t_b > b_eta + slack else 0.0
    risk_hat = risk_sum / m
    e_am = km_am / V0 * em
    e_mc = km_mc / V0 * em
    start_mc_e = max(now + t_prefix + e_am, order.t_ready)
    c_insert = start_mc_e + e_mc
    b_after = start_mc_e + e_mc + _downstream_to_b(rider, bi, cc_node, em)
    b_before = now + _est_remaining(rider, now, em)
    c_normal = min(_est_delivery(r, order, now, em) for r in riders)
    detour_km = km_am + km_mc
    detour_min = e_am + e_mc
    n_carried = sum(1 for leg in rider.legs if leg.kind in ("ins_cm", "ins_cc"))
    comp_marg = _marginal_comp(b_before, b_after, b_eta, slack, B_COMP, b_comp_mode)
    return (risk_hat, c_normal - c_insert,
            (b_after + c_insert) - (b_before + c_normal),
            detour_km, detour_min, b_after - b_before, c_insert, n_carried,
            comp_marg)


def _insert_order(order: Order, rider: Rider, now: float, scenario: Scenario,
                  detour_km: float, detour_min: float, b_delay: float) -> None:
    """执行合单：把 C 的取送段插入链中 B 段之前；B 段重算（起点变为 C 顾客）。"""
    s = scenario.rain_severity
    bi = -1
    for i, leg in enumerate(rider.legs):
        if leg.kind in ("deliver", "ins_b") and leg.order.kind == "B":
            bi = i
            break
    assert bi >= 0, "插入位置必须存在 B 段"
    cm_node = order.merchant_node
    cc_node = order.customer_node
    if bi == 0:
        seg_len = rider.seg_duration if rider.seg_duration > 0 else rider.legs[0].duration
        frac = 0.0
        if rider.seg_duration > 0:
            frac = max(0.0, min(1.0, (now - rider.seg_start_time) / rider.seg_duration))
        gone = frac * seg_len
        remain = (1.0 - frac) * seg_len
        km_am = min(gone + gdist(rider.cur_u, cm_node),
                    remain + gdist(rider.cur_v, cm_node))
        a_pos = _current_pos(rider, now)
        origin = a_pos
    else:
        km_am = gdist(rider.legs[bi - 1].end_node, cm_node)
        origin = rider.legs[bi - 1].end_pos
    b_order = rider.legs[bi].order
    km_mc = gdist(cm_node, cc_node)
    km_ccb = gdist(cc_node, b_order.customer_node)
    leg_cm = Leg("ins_cm", order, order.merchant,
                 km_am / V0 * _mult(s, order.u_extra),
                 km_am)
    leg_cm.end_node = cm_node
    leg_cc = Leg("ins_cc", order, order.customer,
                 km_mc / V0 * _mult(s, order.u_deliver),
                 km_mc)
    leg_cc.end_node = cc_node
    # B 段重算：起点变为 C 顾客节点（乘数用 B 的送餐乘数）
    rider.legs[bi] = Leg("ins_b", b_order, b_order.customer,
                         km_ccb / V0 * _mult(s, b_order.u_deliver),
                         km_ccb)
    rider.legs[bi].end_node = b_order.customer_node
    rider.legs.insert(bi, leg_cc)
    rider.legs.insert(bi, leg_cm)
    if bi == 0:
        rider.seg_start_time = now
        rider.seg_start_pos = Point(origin.x, origin.y)
        rider.seg_duration = rider.legs[0].duration
    rider.n_insertions += 1
    rider.n_carried_c += 1
    rider.insert_extra_km += detour_km
    rider.insert_extra_min += detour_min
    order.inserted = True
    order.rider = rider.rider_id
    order.assigned_at = now
    order.insert_b_order_id = b_order.order_id
    order.insert_detour_km = detour_km
    order.insert_detour_min = detour_min
    order.insert_b_delay_min = b_delay


def run_world(orders: list[Order], riders_init: list[Rider], scenario: Scenario, seed: int, *,
              insertion: bool, slack: float, delta: float, alpha: float, m: int,
              detour_cap: float, eta_mode: str = "frozen",
              prep_max: float = PREP_MAX_DEFAULT,
              nc_max: int = NC_MAX_DEFAULT,
              wait_timeout: float = 0.0,
              pool_eligibility: bool = POOL_ELIGIBILITY_DEFAULT,
              patience: float = math.inf,
              supply_a: float = 0.0,
              supply_sigma: float = SUPPLY_SIGMA_DEFAULT,
              supply_lag: float = SUPPLY_LAG_DEFAULT,
              temp_a: float = 0.0,
              temp_window: float = TEMP_WINDOW_DEFAULT,
              n_base: int | None = None,
              priority_fee: float = PRIORITY_FEE_DEFAULT,
              split_rate: float = SPLIT_RATE_DEFAULT,
              opp_cost: float = OPP_COST_DEFAULT,
              stop_eps: float = math.inf,
              predictor_enabled: bool = True,
              fore_lookahead: float = FORE_LOOKAHEAD_DEFAULT,
              pred_min_load: float = PRED_MIN_LOAD_DEFAULT,
              load_lookahead: float = LOAD_LOOKAHEAD_DEFAULT,
              weight_mode: str = LOAD_WEIGHT_MODE_DEFAULT,
              threshold_mode: str = THRESHOLD_MODE_DEFAULT,
              threshold_alpha: float = THRESHOLD_ALPHA_DEFAULT,
              margin_gate: bool = MARGIN_GATE_DEFAULT,
              gate_markup: float = GATE_MARKUP_DEFAULT,
              b_comp_mode: str = B_COMP_MODE_DEFAULT,
              lam_eff: float = 0.0,
              c_shape: float = 1.0,
              peak_a: float = PEAK_A_DEFAULT,
              peak_sigma: float = PEAK_SIGMA_DEFAULT) -> tuple[list[Order], list[Rider]]:
    """跑一个世界；A_DETOUR_CAP=inf 时无拒绝；eta_mode="frozen" 时承诺
    冻结（与 R6 等价），"dynamic" 时骑手链变化即重估 B 承诺。
    wait_timeout>0 时（R16）：C 插入失败进等待池，每次骑手链变化
    按 FIFO 重估；超时未插入则正常指派；WAIT_TIMEOUT=0 与 R13 逐订单
    等价。pool_eligibility=True（默认）时仅"有候选但没过约束"
    （c_saving/b_risk/mixed）的 C 进池，no_candidate 当场放弃直接
    指派；False 时全部失败 C 进池（= R15 语义）。
    supply_a（R20）：可用骑手数日内波动 N(t)=round(n×s(t))，s(t)
    均值 1；在线过滤只作用于接新单（指派/插入候选），进行中链
    不受影响；supply_a=0 恒定（= R19）。
    temp_a（R21）：峰期临时骑手——rider 池含 n_base 基线 + n_temp
    临时骑手；临时骑手只在峰窗口（|t-μ1|<=w 或 |t-μ2|<=w）在线，
    使峰期 online 真超基线；temp_a=0 与 R20 逐订单等价。
    stop_eps（R23）：自适应停止——重估时若 max_saving_pred 增长
    < stop_eps 则放弃等待（指派）；stop_eps=inf 与 R22 逐订单等价。
    margin_gate（R30）：盈亏门槛——插单仅当 fee ≥ 3×绕行km + 边际补偿预测
    （口径 b_comp_mode）；False 与 R29 逐订单等价。
    gate_markup（R31）：加成——门槛要求 margin ≥ μ；μ=0 与 R30 逐订单等价。
    返回 (orders, riders)——骑手对象携带负担统计。"""
    em = _e_mult(scenario.rain_severity)
    riders = [Rider(r.rider_id, Point(r.pos.x, r.pos.y)) for r in riders_init]
    for r, ri in zip(riders, riders_init):
        r.pos_node = ri.pos_node
    for o in orders:
        o.prep_time = o.prep_time * prep_max  # u -> 实际备餐分钟
        o.t_ready = o.arrival + o.prep_time
        o.wait_min = 0.0
    events: list[tuple[float, int, int]] = []
    pool: list[Order] = []   # R16：插入等待池（FIFO）
    seq = 0
    c_s = _supply_setup(supply_a, supply_sigma, supply_lag)

    n_base_r = n_base if n_base is not None else len(riders)
    n_temp = max(0, len(riders) - n_base_r)

    def online(now: float) -> int:
        """可用骑手数（接新单上限）：基线按 R20 的 s(t) 波动，临时骑手
        只在峰窗口在线（R21）；supply_a=0 且 temp_a=0 时恒为 len(riders)。"""
        if supply_a <= 0:
            base_on = n_base_r
        else:
            base_on = max(1, round(n_base_r * _supply_factor(
                now, c_s, supply_a, supply_sigma, supply_lag)))
        temp_on = 0
        if n_temp > 0:
            in_peak = (abs(now - PEAK_MU1) <= temp_window
                       or abs(now - PEAK_MU2) <= temp_window)
            temp_on = n_temp if in_peak else 0
        return min(len(riders), max(1, base_on + temp_on))

    def push(rider: Rider, at: float) -> None:
        nonlocal seq
        heapq.heappush(events, (at, seq, rider.rider_id))
        seq += 1

    def launch(rider: Rider, at: float) -> None:
        rider.seg_start_time = at
        rider.seg_start_pos = Point(rider.pos.x, rider.pos.y)
        rider.seg_duration = rider.legs[0].duration
        rider.cur_u = rider.pos_node
        rider.cur_v = rider.legs[0].end_node
        push(rider, at + rider.seg_duration)

    def try_insert(order: Order, now: float) -> None:
        """插入候选评估/接受/拒绝（R13 C 分支原样抽出；可能被调用多次）。
        每次评估记录近距分析：历次 min_risk_hat / max_saving_pred。"""
        if order.rider >= 0:
            return
        order.insert_attempts += 1
        n_online = online(now)
        candidates = [r for r in riders
                      if r.rider_id < n_online
                      and r.seg_start_pos is not None and r.legs
                      and r.n_carried_c < nc_max
                      and (
                          # 正在送 B（R10 语义：NC=1 时唯一候选类型）
                          (r.legs[0].kind in ("deliver", "ins_b")
                           and r.legs[0].order.kind == "B")
                          or
                          # 合单：正在送已接入的 C，且 B 仍在链上（NC>1 才可能）
                          (r.legs[0].kind == "ins_cc"
                           and any(lg.kind in ("deliver", "ins_b")
                                   and lg.order.kind == "B" for lg in r.legs))
                      )]
        evals = []
        for r in candidates:
            out = _evaluate_insert(seed, order, r, riders, now, scenario,
                                   slack, delta, alpha, m, em, b_comp_mode)
            risk_hat, saving_pred, incr_pred = out[0], out[1], out[2]
            # 近距分析：历次评估的最优值（约束口径）
            order.min_risk_hat = (risk_hat if order.min_risk_hat is None
                                  else min(order.min_risk_hat, risk_hat))
            order.max_saving_pred = (saving_pred if order.max_saving_pred is None
                                     else max(order.max_saving_pred, saving_pred))
            if risk_hat <= alpha and saving_pred >= delta - 1e-12:
                evals.append((incr_pred, r.rider_id, r, out))
        # 平台按预测增量排序询问；A 在期望绕行超阈值时拒绝
        accepted = None
        n_margin_blocked = 0
        n_rider_blocked = 0
        for _, _, r, out in sorted(evals, key=lambda e: (e[0], e[1])):
            detour_min = out[4]
            detour_km = out[3]
            if detour_min > detour_cap:
                riders[r.rider_id].n_refusals += 1
                n_rider_blocked += 1
                continue
            # R22 收入敏感拒绝：收入增量（分成+绕行补偿）< 机会成本
            income = priority_fee * split_rate + DETOUR_FEE * detour_km
            cost = opp_cost * detour_min
            if opp_cost > 0 and income < cost:
                riders[r.rider_id].n_refusals += 1
                order.income_refused = True
                n_rider_blocked += 1
                continue
            # R30 盈亏门槛（R31 加成）：平台只在预测边际 ≥ μ 时插单
            # （μ=0 == R30；μ>0 为安全边际，吸收边际预测的实现噪声）
            if margin_gate:
                margin = priority_fee - DETOUR_FEE * detour_km - out[8]
                if margin < gate_markup - 1e-9:
                    order.margin_refused = True
                    n_margin_blocked += 1
                    continue
            accepted = (r, out)
            break
        if accepted is not None:
            r, out = accepted
            if margin_gate:
                order.insert_margin = priority_fee - DETOUR_FEE * out[3] - out[8]
            _insert_order(order, r, now, scenario, out[3], out[4], out[5])
            order.insert_risk_hat = out[0]
            order.insert_saving_pred = out[1]
            order.insert_incr_pred = out[2]
            order.insert_n_carried_before = out[7]
            order.insert_a_x = _current_pos(r, now).x
            order.insert_a_y = _current_pos(r, now).y
            push(r, now + r.seg_duration)
            if eta_mode == "dynamic":
                _reestimate(riders, now, em)
        elif evals:
            # 有合格候选但全部被拒：R30 区分平台侧（盈亏）与 A 侧（绕行/收入）；
            # 混合情形保守记 rider_refused（A 侧原因存在）
            if n_margin_blocked > 0 and n_rider_blocked == 0:
                order.reject_reason = "margin_refused"
            else:
                order.reject_reason = "rider_refused"
        elif candidates:
            # 无合格候选：约束失败（原因口径与 R4 一致）
            outs = [_evaluate_insert(seed, order, r, riders, now, scenario,
                                     slack, delta, alpha, m, em, b_comp_mode)
                    for r in candidates]
            if all(o[1] < delta - 1e-12 for o in outs):
                order.reject_reason = "c_saving"
            elif all(o[0] > alpha for o in outs):
                order.reject_reason = "b_risk"
            else:
                order.reject_reason = "mixed"
        else:
            order.reject_reason = "no_candidate"

    def assign_order(order: Order, now: float) -> None:
        """正常指派（R13 指派块原样抽出）。"""
        rid = _assign(order, riders, now, em, online)
        order.rider = rid
        order.assigned_at = now
        rider = riders[rid]
        order.eta = _est_delivery(rider, order, now, em)
        order.eta0 = order.eta
        s = scenario.rain_severity
        km_pickup = gdist(rider.pos_node, order.merchant_node)
        km_deliver = gdist(order.merchant_node, order.customer_node)
        leg_p = Leg("pickup", order, order.merchant,
                    km_pickup / V0 * _mult(s, order.u_pickup),
                    km_pickup)
        leg_p.end_node = order.merchant_node
        leg_d = Leg("deliver", order, order.customer,
                    km_deliver / V0 * _mult(s, order.u_deliver),
                    km_deliver)
        leg_d.end_node = order.customer_node
        rider.legs.append(leg_p)
        rider.legs.append(leg_d)
        if rider.seg_start_pos is None and len(rider.legs) == 2:
            launch(rider, now)
        if eta_mode == "dynamic":
            _reestimate(riders, now, em)

    def reeval_pool(now: float) -> None:
        """R15：等待池重估（FIFO，每 C 每轮至多一次）。先驱逐到期者，
        再对剩余 C 重估插入；pass 内前面的插入对后面的 C 可见。
        """
        if not pool:
            return
        i = 0
        while i < len(pool):
            o = pool[i]
            if o.rider >= 0:
                pool.pop(i)
                continue
            if now >= o.patience_at - 1e-12:
                # 耐心到期（R17）：顾客取消订单（不指派不送达）
                o.cancelled = True
                pool.pop(i)
                continue
            if now >= o.timeout_at - 1e-12:
                # 超时：正常指派（不再等待）
                assign_order(o, now)
                pool.pop(i)
                continue
            try_insert(o, now)
            if o.rider >= 0:
                pool.pop(i)
                continue
            # R23 自适应停止：saving 增长 <= stop_eps（默认 0 = 不再增长）则放弃等待；
            # stop_eps=inf 时禁用（= R22 语义）
            new_max = o.max_saving_pred if o.max_saving_pred is not None else -math.inf
            stop_now = False
            if stop_eps < math.inf and o.prev_max_saving is not None \
                    and new_max - o.prev_max_saving <= stop_eps:
                # R24 前瞻预测器：眼前无改善时，若预测未来视野内有
                # 骑手释放且顺路 → 继续等待（保留未来插入期权）；
                # 预测无机会才真正放弃。
                # R25 负载感知：当前 load=在途订单/在线骑手 >= 阈值
                # 才启用预测器（低载关闭，避免白等）。
                # R26 需求前瞻：当前负载不足时，若预测 now+LOAD_LOOKAHEAD
                # 时刻的未来负载 >= 阈值（即将变忙），也启用预测器——
                # 低载但将入高峰的世界提前开，高载将回落的世界不误开
                # （LOAD_LOOKAHEAD=0 时未来门槛永不触发 == R25）。
                # R28 阈值优化（P13）：threshold_mode="state" 时阈值随**在线骑手
                # 占比**动态调整（_effective_threshold；不用 L_now 自身作状态，
                # 避免与判据恒等）——骑手越少阈值越高（更严）。"fixed" == R27。
                pred_on = predictor_enabled
                if pred_on:
                    load_now = _current_load(riders, online(now),
                                             now=now, weight_mode=weight_mode)
                    thr_eff = _effective_threshold(
                        load_now, online(now), n_base_r, pred_min_load,
                        threshold_mode, threshold_alpha)
                    pred_on = load_now >= thr_eff
                    if not pred_on and load_lookahead > 0:
                        # 当前在途订单数（_current_load 的分子，存量）
                        in_flight_now = sum(len(r.legs)
                                            for r in riders[:online(now)])
                        load_future = _projected_load(
                            now + load_lookahead, in_flight_now,
                            lam_eff, c_shape, peak_a, peak_sigma,
                            load_lookahead, online(now + load_lookahead))
                        pred_on = load_future >= thr_eff
                if pred_on and _forecast_future_candidate(
                        o, riders, now, fore_lookahead, PRED_NEIGHBOR_KM,
                        online(now)):
                    o.fw_waited = True
                    o.fw_forecast_hits += 1
                    # 保留期权：不放弃，更新基线继续等
                    o.prev_max_saving = new_max
                    i += 1
                    continue
                stop_now = True
            if stop_now:
                assign_order(o, now)
                pool.pop(i)
                continue
            o.prev_max_saving = new_max
            i += 1

    def finalize_leg(rider: Rider, at: float) -> None:
        leg = rider.legs.pop(0)
        rider.pos = leg.end_pos
        rider.pos_node = leg.end_node
        rider.km_total += leg.km
        rider.min_busy += leg.duration
        o = leg.order
        o.legs.append({"kind": leg.kind, "start": rider.seg_start_time,
                       "duration": leg.duration, "km": leg.km})
        if leg.kind in ("pickup", "ins_cm"):
            if o.t_ready > at + 1e-9:
                # 等餐（R9）：骑手在商家等待，餐好事件触发取餐完成
                rider.waiting_order = o
                rider.wait_start = at
                rider.seg_start_pos = None
                rider.seg_duration = 0.0
                push(rider, o.t_ready)
                return
            o.pickup_done = at
        if leg.kind in ("deliver", "ins_cc", "ins_b"):
            o.delivered_at = at
        if leg.kind == "ins_cc":
            rider.n_carried_c = max(0, rider.n_carried_c - 1)
        rider.seg_start_pos = None
        rider.seg_duration = 0.0
        if rider.legs:
            launch(rider, at)

    order_idx = 0
    now = 0.0
    while order_idx < len(orders) or events or pool:
        next_arrival = orders[order_idx].arrival if order_idx < len(orders) else math.inf
        next_done = events[0][0] if events else math.inf
        next_deadline = min((min(o.timeout_at, o.patience_at) for o in pool),
                           default=math.inf)
        if next_arrival <= next_done and next_arrival <= next_deadline:
            now = next_arrival
            order = orders[order_idx]
            order_idx += 1
            if insertion and order.kind == "C":
                try_insert(order, now)
                if order.rider < 0 and wait_timeout > 0:
                    # R16：进池资格——只有"有候选但没过约束"的 C 进池；
                    # no_candidate 当场放弃直接指派（低载世界白等的 C 不再进池）。
                    # pool_eligibility=False 时全部失败 C 进池（= R15 语义）。
                    if pool_eligibility and order.reject_reason == "no_candidate":
                        pass
                    else:
                        order.wait_insert = True
                        order.timeout_at = now + wait_timeout
                        order.patience_at = (now + patience
                                             if patience < math.inf else math.inf)
                        order.entry_reason = order.reject_reason
                        pool.append(order)
                        continue
            if order.rider < 0:
                assign_order(order, now)
            # 本事件改变了骑手链（指派/插单）→ 重估等待池
            if insertion and pool:
                reeval_pool(now)
            continue
        if next_deadline <= next_done:
            # 池到期（R17 双期限）：耐心到期 → 取消；超时 → 指派
            now = next_deadline
            for o in [x for x in pool
                      if now >= min(x.timeout_at, x.patience_at) - 1e-12]:
                if o.rider < 0:
                    if now >= o.patience_at - 1e-12:
                        o.cancelled = True
                    else:
                        assign_order(o, now)
            pool = [o for o in pool if o.rider < 0
                    and now < min(o.timeout_at, o.patience_at) - 1e-12]
            if insertion and pool:
                reeval_pool(now)
            continue
        now = next_done
        _, _, rider_id = heapq.heappop(events)
        rider = riders[rider_id]
        if rider.waiting_order is not None:
            # 等餐完成（R9）：餐已好，取餐完成
            o = rider.waiting_order
            rider.waiting_order = None
            o.wait_min = now - rider.wait_start
            o.pickup_done = now
            rider.seg_start_pos = None
            rider.seg_duration = 0.0
            if rider.legs:
                launch(rider, now)
            if insertion and pool:
                reeval_pool(now)
            continue
        if not rider.legs or rider.seg_start_pos is None:
            continue
        if abs(rider.seg_start_time + rider.seg_duration - now) > 1e-6:
            continue
        finalize_leg(rider, now)
        if insertion and pool:
            reeval_pool(now)
    return orders, riders


def _summary(orders: list[Order], slack: float) -> dict:
    b_orders = [o for o in orders if o.kind == "B" and o.delivered_at < math.inf]
    b_all = [o for o in orders if o.kind == "B"]
    c_all = [o for o in orders if o.kind == "C"]
    durations = [o.delivered_at - o.arrival for o in orders if o.delivered_at < math.inf]
    return {
        "n_orders": len(orders), "n_b": len(b_orders), "n_c": len(c_all),
        "b_risk": (sum(1 for o in b_orders if o.delivered_at > o.eta + slack) / len(b_orders)
                   if b_orders else 0.0),
        "b_eta0_risk": (sum(1 for o in b_orders if o.delivered_at > o.eta0 + slack) / len(b_orders)
                        if b_orders else 0.0),
        "promise_deferral_mean": (sum(o.deferrals for o in b_all) / len(b_all) if b_all else 0.0),
        "promise_defer_min_mean": (sum(o.defer_min for o in b_all) / len(b_all) if b_all else 0.0),
        "wait_mean": (sum(o.wait_min for o in orders if o.delivered_at < math.inf)
                      / sum(1 for o in orders if o.delivered_at < math.inf) if orders else 0.0),
        "sys_total_mean": sum(durations) / len(durations) if durations else 0.0,
        "sys_total_p95": _percentile(durations, 0.95) if durations else 0.0,
        "sys_total_p99": _percentile(durations, 0.99) if durations else 0.0,
        "n_inserted": sum(1 for o in c_all if o.inserted),
        "n_refused": sum(1 for o in c_all if o.reject_reason == "rider_refused"),
        "n_margin_refused": sum(1 for o in c_all if o.margin_refused),
        "insert_margin_mean": (
            sum(o.insert_margin for o in c_all if o.inserted and o.insert_margin is not None)
            / sum(1 for o in c_all if o.inserted and o.insert_margin is not None)
            if any(o.inserted and o.insert_margin is not None for o in c_all) else 0.0),
        "n_c_cancelled": sum(1 for o in c_all if o.cancelled),
        "c_cancel_rate": (sum(1 for o in c_all if o.cancelled) / len(c_all)
                          if c_all else 0.0),
        "c_windowed_cancel_rate": (sum(1 for o in c_all if o.cancelled)
                                   / sum(1 for o in c_all if o.wait_insert)
                                   if any(o.wait_insert for o in c_all) else 0.0),
        "n_c_windowed": sum(1 for o in c_all if o.wait_insert),
        "c_windowed_insert_rate": (sum(1 for o in c_all if o.wait_insert and o.inserted)
                                   / sum(1 for o in c_all if o.wait_insert)
                                   if any(o.wait_insert for o in c_all) else 0.0),
        "c_nearmiss_brisk_min_mean": (
            sum(o.min_risk_hat for o in c_all
                if not o.inserted and o.min_risk_hat is not None)
            / sum(1 for o in c_all if not o.inserted and o.min_risk_hat is not None)
            if any(not o.inserted and o.min_risk_hat is not None for o in c_all) else 0.0),
        "c_nearmiss_saving_max_mean": (
            sum(o.max_saving_pred for o in c_all
                if not o.inserted and o.max_saving_pred is not None)
            / sum(1 for o in c_all if not o.inserted and o.max_saving_pred is not None)
            if any(not o.inserted and o.max_saving_pred is not None for o in c_all) else 0.0),
    }


def _rider_summary(riders: list[Rider]) -> dict:
    km = [r.km_total for r in riders]
    busy = [r.min_busy for r in riders]
    extra_km = [r.insert_extra_km for r in riders if r.n_insertions > 0]
    extra_min = [r.insert_extra_min for r in riders if r.n_insertions > 0]
    return {
        "rider_km_mean": sum(km) / len(km) if km else 0.0,
        "rider_km_p95": _percentile(km, 0.95),
        "rider_min_mean": sum(busy) / len(busy) if busy else 0.0,
        "rider_min_p95": _percentile(busy, 0.95),
        "n_inserted_riders": len(extra_km),
        "insert_extra_km_p50": _percentile(extra_km, 0.50),
        "insert_extra_km_p95": _percentile(extra_km, 0.95),
        "insert_extra_min_p50": _percentile(extra_min, 0.50),
        "insert_extra_min_p95": _percentile(extra_min, 0.95),
        "n_refusals_total": sum(r.n_refusals for r in riders),
    }


def run_scenario(*, scenario: Scenario = SCENARIOS[0], seed: int = 20260909,
                 n_riders: int = N_RIDERS, slack: float = SLACK, delta: float = 1.0,
                 alpha: float = 0.10, m: int = M_DEFAULT,
                 detour_cap: float = A_DETOUR_CAP_DEFAULT,
                 eta_mode: str = "dynamic",
                 prep_max: float = PREP_MAX_DEFAULT,
                 demand_rain: float = DEMAND_RAIN_DEFAULT,
                 supply_rain: float = SUPPLY_RAIN_DEFAULT,
                 nc_max: int = NC_MAX_DEFAULT,
                 priority_fee: float = PRIORITY_FEE_DEFAULT,
                 elasticity: float = DEMAND_ELASTICITY_DEFAULT,
                 wait_timeout: float = WAIT_TIMEOUT_DEFAULT,
                 pool_eligibility: bool = POOL_ELIGIBILITY_DEFAULT,
                 patience: float = PATIENCE_DEFAULT,
                 topo: str = "radial",
                 peak_a: float = PEAK_A_DEFAULT,
                 peak_sigma: float = PEAK_SIGMA_DEFAULT,
                 supply_a: float = SUPPLY_A_DEFAULT,
                 supply_sigma: float = SUPPLY_SIGMA_DEFAULT,
                 supply_lag: float = SUPPLY_LAG_DEFAULT,
                 temp_a: float = TEMP_A_DEFAULT,
                 temp_window: float = TEMP_WINDOW_DEFAULT,
                 split_rate: float = SPLIT_RATE_DEFAULT,
                 opp_cost: float = OPP_COST_DEFAULT,
                 stop_eps: float = STOP_EPS_DEFAULT,
                 predictor_enabled: bool = PREDICTOR_ENABLED_DEFAULT,
                 fore_lookahead: float = FORE_LOOKAHEAD_DEFAULT,
                 pred_min_load: float = PRED_MIN_LOAD_DEFAULT,
                 load_lookahead: float = LOAD_LOOKAHEAD_DEFAULT,
                 weight_mode: str = LOAD_WEIGHT_MODE_DEFAULT,
                 threshold_mode: str = THRESHOLD_MODE_DEFAULT,
                 threshold_alpha: float = THRESHOLD_ALPHA_DEFAULT,
                 margin_gate: bool = MARGIN_GATE_DEFAULT,
                 gate_markup: float = GATE_MARKUP_DEFAULT,
                 b_comp_mode: str = B_COMP_MODE_DEFAULT,
                 demand_mode: str = DEMAND_MODE_DEFAULT,
                 wtp_mu: float | None = None) -> dict:
    if slack <= 0 or delta < 0 or not 0 <= alpha <= 1 or m < 2 or detour_cap <= 0:
        raise ValueError("参数越界")
    if eta_mode not in ETA_MODES:
        raise ValueError(f"eta_mode must be in {ETA_MODES}")
    if demand_rain <= -1 or supply_rain < 0 or supply_rain >= 1:
        raise ValueError("demand_rain > -1, 0 <= supply_rain < 1")
    if wait_timeout < 0:
        raise ValueError("wait_timeout >= 0")
    if patience <= 0:
        raise ValueError("patience > 0")
    if topo not in TOPO_MODES:
        raise ValueError(f"topo must be in {TOPO_MODES}")
    if demand_mode not in DEMAND_MODES:
        raise ValueError(f"demand_mode must be in {DEMAND_MODES}")
    global _G
    _G = generate_street_network(topo, _derived(seed, "roadnet").randrange(0, 1 << 30))
    sev = scenario.rain_severity
    lam_eff = scenario.lam * (1.0 + demand_rain * sev)
    # R26：需求曲线归一化系数 c（λ(t) = lam_eff·c·_shape(t)），供未来负载投影
    c_shape, _lm = _profile_setup(lam_eff, peak_a, peak_sigma)
    n_eff = max(1, round(n_riders * (1.0 - supply_rain * sev)))
    orders_b = generate_orders(scenario, seed, lam=lam_eff,
                                priority_fee=priority_fee, elasticity=elasticity,
                                peak_a=peak_a, peak_sigma=peak_sigma,
                                demand_mode=demand_mode, wtp_mu=wtp_mu)
    orders_t = generate_orders(scenario, seed, lam=lam_eff,
                                priority_fee=priority_fee, elasticity=elasticity,
                                peak_a=peak_a, peak_sigma=peak_sigma,
                                demand_mode=demand_mode, wtp_mu=wtp_mu)
    n_temp_riders = round(n_eff * temp_a)
    riders = generate_riders(n_eff + n_temp_riders, seed)
    baseline, _ = run_world(orders_b, riders, scenario, seed,
                            insertion=False, slack=slack, delta=delta, alpha=alpha, m=m,
                            detour_cap=detour_cap, eta_mode=eta_mode, prep_max=prep_max,
                            nc_max=nc_max, wait_timeout=wait_timeout,
                            pool_eligibility=pool_eligibility,
                            patience=patience,
                            supply_a=supply_a, supply_sigma=supply_sigma,
                            supply_lag=supply_lag,
                            temp_a=temp_a, temp_window=temp_window,
                            n_base=n_eff,
                            priority_fee=priority_fee, split_rate=split_rate,
                            opp_cost=opp_cost, stop_eps=stop_eps,
                            predictor_enabled=predictor_enabled,
                            fore_lookahead=fore_lookahead,
                            pred_min_load=pred_min_load,
                            load_lookahead=load_lookahead,
                            weight_mode=weight_mode,
                            threshold_mode=threshold_mode,
                            threshold_alpha=threshold_alpha,
                            margin_gate=margin_gate, gate_markup=gate_markup,
                            b_comp_mode=b_comp_mode,
                            lam_eff=lam_eff, c_shape=c_shape,
                            peak_a=peak_a, peak_sigma=peak_sigma)
    riders_t = generate_riders(n_eff + n_temp_riders, seed)
    treatment, riders_t = run_world(orders_t, riders_t, scenario, seed,
                                    insertion=True, slack=slack, delta=delta, alpha=alpha, m=m,
                                    detour_cap=detour_cap, eta_mode=eta_mode, prep_max=prep_max,
                                    nc_max=nc_max, wait_timeout=wait_timeout,
                                    pool_eligibility=pool_eligibility,
                                    patience=patience,
                                    supply_a=supply_a, supply_sigma=supply_sigma,
                                    supply_lag=supply_lag,
                                    temp_a=temp_a, temp_window=temp_window,
                                    n_base=n_eff,
                                    priority_fee=priority_fee, split_rate=split_rate,
                                    opp_cost=opp_cost, stop_eps=stop_eps,
                                    predictor_enabled=predictor_enabled,
                                    fore_lookahead=fore_lookahead,
                                    pred_min_load=pred_min_load,
                                    load_lookahead=load_lookahead,
                                    weight_mode=weight_mode,
                                    threshold_mode=threshold_mode,
                                    threshold_alpha=threshold_alpha,
                                    margin_gate=margin_gate, gate_markup=gate_markup,
                                    b_comp_mode=b_comp_mode,
                                    lam_eff=lam_eff, c_shape=c_shape,
                                    peak_a=peak_a, peak_sigma=peak_sigma)
    b_by_id = {o.order_id: o for o in baseline}
    rows = []
    for o in treatment:
        bo = b_by_id[o.order_id]
        rows.append({
            "order_id": o.order_id, "kind": o.kind, "arrival": o.arrival,
            "merchant_x": o.merchant.x, "merchant_y": o.merchant.y,
            "customer_x": o.customer.x, "customer_y": o.customer.y,
            "merchant_node": o.merchant_node, "customer_node": o.customer_node,
            "eta": o.eta, "eta0": o.eta0,
            "deferrals": o.deferrals, "defer_min": o.defer_min,
            "prep_time": o.prep_time, "t_ready": o.t_ready, "wait_min": o.wait_min,
            "rider": o.rider, "assigned_at": o.assigned_at,
            "pickup_done": o.pickup_done, "delivered_at": o.delivered_at,
            "inserted": o.inserted, "reject_reason": o.reject_reason,
            "wait_insert": o.wait_insert, "timeout_at": o.timeout_at,
            "insert_attempts": o.insert_attempts,
            "min_risk_hat": o.min_risk_hat, "max_saving_pred": o.max_saving_pred,
            "entry_reason": o.entry_reason,
            "patience_at": o.patience_at, "cancelled": o.cancelled,
            "income_refused": o.income_refused,
            "margin_refused": o.margin_refused,
            "insert_margin": o.insert_margin,
            "wtp": o.wtp,
            "prev_max_saving": o.prev_max_saving,
            "insert_risk_hat": o.insert_risk_hat,
            "insert_saving_pred": o.insert_saving_pred,
            "insert_incr_pred": o.insert_incr_pred,
            "insert_a_x": o.insert_a_x,
            "insert_a_y": o.insert_a_y,
            "insert_detour_km": o.insert_detour_km,
            "insert_detour_min": o.insert_detour_min,
            "insert_n_carried_before": o.insert_n_carried_before,
            "insert_b_delay_min": o.insert_b_delay_min,
            "insert_b_order_id": o.insert_b_order_id,
            "baseline_delivered": bo.delivered_at,
            "legs": o.legs,
        })
    sb, st = _summary(baseline, slack), _summary(treatment, slack)
    c_speedups = [rows[i]["baseline_delivered"] - rows[i]["delivered_at"]
                  for i, o in enumerate(treatment) if o.kind == "C" and o.delivered_at < math.inf
                  and rows[i]["baseline_delivered"] < math.inf]
    inserted_orders = [o for o in treatment if o.kind == "C" and o.inserted]
    unfulfilled = sum(1 for o in inserted_orders
                      if b_by_id[o.order_id].delivered_at - o.delivered_at < delta) / len(inserted_orders) \
        if inserted_orders else 0.0
    summary = {
        "scenario": scenario.name, "seed": seed, "n_riders": n_riders,
        "slack": slack, "delta": delta, "alpha": alpha, "m": m, "detour_cap": detour_cap,
        "eta_mode": eta_mode, "prep_max": prep_max, "wait_timeout": wait_timeout,
        "pool_eligibility": pool_eligibility, "patience": patience, "topo": topo,
        "peak_a": peak_a, "peak_sigma": peak_sigma,
        "supply_a": supply_a, "supply_sigma": supply_sigma,
        "supply_lag": supply_lag, "temp_a": temp_a, "temp_window": temp_window,
        "n_temp_riders": n_temp_riders,
        "split_rate": split_rate, "opp_cost": opp_cost, "stop_eps": stop_eps,
        "margin_gate": margin_gate, "gate_markup": gate_markup,
        "b_comp_mode": b_comp_mode,
        "demand_mode": demand_mode,
        "wtp_mu": (WTP_MU_DEFAULT if wtp_mu is None else wtp_mu),
        "lambda": scenario.lam, "lam_eff": lam_eff, "n_eff": n_eff,
        "demand_rain": demand_rain, "supply_rain": supply_rain,
        "nc_max": nc_max,
        "priority_fee": priority_fee,
        "graph_n_nodes": len(_G.nodes), "graph_n_edges": len(_G.edges),
        "graph_avg_degree": 2.0 * len(_G.edges) / len(_G.nodes) if _G.nodes else 0.0,
        "graph_betweenness": _G.betweenness,
        "elasticity": elasticity,
        "baseline": sb, "treatment": st,
        "insertion_rate": st["n_inserted"] / st["n_c"] if st["n_c"] else 0.0,
        "refusal_rate": st["n_refused"] / st["n_c"] if st["n_c"] else 0.0,
        "b_eta0_risk_treat": st["b_eta0_risk"],
        "promise_deferral_mean": st["promise_deferral_mean"],
        "promise_defer_min_mean": st["promise_defer_min_mean"],
        "c_speedup_mean": sum(c_speedups) / len(c_speedups) if c_speedups else 0.0,
        "c_unfulfilled_rate": unfulfilled,
        "sys_total_delta": st["sys_total_mean"] - sb["sys_total_mean"],
        "b_risk_delta": st["b_risk"] - sb["b_risk"],
        "platform_profit": (
            priority_fee * sum(1 for o in treatment if o.kind == "C" and o.inserted)
            - DETOUR_FEE * sum(o.insert_detour_km for o in treatment
                               if o.kind == "C" and o.inserted and o.insert_detour_km)
            - _b_comp_cost(treatment, slack, B_COMP, b_comp_mode)
        ),
        "n_applied": sum(1 for o in treatment if o.kind == "C"),
        "n_fw_waited": sum(1 for o in treatment if o.kind == "C" and o.fw_waited),
        "n_fw_forecast_hits": sum(o.fw_forecast_hits
                                  for o in treatment if o.kind == "C"),
        "rider": _rider_summary(riders_t),
    }
    return {
        "model_spec_id": "r32-wtp-demand-1.0",
        "scenario": scenario.name, "seed": seed, "n_riders": n_riders,
        "draw_fingerprint": _fingerprint(orders_b, scenario, seed),
        "orders": rows,
        "summary": summary,
    }


def simulate_all(**kwargs: object) -> dict[str, object]:
    return {
        "metadata": {
            "model": "system flow + burden + refusal + dynamic ETA + prep + elasticity + batching + pricing + road network + event-triggered reevaluation",
            "common_random_numbers": "order-level (same as R4)",
            "event_reeval": "C 插入失败进等待池，每次骑手链变化 FIFO 重估，WAIT_TIMEOUT 超时后指派（0 = R13）",
            "patience": "R17：池内等待超过 PATIENCE 则取消订单（>= WAIT_TIMEOUT = R16）",
            "topo": "R18：路网拓扑 rgg/grid/radial（topo=rgg == R17）",
            "daily_demand": "R19：非齐次泊松双峰（peak_a=0 == R17 逐订单等价）",
            "supply_rhythm": "R20：供给日内波动 N(t)=round(n×s(t))（supply_a=0 == R19）",
            "surge_capacity": "R21：峰期临时骑手 n_temp（temp_a=0 == R20）",
            "rider_income": "R22：收入敏感拒绝（opp_cost=0 == R21）",
            "matching_timing": "R23：自适应停止（saving 不增长即停；stop_eps=inf == R22）",
            "forward_waiting": "R24：前瞻预测器——眼前无改善时预测未来骑手释放是否顺路，有则继续等待（predictor_enabled=False == R23 stop_eps=0）",
            "load_aware": "R25：负载感知——load=在途订单/在线骑手 < PRED_MIN_LOAD 时关闭预测器（修 R24 低载代价；=0 恒开==R24，=inf 恒关==R23）",
            "future_load": "R26：需求前瞻——当前负载不足但未来负载（now+LOAD_LOOKAHEAD 的 λ/online）>= 阈值时也开启预测器（0 不预测==R25）",
            "time_weighted": "R27：剩余时间加权负载——load=总剩余配送时间/在线骑手（count=在途订单/在线，== R25/R26）",
            "threshold_opt": "R28：阈值优化——state 模式 θ_eff=θ_base×(L_now/L_ref)^α 状态依赖阈值（fixed==R27 原样）",
            "dynamic_comp": "R29：动态 B 补偿——B_COMP×(B实际延误/slack)，机制设计补偿=真实延误成本（fixed==R12/R28）",
            "margin_gate": "R30：盈亏门槛——插单仅当 fee ≥ 3×绕行km + 边际补偿预测（口径=b_comp_mode；False==R29）",
            "gate_markup": "R31：门槛加成——要求 margin ≥ μ 才插单（安全边际吸收预测噪声；μ=0==R30）",
            "demand_mode": "R32：需求内生化——wtp=订单级支付意愿 w=−μ·ln(1−u)，申请 iff w≥fee（μ 校准使 fee=FEE_REF 申请率=P_PRIORITY；power==R31）",
            "metrics": {
                "B": "delivered_at > ETA + SLACK",
                "C": "speedup = baseline_delivered - treatment_delivered",
                "A": "km_total, min_busy, insert_extra_km/min (recorded burden)",
                "refusal": "A refuses insertion when expected detour > detour_cap",
            },
            "r4": "same world with detour_cap=inf (must match exactly)",
        },
        "results": [run_scenario(scenario=scenario, **kwargs) for scenario in SCENARIOS],
    }


def _write_csv(path: str, results: list[dict]) -> None:
    output = Path(path)
    with NamedTemporaryFile("w", newline="", encoding="utf-8", dir=output.parent,
                            prefix=".r6-sim-", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=[k for k in results[0]["orders"][0] if k != "legs"])
        writer.writeheader()
        for result in results:
            for row in result["orders"]:
                writer.writerow({k: v for k, v in row.items() if k != "legs"})
    temporary.replace(output)


def _self_check() -> None:
    # 图自检：连通、D 对称、D[u][u]=0、欧氏下界、三角不等式抽查
    g = generate_road_network(_derived(7, "roadnet").randrange(0, 1 << 30))
    n = len(g.nodes)
    assert n >= 10, f"路网节点过少: {n}"
    for u in range(n):
        assert g.D[u][u] == 0.0
        for v in range(n):
            assert abs(g.D[u][v] - g.D[v][u]) < 1e-9, "D 不对称"
            assert g.D[u][v] < math.inf, "路网不连通"
            if u != v:
                # 图距离 >= 欧氏（三角不等式）
                assert g.D[u][v] >= g.nodes[u].dist(g.nodes[v]) - 1e-9, "图距离小于欧氏"
    for u in range(n):
        for v in range(n):
            for w in range(n):
                if g.D[u][v] > g.D[u][w] + g.D[w][v] + 1e-6:
                    raise AssertionError("三角不等式被违反")
    # 拓扑统计（[O]）：介数基尼——grid < rgg < radial（强枢纽）
    def _gini(vals):
        vals = sorted(vals)
        nn = len(vals)
        if nn == 0:
            return 0.0
        cum = sum((2 * (i + 1) - nn - 1) * v for i, v in enumerate(vals))
        mean = sum(vals) / nn
        return cum / (nn * nn * mean) if mean > 0 else 0.0
    topo_stats = {}
    for topo in TOPO_MODES:
        g = generate_street_network(topo, 1047512493)
        topo_stats[topo] = g
        assert len(g.nodes) >= 10, f"{topo} 节点过少"
        for u in range(len(g.nodes)):
            assert g.D[u][u] == 0.0
            for v in range(len(g.nodes)):
                assert abs(g.D[u][v] - g.D[v][u]) < 1e-9, f"{topo} D 不对称"
                assert g.D[u][v] < math.inf, f"{topo} 不连通"
    gini_rgg = _gini(list(topo_stats["rgg"].betweenness))
    gini_grid = _gini(list(topo_stats["grid"].betweenness))
    gini_radial = _gini(list(topo_stats["radial"].betweenness))
    assert gini_grid < gini_rgg < gini_radial,         f"拓扑异质性阶梯被破坏: grid={gini_grid:.3f} rgg={gini_rgg:.3f} radial={gini_radial:.3f}"
    maxmean_radial = max(topo_stats["radial"].betweenness) / (
        sum(topo_stats["radial"].betweenness) / len(topo_stats["radial"].betweenness))
    assert maxmean_radial > 5.0, f"radial 中心枢纽不明显: {maxmean_radial:.1f}"
    # 机制：跑一个小世界 + 池语义 + 资格规则 + 近距日志（默认 topo=radial）
    global _G
    _G = generate_street_network("radial", _derived(7, "roadnet").randrange(0, 1 << 30))
    r = run_scenario(scenario=SCENARIOS[2], seed=7, n_riders=8, m=30, detour_cap=1e18,
                     eta_mode="dynamic", prep_max=0.0, demand_rain=0.0, supply_rain=0.0,
                     nc_max=1, priority_fee=5.0, elasticity=1.0, wait_timeout=6.0,
                     patience=4.0, topo="radial", peak_a=2.0, peak_sigma=30.0,
                     supply_a=2.0, supply_sigma=30.0, supply_lag=0.0,
                     temp_a=0.5, temp_window=30.0, split_rate=0.5, opp_cost=0.4,
                     stop_eps=0.0)
    sm = r["summary"]
    assert sm["graph_n_nodes"] == len(_G.nodes)
    assert sm["topo"] == "radial"
    assert abs(sm["peak_a"] - 2.0) < 1e-12
    assert abs(sm["supply_a"] - 2.0) < 1e-12
    assert abs(sm["temp_a"] - 0.5) < 1e-12
    # 峰期增援：峰窗口在线 > 谷期在线（R21 语义）
    n_eff_w = sm["n_eff"]
    n_temp_w = sm["n_temp_riders"]
    assert n_temp_w == round(n_eff_w * 0.5), "n_temp 计算不符"
    # 供给形状：均值守恒 + 峰期在线 > 谷期在线（理论）
    c_s = _supply_setup(2.0, 30.0, 0.0)
    steps, dt = 2401, 240.0 / 2400
    sup_mean = sum(c_s * _supply_shape_raw(i * dt, 2.0, 30.0, 0.0,
                                           PEAK_MU1, PEAK_MU2) for i in range(steps)) * dt / 240.0
    assert abs(sup_mean - 1.0) < 1e-6, f"供给均值守恒破坏: {sup_mean:.8f}"
    n70 = round(12 * c_s * _supply_shape_raw(70.0, 2.0, 30.0, 0.0, PEAK_MU1, PEAK_MU2))
    n120 = round(12 * c_s * _supply_shape_raw(120.0, 2.0, 30.0, 0.0, PEAK_MU1, PEAK_MU2))
    assert n70 > n120, f"供给峰谷未成立: 峰期{n70} 谷期{n120}"
    # 均值守恒：shape 均值 = 1（λ 均值 = lam_base）
    c, _lm = _profile_setup(0.4, 2.0, 30.0)
    steps, dt = 2401, 240.0 / 2400
    shape_mean = sum(c * _shape(i * dt, 2.0, 30.0) for i in range(steps)) * dt / 240.0
    assert abs(shape_mean - 1.0) < 1e-6, f"均值守恒破坏: {shape_mean:.8f}"
    # thinning 正确性：聚合 10 seed 测峰谷密度（峰区 > 谷区）
    _G = generate_street_network("radial", _derived(7, "roadnet").randrange(0, 1 << 30))
    peak_n = valley_n = 0
    for sd in range(7, 17):
        for o in generate_orders(SCENARIOS[5], sd, lam=0.4,
                                 peak_a=2.0, peak_sigma=30.0):
            t = o.arrival
            in_peak = (PEAK_MU1 - PEAK_SIGMA_DEFAULT <= t <= PEAK_MU1 + PEAK_SIGMA_DEFAULT
                       or PEAK_MU2 - PEAK_SIGMA_DEFAULT <= t <= PEAK_MU2 + PEAK_SIGMA_DEFAULT)
            in_valley = (PEAK_MU1 + PEAK_SIGMA_DEFAULT <= t <= PEAK_MU2 - PEAK_SIGMA_DEFAULT)
            if in_peak:
                peak_n += 1
            elif in_valley:
                valley_n += 1
    d_peak = peak_n / (4 * PEAK_SIGMA_DEFAULT * 10)
    d_valley = valley_n / ((PEAK_MU2 - PEAK_MU1 - 2 * PEAK_SIGMA_DEFAULT) * 10)
    assert d_peak > d_valley,         f"峰谷密度未成立: peak={d_peak:.3f} valley={d_valley:.3f}"
    assert abs(sm["wait_timeout"] - 6.0) < 1e-12
    assert abs(sm["patience"] - 4.0) < 1e-12
    assert sm["pool_eligibility"] is True
    n_cancelled = 0
    for row in r["orders"]:
        if row["delivered_at"] < 1e12:
            assert row["delivered_at"] >= row["arrival"] - 1e-9
        if row["kind"] == "C":
            assert row["insert_attempts"] >= 1, "C 必须至少评估一次"
            if row["wait_insert"]:
                assert abs(row["timeout_at"] - (row["arrival"] + 6.0)) < 1e-6, "超时时刻不符"
                assert abs(row["patience_at"] - (row["arrival"] + 4.0)) < 1e-6, "耐心时刻不符"
                # R16 资格规则：进池的 C 第一次评估原因必非 no_candidate
                assert row["entry_reason"] is not None \
                    and row["entry_reason"] != "no_candidate", "资格规则被违反"
                if row["cancelled"]:
                    # R17：取消 = 未插入、未指派、未送达
                    n_cancelled += 1
                    assert not row["inserted"], "取消的 C 不应被插入"
                    assert row["assigned_at"] >= 1e12, "取消的 C 不应被指派"
                    assert row["delivered_at"] >= 1e12, "取消的 C 不应送达"
                elif row["inserted"]:
                    assert row["assigned_at"] <= row["timeout_at"] + 1e-6, "插入应在超时前"
                else:
                    # R23：未插入的最迟在超时指派（自适应停止可提前）
                    assert row["assigned_at"] <= row["timeout_at"] + 1e-6, "未插入应在超时前指派"
            else:
                assert row["insert_attempts"] == 1, "非等待池 C 只评估一次"
                if row["reject_reason"] == "no_candidate":
                    assert row["entry_reason"] is None, "no_candidate 不应有 entry_reason"
    assert sm["treatment"]["n_c_cancelled"] == n_cancelled, "n_c_cancelled 与行级不一致"
    # 近距日志一致性：单次评估（未进池）的 C 上，
    # c_saving ⟹ max_saving_pred < delta；b_risk ⟹ min_risk_hat > alpha
    # （多次评估的 C：reject_reason 来自最后一次，历次最优值无简单蕴含）
    for row in r["orders"]:
        if row["kind"] == "C" and not row["inserted"] and row["insert_attempts"] == 1:
            if row["reject_reason"] == "c_saving":
                assert row["max_saving_pred"] is not None \
                    and row["max_saving_pred"] < 1.0 - 1e-12, "c_saving 近距日志矛盾"
            elif row["reject_reason"] == "b_risk":
                assert row["min_risk_hat"] is not None \
                    and row["min_risk_hat"] > 0.10 + 1e-12, "b_risk 近距日志矛盾"
        if row["kind"] == "C" and not row["inserted"]:
            if row["max_saving_pred"] is not None:
                assert math.isfinite(row["max_saving_pred"])
            if row["min_risk_hat"] is not None:
                assert -1e-12 <= row["min_risk_hat"] <= 1 + 1e-12, "risk_hat 越界"
    # timeout=0 == R13 逐订单等价（交叉验证）
    spec = importlib.util.spec_from_file_location("r13_road_network", "r13_road_network.py")
    m13 = importlib.util.module_from_spec(spec)
    sys.modules["r13_road_network"] = m13
    spec.loader.exec_module(m13)
    common = dict(n_riders=8, m=30, detour_cap=1e18, eta_mode="dynamic",
                  prep_max=0.0, demand_rain=0.0, supply_rain=0.0,
                  nc_max=1, priority_fee=5.0, elasticity=1.0)
    for scenario in (SCENARIOS[0], SCENARIOS[5]):
        a = m13.run_scenario(scenario=scenario, seed=7, **common)
        b = run_scenario(scenario=scenario, seed=7, wait_timeout=0.0, topo="rgg",
                             peak_a=0.0, supply_a=0.0, temp_a=0.0, opp_cost=0.0, stop_eps=math.inf, **common)
        for key in ("insertion_rate", "b_eta0_risk_treat",
                    "c_speedup_mean", "platform_profit", "sys_total_delta"):
            assert abs(a["summary"][key] - b["summary"][key]) < 1e-9, f"timeout=0 等价破坏: {key}"
        assert a["summary"]["treatment"]["n_inserted"] == b["summary"]["treatment"]["n_inserted"]
        for ra, rb in zip(a["orders"], b["orders"]):
            for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason", "inserted"):
                assert ra[key] == rb[key], \
                    f"timeout=0 行级不等价: {scenario.name} {ra['order_id']} {key}"
    # pool_eligibility=False == R15 逐订单等价（交叉验证；patience>=T 使耐心不生效）
    spec15 = importlib.util.spec_from_file_location("r15_event_reeval", "r15_event_reeval.py")
    m15 = importlib.util.module_from_spec(spec15)
    sys.modules["r15_event_reeval"] = m15
    spec15.loader.exec_module(m15)
    common15 = dict(common, wait_timeout=6.0)
    for scenario in (SCENARIOS[0], SCENARIOS[5]):
        a = m15.run_scenario(scenario=scenario, seed=7, **common15)
        b = run_scenario(scenario=scenario, seed=7, pool_eligibility=False,
                         patience=10.0, topo="rgg", peak_a=0.0,
                         supply_a=0.0, temp_a=0.0, opp_cost=0.0,
                         stop_eps=math.inf, **common15)
        for key in ("insertion_rate", "b_eta0_risk_treat",
                    "c_speedup_mean", "platform_profit", "sys_total_delta"):
            assert abs(a["summary"][key] - b["summary"][key]) < 1e-9, \
                f"elig=False 等价破坏: {key}"
        for ra, rb in zip(a["orders"], b["orders"]):
            for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                        "inserted", "wait_insert", "insert_attempts"):
                assert ra[key] == rb[key], \
                    f"elig=False 行级不等价: {scenario.name} {ra['order_id']} {key}"
    # patience > wait_timeout == R16 逐订单等价（交叉验证）
    spec16 = importlib.util.spec_from_file_location("r16_pool_eligibility", "r16_pool_eligibility.py")
    m16 = importlib.util.module_from_spec(spec16)
    sys.modules["r16_pool_eligibility"] = m16
    spec16.loader.exec_module(m16)
    common16 = dict(common, wait_timeout=6.0)
    for scenario in (SCENARIOS[0], SCENARIOS[5]):
        a = m16.run_scenario(scenario=scenario, seed=7, **common16)
        b = run_scenario(scenario=scenario, seed=7, patience=10.0, topo="rgg",
                             peak_a=0.0, supply_a=0.0, temp_a=0.0, opp_cost=0.0, stop_eps=math.inf, **common16)
        for key in ("insertion_rate", "b_eta0_risk_treat",
                    "c_speedup_mean", "platform_profit", "sys_total_delta",
                    "n_c_cancelled", "c_cancel_rate"):
            va = a["summary"].get(key, a["summary"]["treatment"].get(key))
            vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
            if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
                assert abs(float(va) - float(vb)) < 1e-9, f"P>=T 等价破坏: {key}"
        for ra, rb in zip(a["orders"], b["orders"]):
            for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                        "inserted", "wait_insert", "insert_attempts", "assigned_at"):
                assert ra[key] == rb[key], \
                    f"P>=T 行级不等价: {scenario.name} {ra['order_id']} {key}"
    # topo="rgg" == R17 逐订单等价（交叉验证：同一张图 + 同一机制链）
    spec17 = importlib.util.spec_from_file_location("r17_customer_patience",
                                                    "r17_customer_patience.py")
    m17 = importlib.util.module_from_spec(spec17)
    sys.modules["r17_customer_patience"] = m17
    spec17.loader.exec_module(m17)
    common17 = dict(common, wait_timeout=6.0, patience=4.0)
    for scenario in (SCENARIOS[0], SCENARIOS[5]):
        a = m17.run_scenario(scenario=scenario, seed=7, **common17)
        b = run_scenario(scenario=scenario, seed=7, topo="rgg", peak_a=0.0,
                             supply_a=0.0, temp_a=0.0, opp_cost=0.0,
                             stop_eps=math.inf, **common17)
        for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                    "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate"):
            va = a["summary"].get(key, a["summary"]["treatment"].get(key))
            vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
            if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
                assert abs(float(va) - float(vb)) < 1e-9, f"topo=rgg 等价破坏: {key}"
        for ra, rb in zip(a["orders"], b["orders"]):
            for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                        "inserted", "wait_insert", "insert_attempts", "assigned_at"):
                assert ra[key] == rb[key],                     f"topo=rgg 行级不等价: {scenario.name} {ra['order_id']} {key}"
    # supply_a=0 == R19 逐订单等价（交叉验证：供给恒定，其余同 R19）
    spec19 = importlib.util.spec_from_file_location("r19_daily_demand", "r19_daily_demand.py")
    m19 = importlib.util.module_from_spec(spec19)
    sys.modules["r19_daily_demand"] = m19
    spec19.loader.exec_module(m19)
    common19 = dict(common, wait_timeout=6.0, patience=4.0, topo="radial",
                    peak_a=2.0, peak_sigma=30.0)
    for scenario in (SCENARIOS[0], SCENARIOS[5]):
        a = m19.run_scenario(scenario=scenario, seed=7, **common19)
        b = run_scenario(scenario=scenario, seed=7, supply_a=0.0, temp_a=0.0,
                             opp_cost=0.0, stop_eps=math.inf, **common19)
        for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                    "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate"):
            va = a["summary"].get(key, a["summary"]["treatment"].get(key))
            vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
            if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
                assert abs(float(va) - float(vb)) < 1e-9, f"supply_a=0 等价破坏: {key}"
        for ra, rb in zip(a["orders"], b["orders"]):
            for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                        "inserted", "wait_insert", "insert_attempts", "assigned_at"):
                assert ra[key] == rb[key],                     f"supply_a=0 行级不等价: {scenario.name} {ra['order_id']} {key}"
    # temp_a=0 == R20 逐订单等价（交叉验证：无临时骑手 = R20）
    spec20 = importlib.util.spec_from_file_location("r20_supply_rhythm", "r20_supply_rhythm.py")
    m20 = importlib.util.module_from_spec(spec20)
    sys.modules["r20_supply_rhythm"] = m20
    spec20.loader.exec_module(m20)
    common20 = dict(common, wait_timeout=6.0, patience=4.0, topo="radial",
                    peak_a=2.0, peak_sigma=30.0, supply_a=2.0, supply_sigma=30.0,
                    supply_lag=0.0)
    for scenario in (SCENARIOS[0], SCENARIOS[5]):
        a = m20.run_scenario(scenario=scenario, seed=7, **common20)
        b = run_scenario(scenario=scenario, seed=7, temp_a=0.0,
                             stop_eps=math.inf, **common20)
        for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                    "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate"):
            va = a["summary"].get(key, a["summary"]["treatment"].get(key))
            vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
            if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
                assert abs(float(va) - float(vb)) < 1e-9, f"temp_a=0 等价破坏: {key}"
        for ra, rb in zip(a["orders"], b["orders"]):
            for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                        "inserted", "wait_insert", "insert_attempts", "assigned_at"):
                assert ra[key] == rb[key],                     f"temp_a=0 行级不等价: {scenario.name} {ra['order_id']} {key}"
    # opp_cost=0 == R21 逐订单等价（交叉验证：无收入约束 = R21）
    spec21 = importlib.util.spec_from_file_location("r21_surge_capacity", "r21_surge_capacity.py")
    m21 = importlib.util.module_from_spec(spec21)
    sys.modules["r21_surge_capacity"] = m21
    spec21.loader.exec_module(m21)
    common21 = dict(common, wait_timeout=6.0, patience=4.0, topo="radial",
                    peak_a=2.0, peak_sigma=30.0, supply_a=2.0, supply_sigma=30.0,
                    supply_lag=0.0, temp_a=0.5, temp_window=30.0)
    for scenario in (SCENARIOS[0], SCENARIOS[5]):
        a = m21.run_scenario(scenario=scenario, seed=7, **common21)
        b = run_scenario(scenario=scenario, seed=7, opp_cost=0.0,
                             stop_eps=math.inf, **common21)
        for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                    "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate"):
            va = a["summary"].get(key, a["summary"]["treatment"].get(key))
            vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
            if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
                assert abs(float(va) - float(vb)) < 1e-9, f"opp_cost=0 等价破坏: {key}"
        for ra, rb in zip(a["orders"], b["orders"]):
            for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                        "inserted", "wait_insert", "insert_attempts", "assigned_at"):
                assert ra[key] == rb[key],                     f"opp_cost=0 行级不等价: {scenario.name} {ra['order_id']} {key}"
    # 收入拒绝语义：income_refused 的 C 必是 rider_refused 且未插入
    for row in r["orders"]:
        if row["kind"] == "C" and row["income_refused"]:
            assert not row["inserted"], "收入拒绝的 C 不应插入"
            assert row["reject_reason"] == "rider_refused", "收入拒绝应记 rider_refused"
    # 三环等价锚点（R26 对 R23/R24/R25）：
    # A) pred_min_load=inf 且 load_lookahead=0 == R24(False) == R23(stop_eps=0)
    #    （两门槛都关 → 预测器恒关 = R23 自适应停止原样）
    spec23 = importlib.util.spec_from_file_location("r23_matching_timing", "r23_matching_timing.py")
    m23 = importlib.util.module_from_spec(spec23)
    sys.modules["r23_matching_timing"] = m23
    spec23.loader.exec_module(m23)
    spec24 = importlib.util.spec_from_file_location("r24_forward_waiting", "r24_forward_waiting.py")
    m24 = importlib.util.module_from_spec(spec24)
    sys.modules["r24_forward_waiting"] = m24
    spec24.loader.exec_module(m24)
    spec25 = importlib.util.spec_from_file_location("r25_load_aware", "r25_load_aware.py")
    m25 = importlib.util.module_from_spec(spec25)
    sys.modules["r25_load_aware"] = m25
    spec25.loader.exec_module(m25)
    spec27 = importlib.util.spec_from_file_location("r27_time_weighted", "r27_time_weighted.py")
    m27 = importlib.util.module_from_spec(spec27)
    sys.modules["r27_time_weighted"] = m27
    spec27.loader.exec_module(m27)
    spec28 = importlib.util.spec_from_file_location("r28_threshold_opt", "r28_threshold_opt.py")
    m28 = importlib.util.module_from_spec(spec28)
    sys.modules["r28_threshold_opt"] = m28
    spec28.loader.exec_module(m28)
    common23 = dict(common, wait_timeout=6.0, patience=4.0, topo="radial",
                    peak_a=2.0, peak_sigma=30.0, supply_a=2.0, supply_sigma=30.0,
                    supply_lag=0.0, temp_a=0.5, temp_window=30.0,
                    split_rate=0.5, opp_cost=0.4)
    for scenario in (SCENARIOS[0], SCENARIOS[5]):
        a = m24.run_scenario(scenario=scenario, seed=7, stop_eps=0.0,
                             predictor_enabled=False, **common23)
        b = run_scenario(scenario=scenario, seed=7, stop_eps=0.0,
                         predictor_enabled=True, pred_min_load=math.inf,
                         load_lookahead=0.0, **common23)
        for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                    "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate"):
            va = a["summary"].get(key, a["summary"]["treatment"].get(key))
            vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
            if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
                assert abs(float(va) - float(vb)) < 1e-9, \
                    f"锚点A(inf,0) 等价破坏: {key}"
        for ra, rb in zip(a["orders"], b["orders"]):
            for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                        "inserted", "wait_insert", "insert_attempts", "assigned_at"):
                assert ra[key] == rb[key], \
                    f"锚点A(inf,0) 行级不等价: {scenario.name} {ra['order_id']} {key}"
    # B) pred_min_load=0 == R24(predictor_enabled=True)（当前门槛恒真 →
    #    预测器恒开 = R24 前瞻等待原样）
    for scenario in (SCENARIOS[0], SCENARIOS[5]):
        a = m24.run_scenario(scenario=scenario, seed=7, stop_eps=0.0,
                             predictor_enabled=True, **common23)
        b = run_scenario(scenario=scenario, seed=7, stop_eps=0.0,
                         predictor_enabled=True, pred_min_load=0.0,
                         **common23)
        for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                    "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate"):
            va = a["summary"].get(key, a["summary"]["treatment"].get(key))
            vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
            if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
                assert abs(float(va) - float(vb)) < 1e-9, \
                    f"锚点B(0) 等价破坏: {key}"
        for ra, rb in zip(a["orders"], b["orders"]):
            for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                        "inserted", "wait_insert", "insert_attempts", "assigned_at"):
                assert ra[key] == rb[key], \
                    f"锚点B(0) 行级不等价: {scenario.name} {ra['order_id']} {key}"
    # C) load_lookahead=0 且 weight_mode="count" == R25(pred_min_load=1.0)
    #    （未来门槛不触发 + count 负载 = R25 负载感知原样；R27 对 R25 的锚点）
    for scenario in (SCENARIOS[0], SCENARIOS[5]):
        a = m25.run_scenario(scenario=scenario, seed=7, stop_eps=0.0,
                             predictor_enabled=True, pred_min_load=1.0,
                             **common23)
        b = run_scenario(scenario=scenario, seed=7, stop_eps=0.0,
                         predictor_enabled=True, pred_min_load=1.0,
                         load_lookahead=0.0, weight_mode="count",
                         **common23)
        for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                    "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate"):
            va = a["summary"].get(key, a["summary"]["treatment"].get(key))
            vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
            if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
                assert abs(float(va) - float(vb)) < 1e-9, \
                    f"锚点C(count,0) 等价破坏: {key}"
        for ra, rb in zip(a["orders"], b["orders"]):
            for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                        "inserted", "wait_insert", "insert_attempts", "assigned_at"):
                assert ra[key] == rb[key], \
                    f"锚点C(count,0) 行级不等价: {scenario.name} {ra['order_id']} {key}"
    # D) weight_mode 语义：count 与 time 在相同参数下应不同（time 是新负载），
    #    但 time 模式本身确定性（同参数重跑逐订单相同——由 CRN 保证）。
    #    验证两种模式确实产生不同负载行为：至少一个情景 fw_waited 不同。
    any_weight_diff = False
    for scenario in (SCENARIOS[0], SCENARIOS[3], SCENARIOS[5]):
        a = run_scenario(scenario=scenario, seed=7, stop_eps=0.0,
                         predictor_enabled=True, pred_min_load=1.0,
                         load_lookahead=6.0, weight_mode="count", **common23)
        b = run_scenario(scenario=scenario, seed=7, stop_eps=0.0,
                         predictor_enabled=True, pred_min_load=1.0,
                         load_lookahead=6.0, weight_mode="time", **common23)
        if a["summary"]["n_fw_waited"] != b["summary"]["n_fw_waited"]:
            any_weight_diff = True
    assert any_weight_diff, "count 与 time 负载模式未产生任何差异（weight_mode 语义异常）"
    # E) threshold_mode="fixed"（默认）== R27 逐订单等价（R28 核心锚点：
    #    固定阈值模式下 R28 未改变任何行为）
    for scenario in (SCENARIOS[0], SCENARIOS[3], SCENARIOS[5]):
        a = m27.run_scenario(scenario=scenario, seed=7, stop_eps=0.0,
                             predictor_enabled=True, pred_min_load=1.0,
                             load_lookahead=6.0, weight_mode="time",
                             **common23)
        b = run_scenario(scenario=scenario, seed=7, stop_eps=0.0,
                         predictor_enabled=True, pred_min_load=1.0,
                         load_lookahead=6.0, weight_mode="time",
                         threshold_mode="fixed", **common23)
        for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                    "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate"):
            va = a["summary"].get(key, a["summary"]["treatment"].get(key))
            vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
            if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
                assert abs(float(va) - float(vb)) < 1e-9, \
                    f"锚点E(fixed==R27) 等价破坏: {key}"
        for ra, rb in zip(a["orders"], b["orders"]):
            for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                        "inserted", "wait_insert", "insert_attempts", "assigned_at"):
                assert ra[key] == rb[key], \
                    f"锚点E(fixed==R27) 行级不等价: {scenario.name} {ra['order_id']} {key}"
    # F) _effective_threshold 语义：state 模式 θ_eff 计算正确（fixed==θ_base；
    #    骑手越少 θ_eff 越高；骑手齐时 θ_eff==θ_base）。整场模拟中 state 是否
    #    改变行为是【诚实负结果】——在本域内 fw_waited 常不变，如实记录，不断言。
    thr_fixed = _effective_threshold(1.0, 8, 8, 1.0, "fixed", 0.5)
    assert abs(thr_fixed - 1.0) < 1e-9, "fixed 模式 θ_eff 应 == pred_min_load"
    thr_strict = _effective_threshold(1.0, 4, 8, 1.0, "state", 0.5)
    assert thr_strict > 1.0, f"state 且骑手少(4<8) θ_eff 应>1.0: {thr_strict}"
    thr_full = _effective_threshold(1.0, 8, 8, 1.0, "state", 0.5)
    assert abs(thr_full - 1.0) < 1e-9, f"state 且骑手齐(8==8) θ_eff 应==1.0: {thr_full}"
    thr_alpha = _effective_threshold(1.0, 4, 8, 1.0, "state", 2.0)
    assert thr_alpha > thr_strict, "α 越大 θ_eff 越高（更严）"
    # G) b_comp_mode="fixed" == R28 逐订单等价（R29 核心锚点：固定补偿模式下
    #    R29 未改变任何行为，含 platform_profit 会计一致）
    for scenario in (SCENARIOS[0], SCENARIOS[3], SCENARIOS[5]):
        a = m28.run_scenario(scenario=scenario, seed=7, stop_eps=0.0,
                             predictor_enabled=True, pred_min_load=1.0,
                             load_lookahead=6.0, weight_mode="time",
                             threshold_mode="fixed", **common23)
        b = run_scenario(scenario=scenario, seed=7, stop_eps=0.0,
                         predictor_enabled=True, pred_min_load=1.0,
                         load_lookahead=6.0, weight_mode="time",
                         threshold_mode="fixed", b_comp_mode="fixed",
                         **common23)
        for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                    "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate"):
            va = a["summary"].get(key, a["summary"]["treatment"].get(key))
            vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
            if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
                assert abs(float(va) - float(vb)) < 1e-9, \
                    f"锚点G(fixed==R28) 等价破坏: {key}"
        for ra, rb in zip(a["orders"], b["orders"]):
            for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                        "inserted", "wait_insert", "insert_attempts", "assigned_at"):
                assert ra[key] == rb[key], \
                    f"锚点G(fixed==R28) 行级不等价: {scenario.name} {ra['order_id']} {key}"
    # H) _b_comp_cost 会计正确：fixed=10×迟到数；dynamic 延误<slack 不赔、
    #    >slack 按比例赔（机制设计语义）
    from dataclasses import dataclass
    @dataclass
    class FakeOrder:
        kind: str
        delivered_at: float
        eta: float
    late_b = [FakeOrder("B", eta + 25.0, eta) for eta in (100.0, 200.0, 300.0)]
    not_late = [FakeOrder("B", 100.0, 100.0), FakeOrder("C", 50.0, 10.0)]
    all_o = late_b + not_late
    cost_fixed = _b_comp_cost(all_o, slack=10.0, b_comp=10.0, b_comp_mode="fixed")
    assert abs(cost_fixed - 30.0) < 1e-9, f"fixed 应赔 3×10=30: {cost_fixed}"
    cost_dyn = _b_comp_cost(all_o, slack=10.0, b_comp=10.0, b_comp_mode="dynamic")
    # 每个迟到 B 延误 25-10=15 分钟 → 每单赔 10×(15/10)=15，3 单 = 45
    assert abs(cost_dyn - 45.0) < 1e-9, f"dynamic 应赔 3×15=45: {cost_dyn}"
    cost_dyn_small = _b_comp_cost(
        [FakeOrder("B", 105.0, 100.0)], slack=10.0, b_comp=10.0,
        b_comp_mode="dynamic")
    assert abs(cost_dyn_small - 0.0) < 1e-9, f"延误≤slack 应不赔: {cost_dyn_small}"
    # 自适应语义：被自适应停止指派（未插入、非取消、超时前）的 C 应重估过
    for row in r["orders"]:
        if row["kind"] == "C" and row["wait_insert"] and not row["inserted"]                 and not row["cancelled"]:
            # 最迟超时指派（R15-R22 语义）或自适应提前指派；attempts >= 1
            assert row["insert_attempts"] >= 1
    # ===== R30：_marginal_comp 单测（fixed/dynamic/已迟到/未迟到/未超 slack）=====
    # 未迟到 → 插入后超 15 分钟：dynamic 赔 10×15/10=15；fixed 赔 10（新迟到）
    assert abs(_marginal_comp(100.0, 125.0, 100.0, 10.0, 10.0, "dynamic") - 15.0) < 1e-9
    assert abs(_marginal_comp(100.0, 125.0, 100.0, 10.0, 10.0, "fixed") - 10.0) < 1e-9
    # 插入后仍未超 slack：两种口径都不赔
    assert abs(_marginal_comp(100.0, 110.0, 100.0, 10.0, 10.0, "dynamic")) < 1e-9
    assert abs(_marginal_comp(100.0, 110.0, 100.0, 10.0, 10.0, "fixed")) < 1e-9
    # 已迟到（before 超 5 分钟）再拖 10 分钟：dynamic 按增量赔 10；fixed 边际免费（0）
    assert abs(_marginal_comp(115.0, 125.0, 100.0, 10.0, 10.0, "dynamic") - 10.0) < 1e-9
    assert abs(_marginal_comp(115.0, 125.0, 100.0, 10.0, 10.0, "fixed")) < 1e-9
    # 救援型插单（before 迟到 15 分钟，插入后拉回承诺内）：fixed 边际 = −10（省一单赔付）
    assert abs(_marginal_comp(125.0, 110.0, 100.0, 10.0, 10.0, "fixed") + 10.0) < 1e-9
    # dynamic 口径按延误增量连续计价：省 15 分钟延误 = 边际 −15
    assert abs(_marginal_comp(125.0, 110.0, 100.0, 10.0, 10.0, "dynamic") + 15.0) < 1e-9
    # 承诺本身推迟（b_eta 更晚）：不超过 slack 不赔
    assert abs(_marginal_comp(100.0, 125.0, 120.0, 10.0, 10.0, "dynamic")) < 1e-9
    # B_COMP=0：任何口径边际补偿为 0（门槛退化为 fee vs 绕行成本）
    assert abs(_marginal_comp(100.0, 125.0, 100.0, 10.0, 0.0, "dynamic")) < 1e-9
    # ===== R30：margin_gate=True 门槛记账（小世界，结构性质）=====
    _G = generate_street_network("radial", _derived(7, "roadnet").randrange(0, 1 << 30))
    r_gate = run_scenario(scenario=SCENARIOS[5], seed=7, n_riders=8, m=30, detour_cap=1e18,
                          eta_mode="dynamic", prep_max=0.0, demand_rain=0.0, supply_rain=0.0,
                          nc_max=1, priority_fee=5.0, elasticity=1.0, wait_timeout=6.0,
                          patience=4.0, topo="radial", peak_a=2.0, peak_sigma=30.0,
                          supply_a=2.0, supply_sigma=30.0, supply_lag=0.0,
                          temp_a=0.5, temp_window=30.0, split_rate=0.5, opp_cost=0.4,
                          stop_eps=0.0, margin_gate=True, b_comp_mode="dynamic")
    sm_gate = r_gate["summary"]
    assert sm_gate["margin_gate"] is True and sm_gate["b_comp_mode"] == "dynamic"
    n_ins_gate = sm_gate["treatment"]["n_inserted"]
    for row in r_gate["orders"]:
        if row["kind"] == "C" and row["inserted"]:
            # 门槛记账：被接受的插单决策时边际利润非负
            assert row["insert_margin"] is not None                 and row["insert_margin"] >= -1e-9, \
                f"门槛放行了边际为负的插单: {row['insert_margin']}"
        elif row["kind"] == "C" and not row["inserted"]:
            assert row["insert_margin"] is None, "未插单不应有 insert_margin"
        if row["kind"] == "C" and row["reject_reason"] == "margin_refused":
            assert row["margin_refused"], "margin_refused 原因与标志不一致"
    # margin_gate 一致性：接受数 ≤ 无门槛时的接受数（同世界同流，门槛只减不增）
    r_nogate = run_scenario(scenario=SCENARIOS[5], seed=7, n_riders=8, m=30, detour_cap=1e18,
                            eta_mode="dynamic", prep_max=0.0, demand_rain=0.0, supply_rain=0.0,
                            nc_max=1, priority_fee=5.0, elasticity=1.0, wait_timeout=6.0,
                            patience=4.0, topo="radial", peak_a=2.0, peak_sigma=30.0,
                            supply_a=2.0, supply_sigma=30.0, supply_lag=0.0,
                            temp_a=0.5, temp_window=30.0, split_rate=0.5, opp_cost=0.4,
                            stop_eps=0.0, margin_gate=False)
    assert n_ins_gate <= r_nogate["summary"]["treatment"]["n_inserted"], \
        "门槛开启后插单数不应增加"
    # ===== R30 等价锚点：margin_gate=False == R29 逐订单（交叉验证，2 情景）=====
    spec29 = importlib.util.spec_from_file_location("r29_dynamic_comp", "r29_dynamic_comp.py")
    m29 = importlib.util.module_from_spec(spec29)
    sys.modules["r29_dynamic_comp"] = m29
    spec29.loader.exec_module(m29)
    common29 = dict(n_riders=8, m=30, detour_cap=1e18, eta_mode="dynamic",
                    prep_max=0.0, demand_rain=0.0, supply_rain=0.0,
                    nc_max=1, priority_fee=5.0, elasticity=1.0, wait_timeout=6.0,
                    patience=4.0, topo="radial", peak_a=2.0, peak_sigma=30.0,
                    supply_a=2.0, supply_sigma=30.0, supply_lag=0.0,
                    temp_a=0.5, temp_window=30.0, split_rate=0.5, opp_cost=0.4,
                    stop_eps=0.0)
    for scenario in (SCENARIOS[0], SCENARIOS[5]):
        a = m29.run_scenario(scenario=scenario, seed=7, **common29)
        b = run_scenario(scenario=scenario, seed=7, margin_gate=False,
                         b_comp_mode="fixed", **common29)
        for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                    "platform_profit", "sys_total_delta", "n_c_cancelled", "c_cancel_rate"):
            va = a["summary"].get(key, a["summary"]["treatment"].get(key))
            vb = b["summary"].get(key, b["summary"]["treatment"].get(key))
            assert abs(float(va) - float(vb)) < 1e-9, \
                f"margin_gate=False 等价破坏: {key}"
        for ra, rb in zip(a["orders"], b["orders"]):
            for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                        "inserted", "wait_insert", "insert_attempts", "assigned_at"):
                assert ra[key] == rb[key], \
                    f"margin_gate=False 行级不等价: {scenario.name} {ra['order_id']} {key}"
    # ===== R31：gate_markup 语义与记账（小世界，结构性质）=====
    _G = generate_street_network("radial", _derived(7, "roadnet").randrange(0, 1 << 30))
    common31 = dict(scenario=SCENARIOS[5], seed=7, n_riders=8, m=30, detour_cap=1e18,
                    eta_mode="dynamic", prep_max=0.0, demand_rain=0.0, supply_rain=0.0,
                    nc_max=1, priority_fee=5.0, elasticity=1.0, wait_timeout=6.0,
                    patience=4.0, topo="radial", peak_a=2.0, peak_sigma=30.0,
                    supply_a=2.0, supply_sigma=30.0, supply_lag=0.0,
                    temp_a=0.5, temp_window=30.0, split_rate=0.5, opp_cost=0.4,
                    stop_eps=0.0, b_comp_mode="dynamic")
    r_mu5 = run_scenario(gate_markup=5.0, margin_gate=True, **common31)
    sm_mu5 = r_mu5["summary"]
    assert abs(sm_mu5["gate_markup"] - 5.0) < 1e-12
    for row in r_mu5["orders"]:
        if row["kind"] == "C" and row["inserted"]:
            # 加成记账：被接受插单的预测边际必须 ≥ μ
            assert row["insert_margin"] is not None                 and row["insert_margin"] >= 5.0 - 1e-9,                 f"加成门槛放行了边际 < μ 的插单: {row['insert_margin']}"
    # 单调性：μ=5 的插单数 ≤ μ=0（同世界同流，加成只减不增）
    r_mu0 = run_scenario(gate_markup=0.0, margin_gate=True, **common31)
    assert sm_mu5["treatment"]["n_inserted"]                     <= r_mu0["summary"]["treatment"]["n_inserted"],         "加成开启后插单数不应增加"
    # gate off 时 μ 不应产生任何影响（μ 只在门槛分支读取）
    r_off_mu = run_scenario(gate_markup=5.0, margin_gate=False, **common31)
    r_off_0 = run_scenario(gate_markup=0.0, margin_gate=False, **common31)
    for key in ("insertion_rate", "platform_profit"):
        assert abs(r_off_mu["summary"][key] - r_off_0["summary"][key]) < 1e-9,             f"gate off 时 μ 影响了结果: {key}"
    # ===== R31 等价锚点 N：gate on + μ=0 == R30 逐订单（交叉验证，2 情景）=====
    spec30 = importlib.util.spec_from_file_location("r30_margin_gate", "r30_margin_gate.py")
    m30 = importlib.util.module_from_spec(spec30)
    sys.modules["r30_margin_gate"] = m30
    spec30.loader.exec_module(m30)
    common30 = dict(n_riders=8, m=30, detour_cap=1e18, eta_mode="dynamic",
                    prep_max=0.0, demand_rain=0.0, supply_rain=0.0,
                    nc_max=1, priority_fee=5.0, elasticity=1.0, wait_timeout=6.0,
                    patience=4.0, topo="radial", peak_a=2.0, peak_sigma=30.0,
                    supply_a=2.0, supply_sigma=30.0, supply_lag=0.0,
                    temp_a=0.5, temp_window=30.0, split_rate=0.5, opp_cost=0.4,
                    stop_eps=0.0)
    for scenario in (SCENARIOS[0], SCENARIOS[5]):
        a = m30.run_scenario(scenario=scenario, seed=7, margin_gate=True,
                             b_comp_mode="dynamic", **common30)
        b = run_scenario(scenario=scenario, seed=7, margin_gate=True,
                         gate_markup=0.0, b_comp_mode="dynamic", **common30)
        for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                    "platform_profit", "sys_total_delta"):
            assert abs(a["summary"][key] - b["summary"][key]) < 1e-9,                 f"μ=0 等价破坏: {key}"
        for ra, rb in zip(a["orders"], b["orders"]):
            for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                        "inserted", "wait_insert", "insert_attempts", "assigned_at"):
                assert ra[key] == rb[key],                     f"μ=0 行级不等价: {scenario.name} {ra['order_id']} {key}"
    # ===== R32：WTP 需求流（校准 / 单调 / 标签一致性）=====
    # 标签一致性：wtp 模式下 C ⟺ w ≥ fee（同一生成内）
    _G = generate_street_network("radial", _derived(7, "roadnet").randrange(0, 1 << 30))
    o_w5 = generate_orders(SCENARIOS[5], 7, lam=0.4, priority_fee=5.0,
                           peak_a=2.0, peak_sigma=30.0,
                           demand_mode="wtp")
    for o in o_w5:
        if o.kind == "C":
            assert o.wtp is not None and o.wtp >= 5.0 - 1e-9, "C 的 wtp 应 ≥ fee"
        else:
            assert o.wtp is not None and o.wtp < 5.0 + 1e-9, "B 的 wtp 应 < fee"
    # 确定性：同 seed 两次生成标签一致
    o_w5b = generate_orders(SCENARIOS[5], 7, lam=0.4, priority_fee=5.0,
                            peak_a=2.0, peak_sigma=30.0, demand_mode="wtp")
    assert [(o.kind, o.wtp) for o in o_w5] == [(o.kind, o.wtp) for o in o_w5b],         "WTP 生成不确定"
    # 校准与单调（公式级：对派生流长索引范围验证 P(w≥fee)=exp(−fee/μ)；
    # 注意 _derived 协议塌缩——流按 order_id 在 seed 间共享，聚合 seed 无效，
    # 故用单流长序列 + 0.02 容差）
    mu_eff = WTP_MU_DEFAULT
    def _draw_rate(fee, n=20000):
        return sum(1 for i in range(n)
                   if -mu_eff * math.log(1.0 - _derived(7, "wtp", i).random()) >= fee) / n
    rate5 = _draw_rate(5.0)
    rate20 = _draw_rate(20.0)
    assert abs(rate5 - math.exp(-5.0 / mu_eff)) < 0.02,         f"WTP 校准破坏: rate(5)={rate5:.4f} 理论={math.exp(-5.0 / mu_eff):.4f}"
    assert abs(rate5 - 0.20) < 0.02, f"WTP-PRIORITY 校准破坏: rate(5)={rate5:.4f}"
    assert rate20 < rate5, f"WTP 需求应单调递减: rate(20)={rate20:.3f} rate(5)={rate5:.3f}"
    # ===== R32 等价锚点 W：demand_mode="power" == R31 逐订单（交叉验证，2 情景）=====
    spec31 = importlib.util.spec_from_file_location("r31_gate_markup", "r31_gate_markup.py")
    m31 = importlib.util.module_from_spec(spec31)
    sys.modules["r31_gate_markup"] = m31
    spec31.loader.exec_module(m31)
    common31x = dict(n_riders=8, m=30, detour_cap=1e18, eta_mode="dynamic",
                     prep_max=0.0, demand_rain=0.0, supply_rain=0.0,
                     nc_max=1, priority_fee=5.0, elasticity=1.0, wait_timeout=6.0,
                     patience=4.0, topo="radial", peak_a=2.0, peak_sigma=30.0,
                     supply_a=2.0, supply_sigma=30.0, supply_lag=0.0,
                     temp_a=0.5, temp_window=30.0, split_rate=0.5, opp_cost=0.4,
                     stop_eps=0.0)
    for scenario in (SCENARIOS[0], SCENARIOS[5]):
        a = m31.run_scenario(scenario=scenario, seed=7, margin_gate=True,
                             b_comp_mode="dynamic", **common31x)
        b = run_scenario(scenario=scenario, seed=7, margin_gate=True,
                         demand_mode="power", b_comp_mode="dynamic", **common31x)
        for key in ("insertion_rate", "b_eta0_risk_treat", "c_speedup_mean",
                    "platform_profit", "sys_total_delta"):
            assert abs(a["summary"][key] - b["summary"][key]) < 1e-9,                 f"demand_mode=power 等价破坏: {key}"
        for ra, rb in zip(a["orders"], b["orders"]):
            for key in ("delivered_at", "eta", "eta0", "rider", "reject_reason",
                        "inserted", "wait_insert", "insert_attempts", "assigned_at"):
                assert ra[key] == rb[key],                     f"demand_mode=power 行级不等价: {scenario.name} {ra['order_id']} {key}"
    print("self-check: ok (R32 wtp-demand; 等价锚点A(inf,0)==R24(False)==R23, "
          "锚点B(0)==R24(True), 锚点C(count,0)==R25, 锚点E(fixed)==R27, "
          "锚点G(fixed==R28), 锚点M(gate=False==R29), 锚点N(gate on μ=0==R30), "
          "锚点W(power==R31), θ_eff 语义正确, B_COMP 会计正确, "
          "_marginal_comp 单测正确, 门槛+加成记账一致, gate off 时 μ 无影响, "
          "WTP 校准/单调/标签一致, "
          "opp_cost=0 == R21, temp_a=0 == R20, supply_a=0 == R19, peak_a=0 == R17, "
          "three equivalence chains, adaptive-stop + dynamic-comp semantics ok)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--riders", type=int, default=N_RIDERS)
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--slack", type=float, default=SLACK)
    parser.add_argument("--delta", type=float, default=1.0)
    parser.add_argument("--alpha", type=float, default=0.10)
    parser.add_argument("--m", type=int, default=M_DEFAULT)
    parser.add_argument("--cap", type=float, default=A_DETOUR_CAP_DEFAULT)
    parser.add_argument("--eta-mode", type=str, default="dynamic", choices=ETA_MODES)
    parser.add_argument("--prep-max", type=float, default=PREP_MAX_DEFAULT)
    parser.add_argument("--demand-rain", type=float, default=DEMAND_RAIN_DEFAULT)
    parser.add_argument("--supply-rain", type=float, default=SUPPLY_RAIN_DEFAULT)
    parser.add_argument("--nc-max", type=int, default=NC_MAX_DEFAULT)
    parser.add_argument("--fee", type=float, default=PRIORITY_FEE_DEFAULT)
    parser.add_argument("--elasticity", type=float, default=DEMAND_ELASTICITY_DEFAULT)
    parser.add_argument("--timeout", type=float, default=WAIT_TIMEOUT_DEFAULT)
    parser.add_argument("--no-elig", action="store_true", help="pool_eligibility=False（= R15 语义）")
    parser.add_argument("--patience", type=float, default=PATIENCE_DEFAULT)
    parser.add_argument("--topo", type=str, default="radial", choices=TOPO_MODES)
    parser.add_argument("--peak-a", type=float, default=PEAK_A_DEFAULT)
    parser.add_argument("--peak-sigma", type=float, default=PEAK_SIGMA_DEFAULT)
    parser.add_argument("--supply-a", type=float, default=SUPPLY_A_DEFAULT)
    parser.add_argument("--supply-sigma", type=float, default=SUPPLY_SIGMA_DEFAULT)
    parser.add_argument("--supply-lag", type=float, default=SUPPLY_LAG_DEFAULT)
    parser.add_argument("--temp-a", type=float, default=TEMP_A_DEFAULT)
    parser.add_argument("--temp-window", type=float, default=TEMP_WINDOW_DEFAULT)
    parser.add_argument("--split-rate", type=float, default=SPLIT_RATE_DEFAULT)
    parser.add_argument("--opp-cost", type=float, default=OPP_COST_DEFAULT)
    parser.add_argument("--stop-eps", type=float, default=STOP_EPS_DEFAULT)
    parser.add_argument("--no-predictor", action="store_true",
                        help="predictor_enabled=False（= R23 stop_eps=0 语义）")
    parser.add_argument("--fore-lookahead", type=float, default=FORE_LOOKAHEAD_DEFAULT,
                        help="预测视野（分钟）")
    parser.add_argument("--pred-min-load", type=float, default=PRED_MIN_LOAD_DEFAULT,
                        help="负载阈值：load=在途订单/在线骑手，低于此关闭预测器（0=恒开，inf=恒关）")
    parser.add_argument("--load-lookahead", type=float, default=LOAD_LOOKAHEAD_DEFAULT,
                        help="需求前瞻视野（分钟）：预测 now+L 未来负载（0=不预测，== R25）")
    parser.add_argument("--weight-mode", type=str, default=LOAD_WEIGHT_MODE_DEFAULT,
                        choices=("time", "count"),
                        help="负载权重：time=总剩余配送时间/在线骑手（默认）；count=在途订单/在线（== R25/R26）")
    parser.add_argument("--threshold-mode", type=str, default=THRESHOLD_MODE_DEFAULT,
                        choices=("fixed", "state"),
                        help="阈值模式：fixed=固定阈值（== R27 原样）；state=状态依赖 θ_eff=θ_base×(L_now/L_ref)^α")
    parser.add_argument("--threshold-alpha", type=float, default=THRESHOLD_ALPHA_DEFAULT,
                        help="状态依赖指数：α>0 骑手越少阈值越高（更严）（仅 state 模式）")
    parser.add_argument("--b-comp-mode", type=str, default=B_COMP_MODE_DEFAULT,
                        choices=("fixed", "dynamic"),
                        help="B 补偿模式：fixed=固定 B_COMP（== R12/R28 原样）；dynamic=B_COMP×(B实际延误/slack)")
    parser.add_argument("--margin-gate", action="store_true",
                        help="R30 盈亏门槛：插单仅当 fee ≥ 3×绕行km + 边际补偿预测（默认关 == R29）")
    parser.add_argument("--gate-markup", type=float, default=GATE_MARKUP_DEFAULT,
                        help="R31 门槛加成 μ：要求 margin ≥ μ（安全边际；0 == R30）")
    parser.add_argument("--demand-mode", type=str, default=DEMAND_MODE_DEFAULT,
                        choices=DEMAND_MODES,
                        help="R32 需求模式：power=幂律稀释（== R31）；wtp=订单级支付意愿")
    parser.add_argument("--wtp-mu", type=float, default=None,
                        help="R32 WTP 尺度参数 μ（None=校准值 FEE_REF/ln(1/P_PRIORITY)）")
    parser.add_argument("--csv", metavar="PATH")
    parser.add_argument("--json", metavar="PATH", default="r32_results.json")
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        _self_check()
        return
    output = simulate_all(n_riders=args.riders, seed=args.seed, slack=args.slack,
                          delta=args.delta, alpha=args.alpha, m=args.m, detour_cap=args.cap,
                          eta_mode=args.eta_mode, prep_max=args.prep_max,
                          demand_rain=args.demand_rain, supply_rain=args.supply_rain,
                          nc_max=args.nc_max,
                          priority_fee=args.fee, elasticity=args.elasticity,
                          wait_timeout=args.timeout,
                          pool_eligibility=not args.no_elig,
                          patience=args.patience,
                          topo=args.topo,
                          peak_a=args.peak_a, peak_sigma=args.peak_sigma,
                          supply_a=args.supply_a, supply_sigma=args.supply_sigma,
                          supply_lag=args.supply_lag,
                          temp_a=args.temp_a, temp_window=args.temp_window,
                          split_rate=args.split_rate, opp_cost=args.opp_cost,
                          stop_eps=args.stop_eps,
                          predictor_enabled=not args.no_predictor,
                          fore_lookahead=args.fore_lookahead,
                          pred_min_load=args.pred_min_load,
                          load_lookahead=args.load_lookahead,
                          weight_mode=args.weight_mode,
                          threshold_mode=args.threshold_mode,
                          threshold_alpha=args.threshold_alpha,
                          b_comp_mode=args.b_comp_mode,
                          margin_gate=args.margin_gate,
                          gate_markup=args.gate_markup,
                          demand_mode=args.demand_mode,
                          wtp_mu=args.wtp_mu)
    if args.csv:
        _write_csv(args.csv, output["results"])
    Path(args.json).write_text(json.dumps(output, ensure_ascii=False, indent=2),
                               encoding="utf-8")
    print(f"results written to {args.json}")


if __name__ == "__main__":
    import importlib.util as _iu
    import sys as _sys
    _spec = _iu.spec_from_file_location("r11_batching", "r11_batching.py")
    _m = _iu.module_from_spec(_spec)
    _sys.modules["r11_batching"] = _m
    _spec.loader.exec_module(_m)
    main()
