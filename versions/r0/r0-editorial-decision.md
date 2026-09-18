---
type: research-result
title: "雨天付费优先外卖配送模拟 R0：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-11
---

# 雨天付费优先外卖配送模拟 R0：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`）。

> [O] FEASIBLE：在版本 R0、声明域 D、约束集 C 下，确定性几何世界中
> 可行域非空——存在 (A,B,C) 单元使 B 不破承诺线且 C 快于空闲骑手承接
> 至少 delta；且 B 侧边界由 slack 单调决定、C 侧边界由 delta 单调决定，
> 两约束在几何上可分离（72 格点、3 seed 复现、逐单元解析重算一致）。
> 该句只说明**确定性合成几何域内的几何可行性**，不说明真实平台、
> 随机路况下的概率可行性、因果效应或任何制度结论。

## 版本身份元组

```text
R0 = (
  model_spec_id      = r0-geometry-unit-1.0,
  code_sha256        = C19B1F86D0255CEF35C9A0358BBCFF56E5C47152D12F779B0FC85F19B32FB84F
                       （r0_geometry_unit.py）
  code_sha256_review = D21C87F1368C92133411C3B4762A5149DBA17C0CF8400A62C6DD123AAEF6408A
                       （r0_reproduction_review.py）
  code_sha256_sweep  = 18FB6C22E438107B685F8C3052B1E61F2CAD3AAB2C0124136A512FAC2807CFA8
                       （r0_adversarial_sweep.py）
  python             = 3.13.9,
  random_seed_set    = {20260909, 20260910, 20260911}（复现）；20260909（对抗网格）,
  CRN_protocol       = 确定性世界：无随机路段乘数，时间 = 距离/V0 * 期望乘数；
                       几何抽取（坐标、t_ready、骑手池）由指纹固定,
  output_manifest    = r0_results.json, r0_results.csv, r0_adversarial_results.csv,
                       docs/r0-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| 期望雨天乘数 `1+s*(0.55+0.45*0.5)` | s∈{0.05,0.35,0.70} | [S]；量级背景见 [A]（北京雨速降幅，`evidence.md`） |
| 基础速度 V0 | 0.4 km/min | [S] |
| B 保护窗口 SLACK（扫描） | {5,10,15,20} 分钟，默认 10 | [S] |
| C 最低提速 delta（扫描） | {0.5,1.0,2.0} 分钟，默认 1.0 | [S] |
| B 承诺 ETA | 期望直送时间（A 当前位置到 B） | [S] |
| 几何生成 | A 距 C 商家 0.3–1.2 km；B 在 A 前 0.8–2.5 km；C 顾客距商家 0.5–2 km；骑手池半径 5.5 km；t_ready~U(0,5) | [S]（与 V2 一致） |
| 骑手池 | 非峰期 2 空闲+1 忙碌；峰期 0 空闲+2 忙碌 | [S] |
| 候选 A 数 | 恒为 1（无平台选择） | [S] |

与 V2 的关键差异：**无随机路段乘数**（乘数固定为期望值）、**单候选 A**
（无选择规则）、因此预测=实际、未兑现率=0 为结构性质。雨天与峰期仍通过
期望乘数与骑手池体现，保证与 R1 的桥接。

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| 确定性几何下可行域非空（每格点至少一可行单元，72/72） | [O] | r0_adversarial_results.csv | “几何上存在那样的时刻” | 随机路况下概率可行、真实平台可行 |
| B 侧边界由 slack 单调决定（5→20 分钟破线率 75%→0） | [O] | r0_adversarial_results.csv | slack 是承诺保护的几何旋钮 | 平台 SLA 或最优承诺厚度 |
| C 侧边界由 delta/服务器距离决定，与 slack 无关（可分离） | [O] | r0_adversarial_results.csv | 两约束在 R0 中可分离 | 随机或系统层面仍可分离 |
| 绕行平均超额 2.42 km；高雨峰期 slack 余量中位数 0.77 分 | [O] | r0_results.json | 基线承诺余量很薄，R1 扰动将叠加其上 | 真实平台承诺余量厚度 |
| 未兑现率=0 是确定性结构，非保护成效 | [O] | 代码结构 + r0_results.json | R1 才有预测/实际裂缝 | “插单从不欺骗 C” |
| 合成几何与速度参数 | [S] | 参数清单 | 域内结论的前提 | 平台事实 |
| 文献背景（雨天、高峰、优先服务制度） | [F]/[A] | `evidence.md` | 建模对象与量级背景 | 外推为真实参数 |

## 复现审查

`python .\r0_reproduction_review.py .\r0_geometry_unit.py`：3 seed × 6 情景
全部 `PASS`，参数清单与模块常量一致。检查覆盖：逐单元 ETA/绕行到达/
C 基准（服务器 argmin）/C 处理到达/提速/承诺余量/B 风险/可行性/拒绝原因
全部由坐标解析重算一致；确定性结构（可行 ⇒ 提速达标）被验证；
里程字段与坐标一致；边界（有限/非负/概率界/n_feasible）。

## 对抗审查

72 格点（6 情景 × slack{5,10,15,20} × delta{0.5,1,2}）全部存在可行单元，
同时完整保留失败格点与失败单元（含 b_risk、c_saving、both 三类拒绝），
示例逐单审计见 `r0_adversarial_sweep.py` 输出。未发现标签错置、约束
遗漏或几何/拒绝不一致；“cells_with_zero_feasible=0”被如实报告。

## 结论边界与路线图

- R0 是确定性基底层：没有随机、没有选择、没有系统。任何把这些读成
  现实概率可行性的做法都是越界。
- R1（下一步）：把期望乘数换成随机路段乘数（恢复 u 抽取与 CRN 指纹），
  第一次出现“预测 vs 实际”裂缝；追问随机性是否打破 slack/delta 的
  可分离性，以及 alpha 网格下 B 的实际概率风险。
- R2–R7 依次加：平台选择、多次抽样预测、空间系统流、置信区间、
  A 的负担与拒绝权、收入与制度比较。

## 与 V1/V2 的关系

R0 不推翻 V1/V2：它们是历史记录（V1 `REVISE-UNDETERMINED`，V2
`ACCEPT-FEASIBLE` 限定句，均在各自合成域内成立）。R0 是新蓝图的第一级，
为 V2 的“可行域非空”补上其几何之根；V2 中“alpha=1% 大雨失败区间”
的机制解释（预测乐观）将由 R1/R3 正式检验，本裁决不预先裁决。
