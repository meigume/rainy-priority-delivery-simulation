---
type: research-result
title: "雨天付费优先外卖配送模拟 R18：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - street-network
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-17
---

# 雨天付费优先外卖配送模拟 R18：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附四条边界记录。

> [O] FEASIBLE：在版本 R18、声明域 D（继承 R17 全部机制 + 路网拓扑
> TOPO ∈ {rgg, grid, radial}；topo="rgg" == R17 逐订单等价）、约束集
> C 下：
> （1）拓扑决定 B 风险基线——无取消（patience=∞）下 high_peak 的
> B 风险跨 3 seed：radial（强枢纽，基尼 0.827）**24–40%** vs rgg
> （弱-中，0.599）68–80% vs grid（平滑，0.371）76–83%；radial 的
> C 提速 +5.9~+16.7 分钟、平台亏损 -40~-164（rgg -360~-435）——
> 枢纽是"稳定器"不是"脆弱点"，修正 R13-B 的潜在误读；
> （2）方法学修正：R13-B 的效率型枢纽指标（f50E 比率/gap）区分
> 不了强枢纽（radial ratioE 0.866 ≈ rgg 0.898），介数基尼能干净
> 区分（0.827 vs 0.599 vs 0.371）；
> （3）grid 最差（high_peak 插入率 0–4%、C 提速为负、B 风险最高）。
> 该句只说明合成路网域内、各拓扑单图实例下的结论。

## 版本身份元组

```text
R18 = (
  model_spec_id      = r18-street-network-1.0,
  code_sha256        = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_review = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_adv    = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  python             = 3.13.9,
  random_seed_set    = {20260909}（主结果）+ {20260909, 20260910, 20260911}（复现/对抗）,
  CRN_protocol       = 订单级 CRN（继承 R4）；topo="rgg" == R17 逐订单等价 + 三条
                       等价链（timeout=0==R13、elig=False==R15、P>=T==R16）强制检查；
                       派生流协议未改（R13-B 协议观察继承）,
  output_manifest    = r18_results.json, r18_grid.csv,
                       r18_adversarial_results.json, r18_adversarial_results.csv,
                       docs/r18-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| 拓扑 | rgg（随机几何图）/ grid（6×6 格点 + jitter 0.3 km）/ radial（中心 + 3 环 × 8 + jitter 0.3 km） | [S] |
| 介数基尼 | grid 0.371 / rgg 0.599 / radial 0.827（单图实例） | [O] |
| 模型其余参数 | 全部继承 R17（进池资格/事件触发重估/顾客耐心/近距日志/定价/合单/备餐/弹性/动态 ETA/负担/拒绝权） | [S] |
| 文献基线 | 街网中心性（Crucitti–Latora–Porta 2006 等：真实街网强异质性） | [F] |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| topo="rgg" == R17 逐订单等价（3 seed × 6 情景） | [O] | 自检 + r18_reproduction_review | 实现忠实于 R17 语义 | 真实平台等价 |
| 拓扑决定 B 风险基线（radial 24–40% vs rgg 68–80% vs grid 76–83%，无取消跨 3 seed） | [O] | r18_results + 对抗 part 2 | 枢纽化使承诺更稳（该域内） | 真实城市必然 |
| 枢纽是稳定器（B 风险降、利润少亏） | [O] | r18_results | 修正"枢纽=脆弱"误读（该域内） | 所有拓扑皆然 |
| 效率型枢纽指标区分不了强枢纽（ratioE 0.866≈0.898） | [O] | r18_adversarial part 1 | 基尼才是枢纽判别器（该域内） | 所有网络皆然 |
| grid 最差（插入 0–4%、提速负、B 风险最高） | [O] | r18_results | 平权网格无顺路结构（该域内） | 真实网格城市 |
| 网格/放射状生成器与参数（节点数/环数/辐条/jitter） | [S] | 参数清单 | 域内结论的前提 | 真实路网数据 |
| 文献基线 | [F] | 检索记录（OpenAlex） | 异质性量级背景 | 外推为真实参数 |

## 复现审查

`python .\r18_reproduction_review.py .\r18_street_network.py`：3 seed ×
6 情景全部 `PASS`。检查：参数清单一致（含 TOPO_MODES、GRID_SIDE、
GRID_JITTER、RADIAL_RINGS、RADIAL_SPOKE、RADIAL_JITTER）；
**topo="rgg" == R17 逐订单等价**（独立加载 r17 模块）；三条等价链
（timeout=0==R13、elig=False==R15、P>=T==R16，均 topo="rgg"）；
grid/radial 图独立重算（坐标集合、边数、radial 中心最高介数、基尼
阶梯 grid<rgg<radial）；池语义 + 取消语义；近距日志；行内节点坐标 =
图节点坐标；等餐/承诺/平台利润指标重算。

## 对抗审查

主运行全部保留：radial B 风险优势、枢纽稳定器、方法学修正、grid
最差如实报告。对抗两部分：枢纽攻击统计（三拓扑基尼/效率攻击，发现
效率指标区分不了强枢纽）；无取消拓扑效应（radial 优势跨 3 seed
成立——拓扑本身的效果，非取消副产物）。未发现标签错置、约束遗漏
或处理/基准不配对。

## 结论边界与路线图

- 单图实例（协议塌缩继承）：三拓扑各一张实例图；跨图稳健性需
  R18B-ext（直接扫图 seed）确认；
- 网格/放射状是 [S] 合成图；真实城市（混合拓扑）未测；
- 顾客留存死穴（R17 取消率 70–97%）不受拓扑影响；
- 候选下一步：R18B-ext（跨图稳健性）、R19（日内双峰需求）、
  或回协议层（派生协议修复——R18 的拓扑结论同样受单图限制）。

## 与 R0–R17/V1/V2 的关系

- R17 → R18 是优化阶段第十一版：唯一机制变化 = 路网拓扑（新增
  grid/radial 生成器，接口不变）；topo="rgg" == R17 逐订单等价；
- R18 修正 R13-B 的潜在误读（枢纽 ≠ 脆弱）：R13-B 的"RGG 弱枢纽"
  边界更新为"RGG 是弱枢纽，真实风格放射网是强枢纽且是稳定器"；
- R13-B 的协议观察（_derived 不拼 seed）继承：三拓扑仍各是单图
  实例；
- R0–R17/V1/V2 结论作为历史与基线保留，未被改写。
