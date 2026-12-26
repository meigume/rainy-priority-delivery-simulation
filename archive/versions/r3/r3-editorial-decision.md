---
type: research-result
title: "雨天付费优先外卖配送模拟 R3：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-11
---

# 雨天付费优先外卖配送模拟 R3：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`）。

> [O] FEASIBLE：在版本 R3、声明域 D、约束集 C 下，蒙特卡洛预测单元域内
> 可行域非空且覆盖扩展——216/216 格点全部满足约束（R2 期望预测下
> 失败的 33 个 alpha=1% 大雨/薄承诺格点全部被 MC 预测修好，且 0 误伤）；
> 预测校准不再系统性乐观（预测风险均值与实际破线率同量级）；代价为
> 准入率下降（更保守）。3 seed 复现、MC 抽样协议独立重放、与 R2 主随机
> 流交叉验证一致。该句只说明合成随机+选择+MC 预测域内的概率可行性，
> 不说明真实平台、因果效应或制度结论。

## 版本身份元组

```text
R3 = (
  model_spec_id      = r3-mc-prediction-unit-1.0,
  code_sha256        = 05C78A0FEDE6411EF0E661DAC02FB5CE65DE98393DF3E2CC3550E83B40DCF369
                       （r3_mc_prediction_unit.py）
  code_sha256_review = B76290042574732789BA4C0B203D5523FD28103AF30E1587E18BD3EF855BAC46
                       （r3_reproduction_review.py）
  code_sha256_sweep  = E81ADBD4FC7586CBF7A31763124FE04FB753061A86834A9642D2F536ACC7369E
                       （r3_adversarial_sweep.py）
  python             = 3.13.9,
  random_seed_set    = {20260909, 20260910, 20260911}（复现）；20260909（对抗网格）,
  CRN_protocol       = 实际乘数由主随机流抽取（与 R2 一致，基准/处理共用）；
                       预测乘数由派生流 Random(sha256(f"{seed}:{unit_id}:r3-pred")[:8])
                       按固定顺序抽取（逐候选 ab/am、共享 mc、逐服务器 icm），
                       与实际冲击独立,
  output_manifest    = r3_results.json, r3_results.csv, r3_adversarial_results.csv,
                       docs/r3-results.md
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
| 候选 A 数 | 默认 2（平台选择规则同 R2） | [S] |
| 蒙特卡洛抽样次数 M | 默认 200（扫描协议 [S]） | [S] |
| 准入预测 | 决策前 M 次抽样估计 P_hat[T_B>ETA+SLACK]、E_hat[C 提速]、E_hat[增量] | [S]（本版核心机制） |
| 实际冲击 | 与预测独立的主随机流实际乘数（同 R2 协议） | [S] |
| 几何生成与骑手池 | 与 R0–R2/V2 一致 | [S] |

与 R2 的唯一机制差异：**准入预测从期望时间（0/1 风险）换成决策前
M 次抽样（概率估计）**；主随机流、选择规则、实际协议全部不变
（供交叉验证）。

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| MC 预测域可行域非空且覆盖扩展（216/216；33 个 R2 失败格点全部转正、0 误伤） | [O] | r3_adversarial_results.csv | 期望预测的乐观是 alpha=1% 失败的原因（该域内） | 真实平台可用 |
| 预测校准不再系统性乐观（risk_hat 均值 vs 实际破线率同量级） | [O] | r3_adversarial_results.csv | MC 预测消除方向性乐观 | 预测已完美（仍有估计误差） |
| 准入率下降（如 high_offpeak alpha=1% slack=5：21.7%→13.8%） | [O] | r3_adversarial_results.csv | 保守准入是 B 保护达标的代价 | 保守总是更好 |
| 未兑现率 ≤1.1% 且为贴线单元（M=200 估计误差） | [O] | r3_results.json | MC 估计噪声取代系统性乐观 | 未兑现可忽略 |
| 主随机流与 R2 一致（指纹相同、选择无关字段逐单元一致） | [O] | r3_reproduction_review.py | 实际协议未因换预测工具而变 | 推广到其他版本 |
| MC 抽样协议可独立重放（派生流 + 固定顺序） | [O] | r3_reproduction_review.py | 预测可审计 | 任意抽样协议等价 |
| 合成参数与规则（M、slack、alpha、delta、几何） | [S] | 参数清单 | 域内结论的前提 | 平台事实或最优值 |
| 文献背景 | [F]/[A] | `evidence.md` | 建模对象与量级背景 | 外推为真实参数 |

## 复现审查

`python .\r3_reproduction_review.py .\r3_mc_prediction_unit.py`：3 seed ×
6 情景全部 `PASS`。审查器**独立重放 MC 抽样协议**（自行实现派生随机流
与固定抽取顺序）后逐单元重算 risk_hat/saving_hat/incr_hat/eligible/
选择/拒绝原因，并与实际到达、B 风险、未兑现一起与作者输出比对；
与 R2 交叉验证：draw_fingerprint 相同、选择无关字段（几何、eta、
c_base、各候选 b_base/b_risk_base、服务器选择）逐单元一致——证明
换预测工具没有改动实际协议。

## 对抗审查

216 格点（6 情景 × alpha{1%,5%,10%} × delta{0.5,1,2} × slack{5,10,15,20}）：
**216/216 可行**；R2 的 33 个失败格点全部转正、R2 可行格点 0 误伤；
校准对比（R2 vs R3）与准入率代价全部保留于 `r3_adversarial_results.csv`；
未兑现例如实保留。未发现标签错置、约束遗漏或处理/基准不配对。

## 结论边界与路线图

- M=200 是 [S] 设定：估计噪声（未兑现率大小）随 M 变化，方向性结论不变；
- 每格点单 seed：alpha=1% 正式达标需 V4 多 seed 单侧上界验证；
- 保守准入的福利含义未评估（[O] 权衡，不是价值判断）；
- R4（下一步）：空间系统流——多订单 × 多骑手 × 订单流，检验"单元里
  安全"在"系统里"是否成立（A 被占用的连锁代价、插单对队列的干扰）。

## 与 R0–R2/V1/V2 的关系

- R2 → R3 只换预测工具：期望预测的乐观问题被消除，33 个失败格点转正；
  V2/R1 反复出现的"alpha=1% 大雨守不住"在 R3 域内不再成立——这是
  预测工具修复的结果，不是机制本身的变化。
- R0（几何）、R1（随机）、R2（选择）、V2（合体）结论作为历史与基线
  保留；V1 保持历史记录（`REVISE-UNDETERMINED`）。
