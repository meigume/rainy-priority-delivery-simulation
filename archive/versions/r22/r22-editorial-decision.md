---
type: research-result
title: "雨天付费优先外卖配送模拟 R22：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - rider-income
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-17
---

# 雨天付费优先外卖配送模拟 R22：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附四条边界记录。

> [O] FEASIBLE：在版本 R22、声明域 D（继承 R21 全部机制 + 骑手收入
> 敏感拒绝；opp_cost=0 == R21 逐订单等价）、约束集 C 下：
> （1）默认补偿（fee 5 元、绕行补偿 3 元/km、机会成本 0.4 元/分 ≈
> 时薪 24 元）下收入约束从不绑定——opp_cost=0 与 0.4 结果逐项相同，
> income_refused 恒 0；A 的接受意愿不成为约束；
> （2）收入拒绝是悬崖：opp_cost=1.0（时薪 ~60 元）时 A 拒绝 1–3 个
> 插单、split=0.3 时插入率 17%→0%（跨 3 seed）；阈值在 opp 0.8–1.0
> 之间，无中间带；
> （3）增援救不了收入拒绝：绑定区加临时骑手，B 风险照降但插入率
> 仍 ~0–4%（行为约束与运力无关）；
> （4）被收入拒绝的 C 预测提速均值 11.8 分钟（有价值候选被"钱不够"
> 拦下）。
> 该句只说明合成路网域内、各拓扑单图实例下的结论。

## 版本身份元组

```text
R22 = (
  model_spec_id      = r22-rider-income-1.0,
  code_sha256        = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_review = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_adv    = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  python             = 3.13.9,
  random_seed_set    = {20260909}（主结果）+ {20260909, 20260910, 20260911}（复现/对抗）,
  CRN_protocol       = 订单级 CRN（继承 R4）；opp_cost=0 == R21 逐订单等价 + 其余等价链
                       （temp_a=0==R20、supply_a=0==R19、peak_a=0==R17、
                       timeout=0==R13、elig=False==R15、P>=T==R16，均 opp_cost=0）
                       强制检查；派生流协议未改（R13-B 协议观察继承）,
  output_manifest    = r22_results.json, r22_grid.csv,
                       r22_adversarial_results.json, r22_adversarial_results.csv,
                       docs/r22-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| 分成比例 | SPLIT_RATE_DEFAULT=0.5（扫描 0.3/0.5） | [S] |
| 机会成本 | OPP_COST_DEFAULT=0.4 元/分（≈时薪 24 元；扫描 0.4–1.0） | [S] |
| 接受规则 | fee×split + 3×detour_km ≥ opp×detour_min；detour_cap 硬上限保留 | [S] |
| 拒绝口径 | income_refused 记 n_refusals、reject_reason=rider_refused（与 R7/R21 可比） | [S] |
| 模型其余参数 | 全部继承 R21（峰期临时运力/供给波动/双峰需求/拓扑/进池资格/事件触发重估/顾客耐心/近距日志/定价/合单/备餐/弹性/动态 ETA/负担/拒绝权） | [S] |
| 文献锚点 | 众包配送定价/骑手行为、接单意愿预测（[F] 检索，见 r20-directions-literature） | [F] |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| opp_cost=0 == R21 逐订单等价（3 seed × 6 情景） | [O] | 自检 + r22_reproduction_review | 实现忠实于 R21 语义 | 真实平台等价 |
| 默认补偿下收入约束从不绑定 | [O] | r22_results + 对抗 | 补偿结构本身够高（该域内） | 真实分成 |
| 收入拒绝是悬崖（opp 0.8–1.0 阈值，split=0.3 插入归零） | [O] | r22_adversarial part 1 | 无中间带（该域内） | 真实骑手行为 |
| 增援救不了收入拒绝（行为约束与运力无关） | [O] | r22_adversarial part 2 | 行为 vs 运力独立（该域内） | 真实平台 |
| 被拒 C 预测提速 11.8 分钟（有价值） | [O] | r22_adversarial part 3 | 收入约束拦下有价值候选（该域内） | 真实支付意愿 |
| 分成/机会成本参数 | [S] | 参数清单 | 域内结论的前提 | 真实合同 |

## 复现审查

`python .\r22_reproduction_review.py .\r22_rider_income.py`：3 seed ×
6 情景全部 `PASS`。检查：参数清单一致（含 SPLIT_RATE_DEFAULT、
OPP_COST_DEFAULT）；**opp_cost=0 == R21 逐订单等价**（独立加载
r21 模块）；其余等价链（temp_a=0==R20、supply_a=0==R19、
peak_a=0==R17、timeout=0==R13、elig=False==R15、P>=T==R16，均
opp_cost=0）；供给形状 + 双峰 profile 独立重算；grid/radial 图
独立重算 + 基尼阶梯；池语义 + 取消语义；近距日志；行内节点坐标 =
图节点坐标；等餐/承诺/平台利润指标重算。

## 对抗审查

主运行全部保留：默认不绑定、悬崖、增援救不了、被拒画像如实报告。
对抗三部分：阈值位置（opp 0.4–1.0 × split，跨 3 seed 阈值在
0.8–1.0）；增援交互（绑定区加临时骑手 B 风险照降、插入率仍 ~0–4%）；
被拒画像（预测提速 11.8 分钟）。未发现标签错置、约束遗漏或处理/
基准不配对。

## 结论边界与路线图

- OPP_COST/SPLIT_RATE 为 [S]；真实骑手行为（概率性接受、疲劳、
  平台信任）未建模；
- 被拒 C 的绕行数据未记录（insert_detour_min 仅插入时写入）；
- 单图实例（协议塌缩继承）；
- R22 把第二层人本边界变成显式经济计算：当前 [S] 补偿覆盖到 ~48
  元/时，更高机会成本时 A 全拒且增援无效；
- 候选下一步：R23 匹配时机规则（消解 R15 混沌）、被拒 C 的绕行
  画像补记、真实参数校准。

## 与 R0–R21/V1/V2 的关系

- R21 → R22 是优化阶段第十五版：唯一机制变化 = 骑手收入敏感拒绝；
  opp_cost=0 == R21 逐订单等价；
- R22 与 R21 形成对照：增援解决"系统没余量"（B 风险），收入敏感
  拒绝揭示"骑手行为"是独立约束——两者都不被对方修复；
- R13-B 的协议观察（_derived 不拼 seed）继承：单图实例边界原样保留；
- R0–R21/V1/V2 结论作为历史与基线保留，未被改写。
