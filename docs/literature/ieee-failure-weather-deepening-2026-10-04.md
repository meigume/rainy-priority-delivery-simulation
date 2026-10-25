# IEEE 文献深化：失败分母、接受成本与天气可靠性

日期：2026-10-04。独立文献子任务；仅新增本记录，不修改 R33 或既有文献记录，不运行仿真。采用 `web-access` 原始来源优先流程。本轮定向核验 5 个 IEEE 条目，其中 2 个有可读公开正文。其余保留为摘要级或原始机构 PDF 索引片段级，不能冒称阅读全文。

## 检索与筛选

主要检索词：

- `"Optimization Framework for Crowd-Sourced Delivery Services" pdf Hou`
- `"Toward Dynamic Pricing for City-Wide Crowdsourced Instant Delivery Services" author manuscript`
- `"Dynamic Predictive Matching Framework for Crowd-Sourced Delivery Service"`
- `IEEE crowd-sourced delivery acceptance rejection compensation fallback professional fleet`
- `IEEE travel time weather uncertainty reliability conformal prediction`
- 对 Hou 机构公开 PDF 补充 `Compensation Optimization / rejection rate / Original delivery cost` 及第三章标题检索。

纳入标准：IEEE 期刊或会议、明确处理接受/拒绝/等待/兜底成本或旅行时间天气不确定性；定位 DOI 和原始出版/作者机构来源。只有泛称“效率提高”、只研究用户满意度或硬件、无相关指标定义者不进入本表。跨行业论文明确标识迁移边界。IEEE 最终版不可得时使用合法公开作者稿；不采用来源未确认的 Scribd/Studocu 上传稿，也不绕过付费访问。

## F01：接受不确定性与专业运力兜底（优先深化）

**Shixuan Hou, Jie Gao, Chun Wang. Optimization Framework for Crowd-Sourced Delivery Services With the Consideration of Shippers’ Acceptance Uncertainties.** IEEE Transactions on Intelligent Transportation Systems 24(1), 684–693, 2023。DOI：`10.1109/TITS.2022.3215512`。

原始来源：[作者机构摘要及书目](https://research.tudelft.nl/en/publications/optimization-framework-for-crowd-sourced-delivery-services-with-t/)、[IEEE 出版入口](https://ieeexplore.ieee.org/document/9945652/)。公开同题章节入口：[作者 2024 博士论文机构记录](https://spectrum.library.concordia.ca/id/eprint/993517/)、[机构公开 PDF](https://spectrum.library.concordia.ca/id/eprint/993517/1/Hou_PhD_S2024.pdf)。论文为 Concordia 2024 学位论文，不能宣称与 IEEE 最终版等同。

证据升级到**摘要 + 机构 PDF 索引片段**，尚不是完整正文级。目录片段已确认第三章同题、印刷页 28–53；3.4.2 Compensation Optimization 在 p.41，3.4.3 Logit DCM 在 p.42，3.5.3 成本降低率在 p.48，3.5.4 拒绝率在 p.49。符号片段区分绕路距离、报酬、原专业配送成本和接受概率。正文直接打开返回 502；本地内存读取另遇证书/认证失败，未关闭证书校验，因此不转录未核验的第三章方程。

已确认：第一阶段匹配考虑绕路和未分配订单；第二阶段按接受不确定性优化报酬，目标是零售商预期配送成本；拒绝可能触发重派和更贵的专业运力。这里的“拒绝”是配送者拒绝报价，不能直接作为取消概率。

**对 R33 的最小建议（本项目提出）**：用现有逐订单、逐尝试记录检查“插入被拒后普通配送送达”和“等待取消”是否分开，给出报价级拒绝率、申请级插入率、全到达完成率三组分母。保持未建模的专业车队兜底成本为缺项，不能根据本论文凭空填数。下一步先核验 p.41–49 的全文，而不是移植接受概率参数。

## F02：动态预测匹配与成本分母（新增正文级锚点）

**Shixuan Hou, Jie Gao, Yili Tang, Bissan Ghaddar. Dynamic Predictive Matching Framework for Crowd-Sourced Delivery Service.** IEEE ITSC 2024，pp.1174–1181。DOI：`10.1109/ITSC58415.2024.10919739`。会议为 2024-09-24 至 27；TU Delft 书目年份为 2025，记录时保留二者差别。

来源：[作者机构书目](https://research.tudelft.nl/en/publications/dynamic-predictive-matching-framework-for-crowd-sourced-delivery-/)、[公开最终出版稿 PDF](https://repository.tudelft.nl/file/File_66fde3fa-a45d-4ea4-adac-baa9c140ecf1)。PDF 共 10 页，前 2 页为机构封面/公开说明，正文第 1 页对应 PDF 第 3 页。以下使用印刷页码。

**正文级**：§II-A p.1175 说明专业车队保证未由到店顾客承担的订单送达。§III-B pp.1177–1178，式 (16) 以 `接受概率 × 报酬 + 拒绝概率 × 专业配送成本` 为匹配后的预期成本，式 (17) 规定专业成本为固定费加里程费。§IV pp.1179–1180，式 (22) 相对全部专业配送基准计算费用降低率，式 (23) 为拒绝数/匹配数，式 (24) 为众包接受数/全日订单数。

关键边界：成功匹配率在其场景是众包承担份额，不能当本项目全体完成率。论文有兜底保障，R33 等待可取消，两者不能照搬数值。报酬和绕路影响接受的 Logit 式 (21) 可作结构候选，调查/场景参数不能校准雨天职业骑手。

复核发现：补偿约束式 (18) 是总额约束，式 (19) 是个体约束，但随后的 Group/Single 文字解释有互换疑点；不依据标签直接实现。拒绝/未匹配集合在总成本式中的覆盖也应做守恒核验，不因为称为“total”就认定覆盖所有成本。

**R33 最小建议（本项目提出）**：在失败数、现金流不变的前提下仅更换拒绝事件分母，检查报告是否清楚；若以后新增专业兜底，先加“拒绝但兜底完成”独立终态路径和 `众包支付 + 兜底成本` 的账簿守恒测试。现在的退款、分成、食品损失仍不能从这篇论文确认。

## F03：区域供给与定价（合法正文未找到）

**Sen Bai et al. Toward Dynamic Pricing for City-Wide Crowdsourced Instant Delivery Services.** IEEE Transactions on Mobile Computing 23(1), 909–924, 2024；在线发表 2022-12-15。DOI：`10.1109/TMC.2022.3228259`。

来源：[IEEE 原始摘要/元数据](https://ieeexplore.ieee.org/abstract/document/9987690)、[第一作者机构主页](https://gr.cust.edu.cn/publish/baisen/)。作者主页确认条目，但本轮未发现合法作者稿下载。保留**摘要级**；不借未确认的第三方上传稿升级证据等级。

已确认研究区域运力不均、合作博弈成本分配和动态定价，评价费用与完成率。具体骑手单位时间收益、成本分摊和完成率分母仍需全文；不能以摘要中费用下降推定平台利润增加。

**R33 最小建议（本项目提出）**：费用与分成敏感性先冻结订单和骑手资源，报告顾客付费、骑手收入、平台局部余额分别怎样变。价格影响 WTP/供给的实验另列。不得将 R33 局部余额升级命名为全文支持的完整利润；未知基础收入、基本报酬、容量成本继续显式留空。

## F04：预定行程与利润偏好（摘要级复核）

**Nian Zhang, Zhixue Liu, Feng Li, Zhou Xu, Zhihao Chen. Stable Matching for Crowdsourcing Last-Mile Delivery.** IEEE Transactions on Intelligent Transportation Systems 24(8), 8174–8187, 2023。DOI：`10.1109/TITS.2023.3266754`。

来源：[作者 PolyU 机构记录](https://research.polyu.edu.hk/en/publications/stable-matching-for-crowdsourcing-last-mile-delivery/)。**摘要级**；未获得全文，页码为出版范围，不是已经精读的方程定位。

已确认：司机有预定行程，愿意绕路换报酬；按订单组利润形成偏好，订单按司机到仓时间形成偏好，并考虑时间窗和路径。摘要中的随机扩展是释放时间。利润函数是否包括机会成本、罚款和完整工资尚未确认。稳定匹配不是总体福利或完成率的充分条件。

**R33 最小建议（本项目提出）**：对单个在途状态，保存原路线与插入路线的净距离/时间差、毛合同补贴和增量报酬，核验骑手接受条件用的是哪一口径。把机会成本单价做预先声明敏感性，不能拿本文未核验系数作“文献校准”。不必立刻实现稳定匹配。

## F05：天气、旅行波动与区间可靠性（正文级方法锚点）

**Mayur Patil, Qadeer Ahmed, Shawn Midlam-Mohler. Travel Time and Weather-Aware Traffic Forecasting in a Conformal Graph Neural Network Framework.** IEEE Transactions on Intelligent Transportation Systems 26(12), 21734–21744, 2025。DOI：`10.1109/TITS.2025.3611267`。

来源：[IEEE 出版入口](https://ieeexplore.ieee.org/document/11176836)、[作者 arXiv v1 公开正文](https://arxiv.org/html/2509.12043v1)。本轮**正文级**来自 2025-09-15 v1，未逐项核验与 IEEE 最终版一致；HTML 使用章节/式号定位，不虚填最终页码。

§III-B 式 (3)–(6) 区分旅行均值与 CV，并参数化对数正态波动；§III-C 纳入天气；§III-D 式 (24)–(26) 用残差分位数构造区间；§IV-A 式 (29)–(30) 定义区间实际覆盖比例 PICP 与平均区间宽度 MPIW。论文的预测指标主体为交通流，SUMO/汽车旅行验证不是外卖骑手订单识别。

**R33 最小建议（本项目提出）**：先在现有简单预测下分别报告天气/峰谷组的 ETA 误差、尾部误差与预测风险校准；若加预测区间，使用独立校准种子与测试种子，同时报告覆盖率和宽度。订单终态失败应继续独立报告，不能只在成功配送者上声称整体可靠性改善。分布发生政策选择或时间漂移时不能自动宣称严格条件覆盖。

## 给 R33 的执行顺序

下面是研究建议，未执行新模拟，也不改写已有结果。

1. **先查分母和事件覆盖**：逐单对照全到达、C申请、尝试、插入、拒绝、回退送达、取消；一单多次尝试时明确事件计数与去重订单计数。
2. **再查完整账与代理账边界**：净留存费用、退费、分成、补贴、基准赔付差分均以事件对账；不将机会成本代理与合同转移重复计入资源成本。专业兜底、食品损失和基础工资尚未建模，继续保留局部名称。
3. **等待机制做单独压力检验**：立即回退普通配送与等待取消的服务范围不同。比较成本时同时报告因取消减少的实际投入，不能以低投入直接判为更高效率。
4. **预测先校准再复杂化**：先用独立测试世界验证现有风险门槛在各雨强的违约概率；只有简单预测误差构成主要瓶颈，才评估更复杂预测器。文献中的 GNN 不构成必须引入的理由。

目前 5 个条目都没有直接证明“雨天付费订单先送、普通订单后送”的总体因果效率效果。F02/F05 可立即为方法核验提供正文锚点；F01 第三章与 F03 全文仍需继续合法核验。不得把公开学位论文的其他章节结果串接到 IEEE 同题文章上。
