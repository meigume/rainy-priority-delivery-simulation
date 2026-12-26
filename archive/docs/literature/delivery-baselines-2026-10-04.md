# 配送比较基准与失败订单：定向文献核验（2026-10-04）

本次围绕“雨天付费优先插入能否提高效率”检索，先补评价与比较基准，再决定是否实现复杂算法。以下“借鉴建议”是项目建议，不是论文已经检验了雨天专送。六项主记录中包含四项 IEEE 论文/概述及两项非 IEEE 补充；另列两项待核验候选。没有运行仿真，没有安装外部代码。

证据层级：**正文**表示已读取合法公开正文的指定位置；**摘要**表示仅核验出版社或作者机构摘要；**元数据**不能支持具体算法或指标推断。未找到代码不等于不存在代码。

## 1. FoodMatch：首先借鉴目标与边际成本

- Joshi, M.; Singh, A.; Ranu, S.; Bagchi, A.; Karia, P.; Kala, P. *Batching and Matching for Food Delivery in Dynamic Road Networks*. IEEE ICDE 2021. DOI：[10.1109/ICDE51399.2021.00207](https://doi.org/10.1109/ICDE51399.2021.00207)。[IEEE 入口](https://ieeexplore.ieee.org/document/9458617/)。
- **版本边界**：[作者出版列表](https://www.cse.iitd.ac.in/~sayan/publications.html)将 ICDE 版标为短文，并另列 2022 ACM TSAS 期刊版 *FoodMatch: Batching and Matching for Food Delivery in Dynamic Road Networks*，DOI 10.1145/3494530。[arXiv 记录](https://arxiv.org/abs/2008.12905)只有 2020-08-29 的 v1；本次公式依据该[公开稿正文](https://arxiv.org/html/2008.12905)，未确认与 ICDE 最终版逐项一致。不能把公开长文的章节、全部实验直接称为 IEEE 短文内容。
- **正文锚点**：§II Definitions 5–7、Problem 1；§III Definitions 9、式(3)(4)；§V-B 的约束与指标段落。
- 口径：`XDT = EDT − SDT`，`SDT = 出餐准备时间 + 餐厅到顾客的最短行程时间`；目标为服务订单 XDT 总和加拒单惩罚。插入边际成本比较“骑手已有订单集合加新单”与原集合的 XDT 总成本，因而包含已有单受到的影响。
- 实验将未分配 30 分钟的订单拒绝，拒单惩罚 Ω 为 7200 秒；这些是论文设置，不能当我们的真实损失或货币成本。
- **易误读指标**：论文 O/Km 定义为 `Σ(k×D_k)/ΣD_k`，其中 D_k 为携带 k 单时的行驶里程。它是按里程加权的在车订单载荷，量纲为订单数；不能等同于“完成订单数/总公里”。
- **最小借鉴**：增加逐订单 XDT、拒单独立计数及惩罚敏感性；候选插入必须纳入所有既有单的延误。保留当前普通派单作为基准，再加同等信息与运力的最小边际成本贪心基准。
- [官方代码](https://github.com/idea-iitd/FoodMatch)：C++ 算法与 Python 评价脚本；Swiggy 数据需协议申请，不能把开源代码等同于可直接获得全部原数据。

## 2. Stable Matching：核对骑手自主接受的含义

- Zhang, N.; Liu, Z.; Li, F.; Xu, Z.; Chen, Z. *Stable Matching for Crowdsourcing Last-Mile Delivery*. IEEE TITS 24(8), 8174–8187, 2023. DOI：[10.1109/TITS.2023.3266754](https://doi.org/10.1109/TITS.2023.3266754)。
- **摘要证据**：[PolyU 作者机构页面](https://research.polyu.edu.hk/en/publications/stable-matching-for-crowdsourcing-last-mile-delivery/)核验。司机已有预定行程，可绕路从仓库取送订单，按利润形成订单组偏好；订单按司机到仓时间形成偏好，研究稳定匹配。
- **适用条件**：它是仓库末端配送，不能直接当作外卖骑手途中插入新商家的同一模型；稳定性也不等于顾客福利、公平或雨天效率。
- **最小借鉴**：分别保存平台候选可行性、骑手收益、骑手接受/拒绝、订单最终完成状态。骑手拒一次任务仍可重新分配，不能直接计为订单失败。
- 全文可经 DOI 的 IEEE 合法授权入口获取；本次未取得正文，成本公式、算法细节和公开代码均未确认。

## 3. Dispatch Time Interval：区分“何时派”与“派给谁”

- Yang, J.; Zhang, Z.; Lau, H. C. *Learning to Optimize the Dispatch Time Interval for on-Demand Food Delivery Service*. IEEE ITSC 2024, 1182–1189. DOI：[10.1109/ITSC58415.2024.10919669](https://doi.org/10.1109/ITSC58415.2024.10919669)。
- **摘要证据**：[SMU 作者机构记录](https://ink.library.smu.edu.sg/sis_research/10089/)核验题名、作者、会议与摘要；DOI 导向 IEEE document 10919669。摘要描述先决定订单进入匹配池的时间，再用启发式将订单加入骑手路线。
- **最小借鉴**：即派、固定等待、事件触发等待的比较应使用同样的骑手选择及路线规则；分别记录派前等待与派后行程，否则无法判断收益来自等待还是算法。
- **限制**：机构库明确暂无正文；奖励函数、取消处理、具体基准实现和代码尚未核验。当前仅借鉴实验分解思路，不据摘要实现强化学习。

## 4. IEEE Potentials：拒绝任务与拒绝订单不是同一状态

- Michalopoulou, M.; Kolios, P.; Panayiotou, T.; Ellinas, G. *Meal delivery services: Current practices, challenges, and future directions*. IEEE Potentials, January/February 2024. DOI：[10.1109/MPOT.2023.3327798](https://doi.org/10.1109/MPOT.2023.3327798)。
- **正文证据**：[IEEE 整期正文](https://read.nxtbook.com/ieee/potentials/potentials_jan_feb_2024/meal_delivery_services.html)，Detailed description 的步骤 5–6 与 Elements of stochasticity；[杂志官方入口](https://potentialsmagazine.ieee.org/2024/02/06/meal-delivery-services-current-practices-challenges-and-future-directions/)同时提供开放 PDF 入口。
- 原文明确任务被骑手拒绝后，平台返回司机选择环节；同时说明出餐时间误差会影响拼单与连续任务。
- **最小借鉴**：状态表分开任务拒绝次数、平台订单拒绝、顾客取消、已接单未完成和仍在等待；失败率分母固定为进入比较的全部订单。将出餐等待与骑手空闲拆开。
- **限制**：这是问题概述，不提供雨天专送因果证据或可直接移植的优化算法；不将文中的一般行业叙述视作本项目所在平台的实测事实。

## 5. WORK4FOOD（非 IEEE）：工作时长与上线时长分开

- Nair, A.; Yadav, R.; Gupta, A.; Chakraborty, A.; Ranu, S.; Bagchi, A. *Gigs with Guarantees: Achieving Fair Wage for Food Delivery Workers*. IJCAI 2022, 5122–5128. DOI：[10.24963/ijcai.2022/711](https://doi.org/10.24963/ijcai.2022/711)。[会议页](https://www.ijcai.org/proceedings/2022/711)、[官方全文](https://www.ijcai.org/proceedings/2022/0711.pdf)。
- **正文锚点**：p.5124 Definitions 2–5、式(1)(2)(4)；p.5126 §4.1。
- 工作时间 W 包括接单后的行驶和等待，上线时间 A 是整段登录时间；平台支出为工作支付 `ΣpW` 与不足保障的补足 `Σp·max(0,G−W)`。式(4)把新订单 XDT 与既有在车单的 ΔXDT 相加。
- **最小借鉴**：将骑手行驶、已接单等待、空闲上线分别核算；平台成本和骑手收入双向入账；插入外部性按受影响既有订单逐单计算。
- **限制**：本文支出公式依赖按工作小时支付与收入保障制度，不是我们的完整利润公式；文中 “reject” 变体主要指不允许预测工作不足的骑手上线，不能当作拒单率。
- [官方代码](https://github.com/idea-iitd/Work4Food)由正文 §4 指向；本次未运行或核验其可复现性。

## 6. Offline MDRP（非 IEEE）：先知上界与在线基准分开

- Yildiz, B.; Savelsbergh, M. *Provably High-Quality Solutions for the Meal Delivery Routing Problem*. Transportation Science 53(5), 1372–1388, 2019. DOI：[10.1287/trsc.2018.0887](https://doi.org/10.1287/trsc.2018.0887)。[出版社摘要](https://pubsonline.informs.org/doi/abs/10.1287/trsc.2018.0887)、[作者公开稿](https://optimization-online.org/wp-content/uploads/2018/05/6624.pdf)。
- **摘要及公开稿引言证据**：研究假定所有订单到达信息已知，用于配送路线、拼单、排班与需求管理。公开稿日期为 2018-05-16，期刊发表于 2019，不能把两者年份混用。
- **最小借鉴**：如后续加入离线精确解，仅在微型实例中作为先知参考，并明确其信息优势；不得将其与只能见到已到达订单的线上策略称为同等条件比较。
- 正式算法复现需要另行阅读模型并核对求解器；本次未确认公开实现。当前阶段不引入列生成或复杂求解器。

## 继续检索队列：不作为已核验方法依据

| 候选 | 已核验范围 | 下一步最小核验 |
|---|---|---|
| Chen et al., *Order Dispatching Via GNN-Based Optimization Algorithm for On-Demand Food Delivery*, IEEE TITS 25(10), 13147–13162, 2024；DOI 10.1109/TITS.2024.3389090 | [作者清华页面](https://www.au.tsinghua.edu.cn/info/1077/3265.htm)核验题名、作者、出版信息；IEEE document 10509849 的正文读取受限。 | 通过[合法 DOI 入口](https://doi.org/10.1109/TITS.2024.3389090)取得正文，先核对贪心/后悔值基准、拒单和算法运算预算，再决定是否需要 GNN。 |
| Chen et al., *A Prior and Posterior Order Postponement Framework for the On-Demand Food Delivery Problem*, IEEE TITS, 2025；DOI 10.1109/TITS.2025.3575482 | 从数据库发现题名及 DOI，当前[IEEE 页面](https://ieeexplore.ieee.org/document/11029981)受限；尚未从作者/出版社正文核验方法。 | 经[合法 DOI 入口](https://doi.org/10.1109/TITS.2025.3575482)核对先后延期规则、奖励与取消处理；在取得原文前保留为候选。 |

## 当前项目可以先落实的验证

以下是上述材料启发的项目设计，尚未形成新仿真结论：

1. **同条件策略比较**：当前普通派单、普通最小边际成本插入、付费优先插入使用相同订单、路网、出餐时点、骑手资源和信息集；天气与新增运力机制分开比较。更强普通基准只改变允许的调度策略，不改变需求分母。
2. **订单完整核对**：记录 `总进入订单 = 已完成 + 顾客取消 + 平台拒绝 + 期末未完成`，各终态互斥；每次骑手拒绝为事件字段，不是订单终态。付费申请、付费优先插入成功、普通方式完成亦分别保存。
3. **评价与罚分分开**：报告全部订单完成率、固定时间窗服务概率、取消前等待、未完成状态；完成者耗时均值仅作条件指标。需要单一罚分时，明确分钟量纲并扫描 Ω；不以特定罚分系数制造优势。
4. **成本与载荷分开**：完成数/骑手上线小时、完成数/全体骑手行驶公里可作为生产率；FoodMatch 的里程加权在车载荷另命名。收费和工资属于不同主体的现金流；系统资源耗费另列，不能重复相加为社会成本。
5. **先做可手算实例**：一个骑手携带普通单，再到达付费单，核对付费单提速、各既有单增量延误、净新增公里及时间、等待、接受失败与最终终态。之后才扩展多世界统计。

没有从本轮文献发现直接识别“下雨使专送更有效”的实证证据。借鉴的是评价与比较设计，不能借论文已有结论替代本项目检验。
