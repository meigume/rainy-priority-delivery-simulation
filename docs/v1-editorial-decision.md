---
type: research-result
title: "雨天优先插单模拟 V1：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - rainy-food-delivery
status: revise-undetermined
created: 2026-09-09
---

# 雨天优先插单模拟 V1：编辑裁决

## 裁决

`REVISE-UNDETERMINED`。V1 的 B/C 队列模型在预先声明网格中发现了候选点，但它未实现研究协议所要求的在途 A—B—C 空间插单、骑手和平台口径，也未附完整 claim ledger 与版本清单。因此候选点只作为下一版模型的调试发现，不能构成已接受的可行域结论。

主张标签为 `[O]`：模拟观察结果。

## 首轮判据

候选点同时满足：

1. 至少一个 C 被准入；
2. 预测 C 节省不少于 `delta`，预测 B 风险不超过 `alpha`；
3. 实际 C 平均到达时间早于普通派单；
4. 优先模式中 B 的实际 `P(actual_arrival > promised_eta + 10)` 不超过 `alpha`。

## 版本身份与证据

```text
code: priority_simulation.py
code_sha256: F5C73CB6B18B179D5B425AB0A102F9E3A333DE85626986D72412BA303A76C862
python: 3.13.9
seeds: 20260909, 20260910, 20260911 (复现); 20260909 (对抗网格)
CRN: 同一 seed 生成相同订单、释放时间、服务时间、C 标记
```

- `[F]/[A]/[S]` 参数边界：[[rainy-food-delivery-priority-simulation-evidence]]。
- `[S]` 对抗域：`alpha ∈ {0.01, 0.05, 0.10}`，`delta ∈ {0.5, 1.0, 2.0}` 分钟，订单数 `{80,160}`，骑手数 `{8,18}`，六种雨天/峰期情景。
- `[O]` 输出：`analysis/rainy_priority/results.json`、`analysis/rainy_priority/adversarial_results.csv`。

## 复现审查

`reproduction_review.py` 对 seed `20260909`、`20260910`、`20260911` 均通过。检查覆盖：订单 ID 和随机指纹成对一致、C 逐单准入条件、B 实际到达风险、C 实际到达差、有限值/概率边界和关键字段。

## 对抗审查

预先声明网格共 216 个点，其中 27 个符合首轮可行性判据。示例候选点：

```text
scenario=low_offpeak, alpha=0.05, delta=0.5,
n_orders=160, n_riders=18, n_admitted=13,
actual_B_risk=0.0074627, C_actual_savings=0.911347 minutes,
C_unfulfilled_speedup_rate=0.461538
```

`high_peak` 的 36 个网格点均未形成候选点；其余高峰和中/高雨情景也出现大量无准入区域。该失败区间不能外推为现实平台必然失败，只能说明当前合成版本下风险约束阻断了插单。

## 结论边界

此版本没有真实路网、备餐、在途 A、骑手异质性、价格/收入分成或平台隐藏规则；预测准入使用期望服务时长，实际风险使用模拟完成后的实际到达。完成 V2 的空间 A—B—C 单元、claim ledger 与完整版本清单后，才可重新提交、复现和对抗审查。
