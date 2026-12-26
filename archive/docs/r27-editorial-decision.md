---
type: research-result
title: "雨天付费优先外卖配送模拟 R27：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - time-weighted-load
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-23
---

# 雨天付费优先外卖配送模拟 R27：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附四条边界记录。

> [O] FEASIBLE：在版本 R27、声明域 D（继承 R26 全部机制 + 剩余时间
> 加权负载；等价锚点 weight_mode="count" 且 load_lookahead=0 == R25
> 逐订单等价）、约束集 C 下：
> （1）**medium_peak/low_offpeak 有真实收益**——大世界 medium_peak
> 提速 +0.79 → +1.74（+0.95）、B 风险 0.024 → 0.012（-1.2pp）、
> 系统总时长 -0.34 → -1.28；low_offpeak 提速 -1.78 → -1.01（+0.77）
> ——time 负载区分"刚出发 vs 马上送完"的骑手，预测器开关更准；
> （2）**跨阈值/跨前瞻稳健**——对抗小世界下 medium_peak 的 time 优势
> 在所有阈值（0.5/1.0/1.5）与所有前瞻视野（0/3/6/12）下成立
> （Δ=+2.93/+1.15、+3.36/+2.93/+2.93/+4.11）；
> （3）**3-seed 下提速 1/3 变差、high_offpeak/low_peak 有代价**——
> medium_peak deltas=[+2.93,-1.64,+1.9]（time 不全优）；high_offpeak
> 大世界提速 +0.86 → -1.37（-2.23）、平台利润 0 → -10（把 R26 需求
> 前瞻收益抵消）；low_peak 提速 -1.10 → -2.05（-0.95）；
> （4）**匹配时机线系统模式**——R23-R27 全部显示"B 风险维度稳健、
> 提速维度 seed 敏感"，负载度量改进（R25 负载感知、R26 需求前瞻、
> R27 剩余时间加权）都没能打破。
> 该句只说明合成路网域内、radial 拓扑单图实例、各声明配置下的结论。

## 版本身份元组

```text
R27 = (
  model_spec_id      = r27-time-weighted-load-1.0,
  code_sha256        = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_review = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_adv    = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  python             = 3.13.9,
  random_seed_set    = {20260909}（主结果）+ {20260909,20260910,20260911}（复现/对抗）,
  CRN_protocol       = 订单级 CRN（继承 R4/R26）；weight_mode="count" 且
                       load_lookahead=0 == R25、pred_min_load=0 == R24(True)、
                       pred_min_load=inf 且 load_lookahead=0 == R24(False) == R23
                       （3 seed × 6 情景逐订单）；派生流协议未改（R13-B 协议观察继承）,
  output_manifest    = r27_results.json, r27_results.csv,
                       r27_results_count.json（== R26 基线）,
                       r27_adversarial_results.json, docs/r27-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| LOAD_WEIGHT_MODE | "time"（默认）；"count" == R25/R26 负载原样 | [S] |
| 剩余时间加权 | 进行中段剩余 + 后续段时长 + 等餐剩余，除以在线骑手 | [S] |
| PRED_MIN_LOAD | 1.0（默认；扫描 0.5/1.0/1.5） | [S] |
| LOAD_LOOKAHEAD | 6.0（默认；扫描 0/3/6/12） | [S] |
| 模型其余参数 | 全部继承 R26（需求前瞻/负载感知/前瞻预测器/收入/运力等） | [S] |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| weight_mode="count" 且 load_lookahead=0 == R25（3 seed × 6 情景逐订单） | [O] | 自检 + 复现审查 | 实现忠实于 R25 语义 | 真实平台等价 |
| 锚点 min_load=0 == R24(True)；inf 且 la=0 == R23 | [O] | 自检 + 复现审查 | 恒开/恒关 = 前版原样 | 真实平台等价 |
| medium_peak/low_offpeak 收益（提速/B 风险/系统时长改善） | [O] | r27_results + 对抗 | 特定情景下 time 负载更准（该域内） | 普遍结论/真实平台 |
| 跨阈值/跨前瞻稳健（medium_peak） | [O] | r27_adversarial | 该域内 time 优势稳健 | 所有配置皆然 |
| 3-seed 提速 1/3 变差；high_offpeak/low_peak 代价 | [O] | r27_adversarial | 提速 seed 敏感（继承 R24-R26 模式） | 时间加权普遍更好 |
| 权重模式/阈值/前瞻 | [S] | 参数清单 | 域内结论的前提 | 真实参数 |

## 复现审查

`python .\r27_reproduction_review.py`：全部 PASS。
- **锚点 A**：pred_min_load=inf 且 load_lookahead=0 vs R24(False) vs
  R23(stop_eps=0)，3 seed × 6 情景逐订单；
- **锚点 B**：pred_min_load=0 vs R24(True)，3 seed × 6 情景逐订单；
- **锚点 C**：weight_mode="count" 且 load_lookahead=0 vs R25，3 seed ×
  6 情景逐订单（R27 核心锚点）；
- **负载指标**：count=在途/在线（与 R25 一致）；time=剩余时间/在线
  （进行中段按剩余、后续段按时长、等餐按剩余）；两模式确实不同；
- **数据完整**：6 情景，CSV 行数一致；
- **主结果可复算**：time 与 count 有差异；medium_peak 改善。

## 对抗审查

主运行全部保留（medium_peak/low_offpeak 收益、high_offpeak/low_peak
代价如实报告）。对抗四部分：全情景差异面（量化收益/代价）、3-seed
稳定性（medium_peak 1/3 变差、high_offpeak 无稳定改善）、阈值敏感性
（time 跨阈值优于 count）、前瞻交互（time 与需求前瞻叠加不抵消）。
未发现标签错置、约束遗漏或处理/基准不配对。

## 结论边界与路线图

- 权重模式/阈值/前瞻 [S]；radial 单图实例（协议塌缩继承）；
- **匹配时机线系统模式**：R23-R27 的提速收益始终 seed 敏感——负载
  度量改进没能打破"B 风险稳健、提速敏感"模式；后续需跨 seed 钉稳
  或换数据驱动预测器，或接受"提速维度不可稳健声明"；
- 平台利润结构性亏损（R12）不受影响（除局部情景）。

## 与 R0–R26/V1/V2 的关系

- R26 → R27 是优化阶段第二十版：唯一机制变化 = 负载权重（count →
  time 剩余时间加权）；weight_mode="count" 且 load_lookahead=0 ==
  R25 逐订单等价；
- R27 在 medium_peak/low_offpeak 验证"剩余时间加权"更准，但
  high_offpeak 抵消 R26 需求前瞻收益、low_peak 变差——负载度量是
  情景依赖的权衡；
- 确认 R23-R27 的系统模式：B 风险维度稳健、提速维度 seed 敏感；
- R13-B 的协议观察（_derived 不拼 seed）继承：radial 仍单图实例；
- R0–R26/V1/V2 结论作为历史与基线保留，未被改写。
