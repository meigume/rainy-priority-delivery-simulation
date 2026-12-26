---
type: research-result
title: "雨天付费优先外卖配送模拟 R6：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-11
---

# 雨天付费优先外卖配送模拟 R6：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附两条边界记录。

> [O] FEASIBLE：在版本 R6、声明域 D、约束集 C 下，骑手负担 + 拒绝权
> 单元域内存在可行格点（90 格点中 7 个；CAP=15/20/∞ 且 alpha≥5% 的
> 非峰期格点），插单发生、C 提速 ≥ delta、处理世界 B 风险 ≤ alpha、
> 且被接受的插单绕行负担 ≤ A_DETOUR_CAP；复现审查 3 seed PASS
> （CAP=∞ 与 R4 逐订单一致、负担重算一致）。
> 边界记录一：A 的每次插单负担为 3.3–4.5 km、9.7–16.7 分钟（p50）——
> 首次量化；拒绝权实质存在——CAP=10 分钟时中雨非峰插单率降为 0
> （全部候选 A 的绕行负担超阈值）。
> 边界记录二：A 的负担与拒绝权把可行带进一步收窄（同条件 V5 更多格点
> 可行），且负担–拒绝权衡无免费区间（阈值紧则 C 受损，松则 A 受累）。
> 该句只说明合成系统域内、A 有拒绝权时的可行性，不说明真实平台、
> 因果效应、报酬（R7）或制度结论。

## 版本身份元组

```text
R6 = (
  model_spec_id      = r6-rider-burden-1.0,
  code_sha256        = 36CCF2F702E17C0797B4D61C7853334BC380B6E80D9DEBBAF3EB5A08ABA760E8
                       （r6_rider_burden.py）
  code_sha256_review = 2ACF5D1E5D0F44E92FFD1AAFDDAF6EB5D2C961F990B87C69C75824CF8F7007CF
                       （r6_reproduction_review.py）
  code_sha256_sweep  = 33DB6E80059D3853AFEB329F671A8CFFB1C835E4BA8B98A1DDFD0463780AE81B
                       （r6_adversarial_sweep.py）
  python             = 3.13.9,
  random_seed_set    = {20260909, 20260910, 20260911}（复现）；20260909（对抗网格）,
  CRN_protocol       = 继承 R4（订单级共享）；CAP=∞ 配置必须与 R4 逐订单一致,
  output_manifest    = r6_results.json, r6_results.csv, r6_adversarial_results.csv,
                       docs/r6-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| 拒绝规则 | A 在期望绕行时间（A→CM+CM→CC）> A_DETOUR_CAP 时拒绝；平台按预测增量询问候选，全拒则 C 回退 | [S] |
| A_DETOUR_CAP（扫描） | {5, 10, 15, 20, ∞} 分钟，默认 20 | [S] |
| 负担度量 | 骑手累计 km/分钟（leg 级）；插单 detour_km/min；被插 B 推迟 | [S] |
| 模型其余参数 | 全部继承 R4（订单流、骑手池、MC 预测、ETA、备餐=0） | [S]（[A]/[F] 见 `evidence.md`） |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| A 的插单负担首次量化（p50：3.3–4.5 km、9.7–16.7 分） | [O] | r6_results.json | 该合成域内 A 的绕行负担量级 | 真实骑手负担、报酬含义 |
| 拒绝权实质性（CAP=10 时中雨非峰插单率 0） | [O] | r6_adversarial_results.csv | 绕行负担普遍超 10 分钟（该域内） | 平台应降低 CAP |
| 可行格点 7/90（CAP 紧则无插单） | [O] | r6_adversarial_results.csv | A 有拒绝权时可行带更窄 | 真实平台不可行 |
| 负担–拒绝权衡无免费区间 | [O] | r6_adversarial_results.csv | 权衡方向清楚 | 存在最优阈值 |
| R6(CAP=∞) 与 R4 逐订单一致 | [O] | r6_reproduction_review.py | 版本等价性钉死 | 推广到其他版本 |
| 负担记账守恒（legs km 总和 = 骑手总里程） | [O] | r6_reproduction_review.py | 记账一致 | — |
| 拒绝规则与阈值 | [S] | 参数清单 | 域内结论的前提 | 平台事实或真实骑手偏好 |
| 文献背景 | [F]/[A] | `evidence.md` | 建模对象与量级背景 | 外推为真实参数 |

## 复现审查

`python .\r6_reproduction_review.py .\r6_rider_burden.py`：3 seed × 6
情景全部 `PASS`。检查：CAP=∞（永不拒绝）与 R4 逐订单字段与汇总一致
（交叉验证发现并修复一处拒绝原因口径 bug：约束混合失败曾误标
rider_refused）；负担重算（插单 C 的 detour_km/min 由 A 位置与 C
坐标重算；legs km 总和与骑手总里程守恒）；拒绝率与汇总重算；边界。

## 对抗审查

90 格点（6 情景 × CAP{5,10,15,20,∞} × alpha{1%,5%,10%}，delta=1.0）：
7 可行、83 失败保留；CAP 归因表（插单率/拒绝率/B 风险/C 提速/A 负担
随 CAP 变化）量化；插单可行例（含 A 负担明细）、rider_refused 拒绝例、
未兑现例如实保留。未发现标签错置、约束遗漏或处理/基准不配对。

## 结论边界与路线图

- R6 每格点单 seed：结论形态级，统计钉稳需 V4 协议重跑（R6 格点）；
- 负担与报酬分开建模：A 愿意扛多少取决于 R7 的报酬结构——两者必须
  合起来看；
- 拒绝规则只有一种；无抢单、无拒单补偿；备餐=0 等 [S] 简化继承 R4；
- R7（下一步，蓝图最后一级）：骑手基础报酬、额外里程成本、优先费
  分成、B 延误补偿、平台利润，及平台分配 vs 抢单 vs 禁止插单三种制度
  比较——回答被推迟的第一层问题（整体效率、骑手收益）。

## 与 R0–V5/V1/V2 的关系

- R4 → R6 只加"负担记账 + 拒绝权"：A 的代价从隐形变显性、从不可拒
  变可拒；R6(CAP=∞) 与 R4 等价（交叉验证）证明新机制没有污染旧世界。
- V4/V5 的可行带在 A 有拒绝权时进一步收窄（7/90 格点）——人的维度
  是真实的约束，不是装饰。
- R0–V5/V1/V2 结论作为历史与基线保留，未被改写。
