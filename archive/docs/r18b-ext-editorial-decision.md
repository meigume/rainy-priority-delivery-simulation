---
type: research-result
title: "雨天付费优先外卖配送模拟 R18B-ext：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - cross-graph-robustness
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-23
---

# 雨天付费优先外卖配送模拟 R18B-ext：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附两条边界记录。

> [O] FEASIBLE：在版本 R18B-ext、声明域 D（继承 R18 全部机制 +
> 显式图 seed 注入；等价锚点 rgg/1047512493 == R18 主运行逐订单
> 等价）、约束集 C 下：
> （1）**R18 的跨图结论稳健成立**——high_peak 下 radial 的 B 风险
> 在 23/24 图（96%）低于 rgg、24/24 图（100%）低于 grid；grid 在
> 19/24 图（79%）为最高；平台利润三拓扑全部 24 图全负；
> （2）稳健性经子样本（8/16/24 图 100%/100%/96%）、口径变体
> （eta 行级重算 12/12）、次级情景（medium_peak 21/24、24/24）、
> 反例图定位（唯一反例为 rgg 最优 × radial 最差极端组合）多重
> 检验——"枢纽是稳定器、radial 压 B 风险、grid 最差"从单图现象
> 升级为跨图稳健结论。
> 该句只说明合成路网域内、各拓扑 24 图实例下的结论。

## 版本身份元组

```text
R18B-ext = (
  model_spec_id      = r18b-ext-cross-graph-robustness-1.0,
  code_sha256        = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_review = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_adv    = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  python             = 3.13.9,
  random_seed_set    = {20260909}（主结果/对抗）+ 复现审查 {20260909,20260910,20260911},
  CRN_protocol       = 订单级 CRN（继承 R4/R18）；图 seed 显式化（24 张声明
                       图，首项 1047512493 = R18 实际图）；等价锚点
                       rgg/1047512493 == R18 主运行（3 seed × 6 情景）强制检查;
                       派生流协议未改（R13-B 协议观察继承）,
  output_manifest    = r18b_ext_results.json, r18b_ext_results.csv,
                       r18b_ext_adversarial_results.json,
                       docs/r18b-ext-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| 图 seed 列表 | GRAPH_SEEDS = (1047512493,) + (20260001..20260024) | [S] |
| 每拓扑图数 | N_GRAPHS = 24（3 拓扑 × 24 = 72 张图 × 6 情景） | [S] |
| 情景/世界 seed | 继承 R18（6 情景；主结果 seed=20260909） | [S] |
| 模型其余参数 | 全部继承 R18（顾客耐心/进池资格/事件触发重估/拓扑等） | [S] |
| 等价锚点 | topo="rgg" & graph_seed=1047512493 == R18 主运行 | [O] |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| 等价锚点 rgg/1047512493 == R18 主运行（3 seed × 6 情景逐订单） | [O] | 自检 + 复现审查 | 图注入实现忠实于 R18 语义 | 真实平台等价 |
| radial B 风险 < rgg 在 23/24 图、< grid 在 24/24 图（high_peak） | [O] | r18b_ext_results + 对抗 | 枢纽化使承诺更稳（该域内、多数图） | 所有图必然/真实城市 |
| grid 最差（19/24 图最高 B 风险） | [O] | r18b_ext_results | 平权网格无顺路结构（该域内、多数图） | 真实网格城市 |
| 平台利润三拓扑全负（24/24 图） | [O] | r18b_ext_results | 付费优先不赚钱（该域内） | 真实平台 |
| 子样本 8/16 图 100% / 100% 稳健 | [O] | 对抗 part 1 | 结论不靠少数图撑起 | 无限图集必然 |
| eta 口径变体 12/12 稳健 | [O] | 对抗 part 5 | 不依赖单一风险口径（该域内） | 所有口径皆然 |
| 图 seed 列表 / 图数 | [S] | 参数清单 | 域内结论的前提 | 真实路网数据 |

## 复现审查

`python .\r18b_ext_reproduction_review.py`：全部 PASS。
- **等价锚点**：rgg/1047512493 vs R18 主运行，3 seed × 6 情景逐订单
  等价（delivered_at/eta/eta0/rider/reject_reason/inserted/wait_insert/
  insert_attempts/assigned_at/cancelled + 7 个 summary 指标）；
- **跨图汇总可复算**：per_graph → median/p25/p75/range/sign 与交付一致；
- **图注入换图**：前 4 图 seed 生成不同图签名；
- **数据完整性**：3 拓扑 × 24 图 × 6 情景，CSV 433 行一致；
- **稳健率可复算**：radial<rgg 23/24、radial<grid 24/24、grid 最高 19/24。

## 对抗审查

主运行全部保留（稳健率、全负利润、反例如实报告）。对抗五部分：
子样本（8/16/24 图）、逐图领先幅度（median 0.388，23/24 正向）、
反例图定位（20260016 = 极端组合）、medium_peak（21/24、24/24）、
eta 口径变体（独立重跑 + 行级重算，12/12、12/12）。未发现标签错置、
约束遗漏或处理/基准不配对。

## 结论边界与路线图

- 图 seed [S]；结论限合成路网域内 24 图实例；真实城市未测；
- 协议塌缩（R13-B）继承：本版本**补测**跨图，不修复派生协议；
  修复 = 重跑 R4–R23，属范围决策；
- R18 的单图边界记录（"跨图稳健性需 R18B-ext 确认"）现已被本版本
  确认——R18 结论的图敏感性部分闭合；
- 后续候选：前瞻性等待（R23 指出的方向）、真实参数校准、
  跨图版 R15/R17（本版本只补 R18 的拓扑层）。

## 与 R0–R23/V1/V2 的关系

- R18 → R18B-ext：**不新增机制**，唯一变化 = 图 seed 显式化（扫描层）；
  配送内核、参数、CRN 协议与 R18 完全一致；
- R18B-ext 不改写 R18 结论：将其从"单图实例"升级为"跨图稳健"，
  并如实记录边界（grid 79% 而非 100%、rgg 有 1/24 反例、提速符号混合）；
- R13-B 的协议观察（_derived 不拼 seed）继承，本版本是其直接补测；
- R0–R23/V1/V2 结论作为历史与基线保留，未被改写。
