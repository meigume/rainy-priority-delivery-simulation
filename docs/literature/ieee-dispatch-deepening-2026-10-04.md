# IEEE 派单文献深化：普通插入基准、优先服务外部性与等待

检索日期：2026-10-04 至 2026-10-05（文件名沿用本轮任务日期）。服务于 R33 后续研究设计；本文件没有引入算法、运行仿真或改变 R33 结论。上一轮口径核验保留在 [delivery-baselines-2026-10-04.md](delivery-baselines-2026-10-04.md)。

## 目前可以推进的判断

优先补普通配送的合法插入基准。R33 普通配送把新单取送节点追加到链尾，优先服务可以改变既有任务次序，因此现有差异同时包含“插入能力”与“优先权”。需要先让普通服务也有受约束的插入能力，才能进一步辨认付费优先的增量效果。这是本项目设计上的推断，不是论文已经证明的雨天结论。

本轮六个条目中，OCD 有作者公开上传正文，FoodMatch 有公开稿及官方代码方法锚点；IEEM 优先配送与 ITSC 派单间隔有一手摘要；GNN 和 Prior/Posterior 的发表身份已经补上作者机构核验，方法仍未取得一手全文。证据缺口保留，不把检索到摘要视作复现了算法。

| 条目 | 发表版本与 DOI | 本轮最强证据 | 研究用途与优先级 |
|---|---|---|---|
| OCD: Online Crowdsourced Delivery for On-Demand Food | IEEE Internet of Things Journal 7(8), 6842–6854, 2020；[10.1109/JIOT.2019.2930984](https://doi.org/10.1109/JIOT.2019.2930984) | 作者公开上传的 2019 年稿，正文及算法 | P1：普通最小成本插入、滚动窗口与下游迟到 |
| FoodMatch: Batching and Matching for Food Delivery in Dynamic Road Networks | IEEE ICDE 2021, 2069–2074；[10.1109/ICDE51399.2021.00207](https://doi.org/10.1109/ICDE51399.2021.00207) | 2020 年 arXiv v1；官方 C++ 代码 | P1：新旧订单总成本差分；P2：批量匹配与重派 |
| An Optimization Model for Priority-Based On-Demand Meal Delivery System | IEEE IEEM 2022, 640–644；[10.1109/IEEM55944.2022.9989782](https://doi.org/10.1109/IEEM55944.2022.9989782) | 正式会议摘要、作者说明；未读全文 | P1：研究问题贴合度最高；优先争取全文 |
| Learning to Optimize the Dispatch Time Interval for on-Demand Food Delivery Service | IEEE ITSC 2024；[10.1109/ITSC58415.2024.10919669](https://doi.org/10.1109/ITSC58415.2024.10919669) | SMU 作者机构摘要；库内明确无全文 | P2：把等待时长与路径算法分开比较 |
| Order Dispatching Via GNN-Based Optimization Algorithm for On-Demand Food Delivery | IEEE TITS 25(10), 13147–13162, 2024；[10.1109/TITS.2024.3389090](https://doi.org/10.1109/TITS.2024.3389090) | 第一作者机构与合作者发表目录；未读一手方法 | P3：计算瓶颈出现后再考虑学习式筛选 |
| A Prior and Posterior Order Postponement Framework for the On-Demand Food Delivery Problem | IEEE TITS 26(10), 14879–14895, 2025；[10.1109/TITS.2025.3575482](https://doi.org/10.1109/TITS.2025.3575482) | 第一作者机构发表目录；未读一手方法 | P3：等待规则成熟后再考虑自适应延期 |

P1/P2/P3 是本项目建议排序，不是论文的质量评级。

## 1. OCD：已有正文支撑的普通插入基准

Wei Tu 等。合法正文：[Wei Tu 于 2019-07-23 公开上传稿](https://www.researchgate.net/publication/334623592_OCD_Online_Crowdsourced_Delivery_for_On-Demand_Food)。页首显示作者上传、IEEE 稿件页码 1–13；不是最终 6842–6854 页码版。最终卷期可交叉核对 [IEEE ComSoc 2020 年 8 月目录](https://www.comsoc.org/system/files/2020-08/Publications_Contents_Digest_2020_Aug.pdf)。未找到可核验官方代码。

正文锚点：III-B 假设骑手接受任务、系统不拒单；IV 按滑动窗口 α 收集当前订单和骑手状态；V-A Algorithm 2 按偏好送达时间排序，枚举取餐先于送达的插入位置、检查容量；式 (8)–(9) 纳入下游迟到；V-B 使用 greedy insertion 与 regret insertion。VI-A 的实验权重为 3.33 元/km、0.3 元/迟到分钟，后者不是在岗劳动时间单价。VI-D 显示窗口与距离、迟到存在权衡。

**项目建议**：借鉴受约束插入，重算插入前后全体待送订单成本之差；不直接把式 (8)–(9) 的后路径迟到总和当作边际迟到。普通、优先策略共用出餐等待、容量、取消、行驶进度及承诺时限；保留固定运力。骑手自主拒绝、厨房出餐约束、在途路段冻结在该稿中未得到足够方法核验，不能照搬其全接单假设。先做小规模手算与可枚举最优解核对，再扩展滚动窗口；无需先引入 ALNS/TS。

## 2. FoodMatch：本轮补充官方代码证据

合法公开稿：[arXiv 2008.12905 v1](https://arxiv.org/html/2008.12905)；[官方仓库](https://github.com/idea-iitd/FoodMatch)。公开稿、ICDE 短文与后续 ACM TSAS 版本不能混称同一全文。

本轮读到 [vehicle_assignment.cpp](https://raw.githubusercontent.com/idea-iitd/FoodMatch/master/Swiggy/include/vehicle_assignment.cpp) 的方法锚点：`gen_inserted_sequence_rp` 保持两条输入序列各自先后次序并枚举交错；`foodmatch_BR` 在原路线成本基础上，计算新路线总 XDT 减原路线总 XDT，经过容量与可达性检查再匹配；重派部分将未取餐订单放回订单池，已取餐订单仍留在骑手链上。源码以检索日的 master 为准，本轮未运行或固定其提交版本。

[Swiggy 官方说明](https://github.com/idea-iitd/FoodMatch/tree/master/Swiggy) 明列 GREEDY、HUNGARIAN、FM_BR、FM_BFS、FM_FULL、MDRP 与累积窗口参数；基准源文件存在，但本轮该文件正文读取失败，不声称已逐行验证 GREEDY/HUNGARIAN。Swiggy 数据须向作者申请协议；GrubHub 实现使用不同道路假设。

**项目建议**：先实现普通单受约束插入并计入旧单成本；随后用同一候选生成器比较逐单贪心与窗口批量匹配。重派是独立扩展，需事件日志与已取餐归属限制。保留上一轮的失败惩罚敏感性；官方函数中的 `rejected_orders` 是该轮未匹配集合，不能直接解释为最终失败订单。

## 3. IEEM 2022：与优先配送主线直接相邻

Siddhartha Paul、Goda Doreswamy。DOI 与页码见 [DBLP 记录](https://dblp.dagstuhl.de/rec/conf/ieem/PaulD22.html)；一手来源为 [IEEM 正式会议日程的 IEEM22-F-0406 摘要](https://ieem.meetmatt-svr.net/Timetable/PresenterSchedule?AuthorFname=&CfId=2&DayId=&PMode=All&SId=) 及 [正式程序册第 28 页](https://ieem2022.org/docs/IEEM2022-PROGRAM-BOOKLET.pdf)。作者署名机构为 Swiggy, Bundl Technologies；[第一作者公开说明](https://www.linkedin.com/posts/drsiddharthapaul_swiggy-optimization-activity-7008727971540721665-yWHE) 可交叉核验研究主题。

会议摘要明确：目标是缩短 Order to Delivery 时间，将优先单与标准单同时放入实际订单数据仿真，考察优先订单占比变化对标准订单 Customer Experience 和整体 Cost Per Delivery 的影响。摘要没有给出影响方向和大小。

**尚不能确认**：priority 是否付费、是否仅独占取餐后阶段、是否允许 A→取 B→送 B→再送 A、普通派单基准、信息集、运力控制、拒单/取消/未完成惩罚、CPD 分子与分母、雨天因素。未获取正文或官方代码，IEEE 入口本轮未成功读取。

**项目建议**：最先争取该篇合法全文，逐项比对上述定义；当前即可把“优先占比—普通单损害—成本/完成单”作为预先声明的比较维度。CPD 必须同时报告成本分子和完成/到达分母，避免失败增多使完成单均成本被误读。不能引用此摘要作为专送整体有效或无效的证据。

## 4. ITSC 2024：一手摘要已核验，仍缺算法细节

Jingfeng Yang、Zhiqin Zhang、Hoong Chuin Lau。[SMU 机构记录及摘要](https://ink.library.smu.edu.sg/sis_research/10089/) 支持：以 MDP 表达决策，两阶段多智能体强化学习决定订单进入匹配池的时机，再通过启发式进行路径整合；使用实际数据及仿真实验。库页面标明该文档目前不可用。

等待/释放时点与路径安排是不同决策。具体普通基准、奖励、容量、承诺与取消规则、是否计入等待前的时间、既有订单外部性、训练与评估信息集均未取得正文核验；未发现官方代码。IEEE DOI 入口本轮未成功读取，不把二手摘要补成算法复现。

**项目建议**：固定同一普通插入算法、同一运力和统一承诺，先比较释放窗口 0/短/中等时长；计入下单至释放的等待、退款及最终失败。R33 的“等待专送机会”与该文“等待进入匹配池”不能直接视为同一处理。若固定等待已表现出稳定权衡，再研究学习式时机。

## 5. GNN 2024：升级了发表身份，未升级为全文证据

Jingfang Chen 等。第一作者 [北京工业大学机构主页，代表论著第 2 项](https://sist.bjut.edu.cn/info/1472/5069.htm) 与合作者 [Jie Feng 发表目录](https://vonfeng.github.io/publications/) 确认标题、作者和 IEEE TITS 2024 身份；前者确认 25(10):13147–13162。[DBLP DOI 记录](https://dblp.org/rec/journals/tits/ChenWLYFZD24.html) 交叉核对 DOI。作者发表目录该条只有 DOI 链接，没有正文或代码入口。

IEEE document/10509849 本轮读取失败；[ResearchGate 记录](https://www.researchgate.net/publication/380198919_Order_Dispatching_via_GNN-Based_Optimization_Algorithm_for_On-Demand_Food_Delivery) 明确无全文，其转载摘要仅用作检索线索。未取得一手方法，不将“GNN 筛选＋贪心/regret”细节登记为已验证依据。

**项目建议**：P3 保留。优先获得作者稿，核验训练标签、未来信息泄漏、候选召回、与完整枚举/同候选集贪心的比较、失败订单处理和旧单损害。R33 只有 8 名骑手，尚无证据说明必须先用 GNN 降低候选规模。合法下一步为机构 IEEE 访问或作者公开稿；本轮没有发送索稿消息。

## 6. Prior/Posterior 2025：发表版本确认，等待规则仍待全文

Jingfang Chen、Ling Wang、Hongyan Sang、Chu-Ge Wu、Jingjing Wang。第一作者 [北京工业大学机构主页，代表论著第 1 项](https://sist.bjut.edu.cn/info/1472/5069.htm) 确认最终 26(10):14879–14895；[DBLP 记录](https://dblp.org/rec/journals/tits/ChenWSWW25.html) 交叉核对 DOI。网页转载的早期日期不作为最终卷期日期。

IEEE document/11029981 本轮未成功读取；[ResearchGate 记录](https://www.researchgate.net/publication/392565688_A_Prior_and_Posterior_Order_Postponement_Framework_for_the_On-Demand_Food_Delivery_Problem) 显示无全文。其二手摘要和 [TRID 元数据](https://trid.trb.org/View/2617689) 可用于定位，不能替代正文确认规则、奖励与实验。

**尚不能确认**：先验规则具体阈值、后验动作、等待最长时间、运力、信息集、普通基准、拒单/取消惩罚、既有订单外部性及普通客户是否公平计价。未找到可核验官方代码。

**项目建议**：P3 保留。先获得全文，再决定是否从固定窗口升级到订单级等待。须比较“固定算法＋不同等待”与“固定等待＋不同算法”，并检查等待是否通过筛掉容易失败的订单改善完成样本平均值。不能直接用其摘要解释 R33 的等待取消结果。

## 下一阶段最小研究协议（项目建议）

1. **B0 保留 R33 链尾追加**，用于历史对照；新增 **B1 普通最小增量插入**，对同一批订单枚举合法取送位置，已有任务先后顺序可先冻结。B1 不带付费资格，使用与优先方案一致的道路、出餐、容量、行驶进度与承诺信息。
2. 在 B1 稳定后比较 **B2 统一短窗口＋同一插入器**；再考虑批量匹配或 regret 顺序。等待造成的取消必须留在全体到达订单分母中。不能把 B0→B1 的收益归于付费专送。
3. 每个基准与优先处理共用固定运力和随机世界；另外记录新单自身改善、所有旧单时间变化、增量里程、取餐等待与在岗时间。报告普通单、优先单和全体到达订单三组结果。
4. 失败账本保留最终送达、客户取消、平台终拒、期末未完成，并将候选容量不适配、骑手任务拒绝、暂未匹配与最终状态分开。保留 R33 失败惩罚范围及资源成本/转移支付分账；论文经验单价仅做有标识的敏感性来源，不改写为现实真实成本。
5. 最小验证：空骑手、A 已取餐、A 尚未取餐、B 出餐未就绪、容量不足、当前边已走一部分各一例；手算插入前后总成本，核对守恒及旧单外部性。小实例可枚举所有合法计划核对贪心损失；本文件尚未执行这些验证。

这组协议直接检验“专送收益来自更灵活路径还是付费优先权，以及在雨天是否抵得过旧单损害与成本”。复杂算法是否必要，应由 B1/B2 残余损失与计算耗时决定。

## 检索记录、筛选与访问边界

检索入口：公开网页搜索、IEEE DOI/文档页、作者机构页、作者公开稿和官方 GitHub。搜索词包括：`IEEE on-demand food delivery greedy insertion baseline`、`IEEE order dispatching rolling horizon postponement`、三个目标标题/DOI、`Order Dispatching via GNN-Based github`、`An Optimization Model for Priority-Based On-Demand Meal Delivery System`、`IEEM22-F-0406`、`OCD Online Crowdsourced Delivery for On-Demand Food`、作者名＋标题＋pdf、标题＋`site:edu.cn`。

纳入：直接外卖派单/取送路线，能落到普通比较、等待、旧单损害或成本失败定义。正文/作者代码优先；一手摘要可作为待深化条目。淘汰：电网/计算任务 dispatching、仅需求预测、无餐食取送约束的泛 VRP、仅算法性能宣传、未经核验的 DOI 或作者列表。IEEE 优先，不按刊物身份填数量；非 IEEE 方法补充留在上一轮文件。

本轮 IEEE 静态入口出现拒绝访问/抓取失败；浏览器连接也未成功，不能声称经登录态读到了全文。GNN 与延期论文从二手元数据升级到了作者机构发表核验，方法证据仍缺；ITSC 升级到机构摘要；新增 IEEM 会议摘要、OCD 作者正文和 FoodMatch 源码方法锚点。合法后续入口是机构订阅、馆际获取或作者主动提供的稿件；不绕过付费墙，没有发送作者消息。

范围说明：父代理另行负责 ITSC 2020 Anticipatory Vehicle Routing，本文不重复整理。只新增本文件，未编辑旧文献、研究索引、模型或结果。
