---
type: research-result
title: "雨天付费优先外卖配送模拟 R14：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - insertion-window
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-15
---

# 雨天付费优先外卖配送模拟 R14：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附四条边界记录。

> [O] FEASIBLE：在版本 R14、声明域 D（继承 R13 全部机制 + 插入窗口
> INSERT_WINDOW；W=0 与 R13 逐订单等价）、约束集 C 下：
> （1）等待窗口总体不可行——6 情景 × W=4 中 C 净提速 4 格为负
> （high_peak -16.4 分钟），跨 3 seed 的 9 格中 7 格 W=4 净提速为负；
> c_saving 拒单数在 W 扫描下几乎不变（窗口没救回"提速不值"）；
> 窗口买来的额外插单（high_peak W=4 插单率 13%）净提速为负；
> （2）唯一稳健例外：medium_peak × W=2——B 风险跨 seed 3/3 下降
> （0.41/0.52/0.42 → 0.35/0.43/0.31），C 提速均值 0.93 → 3.16 分钟，
> 插单率不丢（小窗口在"半忙"世界有正效果）；
> （3）负载交互：关闭降雨需求弹性后 high_peak × W=4 反而 +12.4
> 分钟（窗口在不挤的世界有用、在挤的世界有害——雨天恰是挤的世界）。
> 该句只说明合成路网域内、[S] 窗口参数下的结论，不说明真实平台
> 或真实市场厚度机制。

## 版本身份元组

```text
R14 = (
  model_spec_id      = r14-insertion-window-1.0,
  code_sha256        = <r14_insertion_window.py 运行期 SHA，见 PUBLICATIONS.md>,
  code_sha256_review = <r14_reproduction_review.py 运行期 SHA，见 PUBLICATIONS.md>,
  code_sha256_adv    = <r14_adversarial_sweep.py 运行期 SHA，见 PUBLICATIONS.md>,
  python             = 3.13.9,
  random_seed_set    = {20260909}（主结果）+ {20260909, 20260910, 20260911}（复现/对抗）,
  CRN_protocol       = 订单级 CRN（继承 R4）；W=0 == R13 逐订单等价（强制检查）;
                       派生流协议未改（R13-B 协议观察：跨 seed 塌缩，修复属范围决策）,
  output_manifest    = r14_results.json, r14_results.csv, r14_grid.csv,
                       r14_adversarial_results.json, r14_adversarial_results.csv,
                       docs/r14-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| 插入窗口 | INSERT_WINDOW_DEFAULT=4.0（扫描 0/2/4/6/8/10/15/20） | [S] |
| 评估次数 | C 到达一次 + 窗口末一次（最多 2 次）；W=0 时 1 次 = R13 | [S] |
| 模型其余参数 | 全部继承 R13（路网/定价/合单/备餐/弹性/动态 ETA/负担/拒绝权） | [S]（[A]/[F] 见 evidence） |
| 文献背景 | 市场厚度（MSOM 2024） | [F] |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| W=0 与 R13 逐订单等价（3 seed × 6 情景） | [O] | 自检 + r14_reproduction_review | 实现忠实于 R13 语义 | 真实平台等价 |
| 窗口总体不可行（W=4 净提速 4/6 为负；跨 seed 7/9 为负） | [O] | r14_results.json + 对抗（3 seed） | 该域内等待税 > 匹配收益 | 市场厚度在真实平台失灵 |
| c_saving 未被窗口救回（拒单数 W 扫描下几乎不变） | [O] | r14_grid.csv | 低载无价值可卖 | 高载同理 |
| medium_peak W=2 稳健正效果（B 风险 3/3 降、提速升） | [O] | 对抗（3 seed） | 小窗口在半忙世界有效（该域内） | 量级推广 |
| 负载交互（无降雨弹性时 high_peak W=4 提速 +12.4） | [O] | 对抗 part 3 | 窗口价值负载依赖 | 真实雨天行为 |
| W=4 插单率变化为轨迹噪声（无系统方向） | [O] | 对抗 part 2 | 窗口不系统提升插单率 | 插单率无意义 |
| 窗口参数/评估次数设计 | [S] | 参数清单 | 域内结论的前提 | 真实调度策略 |
| 文献背景 | [F] | 检索记录（OpenAlex） | 机制借用背景 | 外推为真实参数 |

## 复现审查

`python .\r14_reproduction_review.py .\r14_insertion_window.py`：3 seed ×
6 情景全部 `PASS`。检查：参数清单一致（含 INSERT_WINDOW_DEFAULT）；
**W=0 == R13 逐订单等价**（独立加载 r13 与 r14 模块，summary 与行级
逐项一致）；窗口语义（wait_insert ⟹ 评估 2 次、window_eval_at =
arrival + W、assigned_at == window_eval_at；非池 C 评估 1 次；
n_c_windowed 与行级一致）；行内节点坐标 = 图节点坐标；等餐/承诺/
平台利润指标重算。

## 对抗审查

主运行全部保留：阴性结果（窗口有害）、唯一例外（medium_peak W=2）、
负载交互（无降雨弹性 +12.4）、轨迹噪声（插单率无系统方向）如实报告。
对抗三部分：W 极端值（15/20：延续有害模式，无反转）、多种子（3 seed
× 3 情景 × W∈{0,2,4}：主张 A "W=4 伤害 C" 7/9 成立；主张 B
"medium_peak W=2 亮点" B 风险 3/3、提速 2/3；主张 C "插单率无系统
提升" 成立）、降雨弹性交互（负结果依赖弹性）。未发现标签错置、
约束遗漏或处理/基准不配对。

## 结论边界与路线图

- 窗口只评估两次；事件触发持续重评估未测（可能改变结论）；
- medium_peak W=2 正效果基于小样本（1–2 插单/情景），量级不稳；
- 单图实例（R13 协议塌缩继承）；3-seed 只换订单流没换图；
- 近距分析（被拒 C 离门槛多远）未存盘——"等多久才够"无法精算；
- R14 阴性结果与 R11/R7 同构：约束过滤（低载无价值、高载无余量）
  决定一切。

## 与 R0–R13/V1/V2 的关系

- R13 → R14 是优化阶段第七版：唯一机制变化 = 插入评估时机（窗口）；
  W=0 == R13 逐订单等价（复现审查强制检查），R13 的 [O] 数字在
  W=0 下原样复现；
- R13-B 的协议观察（_derived 不拼 seed）继承：R14 仍是单图实例，
  派生流跨 seed 塌缩；修复属范围决策，未执行；
- R0–R13/V1/V2 结论作为历史与基线保留，未被改写。
