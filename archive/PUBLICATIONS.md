# Publications（研究登记表）

按 research-commons 技能维护：每条可复用发现是一个 publication；依赖它
之前先经复现与对抗审查（见 `REVIEWS.md`）；被取代的声明保留为历史，
不重写。claim type 仅标注合成域内的认识级别（observation / mechanism），
**禁止 causal**——真实平台因果需要自己的识别设计，本研究没有。

登记表是薄层：每条的完整版本元组、参数清单与 claim ledger 见各版本文档，
这里只保留可检索的一行摘要与依赖链。

## [P-20260909-v1] B/C 队列插入候选点（V1）

**Status:** reviewed → superseded（历史记录）
**Claim type:** observation（合成队列域）
**Claim:** 无空间队列模型中存在满足首轮判据的参数点（27/216），
但 high_peak 全失败；不构成空间插单可行性证据。
**Method and evidence:** `priority_simulation.py`（SHA-256
`F5C73CB6B18B179D5B425AB0A102F9E3A333DE85626986D72412BA303A76C862`）；
复现 `python .\reproduction_review.py .\priority_simulation.py`（3 seed PASS）；
对抗 `python .\adversarial_sweep.py`（216 格点）。
**Observed results:** 27 候选点；示例 low_offpeak α=5% δ=0.5 分：C 平均
提速 0.911 分、未兑现率 46.2%；high_peak 36 点全失败。
**Analysis and limits:** 无空间、无在途 A、无 C 取餐、无骑手/平台口径；
编辑裁决 `REVISE-UNDETERMINED`（`docs/v1-editorial-decision.md`）。
不得写成“专送有效”。
**Depends on:** —

## [P-20260911-v2] 空间 (A,B,C) 单元可行域非空（V2）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成空间单元域）
**Claim:** 在 V2 合成域内存在候选点满足全部约束（48/54 格点，
3 seed 复现）；`alpha=1%` 大雨情景稳健失败（实际所选 B 逾期
1.3%–4.5% > 1%，预测乐观所致）。
**Method and evidence:** `v2_spatial_simulation.py`（SHA-256
`1386D55D896CF8CE2A570A07331F9639361B21B4E82B2227EEA99255E8D44A06`）；
复现 `python .\v2_reproduction_review.py .\v2_spatial_simulation.py`
（3 seed × 6 情景 PASS）；对抗 `python .\v2_adversarial_sweep.py`
（54 格点）。
**Observed results:** 默认参数准入率 68%–92%；所选 B 逾期 0–2.73%；
C 实际平均提速 5.2–13.7 分；未兑现率 ≤1.1%；系统增量 −7.8 至 +0.2 分。
**Analysis and limits:** 单 seed/格点；合成几何与参数无真实标定；
预测用期望时间（B 风险退化为 0/1）；A 压力只“可见”未建模；
收入、补偿、制度未模拟。裁决 `ACCEPT-FEASIBLE`（限定句，
`docs/v2-editorial-decision.md`）。
**Depends on:** P-20260909-v1（调试起点，不继承其结论）

## [P-20260911-r0] 确定性几何下的插单边界（R0）

**Status:** reviewed（当前支撑；V2 的几何之根）
**Claim type:** observation（确定性合成几何域）
**Claim:** 确定性路况下几何可行域非空（72/72 格点均含可行单元，
53%–78% 单元可行）；B 侧边界由 slack 单调决定（5→20 分钟破线率
75%→0）、C 侧由 delta/服务器距离决定，两约束在几何上可分离；
预测=实际（确定性结构，未兑现率 0 非保护成效）。
**Method and evidence:** `r0_geometry_unit.py`（SHA-256
`C19B1F86D0255CEF35C9A0358BBCFF56E5C47152D12F779B0FC85F19B32FB84F`）；
复现 `python .\r0_reproduction_review.py .\r0_geometry_unit.py`
（3 seed × 6 情景 PASS，逐单元解析重算一致）；对抗
`python .\r0_adversarial_sweep.py`（72 格点）。
**Observed results:** 默认参数可行率 52.9%–77.9%；B 确定性破线率
20.0%–46.3%；C 提速中位数 4.31–13.51 分；绕行超额均值 2.42 km；
高雨峰期 slack 余量中位数 0.77 分。示例：可行、b_risk 拒、c_saving 拒、
双拒各一（`r0_adversarial_sweep.py` 输出）。
**Analysis and limits:** 无随机（R1 才出现预测/实际裂缝）、无平台选择
（R2）、无系统（R4）。确定性破线不是概率风险；slack=5 时 75–80% 单元
确定性破线，与随机无关。裁决 `ACCEPT-FEASIBLE`（几何域限定句，
`docs/r0-editorial-decision.md`）。
**Depends on:** —

## [P-20260911-r1] 随机路况下的承诺厚度（R1）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成随机单元域）
**Claim:** 随机路况下可行域非空（171/216 格点）；alpha=1% 的大雨情景
需要 slack ≥ 20 分钟才能守住（45 失败格点保留，high_peak slack=5 时
实际 B 破线 18.2%）；B 与 C 可分离性在随机下保持；未兑现率 ≤1.8%，
集中在预测贴线单元。R1 等价于 V2 (n_candidates=1)，逐单元交叉验证一致。
**Method and evidence:** `r1_stochastic_unit.py`（SHA-256
`85DB965CBD541AB81A00186E9961A1B05E31912BFA5FF29EDA7543069E717560`）；
复现 `python .\r1_reproduction_review.py .\r1_stochastic_unit.py`
（3 seed × 6 情景 PASS，含 V2 交叉验证）；对抗
`python .\r1_adversarial_sweep.py`（216 格点）。
**Observed results:** 默认参数准入率 45–80%；准入单元 B 破线 0–6.25%；
C 平均实际提速 5.5–13.6 分；未兑现 0–1.8%；slack 厚度表（alpha=1%）：
low 全过、medium_peak slack≥20、high_offpeak/high_peak slack≥20。
**Analysis and limits:** 单 seed/格点；slack 是合成承诺厚度；无平台选择
（R2）、无系统（R4）、无 A 负担（R6）。V2 的 alpha=1% 大雨失败被确认
与平台选择无关（单候选同样失败）。裁决 `ACCEPT-FEASIBLE`（随机域限定句，
`docs/r1-editorial-decision.md`）。
**Depends on:** P-20260911-r0（确定性基线）

## [P-20260911-r2] 平台选择对 B 风险的影响（R2）

**Status:** reviewed（当前支撑）
**Claim type:** observation / mechanism（合成随机+选择单元域）
**Claim:** 选择域可行域非空（183/216 格点）；平台选择（选预测系统增量
最小者）整体压低而非推高 B 实际破线率（216 格点中 84 下降、33 上升、
99 持平；下降集中高风险区如 high_peak slack=5 从 18.2%→7.9%，上升
集中 slack=5 薄承诺处 +2–3pp）；可分离性被弱化——delta 经合格候选
集合间接影响被选 B 风险（72 组中 15 组变化）。R2(n=2) 与 V2 逐单元
一致、R2(n=1) 与 R1 等价。
**Method and evidence:** `r2_selection_unit.py`（SHA-256
`6C1C6C18C4D417BBF8F8BD6E68C1CE2D4C4879BD698C13CC408B90E9A5A93E10`）；
复现 `python .\r2_reproduction_review.py .\r2_selection_unit.py`
（3 seed × 6 情景 PASS，双重交叉验证）；对抗
`python .\r2_adversarial_sweep.py`（216 格点 × n=1/2/3 归因）。
**Observed results:** 默认参数准入率 68–92%（n=2）、被选 B 破线
0–2.73%；n=1→n=2 选择归因与可分离性弱化数据全部保留于
`r2_adversarial_results.csv`；未兑现仍 ≤1.1%，贴线单元为主。
**Analysis and limits:** 单 seed/格点；只测"增量最小"一种选择规则；
无系统层（R4）；A 无拒绝权（R6）。可分离性弱化是准入面效应，非灾难。
裁决 `ACCEPT-FEASIBLE`（随机+选择域限定句，`docs/r2-editorial-decision.md`）。
**Depends on:** P-20260911-r1（单候选随机基线）

## [P-20260911-r3] MC 预测修好准入乐观（R3）

**Status:** reviewed（当前支撑）
**Claim type:** observation / mechanism（合成随机+选择+MC 预测单元域）
**Claim:** 决策前 M 次抽样预测使 216/216 格点全部满足约束——R2 期望预测
下失败的 33 个 alpha=1% 大雨/薄承诺格点全部转正且 0 误伤；预测校准不再
系统性乐观；代价为准入率下降（如 high_offpeak alpha=1% slack=5：
21.7%→13.8%）。主随机流与 R2 一致（换预测工具未改实际协议）。
**Method and evidence:** `r3_mc_prediction_unit.py`（SHA-256
`05C78A0FEDE6411EF0E661DAC02FB5CE65DE98393DF3E2CC3550E83B40DCF369`）；
复现 `python .\r3_reproduction_review.py .\r3_mc_prediction_unit.py`
（3 seed × 6 情景 PASS，MC 协议独立重放 + R2 交叉验证）；对抗
`python .\r3_adversarial_sweep.py`（216 格点 × R2/R3 对比）。
**Observed results:** 216/216 可行；R3 实际 B 破线率几乎全 0（个别
0.48%）；预测风险均值与实际同量级；未兑现 ≤1.1% 为贴线单元
（M=200 估计误差）。
**Analysis and limits:** M=200 为 [S] 设定；每格点单 seed（V4 需上界）；
保守准入的福利含义未评估；无系统层（R4）、无 A 负担（R6）。
裁决 `ACCEPT-FEASIBLE`（MC 预测域限定句，`docs/r3-editorial-decision.md`）。
**Depends on:** P-20260911-r2（平台选择基线）

## [P-20260911-r4] 系统层：插单价值缩水、负载依赖、B 风险方向混合（R4）

**Status:** reviewed（当前支撑）
**Claim type:** observation / mechanism（合成空间系统流域）
**Claim:** 系统层存在可行格点（6/54，非峰期、alpha≥5%、delta≤1 分）；
系统层 C 提速中位数 1.55 分（单元层 5–14 分——对照不同导致量级缩水）；
插单价值随负载上升、重载时系统总配送时间下降（medium_peak λ=1.0：
C +19.5 分、系统 −13.8 分——插单是拥堵泄压阀）；系统级 B 风险变化
方向混合（18 降/18 升/18 持平）；基准 B 风险随负载升至 2%–79%
（ETA 承诺被订单链推迟，承诺体系在重载下崩溃）。
**Method and evidence:** `r4_system_simulation.py`（SHA-256
`18770BE1E199CDE17A59C0B9714EBDC85786D3E77564E0CD853BDEDAE1292942`）；
复现 `python .\r4_reproduction_review.py .\r4_system_simulation.py`
（3 seed × 6 情景 PASS：订单生成重放、到达链重算、MC 插单协议重放）；
对抗 `python .\r4_adversarial_sweep.py`（54 格点 + 负载敏感性）。
**Observed results:** 6/54 可行格点；C 提速 p50=1.55 分；b_risk_delta
符号 18/18/18 均衡；负载敏感性 24 行；插单可行/拒绝/未兑现示例齐备。
**Analysis and limits:** 每格点单 seed、样本小；alpha=1% 峰期不可达主要
是承诺体系缺陷；无拒单/抢单、备餐=0、骑手无拒绝权。开发中修复两个
bug（插单后缺完成事件、订单对象污染），复现一致。
裁决 `ACCEPT-FEASIBLE`（系统域限定句 + 两条边界记录，
`docs/r4-editorial-decision.md`）。
**Depends on:** P-20260911-r3（MC 预测基线）

## [P-20260911-r5] 可行域边界图：窄带形态（V5）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统流域，形态级）
**Claim:** 可行带存在且跨 3 seed 形态稳定（多数类 14/432 格点，
负载率 0.44–0.66、alpha≥5%、中高雨、delta≤1 分）；三层结构
（轻载无价值/中载可行带/重载承诺崩溃）跨 seed 稳健；单 seed 下
63.9% 格点分类在 seed 间漂移（精确边界需 V4 置信上界）；低雨无
可行格点（价值窗口不在轻载）；B 风险失控占多数类 73.6%，多为
baseline 承诺崩溃而非插单所致。
**Method and evidence:** `r5_frontier_map.py`（SHA-256
`F530EEDC624FC6BA145FE1F2437EB76CE8ACD9E2D11D069B4AE7B6E765E851C5`，
分析层，复用 `r4_system_simulation.py` SHA-256
`18770BE1...D1292942`）；扫描 `python .\r5_frontier_map.py`
（432 格点）；3-seed 全网格形态复核（1296 次系统仿真）。
**Observed results:** 主扫描 22 feasible / 336 b_risk_break / 50
low_fulfillment / 24 reject；3-seed 多数类 14/318/10/90；边界表与
delta 敏感性（66/432 格点随 delta 改变区域）见 r5_frontier_output.txt。
**Analysis and limits:** 地形图非精确地图（边界漂移 63.9%）；负载率为
解析近似；继承 R4 的全部 [S] 简化。裁决 `ACCEPT-FEASIBLE`（形态级
限定句 + 边界不确定性记录，`docs/r5-editorial-decision.md`）。
**Depends on:** P-20260911-r4（系统流模型）

## [P-20260911-v4] 统计钉稳：窄带确认、alpha=1% 不可达（V4）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统流域，统计钉稳）
**Claim:** 8 个关键格点中 4 个在 200 组共同随机 seed 下通过统计钉稳
判定（插单发生、B 风险 95% 单侧 Wilson 上界 ≤ alpha、C 提速 p5 ≥
delta）；可行格点含中雨（a=5%/10%）、大雨（a=10%）与**低雨（a=5%）**
——修正 V5 单 seed 的"低雨无价值"误判（样本噪声）；alpha=1% 系统层
不可达（上界 3.99%–6.43%，多为基准承诺崩溃）；窄带右边界陡峭
（λ 0.2→0.3 上界 3.99%→7.37%）。
**Method and evidence:** `v4_confidence_analysis.py`（SHA-256
`E6A9E2CAC7CD9BEA6FAFDEE760853EA3C9739E51AA8E32EEB1BD156DBCCB05B0`，
统计层，复用 `r4_system_simulation.py`）；运行
`python .\v4_confidence_analysis.py --seeds 200`（8 格点 × 200 seed）。
**Observed results:** pass 4/8（medium_offpeak a=5/10、high_offpeak
a=10、low_offpeak a=5）；fail 4/8（alpha=1% ×2、右边界、重载崩溃）；
C 提速 p5 0.93–1.97 分；30-seed 预跑 p5=−2.07（左尾存在）。
**Analysis and limits:** 8 格点抽样非穷举；Wilson 正态近似；继承 R4/V5
全部 [S] 简化。裁决 `ACCEPT-FEASIBLE`（统计钉稳限定句 + 三条边界
记录，`docs/v4-editorial-decision.md`）。
**Depends on:** P-20260911-r5（边界图）

## [P-20260911-r6] A 的负担与拒绝权（R6）

**Status:** reviewed（当前支撑）
**Claim type:** observation / mechanism（合成系统域 + 骑手负担/拒绝权）
**Claim:** A 的插单负担首次量化（p50：3.3–4.5 km、9.7–16.7 分/次）；
拒绝权实质性——CAP=10 分钟时中雨非峰插单率降为 0（候选 A 绕行负担
普遍超阈值）；可行格点 7/90（CAP 紧则无插单）；负担–拒绝权衡无免费
区间。R6(CAP=∞) 与 R4 逐订单一致（交叉验证修复一处拒绝原因口径 bug）。
**Method and evidence:** `r6_rider_burden.py`（SHA-256
`36CCF2F702E17C0797B4D61C7853334BC380B6E80D9DEBBAF3EB5A08ABA760E8`）；
复现 `python .\r6_reproduction_review.py .\r6_rider_burden.py`
（3 seed × 6 情景 PASS，CAP=∞ 与 R4 一致 + 负担重算）；
对抗 `python .\r6_adversarial_sweep.py`（90 格点 CAP×alpha）。
**Observed results:** 默认 CAP=20：插单率与 R4 一致；A 负担 p50
3.3–4.5 km / 9.7–16.7 分；CAP 归因表（5→∞）与三类示例齐备。
**Analysis and limits:** 单 seed（形态级，钉稳需 V4 协议）；拒绝规则
只有一种（期望绕行阈值）；负担与报酬分开建模（R7 合起来看）；
无抢单、无补偿。裁决 `ACCEPT-FEASIBLE`（限定句 + 两条边界记录，
`docs/r6-editorial-decision.md`）。
**Depends on:** P-20260911-r4（系统流模型）

## [P-20260911-r7] 报酬与制度比较（R7，蓝图最后一级）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 报酬参数）
**Claim:** 骑手单位在线净收入 25.6–46.1 元/小时（[S] 报酬下），插单
贡献 +1.5%–6%（非收入主力）；平台增量利润 21/54 格点为负——优先费
5 元覆盖不了绕行补偿（3 元/km×~4km）+ B 补偿（10 元）；dispatch 与
grab 插单率全格点相同（合格候选均数 0.08–0.18，约束过滤决定一切，
"抢单市场"在该域内近乎为空）；系统总配送时间 Δ ±1.7 分钟。
R7(dispatch) 与 R6 逐订单一致、结算逐订单重算一致。
**Method and evidence:** `r7_compensation_institutions.py`（SHA-256
`F0B9BF2566EC52E0AFD37687A6353AA0C8E0A4E64A4FA59D0757183164F91508`）；
复现 `python .\r7_reproduction_review.py .\r7_compensation_institutions.py`
（3 seed × 6 情景 PASS，dispatch==R6 + 结算重算）；对抗
`python .\r7_adversarial_sweep.py`（162 格点 × 3 制度）。
**Observed results:** 制度归因表（dispatch/grab/ban）、平台亏损格点
21/54、插单可行例（收入明细）与 A 拒绝例齐备于 r7_adversarial_results.csv。
**Analysis and limits:** 报酬参数全为 [S]（真实合同不可核验）；单 seed
（钉稳需 V4 协议）；未实现拒单补偿、抢单竞价、价格内生化、需求弹性。
裁决 `ACCEPT-FEASIBLE`（限定句 + 三条边界记录，
`docs/r7-editorial-decision.md`）。
**Depends on:** P-20260911-r6（负担与拒绝权）

## [P-20260911-r8] 动态 ETA：修承诺机制（R8，首个优化版本）

**Status:** reviewed（当前支撑）
**Claim type:** observation / mechanism（合成系统域 + 动态承诺）
**Claim:** 动态 ETA（骑手链变化即重估 B 承诺）使 B 违约率从 frozen
的 2%–41% 降至 0%–6.8%；出现首个 alpha=1% 可达格点（medium_offpeak
dynamic，违约 0%、C 提速 1.92 分）；峰期仍不可达（medium_peak 2.3%、
high_peak 6.8%）；代价为承诺稳定性（每 B 订单推迟 0.5–8.6 分/单，
b_eta0_risk 2%–40% 显示迟到转为"更新过的迟到"）；插单率随准入口径
连锁上升（如 low_peak 9.1%→18.2%）。R8(frozen) 与 R6 逐订单一致。
**Method and evidence:** `r8_dynamic_eta.py`（SHA-256
`1E54CE9FB794BA07C48AC13096D98AD2785C42A476A25477846E76C5A034BB89`）；
复现 `python .\r8_reproduction_review.py .\r8_dynamic_eta.py`
（3 seed × 6 情景 PASS，frozen==R6 + 承诺指标重算）；网格
`r8_grid.csv`（36 格点 × 2 模式）。
**Observed results:** 6 情景违约率对照、1% 可达格点、推迟代价表、
插单率变化齐备于 r8_results.json / r8_grid.csv。
**Analysis and limits:** 1% 格点为单 seed 可达性证据（钉稳需 V4 协议）；
承诺推迟的消费者价值是 [S] 口径；动态 ETA 为点估计。裁决
`ACCEPT-FEASIBLE`（限定句 + 三条边界记录，`docs/r8-editorial-decision.md`）。
**Depends on:** P-20260911-r7（报酬与制度）

## [P-20260911-r9] 备餐时间（R9，优化阶段第二版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 备餐分布）
**Claim:** 备餐时间在系统层被骑手赶路时间大量吸收（PREP_MAX=10 时
平均等餐 0.5–2 分而非 5 分）；备餐是双刃剑——适度（PREP=5）新增
高雨非峰 1% 可行格点（C 提速 0.71→1.28，插单相对价值上升），过度
（PREP=10）摧毁全部 1% 可达（medium_offpeak 插单率归零）；备餐×
峰期放大 B 风险（high_peak 6.8%→11.4%）与承诺推迟（8.6→9.7 分/单）。
R9(PREP_MAX=0) 与 R8 逐订单一致。
**Method and evidence:** `r9_prep_time.py`（SHA-256
`404D1C74F767A742F5D5F6498FE76280B604F243FDBA1A6CD693A43593C4D52A`）；
复现 `python .\r9_reproduction_review.py .\r9_prep_time.py`
（3 seed × 6 情景 PASS，PREP=0==R8 + 等餐/承诺重算）；网格
`r9_grid.csv`（3 档 PREP × 6 情景 × alpha）。
**Observed results:** 3 个 1% 可行格点（PREP=0/5 的 medium_offpeak +
PREP=5 的 high_offpeak）；等餐表、峰期恶化表齐备。
**Analysis and limits:** prep 为 [S] 均匀分布（真实长尾未测）；峰/非峰
共用 PREP_MAX；1% 格点单 seed。裁决 `ACCEPT-FEASIBLE`（限定句 +
三条边界记录，`docs/r9-editorial-decision.md`）。
**Depends on:** P-20260911-r8（动态 ETA）

## [P-20260911-r10] 雨天需求/供给弹性（R10，优化阶段第三版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 弹性参数）
**Claim:** 可行格点数随弹性组合单调变化（需求升+供给降时最少 4/18
且 1% 全灭——高雨骑手仅 7 个、订单 180，B 风险 38%–51%；需求降时
low_peak/medium_peak 新增 1% 格点，共 4 个）；"最需要时最不可行"；
真实需求/供给弹性无公开数据（敏感性地图而非指认）。双零弹性与
R9 逐订单一致。
**Method and evidence:** `r10_rain_elasticity.py`（SHA-256
`7129DDD43BDC8564DDF17E8F7A2B97AC71AC084CD8523F0D7CAA91D94C181ECC`）；
复现 `python .
10_reproduction_review.py .
10_rain_elasticity.py`
（3 seed × 6 情景 PASS，双零==R9 + 弹性/等餐重算）；网格
`r10_grid.csv`（6 组合 × 6 情景 × alpha）。
**Observed results:** 可行格点 4–7/18 随组合移动；1% 格点明细
（需求降 4 个）与崩溃格点（B 风险 38%–51%）齐备。
**Analysis and limits:** 弹性真实值无数据；线性近似；供给无平台激励；
单 seed。裁决 `ACCEPT-FEASIBLE`（限定句 + 三条边界记录，
`docs/r10-editorial-decision.md`）。
**Depends on:** P-20260911-r9（备餐时间）

## [P-20260911-r11] 合单机制（R11，优化阶段第四版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + FIFO 合单规则）
**Claim:** 合单（第二付费 C 接入）在该参数域内几乎从不发生——30 个
情景-seed 组合仅 1 例（B 风险约束 + 送餐窗口稀缺双重过滤）；NC=1 与
NC=2 默认参数结果完全相同（合单上限边际影响为零）；FIFO 下先接入 C
不受后来合单影响（稀释为零，代价由 B/A 承担）；与 R7"抢单市场为空"
同构——约束过滤决定一切。NC=1 与 R10 逐订单一致；插入路径单元测试
验证。
**Method and evidence:** `r11_batching.py`（SHA-256
`F328122A80914BEEBCA689BF1E8EEA780BD9EA2177930DB5A35928C3F973AE2E`）；
复现 `python .
11_reproduction_review.py .
11_batching.py`
（3 seed × 6 情景 PASS，NC=1==R10 + 合单/等餐重算）；多 seed 扫描
（30 组合 1 例合单）。
**Observed results:** NC=1/2 全情景结果一致；合单实例（seed 20260910
high_peak）与拒因分布（b_risk 主导）齐备于 r11_results.json。
**Analysis and limits:** 更宽松约束/更高 C 比例的合单频率未扫描；
FIFO 是公平性简化（真实批次按顺路优化）。裁决 `ACCEPT-FEASIBLE`
（限定句 + 两条边界记录，`docs/r11-editorial-decision.md`）。
**Depends on:** P-20260911-r10（需求/供给弹性）

## [P-20260911-r12] 价格内生化（R12，优化阶段第五版，四步清单收官）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 需求曲线/补偿）
**Claim:** 优先费影响申请意愿（幂函数需求曲线，fee=5 回到 R11）；
平台增量利润在 fee 2.5–20、弹性 0.5–2 下几乎处处为负——高雨峰期
-358 至 -485 元（默认弹性）、弹性关闭时仍 -87 至 -93 元；根因是
补偿结构失衡（B 补偿 10 元 × 海量 B vs 优先费 20 元 × 少数插单），
非优先费水平；需求弹性越高利润越差（e=2 时 B 风险 9.7%、利润 -109）。
fee=5 与 R11 逐订单一致。
**Method and evidence:** `r12_pricing.py`（SHA-256
`FD4412B0CE2E1E93CE9492040151909E664D2E5BE2EF8562B517896EE4B6E5BE`）；
复现 `python .
12_reproduction_review.py .
12_pricing.py`
（3 seed × 6 情景 PASS，fee=5==R11 + 需求曲线/利润重算）；fee 与
弹性扫描（含弹性关闭对照）。
**Observed results:** fee 扫描表、对照实验（弹性关闭仍亏）、弹性
恶化表齐备于 r12_results.json。
**Analysis and limits:** 需求曲线/弹性/补偿为 [S]（真实支付意愿需
数据）；利润为增量口径；单 seed。裁决 `ACCEPT-FEASIBLE`（限定句 +
两条边界记录，`docs/r12-editorial-decision.md`）。
**Depends on:** P-20260911-r11（合单机制）

## [P-20260911-r13] 路网（R13，优化阶段第六版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成路网域 + [S] RGG 拓扑）
**Claim:** 路网（RGG：40 节点、24 连通、最短路径距离）下插单明显
变难——大多数情景插单率归零（欧氏 6–14% → 路网 0–5%），图绕行增量
被 B 风险约束放大；节点离散化压短平均距离（绝对量级不可与 R12 直接
对比）；介数"插单热点"假说证据不足（0–1 插单/情景，方向不一致）。
机制变化版本，无逐订单等价物（图自检 + 节点一致性代替）。
**Method and evidence:** `r13_road_network.py`（SHA-256
`4C4B0F81B28CDADA75515A3D6D9C3317459D5BC3E18A988B1778A94C9FE94243`）；
复现 `python .
13_reproduction_review.py .
13_road_network.py`
（3 seed × 6 情景 PASS，图独立重算 + 节点一致性）；介数分层分析。
**Observed results:** 6 情景插单率对照、离散化偏差记录、介数分层
齐备于 r13_results.json。
**Analysis and limits:** 离散化偏差（24 节点聚集效应）；RGG 合成拓扑；
A 在边中途绕行为 min(前进/折返) 近似；介数样本不足。裁决
`ACCEPT-FEASIBLE`（限定句 + 三条边界记录，`docs/r13-editorial-decision.md`）。
**Depends on:** P-20260911-r12（价格内生化）

## [P-20260915-r13b] 路网临界性重读（R13-B，R13 补遗）

**Status:** reviewed（当前支撑）
**Claim type:** observation（重读既有输出 + 网络层重算；无新配送随机协议）
**Claim:** 插单失败主因不是"顺路稀有"（96 个 C 中 no_candidate 仅
9.4%）而是 c_saving（提速不足，49.0%）与 b_risk（B 无余量，39.6%）；
RGG 图族枢纽结构"弱-中"（连通分量对定向移除敏感 f50S 比率 0.55、
全局效率弱敏感 ratioE 0.77、判定依赖指标与密度）；协议观察：
_derived 派生 key 未拼 seed → R13 全部情景 × 多 seed 共用单一路网
（graph_seed 1047512493），派生流跨 seed 相同（CRN 不受影响）；
R13B-ext（换图重跑，协议外）插单塌缩方向跨 5 图稳健（0–10.5%，
均值 1.8%），R13 主图偏保守。
**Method and evidence:** `r13b_network_criticality.py`（SHA-256
`704DF4F8A1FE25FB8D5D2BBB27DA2FADDB2A08E3D9CD6A2EA8392C1CCE7B3BBC`）；
复现 `python .\r13b_reproduction_review.py`（独立重读 + 独立图族
重算全 24 图 PASS）；对抗 `python .\r13b_adversarial_sweep.py`
（攻击顺序变体 + 图密度探测 + 换图插单稳健性，控制逐单复现 OK）。
注：哈希统一按 LF 规范化（\r\n→\n）计算，跨平台可复现。
**Observed results:** 拒绝分解表、协议观察、24 图攻击曲线与聚合、
对抗三部分齐备于 r13b_results.json/csv 与
r13b_adversarial_results.json/csv。
**Analysis and limits:** 枢纽判定依赖 [S] 阈值（效率弱/连通强/密度
依赖）；派生协议未修复（协议冻结，修复属范围决策）；R13B-ext 为
协议外变体；近距分析需带仪器重跑。裁决 `ACCEPT-FEASIBLE`（限定句
+ 四条边界记录，`docs/r13b-editorial-decision.md`）。
**Depends on:** P-20260911-r13（路网）

## [P-20260915-r14] 插入窗口（R14，优化阶段第七版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 窗口参数）
**Claim:** 等待窗口（C 插入失败后等 INSERT_WINDOW 分钟重估一次，
W=0 == R13 逐订单等价）总体不可行——6 情景 × W=4 中 C 净提速 4/6
为负（high_peak -16.4 分钟），跨 3 seed 的 9 格中 7/9 W=4 净提速为
负；c_saving 拒单数在 W 扫描下几乎不变（窗口没救回"提速不值"）；
唯一稳健例外：medium_peak × W=2——B 风险跨 seed 3/3 下降
（0.41/0.52/0.42 → 0.35/0.43/0.31）、C 提速均值 0.93 → 3.16 分钟、
插单率不丢；负载交互：关闭降雨需求弹性后 high_peak × W=4 反而
+12.4 分钟（窗口在不挤的世界有用、在挤的世界有害——雨天恰是挤的
世界）。
**Method and evidence:** `r14_insertion_window.py`（SHA-256
`A856B50AAABDF3347F7E18572B0C49CF07BD8EE90F31CB517F803BAD192F45BE`）；
复现 `python .\r14_reproduction_review.py .\r14_insertion_window.py`
（3 seed × 6 情景 PASS，W=0==R13 逐订单等价 + 窗口语义 + 指标重算）；
对抗 `python .\r14_adversarial_sweep.py`（W 极端值 + 多种子 + 降雨
弹性交互）。
**Observed results:** 6 情景 W=4 主结果、W 扫描 grid（0–10）、对抗
三部分齐备于 r14_results.json/csv、r14_grid.csv、
r14_adversarial_results.json/csv。
**Analysis and limits:** 窗口只评估两次（事件触发持续重估未测）；
medium_peak W=2 正效果小样本（1–2 插单/情景）；单图实例（R13 协议
塌缩继承）；近距分析未存盘。裁决 `ACCEPT-FEASIBLE`（限定句 + 四条
边界记录，`docs/r14-editorial-decision.md`）。
**Depends on:** P-20260915-r13b（重读，处方来源）、P-20260911-r13（路网）

## [P-20260915-r15] 事件触发重估（R15，优化阶段第八版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 超时/重估规则）
**Claim:** 评估时机策略有效——high_peak × WAIT_TIMEOUT∈{6,8} 的 C
净提速跨 3 seed 全部为正（T=6：+11.0/+5.3/+4.4 分钟；T=8：
+5.7/+12.7/+10.3），R8–R14 以来首个在 worst-case 情景显著优于
R13 的机制（主图插单率 30.4% vs 4.3%；timeout=0 == R13 逐订单
等价）；但四条边界：正效果单图现象（换 3 图全翻负 -14.2/-15.5/
-40.0，协议外）、B 风险 2/3 seed 上升（0.66/0.80/0.79 vs
0.72/0.69/0.75）、T 参数混沌（T=4 -20.2 / T=6 +11.0 / T=10
-20.7）、低载交税（off-peak T≥2 净提速为负）；近距分析（还
R13-B 的债）：low_peak c_saving 近失（历次最大提速均值 0.94 分钟
贴 delta=1）、high_peak b_risk 远失（历次最小风险均值 1.00 vs
alpha=0.10，预测提速却 62 分钟）。
**Method and evidence:** `r15_event_reeval.py`（SHA-256
`9767BCB532E1EDDF5605BEB91B3C187A944D2DE283183304C77C79C1E4F5DAB7`）；
复现 `python .\r15_reproduction_review.py .\r15_event_reeval.py`
（3 seed × 6 情景 PASS，timeout=0==R13 + 池语义 + 近距日志 + 指标
重算）；对抗 `python .\r15_adversarial_sweep.py`（多种子 × 超时 +
极端 + 跨图重跑 + 近距汇总）。
**Observed results:** 6 情景 T=6 主结果、超时扫描 grid、对抗四部分
齐备于 r15_results.json/csv、r15_grid.csv、
r15_adversarial_results.json/csv。
**Analysis and limits:** 单图实例（R13 协议塌缩继承）——正效果不跨图；
T 混沌使最优超时不可调；低载进池资格需改进；B 风险未守住。裁决
`ACCEPT-FEASIBLE`（限定句 + 四条边界记录，`docs/r15-editorial-decision.md`）。
**Depends on:** P-20260915-r14（窗口，反例）、P-20260915-r13b（重读，协议观察 + 近距债）

## [P-20260915-r16] 进池资格（R16，优化阶段第九版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 资格规则）
**Claim:** 进池资格（仅非 no_candidate 的 C 进池；timeout=0==R13、
elig=False==R15 逐订单等价）是中性偏弱规则——3 seed × 3 情景 ×
T∈{4,6,8} 的 27 格点中 R16 净提速更优仅 9/27，无系统性收益；
过滤小幅降低低载等待税但放弃 low_peak 中 50% 的 no_candidate
救援机会（小样本：3 seed 共 4 例救 2 例）；**delta 微调被证伪**——
delta ∈ {0.5,1.0} 跨 3 seed 逐项相同，低载首评预测提速均值为负
（-7.7 分钟），松门槛够不到任何订单，R15"近失可救"解读修正为
"近失只在等待后存在，即时评估下是远失"；high_peak 的 R15 救援
对资格过滤同样脆弱（同 seed T=6：+11.0→+0.8）。
**Method and evidence:** `r16_pool_eligibility.py`（SHA-256
`48D3BF14C28E95F233A4E7B0B9C156E30C1FC16CF86B63750C80F3C7A4284405`，
LF 规范化）；复现 `python .\r16_reproduction_review.py
.\r16_pool_eligibility.py`（3 seed × 6 情景 PASS，timeout=0==R13 +
elig=False==R15 + 资格语义 + 近距 + 指标重算）；对抗
`python .\r16_adversarial_sweep.py`（R15 vs R16 27 格点 + delta
跨 seed + no_candidate 被救率）。
**Observed results:** 6 情景 T=6 主结果、T×delta grid、对抗三部分
齐备于 r16_results.json/csv、r16_grid.csv、
r16_adversarial_results.json/csv。
**Analysis and limits:** 资格过滤在"no_candidate 常态化"世界未测
（本域内 no_candidate 共 18 例）；单图实例（协议塌缩继承）；轨迹
混沌使单 seed 数字不可外推。裁决 `ACCEPT-FEASIBLE`（限定句 + 四条
边界记录，`docs/r16-editorial-decision.md`）。
**Depends on:** P-20260915-r15（事件触发重估，弱点来源）

## [P-20260917-r17] 顾客耐心与取消（R17，优化阶段第十版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 耐心参数）
**Claim:** 顾客会取消时，"等待税"变成显式订单流失——取消率 70–97%
跨 3 seed 稳定（主结果 55.6–92.3%）；幸存 C 提速大幅上升
（medium_peak +36.6、high_peak +36~+166 分钟）、B 风险下降
（medium_peak 21% vs 无取消 37%）、平台利润少亏（-74 vs -120）
——平台用顾客流失换系统宽松；损失分解：off-peak 取消的 C 预测
提速为负（无望候选）、high_peak 取消的 C 预测提速 +52.3 分钟
（有价值候选，真实损失）；P 极端方向一致（P=1 vs P=10：
high_peak 插入率 26.1%→4.3%）。三条等价链（timeout=0==R13、
elig=False==R15、P>=T==R16）逐订单等价。
**Method and evidence:** `r17_customer_patience.py`（SHA-256
`F29F08BA681DAEB629F1F0D96C5EFF11FA641F58A7EBF88BB4828155F1B7E27D`，
LF 规范化）；复现 `python .
17_reproduction_review.py
.
17_customer_patience.py`（3 seed × 6 情景 PASS，三条等价链 +
取消语义 + 指标重算）；对抗 `python .
17_adversarial_sweep.py`
（多种子 × 耐心 + 极端 + 损失分解）。
**Observed results:** 6 情景 P=4 主结果、PATIENCE 扫描 grid、对抗
三部分齐备于 r17_results.json/csv、r17_grid.csv、
r17_adversarial_results.json/csv。
**Analysis and limits:** PATIENCE 为 [S]（真实耐心无公开数据）；
取消后行为未建模；单图实例（协议塌缩继承）；幸存提速是偏选指标。
裁决 `ACCEPT-FEASIBLE`（限定句 + 四条边界记录，
`docs/r17-editorial-decision.md`）。
**Depends on:** P-20260915-r16（进池资格）、P-20260915-r15（事件触发重估）

## [P-20260917-r18] 真实街网拓扑（R18，优化阶段第十一版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 拓扑参数）
**Claim:** 路网拓扑决定 B 风险基线——无取消（patience=∞）下
high_peak 的 B 风险跨 3 seed：radial（强枢纽，介数基尼 0.827）
24–40% vs rgg（弱-中，0.599）68–80% vs grid（平滑，0.371）
76–83%；radial 的 C 提速 +5.9~+16.7 分钟、平台亏损 -40~-164
（rgg -360~-435）——**枢纽是"稳定器"不是"脆弱点"**，修正 R13-B
潜在误读；方法学修正：R13-B 的效率型枢纽指标（f50E 比率/gap）
区分不了强枢纽（radial ratioE 0.866 ≈ rgg 0.898），介数基尼能
干净区分（0.827 vs 0.599 vs 0.371）；grid 最差（high_peak 插入
0–4%、提速负、B 风险最高）。topo="rgg" == R17 逐订单等价。
**Method and evidence:** `r18_street_network.py`（SHA-256
`1BCA03FF71C849D860FE01BDF52C4302B7F77752D082EC0FCAF34861FAF4C7DA`，
LF 规范化）；复现 `python .
18_reproduction_review.py
.
18_street_network.py`（3 seed × 6 情景 PASS，topo=rgg==R17 +
图独立重算 + 基尼阶梯）；对抗 `python .
18_adversarial_sweep.py`
（枢纽攻击统计 + 无取消拓扑效应）。
**Observed results:** 6 情景 × 3 拓扑主结果、grid、对抗齐备于
r18_results.json、r18_grid.csv、r18_adversarial_results.json/csv。
**Analysis and limits:** 三拓扑各一张实例图（协议塌缩继承），跨图
稳健性需 R18B-ext；网格/放射状为 [S] 合成图；顾客留存死穴不受
拓扑影响。裁决 `ACCEPT-FEASIBLE`（限定句 + 四条边界记录，
`docs/r18-editorial-decision.md`）。
**Depends on:** P-20260917-r17（顾客耐心）、P-20260915-r13b（重读，枢纽指标）

## [P-20260917-r19] 日内双峰需求（R19，优化阶段第十二版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 双峰参数）
**Claim:** 需求集中的效应是拓扑调制的——high_peak 双峰 vs 恒定
（3 seed）：radial 的 B 风险 23%→36%（3/3 上升，+13pp）、rgg
63%→61%（持平）、grid 76%→76%（持平）；medium_peak（radial）
插入率 3/3 上升（0/8/4 → 11/14/11%，峰期订单密 → 更多插入候选）；
R18"拓扑压 B 风险"的 radial 优势被需求集中部分抵消——结构维度
交互调制，非独立。非齐次泊松（thinning）+ 均值守恒
（∫λ(t)dt/T=λ_base）；peak_a=0 == R17 逐订单等价。诚实记录两个
未成立测试：单 seed a/σ 扫描轨迹混沌；峰位扰动无效（模块常量是
def 时绑定的函数默认值）。
**Method and evidence:** `r19_daily_demand.py`（SHA-256
`ED0C8AA922D864D8BE4956266B4312E25E5986234EB62D290549A0B260B3FB63`，
LF 规范化）；复现 `python .
19_reproduction_review.py
.
19_daily_demand.py`（3 seed × 6 情景 PASS，peak_a=0==R17 +
均值守恒 + 峰谷密度 + 图重算）；对抗 `python .
19_adversarial_sweep.py`
（a/σ 扫描 + 峰位扰动 + 拓扑交互）。
**Observed results:** 6 情景 × {恒定,双峰} 主结果、对抗三部分齐备于
r19_results.json、r19_adversarial_results.json/csv。
**Analysis and limits:** 供给日内波动未建模；单图实例（协议塌缩
继承）；峰位/宽度为 [S] 映射。裁决 `ACCEPT-FEASIBLE`（限定句 +
四条边界记录，`docs/r19-editorial-decision.md`）。
**Depends on:** P-20260917-r18（真实街网拓扑）、P-20260917-r17（顾客耐心）

## [P-20260917-r20] 供给日内波动（R20，优化阶段第十三版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 供给形状参数）
**Claim:** 供给波动（无论同相或滞后）系统性恶化 worst-case 的 B
风险——high_peak（radial，双峰需求）3 seed：固定 36/38/33（均值
36）→ 同相 50/46/27（+5pp，2/3）→ 滞后 30 分 59/44/48（+14pp，
3/3）；需求恒定时同样有害（fix 23% → lag30 43%，+20pp）——供给
节奏本身有害，非双峰叠加效应；[F]"骑手响应慢"假设支持（滞后让峰
期在线 1–2 个 → B 链爆炸）；同相设计自我拆台（峰期超额被全在线
上限浪费）；三个结构维度合力把 R18 拓扑优势（radial 36%）推回
50% 以上。supply_a=0 == R19 逐订单等价。
**Method and evidence:** `r20_supply_rhythm.py`（SHA-256
`7A50288E656277477CAA8F730AC0D136AD1F64CF1D7FDFB09B4B7A95663EA080`，
LF 规范化）；复现 `python .
20_reproduction_review.py
.
20_supply_rhythm.py`（3 seed × 6 情景 PASS，supply_a=0==R19 +
供给形状重算 + 其余等价链）；对抗 `python .
20_adversarial_sweep.py`
（需求×供给交互 + 滞后扫描）。
**Observed results:** 6 情景 × {固定,同相} 主结果、grid、对抗齐备于
r20_results.json、r20_grid.csv、r20_adversarial_results.json/csv。
**Analysis and limits:** 供给形状为 [S]（真实骑手面板无公开数据）；
峰期临时增援未建模；单图实例（协议塌缩继承）。开发期修复：
treatment run_world 调用漏传 supply 参数（缩进不匹配）——修复后
重测，"零效果"结论作废。裁决 `ACCEPT-FEASIBLE`（限定句 + 四条
边界记录，`docs/r20-editorial-decision.md`）。
**Depends on:** P-20260917-r19（日内双峰需求）、P-20260917-r18（真实街网拓扑）

## [P-20260917-r21] 峰期临时运力（R21，优化阶段第十四版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 增援参数）
**Claim:** 峰期临时增援把 worst-case 的 B 风险压到地板且剂量-反应——
high_peak（radial，双峰需求）3 seed：固定供给 36% → temp=0.5 13%
→ temp=1.0 7%；同相 41% → 14% → 7%；滞后 50% → 26% → 11%（3/3
seed 稳健）；high_peak 平台亏损 -154 → -37；但插入率同步蒸发
（28→7%）——增援消除拥挤，而拥挤是"付费优先"价值的存在前提
（救 B 与救生意是同一硬币两面）；增援效果对窗口宽度（15/30/60）
稳健。temp_a=0 == R20 逐订单等价。
**Method and evidence:** `r21_surge_capacity.py`（SHA-256
`5D4EE08799862112111D82DDD575C5EACD5061111B7BB06724A5224EEA7EB541`，
LF 规范化）；复现 `python .
21_reproduction_review.py
.
21_surge_capacity.py`（3 seed × 6 情景 PASS，temp_a=0==R20 +
其余等价链）；对抗 `python .
21_adversarial_sweep.py`（剂量-反应
+ 窗口宽度）。
**Observed results:** 6 情景 × {无增援,增援} 主结果、grid、对抗齐备于
r21_results.json、r21_grid.csv、r21_adversarial_results.json/csv。
**Analysis and limits:** 临时骑手成本未计入利润（真实增援花钱）；
增援同质化假设；单图实例（协议塌缩继承）。开发期修复：treatment
riders 生成漏加临时骑手——修复后重测，"零效果"结论作废。裁决
`ACCEPT-FEASIBLE`（限定句 + 四条边界记录，
`docs/r21-editorial-decision.md`）。
**Depends on:** P-20260917-r20（供给日内波动，开放问题来源）

## [P-20260917-r22] 骑手接受行为（R22，优化阶段第十五版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 分成/机会成本参数）
**Claim:** 收入敏感拒绝在默认补偿（fee 5 元、绕行补偿 3 元/km、
机会成本 0.4 元/分 ≈ 时薪 24 元）下从不绑定——A 的接受意愿不成为
约束；收入拒绝是悬崖：opp_cost=1.0（时薪 ~60 元）时 A 拒绝 1–3 个
插单、split=0.3 时插入率 17%→0%（跨 3 seed，阈值在 opp 0.8–1.0，
无中间带）；增援救不了收入拒绝（绑定区加临时骑手 B 风险照降但插入
率仍 ~0–4%，行为约束与运力无关）；被收入拒绝的 C 预测提速 11.8
分钟（有价值候选被"钱不够"拦下）。opp_cost=0 == R21 逐订单等价。
**Method and evidence:** `r22_rider_income.py`（SHA-256
`9B2B453917CD6A110B85A7B67905987BBF9FB7B075321AD4FC649B9392018B24`，
LF 规范化）；复现 `python .
22_reproduction_review.py
.
22_rider_income.py`（3 seed × 6 情景 PASS，opp_cost=0==R21 +
其余等价链）；对抗 `python .
22_adversarial_sweep.py`（阈值位置
+ 增援交互 + 被拒画像）。
**Observed results:** 6 情景 × {无收入,收入敏感} 主结果、grid、对抗
齐备于 r22_results.json、r22_grid.csv、r22_adversarial_results.json/csv。
**Analysis and limits:** OPP_COST/SPLIT_RATE 为 [S]；真实骑手行为
（概率性接受/疲劳/平台信任）未建模；被拒 C 的绕行数据未记录；
单图实例（协议塌缩继承）。裁决 `ACCEPT-FEASIBLE`（限定句 + 四条
边界记录，`docs/r22-editorial-decision.md`）。
**Depends on:** P-20260917-r21（峰期临时运力）

## [P-20260917-r23] 匹配时机规则（R23，优化阶段第十六版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 停止阈值）
**Claim:** 自适应停止（saving 不再增长即停）是"近视"——high_peak
（radial）插入率 17.2% → 3.4%、B 风险 19.4% → 38.7%、C 提速
+19.1 → -2.7 分钟（stop_eps 越激进越差，跨 3 seed）；**R15 的 T
混沌在有耐心（patience=4）下已被 R17 自然压平**（固定 T 的 T=4/6/8
结果全同）——自适应停止修的是一个已不存在的病；无耐心下自适应
确实压缩跨 T 方差（44/35/35 vs 28/37/40）但以插入率 3–7%、B 风险
整体更高为代价（用性能换稳定且更差）；自适应在 ~1.5 分钟放弃
（vs patience 4），丢掉未来插入期权。stop_eps=inf == R22 逐订单
等价。
**Method and evidence:** `r23_matching_timing.py`（SHA-256
`EC7A93379FCE30902226571A50235D67F61A85541CEE68520577B4AAB6F6EBBE`，
LF 规范化）；复现 `python .23_reproduction_review.py
.23_matching_timing.py`（3 seed × 6 情景 PASS，stop_eps=inf==R22
+ 其余等价链）；对抗 `python .23_adversarial_sweep.py`（stop_eps
扫描 + 混沌双检验 + 停止时点）。
**Observed results:** 6 情景 × {固定,自适应} 主结果、对抗齐备于
r23_results.json、r23_adversarial_results.json/csv。
**Analysis and limits:** STOP_EPS 为 [S]；前瞻性等待（预测未来骑手
释放）未实现；单图实例（协议塌缩继承）。开发期修复：stop_eps=inf
"off 哨兵"语义 bug（`x<inf` 恒真）——改为显式检查。裁决
`ACCEPT-FEASIBLE`（限定句 + 四条边界记录，
`docs/r23-editorial-decision.md`）。
**Depends on:** P-20260917-r22（骑手接受行为）、P-20260917-r15（事件触发重估，混沌来源）

## [P-20260923-r18b-ext] 跨图稳健性（R18B-ext，R18 补测）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成路网域 × 24 图实例）
**Claim:** **R18 的跨图结论稳健成立**——high_peak 下 radial 的 B 风险
在 23/24 图（96%）低于 rgg、24/24 图（100%）低于 grid；grid 在
19/24 图（79%）为最高；平台利润三拓扑全部 24 图全负（median：
radial -35.7 vs rgg -288 vs grid -320）。稳健性经子样本（8/16/24 图
100%/100%/96%）、口径变体（eta 行级重算 12/12）、次级情景
（medium_peak 21/24、24/24）、反例图定位（唯一反例 20260016 为
rgg 最优 × radial 最差极端组合）多重检验。"枢纽是稳定器、radial
压 B 风险、grid 最差"从单图现象升级为跨图稳健结论。
**Method and evidence:** `r18b_ext.py`（SHA-256
`B02F2A76442CA1DB0693B1B22BD58F85639573CFA1921935A96AEC328F8544B9`，
LF 规范化）；图注入 `r18._G = generate_street_network(topo,
graph_seed)`，等价锚点 rgg/1047512493 == R18 主运行（3 seed × 6
情景逐订单）；复现 `python .\r18b_ext_reproduction_review.py`
（等价锚点 + 汇总可复算 + 图注入换图 + 数据完整 + 稳健率可复算）；
对抗 `python .\r18b_ext_adversarial_sweep.py`（子样本/领先幅度/
反例图/medium_peak/eta 口径变体）。
**Observed results:** 3 拓扑 × 24 图 × 6 情景 = 432 行，齐备于
r18b_ext_results.json/csv、r18b_ext_adversarial_results.json。
**Analysis and limits:** 图 seed [S]；结论限合成路网域内各图实例；
协议塌缩（R13-B）继承——本版本补测跨图，不修复派生协议。裁决
`ACCEPT-FEASIBLE`（限定句 + 两条边界记录，
`docs/r18b-ext-editorial-decision.md`）。
**Depends on:** P-20260917-r18（真实街网拓扑，R18B-ext 是其跨图补测）

## [P-20260923-r24] 前瞻性等待（R24，优化阶段第十七版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 预测器参数）
**Claim:** **前瞻性等待稳健降低 B 风险**——high_peak 下 B 风险
38.7% → 27.4%（-11.3pp），跨 3 seed 全部低于关闭基线（0.153/0.018/
0.029 vs 0.387），对所有 fore_lookahead（2/4/6/12）与邻域半径
（1/2/3 km）成立（缓解而非转嫁）；**但 C 提速转正是单 seed 现象**
（主 seed +16.1 分钟 vs 关闭 -2.7，3-seed 稳定性为 +5.95/-0.90/
-4.03，仅 1/3 正）；**低载代价确认**（low_offpeak 未兑现 100%、
取消 6 vs 2、提速 -1.12 vs +0.35）。R23 的"匹配时机应前瞻"方向
得到**部分支持**（B 风险维度）。
**Method and evidence:** `r24_forward_waiting.py`（SHA-256
`630F20EB811E64E2CA5ECF5F43CEB7599B8379EC237DBA898CE705668C3A1E55`，
LF 规范化）；等价锚点 predictor_enabled=False == R23(stop_eps=0)（3
seed × 6 情景逐订单）+ lookahead=0 == 关闭；复现 `python
.\r24_reproduction_review.py`（等价锚点 + lookahead=0 + 预测器语义 +
数据完整）；对抗 `python .\r24_adversarial_sweep.py`（lookahead 扫描
+ 邻域扫描 + 3-seed 稳定 + 低载代价）。
**Observed results:** 6 情景 ON/OFF 主结果 + 对抗齐备于
r24_results.json/csv、r24_results_nopred.json（= R23 基线）、
r24_adversarial_results.json。
**Analysis and limits:** 预测器参数 [S]；radial 单图实例（协议塌缩
继承）；提速正效应 seed 敏感，只能写"B 风险稳健下降"不能写"提升
提速"。开发期修复：predictor_enabled 漏传给 treatment 世界（等价
锚点自检抓住）。裁决 `ACCEPT-FEASIBLE`（限定句 + 三条边界记录，
`docs/r24-editorial-decision.md`）。
**Depends on:** P-20260917-r23（匹配时机规则，R24 是其前瞻扩展）

## [P-20260923-r25] 负载感知预测器（R25，优化阶段第十八版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 负载阈值）
**Claim:** **负载感知精确修掉 R24 的低载代价**——low_offpeak/
low_peak/medium_offpeak 的 R25 与 R23 基线逐值相同（未兑现
100%→0、fw_waited 0、提速恢复），低载世界不再白等；**高载收益完整
保留**——high_peak 的 R25 与 R24 逐值相同（提速 +16.11、B 风险
0.274、插入 17.2%），跨情景 B 风险稳健下降（3-seed 0.094/0.035/
0.029 全低于 R23 基线 0.387）；**阈值 1.0 是甜点**（0.5 太低、1.5/2.0
伤高载）。提速正效应仍 seed 敏感（继承 R24，仅 1/3 正）。
**Method and evidence:** `r25_load_aware.py`（SHA-256
`EF7163BC8F35F99083BC8C6154397CF3B985C77B4E96BB0C8A29755AC785F72A`，
LF 规范化）；等价锚点 pred_min_load=0 == R24(True) 与 pred_min_load=inf
== R24(False) == R23(stop_eps=0)（3 seed × 6 情景逐订单）；复现
`python .\r25_reproduction_review.py`（两条锚点 + 负载语义 + 数据
完整 + 主结果可复算）；对抗 `python .\r25_adversarial_sweep.py`
（阈值扫描 + 3-seed 稳定 + medium_peak 阈值对比）。
**Observed results:** 6 情景 R25/R24/R23 对比齐备于 r25_results.json/
csv、r25_results_inf.json（= R23 基线）、r25_adversarial_results.json。
**Analysis and limits:** 负载阈值 [S]；radial 单图实例（协议塌缩继承）；
提速 seed 敏感（继承 R24）——只能写"B 风险稳健下降 + 低载代价消除"。
开发期修复：负载判定逻辑最初 `if pred_min_load < inf 才检查`（inf
时跳过 → 预测器恒开），改 `pred_on = load >= pred_min_load`。裁决
`ACCEPT-FEASIBLE`（限定句 + 三条边界记录，
`docs/r25-editorial-decision.md`）。
**Depends on:** P-20260923-r24（前瞻性等待，R25 是其负载感知修正）

## [P-20260923-r26] 需求前瞻负载预测（R26，优化阶段第十九版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 前瞻视野/阈值）
**Claim:** **需求前瞻在大世界配置的 high_offpeak 带来明确收益**——
提速 -0.56 → +0.86（+1.42 分钟，从负转正）、B 风险 0.098 → 0.078
（-1.96pp）、平台利润 -10 → 0（不再亏损）、系统总时长 -0.30 →
-0.97（高需求非峰时当前负载未达阈值但 λ 即将上升，需求前瞻提前开
预测器）；**但效果配置敏感**——小世界下 high_offpeak 提速跨
lookahead 几乎不变（全 -1.84）、3-seed 不全正，且 high_peak 有代价
（提速Δ=-4.24、B 风险Δ=+0.059）；**低谷边缘小代价**（大世界
low_peak/medium_offpeak 各多白等 1 次）；**高载不变**。
**Method and evidence:** `r26_future_load.py`（SHA-256
`11E0D04CBABF063170EBE8C9345B50954FFD8B1707C6B07FEA272D263636D71C`，
LF 规范化）；三环等价锚点 la=0==R25、min_load=0==R24(True)、
min_load=inf 且 la=0==R24(False)==R23（3 seed × 6 情景逐订单）；复现
`python .\r26_reproduction_review.py`（三锚点 + 投影量纲 + 数据完整 +
主结果可复算）；对抗 `python .\r26_adversarial_sweep.py`（lookahead
扫描 + 3-seed 稳定 + 阈值敏感 + 全情景差异面）。
**Observed results:** 6 情景 la6/la0 对比齐备于 r26_results.json/csv、
r26_results_la0.json（== R25 基线）、r26_adversarial_results.json。
**Analysis and limits:** 前瞻视野/阈值/投影 [S]；radial 单图实例
（协议塌缩继承）；**收益配置敏感**——只能写"特定配置下有效"。开发期
修正：投影量纲流量→存量（初版 λ/online 量纲差数量级、不生效）。
裁决 `ACCEPT-FEASIBLE`（限定句 + 四条边界记录，
`docs/r26-editorial-decision.md`）。
**Depends on:** P-20260923-r25（负载感知预测器，R26 是其需求前瞻扩展）

## [P-20260923-r27] 剩余时间加权负载（R27，优化阶段第二十版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 权重模式）
**Claim:** **剩余时间加权负载在 medium_peak/low_offpeak 有真实收益**
——大世界 medium_peak 提速 +0.79 → +1.74（+0.95）、B 风险 0.024 →
0.012（-1.2pp）、系统总时长 -0.34 → -1.28；low_offpeak 提速 -1.78 →
-1.01（+0.77）——time 负载区分"刚出发 vs 马上送完"的骑手，预测器
开关更准；**跨阈值/跨前瞻稳健**（对抗小世界下 medium_peak 的 time
优势在所有阈值 0.5/1.0/1.5 与所有前瞻 0/3/6/12 成立）；**但 3-seed
下提速 1/3 变差、high_offpeak/low_peak 有代价**（medium_peak deltas=
[+2.93,-1.64,+1.9]；high_offpeak 提速 +0.86 → -1.37 抵消 R26 需求前瞻
收益；low_peak -1.10 → -2.05）——负载度量是情景依赖的权衡。
**Method and evidence:** `r27_time_weighted.py`（SHA-256
`65C2B503F24B0B2D110222B5DE5B851ED98A170FCA46719DAB46506418FCF89D`，
LF 规范化）；等价锚点 weight_mode="count" 且 load_lookahead=0 ==
R25、min_load=0==R24(True)、min_load=inf 且 la=0==R24(False)==R23（3
seed × 6 情景逐订单）；复现 `python .\r27_reproduction_review.py`
（三锚点 + 负载指标 + 数据完整 + 主结果可复算）；对抗 `python
.\r27_adversarial_sweep.py`（全情景差异面 + 3-seed 稳定 + 阈值敏感 +
前瞻交互）。
**Observed results:** 6 情景 time/count 对比齐备于 r27_results.json/
csv、r27_results_count.json（== R26 基线）、r27_adversarial_results.json。
**Analysis and limits:** 权重模式/阈值/前瞻 [S]；radial 单图实例
（协议塌缩继承）；确认 R23-R27 系统模式：B 风险稳健、提速 seed 敏感。
裁决 `ACCEPT-FEASIBLE`（限定句 + 四条边界记录，
`docs/r27-editorial-decision.md`）。
**Depends on:** P-20260923-r26（需求前瞻负载预测，R27 是其负载权重改进）

## [P-20260923-report-r0-r27] 综合研究报告（R0–R27 合成）

**Status:** reviewed（综合卡片，`docs/RESEARCH_REPORT.md`）
**Claim type:** synthesis（合成域内证据链的综合叙述）
**Claim:** 合成域内雨天付费优先被两个独立维度证据否决——平台结构性
不赚钱（R12：全部 fee/弹性扫描下利润几乎处处为负，根因补偿结构失衡）
与高价值顾客在最需要时流失（R17：取消率 70–97% 跨 seed 稳定，high_
peak 取消的 C 预测提速 +52.3 分钟）；现实结构（R18-R22：路网/拓扑/
需求/供给/骑手）系统性让机制更难而非更易；匹配时机线（R23-R27）唯一
可稳健声明的是前瞻等待降低 B 风险（R24：high_peak -11.3pp 跨 3 seed；
R25 修掉低载代价；R26/R27 配置/seed 敏感），提速收益始终 seed 敏感。
28 版本链的价值在把"不可行"钉成可复现、可审查、可交接的证据。
**Method and evidence:** 综合 `docs/RESEARCH_REPORT.md`（L1 卡片，
导航至 28 份 `docs/<ver>-editorial-decision.md` + `versions/<ver>/`）；
全部结论 [O] 带证据标签；全量验证 `run_all_checks.py`（62 项）应全绿。
**Analysis and limits:** 全部 [S] 参数 + [O] 观察；单图实例（协议塌缩
继承）；禁止 causal，不构成真实平台主张。
**Depends on:** P-20260923-r27（最新版本）+ P-20260923-r18b-ext（跨图稳健）等全部 P-* 条目

## [P-20260930-r28] 负载阈值优化（R28，优化阶段第二十一版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 阈值/α）
**Claim:** **P13 部分成立**——（1）弱版本成立：负载阈值确实影响结果，最优
阈值随情景变（medium_peak 提速 θ*=1.0 但利润 θ*=1.25、low_peak 提速
θ*=1.5、high_peak 对阈值完全免疫=恒开）；R25 的固定 1.0 是简化；（2）强
版本未获支持：medium_peak 的 θ=1.0 只在 1/3 seed 优于邻域（0.75/1.25），
2/3 seed 与 0.75 不可区分——"1.0 显著次优"不成立，R25 默认在多数 seed
合理；（3）**state 模式负结果**：状态依赖阈值（在线骑手占比作状态）在
6 情景 × 3 seed 整场零差异——供给侧占比不是有效状态变量。
**Method and evidence:** `r28_threshold_opt.py`（SHA-256
`80051DC01D45F4A32D4F38C62F76A2F95C41EF3BA2EF7BA2F52445AB25610A44`，
LF 规范化）；等价锚点 threshold_mode="fixed" 且 pred_min_load=1.0 == R27、
min_load=0==R24(True)、min_load=inf 且 la=0==R24(False)==R23（3 seed × 6
情景逐订单）；复现 `python .\r28_reproduction_review.py`（三锚点 + θ_eff
语义 + P13 扫描可复算 + 数据完整）；对抗 `python .\r28_adversarial_sweep.py`
（阈值分辨力 + high_peak 免疫 + state 差异面）。
**Observed results:** r28_results.json/csv（== R27 逐值一致）、
r28_threshold_scan.json（θ∈{0..2.0} 扫描）、r28_adversarial_results.json。
**Analysis and limits:** 阈值/α [S]；radial 单图实例（协议塌缩继承）；
提速/利润最优阈值冲突（1.0 vs 1.25）暗示单阈值无法同时优化两目标，
P8（动态补偿）可能是更本质的杠杆。开发期修正：state 初版用 L_now 作
状态与判据恒等，改用在线骑手占比并抽成 `_effective_threshold` 纯函数。
裁决 `ACCEPT-FEASIBLE`（限定句 + 三条边界记录，
`docs/r28-editorial-decision.md`）。
**Depends on:** P-20260923-r27（剩余时间加权负载，R28 是其阈值优化）

## [P-20260930-r29] 动态 B 补偿（R29，优化阶段第二十二版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 补偿模式）
**Claim:** **P8 部分成立**——（1）弱版本成立：动态补偿（按 B 实际延误计价）
改善平台利润：大世界 6 情景合计 -69.03 → -56.18（少亏 12.85），high_offpeak
少亏 64%；小世界 high_peak 改善随 B_COMP 基准线性增长（+2.41/+4.81/+9.62
对应 B_COMP=5/10/20）——固定 10 元确实"多赔"；（2）强版本部分成立但 seed
敏感：medium_peak 在 dynamic 下 seed 20260910 盈利 +1.76（3 seed：
-11.19/+1.76/-2.41）——动态补偿在个别随机世界下真正翻盘，但多数 seed 仍亏；
"系统性翻盘"未获支持，"不可能翻盘"也被证伪；（3）平台不赚钱根因从"补偿
结构失衡"细化为"收入-成本结构性缺口 + 随机性"——动态补偿是必要不充分的
修复，收入端（优先费/需求弹性）可能是更本质的杠杆。
**Method and evidence:** `r29_dynamic_comp.py`（SHA-256
`33B6FA55AA7CFBBF91E06D1DE14EC40D660FBFAEA2ED1AC77FB35B77B6B283C5`，
LF 规范化）；等价锚点 b_comp_mode="fixed" == R28、min_load=0==R24(True)、
min_load=inf 且 la=0==R24(False)==R23（3 seed × 6 情景逐订单）；复现
`python .\r29_reproduction_review.py`（三锚点 + _b_comp_cost 会计 + P8 结果
可复算 + 数据完整）；对抗 `python .\r29_adversarial_sweep.py`（B_COMP 基准
扫描 + 3-seed 稳定 + 全部情景盈利面 + 阈值交互）。
**Observed results:** r29_results.json/csv、r29_results_dyn.json（dynamic
主结果）、r29_adversarial_results.json。
**Analysis and limits:** 补偿模式/B_COMP [S]；radial 单图实例（协议塌缩
继承）；medium_peak 1/3 seed 翻盘证明"平台不赚钱"非绝对。开发期修正：对抗
B_COMP 扫描参数未传入，用 monkeypatch r29.B_COMP 修复。裁决
`ACCEPT-FEASIBLE`（限定句 + 三条边界记录，
`docs/r29-editorial-decision.md`）。
**Depends on:** P-20260930-r28（负载阈值优化，R29 是其补偿结构改进）

## [P-20261001-r30] 盈亏门槛（R30，优化阶段第二十三版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 门槛机制）
**Claim:** **P16 弱版本成立**——盈亏门槛（margin_gate=True：插单仅当
fee ≥ 3×绕行km + 边际补偿预测，口径与会计一致）在不增加任何情景插单数
的前提下改善平台利润：6 情景合计 fixed -69.03 → -37.43、dynamic
-56.18 → -33.81；medium_peak 插单归零利润转 0（该情景插单边际全负）。
**关键发现：默认定价（fee=5）下被门槛放行的插单全部为"救援型"**
（comp_marg<0：fixed 精确 −10.00、dynamic −12.7~−14.6，把预计迟到 B 拉回
承诺内）——付费优先的唯一盈利形态是赚省下的补偿而非 fee。门槛不是盈利
机制：盈利世界出现在 fee≥10 的 medium_peak（+2.98），而 fee=40 高费率
自毁（弹性需求流组成下 B 替补进需求流 124→150、迟到 B 2→7、补偿
13.56→73.75）。门槛按期望乘数预测边际、事后实现有噪声（3 seed 唯一例外
medium_peak seed 20260911 Δ=-2.5）——改善是"平均占优"非"逐世界占优"。
**Method and evidence:** `r30_margin_gate.py`（SHA-256
`90C2614CADDE09BF814101320914751A106A694122A126B8F9A3042211B7BA28`，
LF 规范化）；等价锚点 margin_gate=False == R29（fixed/dynamic 双口径）
+ 上溯 R28（3 seed × 6 情景逐订单）；复现
`python .\r30_reproduction_review.py`（锚点 M/继承 + _marginal_comp 会计
单测 + 门槛记账一致性 + P16 可复算 + 数据完整）；对抗
`python .\r30_adversarial_sweep.py`（费率扫描 + B_COMP 基准扫描 + 3-seed
稳定性 + 救援记账与迟到归因）。
**Observed results:** r30_results.json/csv、r30_results_gate.json/csv、
r30_results_dyn.json/csv、r30_results_gate_dyn.json/csv（门槛开双口径）、
r30_adversarial_results.json。
**Analysis and limits:** 门槛/口径/B_COMP/fee [S]；radial 单图实例（协议
塌缩继承）；救援型插单依赖 b_after<b_before 预测（B 段重抽乘数），真实
平台可识别性未测；边际补偿为上界口径（承诺推后），门槛偏保守。开发期
修正：审查 comp_marg 界初版写死 [−10,10]，dynamic 救援可低于 −10，改为
结构性不变量；对抗 B_COMP 扫描小世界无插单可拦（空转），移至大世界。
裁决 `ACCEPT-FEASIBLE`（限定句 + 四条边界记录，
`docs/r30-editorial-decision.md`）。
**Depends on:** P-20260930-r29（动态 B 补偿，R30 是其决策端内生化）

## [P-20261001-r31] 门槛加成与定价×准入交互（R31，优化阶段第二十四版）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] 加成机制）
**Claim:** **P17 弱版本成立、强版本证伪；P15 交互第一轮证实**——
（1）默认费率（fee=5）下 margin 分布双峰化（救援型大正 +5.7~+10.1、
普通型全负），(0,μ] 无中间地带：μ∈{1,2,5} 接受集合与 μ=0 完全相同
（零咬合）；（2）fee=10 处加成咬合且方向随情景反转：high_peak μ=5 少亏
8.48（拦掉预测边际 +7.97、实现贡献 -8.48 的噪声单——P17 直接案例），
medium_peak μ=5 误伤 +2.98 正利润——**不存在情景无关的最优 (fee, μ)
分离规则**；（3）fixed 阶梯口径下 margin ∈ {−10,0,+10} 稀疏、加成永远
无咬合——鲁棒机制以连续计价为前提；（4）实现-预测缺口 -65.96（high_peak）
混合救援预测误差与基线迟到补偿——门槛天花板由基线迟到决定（~23 元）；
（5）[S] 需求弹性 e=1 是单位弹性退化（n_applied×fee 守恒），e=0.5/2 下
费率景观定性改变——R12-R31 全部费率结论带有该印记，P9（需求内生化）
升级为定价端结论可信的前提。
**Method and evidence:** `r31_gate_markup.py`（SHA-256
`5E5C64A1E0876B35955034F3B76075C9DC81FBB72A3FBCF8C5F2ACCAA40CD016`，
LF 规范化）；等价锚点 gate on + μ=0 == R30（双口径）+ gate off == R29
（3 seed × 6 情景逐订单）；复现 `python .\r31_reproduction_review.py`
（锚点 N/继承 + 加成记账 + 双峰性 + 数据完整）；对抗
`python .\r31_adversarial_sweep.py`（fee×μ 网格 + 噪声鲁棒性 + fixed
稀疏性 + 3-seed + 弹性退化）。
**Observed results:** r31_results_mu{1,2,5}.json/csv（dynamic 主扫描）、
r31_results_mu{1,2,5}_fixed.json/csv（fixed 口径存档）、
r31_adversarial_results.json。
**Analysis and limits:** μ/fee/e/口径 [S]；radial 单图实例（协议塌缩
继承）；"加成吸收噪声"直接案例仅 1 例（3-seed 小世界改善 1/3、无恶化）。
开发期失误转化为发现：μ 扫描第一轮误用 fixed 口径，暴露 fixed 阶梯
margin 稀疏性。裁决 `ACCEPT-FEASIBLE`（限定句 + 四条边界记录，
`docs/r31-editorial-decision.md`）。
**Depends on:** P-20261001-r30（盈亏门槛，R31 是其鲁棒化与联合设计检验）

## [P-20261001-r32] 需求内生化（R32，优化阶段第二十五版，P9 第一阶段）

**Status:** reviewed（当前支撑）
**Claim type:** observation（合成系统域 + [S] WTP 需求流）
**Claim:** **P9 第一阶段成立**——（1）需求内生化（demand_mode="wtp"：
订单级支付意愿 w=−μ·ln(1−u)，申请 iff w≥fee，μ 校准使 fee=5 申请率
=P_PRIORITY=0.20）恢复收入端响应：low_peak 首现正利润（fee=10 +7.03），
费率景观从幂律"平收入退化"变为收入势 vs B 替代的真权衡（fee=5 合计
-21.44 最优；高费率下 high_peak n_b 110→153、迟到 B 1→6）；
（2）**付费优先的可行性由 WTP 分布右尾决定**：μ 翻倍（6.21）后
medium_peak（+2.36）与 high_peak（fee=10，+5.75）系统性转正——同一个
机制、门槛、补偿制度，只改客群支付意愿分布，平台从全面亏损转系统盈利；
（3）门槛拦亏价值保持（fee=5 high_peak -19.25→-13.22）——P16 与 P9
互补；（4）**根因链定位完成**：平台不赚钱 = 补偿结构（R29 修）+ 决策
内生化（R30/R31 修）+ 支付意愿不足（R32 定位，未修）。
**Method and evidence:** `r32_wtp_demand.py`（SHA-256
`26A4F68E6732ECFE96D218B784BBF4E02DC6A3DE0AFE07852AB5E6D6092BEC14`，
LF 规范化）；等价锚点 demand_mode="power" == R31（双配置 3 seed × 6
情景逐订单）；复现 `python .\r32_reproduction_review.py`（锚点 W + WTP
行级记账 + 跨 seed 标签塌缩可复算 + P9 可复算 + 数据完整）；对抗
`python .\r32_adversarial_sweep.py`（gate on/off + μ 尺度敏感性 + 3-seed
+ B 替代 + 收入势闭式自检）。
**Observed results:** r32_results_wtp_fee{5,10,20,40}.json/csv、
r32_adversarial_results.json。
**Analysis and limits:** WTP 分布族（指数）/μ/fee [S]；radial 单图实例
+ 协议塌缩继承（WTP 流 key 不含 seed——wtp 标签跨 seed 相同，wtp vs
power 的 fee=5 利润差是组成重排非模型优劣）；战略顾客行为（P9 完整版）
未建模。开发期记录：校准自检初版聚合 10 seed 因塌缩无效，改为公式级
长序列检查。裁决 `ACCEPT-FEASIBLE`（限定句 + 四条边界记录，
`docs/r32-editorial-decision.md`）。
**Depends on:** P-20261001-r31（门槛加成与定价×准入交互，R32 解锁其
定价端）


## P-20261004-r33：比较基准、资源与失败核算修订

状态 `REVISE-UNDETERMINED`。从冻结R32派生新版本，固定需求/8名骑手比较普通、立即优先、等待优先；包括无雨参照和共同承诺。54单元/162世界的逐订单、资源与合同账可重算；旧实现的路径/事件/随机问题只在R33修复，旧档案不回写。结论与参数、源码哈希和完整输出见 [R33结果](docs/r33-results.md)及 [版本目录](versions/r33/)。失败惩罚与财务转移分别报告；没有全面成本、独立完整对抗或全域可行性裁决。


## P-20261025-r34：冻结主实验——付费优先约束相对普通插入基准

状态 `REVISE-UNDETERMINED`。按[研究契约](docs/paper/research-contract.md)在运行前冻结协议（`FROZEN-BEFORE-FORMAL-RUN`，主种子 2026101604），同动作集配对比较 T0 链尾普通 / T1 链尾优先 / I0 普通最小完成时间插入 / I1 插入加优先约束：3 图族 × 10 图 × 10 订单流 × 2 负载 × 3 雨强 = 1800 单元 / 7200 世界，130,680 个到达订单；全接单、已知备餐、按任务固定旅行乘数、确定性逐次增量预算（非概率保护）。主对比 I1−I0 在全部 18 分层为正且 95% 图簇区间不跨零（+0.06～+7.37 分/单），C 自身更慢、B 期限不变、改善集中于 I0−T0 诊断；结论与边界见 [R34结果](docs/r34-results.md)、[裁决](docs/r34-editorial-decision.md)、[正式运行](versions/r34/formal_main_v1/)、[分析产出](versions/r34/analysis_main_v1/)。作者侧计算审计已完成；无独立对抗审查、无完整利润与福利，不构成真实平台结论。
