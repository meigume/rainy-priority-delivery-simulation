---
type: research-result
title: "雨天付费优先外卖配送模拟 R26：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - future-load-predictor
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-23
---

# 雨天付费优先外卖配送模拟 R26：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附四条边界记录。

> [O] FEASIBLE：在版本 R26、声明域 D（继承 R25 全部机制 + 需求前瞻
> 负载投影；等价锚点 load_lookahead=0 == R25、pred_min_load=0 ==
> R24(True)、pred_min_load=inf 且 load_lookahead=0 == R24(False) ==
> R23(stop_eps=0) 逐订单等价）、约束集 C 下：
> （1）**大世界配置（默认 N_RIDERS）high_offpeak 收益明确**——提速
> -0.56 → +0.86（+1.42 分钟，从负转正）、B 风险 0.098 → 0.078
> （-1.96pp）、平台利润 -10 → 0（不再亏损）、系统总时长 -0.30 →
> -0.97——高需求非峰时当前负载未达阈值但 λ 即将上升，需求前瞻
> 提前开预测器等到顺路骑手；
> （2）**效果配置敏感**——小世界配置（对抗，n_riders=8）下
> high_offpeak 提速跨 lookahead 几乎不变（la=0/2/4/6 全 -1.84）、
> 3-seed 不全正（-1.84/+0.37/-1.60），且全情景差异面显示 high_peak
> 有代价（提速Δ=-4.24、B 风险Δ=+0.059、利润Δ=-10）——需求前瞻的
> 收益不能作为普遍结论，只限特定配置；
> （3）**低谷边缘小代价**（大世界）：low_peak/medium_offpeak 各多
> 白等 1 次（fw_waited 0→1），提速略降；
> （4）**高载不变**：high_peak/medium_peak 当前负载已够，需求前瞻
> 无增量（大世界）。
> 该句只说明合成路网域内、radial 拓扑单图实例、各声明配置下的结论。

## 版本身份元组

```text
R26 = (
  model_spec_id      = r26-future-load-predictor-1.0,
  code_sha256        = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_review = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_adv    = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  python             = 3.13.9,
  random_seed_set    = {20260909}（主结果）+ {20260909,20260910,20260911}（复现/对抗）,
  CRN_protocol       = 订单级 CRN（继承 R4/R25）；三环等价锚点（la=0==R25、
                       min_load=0==R24(True)、min_load=inf 且 la=0==R24(False)==R23，
                       3 seed × 6 情景逐订单）；派生流协议未改（R13-B 协议观察继承）,
  output_manifest    = r26_results.json, r26_results.csv,
                       r26_results_la0.json（== R25 基线）,
                       r26_adversarial_results.json, docs/r26-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| LOAD_LOOKAHEAD | 6.0 分钟（默认；扫描 0/2/4/6/12；0=不预测==R25） | [S] |
| PRED_MIN_LOAD | 1.0（默认；扫描 0.5/1.0/1.5；0=恒开，inf=恒关） | [S] |
| 未来负载投影 | (当前在途 + λ(now+L/2)×L) / online(now+L)（存量视角，与 R25 同量纲） | [S] |
| 需求曲线 | λ(t)=lam_eff·c·_shape(t)（模型内确定性已知） | [S] |
| 模型其余参数 | 全部继承 R25（负载感知/前瞻预测器/自适应停止/收入/运力等） | [S] |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| 锚点 la=0 == R25（3 seed × 6 情景逐订单） | [O] | 自检 + 复现审查 | 实现忠实于 R25 语义 | 真实平台等价 |
| 锚点 min_load=0 == R24(True)；inf 且 la=0 == R23 | [O] | 自检 + 复现审查 | 恒开/恒关 = 前版原样 | 真实平台等价 |
| 大世界 high_offpeak 收益（提速转正、B 风险降、利润归零） | [O] | r26_results（大世界默认） | 特定配置下需求前瞻有效（该域内） | 普遍结论/真实平台 |
| 效果配置敏感（小世界不稳健、高载有代价） | [O] | r26_adversarial | 收益限特定配置 | 所有配置皆然 |
| 低谷边缘小代价（白等 1 次） | [O] | r26_results | 该域内行为 | 真实顾客行为 |
| 负载阈值/前瞻视野/投影定义 | [S] | 参数清单 | 域内结论的前提 | 真实参数 |

## 复现审查

`python .\r26_reproduction_review.py`：全部 PASS。
- **锚点 A**：pred_min_load=inf 且 load_lookahead=0 vs R24(False) vs
  R23(stop_eps=0)，3 seed × 6 情景逐订单等价；
- **锚点 B**：pred_min_load=0 vs R24(True)，3 seed × 6 情景逐订单；
- **锚点 C**：load_lookahead=0 vs R25(pred_min_load=1.0)，3 seed × 6
  情景逐订单（R26 核心锚点）；
- **投影量纲**：la=0 退化为 当前在途/在线 == _current_load；la>0
  计入窗口新增；
- **数据完整**：6 情景，CSV 行数一致；
- **主结果可复算**：high_offpeak 需求前瞻生效且提速转正（大世界）。

## 对抗审查

主运行全部保留（大世界 high_offpeak 收益、低谷边缘代价、高载不变
如实报告）。对抗四部分：lookahead 扫描（小世界 high_offpeak 几乎
无效，la=12 略变）、3-seed 稳定性（不全正）、阈值敏感性（thr=1.5
正 vs thr=1.0 负）、全情景差异面（小世界 high_peak 有代价、low_peak/
medium_peak 正向）。未发现标签错置、约束遗漏或处理/基准不配对。
开发期修正：投影量纲流量→存量（初版 λ/online 量纲差一个数量级、
需求前瞻完全不生效，修正后生效；复现审查覆盖量纲回归）。

## 结论边界与路线图

- 前瞻视野/阈值/投影 [S]；radial 单图实例（协议塌缩继承）；
- **需求前瞻收益配置敏感**：大世界 high_offpeak 有效、小世界不稳健
  且高载有代价——后续需大世界跨 seed 钉稳或换数据驱动预测器；
- 平台利润结构性亏损（R12）不受影响（除 high_offpeak 局部）。

## 与 R0–R25/V1/V2 的关系

- R25 → R26 是优化阶段第十九版：唯一机制变化 = 需求前瞻负载投影
  （当前负载不足时看未来负载）；la=0 == R25 逐订单等价；
- R26 在大世界 high_offpeak 验证"需求前瞻"有价值，但配置敏感——
  R25 的"当前负载"仍是主要信号，需求前瞻是特定配置的增量；
- R13-B 的协议观察（_derived 不拼 seed）继承：radial 仍单图实例；
- R0–R25/V1/V2 结论作为历史与基线保留，未被改写。
