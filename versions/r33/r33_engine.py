"""R33 比较基准与核算引擎：从冻结 R32 的 run_world 依赖链派生。

仅在新版本修复 seed 派生、链尾取餐起点、在途距离单位、中断段资源归账、
目标普通订单的预测基准与 C 到 B 的续送距离、平台门槛分成、旧事件误结束等餐。
R32 文件及输出保持原样。r33_benchmark.py 将既有复杂机制固定为简单比较配置；
未继承 R32 的历史可行性裁决，不宣称与历史输出等价。
insert_detour_km/min 仍表示合同补贴用的插入取送段总量（gross），不是净绕行。
"""

from __future__ import annotations

import hashlib
import heapq
import math
import random
from dataclasses import dataclass, field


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
    reference_eta: float = math.inf  # R33：普通配送世界的共同承诺；外部赋值后冻结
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
    key = ":".join(str(p) for p in (seed, *parts))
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
    """R33：预计链尾释放时间，包含当前剩余段和未来等餐。"""
    t = max(now, rider.waiting_order.t_ready) if rider.waiting_order else now
    for i, leg in enumerate(rider.legs):
        if i == 0 and rider.seg_start_pos is not None and rider.seg_duration > 0:
            frac = max(0.0, min(1.0, (now - rider.seg_start_time) / rider.seg_duration))
            t += (1.0 - frac) * rider.seg_duration
        else:
            t += leg.km / V0 * em
        if leg.kind in ("pickup", "ins_cm"):
            t = max(t, leg.order.t_ready)
    return t - now


def _est_delivery(rider: Rider, order: Order, now: float, em: float) -> float:
    """R33：链尾追加，取餐行驶与备餐可以重叠。"""
    end_node = rider.legs[-1].end_node if rider.legs else rider.pos_node
    at_pickup = (now + _est_remaining(rider, now, em)
                 + gdist(end_node, order.merchant_node) / V0 * em)
    return max(at_pickup, order.t_ready) + gdist(order.merchant_node, order.customer_node) / V0 * em


def _assign(order: Order, riders: list[Rider], now: float, em: float,
            online=None) -> int:
    """指派给预计送达最早的在线骑手；online(now) 返回可用骑手数上限
    （None = 全部在线，R19 语义）。"""
    n_online = online(now) if online is not None else len(riders)
    ids = [i for i in range(len(riders)) if i < n_online] or list(range(len(riders)))
    return min(ids, key=lambda i: _est_delivery(riders[i], order, now, em))


def _current_pos(rider: Rider, now: float) -> Point:
    """R33：在图最短路径上的当前点，不把整条最短路当成一条直边。"""
    u, v, gone, _remain = _current_edge(rider, now)
    length = gdist(u, v)
    frac = gone / length if length else 0.0
    a, b = _G.nodes[u], _G.nodes[v]
    return Point(a.x + (b.x - a.x) * frac, a.y + (b.y - a.y) * frac)


def _current_edge(rider: Rider, now: float) -> tuple[int, int, float, float]:
    if not rider.legs or rider.seg_start_pos is None or rider.seg_duration <= 0:
        return rider.pos_node, rider.pos_node, 0.0, 0.0
    u, goal = rider.cur_u, rider.cur_v
    frac = max(0.0, min(1.0, (now - rider.seg_start_time) / rider.seg_duration))
    remaining_progress = frac * rider.legs[0].km
    # 以 D 为距离势函数恢复确定的最短路，沿途节点同样可以改道。
    while u != goal:
        neighbors = [(b if a == u else a, w) for a, b, w in _G.edges if a == u or b == u]
        options = [(v, w) for v, w in neighbors
                   if math.isclose(w + gdist(v, goal), gdist(u, goal), abs_tol=1e-8)]
        if not options:
            raise AssertionError("无法恢复当前最短路径")
        v, length = min(options)
        if remaining_progress <= length + 1e-12:
            gone = min(length, remaining_progress)
            return u, v, gone, length - gone
        remaining_progress -= length
        u = v
    return goal, goal, 0.0, 0.0


def _distance_from_current(rider: Rider, now: float, target: int) -> float:
    u, v, gone, remain = _current_edge(rider, now)
    return min(gone + gdist(u, target), remain + gdist(v, target))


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
    return gdist(from_node, rider.legs[bi].end_node) / V0 * em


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
        # R33：在当前最短路的真实边上改道；实际剩余分钟单独进入预测。
        frac = 0.0
        if rider.seg_duration > 0:
            frac = max(0.0, min(1.0, (now - rider.seg_start_time) / rider.seg_duration))
        km_am = _distance_from_current(rider, now, cm_node)
        t_prefix = 0.0
    else:
        km_am = gdist(rider.legs[bi - 1].end_node, cm_node)
        t_prefix = _est_prefix(rider, now, em, bi)
    km_mc = gdist(cm_node, cc_node)
    target_b = rider.legs[bi].order
    b_eta = target_b.reference_eta if math.isfinite(target_b.reference_eta) else target_b.eta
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
    b_before = (now + (1.0 - frac) * rider.legs[0].duration if bi == 0
                else now + t_prefix + rider.legs[bi].km / V0 * em)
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
        frac = 0.0
        if rider.seg_duration > 0:
            frac = max(0.0, min(1.0, (now - rider.seg_start_time) / rider.seg_duration))
        km_am = _distance_from_current(rider, now, cm_node)
        a_pos = _current_pos(rider, now)
        origin = a_pos
        # R33：中断前走过的路不能从资源账本消失；事件链只保留未走部分。
        interrupted = rider.legs[0]
        partial_min = frac * rider.seg_duration
        partial_km = frac * interrupted.km
        rider.km_total += partial_km
        rider.min_busy += partial_min
        interrupted.order.legs.append({"kind": "interrupted", "start": rider.seg_start_time,
                                       "duration": partial_min, "km": partial_km})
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
                margin = priority_fee * (1.0 - split_rate) - DETOUR_FEE * detour_km - out[8]
                if margin < gate_markup - 1e-9:
                    order.margin_refused = True
                    n_margin_blocked += 1
                    continue
            accepted = (r, out)
            break
        if accepted is not None:
            r, out = accepted
            insertion_pos = _current_pos(r, now)  # 修改行程前冻结诊断位置
            if margin_gate:
                order.insert_margin = priority_fee * (1.0 - split_rate) - DETOUR_FEE * out[3] - out[8]
            _insert_order(order, r, now, scenario, out[3], out[4], out[5])
            order.insert_risk_hat = out[0]
            order.insert_saving_pred = out[1]
            order.insert_incr_pred = out[2]
            order.insert_n_carried_before = out[7]
            order.insert_a_x = insertion_pos.x
            order.insert_a_y = insertion_pos.y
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
        order.eta = (order.reference_eta if math.isfinite(order.reference_eta)
                     else _est_delivery(rider, order, now, em))
        order.eta0 = order.eta
        s = scenario.rain_severity
        start_node = rider.legs[-1].end_node if rider.legs else rider.pos_node
        km_pickup = gdist(start_node, order.merchant_node)  # R33：链尾追加从链尾出发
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
            # R33：被中断的旧行程事件不能提前结束新订单的等餐。
            if abs(rider.waiting_order.t_ready - now) > 1e-6:
                continue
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
