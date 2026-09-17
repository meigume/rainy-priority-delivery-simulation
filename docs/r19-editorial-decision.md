---
type: research-result
title: "雨天付费优先外卖配送模拟 R19：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - daily-demand
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-17
---

# 雨天付费优先外卖配送模拟 R19：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附四条边界记录。

> [O] FEASIBLE：在版本 R19、声明域 D（继承 R18 全部机制 + 非齐次
> 泊松双峰需求；peak_a=0 == R17 逐订单等价）、约束集 C 下：
> （1）需求集中的效应是拓扑调制的——high_peak 双峰 vs 恒定（3 seed）：
> radial 的 B 风险 23%→36%（3/3 上升，+13pp）、rgg 63%→61%（持平）、
> grid 76%→76%（持平）；medium_peak（radial）插入率 3/3 上升
> （0/8/4 → 11/14/11%）——峰期订单密 → 更多插入候选；
> （2）R18"拓扑压 B 风险"的 radial 优势被需求集中部分抵消
> （radial 双峰下 36%）——结构维度交互调制，非独立；
> （3）诚实记录两个未成立测试：单 seed a/σ 扫描是轨迹混沌（无单调
> 信号）；峰位扰动测试无效（模块常量是 def 时绑定的函数默认值，
> 改动未生效——不构成证据）。
> 该句只说明合成路网域内、各拓扑单图实例下的结论。

## 版本身份元组

```text
R19 = (
  model_spec_id      = r19-daily-demand-1.0,
  code_sha256        = ED0C8AA922D864D8BE4956266B4312E25E5986234EB62D290549A0B260B3FB63
                       （r19_daily_demand.py，LF 规范化）
  code_sha256_review = B3579299DDE43D273C8FF2E88D1CADABF62E2ED328DAF768AB2FD713F4729830
                       （r19_reproduction_review.py，LF 规范化）
  code_sha256_adv    = 132FB16B9C3C24E7434687FE01E82FCC7FA2903004C558C5F17BE0F48518CB9D
                       （r19_adversarial_sweep.py，LF 规范化）
  python             = 3.13.9,
  random_seed_set    = {20260909}（主结果）+ {20260909, 20260910, 20260911}（复现/对抗）,
  CRN_protocol       = 订单级 CRN（继承 R4）；peak_a=0 == R17 逐订单等价 + 三条等价链
                       （timeout=0==R13、elig=False==R15、P>=T==R16）强制检查；
                       派生流协议未改（R13-B 协议观察继承）,
  output_manifest    = r19_results.json, r19_adversarial_results.json,
                       r19_adversarial_results.csv, docs/r19-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| 双峰强度 | PEAK_A_DEFAULT=2.0（a=0 恒定 = R17） | [S] |
| 双峰宽度 | PEAK_SIGMA_DEFAULT=30.0（扫描 20/30/40） | [S] |
| 峰位 | PEAK_MU1=70、PEAK_MU2=170（240 分钟窗口的 ~1/3、~2/3 处） | [S] |
| 均值守恒 | ∫λ(t)dt/T = λ_base（数值归一化，自检 + 审查断言） | [O] |
| 抽样 | 细化法（thinning）：按 λ_max 抽齐次泊松，λ(t)/λ_max 接受 | [S] |
| 模型其余参数 | 全部继承 R18（拓扑/进池资格/事件触发重估/顾客耐心/近距日志/定价/合单/备餐/弹性/动态 ETA/负担/拒绝权） | [S] |
| 文献锚点 | 美团双峰结构（405,180 单，12–13 时/18–19 时） | [F] |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| peak_a=0 == R17 逐订单等价（3 seed × 6 情景） | [O] | 自检 + r19_reproduction_review | 实现忠实于 R17 语义 | 真实平台等价 |
| 均值守恒（订单总量与 R17 统计可比） | [O] | 自检 + 审查（数值积分） | 双峰只重排时间结构 | 订单总量不变（泊松噪声） |
| 峰谷密度（峰区 > 谷区，聚合 10 seed） | [O] | 自检 + 审查 | thinning 实现正确 | 真实峰形 |
| 需求集中效应拓扑调制（radial B 风险 +13pp 3/3、rgg/grid 持平） | [O] | r19_adversarial part 3 | 结构维度交互（该域内） | 真实城市必然 |
| medium_peak 插入率 3/3 上升（峰期候选更多） | [O] | r19_results + 对抗 | 峰期骑手更忙 → 候选更多（该域内） | 真实平台插入率 |
| 单 seed a/σ 扫描轨迹混沌 | [O] | r19_adversarial part 1 | 单 seed 不可外推 | 双峰无效应 |
| 峰位扰动测试无效（def 时绑定，不构成证据） | [O] | r19_adversarial part 2 | 无效测试如实记录 | 峰位无关 |
| 双峰参数/峰位/抽样 | [S] | 参数清单 | 域内结论的前提 | 真实需求过程 |
| 文献锚点 | [F] | 检索记录（OpenAlex） | 双峰量级背景 | 外推为真实参数 |

## 复现审查

`python .\r19_reproduction_review.py .\r19_daily_demand.py`：3 seed ×
6 情景全部 `PASS`。检查：参数清单一致（含 PEAK_A_DEFAULT、
PEAK_SIGMA_DEFAULT、PEAK_MU1、PEAK_MU2）；**peak_a=0 == R17
逐订单等价**（独立加载 r17 模块）；三条等价链（timeout=0==R13、
elig=False==R15、P>=T==R16，均 topo="rgg"、peak_a=0）；profile
独立重算（数值积分均值守恒、峰谷密度聚合 10 seed）；grid/radial
图独立重算 + 基尼阶梯；池语义 + 取消语义；近距日志；行内节点坐标 =
图节点坐标；等餐/承诺/平台利润指标重算。

## 对抗审查

主运行全部保留：拓扑调制结论、插入率上升、混沌与无效测试如实
报告。对抗三部分：a/σ 扫描（单 seed 轨迹混沌，无单调信号）；峰位
扰动（无效——模块常量是函数默认值 def 时绑定，如实记录不构成
证据）；拓扑交互（radial 双峰抬 B 风险 3/3 +13pp、rgg/grid 持平）。
未发现标签错置、约束遗漏或处理/基准不配对。

## 结论边界与路线图

- 供给端日内波动未建模（真实平台骑手出勤跟随需求峰）——可能部分
  抵消"峰期更挤"，属开放问题；
- 单图实例（协议塌缩继承）；radial 结论基于单图；
- 峰位/宽度为 [S] 映射（240 分钟窗口的抽象）；
- 候选下一步：供给日内波动、R18B-ext（跨图稳健性）、派生协议修复
  （范围决策）。

## 与 R0–R18/V1/V2 的关系

- R18 → R19 是优化阶段第十二版：唯一机制变化 = 到达过程（恒定 λ →
  非齐次泊松双峰）；peak_a=0 == R17 逐订单等价（免费等价链）；
- R19 揭示结构维度交互：R18 的"拓扑压 B 风险"被需求集中部分抵消；
- R13-B 的协议观察（_derived 不拼 seed）继承：单图实例边界原样保留；
- R0–R18/V1/V2 结论作为历史与基线保留，未被改写。
