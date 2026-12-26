---
type: research-result
title: "雨天付费优先外卖配送模拟 R9：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-11
---

# 雨天付费优先外卖配送模拟 R9：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附三条边界记录。

> [O] FEASIBLE：在版本 R9、声明域 D、约束集 C 下，备餐时间域内存在
> alpha=1% 可达格点——medium_offpeak（PREP_MAX=0 与 5，B 违约 0、
> C 提速 1.92/1.42）与 high_offpeak（PREP_MAX=5，B 违约 0、C 提速
> 1.28）共 3 个 1% 格点；复现审查 3 seed × 6 情景 PASS（PREP_MAX=0
> 与 R8 逐订单一致、等餐与承诺指标逐订单重算一致）。
> 边界记录一：备餐时间在系统层被骑手赶路时间大量吸收（PREP_MAX=10
> 时平均等餐仅 0.5–2 分钟，非 5 分钟）——备餐与骑手时间是重叠而非
> 相加；边界记录二：备餐是双刃剑——适度（PREP=5）提升插单相对价值
> （高雨非峰新增 1% 格点），过度（PREP=10）摧毁全部 1% 可达（插单
> 优势消失、medium_offpeak 插单率归零）；边界记录三：备餐与峰期组合
> 放大 B 风险（high_peak：6.8%→9.1%→11.4%）与承诺推迟（8.6→9.7
> 分/单）。
> 该句只说明合成系统域内、[S] 备餐分布下的可行性，不说明真实出餐
> 分布、消费者等待偏好或制度结论。

## 版本身份元组

```text
R9 = (
  model_spec_id      = r9-prep-time-1.0,
  code_sha256        = 404D1C74F767A742F5D5F6498FE76280B604F243FDBA1A6CD693A43593C4D52A
                       （r9_prep_time.py）
  code_sha256_review = 73DD3802641572BE3EBF50DD636293A206E666EE1815773CB4C20C16A2765931
                       （r9_reproduction_review.py）
  python             = 3.13.9,
  random_seed_set    = {20260909, 20260910, 20260911}（复现）；20260909（网格）,
  CRN_protocol       = 继承 R8；PREP_MAX=0 必须与 R8 逐订单一致,
  output_manifest    = r9_results.json, r9_results.csv, r9_grid.csv,
                       docs/r9-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| 备餐时间 | 每订单 prep ~ U(0, PREP_MAX)，独立派生流（与订单流解耦） | [S] |
| PREP_MAX（扫描） | {0, 5, 10} 分钟，默认 5 | [S] |
| 等餐 | 骑手到商家若餐未好（t_ready > 到达）则等待；等待计入链与 ETA | [S] |
| 插单预测 | A 到 CM 后 max(到达, t_ready) 再送餐（含等餐） | [S] |
| 模型其余参数 | 全部继承 R8（订单流、骑手池、MC 预测、负担、拒绝权、动态 ETA） | [S]（[A]/[F] 见 `evidence.md`） |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| PREP_MAX=0 与 R8 逐订单一致 | [O] | r9_reproduction_review.py | 备餐关闭 = R8 | 推广到其他版本 |
| 备餐被骑手时间大量吸收（PREP=10 时等餐 0.5–2 分） | [O] | r9_results.json | 备餐与骑手时间重叠（该域内） | 真实平台出餐不贵 |
| 适度备餐新增 1% 格点（high_offpeak PREP=5）、过度备餐摧毁全部 1% | [O] | r9_grid.csv | 备餐是插单价值的双刃剑（该域内） | 平台应调备餐 |
| 备餐×峰期放大 B 风险（high_peak 6.8%→11.4%）与承诺推迟 | [O] | r9_grid.csv | 峰期无富余吸收备餐 | 真实峰期必然 |
| prep 分布（均匀 U(0,PREP_MAX)） | [S] | 参数清单 | 域内结论的前提 | 真实出餐分布 |
| 文献背景 | [F]/[A] | `evidence.md` | 建模对象与量级背景 | 外推为真实参数 |

## 复现审查

`python .\r9_reproduction_review.py .\r9_prep_time.py`：3 seed × 6 情景
全部 `PASS`。检查：参数清单一致；PREP_MAX=0 与 R8 逐订单行为字段与
汇总一致（含承诺指标）；等餐重算（wait_min = pickup_done − 取餐段
开始 − 取餐段时长；t_ready = arrival + prep_time；PREP=0 时等餐恒 0）；
承诺指标重算（继承 R8）；边界。

## 对抗审查

54 格点（3 档 PREP × 6 情景 × alpha{1%,5%,10%}）保留于 `r9_grid.csv`：
1% 列显示 PREP=0 有 1 个可行、PREP=5 有 2 个、PREP=10 无——双刃剑
形态跨格点一致；峰期恶化格点保留；未发现标签错置、约束遗漏或
处理/基准不配对。

## 结论边界与路线图

- prep 为 [S] 均匀分布：真实出餐长尾未测（可能改变"被吸收"量级）；
- 峰/非峰共用 PREP_MAX：真实峰期备餐更长未建模；
- 1% 格点单 seed：钉稳需 V4 协议；
- 下一步 ②：雨天需求/供给弹性（订单量与骑手数随雨天变化）——与
  备餐自然耦合（雨天商家更忙、出餐更慢、骑手更少）。

## 与 R0–R8/V1/V2 的关系

- R8 → R9 是优化阶段第二版：加备餐时间这一最基础的现实机制；
  R9(PREP=0) 与 R8 逐订单一致证明新机制未污染旧世界。
- R8 的 1% 可达结论在 R9 中延伸：适度备餐下可达格点增多（2 个）、
  过度备餐下消失——"1% 可达"现在带上了备餐条件。
- R0–R8/V1/V2 结论作为历史与基线保留，未被改写。
