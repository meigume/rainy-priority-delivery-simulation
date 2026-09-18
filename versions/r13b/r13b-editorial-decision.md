---
type: research-result
title: "雨天付费优先外卖配送模拟 R13-B：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - network-criticality
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-15
---

# 雨天付费优先外卖配送模拟 R13-B：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附四条边界记录。

> [O] FEASIBLE：在版本 R13-B、声明域 D（重读 r13_results.json +
> 同一路网生成器在声明图 seed 列表下的网络层重算）、约束集 C 下：
> （1）插单失败主因不是"顺路稀有"——96 个 C 订单中 no_candidate
> 仅 9.4%，c_saving（提速不足）49.0%、b_risk（B 无余量）39.6%；
> （2）RGG 图族枢纽结构为"弱-中"型——连通分量对定向移除敏感
> （f50S 比率 0.55），全局效率弱敏感（ratioE 0.77、f=0.2 差距
> 0.042 未达 [S] 阈值），判定依赖指标与图密度；
> （3）协议观察：_derived 派生 key 未拼 seed → R13 全部情景 ×
> 多 seed 共用单一路网（graph_seed 1047512493），派生流跨 seed
> 相同（CRN 不受影响）；R13B-ext（换图重跑，协议外变体）显示
> 插单塌缩方向跨 5 张新图稳健（0–10.5%，均值 1.8%），R13 主图
> 偏保守。
> 该句只说明合成路网域内、重读口径下的结论，不说明真实城市路网
> 或真实平台；不修复派生协议（协议冻结），修复与否属范围决策。

## 版本身份元组

```text
R13-B = (
  model_spec_id      = r13b-network-criticality-1.0,
  code_sha256        = 704DF4F8A1FE25FB8D5D2BBB27DA2FADDB2A08E3D9CD6A2EA8392C1CCE7B3BBC
                       （r13b_network_criticality.py）
  code_sha256_review = 5308089F7FD55818BBF6263A8562A4E7DA79AF742F4F8F280D4BC109C629159E
                       （r13b_reproduction_review.py）
  code_sha256_adv    = 1D50D89274F01509BA9B99B4B5973C2D6937BE204610E5458E8AB1DCAFFBDA63
                       （r13b_adversarial_sweep.py）
  python             = 3.13.9,
  random_seed_set    = {ATTACK_SEED=2026090901 + 图序号；GRAPH_SEEDS 声明列表
                       （首项 1047512493 = R13 实际图，其余 20260001..20260023）},
  CRN_protocol       = 无新配送随机协议（纯重读 + 网络层重算）；R13 配送协议
                       未改（r13_road_network.py LF 规范化 SHA 与 R13 发布值
                       710AE905… 一致；注：R13 编辑决议中 4C4B0F81… 为 Windows
                       CRLF 检出形式的哈希，本项目哈希一律按 LF 规范化计算）,
  output_manifest    = r13b_results.json, r13b_results.csv,
                       r13b_adversarial_results.json, r13b_adversarial_results.csv,
                       docs/r13b-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| Tier A | 重读 r13_results.json 的 reject_reason 分类 | [O] |
| Tier B 图族 | 同一生成器 + (N_NODES=40, EDGE_R=1.6) × 24 个声明图 seed | [O]（[S] 列表） |
| 攻击 | 初始介数降序移除 vs 随机（固定 seed）；指标 S/E/P；f 网格 0–0.9 | [S] |
| 枢纽判定阈值 | ratioE ≤ 0.85 且 gapE@0.2 ≥ 0.05 → hub_present | [S] |
| 文献基线 | 街网中心性（Crucitti–Latora–Porta 2006 等）、电网蓄意攻击（PRE 2008）、路网渗流（JCCE 2020） | [F] |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| 拒绝分解（no_candidate 9.4% / c_saving 49.0% / b_risk 39.6%） | [O] | r13_results.json 重读 | 该图、该参数域内约束主因 | 真实平台拒绝结构 |
| _derived 跨 seed 塌缩（同一路网 + 派生流跨 seed 相同） | [O] | protocol_observation + 独立验证 | 多 seed 统计含义收窄；R13 单图实例 | 修正/修复派生协议（未授权） |
| RGG 图族"弱-中"枢纽（S 敏感、E 弱、密度依赖） | [O] | Tier B + 对抗扫描 | 合成 RGG 无承重墙式结构 | 真实街网结构 |
| 插单塌缩跨图稳健（0–10.5%，均值 1.8%） | [O] | R13B-ext（协议外变体） | 方向非单图假象、量级有图间变异 | 进入 R13 声明域 |
| 攻击设计/阈值/图 seed 列表 | [S] | 参数清单 | 域内结论的前提 | 真实攻击场景 |
| 文献背景 | [F] | 检索记录（OpenAlex） | 方法借用与量级背景 | 外推为真实参数 |

## 复现审查

`python .\r13b_reproduction_review.py`：全部 `PASS`。检查：Tier A
独立重读逐项一致；协议观察独立验证（4 个世界 seed 同图 + 派生流
跨 seed 相同）；图族独立重算（独立实现 RGG/介数/攻击曲线，前 4 个
seed 图一致）；Tier B 全 24 图独立重算逐点比对（E/S/P 容差 1e-9、
f50 容差 1e-6、聚合一致）；溯源（r13_road_network.py SHA 与 R13
发布值一致）。

## 对抗审查

主运行全部保留：no_candidate 少数、c_saving/b_risk 主导、协议塌缩
记录、hub_poor 边界（连通分量敏感/效率弱/密度依赖）、R13B-ext
换图 0–10.5% 如实报告。对抗扫描三个部分：攻击顺序变体（重算介数
更强、度序不稳）、图密度探测（(60,1.4) 判 hub_present，其余
hub_poor——判定依赖密度）、跨图插单（控制逐单复现 OK）。未发现
标签错置、约束遗漏或处理/基准不配对。

## 结论边界与路线图

- **派生协议修复是范围决策**（R4–R13 的派生流跨 seed 塌缩；修复 =
  重跑 R4–R13 + 重审，属独立版本周期，未授权不执行）；
- 近距分析（被拒 C 离门槛多远）需带仪器重跑（后续版本）；
- 真实街网（网格/放射状）未测；R13B-ext 是协议外变体，不进入 R13
  声明域；
- 介数热点假说仍无插单样本（插单率过低），未证实未证伪。

## 与 R0–R13/V1/V2 的关系

- R13-B 是 R13 的**重读补遗**：不新增配送随机协议；R13 的 [O] 数字
  原样保留。新增边界记录：R13 结论基于单一路网实例（协议塌缩），
  跨图方向稳健（R13B-ext）。
- 协议观察波及 R4–R13（派生流跨 seed 相同）：单 seed 内 CRN 与
  结论不受影响；多 seed 统计含义收窄，作为边界记录写入，不改写
  历史结论。
- R0–R12/V1/V2 结论作为历史与基线保留，未被改写。
