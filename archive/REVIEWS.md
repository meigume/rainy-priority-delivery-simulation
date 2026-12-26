# Reviews（复现与对抗审查记录）

复现审查先查溯源与可复现性，再查推理、边界条件与遗漏的替代解释；
对抗审查主动寻找使主张失效的反例。被审查声明见 `PUBLICATIONS.md`。

## Review of P-20260909-v1

**Verdict:** revise（对应编辑裁决 `REVISE-UNDETERMINED`）

### Verification log
- 复现（3 seed：20260909/10/11）：PASS。订单 ID 与随机指纹成对一致、
  C 逐单准入、B 实际到达风险、C 实际到达差、有限值与概率边界全部重算一致。
- 对抗（seed 20260909，216 格点）：27 个候选点；high_peak 36 点全失败。

### Decisive issues
- 模型无空间位置、在途 A、C 商家取餐与逐路线旅行时间；
- 无骑手/平台/收入口径；无完整 claim ledger 与版本清单。

### Required correction
- 空间化最小决策单元（V2 实现）；补 claim ledger 与版本元组。

## Review of P-20260911-v2

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句）

### Verification log
- 复现（3 seed × 6 情景）：PASS。逐候选预测指标、平台选择 argmin、
  拒绝原因、由坐标与路段乘数重算的实际到达、CRN（未受影响 B 不重排）、
  B 实际风险、C 实际节省与边界全部一致；参数清单与模块常量一致。
- 对抗（54 格点）：48 可行；6 失败全为 `alpha=1%` 大雨情景；
  3 seed 复核失败区间稳健（1.8%–4.5%）。

### Decisive issues
- 每格点单 seed，无置信上界；
- 预测用期望时间（0/1 风险），对 B 风险乐观；
- A 的压力只“可见”未建模；收入、补偿、制度未模拟；
- 合成几何与参数无真实平台标定。

### Required correction
- V3 多次抽样预测；R4 系统层（整体效率）；R6 A 负担建模；
  R7 收入与制度比较。alpha=1% 需 V4 风险上界验证。

## Review of P-20260911-r0

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句，
`docs/r0-editorial-decision.md`）

### Verification log
- 复现（3 seed × 6 情景）：PASS。逐单元 ETA、绕行到达、C 基准
  （服务器确定性 argmin）、C 处理到达、提速、承诺余量、B 风险、可行性、
  拒绝原因全部由坐标与期望乘数解析重算一致；确定性结构（可行 ⇒ 提速
  达标，未兑现率 0）被验证；里程字段与坐标一致；参数清单与模块常量一致。
- 对抗（72 格点：6 情景 × slack{5,10,15,20} × delta{0.5,1,2}）：
  每格点均含可行单元（72/72），同时保留 b_risk/c_saving/both 三类拒绝；
  B 破线率随 slack 单调降（5→20 分钟：75%→0），C 侧仅由 delta 变化。

### Decisive issues
- 确定性世界无随机扰动：任何“概率”读数都是越界，只能读几何边界；
- 单候选 A：平台选择的影响未检验（R2）；
- slack 是 [S] 合成承诺厚度，非平台真实 SLA；
- 基线承诺余量很薄（高雨峰期中位数 0.77 分），R1 随机扰动将叠加其上。

### Required correction
- 无需修正（域内结论成立）。R1 将恢复随机路段乘数并追问可分离性
  是否被随机性打破。

## Review of P-20260911-r1

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句，
`docs/r1-editorial-decision.md`）

### Verification log
- 复现（3 seed × 6 情景）：PASS。逐单元预测/准入/实际到达/B 风险/未兑现
  全部解析重算一致；参数清单与模块常量一致。
- 交叉验证（与 V2 n_candidates=1）：同 seed/情景逐单元 ETA、到达、
  风险、准入、拒绝原因一致。交叉验证过程发现并修正三处未准入单元
  语义差异（B 处理风险、C 处理到达、双败拒绝原因口径），最终数值一致。
- 对抗（216 格点：6 情景 × alpha{1%,5%,10%} × delta{0.5,1,2} ×
  slack{5,10,15,20}）：171 可行、45 失败，失败格点全部保留；
  slack 厚度表单调；失败格点的 delta 整列（可分离性）；未兑现例保留。

### Decisive issues
- 每格点单 seed，alpha=1% 达标需 V4 上界验证；
- slack 是 [S] 合成承诺厚度，厚度表不是平台 SLA 建议；
- 预测用期望时间（0/1 风险），贴线单元未兑现提示 V3 需要多次抽样；
- 无平台选择（R2）、无系统（R4）、无 A 负担（R6）。

### Required correction
- 无需修正。R2 将加入平台选择，检验可分离性是否被选择打破。

## Review of P-20260911-r2

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句，
`docs/r2-editorial-decision.md`）

### Verification log
- 复现（3 seed × 6 情景）：PASS。逐单元重算覆盖逐候选预测、eligible
  过滤、选择 argmin、实际到达、B 风险、未兑现与边界。
- 交叉验证两层：R2(n=2) vs V2(n=2) 同 seed/情景逐单元逐字段一致
  （含选择与拒绝原因）；R2(n=1) vs R1 汇总与逐单元等价
  （拒绝原因按单候选双败口径映射）。
- 对抗（216 格点 × n=1/2/3）：183 可行（n=2）、33 失败保留；
  选择归因 n1→n2（84↓/33↑/99→）与可分离性弱化（15/72 组）量化保留；
  未兑现例与 mixed 拒绝例保留。

### Decisive issues
- 每格点单 seed，alpha=1% 达标需 V4 上界验证；
- 只测"预测增量最小"一种选择规则；其他规则未检验；
- 可分离性弱化（delta 经合格集合渗入 B 侧）幅度小但有方向非单一性；
- 无系统层（R4）：多个插单同时发生、A 被占用的连锁代价未模拟。

### Required correction
- 无需修正。R3 将把准入预测改为决策前多次抽样，检验预测乐观能否被修好。

## Review of P-20260911-r3

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句，
`docs/r3-editorial-decision.md`）

### Verification log
- 复现（3 seed × 6 情景）：PASS。审查器独立实现 MC 抽样协议
  （派生随机流 + 固定抽取顺序）并逐单元重算 risk_hat/saving_hat/
  incr_hat/eligible/选择/拒绝原因，与实际到达、B 风险、未兑现一起
  与作者输出比对；参数清单与模块常量一致。
- 交叉验证（与 R2）：draw_fingerprint 相同；选择无关字段（几何、eta、
  c_base、各候选 b_base/b_risk_base、服务器选择）逐单元一致——换预测
  工具未改实际协议。
- 对抗（216 格点 × R2/R3 对比）：216/216 可行；R2 的 33 个失败格点
  全部转正、0 误伤；校准与准入率代价保留；未兑现例保留。

### Decisive issues
- M=200 是 [S] 设定；估计噪声决定未兑现率大小，方向性结论不变；
- 每格点单 seed，alpha=1% 正式达标需 V4 多 seed 单侧上界验证；
- 保守准入的福利含义未评估（[O] 权衡）；
- 无系统层（R4）：单元安全 ≠ 系统安全未检验。

### Required correction
- 无需修正。R4 将引入订单流与骑手池，检验系统层面的连锁代价。

## Review of P-20260911-r4

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 两条边界记录，`docs/r4-editorial-decision.md`）

### Verification log
- 复现（3 seed × 6 情景）：PASS。审查器独立实现订单生成重放（泊松 +
  位置 + 订单派生乘数池）逐订单比对；到达链重算（legs 明细 → pickup/
  delivered 与段间连续性）；MC 插单协议重放（对每个插入 C 重算 risk_hat
  与准入约束）；汇总重算与边界。
- 对抗（54 格点 + 24 行负载敏感性）：6 可行、48 失败保留；负载依赖
  （轻载无价值、重载泄压阀）；b_risk_delta 方向 18/18/18 均衡；
  插单可行/拒绝/未兑现示例保留。
- 开发中修复两个 bug：插单后未为新路段安排完成事件（C/B 永不送达）；
  两世界共享订单对象导致运行时字段污染。修复后复现一致。

### Decisive issues
- 每格点单 seed、样本小（46–249 单/批）：系统层统计噪声大；
- 可行格点定义把基准承诺崩溃计入插单账：alpha=1% 峰期不可达主要是
  承诺体系缺陷（ETA 冻结），非插单所致；
- 系统层 C 提速量级缩水（对照不同）——单元层结论不可直接外推；
- 无拒单/抢单、备餐=0、骑手无拒绝权（R6）。

### Required correction
- 无需修正。V5 需把"承诺崩溃"与"插单价值"分开画（负载边界图）；
  V4 需多 seed 置信上界。

## Review of P-20260911-r5

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 边界不确定性记录，`docs/r5-editorial-decision.md`）

### Verification log
- 模型层：R4 复现（3 seed × 6 情景 PASS）继续有效，V5 未改模型。
- 扫描协议：432 格点主扫描 + 3-seed 全网格（1296 次系统仿真）由同一
  脚本重跑；3-seed 多数类分布与漂移率（63.9%）如实记录。
- 对抗：全部格点保留（含 336 个 B 风险失控、24 个拒绝、50 个低兑现、
  22 个可行）；分类优先级与阈值固定；未删格点、未调阈值。

### Decisive issues
- 单 seed 精确边界不可靠（63.9% 格点漂移）——V5 只能裁决形态，
  不能裁决精确边界；
- 负载率是 [S] 解析近似；
- 低雨无可行格点（价值窗口不在轻载）——反直觉但跨 seed 稳定；
- B 风险失控多为 baseline 承诺崩溃，非插单所致（b_risk_baseline_break
  标注保留）。

### Required correction
- 无需修正。V4（多 seed 置信上界）是把窄带边界钉稳的前置条件；
  R6 将把骑手 A 的负担与拒绝权建模。

## Review of P-20260911-v4

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 三条边界记录，`docs/v4-editorial-decision.md`）

### Verification log
- 模型层：R4 复现（3 seed × 6 情景 PASS）继续有效，V4 未改模型。
- 统计层：8 格点 × 200 seed 由同一脚本重跑；Wilson 上界与 pooled
  分位数独立实现（标准库）；30-seed 预跑与 200-seed 正式结果的差异
  （C 提速 p5：−2.07 → 0.93–1.97）如实记录。
- 对抗：4 个 fail 格点保留（alpha=1% ×2、右边界、重载崩溃）；未调
  阈值、未删格点；"alpha=1% 只认上界<1%"按协议执行。

### Decisive issues
- 8 格点是抽样：窄带完整轮廓需全网格 × 200 seed（约 2 小时）；
- Wilson 正态近似：数千样本上充分，极端低风险需更多样本；
- V5 的"低雨无价值"被 V4 修正为"低雨可行"——单 seed 分类不可依赖；
- 继承 R4/V5 全部 [S] 简化；A 的负担与拒绝权未建模（R6）。

### Required correction
- 无需修正。R6 把 A 的负担与拒绝权建模；R7 收入与制度比较。

## Review of P-20260911-r6

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 两条边界记录，`docs/r6-editorial-decision.md`）

### Verification log
- 复现（3 seed × 6 情景）：PASS。CAP=∞（永不拒绝）与 R4 逐订单字段
  与汇总一致——交叉验证发现并修复一处拒绝原因口径 bug（约束混合
  失败曾误标 rider_refused）；负担重算（detour 由坐标重算、legs km
  守恒）；拒绝率与汇总重算；边界。
- 对抗（90 格点：6 情景 × CAP{5,10,15,20,∞} × alpha{1%,5%,10%}）：
  7 可行、83 失败保留；CAP 归因表量化；插单可行（含 A 负担）、
  rider_refused 拒绝、未兑现示例保留。

### Decisive issues
- 每格点单 seed（形态级）：统计钉稳需 V4 协议重跑；
- 拒绝规则只有一种（期望绕行阈值）：疲劳阈值、找次优候选未测；
- 负担与报酬分开建模：A 的接受度取决于 R7 报酬结构；
- 无抢单、无拒单补偿；备餐=0 等 [S] 简化继承 R4。

### Required correction
- 无需修正。R7 把报酬、分成、补偿与制度比较并入（负担与钱合看）。

## Review of P-20260911-r7

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 三条边界记录，`docs/r7-editorial-decision.md`）

### Verification log
- 复现（3 seed × 6 情景）：PASS。参数清单（含报酬参数）一致；
  R7(dispatch, CAP=∞) 与 R6(CAP=∞) 逐订单行为字段一致（结算不改变
  世界行为）；结算逐订单重算（收入/补偿/成本/平台收支）；ban 无插单；
  汇总与边界。开发中修复一处结算 bug（成本按累计里程重复累加）。
- 对抗（162 格点：6 情景 × 3 制度 × alpha{1%,5%,10%} × CAP{10,20,∞}）：
  dispatch 可行 5；dispatch vs grab 插单率 0/54 格点不同；平台亏损
  格点 21/54；插单可行例（收入明细）与 A 拒绝例保留。

### Decisive issues
- 报酬参数全为 [S]：真实合同不可核验；"平台亏损"仅在 5 元优先费下成立；
- 每格点单 seed：收入/利润钉稳需 V4 协议重跑；
- 未实现：拒单补偿、抢单竞价、价格内生化、需求弹性、骑手供给变化；
- 制度差异为零是"约束过滤决定一切"的域内结论，不可外推。

### Required correction
- 无需修正。蓝图 R0–R7 全部完成；后续扩展（价格内生化、需求弹性、
  供给变化）均属新版本问题。

## Review of P-20260911-r8

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 三条边界记录，`docs/r8-editorial-decision.md`）

### Verification log
- 复现（3 seed × 6 情景）：PASS。参数清单（含 ETA_MODES）一致；
  frozen 与 R6 逐订单行为字段与汇总一致（承诺冻结 = R6，交叉验证）；
  承诺指标逐订单重算（b_risk 用最终 eta、b_eta0_risk 用 eta0、
  deferral 均值、结构性质：推迟非负、frozen 无推迟、dynamic 存在
  重估）；汇总与边界。
- 对抗（36 格点 × 2 模式，r8_grid.csv）：frozen 对照（2 个 5%/10%
  可行）与 dynamic（3 个 1% 可行：medium_offpeak 全 alpha；low 系因
  C 提速不达标不可行）如实记录；峰期不可达格点保留。

### Decisive issues
- 1% 可达格点为单 seed 可达性证据：统计钉稳需 V4 协议 200-seed 复核；
- 承诺推迟（0.5–8.6 分/单）的消费者价值是 [S] 口径，无数据可判；
- 动态 ETA 为点估计重估（无置信带）；峰期 1% 仍不可达的剩余根因
  未分解；
- 插单率随准入口径连锁上升——机制耦合如实报告，未放大未掩饰。

### Required correction
- 无需修正。下一优先级：1% 可达格点的 200-seed 钉稳；承诺推迟纳入
  消费者代价评估。

## Review of P-20260911-r9

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 三条边界记录，`docs/r9-editorial-decision.md`）

### Verification log
- 复现（3 seed × 6 情景）：PASS。参数清单（含 PREP_MAX_DEFAULT）一致；
  PREP_MAX=0 与 R8 逐订单行为字段与汇总一致（含承诺指标）；等餐重算
  （wait_min = pickup_done − 取餐段开始 − 取餐段时长；t_ready =
  arrival + prep_time；PREP=0 时等餐恒 0；prep_time 越界检查）；
  承诺指标重算；边界。
- 对抗（54 格点：3 档 PREP × 6 情景 × alpha{1%,5%,10%}）：1% 列
  PREP=0 有 1 个可行、PREP=5 有 2 个、PREP=10 无——双刃剑形态
  跨格点一致；峰期恶化格点保留。

### Decisive issues
- prep 为 [S] 均匀分布：真实出餐长尾（多数快、少数极慢）未测，
  长尾可能改变"被吸收"的量级；
- 峰/非峰共用 PREP_MAX：真实峰期备餐更长未建模；
- 1% 格点单 seed：钉稳需 V4 协议；
- 备餐与需求/供给弹性（下一步②）的耦合未测。

### Required correction
- 无需修正。下一步 ② 雨天需求/供给弹性（订单量与骑手数随雨天变化）。

## Review of P-20260911-r10

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 三条边界记录，`docs/r10-editorial-decision.md`）

### Verification log
- 复现（3 seed × 6 情景）：PASS。参数清单一致；双零弹性与 R9 逐订单
  行为字段与汇总一致；弹性重算（lam_eff/n_eff 与公式一致、n_orders
  与行数一致）；等餐与承诺指标重算（继承 R9）；边界。
- 对抗（108 格点：6 组合 × 6 情景 × alpha）：可行格点计数随组合
  单调（4/5/7/6/6）、1% 格点明细（需求降 4 个）、崩溃格点
  （B 风险 38%–51%）全部保留。

### Decisive issues
- 需求/供给弹性真实值无公开可复核数据（evidence.md 明确记录）：
  R10 是敏感性地图，不能指认真实平台落点；
- 弹性为雨强线性近似；供给无平台激励（雨天加价是 R7 延伸）；
- 每格点单 seed：钉稳需 V4 协议。

### Required correction
- 无需修正。下一步 ③ 合单机制；④ 价格内生化。

## Review of P-20260911-r11

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 两条边界记录，`docs/r11-editorial-decision.md`）

### Verification log
- 复现（3 seed × 6 情景）：PASS。参数清单一致；NC_MAX=1 与 R10 逐
  订单行为字段与汇总一致；合单字段重算（carried 非负、合单 legs
  含既有 C 段与 B 段）；等餐与承诺指标重算；边界。
- 对抗：多 seed 扫描 30 组合仅 1 例合单（seed 20260910 high_peak），
  如实记录；NC=1/2 默认参数结果一致；插入路径单元测试验证。

### Decisive issues
- 合单稀缺是约束+窗口的统计现实（非代码缺陷）——机制单元测试通过；
- 更宽松约束/更高 C 比例的合单频率未系统扫描；
- FIFO 为公平性简化；真实批次按商家顺路优化。

### Required correction
- 无需修正。下一步 ④ 价格内生化（C 需求随优先费变化——唯一可能让
  合单市场"开张"的方向）。

## Review of P-20260911-r12

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 两条边界记录，`docs/r12-editorial-decision.md`）

### Verification log
- 复现（3 seed × 6 情景）：PASS。参数清单（含 FEE_REF、DETOUR_FEE、
  B_COMP）一致；fee=FEE_REF 与 R11 逐订单行为字段与汇总一致；需求
  曲线重算（n_applied 与行内 C 数一致）；平台利润逐订单重算；等餐
  与承诺指标重算；边界。
- 对抗：fee 扫描（2.5–20 × 6 情景）、弹性关闭对照（仍 -87 至 -93
  元）、弹性扫描（e 0.5–2，恶化）全部保留。

### Decisive issues
- 需求曲线/弹性/补偿参数全为 [S]：真实支付意愿需数据；
- 平台利润为增量口径（不含基础/里程费）；
- C 申请即付 vs 插单成功才付未测；单 seed。

### Required correction
- 无需修正。四步清单（备餐/弹性/合单/定价）全部完成；后续方向：
  补偿结构重新设计（制度问题）、真实数据校准。

## Review of P-20260911-r13

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 三条边界记录，`docs/r13-editorial-decision.md`）

### Verification log
- 复现（3 seed × 6 情景）：PASS。参数清单一致；图独立重算（撒点/连边/
  最大连通分量/Dijkstra/介数）与模块图一致；行内节点坐标 = 图节点
  坐标；等餐/承诺/平台利润指标重算；边界。
- 对抗：主运行 6 情景（24 节点、52 边图）全部保留——插单归零格点、
  离散化偏差记录、介数分层（样本不足、方向不一致）如实报告。

### Decisive issues
- 离散化偏差：24 节点聚集效应压短距离，绝对量级不可与 R12 直接对比；
- RGG 为合成拓扑：真实路网（网格/放射状）未测；
- A 在边中途绕行为 min(前进/折返) 近似；
- 介数"插单热点"需更高插单率配置才能检验。

### Required correction
- 无需修正。介数热点假说留待更高插单率配置；真实路网拓扑属后续。

## Review of P-20260915-r13b

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 四条边界记录，`docs/r13b-editorial-decision.md`）

### Verification log
- 复现：PASS。Tier A 独立重读逐项一致；协议观察独立验证（4 个世界
  seed 同图 1047512493 + 派生流跨 seed 相同）；图族独立重算（独立
  实现 RGG/介数/攻击曲线，前 4 seed 图一致）；Tier B 全 24 图独立
  重算逐点比对（E/S/P 1e-9、f50 1e-6、聚合一致）；溯源
  （r13_road_network.py SHA 与 R13 发布值一致）。
- 对抗：攻击顺序变体（重算介数更强、度序不稳）、图密度探测
  （(60,1.4) hub_present、(30,1.8)/(50,1.5) hub_poor——判定依赖
  密度）、换图插单（控制逐单复现 OK；新图 0–10.5%、均值 1.8%）。

### Decisive issues
- 协议观察（_derived 未拼 seed）是 R13 的边界记录：R13 结论基于单一
  路网实例；多 seed 统计含义收窄（R4–R13 派生流跨 seed 相同），
  未修复（协议冻结，修复属范围决策）；
- 枢纽判定依赖 [S] 阈值与指标：效率弱敏感、连通分量敏感、密度依赖；
- R13B-ext 为协议外变体，不进入 R13 声明域；
- 近距分析（被拒 C 离门槛多远）未存盘，需带仪器重跑。

### Required correction
- 无需修正。派生协议修复与近距分析列入范围决策与后续版本。

## Review addendum to P-20260911-r13（单图实例）

**Verdict:** accept with limits（增补；原裁决不变）

### Verification log
- P-r13b 的协议观察与独立验证表明：R13 的"3 seed 复现"实为同一张图
  × 3 组订单（_derived 派生 key 未拼 seed，所有世界 seed → graph_seed
  1047512493）。R13 的 [O] 数字在其声明域内仍真，但"多 seed"不再
  意味着"多路网样本"。

### Decisive issues
- R13"路网下插单率大幅下降"的推广范围收窄为单一路网实例；跨图方向
  稳健性由 P-r13b 的 R13B-ext（协议外）提供初步证据（0–10.5%，
  均值 1.8%，R13 主图偏保守）。

### Required correction
- 无需修正 R13 文件；边界记录已并入 P-r13b 与 docs/r13b-editorial-decision.md。

## Review of P-20260915-r14

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 四条边界记录，`docs/r14-editorial-decision.md`）

### Verification log
- 复现：PASS（3 seed × 6 情景）。参数清单一致（含
  INSERT_WINDOW_DEFAULT）；**W=0 == R13 逐订单等价**（独立加载 r13
  与 r14 模块，summary 与行级逐项一致）；窗口语义（wait_insert ⟹
  评估 2 次、window_eval_at = arrival + W、assigned_at ==
  window_eval_at；非池 C 评估 1 次）；行内节点坐标 = 图节点坐标；
  等餐/承诺/平台利润指标重算。
- 对抗：W 极端值（15/20 延续有害模式，无反转）；多种子
  （3 seed × 3 情景 × W∈{0,2,4}：W=4 净提速 7/9 为负、
  medium_peak W=2 B 风险 3/3 降、插单率无系统方向）；降雨弹性交互
  （demand_rain=0 时 high_peak W=4 反而 +12.4 分钟）。

### Decisive issues
- 窗口只评估两次；事件触发持续重估未测（可能改变结论）；
- medium_peak W=2 正效果小样本（1–2 插单/情景），量级不稳；
- 单图实例（R13 协议塌缩继承）；3-seed 只换订单流没换图；
- 近距分析（被拒 C 离门槛多远）未存盘。

### Required correction
- 无需修正。持续重估与近距分析列入后续版本。

## Review of P-20260915-r15

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 四条边界记录，`docs/r15-editorial-decision.md`）

### Verification log
- 复现：PASS（3 seed × 6 情景）。参数清单一致（含
  WAIT_TIMEOUT_DEFAULT）；**timeout=0 == R13 逐订单等价**（summary
  与行级逐项一致）；池语义（timeout_at = arrival + T、插入在超时前、
  未插入在超时后指派、n_c_windowed 一致）；近距日志（单次评估的 C
  上 c_saving ⟹ max_saving_pred < delta、b_risk ⟹ min_risk_hat >
  alpha）；行内节点坐标 = 图节点坐标；等餐/承诺/平台利润指标重算。
- 对抗：多种子 × 超时（high_peak T∈{6,8} 跨 seed 正提速 6/6、
  低载交税、T 曲线混沌）；超时极端（15/20：低载延续负、high_peak
  摆动 +13/-12）；跨图重跑（协议外，3/3 翻负 -14.2/-15.5/-40.0）；
  近距汇总（low_peak 近失 0.94、high_peak 远失 1.00）。

### Decisive issues
- 正效果单图现象（R13 协议塌缩继承）：跨 3 seed 成立但不跨图；
- B 风险 2/3 seed 上升："不转嫁 B"未成立；
- T 参数混沌：最优超时不可调；
- 低载交税：off-peak 全体 C 进池等待无果。

### Required correction
- 无需修正。单图问题指向派生协议修复（范围决策）；低载进池资格与
  delta 政策扫描列入候选。

## Review of P-20260915-r16

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 四条边界记录，`docs/r16-editorial-decision.md`）

### Verification log
- 复现：PASS（3 seed × 6 情景）。参数清单一致（含
  WAIT_TIMEOUT_DEFAULT、POOL_ELIGIBILITY_DEFAULT）；**timeout=0 ==
  R13 逐订单等价**；**elig=False == R15 逐订单等价**（独立加载 r15
  模块）；池语义 + 资格规则（wait_insert ⟹ entry_reason ≠
  no_candidate；no_candidate 拒单的 C 无 entry_reason、未进池）；
  近距日志；行内节点坐标 = 图节点坐标；等餐/承诺/平台利润指标重算。
- 对抗：R15 vs R16 系统对比（27 格点，9/27 更优、无系统性收益、
  seed 20260911 完全持平）；delta 跨 seed 确认（完全无效，逐项
  相同）；no_candidate 被救率（low_peak 50% 小样本、其余 0%）。

### Decisive issues
- 进池资格无系统性收益（9/27），效果被轨迹混沌主导；
- delta 微调被证伪（低载首评提速为负，-7.7 分钟均值）；
- "近失"解读修正：即时评估下 c_saving 是远失，近失只在等待后出现；
- high_peak 救援对规则改动脆弱（+11.0 → +0.8）。

### Required correction
- 无需修正。调度层旋钮已基本拧完；剩余洞在协议层（单图）与数据层
  （真实参数）。

## Review of P-20260917-r17

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 四条边界记录，`docs/r17-editorial-decision.md`）

### Verification log
- 复现：PASS（3 seed × 6 情景）。参数清单一致（含
  PATIENCE_DEFAULT）；三条等价链（timeout=0==R13、elig=False==R15
  （patience=10 不生效）、P>=T==R16）逐订单等价；池语义 + 取消语义
  （patience_at = arrival + P、取消 ⟹ 未插入/未指派/未送达、
  n_c_cancelled 与行级一致、c_windowed_cancel_rate 一致）；近距
  日志；行内节点坐标 = 图节点坐标；等餐/承诺/平台利润指标重算。
- 对抗：多种子 × 耐心（取消率跨 seed 稳定 70–97%）；耐心极端
  （P=1 vs P=10 方向一致）；取消损失分解（off-peak 无望候选 vs
  high_peak +52 分钟有价值候选）。

### Decisive issues
- 取消率 70–97%（跨 seed 稳定）：等待换提速在真实顾客行为下不成立；
- 幸存提速是偏选指标（只统计 10–30% 未取消 C）；
- high_peak 流失的是预测提速 +52 分钟的有价值候选（真实损失）；
- PATIENCE 为 [S]；单图实例；轨迹摆动（+36~+166）。

### Required correction
- 无需修正。付费优先在平台利润（R12）与顾客留存（R17）两个独立
  维度被证据否决；剩余洞在协议层与数据层。

## Review of P-20260917-r18

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 四条边界记录，`docs/r18-editorial-decision.md`）

### Verification log
- 复现：PASS（3 seed × 6 情景）。参数清单一致（含 TOPO_MODES、
  GRID_SIDE、GRID_JITTER、RADIAL_RINGS、RADIAL_SPOKE、
  RADIAL_JITTER）；**topo="rgg" == R17 逐订单等价**；三条等价链
  （timeout=0==R13、elig=False==R15、P>=T==R16，均 topo="rgg"）；
  grid/radial 图独立重算（坐标集合、边数、radial 中心最高介数、
  基尼阶梯 grid<rgg<radial）；池语义 + 取消语义；近距日志；行内
  节点坐标 = 图节点坐标；等餐/承诺/平台利润指标重算。
- 对抗：枢纽攻击统计（三拓扑基尼/效率攻击——发现效率指标区分不了
  强枢纽）；无取消拓扑效应（radial B 风险优势跨 3 seed 成立）。

### Decisive issues
- 拓扑决定 B 风险基线（radial 24–40% vs rgg 68–80% vs grid 76–83%）；
- 枢纽是稳定器（修正 R13-B"枢纽=脆弱"误读）；
- 方法学修正：介数基尼才是枢纽判别器（效率攻击不能）；
- 三拓扑各单图实例（协议塌缩继承）；网格/放射状为 [S] 合成图。

### Required correction
- 无需修正。跨图稳健性（R18B-ext）与真实城市数据列入后续。

## Review of P-20260917-r19

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 四条边界记录，`docs/r19-editorial-decision.md`）

### Verification log
- 复现：PASS（3 seed × 6 情景）。参数清单一致（含 PEAK_A_DEFAULT、
  PEAK_SIGMA_DEFAULT、PEAK_MU1、PEAK_MU2）；**peak_a=0 == R17
  逐订单等价**；三条等价链（均 topo="rgg"、peak_a=0）；profile
  独立重算（均值守恒 + 峰谷密度聚合 10 seed）；grid/radial 图独立
  重算 + 基尼阶梯；池语义 + 取消语义；近距日志；行内节点坐标 = 图
  节点坐标；等餐/承诺/平台利润指标重算。
- 对抗：a/σ 扫描（单 seed 轨迹混沌，无单调信号）；峰位扰动（无效，
  如实记录）；拓扑交互（radial 双峰抬 B 风险 3/3 +13pp、rgg/grid
  持平）。

### Decisive issues
- 需求集中效应是拓扑调制的（radial +13pp、rgg/grid 持平）；
- medium_peak 插入率 3/3 上升（峰期候选更多）；
- 单 seed a/σ 扫描是轨迹混沌——单 seed 数字不可外推；
- 峰位扰动测试无效（def 时绑定）；供给日内波动未建模。

### Required correction
- 无需修正。供给日内波动与跨图稳健性列入后续。

## Review of P-20260917-r20

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 四条边界记录，`docs/r20-editorial-decision.md`）

### Verification log
- 复现：PASS（3 seed × 6 情景）。参数清单一致（含 SUPPLY_A_DEFAULT、
  SUPPLY_SIGMA_DEFAULT、SUPPLY_LAG_DEFAULT）；**supply_a=0 == R19
  逐订单等价**；其余等价链（均 supply_a=0）；供给形状独立重算
  （均值守恒 + 峰期 > 谷期）；双峰 profile 重算；grid/radial 图
  独立重算 + 基尼阶梯；池语义 + 取消语义；近距日志；行内节点坐标 =
  图节点坐标；等餐/承诺/平台利润指标重算。
- 对抗：需求×供给交互（需求恒定和双峰时供给波动都有害，+20pp）；
  滞后扫描（15–30 分钟明显恶化、60 分钟混沌摆动）。

### Decisive issues
- 供给波动系统性恶化 B 风险（同相 +5pp、滞后 +14pp）；
- [F] 骑手响应慢假设支持（滞后让峰期供给不足）；
- 同相设计自我拆台（峰期 cap 浪费、谷期真减员）；
- 三结构维度合力抵消 R18 拓扑优势；单图实例；供给形状 [S]。

### Required correction
- 无需修正。峰期临时增援与真实骑手面板列入后续。

## Review of P-20260917-r21

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 四条边界记录，`docs/r21-editorial-decision.md`）

### Verification log
- 复现：PASS（3 seed × 6 情景）。参数清单一致（含 TEMP_A_DEFAULT、
  TEMP_WINDOW_DEFAULT）；**temp_a=0 == R20 逐订单等价**；其余等价链
  （supply_a=0==R19、peak_a=0==R17、timeout=0==R13、elig=False==R15、
  P>=T==R16，均 temp_a=0）；供给形状 + 双峰 profile 独立重算；
  grid/radial 图独立重算 + 基尼阶梯；池语义 + 取消语义；近距日志；
  行内节点坐标 = 图节点坐标；等餐/承诺/平台利润指标重算。
- 对抗：剂量-反应（temp 0→1.0 跨三种供给模式 B 风险单调降、插入率
  同步降）；窗口宽度（15/30/60 稳健）。

### Decisive issues
- 增援剂量-反应压 B 风险（36-50% → 6-13%，3/3 seed 稳健）；
- 插入率同步蒸发——拥挤是付费优先价值的存在前提（救 B 杀价值）；
- 平台亏损收窄但增援成本未计入利润；
- 单图实例；临时骑手同质化假设。

### Required correction
- 无需修正。增援成本入利润与跨图稳健性列入后续。

## Review of P-20260917-r22

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 四条边界记录，`docs/r22-editorial-decision.md`）

### Verification log
- 复现：PASS（3 seed × 6 情景）。参数清单一致（含 SPLIT_RATE_DEFAULT、
  OPP_COST_DEFAULT）；**opp_cost=0 == R21 逐订单等价**；其余等价链
  （temp_a=0==R20、supply_a=0==R19、peak_a=0==R17、timeout=0==R13、
  elig=False==R15、P>=T==R16，均 opp_cost=0）；供给形状 + 双峰
  profile 独立重算；grid/radial 图独立重算 + 基尼阶梯；池语义 +
  取消语义；近距日志；行内节点坐标 = 图节点坐标；等餐/承诺/平台
  利润指标重算。
- 对抗：阈值位置（opp 0.4–1.0 × split，跨 3 seed 阈值在 0.8–1.0）；
  增援交互（绑定区加临时骑手 B 风险照降、插入率仍 ~0–4%）；被拒
  画像（预测提速 11.8 分钟）。

### Decisive issues
- 默认补偿下收入约束从不绑定（补偿结构本身够高）；
- 收入拒绝是悬崖（opp 0.8–1.0，split=0.3 插入归零，无中间带）；
- 增援救不了收入拒绝（行为约束与运力无关）；
- 被收入拒绝的 C 是有价值候选（11.8 分钟）。

### Required correction
- 无需修正。真实骑手行为与参数校准列入后续。

## Review of P-20260917-r23

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 四条边界记录，`docs/r23-editorial-decision.md`）

### Verification log
- 复现：PASS（3 seed × 6 情景）。参数清单一致（含 STOP_EPS_DEFAULT）；
  **stop_eps=inf == R22 逐订单等价**；其余等价链（opp_cost=0==R21、
  temp_a=0==R20、supply_a=0==R19、peak_a=0==R17、timeout=0==R13、
  elig=False==R15、P>=T==R16，均 stop_eps=inf）；池语义（未插入最迟
  超时指派，自适应可提前）+ 取消语义；近距日志；行内节点坐标 = 图
  节点坐标；等餐/承诺/平台利润指标重算。
- 对抗：stop_eps 扫描（越激进越差）；混沌双检验（有耐心固定 T 跨 T
  全同、无耐心自适应压方差但更差）；停止时点（自适应 ~1.5 分钟
  放弃）。

### Decisive issues
- 自适应停止近视（眼前无改善≠未来无机会，世界非平稳）；
- R15 混沌已被 R17 patience 自然压平——R23 修的是已不存在的病；
- 无耐心时用性能换稳定且更差；
- 前瞻性等待（预测未来候选）未实现。

### Required correction
- 无需修正。前瞻性等待与预测器列入后续。

## Review of P-20260923-r18b-ext

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 两条边界记录，`docs/r18b-ext-editorial-decision.md`）

### Verification log
- 复现：PASS。**等价锚点** rgg/1047512493 vs R18 主运行（3 seed × 6
  情景逐订单等价：delivered_at/eta/eta0/rider/reject_reason/inserted/
  wait_insert/insert_attempts/assigned_at/cancelled + 7 个 summary
  指标）；**跨图汇总可复算**（per_graph → median/p25/p75/range/sign
  与交付一致）；**图注入换图**（前 4 图 seed 生成不同图签名）；
  **数据完整**（3 拓扑 × 24 图 × 6 情景，CSV 433 行一致）；
  **稳健率可复算**（radial<rgg 23/24、radial<grid 24/24、grid 最高
  19/24）。
- 对抗：子样本稳健性（8/16/24 图 100%/100%/96%、100%/100%/100%）；
  逐图领先幅度（radial 相对 rgg 的 B 风险差 median 0.388，23/24 正向）；
  反例图定位（graph_seed=20260016 = rgg 最低 × radial 最高极端组合）；
  medium_peak（radial<rgg 21/24、radial<grid 24/24）；eta 口径变体
  （独立重跑 + 行级重算，12/12、12/12）。

### Decisive issues
- R18 的跨图结论（radial 压 B 风险、grid 最差、枢纽是稳定器）
  经受住了 24 图 × 3 拓扑 × 6 情景扫描，从单图现象升级为跨图稳健；
- 平台利润三拓扑全负（24/24 图）——"付费优先不赚钱"跨图稳健；
- 边界如实记录：grid 最高率 79% 而非 100%、rgg 有 1/24 反例图、
  C 提速符号混合（部分图负提速）。

### Required correction
- 无需修正。协议塌缩（R13-B）继承：本版本补测跨图，不修复派生协议；
  真实城市（混合拓扑）未测，列入后续。

## Review of P-20260923-r24

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 三条边界记录，`docs/r24-editorial-decision.md`）

### Verification log
- 复现：PASS。**等价锚点** predictor_enabled=False vs R23(stop_eps=0)
  （3 seed × 6 情景逐订单等价：delivered_at/eta/eta0/rider/reject_reason/
  inserted/wait_insert/insert_attempts/assigned_at/cancelled + 7 个
  summary 指标）；**lookahead=0 == predictor=False**（无预测视野 =
  无预测器）；**预测器语义**（关闭时 fw 指标恒 0；开启时在池中 C 上
  累加且不越界）；**数据完整**（6 情景，CSV 行数一致）。
- 对抗：fore_lookahead 扫描（0/2/4/6/12：正视野全降 B 风险、剂量
  非单调）；PRED_NEIGHBOR_KM 扫描（1/2/3 km：邻域越小越精准）；3-seed
  稳定性（B 风险 0.153/0.018/0.029 全低 / C 提速 +5.95/-0.90/-4.03
  仅 1/3 正）；低载代价（low_offpeak 取消 6 vs 2、提速 -1.12 vs +0.35）。

### Decisive issues
- 前瞻性等待稳健降低 B 风险（high_peak -11.3pp，跨 3 seed、跨
  lookahead、跨邻域）——缓解而非转嫁，R23 方向在 B 风险维度被验证；
- C 提速转正是单 seed 现象（3-seed 仅 1 正）——不能作为稳健结论；
- 低载世界预测器有害（未兑现 100%、取消增多）——需负载感知开关。

### Required correction
- 无需修正。提速 seed 敏感与低载代价如实记录；"负载感知预测器"
  （低载关闭）列入 R25 候选。

## Review of P-20260923-r25

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 三条边界记录，`docs/r25-editorial-decision.md`）

### Verification log
- 复现：PASS。**等价锚点 A** pred_min_load=inf vs R24(False) vs
  R23(stop_eps=0)（3 seed × 6 情景逐订单等价）；**等价锚点 B**
  pred_min_load=0 vs R24(True)（3 seed × 6 情景逐订单）；**负载指标
  语义**（online=0→inf；2 骑手各 1 腿→1.0）；**数据完整**（6 情景，
  CSV 一致）；**主结果可复算**（low_offpeak 未兑现 0/fw 0；high_peak
  与 R24 逐值一致）。
- 对抗：阈值扫描（0/0.5/1.0/1.5/2.0：1.0 甜点，1.5/2.0 伤高载）；
  3-seed 稳定性（B 风险 0.094/0.035/0.029 全低于 R23 基线 0.387 /
  提速仅 1/3 正）；medium_peak 阈值对比（1.0 vs 2.0）。

### Decisive issues
- 负载感知精确修掉 R24 低载代价（未兑现 100%→0、恢复 R23）而保留
  高载收益（与 R24 逐值一致）——"低载关、高载开"语义验证成立；
- B 风险稳健下降（3-seed 全低于 R23 基线）继承 R24；
- 提速正效应仍 seed 敏感（继承 R24，R25 不改变，如实记录）。

### Required correction
- 无需修正。负载指标是"在途/在线"静态代理；更细粒度负载或需求前瞻
  预测器列入 R26 候选。

## Review of P-20260923-r26

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 四条边界记录，`docs/r26-editorial-decision.md`）

### Verification log
- 复现：PASS。**锚点 A** pred_min_load=inf 且 load_lookahead=0 vs
  R24(False) vs R23(stop_eps=0)（3 seed × 6 情景逐订单）；**锚点 B**
  pred_min_load=0 vs R24(True)（3 seed × 6 情景逐订单）；**锚点 C**
  load_lookahead=0 vs R25（3 seed × 6 情景逐订单）；**投影量纲**
  （la=0 退化 = 在途/在线；la>0 计入窗口新增）；**数据完整**（6 情景，
  CSV 一致）；**主结果可复算**（大世界 high_offpeak 需求前瞻生效且
  提速转正）。
- 对抗：lookahead 扫描（小世界 high_offpeak 几乎无效，la=12 略变）；
  3-seed 稳定性（-1.84/+0.37/-1.60，不全正）；阈值敏感性（thr=1.5
  正 vs thr=1.0 负）；全情景差异面（小世界 high_peak 有代价、
  low_peak/medium_peak 正向）。

### Decisive issues
- 需求前瞻在大世界 high_offpeak 有明确收益（提速转正、B 风险降、
  平台利润归零）——验证"预测未来负载"在特定配置下有价值；
- 效果配置敏感：小世界不稳健、高载有代价——不能作为普遍结论；
- 低谷边缘小代价（白等 1 次）如实记录。

### Required correction
- 无需修正。需求前瞻收益配置敏感如实记录；后续需大世界跨 seed 钉稳
  或换数据驱动预测器。

## Review of P-20260923-r27

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 四条边界记录，`docs/r27-editorial-decision.md`）

### Verification log
- 复现：PASS。**锚点 A** pred_min_load=inf 且 load_lookahead=0 vs
  R24(False) vs R23（3 seed × 6 情景逐订单）；**锚点 B** pred_min_load=0
  vs R24(True)（3 seed × 6 情景逐订单）；**锚点 C** weight_mode="count"
  且 load_lookahead=0 vs R25（3 seed × 6 情景逐订单）；**负载指标**
  （count=在途/在线；time=剩余时间/在线；两模式不同）；**数据完整**
  （6 情景，CSV 一致）；**主结果可复算**（time 与 count 有差异；
  medium_peak 改善）。
- 对抗：全情景差异面（medium_peak Δ=+2.93、low_offpeak Δ=+2.24、
  low_peak Δ=-0.86）；3-seed 稳定性（medium_peak deltas=[+2.93,-1.64,
  +1.9] 不全优；high_offpeak 无稳定改善）；阈值敏感性（time 跨阈值
  优于 count）；前瞻交互（time 与需求前瞻叠加不抵消）。

### Decisive issues
- 剩余时间加权负载在 medium_peak/low_offpeak 有真实收益（跨阈值/
  跨前瞻稳健）；
- 3-seed 下提速 1/3 变差、high_offpeak/low_peak 有代价——负载度量
  是情景依赖的权衡；
- 确认 R23-R27 系统模式：B 风险维度稳健、提速维度 seed 敏感（负载
  度量改进都没能打破）。

### Required correction
- 无需修正。提速 seed 敏感如实记录；后续需跨 seed 钉稳或换数据驱动
  预测器。

## Review of P-20260930-r28

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 三条边界记录，`docs/r28-editorial-decision.md`）

### Verification log
- 复现：PASS。**锚点 A** pred_min_load=inf 且 load_lookahead=0 vs R24(False)
  vs R23（3 seed × 6 情景逐订单）；**锚点 B** pred_min_load=0 vs R24(True)
  （3 seed × 6 情景逐订单）；**锚点 E** threshold_mode="fixed" 且
  pred_min_load=1.0 vs R27（3 seed × 6 情景逐订单）；**_effective_threshold
  语义**（fixed/state/α 正确）；**P13 扫描可复算**（medium_peak θ*=1.0、
  low_peak θ*=1.5、high_peak 免疫）；**数据完整**（6 情景，CSV 一致）。
- 对抗：阈值分辨力（θ=1.0 只在 1/3 seed 优于邻域）；high_peak 免疫
  （3 seed 逐 seed 唯一提速值）；state vs fixed 差异面（6 情景 × 3 seed
  全零差异=负结果确认）。

### Decisive issues
- P13 弱版本成立（阈值影响结果、最优随情景变）、强版本未获支持
  （1.0 非显著次优）；
- state 模式（在线骑手占比）本域内整场零差异——负结果如实记录；
- 提速/利润最优阈值冲突（1.0 vs 1.25）暗示单阈值无法同时优化两目标。

### Required correction
- 无需修正。P13 部分成立与 state 负结果如实记录；P8（动态补偿）列为
  下一步最可能翻盘的杠杆。

## Review of P-20260930-r29

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 三条边界记录，`docs/r29-editorial-decision.md`）

### Verification log
- 复现：PASS。**锚点 A** pred_min_load=inf 且 load_lookahead=0 vs R24(False)
  vs R23（3 seed × 6 情景逐订单）；**锚点 B** pred_min_load=0 vs R24(True)
  （3 seed × 6 情景逐订单）；**锚点 G** b_comp_mode="fixed" vs R28（3 seed ×
  6 情景逐订单，含利润会计一致）；**_b_comp_cost 会计**（fixed=10×迟到数、
  dynamic=10×Σ(max(0,delay-slack)/slack) 单测通过）；**P8 结果可复算**
  （dynamic 利润 > fixed 且未全部盈利）；**数据完整**（6 情景，CSV 一致）。
- 对抗：B_COMP 基准扫描（改善随基准线性；B_COMP=0 时 fixed==dynamic）；
  3-seed 稳定性（high_peak 改善 1/3 seed）；全部情景盈利面（medium_peak
  seed 20260910 盈利 +1.76——翻盘发现）；阈值交互（high_offpeak 不触发）。

### Decisive issues
- P8 弱版本成立（动态补偿改善利润、改善随基准线性）——固定 10 元多赔；
- P8 强版本部分成立但 seed 敏感（medium_peak 1/3 seed 翻盘）——"平台不
  赚钱"非绝对；
- 平台不赚钱根因细化为"收入-成本缺口 + 随机性"——补偿是必要不充分修复。

### Required correction
- 无需修正。P8 部分成立与翻盘 seed 敏感如实记录；收入端杠杆（P9）列为
  下一步候选。

## Review of P-20261001-r30

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 四条边界记录，`docs/r30-editorial-decision.md`）

### Verification log
- 复现：PASS。**锚点 M** margin_gate=False vs R29（fixed/dynamic 双口径，
  3 seed × 6 情景逐订单，含 platform_profit 会计一致）；**锚点继承**
  gate=False + fixed vs R28（3 seed × 6 情景逐订单）；**_marginal_comp
  会计单测**（dynamic 连续计价 / fixed 阶梯 ∈ {−10,0,+10} / 救援负边际
  −10、dynamic −15）；**门槛记账一致性**（4 配置行级：接受边际非负、
  fixed comp_marg 在阶梯上、dynamic 由 margin≥0 蕴含上界、未插单无
  insert_margin、reject_reason 与标志一致、插单数逐情景单调不增）；
  **P16 结果可复算**（合计 off_f=-69.03 / on_f=-37.43 / off_d=-56.18 /
  on_d=-33.81；medium_peak 归零）；**数据完整**（4 配置 × 6 情景，CSV 一致）。
- 对抗：费率扫描（fee=5/10 门槛改善、fee=10 medium_peak 转正 +2.98、
  fee=20/40 无咬合、fee=40 high_peak 巨亏 -73.75 且机制核实为 B 替补
  124→150 → 迟到 B 2→7）；B_COMP 基准扫描（0/5/10/20 → 插单 1→3→3→3、
  利润 +0.10/−17.33/−30.22/−55.99）；3-seed × 6 情景（5 情景全非负；
  medium_peak seed 20260911 Δ=-2.5 分解为门槛放行单事后补偿 2.32）；
  救援记账（high_peak 被接受 3 单全部 comp_marg<0）+ 迟到基线归因。

### Decisive issues
- P16 弱版本成立（门槛逐情景不增插单、合计利润改善，medium_peak 归零）；
- 强版本未获支持（门槛不产生盈利：盈利世界需 fee≥10；高费率被弹性需求
  自毁）——门槛是必要筛选器不是印钞机；
- 救援型插单发现（默认定价下唯一过门槛形态）依赖 [S] 补偿基准与预测
  质量，真实可识别性未测。

### Required correction
- 无需修正。审查开发期修正已如实记录：comp_marg 界初版写死 [−10,10]
  （dynamic 救援可低于 −10），改为结构性不变量后重跑 PASS；对抗 B_COMP
  扫描初版放小世界（无可拦插单空转），移至大世界重跑。P15（联合定价+
  准入）列为下一步候选。

## Review of P-20261001-r31

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 四条边界记录，`docs/r31-editorial-decision.md`）

### Verification log
- 复现：PASS。**锚点 N** gate on + gate_markup=0 vs R30 gate on
  （fixed/dynamic 双口径，3 seed × 6 情景逐订单，含利润会计一致）；
  **锚点继承** gate off vs R29（fixed，3 seed × 6 情景逐订单）；
  **加成记账**（μ>0 接受边际 ≥ μ；插单数随 μ 单调不增；fee=5 下接受
  集合与 μ=0 相同=双峰性）；**数据完整**（6 文件 × 6 情景，CSV 一致）。
- 对抗：fee×μ 联合网格（fee=5 全域零咬合；fee=10 high_peak μ=5 少亏
  8.48 拦掉预测正实现负单、fee=10 medium_peak μ=5 误伤 +2.98——最优
  (fee,μ) 情景依赖）；噪声鲁棒性（缺口 -65.96 混合救援预测误差与基线
  迟到）；fixed 阶梯稀疏性（μ 无咬合 True×3）；3-seed（μ=5 改善 1/3
  seed、无恶化）；弹性退化（e=0.5 收入 fee5→20 翻 6 倍、e=2 崩塌、
  e=1 守恒——[S] 需求模型单位弹性退化）。

### Decisive issues
- P17 弱版本成立（fee=10 high_peak 直接案例）、强版本证伪（fee=5 零
  咬合、fee=10 medium_peak 误伤）——安全边际不是免费鲁棒性；
- P15 交互第一轮证实（最优 (fee,μ) 情景依赖，定价与准入不可分）；
- e=1 单位弹性退化是 [S] 需求模型限制——R12-R31 费率结论的共同印记，
  P9（需求内生化）升级为定价端结论可信的前提。

### Required correction
- 无需修正。开发期失误如实记录：μ 扫描第一轮误用 fixed 口径（未传
  --b-comp-mode dynamic）——失误转化为发现（fixed 阶梯 margin 稀疏、
  加成无咬合），fixed 结果存档为 r31_results_mu*_fixed.*。

## Review of P-20261001-r32

**Verdict:** accept with limits（对应编辑裁决 `ACCEPT-FEASIBLE` 限定句
+ 四条边界记录，`docs/r32-editorial-decision.md`）

### Verification log
- 复现：PASS。**锚点 W** demand_mode="power" vs R31（gate on dyn +
  gate off fixed 双配置，3 seed × 6 情景逐订单，含利润会计一致）；
  **WTP 行级记账**（C⟺w≥fee、n_applied=#{w≥fee} 重算一致、跨 seed
  标签相同=塌缩继承的可复算表述）；**P9 结果可复算**（n_applied 随 fee
  单调递减、fee=5 合计 -21.44）；**数据完整**（4 费率 × 6 情景，CSV 一致）。
- 对抗：gate on/off（门槛在 fee=5 继续拦亏：high_peak -19.25→-13.22）；
  WTP 尺度敏感性（μ=1.55 全负 / 校准 3.11 全负 / **6.21 双情景转正**
  medium_peak +2.36、high_peak fee=10 +5.75——可行性由右尾决定）；
  3-seed（fee=5 最稳全非负、高费率脆弱）；B 替代检查（high_peak n_b
  110→153、迟到 B 1→6 随 fee——机制保持）。自检：收入势闭式峰
  fee=μ、gate-off 记账重算一致。

### Decisive issues
- P9 第一阶段成立（收入端响应恢复；"定价最优≈分布尺度"方向性支持）；
- **项目根因链定位完成**：补偿结构（R29 修）→决策内生化（R30/R31 修）
  →支付意愿不足（R32 定位，未修）——"平台结构性不赚钱"的最终归属在
  需求侧客群结构；
- 塌缩继承如实记录（wtp 标签跨 seed 相同；wtp vs power 的 fee=5 利润差
  是组成重排而非模型优劣——两模式申请率同为 0.20）。

### Required correction
- 无需修正。开发期如实记录：WTP 校准自检初版按"聚合 10 seed"设计，
  因 _derived 协议塌缩（流 key 不含 seed）聚合无效——改为公式级长序列
  检查（P(w≥fee)=exp(−fee/μ)，0.02 容差），塌缩后果写入 docstring 与
  裁决边界记录。


## R-20261004-r33：统一口径验证

- 复现：`r33_reproduction_review.py` PASS，54单元/162世界逐行核对终态、公里、时间、收费退款、分成、共同承诺和基准赔付差分，并完整重放3单元。
- 手算与边界：核算7项、引擎7项测试通过；测试包含中断部分路段、链尾起点、备餐、跨雨强输入一致、没有C时策略等价，以及失败惩罚翻转。
- 独立复算：核算子代理重算162世界指标及108政策比较的ALL/B/C失败惩罚差值一致；发现插入位置诊断保存时序问题，在新引擎修正。
- 状态：`REVISE-UNDETERMINED`；失败敏感性和负结果保留，不将0/54诊断通过误写为全域不可行。见 [编辑状态](docs/r33-editorial-decision.md)。


## R-20261025-r34：冻结主实验全分片重验与分析

- 复现：`r34_analyze.py` 对 `formal_main_v1` 全部 1800 分片重验归档与内容哈希，并从完整分片重新导出逐单元指标与检查点逐项一致（`full_archives_verified=true`）；`complete.json` 为 `COMPLETED-AUTHOR-AUDITED`（作者侧逐单元核算审计）。
- 测试：内核 13 项、动态/审计 15 项、冻结/断点 3 项、分析器 4 项，2026-10-25 全部通过。
- 过程记录：首次分析因归档 `sort_keys=True` 使 comparisons 键序（字典序）与检查点行序（运行时插入序）不一致而断言失败；逐对比值核对完全一致后仅修分析器对齐方式（按对比名对齐，`r34_analyze.py` 不在冻结源码清单），重跑通过并绑定修复后哈希（`analysis.json`）。冻结协议、归档与 R33 及更早文件未改动。
- 状态：`REVISE-UNDETERMINED`；无独立对抗审查，主对比 18/18 正的结论限于声明合成域。见 [编辑状态](docs/r34-editorial-decision.md)。
