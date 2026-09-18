---
type: research-result
title: "雨天付费优先外卖配送模拟 R23：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - matching-timing
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-17
---

# 雨天付费优先外卖配送模拟 R23：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附四条边界记录。

> [O] FEASIBLE：在版本 R23、声明域 D（继承 R22 全部机制 + 自适应
> 停止；stop_eps=inf == R22 逐订单等价）、约束集 C 下：
> （1）自适应停止（stop_eps=0）是"近视"：high_peak（radial）插入率
> 17.2% → 3.4%、B 风险 19.4% → 38.7%、C 提速 +19.1 → -2.7 分钟；
> 剂量关系（stop_eps 0/0.5/1.0 越激进越差）跨 3 seed；
> （2）R15 的 T 混沌在有耐心（patience=4）下已被 R17 自然压平——
> 固定 T 的 T=4/6/8 结果完全相同；自适应停止修的是一个已不存在的
> 病；
> （3）无耐心下自适应确实压缩跨 T 方差（B 风险 44/35/35 vs 固定
> 28/37/40）但以插入率 3–7%、B 风险整体更高为代价——用性能换稳定
> 且更差；
> （4）自适应停止在 C 等待 ~1.5 分钟就放弃（vs patience 4 分钟），
> 丢掉了未来的插入期权（世界非平稳）。
> 该句只说明合成路网域内、各拓扑单图实例下的结论。

## 版本身份元组

```text
R23 = (
  model_spec_id      = r23-matching-timing-1.0,
  code_sha256        = EC7A93379FCE30902226571A50235D67F61A85541CEE68520577B4AAB6F6EBBE
                       （r23_matching_timing.py，LF 规范化）
  code_sha256_review = 523D2989936D5E8C5E56D1A83034CCBF07EF0F8BBACC9B88245EBDA618BFD160
                       （r23_reproduction_review.py，LF 规范化）
  code_sha256_adv    = BB126677AE2CDED8003A117338AC470CBFF1FD3548C918690723F2BDBB4693EC
                       （r23_adversarial_sweep.py，LF 规范化）
  python             = 3.13.9,
  random_seed_set    = {20260909}（主结果）+ {20260909, 20260910, 20260911}（复现/对抗）,
  CRN_protocol       = 订单级 CRN（继承 R4）；stop_eps=inf == R22 逐订单等价 + 其余等价链
                       （opp_cost=0==R21、temp_a=0==R20、supply_a=0==R19、peak_a=0==R17、
                       timeout=0==R13、elig=False==R15、P>=T==R16，均 stop_eps=inf）
                       强制检查；派生流协议未改（R13-B 协议观察继承）,
  output_manifest    = r23_results.json, r23_adversarial_results.json,
                       r23_adversarial_results.csv, docs/r23-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| 停止阈值 | STOP_EPS_DEFAULT=0.0（saving 增长 ≤ 此值即停；inf = R22） | [S] |
| 停止语义 | 自适应停止 → 正常指派（平台侧）；顾客耐心（R17）仍保留 | [S] |
| 模型其余参数 | 全部继承 R22（骑手收入/峰期临时运力/供给波动/双峰需求/拓扑/进池资格/事件触发重估/顾客耐心/近距日志/定价/合单/备餐/弹性/动态 ETA/负担/拒绝权） | [S] |
| 文献锚点 | 何时匹配的代价平衡原理（[F] 检索，见 r20-directions-literature） | [F] |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| stop_eps=inf == R22 逐订单等价（3 seed × 6 情景） | [O] | 自检 + r23_reproduction_review | 实现忠实于 R22 语义 | 真实平台等价 |
| 自适应停止近视（插入 17→3、B 风险 19→39、提速 +19→-3） | [O] | r23_results + 对抗 | 眼前无改善≠未来无机会（该域内） | 真实平台匹配 |
| R15 T 混沌已被 R17 patience 自然压平 | [O] | r23_adversarial part 2 | 有耐心时固定 T 跨 T 方差消失 | 所有配置 |
| 无耐心时自适应压方差但性能更差 | [O] | r23_adversarial part 2 | 用性能换稳定（该域内） | 真实平台 |
| 自适应 ~1.5 分钟放弃（vs patience 4） | [O] | r23_adversarial part 3 | 丢弃未来插入期权 | 真实等待行为 |
| STOP_EPS/停止语义 | [S] | 参数清单 | 域内结论的前提 | 真实规则 |

## 复现审查

`python .\r23_reproduction_review.py .\r23_matching_timing.py`：3 seed ×
6 情景全部 `PASS`。检查：参数清单一致（含 STOP_EPS_DEFAULT）；
**stop_eps=inf == R22 逐订单等价**（独立加载 r22 模块）；其余等价链
（opp_cost=0==R21、temp_a=0==R20、supply_a=0==R19、peak_a=0==R17、
timeout=0==R13、elig=False==R15、P>=T==R16，均 stop_eps=inf）；
池语义（未插入最迟超时指派，自适应可提前）+ 取消语义；近距日志；
行内节点坐标 = 图节点坐标；等餐/承诺/平台利润指标重算。

## 对抗审查

主运行全部保留：近视、混沌已消、性能换稳定如实报告。对抗三部分：
stop_eps 扫描（越激进越差）；混沌双检验（有耐心固定 T 跨 T 全同、
无耐心自适应压方差但更差）；停止时点（自适应 ~1.5 分钟放弃）。
未发现标签错置、约束遗漏或处理/基准不配对。开发期修复：stop_eps=inf
的"off 哨兵"语义 bug（`x < inf` 恒真导致总是停）——改为 `stop_eps <
math.inf` 才检查；等价链调用补 stop_eps=inf。

## 结论边界与路线图

- STOP_EPS 为 [S]；"前瞻性等待"（预测未来骑手释放）未实现；
- 单图实例（协议塌缩继承）；
- R23 的负结果指向正确方向：匹配时机应前瞻（未来期权），而非
  眼前边际；带预测器的前瞻等待属后续；
- 文献地图方向推进至此：R21（增援，正向）→ R22（骑手收入，悬崖）
  → R23（匹配时机，负结果）。

## 与 R0–R22/V1/V2 的关系

- R22 → R23 是优化阶段第十六版：唯一机制变化 = 停止时机（固定 T →
  自适应停止）；stop_eps=inf == R22 逐订单等价；
- R23 澄清了 R15 混沌的真相：根源是单 seed 轨迹敏感性，且已被 R17
  patience 自然压平——不是"固定 T"本身；
- R13-B 的协议观察（_derived 不拼 seed）继承：单图实例边界原样保留；
- R0–R22/V1/V2 结论作为历史与基线保留，未被改写。
