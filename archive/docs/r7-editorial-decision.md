---
type: research-result
title: "雨天付费优先外卖配送模拟 R7：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-11
---

# 雨天付费优先外卖配送模拟 R7：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附三条边界记录。

> [O] FEASIBLE：在版本 R7、声明域 D、约束集 C 下，报酬 + 制度域内
> 存在可行格点（dispatch 制度 5/54 格点满足插单发生、处理 B 风险
> ≤ alpha、C 提速 ≥ delta；复现审查 3 seed PASS，dispatch 与 R6
> 逐订单一致、结算逐订单重算一致）。边界记录一：骑手单位在线净收入
> 25.6–46.1 元/小时，插单贡献 +1.5%–6%（[S] 报酬参数下）；边界记录
> 二：平台增量利润在 21/54 格点为负——优先费 5 元覆盖不了绕行补偿
> （3 元/km × ~4 km）+ B 补偿（10 元）；边界记录三：dispatch 与
> grab 插单率在全部格点相同（合格候选均数 0.08–0.18，约束过滤
> 决定一切，"抢单市场"在该域内近乎为空）。该句只说明合成系统域内、
> [S] 报酬参数下的可行性，不说明真实平台、报酬合同、最优定价、
> 因果效应或福利主张。

## 版本身份元组

```text
R7 = (
  model_spec_id      = r7-compensation-institutions-1.0,
  code_sha256        = F0B9BF2566EC52E0AFD37687A6353AA0C8E0A4E64A4FA59D0757183164F91508
                       （r7_compensation_institutions.py）
  code_sha256_review = B9BDA7EC30556D15CC8189416624E2E23C32AC0381849D4EF3613B7F84B75F25
                       （r7_reproduction_review.py）
  code_sha256_sweep  = 515566AABBFD7A5B6908CC9057C923475EF8592A357EB961CC9C6D65A39E9038
                       （r7_adversarial_sweep.py）
  python             = 3.13.9,
  random_seed_set    = {20260909, 20260910, 20260911}（复现）；20260909（对抗网格）,
  CRN_protocol       = 继承 R4/R6（订单级共享）；dispatch 必须与 R6 逐订单一致,
  output_manifest    = r7_results.json, r7_results.csv, r7_adversarial_results.csv,
                       docs/r7-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| 基础费 / 里程费 | 5 元/单；2 元/km | [S] |
| 插单绕行补偿 | 3 元/km（平台付给 A） | [S] |
| 优先费 / 分成 | 5 元（C 付）；A 分 60% | [S] |
| B 迟到补偿 | 10 元（平台付） | [S] |
| 骑手运营成本 | 1 元/km | [S] |
| 制度 | dispatch / grab / ban | [S]（蓝图既定） |
| 模型其余参数 | 全部继承 R6/R4 | [S]（[A]/[F] 见 `evidence.md`） |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| 骑手时薪 25.6–46.1 元/小时；插单贡献 +1.5%–6% | [O] | r7_results.json | 该 [S] 报酬域内插单对收入贡献有限 | 真实骑手收入 |
| 平台增量利润 21/54 格点为负（优先费盖不住绕行补偿+B 补偿） | [O] | r7_adversarial_results.csv | [S] 定价下插单常亏钱 | 平台必然亏损 |
| dispatch 与 grab 插单率全格点相同（合格候选均数 0.08–0.18） | [O] | r7_adversarial_results.csv | 约束过滤决定插单，制度排序无关（该域内） | 抢单制度在任何域都无差异 |
| 系统总配送时间 Δ ±1.7 分钟（效率代理） | [O] | r7_results.json | 插单对系统总时间影响有限 | 整体效率无变化 |
| R7(dispatch) 与 R6 逐订单一致；结算逐订单重算一致 | [O] | r7_reproduction_review.py | 版本等价与结算正确 | 推广到其他版本 |
| 报酬参数与制度规则 | [S] | 参数清单 | 域内结论的前提 | 平台合同、最优定价 |
| 文献背景 | [F]/[A] | `evidence.md` | 建模对象与量级背景 | 外推为真实参数 |

## 复现审查

`python .\r7_reproduction_review.py .\r7_compensation_institutions.py`：
3 seed × 6 情景全部 `PASS`。检查：参数清单（含报酬参数）与模块常量
一致；R7(dispatch, CAP=∞) 与 R6(CAP=∞) 逐订单行为字段一致（结算
不改变世界行为）；结算逐订单重算（rider_income = 基础费 + 里程费 +
插单补偿 + 分成；b_comp 仅 B 迟到；成本 = COST_PER_KM × order_km；
平台收支与订单级一致）；ban 制度无插单；汇总与边界。开发中修复一处
结算 bug（成本按累计里程重复累加），修复后复现一致。

## 对抗审查

162 格点（6 情景 × 3 制度 × alpha{1%,5%,10%} × CAP{10,20,∞}）：
dispatch 可行 5、其余保留；制度差异统计（dispatch vs grab 插单率
0/54 格点不同）；平台亏损格点 21/54；插单可行例（含收入明细）与
A 拒绝例保留。未发现标签错置、约束遗漏或处理/基准不配对。

## 结论边界与路线图

- 报酬参数全为 [S]：真实平台合同不可核验；"平台会亏"只在 5 元优先费
  下成立，定价调整属于新版本问题（价格内生化未实现）；
- 每格点单 seed：收入/利润的统计钉稳需 V4 协议重跑；
- 未实现：拒单补偿、抢单竞价、价格内生化、需求弹性（C 的申请比例
  固定）、骑手供给变化；
- 蓝图 R0–R7 至此全部完成：所有结论均为 [S]/[O]，无一步假装真实平台。

## 与 R0–R6/V1/V2 的关系

- R6 → R7 只加"报酬结算 + 三制度"：A 的负担与钱第一次合看
  （负担 10–17 分/次 vs 补偿约 15 元/次）；R7(dispatch) 与 R6 逐订单
  一致证明结算未污染世界行为。
- R0–R6/V4/V5/V1/V2 结论作为历史与基线保留，未被改写。
