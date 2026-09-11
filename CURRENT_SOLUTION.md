# Current best solution

**Updated:** 2026-09-11
**Status:** supported（合成域内）
**Reason:** previous_improved（R0 → R1：确定性基线升级为随机路况）

## Answer

在 R1 随机路况单元域内，可行域非空（171/216 格点，3 seed 复现，
与 V2 单候选交叉验证一致）：存在参数点使 C 实际提速 ≥ delta 且准入
单元的 B 实际破线 ≤ alpha。**随机性把承诺厚度需求抬高**：alpha=1%
的大雨情景需要 slack ≥ 20 分钟才能守住（slack=5 时 high_peak 实际
B 破线 18.2%）；可分离性在随机下保持（B 侧由 slack/alpha/情景决定，
C 侧由 delta/服务器距离决定）；未兑现率 ≤1.8%，集中在预测贴线单元。
在 V2 域内可行域非空且 alpha=1% 大雨失败区间（1.3–4.5%>1%）保持；
R1 确认该失败与平台选择无关（单候选同样失败）。
本答案不构成真实平台效果、因果效应、最优规则或福利主张。

## Supporting publications

- [P-20260911-r1] — 随机路况承诺厚度（当前支撑）
- [P-20260911-r0] — 确定性几何边界（R1 的基线）
- [P-20260911-v2] — 空间单元可行域非空（R1 的多候选合体）

## Boundaries and open tests

- 每格点单 seed，无统计上界；alpha=1% 达标需 V4 风险上界验证；
- slack 厚度表是 [S] 合成承诺厚度，不是平台 SLA 建议；
- 平台选择（R2）是否打破可分离性未检验；系统（R4）可能推翻单元结论；
- A 的负担与拒绝权未建模（R6）；收入/制度未模拟（R7）；
- 会推翻本答案的证据：R2–R7 任一层被复现/对抗审查判 reject。

## Change note

V1（`REVISE-UNDETERMINED`）→ V2（`ACCEPT-FEASIBLE`）→ R0（确定性
几何，`ACCEPT-FEASIBLE`）→ R1（随机路况，`ACCEPT-FEASIBLE`）：R1 是
R0 只加随机乘数的一步，把"slack=20 → 确定性破线 0"升级为"随机下
alpha=1% 刚过线"，并用 V2 交叉验证钉死规格等价。V1/V2/R0 结论作为
历史与基线保留，未被改写。
