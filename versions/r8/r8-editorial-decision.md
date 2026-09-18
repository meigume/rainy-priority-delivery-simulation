---
type: research-result
title: "雨天付费优先外卖配送模拟 R8：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-11
---

# 雨天付费优先外卖配送模拟 R8：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附三条边界记录。

> [O] FEASIBLE：在版本 R8、声明域 D、约束集 C 下，动态 ETA 域内
> 存在 alpha=1% 可达格点——medium_offpeak（λ=0.2、alpha=1%、
> delta=1.0、CAP=20、dynamic）B 违约率 0 ≤ 1% 且 C 提速 1.92 ≥ delta
> （frozen 同格点违约率 3.9% 不可达）；B 违约率整体从 frozen 的
> 2%–41% 降至 dynamic 的 0%–6.8%；复现审查 3 seed × 6 情景 PASS
> （frozen 与 R6 逐订单一致、承诺指标逐订单重算一致）。
> 边界记录一：峰期仍不可达（medium_peak 2.3%、high_peak 6.8%），
> 动态 ETA 非万能药；边界记录二：代价为承诺稳定性——每 B 订单承诺
> 被推迟 0.5–8.6 分钟（峰期最重），且初始承诺口径违约率（b_eta0_risk
> 2%–40%）显示迟到被转化为"更新过的迟到"；边界记录三：1% 格点
> 为单 seed 可达性证据，统计钉稳需 V4 协议 200-seed 复核。
> 该句只说明合成系统域内、动态承诺机制下的可行性，不说明真实平台、
> 消费者对承诺推迟的接受度或制度结论。

## 版本身份元组

```text
R8 = (
  model_spec_id      = r8-dynamic-eta-1.0,
  code_sha256        = 1E54CE9FB794BA07C48AC13096D98AD2785C42A476A25477846E76C5A034BB89
                       （r8_dynamic_eta.py）
  code_sha256_review = 92F8A7CE9724739F49176501F77AEE8F7C0FB61E99B4C89A39236DFBE6D6A92C
                       （r8_reproduction_review.py）
  python             = 3.13.9,
  random_seed_set    = {20260909, 20260910, 20260911}（复现）；20260909（网格）,
  CRN_protocol       = 继承 R6；frozen 模式必须与 R6 逐订单一致,
  output_manifest    = r8_results.json, r8_results.csv, r8_grid.csv,
                       docs/r8-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| 承诺机制 | frozen（派单时冻结，= R6）/ dynamic（骑手链变化即重估所有未完成 B 的 ETA = 期望送达） | [S] |
| 重估触发 | 新订单追加到骑手链、插单成功后 | [S] |
| 承诺稳定性指标 | 每 B 订单的推迟次数/推迟分钟（重估时新 ETA > 旧 ETA 即记） | [S] |
| 初始承诺口径 | b_eta0_risk：实际到达 > 派单时 ETA + slack | [S] |
| 模型其余参数 | 全部继承 R6（订单流、骑手池、MC 预测、负担记账、拒绝权、CAP） | [S]（[A]/[F] 见 `evidence.md`） |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| 动态 ETA 使 B 违约率 2%–41% → 0%–6.8% | [O] | r8_grid.csv | 承诺机制是违约的主因之一（该域内） | 真实平台承诺机制 |
| 首个 alpha=1% 可达格点（medium_offpeak dynamic） | [O] | r8_grid.csv | 修承诺可使 1% 部分可达（该域内） | 1% 已全面达标 |
| 峰期仍不可达（medium_peak 2.3%、high_peak 6.8%） | [O] | r8_grid.csv | 动态 ETA 非万能 | 峰期不可能 |
| 承诺推迟代价（0.5–8.6 分/单；b_eta0_risk 2%–40% 仍高） | [O] | r8_grid.csv | 迟到被转化为更新过的迟到 | 消费者接受承诺推迟 |
| 插单率随动态 ETA 上升（如 low_peak 9.1%→18.2%） | [O] | r8_results.json | 准入口径随承诺机制连锁变化 | 更多插单总是更好 |
| R8(frozen) 与 R6 逐订单一致；承诺指标重算一致 | [O] | r8_reproduction_review.py | 版本等价与指标正确 | 推广到其他版本 |
| 承诺机制与指标定义 | [S] | 参数清单 | 域内结论的前提 | 平台规则、消费者效用 |
| 文献背景 | [F]/[A] | `evidence.md` | 建模对象与量级背景 | 外推为真实参数 |

## 复现审查

`python .\r8_reproduction_review.py .\r8_dynamic_eta.py`：3 seed × 6
情景全部 `PASS`。检查：参数清单（含 ETA_MODES）与模块常量一致；
frozen 与 R6 逐订单行为字段与汇总一致（交叉验证）；承诺指标逐订单
重算（b_risk 用最终 eta、b_eta0_risk 用 eta0、deferral 均值、结构
性质：推迟非负、frozen 无推迟、dynamic 存在重估）；汇总与边界。

## 对抗审查

36 格点 × 2 模式（6 情景 × alpha{1%,5%,10%}）全部保留于 `r8_grid.csv`：
frozen 对照（2 个 5%/10% 可行格点）与 dynamic（3 个 1% 可行格点：
medium_offpeak 全 alpha；low 系因 C 提速不达标不可行）如实记录；
峰期不可达格点保留；未发现标签错置、约束遗漏或处理/基准不配对。

## 结论边界与路线图

- 1% 可达格点为单 seed 可达性证据：统计钉稳需 V4 协议 200-seed 复核
  （下一优先级）；
- 承诺稳定性（推迟 0.5–8.6 分）的消费者价值是 [S] 口径，无数据可判；
- 动态 ETA 为点估计重估：置信带、按消费者偏好调 slack 均属扩展；
- 峰期 1% 仍不可达的剩余根因未分解（ETA 更新后的剩余扰动）。

## 与 R0–R7/V1/V2 的关系

- R7 → R8 是第一个"优化版本"：修承诺机制而非加复杂度；R8(frozen)
  与 R6 逐订单一致证明优化未污染旧世界。
- R8 打破了 V4/V5 的"alpha=1% 系统层不可达"——该结论现在限定为
  "frozen 承诺机制下不可达"；R0–R7/V1/V2 结论作为历史与基线保留，
  未被改写。
