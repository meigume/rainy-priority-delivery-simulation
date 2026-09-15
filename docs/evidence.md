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

## 五、优化阶段文献借用地图（2026-09-15 检索，[F] 元数据核验）

复杂网络与平台机制文献，作为 R13 起建模思想与方法借用来源。全部条目
的元数据（标题/作者/年份/期刊/DOI）经 OpenAlex/Crossref 于
2026-09-15 核验；机制描述基于摘要或既有知识，**借入前建议读全文**。
检索渠道说明：arXiv API 当日 503/429 限流、Semantic Scholar 429、
Zotero 本地 API 502，均不可用；以 OpenAlex/Crossref 为主。

### 平台机制类（借用到优化阶段各版本）

| 文献 | 借用到 | 用途与结果 |
|---|---|---|
| Bimpikis, Candogan, Sabán (2017). *Spatial pricing in ride-sharing networks*. Proc. 12th Workshop on the Economics of Networks (EC'17). DOI 10.1145/3106723.3106728 | R14 候选（区域定价） | 网络供需流结构 → 区域均衡价格；"中心性→价格"理论先例（介数热点假设的第二次检验依据） |
| Liu, He, Shen (2020). *On-Time Last-Mile Delivery: Order Assignment with Travel-Time Predictors*. Management Science. DOI 10.1287/mnsc.2020.3741 | R7/R8 对标 | 行程时间预测器与派单优化的兼容性设计（对标 MC 预测 + 插单决策） |
| Zhao, Papier, Teo (2024). *Market Thickness in Online Food Delivery Platforms: The Impact of Food Processing Times*. MSOM. DOI 10.1287/msom.2021.0354 | R14（插入窗口） | 延迟派单让市场变厚——R14 机制来源（实测：固定窗口失灵，等待税 > 匹配收益） |
| So & Song (1998). *Price, delivery time guarantees and capacity selection*. EJOR. DOI 10.1016/s0377-2217(97)00314-7 | R8 对标 | 定价 + 送达时间承诺 + 运力选择的联合最优（我们的 ETA 承诺体系） |
| Hu, Hu, Han (2021). *Surge Pricing and Two-Sided Temporal Responses in Ride Hailing*. MSOM. DOI 10.1287/msom.2020.0960 | R10 对标 | 骑手供给响应滞后于顾客——雨天可行带窄的供给侧解释 |
| Castillo, Mollenkopf, Bell, Esper (2022). *Designing technology for on-demand delivery: The effect of customer tipping...*. JOM. DOI 10.1002/joom.1187 | R15 候选（小费优先） | 与"付费换优先"最接近的实证先例（小费 → 骑手行为 → 履约） |
| Fatehi & Wagner (2021). *Crowdsourcing Last-Mile Deliveries*. MSOM. DOI 10.1287/msom.2021.0973 | 背景 | 众包最后一公里 |
| Boysen, Fedtke, Schwerdfeger (2020). *Last-mile delivery concepts: a survey from an operational research perspective*. OR Spectrum. DOI 10.1007/s00291-020-00607-8 | 背景 | 最后一公里运筹综述 |
| Chen, Wang, Wang, Wang, Ren (2021). *An effective matching algorithm with adaptive tie-breaking strategy for online food delivery problem*. Complex & Intelligent Systems. DOI 10.1007/s40747-021-00340-x | 背景 | 真实平台（美团）派单匹配的公开研究 |
| Qi, Li, Liu, Shen (2018). *Shared Mobility for Last-Mile Delivery: Design, Operational Prescriptions...*. MSOM. DOI 10.1287/msom.2017.0683 | 背景 | 共享出行做最后一公里 |
| Gdowska, Viana, Pedroso (2018). *Stochastic last-mile delivery with crowdshipping*. Transportation Research Procedia. DOI 10.1016/j.trpro.2018.09.011 | 背景 | 随机性 + 众包配送 |

### 复杂网络方法类（借用到 R13-B 与路网分析）

| 文献 | 借用到 | 用途与结果 |
|---|---|---|
| Crucitti, Latora, Porta (2006). *Centrality measures in spatial networks of urban streets*. Physical Review E. DOI 10.1103/physreve.73.036125 | R13-B 对标 | 真实街网介数强异质——RGG"弱枢纽"结论的 [F] 对照基线 |
| Porta, Crucitti, Latora (2006). *The network analysis of urban streets: A dual approach*. Physica A. DOI 10.1016/j.physa.2005.12.063 | R13-B 对标 | 街网中心性分析（对偶方法） |
| Crucitti, Latora, Porta (2006). *Centrality in networks of urban streets*. Chaos. DOI 10.1063/1.2150162 | R13-B 对标 | 街网中心性与自组织 |
| Abdulla & Birgisson (2020). *Characterization of Vulnerability of Road Networks to Random and Nonrandom Disruptions Using Network Percolation Approach*. J. Computing in Civil Engineering. DOI 10.1061/(asce)cp.1943-5487.0000938 | R13-B（枢纽攻击） | 路网渗流/关键节点脆弱性方法 |
| Solé, Rosas-Casals, Corominas-Murtra, Valverde (2008). *Robustness of the European power grids under intentional attack*. Physical Review E. DOI 10.1103/physreve.77.026102 | R13-B（枢纽攻击） | 按介数移除 → 相变的标准方法（R13-B Tier B 的直接来源） |
| Li, Krushinsky, Reijers, Van Woensel (2014). *The Share-a-Ride Problem: People and parcels sharing taxis*. EJOR. DOI 10.1016/j.ejor.2014.03.003 | 插单机制对标 | 乘客+包裹共乘、插单绕行约束——与"C 插进 A 的链"最接近的运筹模型 |
| Zhang, Liu, Li, Xu, Chen (2023). *Stable Matching for Crowdsourcing Last-Mile Delivery*. IEEE TITS. DOI 10.1109/tits.2023.3266754 | 第二层人本边界候选 | 稳定匹配 → 骑手公平的量化概念 |

**证据标签**：以上全部为 [F]（元数据核验）；其中已读摘要的
（Mgmt Sci 2020、MSOM 2024、EJOR 1998、MSOM 2021、JOM 2022、
JCCE 2020、C&IS 2021）机制描述基于摘要；其余基于既有知识，借入前
需读全文。未检索到"付费优先插单"的 exact 同类模型——最接近的是
小费换优先（JOM 2022）、送达承诺定价（EJOR 1998）与插单运筹
（Share-a-Ride 2014）。

## 参考来源

1. Simoni, M. D., & Winkenbach, M. (2023). *Crowdsourced on-demand food delivery: An order batching and assignment algorithm*. Transportation Research Part C, 149, 104055. https://doi.org/10.1016/j.trc.2023.104055
2. Ehmke, J. F., Campbell, A. M., & Urban, T. L. (2015). *Ensuring service levels in routing problems with time windows and stochastic travel times*. European Journal of Operational Research, 240(2), 539–550. https://doi.org/10.1016/j.ejor.2014.06.045
3. Zhang, J., Song, G., Gong, D., Gao, Y., Yu, L., & Guo, J. (2018). *Analysis of rainfall effects on road travel speed in Beijing, China*. IET Intelligent Transport Systems, 12(2), 93–102. https://doi.org/10.1049/iet-its.2017.0039
4. Zhang, Y., et al. (2020). *Impacts of rainfall on travel time reliability*. Journal of Advanced Transportation. https://doi.org/10.1155/2020/8816020
5. Lu, M., Liu, R., Jin, Z., & Yuan, Q. (2026). *A causal discovery and inference framework for on-demand food delivery delays*. npj Sustainable Mobility and Transport, 3, 22. https://doi.org/10.1038/s44333-026-00097-1
6. Uber Eats. *How the different delivery options work*. https://help.uber.com/en/ubereats/restaurants/article/how-the-different-delivery-options-work?nodeId=b11a4cf0-efb6-4334-96b4-b6ad34481253
7. Bimpikis, K., Candogan, O., & Sabán, D. (2017). *Spatial pricing in ride-sharing networks*. Proceedings of the 12th Workshop on the Economics of Networks, Systems and Computation (EC'17). https://doi.org/10.1145/3106723.3106728（OpenAlex 合并记录亦指向 Operations Research 同名期刊版，页码本次未单独核验）
8. Liu, S., He, L., & Shen, Z.-J. M. (2020). *On-Time Last-Mile Delivery: Order Assignment with Travel-Time Predictors*. Management Science, 67(7), 4095–4119. https://doi.org/10.1287/mnsc.2020.3741
9. Zhao, Y., Papier, F., & Teo, C.-P. (2024). *Market Thickness in Online Food Delivery Platforms: The Impact of Food Processing Times*. Manufacturing & Service Operations Management, 26(3), 853–872. https://doi.org/10.1287/msom.2021.0354
10. So, K. C., & Song, J.-S. (1998). *Price, delivery time guarantees and capacity selection*. European Journal of Operational Research, 111(1), 28–49. https://doi.org/10.1016/s0377-2217(97)00314-7
11. Hu, B., Hu, M., & Han, Z. (2021). *Surge Pricing and Two-Sided Temporal Responses in Ride Hailing*. Manufacturing & Service Operations Management, 24(1), 91–109. https://doi.org/10.1287/msom.2020.0960
12. Castillo, V. E., Mollenkopf, D. A., Bell, J. E., & Esper, T. L. (2022). *Designing technology for on-demand delivery: The effect of customer tipping on crowdsourced driver behavior and last mile performance*. Journal of Operations Management, 68(5), 424–453. https://doi.org/10.1002/joom.1187
13. Crucitti, P., Latora, V., & Porta, S. (2006). *Centrality measures in spatial networks of urban streets*. Physical Review E, 73(3), 036125. https://doi.org/10.1103/physreve.73.036125
14. Porta, S., Crucitti, P., & Latora, V. (2006). *The network analysis of urban streets: A dual approach*. Physica A, 369(2), 853–866. https://doi.org/10.1016/j.physa.2005.12.063
15. Crucitti, P., Latora, V., & Porta, S. (2006). *Centrality in networks of urban streets*. Chaos, 16(1), 015113. https://doi.org/10.1063/1.2150162
16. Abdulla, B., & Birgisson, B. (2020). *Characterization of Vulnerability of Road Networks to Random and Nonrandom Disruptions Using Network Percolation Approach*. Journal of Computing in Civil Engineering, 35(1). https://doi.org/10.1061/(asce)cp.1943-5487.0000938（页码未收录于 OpenAlex）
17. Solé, R. V., Rosas-Casals, M., Corominas-Murtra, B., & Valverde, S. (2008). *Robustness of the European power grids under intentional attack*. Physical Review E, 77(2), 026102. https://doi.org/10.1103/physreve.77.026102
18. Li, B., Krushinsky, D., Reijers, H. A., & Van Woensel, T. (2014). *The Share-a-Ride Problem: People and parcels sharing taxis*. European Journal of Operational Research, 238(1), 31–40. https://doi.org/10.1016/j.ejor.2014.03.003
19. Zhang, N., Liu, Z., Li, F., Xu, Z., & Chen, Z. (2023). *Stable Matching for Crowdsourcing Last-Mile Delivery*. IEEE Transactions on Intelligent Transportation Systems, 24(8), 8174–8187. https://doi.org/10.1109/tits.2023.3266754
20. Fatehi, S., & Wagner, M. R. (2021). *Crowdsourcing Last-Mile Deliveries*. Manufacturing & Service Operations Management, 24(2), 791–809. https://doi.org/10.1287/msom.2021.0973
21. Boysen, N., Fedtke, S., & Schwerdfeger, S. (2020). *Last-mile delivery concepts: a survey from an operational research perspective*. OR Spectrum, 43(1), 1–58. https://doi.org/10.1007/s00291-020-00607-8
22. Chen, J.-f., Wang, L., Wang, S., Wang, X., & Ren, H. (2021). *An effective matching algorithm with adaptive tie-breaking strategy for online food delivery problem*. Complex & Intelligent Systems, 8(1), 107–128. https://doi.org/10.1007/s40747-021-00340-x
23. Qi, W., Li, L., Liu, S., & Shen, Z.-J. M. (2018). *Shared Mobility for Last-Mile Delivery: Design, Operational Prescriptions, and Environmental Impact*. Manufacturing & Service Operations Management, 20(4), 737–751. https://doi.org/10.1287/msom.2017.0683
24. Gdowska, K., Viana, A., & Pedroso, J. P. (2018). *Stochastic last-mile delivery with crowdshipping*. Transportation Research Procedia, 30, 90–100. https://doi.org/10.1016/j.trpro.2018.09.011
