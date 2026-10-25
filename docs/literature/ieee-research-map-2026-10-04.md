# IEEE 检索深化与下一阶段比较设计

日期：2026-10-04。研究问题仍是：雨天允许付费订单中断普通配送、先取送付费订单，再续送普通订单，是否提高全体需求的配送效率？本记录整合第二轮定向检索；不新增仿真结果，不把检索命中等同于机制证据。

## 1. 检索如何加强

第一轮找到 FoodMatch、调度间隔、接受不确定性及天气预测。第二轮沿三个方向由子代理继续核验：普通配送路线基准与优先服务、拒绝/失败/兜底成本、服务等级与价格。主代理补查同日取送的反应式插入比较。优先读取 IEEE 出版记录、作者机构库、合法作者稿和官方代码；取不到正文就保留证据缺口。

本轮主要新增检索式：

- `IEEE "food delivery" "priority"`；`"priority-based" "meal delivery"`。
- `site:ieeexplore.ieee.org "pickup and delivery" "online" "time windows"`。
- `"Anticipatory Vehicle Routing" "Historical Data Clustering" pdf`。
- `"OCD: Online Crowdsourced Delivery" pdf`。
- `"crowdsourced delivery" "differentiated service levels" pricing`。
- `IEEE crowd-sourced delivery acceptance rejection compensation fallback professional fleet`。
- `IEEE travel time weather uncertainty reliability conformal prediction`。

对候选再按完整标题、DOI、作者机构、作者稿及代码检索；细节和未取得全文的原因见各分支记录。查询面向研究缺口，尚不是具有完整数据库覆盖和双人筛选的系统综述。未发现直接证据不能表述为“该问题无人研究”。

## 2. 按研究缺口选文献

| 缺口 | 优先阅读的 IEEE 条目 | 当前证据及迁移边界 | 对本项目的作用 |
|---|---|---|---|
| 普通基准是否过弱 | *Anticipatory Vehicle Routing for Same-Day Pick-up and Delivery using Historical Data Clustering*, ITSC 2020；10.1109/ITSC45102.2020.9294424 | 作者公开正文；鲜花车辆取送，并非外卖 | 顺序最小成本插入、反应式重优化、未来信息参考分开比较 |
| 普通插入怎样计算外部性 | *OCD: Online Crowdsourced Delivery for On-Demand Food*, IoT Journal 2020；10.1109/JIOT.2019.2930984 | 作者公开稿；假定订单不拒绝、骑手接受任务 | 新单插入时计入既有订单的迟到影响，不能只看新单 |
| 优先服务是否损害普通单 | *An Optimization Model for Priority-Based On-Demand Meal Delivery System*, IEEM 2022；10.1109/IEEM55944.2022.9989782 | 出版/会议记录及作者公开说明；正文尚未取得 | 优先与普通体验、每单成本的直接相关候选；尚不能确认在途抢占 |
| 何时派单与如何排路线 | *Learning to Optimize the Dispatch Time Interval…*, ITSC 2024；10.1109/ITSC58415.2024.10919669 | 作者机构摘要；具体取消/奖励待全文 | 用相同路线规则比较立即派单与等待，避免混入算法差异 |
| 拒绝与失败的分母 | *Dynamic Predictive Matching Framework for Crowd-Sourced Delivery Service*, ITSC 2024；10.1109/ITSC58415.2024.10919739 | 机构公开最终稿；专业运力兜底 | 匹配拒绝率、众包承担份额、最终完成率分别报告 |
| 接受和补偿成本 | *Optimization Framework…Acceptance Uncertainties*, TITS 2023；10.1109/TITS.2022.3215512 | 机构摘要及同题学位论文章节索引；全文未完整读取 | 预期报酬与兜底成本分开；不移植未核验接受参数 |
| 定价是否改变服务对象 | *Pricing Decisions…Differentiated Service Levels*, TEM 2024；10.1109/TEM.2024.3450574 | IEEE 官方摘要；正文需授权，等级细节及抢占尚未确认 | 识别固定需求实验与需求/供给响应实验的边界 |
| 雨天预测是否可靠 | *Travel Time and Weather-Aware Traffic Forecasting…*, TITS 2025；10.1109/TITS.2025.3611267 | 作者 arXiv v1 正文；交通流/汽车场景 | 借鉴独立校准、覆盖率及区间宽度，不用其参数代替骑手数据 |

详细核验：[派单与优先服务](ieee-dispatch-deepening-2026-10-04.md)、[失败、接受成本与天气](ieee-failure-weather-deepening-2026-10-04.md)、[服务等级与价格](ieee-service-pricing-2026-10-04.md)。第一轮 [配送基准记录](delivery-baselines-2026-10-04.md) 和 [天气成本记录](weather-costs-2026-10-04.md) 保留，重复 DOI 不计为新论文。

## 3. 主代理补核：普通插入基准

van Lochem、Kronmueller、van ’t Hof、Alonso-Mora，IEEE ITSC 2020，DOI [10.1109/ITSC45102.2020.9294424](https://doi.org/10.1109/ITSC45102.2020.9294424)。[作者公开全文](https://autonomousrobots.nl/assets/files/publications/20-vanLochem-ITSC.pdf)，[作者机构出版记录](https://research.tudelft.nl/en/publications/anticipatory-vehicle-routing-for-same-day-pick-up-and-delivery-us/)。下文按六页作者稿内部页序定位，不冒称 IEEE 印刷页码。

正文 §II-A 第2页式(1)最小化车辆总旅行成本，含取餐/送达先后、容量、时间窗等约束。§IV-A 第4–5页让不同策略使用同一求解器的部分组件，分别比较：

1. **反应式最小成本插入 CI**：初始化后，新订单到达时顺序插入，没有后续重优化。
2. **反应式重优化 RR**：同样插入，再改进尚未完成的路线部分。
3. **完全未来信息 FI**：从开始就知道未来请求，作为不同信息条件的参考。
4. **预期式策略**：使用历史需求预测；§I-A 第1页特别区分历史预测数据与未接触的测试数据。

论文把 CI/FI 称作上/下界参考，但此处采用启发式，并非已经证明的最优性界。该场景是荷兰、比利时鲜花取送，不能把车辆规模、容量和时间窗当外卖设定。我们借鉴的是比较结构，未复制算法或数值效果。

## 4. 对 R33 的判断：哪些已经落实，哪些仍欠缺

R33 已实现固定订单与运力、零雨强对照、跨策略共同承诺、完整到达分母、取消/未完成分开、退款分成、资源与平台局部余额的配对差分。见 [R33 结果与核算](../r33-results.md)。这些实现并不因为文献支持相近评价原则就变成真实平台验证。

仍欠缺的是：普通订单主要在链尾追加，尚未与普通最小边际成本插入公平比较；报价拒绝、插单失败和最终失败必须继续在事件/订单两层区分；固定需求和 WTP 的结果不能回答价格导致的参与选择；雨天只改变旅行冲击，没有识别需求增加、骑手减少或安全风险。平台局部余额也不包含完整工资、基础订单收入、食品损失等全部账目。

## 5. 下一阶段最小可检验设计（建议，尚未实施）

**先做 R34 普通插入比较，再决定复杂算法。** 普通链尾追加与普通最小边际成本插入均不享有付费优先权，后者允许新普通单在可行位置进入尚未完成的路线。必须保持已取餐订单、取送先后、备餐及共同承诺约束；不可通过重置承诺或丢弃订单制造可行性。

在每一种普通路线规则下，分别开/关付费优先机制，形成 `路线规则 × 付费优先` 的四组比较。各组使用同一到达流、路网、天气实现、骑手资源和可见信息。仅开关优先机制时不同时增加预测、等待、增援或需求弹性。容量若新增，应作为共同约束另行声明并重跑全部比较组，不能只限制普通基准。

普通插入的目标先固定为可审计的增量总耗时或额外配送耗时，计入新单和全部受影响旧单，不能只优化 C。旅行成本目标可另作敏感性；不与优先规则同时切换目标。保存候选可行性、被影响旧单集合、成本差和最终决策，检查插入后旧单代价是否全部入账。

验证先采用手算路线与微型枚举检查可行性和成本，再用 R33 的配对世界观察均值、尾部、全需求失败、B 承诺、净里程/时间、局部余额及运行时间。微型枚举仅使用当时已知订单检验局部插入，不利用未来信息替线上策略派单。之后使用未参与规则选择的独立种子；R33 的三个种子仍作为开发/历史比较，不冒称外部有效性。

如果付费插单的好处在普通插入基准下明显减弱，说明普通路线改进可能解释部分原有收益；若仍有收益，也只支持声明条件下的增量效果。进一步比较雨强下的优先效果与零雨强效果，才能讨论雨天是否放大这种价值。复杂匹配、GNN、强化学习或预测，只在简单基准暴露明确瓶颈后再评估。

成本/失败的下一步先补分母对照和参数敏感性；需要专业兜底或价格引起需求变化时，另建机制实验。当前没有足够证据直接校准真实平台价格、工资、取消赔偿或事故成本。

本轮核验的材料尚未直接建立“雨天付费在途抢占提高整体效率”的证据。最相关的优先餐单论文仍需全文，其他论文提供比较和测量方法。上述设计是本项目据此提出的检验方案，尚不是文献结论或新版本结果。
