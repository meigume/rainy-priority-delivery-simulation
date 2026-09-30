---
type: research-result
title: "雨天付费优先外卖配送模拟 R28：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - threshold-optimization
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-30
---

# 雨天付费优先外卖配送模拟 R28：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附三条边界记录。

> [O] FEASIBLE：在版本 R28、声明域 D（继承 R27 全部机制 + 阈值模式
> fixed/state；等价锚点 threshold_mode="fixed" 且 pred_min_load=1.0 == R27
> 逐订单等价）、约束集 C 下：
> （1）**P13 弱版本成立**——负载阈值确实影响结果：medium_peak 提速/利润的
> 最优阈值不同（提速 θ*=1.0、利润 θ*=1.25）、low_peak 提速 θ*=1.5、high_peak
> 对阈值完全免疫（恒开）——最优阈值随情景变，R25 的固定 1.0 是简化；
> （2）**P13 强版本未获支持**——medium_peak 的 θ=1.0 只在 1/3 seed 优于
> 邻域（0.75/1.25），2/3 seed 与 0.75 不可区分——"1.0 显著次优"不成立，
> R25 默认在多数 seed 合理；
> （3）**state 模式负结果**——状态依赖阈值（在线骑手占比作状态）在 6 情景
> × 3 seed 整场零差异：供给侧占比不是有效的状态变量（真实状态依赖可能需
> 用未来到达率，R26 已实现需求前瞻）。
> 该句只说明合成路网域内、radial 拓扑单图实例、各声明配置下的结论。

## 版本身份元组

```text
R28 = (
  model_spec_id      = r28-threshold-opt-1.0,
  code_sha256        = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_review = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_adv    = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  python             = 3.13.9,
  random_seed_set    = {20260909,20260910,20260911}（复现/对抗/扫描）,
  CRN_protocol       = 订单级 CRN（继承 R4/R27）；threshold_mode="fixed" 且
                       pred_min_load=1.0 == R27、pred_min_load=0 == R24(True)、
                       pred_min_load=inf 且 load_lookahead=0 == R24(False) == R23
                       （3 seed × 6 情景逐订单）；派生流协议未改（R13-B 协议观察继承）,
  output_manifest    = r28_results.json, r28_results.csv,
                       r28_threshold_scan.json（P13 阈值扫描）,
                       r28_adversarial_results.json, docs/r28-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| THRESHOLD_MODE | "fixed"（默认）；"state"=θ_eff=θ_base×(N_max/N_online)^α | [S] |
| THRESHOLD_ALPHA | 0.5（默认；对抗测 0.5/1.0/2.0/3.0） | [S] |
| PRED_MIN_LOAD | 1.0（默认；扫描 0/0.25/0.5/0.75/1.0/1.25/1.5/2.0） | [S] |
| 模型其余参数 | 全部继承 R27（剩余时间加权/需求前瞻/前瞻预测器/收入/运力等） | [S] |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| threshold_mode="fixed" 且 θ=1.0 == R27（3 seed × 6 情景逐订单） | [O] | 自检 + 复现审查 | 实现忠实于 R27 语义 | 真实平台等价 |
| 锚点 min_load=0 == R24(True)；inf 且 la=0 == R23 | [O] | 自检 + 复现审查 | 恒开/恒关 = 前版原样 | 真实平台等价 |
| 最优阈值随情景变（medium_peak 提速 1.0/利润 1.25、low_peak 1.5、high_peak 免疫） | [O] | r28_threshold_scan | 阈值影响结果（该域内） | 真实平台最优 |
| θ=1.0 只在 1/3 seed 优于邻域（强版本未获支持） | [O] | r28_adversarial | R25 默认在多数 seed 合理 | 1.0 是最优 |
| state 模式（在线骑手占比）本域内整场零差异 | [O] | r28_adversarial | 供给侧占比非有效状态变量 | 状态依赖普遍无效 |
| 阈值/α 参数 | [S] | 参数清单 | 域内结论的前提 | 真实参数 |

## 复现审查

`python .\r28_reproduction_review.py`：全部 PASS。
- **锚点 A**：pred_min_load=inf 且 load_lookahead=0 vs R24(False) vs R23，
  3 seed × 6 情景逐订单；
- **锚点 B**：pred_min_load=0 vs R24(True)，3 seed × 6 情景逐订单；
- **锚点 E**：threshold_mode="fixed" 且 pred_min_load=1.0 vs R27，3 seed × 6
  情景逐订单（R28 核心锚点）；
- **_effective_threshold 语义**：fixed==θ_base；state 骑手少 θ_eff>θ_base；
  骑手齐 θ_eff==θ_base；α 越大越严；
- **P13 扫描可复算**：medium_peak θ*=1.0、low_peak θ*=1.5、high_peak 阈值
  免疫（所有 θ 结果相同）；
- **数据完整**：6 情景，CSV 行数一致。

## 对抗审查

主运行全部保留（P13 部分成立、最优随情景变、state 负结果如实报告）。
对抗三部分：阈值分辨力（θ=1.0 只在 1/3 seed 优于邻域）、high_peak 免疫
（3 seed 逐 seed 唯一提速值）、state vs fixed 差异面（6 情景 × 3 seed 全零
差异）。未发现标签错置、约束遗漏或处理/基准不配对。开发期修正：state 模式
最初用 L_now 作状态导致与判据恒等（θ_eff=θ_base×(L/L_ref)^α ⟺ L^(1-α)≥θ_base，
判据退化为 fixed）——改用在线骑手占比作状态，并抽成 `_effective_threshold`
纯函数单测；该修正不改变 fixed 模式（== R27）。

## 结论边界与路线图

- 阈值/α [S]；radial 单图实例（协议塌缩继承）；
- **P13 部分成立**：阈值影响结果、最优随情景变（弱版本）；"存在显著优于
  1.0 的固定阈值"未获支持（强版本）；
- **state 模式无效的启示**：状态依赖的真实状态变量应是"未来到达率"而非
  在线骑手占比——R26 需求前瞻已是该方向，R28 确认供给侧占比不work；
- 提速/利润的最优阈值冲突（medium_peak 1.0 vs 1.25）暗示：单阈值无法同时
  优化两个目标，P8（动态补偿）可能是更本质的杠杆。

## 与 R0–R27/V1/V2 的关系

- R27 → R28 是优化阶段第二十一版：唯一机制变化 = 阈值模式（fixed/state）；
  threshold_mode="fixed" 且 pred_min_load=1.0 == R27 逐订单等价；
- R28 验证 theory-map P13：弱版本成立（阈值影响结果、最优随情景变）、强
  版本未获支持（1.0 非明显次优）、state 负结果（供给侧占比无效）；
- R13-B 的协议观察（_derived 不拼 seed）继承：radial 仍单图实例；
- R0–R27/V1/V2 结论作为历史与基线保留，未被改写。
