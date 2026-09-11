---
type: research
title: "雨天付费优先外卖配送模拟：参数与文献证据表"
tags:
  - research-design
  - 外卖配送
  - 动态调度
  - 随机旅行时间
  - 机会约束
  - 雨天
  - work-in-progress
status: developing
created: 2026-09-09
---

# 雨天付费优先外卖配送模拟：参数与文献证据表

## 用途与边界

本页服务于一个**合成的条件性运营模拟**：比较普通派单与“将已备餐的 C 插入正配送 B 的 A、且 C 必须先于 B 送达”的规则。它不是现实平台算法的还原、因果识别或最优定价建议。

仓库中的 V1 代码只实现 B/C 队列插入，尚未实现空间位置、在途 A、取餐和逐路线旅行时间；本页关于 A—B—C 的描述是后续 V2 的研究规范，不能倒写为 V1 已实现的机制。

模型中的 C 仅在同时满足两项条件时插入：

1. 预测到达相对普通派单至少提前 \(\delta\) 分钟；
2. \(P(T_B > ETA_B + 10\text{ 分钟}) \le \alpha\)，其中 \(\alpha\in\{1\%,5\%,10\%\}\)。

不满足时，C 回退到普通队列。所有未获直接证据支持的值均为情景参数，不能在写作中表述为平台事实。

## 一、可进入模型的证据

| 模型对象 | 已核验事实 | 可用方式 | 禁止推断 |
|---|---|---|---|
| 动态插单基准 | 餐饮即时配送可建模为订单批次、骑手分配、路线与滚动重优化的联合问题；`Insertion` 与 `Myopic` 可作为可比较策略。 | 以“普通队列 + 空闲骑手”作基准，和“满足约束后插入在途 A”作处理；采用共同随机数重复比较。 | 不把任一启发式称为真实平台算法或全局最优。 |
| B 的服务保护 | 随机旅行时间下可对每位客户设置时间窗违约概率约束，并在路线可行性检查中传播到达时间分布。 | 使用 \(\alpha=1\%,5\%,10\%\) 作为敏感性服务标准。 | 这些阈值不是已观察到的平台 SLA。 |
| 雨天平均速度 | 北京浮动车数据中，高峰大雨下高速/快速路、主干道、支路/集散路速度分别下降约 15.2%、13.4%、12.2%。 | 将其作为雨天速度乘数的**外部量级锚点**，至少报告不使用该锚点的敏感性结果。 | 不把机动车浮动车结果直接当成外卖电动车／自行车的真实降速。 |
| 雨天旅行时间可靠性 | Boston Uber Movement 的 100 个 OD 对中，buffer index 均值由正常天气的 0.3612 升至轻雨 0.3710、中雨 0.4329、大雨 0.4384、极端雨 0.4579；雨天效应并非所有 OD 单调恶化。 | 令雨天改变旅行时间分布的尾部或可靠性，并允许 OD 异质性。 | buffer index 不是标准差，不能把增幅机械等同为 \(\sigma\) 的增幅。 |
| 高峰结构 | 一项美团一周订单数据有 405,180 个有效订单、4,950 名骑手；午间（12–13 时）与晚间（18–19 时）均出现订单与骑手峰，约 8,000 单与 4,000 名活跃骑手。 | 用于设置午、晚高峰的相对到达强度与固定骑手规模的量级检查；仿真输出可与其 16.7% 总延误率作外部比较。 | 不能把该匿名城市一周的计数转写为任意城市的每分钟 \(\lambda\)，更不能推断雨天需求弹性。 |
| 优先送达服务 | Uber Eats 公开说明：Priority 订单在批量配送中优先送达，且另收 Priority Fee。 | 只作为“付费优先 + 批次中先送达”这一机制确实存在的制度事实。 | 不据此推断中国平台规则、骑手分成、是否退款或调度逻辑。 |

## 二、必须保留为情景参数的项目

| 参数 | 状态 | 处理纪律 |
|---|---|---|
| 骑手专属的雨天速度与方差 | 无可外推公开逐单证据 | 设低、中、高情景；明确标作 synthetic。 |
| 雨天订单到达率变化 | 无可复核的同平台天气—订单弹性 | 不预设正负方向；以敏感性区间呈现。 |
| 雨天骑手供给变化 | 无公开、可复核的登录／退出面板 | 第一版固定供给；后续独立改变供给，不能与需求冲击混写。 |
| 付费优先申请比例 | 无公开的需求或支付意愿证据 | 外生设定；加价不改变第一版的申请比例。 |
| 优先费与骑手分成 | 真实合同与结算规则不可核验 | 加价和分成均作网格扫描，不报告“最优”现实价格。 |
| 真实派单／插单算法 | 平台专有 | 透明地采用基准启发式；不能声称复现美团、饿了么或 Uber。 |
| \(\alpha\) 与 10 分钟保护 | 缺乏跨平台统一规则 | 解释为研究者设定的消费者保护标准。 |

## 三、模型结果必须同时报告

- 所有订单从生成至送达的平均完成时间与超时率；高峰结束后继续运行至队列清空。
- B 的平均延迟、分位数、\(P(T_B>ETA_B+10)\) 与原承诺时间后的逾期率。
- C 相对基准的实际节省时间、未兑现 \(\delta\) 提速的比例，以及实际支付的加价；不将其货币化为消费者福利。
- A 的单位在线净收入，及全部活跃骑手的收入均值与分布。
- 平台增量收入：优先费减骑手激励、B 的逾期补偿和额外运营成本；不把消费者支付额直接等同为平台利润。

## 四、最低可复现性要求

1. 每个处理／基准对使用相同订单、位置和路况随机抽样（common random numbers）。
2. 旅行时间冲击以路线或时段为单位保留相关性；不得默认所有路段独立。
3. 将“预测正确、完整观察骑手位置和路况分布”写作第一版的效率上界假设。
4. 若所有合理情景下双赢区域为空，或只出现在极端加价／分成下，则结论应为该机制在当前条件下缺乏可行性，而非继续挑选参数。

## 参考来源

1. Simoni, M. D., & Winkenbach, M. (2023). *Crowdsourced on-demand food delivery: An order batching and assignment algorithm*. Transportation Research Part C, 149, 104055. https://doi.org/10.1016/j.trc.2023.104055
2. Ehmke, J. F., Campbell, A. M., & Urban, T. L. (2015). *Ensuring service levels in routing problems with time windows and stochastic travel times*. European Journal of Operational Research, 240(2), 539–550. https://doi.org/10.1016/j.ejor.2014.06.045
3. Zhang, J., Song, G., Gong, D., Gao, Y., Yu, L., & Guo, J. (2018). *Analysis of rainfall effects on road travel speed in Beijing, China*. IET Intelligent Transport Systems, 12(2), 93–102. https://doi.org/10.1049/iet-its.2017.0039
4. Zhang, Y., et al. (2020). *Impacts of rainfall on travel time reliability*. Journal of Advanced Transportation. https://doi.org/10.1155/2020/8816020
5. Lu, M., Liu, R., Jin, Z., & Yuan, Q. (2026). *A causal discovery and inference framework for on-demand food delivery delays*. npj Sustainable Mobility and Transport, 3, 22. https://doi.org/10.1038/s44333-026-00097-1
6. Uber Eats. *How the different delivery options work*. https://help.uber.com/en/ubereats/restaurants/article/how-the-different-delivery-options-work?nodeId=b11a4cf0-efb6-4334-96b4-b6ad34481253
