# 项目从哪些研究中得到启发

如果想先了解为什么要同时比较普通拼单、优先插单与一对一专送，请读[从优先排队到共享配送](literature.md)。下表按问题列出论文、作者公开稿或出版信息。项目使用合成参数，未将文献中的结论或数据直接移植到模拟城市。

| 研究问题 | 相关工作 | 在本项目中的用途 |
|---|---|---|
| 谁愿意为优先权付费 | [Frazelle & Katok (2024), Paid Priority in Service Systems](https://doi.org/10.1287/msom.2021.0387) · [He et al. (2021), On-demand service delivery under asymmetric information](https://doi.org/10.1016/j.ijpe.2021.108146) | 区分时间价值、申请行为与收费。本实验没有估计均衡购买行为。 |
| 如何区分不同等级的等待服务 | [De Munck et al. (2023)](https://doi.org/10.1016/j.ijpe.2023.109053) · [Xu & Xu (2026)](https://doi.org/10.1609/aaai.v40i43.40969) | 比较准入、等待目标与服务兑现。 |
| 优先订单和普通订单怎样共同配送 | [Paul & Doreswamy (2022), An Optimization Model for Priority-Based On-Demand Meal Delivery System](https://doi.org/10.1109/IEEM55944.2022.9989782) | [会议摘要（检索 IEEM22-F-0406）](https://ieem.meetmatt-svr.net/Timetable/PresenterSchedule?AuthorFname=&CfId=2&DayId=&PMode=All&SId=)提及普通订单体验与单均成本。摘要不足以确认是否采用一对一专送。 |
| 何时拼单，何时直送 | [Keskin, Scott & Swinney (2024), Order Stacking in On-Demand Delivery Platforms，公开工作稿第 6 节](https://www.robertswinney.com/papers/OrderStacking.pdf#page=24) | 比较不同运力组织方式，单独衡量申请者与其他顾客的时间变化。 |
| 高峰期限制服务会影响谁 | [Bang (2026), Algorithmic Governance of Peak-Hour Delivery Restrictions and Welfare in Dominant Platform Markets](https://doi.org/10.17287/kmr.2026.55.3.1245) | 论文讨论配送半径。R39 改变一对一专送的销售条件，不模拟商家的市场范围。 |
| 普通派单应有怎样的路线能力 | [Reyes et al., The Meal Delivery Routing Problem](https://optimization-online.org/wp-content/uploads/2018/04/6571.pdf) · [FoodMatch](https://arxiv.org/abs/2008.12905) | 用灵活插入作为普通服务对照，将路线能力与优先要求分开。 |
| 商家什么时候出餐 | [Ulmer et al. (2021), The Restaurant Meal Delivery Problem](https://doi.org/10.1287/trsc.2020.1000) | 区分已知备餐、未知备餐和长尾情景。 |
| 后来的请求会怎样改变先前的承诺 | [Fielbaum & Alonso-Mora (2020)](https://doi.org/10.1016/j.trc.2020.102831) · [Alves Beirigo et al. (2022)](https://doi.org/10.1016/j.trc.2021.103520) | 追踪旧订单的预计到达时间，比较不同保护规则。 |
| 取消订单怎样改变比较 | [Yamamoto, Sakaji & Noda (2026), Evaluating Priority Dispatch for Premium Membership in On-demand Taxi-sharing，预印本第 6.3 节](https://arxiv.org/html/2610.37011v1#S6.SS3) | 在拼车研究中，取消可以改变剩余样本的表现。外卖实验也要同时报告完成情况。 |
| 提前与迟到的价值是否相同 | [Mao et al. (2025)](https://doi.org/10.1002/joom.1354) | 平均配送时间不足以衡量复购或福利。 |
| 天气还会改变什么 | [Yao et al. (2023)](https://doi.org/10.1007/s00704-023-04542-w) | 天气与订单需求有关，模型将速度、需求和供给单独控制。 |

[原项目的文献记录](../archive/docs/paper/literature-positioning.md)保留了早期检索范围和证据限制。
