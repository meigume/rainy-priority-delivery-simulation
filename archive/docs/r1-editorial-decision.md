---
type: research-result
title: "雨天付费优先外卖配送模拟 R1：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-11
---

# 雨天付费优先外卖配送模拟 R1：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`）。

> [O] FEASIBLE：在版本 R1、声明域 D、约束集 C 下，随机路况单元域内
> 可行域非空——存在参数点使准入单元的 C 实际提速 ≥ delta 且 B 实际
> 破线比例 ≤ alpha（171/216 格点；默认参数 3 seed 复现；与 V2
> n_candidates=1 逐单元交叉验证一致）。同时记录：alpha=1% 的大雨情景
> 需要 slack ≥ 20 分钟才能守住（45 个失败格点全部保留）；
> B 与 C 两约束的可分离性在随机下保持。该句只说明合成随机域内的
> 概率可行性，不说明真实平台、因果效应或制度结论。

## 版本身份元组

```text
R1 = (
  model_spec_id      = r1-stochastic-unit-1.0,
  code_sha256        = 85DB965CBD541AB81A00186E9961A1B05E31912BFA5FF29EDA7543069E717560
                       （r1_stochastic_unit.py）
  code_sha256_review = 50D44E119D36C5512622E49653980AC128BD0D0CD1F113BFF2E28A681683B165
                       （r1_reproduction_review.py）
  code_sha256_sweep  = 032421F297003CA7B5A413B1D9415B25EF955411941D6533F63CC3E5382F069E
                       （r1_adversarial_sweep.py）
  python             = 3.13.9,
  random_seed_set    = {20260909, 20260910, 20260911}（复现）；20260909（对抗网格）,
  CRN_protocol       = 同一批单元抽取（含每路段乘数）同时喂给基准/处理；
                       同路段 A->B、CM->CC 两模式共用同一乘数,
  output_manifest    = r1_results.json, r1_results.csv, r1_adversarial_results.csv,
                       docs/r1-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| 路段雨天乘数 `1+s*(0.55+0.45u)`，u~U(0,1) | s∈{0.05,0.35,0.70} | [S]；量级背景见 [A]（北京雨速降幅，`evidence.md`） |
| 基础速度 V0 | 0.4 km/min | [S] |
| B 保护窗口 SLACK（扫描） | {5,10,15,20} 分钟，默认 10 | [S] |
| C 最低提速 delta（扫描） | {0.5,1.0,2.0} 分钟，默认 1.0 | [S] |
| B 风险约束 alpha（扫描） | {1%,5%,10%}，默认 10% | [S] |
| B 承诺 ETA | 期望直送时间（A 当前位置到 B） | [S] |
| 几何生成与骑手池 | 与 R0/V2 一致（A 距 C 商家 0.3–1.2 km 等） | [S] |
| 候选 A 数 | 恒为 1（无平台选择，R2 才加） | [S] |
| 准入预测 | 期望乘数；预测 B 风险退化为 0/1 | [S]（V3 改为多次抽样） |

与 R0 的唯一机制差异：**每路段乘数从期望值变为随机抽取**；与 V2 的
唯一差异：**候选 A 恒为 1（无选择规则）**。随机抽取顺序与 V2
(n_candidates=1) 完全一致，支撑交叉验证。

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| 随机下可行域非空（171/216 格点；默认参数 3 seed 复现） | [O] | r1_adversarial_results.csv、复现日志 | 合成随机域内存在可行点 | 真实平台可行、因果 |
| alpha=1% 大雨需 slack≥20 分钟（45 失败格点保留） | [O] | r1_adversarial_results.csv | 承诺厚度需求被随机性抬高 | 平台应把 SLA 定为 20 分钟 |
| B 与 C 可分离性在随机下保持（失败格点 delta 整列、b_ins 与 delta 无关） | [O] | r1_adversarial_results.csv | R2 的 B 风险变化可归因于选择 | 系统层面（R4）仍可分离 |
| 基准世界 B 零破线（ETA+10 缓冲结构） | [O] | r1_results.json | B 风险只来自插单（该参数结构下） | 平台承诺永不违约 |
| 未兑现率 ≤1.8%，集中在预测贴线单元 | [O] | r1_results.json、示例单元 212 | 期望预测对贴线单元乐观 | “未兑现可忽略” |
| 随机抽取顺序与 V2 单候选一致（逐单元数值相等） | [O] | r1_reproduction_review.py 交叉验证 | R1=V2(n_candidates=1) 规格等价 | 把该等价推广到其他版本 |
| 合成参数（乘数、速度、slack、alpha、delta） | [S] | 参数清单 | 域内结论的前提 | 平台事实或最优值 |
| 文献背景 | [F]/[A] | `evidence.md` | 建模对象与量级背景 | 外推为真实参数 |

## 复现审查

`python .\r1_reproduction_review.py .\r1_stochastic_unit.py`：3 seed × 6
情景全部 `PASS`，参数清单与模块常量一致；逐单元预测/准入/实际到达/
B 风险/未兑现全部解析重算一致；**与 V2 (n_candidates=1) 交叉验证**：
同 seed/情景下逐单元 ETA、到达、风险、准入、拒绝原因（含双败口径映射）
数值一致——交叉验证过程发现并修正了三处未准入单元语义差异
（B 处理风险、C 处理到达、拒绝原因口径），最终一致。

## 对抗审查

216 格点（6 情景 × alpha{1%,5%,10%} × delta{0.5,1,2} × slack{5,10,15,20}）：
171 可行、45 失败，失败格点全部保留。失败分布：alpha=1% 的大雨情景
（slack 5/10/15）与 slack=5 的薄承诺格点；high_peak slack=5 时
b_risk_inserted 达 18.2%。未兑现例（unit 212，预测 0.502 实际 0.461）
如实保留。未发现标签错置、约束遗漏或处理/基准不配对。

## 结论边界与路线图

- R1 是“单候选随机单元”：没有平台选择（R2）、没有系统（R4）、没有
  A 的负担（R6）。slack≥20 是 [S] 参数下的观察，不是给平台的 SLA 建议。
- 每个格点单 seed：alpha=1% 达标需 V4 多 seed 上界验证。
- R2（下一步）：加入多候选 A 与平台选择规则，唯一要检验的问题是——
  选人本身会不会把 B 风险再推高一截（可分离性是否被选择打破）。

## 与 R0/V1/V2 的关系

- R0 是确定性基底层：R1 把“slack=20 → 确定性破线 0”升级为“slack=20 →
  随机下 alpha=1% 刚过线”，并确认可分离性在随机下保持。
- V2 是随机 + 多候选的合体：R1 等价于其 n_candidates=1 退化（交叉验证
  数值一致）；V2 的“alpha=1% 大雨失败”在 R1 中被确认为**不是平台选择
  的锅**——单候选同样失败，是预测/随机本身的问题。
- V1 保持历史记录（`REVISE-UNDETERMINED`），不参与本裁决。
