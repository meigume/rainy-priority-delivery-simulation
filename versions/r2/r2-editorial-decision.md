---
type: research-result
title: "雨天付费优先外卖配送模拟 R2：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-11
---

# 雨天付费优先外卖配送模拟 R2：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`）。

> [O] FEASIBLE：在版本 R2、声明域 D、约束集 C 下，平台选择单元域内
> 可行域非空（183/216 格点，n_candidates=2；默认参数 3 seed 复现；
> 与 V2 n_candidates=2 逐单元交叉验证一致，与 R1 等价对比一致）。
> 平台选择（选预测系统增量最小者）整体压低而非推高 B 实际破线率
> （216 格点中 84 下降、33 上升、99 持平；下降集中于高风险区，上升
> 集中于 slack=5 薄承诺处且幅度小）；可分离性被选择弱化——delta
> 通过改变合格候选集合间接影响被选 B 风险（72 组中 15 组变化）。
> 该句只说明合成随机+选择域内的概率可行性，不说明真实平台、因果
> 效应或制度结论。

## 版本身份元组

```text
R2 = (
  model_spec_id      = r2-selection-unit-1.0,
  code_sha256        = 6C1C6C18C4D417BBF8F8BD6E68C1CE2D4C4879BD698C13CC408B90E9A5A93E10
                       （r2_selection_unit.py）
  code_sha256_review = 7B998BD2F35E09605AD002173ECC0C4BAA702DB60998981051C7CABC79450651
                       （r2_reproduction_review.py）
  code_sha256_sweep  = 3B90934EA3931F0C38B57543BEECE11ABF40B3EAAAB543ADB04EB59BBCCC6D62
                       （r2_adversarial_sweep.py）
  python             = 3.13.9,
  random_seed_set    = {20260909, 20260910, 20260911}（复现）；20260909（对抗网格）,
  CRN_protocol       = 同一批单元抽取（含每路段乘数）同时喂给基准/处理；
                       同路段 A_i->B_i、CM->CC 两模式共用同一乘数,
  output_manifest    = r2_results.json, r2_results.csv, r2_adversarial_results.csv,
                       docs/r2-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| 路段雨天乘数 `1+s*(0.55+0.45u)` | s∈{0.05,0.35,0.70} | [S]；量级背景见 [A]（北京雨速降幅，`evidence.md`） |
| 基础速度 V0 | 0.4 km/min | [S] |
| B 保护窗口 SLACK（扫描） | {5,10,15,20} 分钟，默认 10 | [S] |
| C 最低提速 delta（扫描） | {0.5,1.0,2.0} 分钟，默认 1.0 | [S] |
| B 风险约束 alpha（扫描） | {1%,5%,10%}，默认 10% | [S] |
| 候选 A 数（扫描） | {1,2,3}，默认 2 | [S] |
| 平台选择规则 | 合格候选（预测 B 风险≤alpha 且 C 节省≥delta）中选预测系统增量最小者 | [S]（研究计划既定规则） |
| 几何生成与骑手池 | 与 R0–R1/V2 一致 | [S] |
| 准入预测 | 期望乘数；预测 B 风险退化为 0/1 | [S]（V3 改为多次抽样） |

与 R1 的唯一机制差异：**候选 A 从 1 个变为 2–3 个并启用平台选择规则**；
随机抽取顺序、选择规则与输出字段与 V2 完全一致（n_candidates=k 等价）。

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| 选择域可行域非空（183/216 格点；3 seed 复现） | [O] | r2_adversarial_results.csv、复现日志 | 合成随机+选择域内存在可行点 | 真实平台可行、因果 |
| 选择整体压低 B 风险（84↓/33↑/99→；高风险区降幅大） | [O] | r2_adversarial_results.csv | “选增量最小”规则偏向保护 B（该域内） | 任何选择规则都保护 B |
| 上升集中于 slack=5 薄承诺处（+2–3pp） | [O] | r2_adversarial_results.csv | 薄承诺下多候选扩大准入面带来边际风险 | 平台应减少候选数 |
| 可分离性被弱化：delta 经合格集合影响 B 风险（15/72 组） | [O] | r2_adversarial_results.csv | 准入面大小是第三个旋钮 | 两约束已完全耦合 |
| 准入率随候选数上升（如 high_offpeak 45.4%→67.9%），C 提速/未兑现基本不变 | [O] | r2_results.json | 多候选增加插单机会而非提速质量 | 更多候选总是更好 |
| R2(n=2) 与 V2 逐单元一致、R2(n=1) 与 R1 等价 | [O] | r2_reproduction_review.py | 规格等价性已钉死 | 推广到其他版本 |
| 合成参数与规则 | [S] | 参数清单 | 域内结论的前提 | 平台事实或最优规则 |
| 文献背景 | [F]/[A] | `evidence.md` | 建模对象与量级背景 | 外推为真实参数 |

## 复现审查

`python .\r2_reproduction_review.py .\r2_selection_unit.py`：3 seed × 6
情景全部 `PASS`；逐单元重算覆盖逐候选预测、eligible 过滤、选择 argmin、
实际到达、B 风险、未兑现与边界。交叉验证两层：**R2(n=2) vs V2(n=2)**
同 seed/情景逐单元逐字段数值一致（含选择与拒绝原因）；
**R2(n=1) vs R1** 汇总与逐单元等价（拒绝原因按单候选双败口径映射）。

## 对抗审查

216 格点（6 情景 × alpha{1%,5%,10%} × delta{0.5,1,2} × slack{5,10,15,20}），
每格点同时跑 n=1/2/3：183 可行（n=2）、33 失败保留；选择归因
（n1→n2 的 B 风险方向）与可分离性弱化（15/72 组）全部量化并保留；
未兑现例与 mixed 拒绝例如实保留。未发现标签错置、约束遗漏或
处理/基准不配对。

## 结论边界与路线图

- R2 只回答"这一种选择规则"：换成其他规则（风险最小、距离最近）是
  后续问题，本裁决不延伸。
- 每个格点单 seed；alpha=1% 达标需 V4 多 seed 上界验证。
- R3（下一步）：把准入预测从期望时间换成决策前多次抽样（蒙特卡洛），
  检验 V2/R1 反复出现的"预测乐观"能否被修好——这是准入这道门本身
  的修复。

## 与 R0/R1/V1/V2 的关系

- R1 → R2 只加"多候选 + 选择规则"：选择不是 B 风险的来源，反而在
  高风险区大幅降低它；可分离性从"严格"弱化为"受准入面影响"。
- R2 与 V2 规格等价（n_candidates=k），V2 的 54 格点结果因此被 R2 的
  216 格点 + 选择归因覆盖并扩展；V2 保持历史记录。
- R0/R1 结论作为基线保留；V1 保持历史记录（`REVISE-UNDETERMINED`）。
