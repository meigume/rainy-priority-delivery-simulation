---
type: research-result
title: "雨天付费优先外卖配送模拟 R17：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - customer-patience
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-17
---

# 雨天付费优先外卖配送模拟 R17：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附四条边界记录。

> [O] FEASIBLE：在版本 R17、声明域 D（继承 R16 全部机制 + 顾客耐心
> 上限 PATIENCE；timeout=0==R13、elig=False==R15、P>=T==R16 三条
> 逐订单等价链）、约束集 C 下：
> （1）顾客会取消时，"等待税"变成显式订单流失——取消率 70–97%
> 跨 3 seed 稳定（主结果 55.6–92.3%）；幸存 C 提速大幅上升
> （medium_peak +36.6、high_peak 跨 seed +36~+166 分钟）、B 风险
> 下降（medium_peak 21% vs 无取消 37%）、平台利润少亏（-74 vs
> -120）——平台用顾客流失换系统宽松；
> （2）损失分解：off-peak 取消的 C 预测提速为负（无望候选，损失
> 小）；high_peak 取消的 C 预测提速 +52.3 分钟（有价值候选，
> 真实损失）——付费意愿最高的顾客在最需要优先的天气里流失；
> （3）P 极端值方向一致（P=1 vs P=10：系统更松但 high_peak 插入
> 率 26.1%→4.3%）。
> 该句只说明合成路网域内、R13 单图实例、[S] 耐心参数下的结论。

## 版本身份元组

```text
R17 = (
  model_spec_id      = r17-customer-patience-1.0,
  code_sha256        = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_review = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_adv    = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  python             = 3.13.9,
  random_seed_set    = {20260909}（主结果）+ {20260909, 20260910, 20260911}（复现/对抗）,
  CRN_protocol       = 订单级 CRN（继承 R4）；timeout=0==R13、elig=False==R15、
                       P>=T==R16 逐订单等价（强制检查）；派生流协议未改（R13-B 协议观察继承）,
  output_manifest    = r17_results.json, r17_results.csv, r17_grid.csv,
                       r17_adversarial_results.json, r17_adversarial_results.csv,
                       docs/r17-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| 顾客耐心 | PATIENCE_DEFAULT=4.0（扫描 1/2/4/6/8/10/∞） | [S] |
| 双期限 | patience_at（取消）vs timeout_at（指派），先到者生效 | [S] |
| 等待超时 | WAIT_TIMEOUT_DEFAULT=6.0 | [S] |
| 模型其余参数 | 全部继承 R16（进池资格/事件触发重估/近距日志/路网/定价/合单/备餐/弹性/动态 ETA/负担/拒绝权） | [S] |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| 三条等价链（timeout=0==R13、elig=False==R15、P>=T==R16）逐订单等价 | [O] | 自检 + r17_reproduction_review | 实现忠实于 R13/R15/R16 语义 | 真实平台等价 |
| 取消率 70–97% 跨 seed 稳定 | [O] | r17_adversarial part 1 | 该域内等待换提速不成立 | 真实平台取消率 |
| 取消使系统变松（幸存提速↑、B 风险↓、利润少亏） | [O] | r17_results + 对抗 | 平台用流失换宽松（该域内） | 真实留存/利润 |
| 损失分解（off-peak 无望 vs high_peak +52 分钟有价值） | [O] | r17_adversarial part 3 | 高载流失的是有价值候选（该域内） | 真实支付意愿 |
| 幸存提速是偏选指标（只统计 10–30% 未取消 C） | [O] | r17_results | 不可当作平均体验 | 顾客平均提速 |
| P 极端方向一致（P=1 vs P=10） | [O] | r17_adversarial part 2 | 取消让系统更松（该域内） | 真实耐心分布 |
| 耐心参数/取消语义 | [S] | 参数清单 | 域内结论的前提 | 真实顾客行为 |

## 复现审查

`python .\r17_reproduction_review.py .\r17_customer_patience.py`：3 seed ×
6 情景全部 `PASS`。检查：参数清单一致（含 PATIENCE_DEFAULT）；三条
等价链（timeout=0==R13、elig=False==R15（patience=10 不生效）、
P>=T==R16）逐订单等价；池语义 + 取消语义（patience_at = arrival +
P、取消 ⟹ 未插入/未指派/未送达、n_c_cancelled 与行级一致、
c_windowed_cancel_rate 一致）；近距日志；行内节点坐标 = 图节点
坐标；等餐/承诺/平台利润指标重算。

## 对抗审查

主运行全部保留：取消率、幸存提速偏选、损失分解、P 极端方向如实
报告。对抗三部分：多种子 × 耐心（取消率跨 seed 稳定 70–97%、
系统变松方向成立）；耐心极端（P=1 vs P=10 方向一致）；取消损失
分解（off-peak 无望候选 vs high_peak +52 分钟有价值候选）。未发现
标签错置、约束遗漏或处理/基准不配对。

## 结论边界与路线图

- 真实顾客耐心无公开数据（PATIENCE 为 [S]）；取消后行为（改单/
  流失竞品）未建模；
- 单图实例（协议塌缩继承）；幸存提速跨 seed 摆动大（+36~+166）；
- "取消保护"（优先费退款/改派）未建模；
- 付费优先在两个独立维度被证据否决：平台利润（R12）与顾客留存
  （R17）；剩余洞在协议层（单图）与数据层（真实参数）。

## 与 R0–R16/V1/V2 的关系

- R16 → R17 是优化阶段第十版：唯一机制变化 = 顾客耐心上限（取消）；
  三条等价链复现审查强制检查；
- R17 把前代的"等待税"从隐性（C 变慢）变成显性（C 流失）——R14–
  R17 的"让 C 等得更聪明"系列在真实顾客行为面前全部失效；
- R13-B 的协议观察（_derived 不拼 seed）继承；单图实例边界原样保留；
- R0–R16/V1/V2 结论作为历史与基线保留，未被改写。
