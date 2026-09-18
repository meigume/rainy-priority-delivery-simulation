---
type: research-result
title: "雨天付费优先外卖配送模拟 R16：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - pool-eligibility
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-15
---

# 雨天付费优先外卖配送模拟 R16：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附四条边界记录。

> [O] FEASIBLE：在版本 R16、声明域 D（继承 R15 全部机制 + 进池资格
> POOL_ELIGIBILITY；timeout=0 == R13、elig=False == R15 逐订单
> 等价）、约束集 C 下：
> （1）进池资格是中性偏弱规则——3 seed × 3 情景 × T∈{4,6,8} 的
> 27 格点中 R16 净提速更优仅 9/27，无系统性收益；过滤小幅减少池
> 规模（低载等待税略降）但放弃 low_peak 中 50% 的 no_candidate
> 救援机会（小样本：3 seed 共 4 例救 2 例）；
> （2）delta 微调被证伪——delta ∈ {0.5, 1.0} × 3 seed × 2 情景
> 逐项完全相同；低载首评预测提速均值为负（-7.7 分钟），松门槛
> 够不到任何订单；"近失 0.94 分钟"（R15）是等待后的历次最优，
> 即时评估下 c_saving 是远失（负值）；
> （3）high_peak 的 R15 救援（T=6, +11.0）对资格过滤同样脆弱
> （同 seed 下 T=6 → +0.8、T=4 → +13.6，方向相反）——轨迹混沌
> 边界再次确认。
> 该句只说明合成路网域内、R13 单图实例下的结论。

## 版本身份元组

```text
R16 = (
  model_spec_id      = r16-pool-eligibility-1.0,
  code_sha256        = 48D3BF14C28E95F233A4E7B0B9C156E30C1FC16CF86B63750C80F3C7A4284405
                       （r16_pool_eligibility.py，LF 规范化）
  code_sha256_review = 01E001A9326A23EB5D294D8B29F5FC4C84200140FFC21212430EFF218ACE5277
                       （r16_reproduction_review.py，LF 规范化）
  code_sha256_adv    = 68AED076F0EBC06D55B12BD123DDE995CC7DD25CC69B78B7B5B82C3C80FE9D5A
                       （r16_adversarial_sweep.py，LF 规范化）
  python             = 3.13.9,
  random_seed_set    = {20260909}（主结果）+ {20260909, 20260910, 20260911}（复现/对抗）,
  CRN_protocol       = 订单级 CRN（继承 R4）；timeout=0 == R13、elig=False == R15
                       逐订单等价（强制检查）；派生流协议未改（R13-B 协议观察继承）,
  output_manifest    = r16_results.json, r16_results.csv, r16_grid.csv,
                       r16_adversarial_results.json, r16_adversarial_results.csv,
                       docs/r16-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| 进池资格 | POOL_ELIGIBILITY_DEFAULT=True：仅非 no_candidate 进池（False = R15） | [S] |
| 等待超时 | WAIT_TIMEOUT_DEFAULT=6.0（扫描 4/6/8） | [S] |
| delta 微调 | 扫描 0.5/1.0/1.5（主结果 1.0，与 R13–R15 可比） | [S] |
| entry_reason | 进池时第一次评估原因（仅 wait_insert 有值） | [O] |
| 模型其余参数 | 全部继承 R15（事件触发重估/近距日志/路网/定价/合单/备餐/弹性/动态 ETA/负担/拒绝权） | [S] |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| timeout=0 == R13、elig=False == R15 逐订单等价（3 seed × 6 情景） | [O] | 自检 + r16_reproduction_review | 实现忠实于 R13/R15 语义 | 真实平台等价 |
| 进池资格中性（9/27 更优、无系统性收益） | [O] | r16_adversarial part 1 | 该域内规则无害但无用 | 所有世界皆如此 |
| no_candidate 被救率（low_peak 50%，其余 0%） | [O] | r16_adversarial part 3 | 过滤代价极小（该域内） | 低载常态化世界的表现 |
| delta 微调完全无效（跨 seed 逐项相同） | [O] | r16_grid + 对抗 part 2 | 低载首评提速为负、松门槛无效（该域内） | 所有 delta 域 |
| "近失"修正：首评远失（-7.7 分钟），近失只在等待后 | [O] | r16_grid（T=0 近距） | R15"近失可救"解读需修正 | 真实平台门槛行为 |
| high_peak 救援对规则改动脆弱（T=6 +11→+0.8） | [O] | r16_adversarial part 1 | 轨迹混沌边界（该域内） | 所有机制皆脆弱 |
| 资格/超时/delta 设计 | [S] | 参数清单 | 域内结论的前提 | 真实调度策略 |

## 复现审查

`python .\r16_reproduction_review.py .\r16_pool_eligibility.py`：3 seed ×
6 情景全部 `PASS`。检查：参数清单一致（含 WAIT_TIMEOUT_DEFAULT、
POOL_ELIGIBILITY_DEFAULT）；**timeout=0 == R13 逐订单等价**；
**elig=False == R15 逐订单等价**（独立加载 r15 模块）；池语义 +
资格规则（wait_insert ⟹ entry_reason ≠ no_candidate；no_candidate
拒单的 C 无 entry_reason、未进池）；近距日志（单次评估 C 的约束蕴含）；
行内节点坐标 = 图节点坐标；等餐/承诺/平台利润指标重算。

## 对抗审查

主运行全部保留：资格中性、delta 证伪、近失修正、high_peak 脆弱性
如实报告。对抗三部分：R15 vs R16 系统对比（27 格点，9/27 更优、
无系统性收益、seed 20260911 完全持平）；delta 跨 seed 确认（完全
无效，逐项相同）；no_candidate 被救率（low_peak 50% 小样本、其余
0%）。未发现标签错置、约束遗漏或处理/基准不配对。

## 结论边界与路线图

- 调度层旋钮已基本拧完（窗口/等待/资格/门槛）：R14 固定窗口失灵、
  R15 事件触发 rescue 但脆弱、R16 资格中性 + delta 证伪；
- 剩余的两个洞：协议层（单图实例，派生协议修复=范围决策）与数据层
  （全部 [S] 参数需真实数据校准）；
- 候选方向：顾客耐心/取消（R17）、真实街网拓扑（R18）、日内双峰
  需求——移向"模拟 vs 现实"的结构差距。

## 与 R0–R15/V1/V2 的关系

- R15 → R16 是优化阶段第九版：唯一机制变化 = 进池资格；两条等价链
  （timeout=0==R13、elig=False==R15）复现审查强制检查；
- R16 对 R15 的"近失可救"解读做了修正（首评远失）——R15 的 [O]
  数字不变，解读边界更新；
- R13-B 的协议观察（_derived 不拼 seed）继承；单图实例边界原样保留；
- R0–R15/V1/V2 结论作为历史与基线保留，未被改写。
