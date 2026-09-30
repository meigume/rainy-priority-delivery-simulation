---
type: research-result
title: "雨天付费优先外卖配送模拟 R29：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - dynamic-compensation
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-30
---

# 雨天付费优先外卖配送模拟 R29：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附三条边界记录。

> [O] FEASIBLE：在版本 R29、声明域 D（继承 R28 全部机制 + B 补偿模式
> fixed/dynamic；等价锚点 b_comp_mode="fixed" == R28 逐订单等价）、约束集
> C 下：
> （1）**P8 弱版本成立**——动态补偿（按 B 实际延误计价）改善平台利润：
> 大世界 6 情景合计 -69.03 → -56.18（少亏 12.85），high_offpeak 少亏 64%；
> 小世界 high_peak 改善随 B_COMP 基准线性增长（+2.41/+4.81/+9.62 对应
> B_COMP=5/10/20）——固定 10 元确实"多赔"（延误只略超 slack 却赔足 10 元）；
> （2）**P8 强版本部分成立但 seed 敏感**——medium_peak 在 dynamic 下
> seed 20260910 盈利 +1.76（3 seed：-11.19/+1.76/-2.41）——动态补偿在个别
> 随机世界下真正翻盘，但多数 seed 仍亏；"系统性翻盘"未获支持，同时
> "不可能翻盘"也被证伪；
> （3）**平台不赚钱根因细化**——从"补偿结构失衡"细化为"收入-成本结构性
> 缺口 + 随机性"：动态补偿是必要但不充分的修复（只修"多赔"、修不了
> "少赚"），收入端（优先费/需求弹性）可能是更本质的杠杆。
> 该句只说明合成路网域内、radial 拓扑单图实例、各声明配置下的结论。

## 版本身份元组

```text
R29 = (
  model_spec_id      = r29-dynamic-comp-1.0,
  code_sha256        = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_review = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_adv    = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  python             = 3.13.9,
  random_seed_set    = {20260909,20260910,20260911}（复现/对抗）,
  CRN_protocol       = 订单级 CRN（继承 R4/R28）；b_comp_mode="fixed" == R28、
                       pred_min_load=0 == R24(True)、pred_min_load=inf 且
                       load_lookahead=0 == R24(False) == R23（3 seed × 6 情景
                       逐订单）；派生流协议未改（R13-B 协议观察继承）,
  output_manifest    = r29_results.json, r29_results.csv,
                       r29_results_dyn.json（dynamic 补偿主结果）,
                       r29_adversarial_results.json, docs/r29-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| B_COMP_MODE | "fixed"（默认）；"dynamic"=B_COMP×max(0,delay-slack)/slack | [S] |
| B_COMP | 10.0（默认；对抗扫描 0/5/10/20） | [S] |
| 模型其余参数 | 全部继承 R28（阈值优化/剩余时间加权/需求前瞻/收入/运力等） | [S] |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| b_comp_mode="fixed" == R28（3 seed × 6 情景逐订单，含利润会计） | [O] | 自检 + 复现审查 | 实现忠实于 R28 语义 | 真实平台等价 |
| 锚点 min_load=0 == R24(True)；inf 且 la=0 == R23 | [O] | 自检 + 复现审查 | 恒开/恒关 = 前版原样 | 真实平台等价 |
| 动态补偿改善利润（合计少亏 12.85；改善随 B_COMP 线性） | [O] | r29_results_dyn + 对抗 | 固定 10 元多赔、动态更准（该域内） | 真实平台/所有配置 |
| medium_peak 1/3 seed 翻盘盈利（+1.76） | [O] | r29_adversarial | 动态补偿能翻盘但 seed 敏感 | 系统性盈利 |
| 平台不赚钱根因 = 收入-成本缺口 + 随机性 | [O] | R12 + R29 | 补偿是必要不充分修复 | 收入端必然有效 |
| 补偿模式/B_COMP | [S] | 参数清单 | 域内结论的前提 | 真实参数 |

## 复现审查

`python .\r29_reproduction_review.py`：全部 PASS。
- **锚点 A**：pred_min_load=inf 且 load_lookahead=0 vs R24(False) vs R23，
  3 seed × 6 情景逐订单；
- **锚点 B**：pred_min_load=0 vs R24(True)，3 seed × 6 情景逐订单；
- **锚点 G**：b_comp_mode="fixed" vs R28，3 seed × 6 情景逐订单（含
  platform_profit 会计一致）；
- **_b_comp_cost 会计**：fixed=10×迟到数；dynamic=10×Σ(max(0,delay-slack)/slack)
  （延误≤slack 不赔、>slack 按比例赔）单测通过；
- **P8 结果可复算**：high_offpeak/high_peak dynamic 利润 > fixed 且未全部盈利；
- **数据完整**：6 情景，CSV 行数一致。

## 对抗审查

主运行全部保留（动态补偿改善利润、未全部翻盘如实报告）。对抗四部分：
B_COMP 基准扫描（改善随基准线性；B_COMP=0 时 fixed==dynamic 自检断言）、
3-seed 稳定性（high_peak 改善 1/3 seed）、全部情景盈利面（medium_peak
seed 20260910 盈利 +1.76——翻盘发现）、阈值交互（high_offpeak 不触发动态）。
未发现标签错置、约束遗漏或处理/基准不配对。开发期修正：对抗脚本初版
B_COMP 扫描参数未传入（_b_comp_cost 读模块级 B_COMP），用 monkeypatch
r29.B_COMP 修复。

## 结论边界与路线图

- 补偿模式/B_COMP [S]；radial 单图实例（协议塌缩继承）；
- **P8 部分成立**：动态补偿改善利润（弱版本）、个别 seed 翻盘（强版本
  seed 敏感）——平台不赚钱从"补偿失衡"细化为"收入-成本缺口 + 随机性"；
- 下一步候选：收入端杠杆（优先费/需求弹性内生，P9）、或补偿进决策
  （动态补偿同时影响插单判断，而非仅会计）——后者可能放大改善。

## 与 R0–R28/V1/V2 的关系

- R28 → R29 是优化阶段第二十二版：唯一机制变化 = B 补偿模式（fixed/dynamic
  会计）；b_comp_mode="fixed" == R28 逐订单等价；
- R29 验证 theory-map P8：弱版本成立（动态补偿改善利润）、强版本部分成立
  但 seed 敏感（个别 seed 翻盘）——R12"平台不赚钱"从绝对结论细化为
  "多数世界不赚钱、个别世界可盈利"；
- R13-B 的协议观察（_derived 不拼 seed）继承：radial 仍单图实例；
- R0–R28/V1/V2 结论作为历史与基线保留，未被改写。
