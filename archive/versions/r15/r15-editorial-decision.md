---
type: research-result
title: "雨天付费优先外卖配送模拟 R15：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - event-reevaluation
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-15
---

# 雨天付费优先外卖配送模拟 R15：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附四条边界记录。

> [O] FEASIBLE：在版本 R15、声明域 D（继承 R14/R13 全部机制 +
> 事件触发重估 + WAIT_TIMEOUT；timeout=0 与 R13 逐订单等价）、
> 约束集 C 下：
> （1）评估时机策略有效——high_peak × WAIT_TIMEOUT∈{6,8} 的 C
> 净提速跨 3 seed 全部为正（T=6：+11.0/+5.3/+4.4 分钟；T=8：
> +5.7/+12.7/+10.3），R8–R14 以来首个在 worst-case 情景显著优于
> R13 的机制（主图插单率 30.4% vs 4.3%）；
> （2）近距分析（还 R13-B 的债）：low_peak 的 c_saving 是近失
> （历次最大提速均值 0.94 分钟，贴 delta=1 门槛），high_peak 的
> b_risk 是远失（历次最小风险均值 1.00 vs alpha=0.10，预测提速
> 却 62 分钟）——松约束的方向第一次有了直接证据；
> 边界一：正效果是单图现象——换 3 张新图重跑（协议外变体）全部
> 翻负（-14.2/-15.5/-40.0 分钟）；
> 边界二：B 风险未守住——high_peak T=6 时 B 风险 2/3 seed 上升
> （0.66/0.80/0.79 vs 0.72/0.69/0.75）；
> 边界三：T 参数混沌——T=4 → -20.2、T=6 → +11.0、T=10 → -20.7
> （同 seed），调参不可靠；
> 边界四：低载交税——off-peak 全体 C 进池等待无果，T≥2 净提速
> 为负（-2 ~ -15 分钟）。
> 该句只说明合成路网域内、R13 单图实例下的结论。

## 版本身份元组

```text
R15 = (
  model_spec_id      = r15-event-reeval-1.0,
  code_sha256        = 9767BCB532E1EDDF5605BEB91B3C187A944D2DE283183304C77C79C1E4F5DAB7
                       （r15_event_reeval.py）
  code_sha256_review = BECFA4117738F771920E572D6FAF5129DB03F5E61983D742A05E41ED913648BD
                       （r15_reproduction_review.py）
  code_sha256_adv    = B90D279A624A0B71868F1A52D1E590684EC2B1E4DE005470D3B60129F9BDF248
                       （r15_adversarial_sweep.py）
  python             = 3.13.9,
  random_seed_set    = {20260909}（主结果）+ {20260909, 20260910, 20260911}（复现/对抗）,
  CRN_protocol       = 订单级 CRN（继承 R4）；timeout=0 == R13 逐订单等价（强制检查）;
                       派生流协议未改（R13-B 协议观察继承）,
  output_manifest    = r15_results.json, r15_results.csv, r15_grid.csv,
                       r15_adversarial_results.json, r15_adversarial_results.csv,
                       docs/r15-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| 等待超时 | WAIT_TIMEOUT_DEFAULT=6.0（扫描 0/2/4/6/8/10/15/20） | [S] |
| 重估触发 | 骑手链变化（指派/插单/完成一段）后 FIFO 重估整个池；每 C 每轮至多一次 | [S] |
| 近距日志 | 每 C 历次 min_risk_hat / max_saving_pred | [O] |
| 模型其余参数 | 全部继承 R14/R13（路网/定价/合单/备餐/弹性/动态 ETA/负担/拒绝权） | [S] |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| timeout=0 == R13 逐订单等价（3 seed × 6 情景） | [O] | 自检 + r15_reproduction_review | 实现忠实于 R13 语义 | 真实平台等价 |
| high_peak T∈{6,8} 跨 3 seed 正提速 | [O] | r15_results.json + 对抗 part 1 | 该域内评估时机策略有效 | 跨图/真实城市 |
| 正效果单图现象（跨图 3/3 翻负） | [O] | 对抗 part 3（协议外） | 单图协议塌缩的直接后果 | 新图上必然如此 |
| B 风险 2/3 seed 上升 | [O] | 对抗 part 1 | "不转嫁 B"未成立（该域内） | 真实平台风险转移 |
| T 参数混沌（非单调、剧烈摆动） | [O] | 对抗 part 1/2 | 最优超时不可调（该域内） | 所有时机策略皆如此 |
| 低载交税（off-peak T≥2 负提速） | [O] | r15_grid.csv | 进池资格规则需要改进 | 等待永远有害 |
| 近距：c_saving 近失（0.94）vs b_risk 远失（1.00） | [O] | 对抗 part 4 | 低载可救、高载不可救（该域内） | 松约束即可修复 |
| 超时/重估规则设计 | [S] | 参数清单 | 域内结论的前提 | 真实调度策略 |

## 复现审查

`python .\r15_reproduction_review.py .\r15_event_reeval.py`：3 seed ×
6 情景全部 `PASS`。检查：参数清单一致（含 WAIT_TIMEOUT_DEFAULT）；
**timeout=0 == R13 逐订单等价**（summary 与行级逐项一致）；池语义
（timeout_at = arrival + T、插入在超时前、未插入在超时后指派、
n_c_windowed 与行级一致）；近距日志（单次评估的 C 上 c_saving ⟹
max_saving_pred < delta、b_risk ⟹ min_risk_hat > alpha）；行内节点
坐标 = 图节点坐标；等餐/承诺/平台利润指标重算。

## 对抗审查

主运行全部保留：正效果（high_peak 跨 seed）、单图现象、B 风险上升、
参数混沌、低载交税、近距远/近失如实报告。对抗四部分：多种子 × 超时
（主张 A 成立 6/6、主张 B 成立、主张 C 成立）；超时极端（15/20：
低载延续负、high_peak 摆动 +13/-12）；跨图重跑（协议外，3/3 翻负）；
近距汇总（低载近失 0.94、高载远失 1.00）。未发现标签错置、约束遗漏
或处理/基准不配对。

## 结论边界与路线图

- 单图实例是最大洞（R13 协议塌缩继承）：正效果不跨图；派生协议修复
  是范围决策（重跑 R4–R15 + 重审），未授权不执行；
- T 混沌 → "最优超时"不可调；评估时机策略需更稳的变体（仅 B 段缩短
  瞬间评估）或多图重验；
- 低载进池资格：no_candidate 直接放弃 vs 全部进池——值得独立小版本；
- B 风险上升机制未单独拆解；
- 近距数据表明：松 alpha 无济于事（远失），delta 微调可救 low_peak
  （近失）——delta 政策扫描是低成本候选。

## 与 R0–R14/V1/V2 的关系

- R14 → R15 是优化阶段第八版：唯一机制变化 = 评估时机（固定窗口 →
  事件触发 + 超时）；timeout=0 == R13 逐订单等价，R13 的 [O] 数字
  在 timeout=0 下原样复现；
- R15 与 R14 共享"等待"思想但结论相反（R14 固定窗口失灵、R15 事件
  触发在 worst-case 有效）——两者都受单图协议塌缩约束；
- R13-B 的协议观察（_derived 不拼 seed）继承；近距数据补上了
  R13-B 的开放问题（"被拒 C 离门槛多近"）；
- R0–R14/V1/V2 结论作为历史与基线保留，未被改写。
