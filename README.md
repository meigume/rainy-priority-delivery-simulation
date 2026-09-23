# 雨天优先插单最小仿真

## 这个项目解决什么问题

**雨天外卖爆单时，平台想卖"付费优先送达"：顾客 C 多付一笔优先费，
把 C 的订单插进忙碌骑手 A 正在配送的订单 B 之前，让 C 先送到。**
这个机制听起来简单，但有一个必须回答的问题，也是本项目从头到尾
追着问的核心：

> **C 能否获得真实提速，同时不把超出承诺的延误风险转嫁给 B，
> 也不把未被记录的额外压力转嫁给骑手 A？**

本项目用**从最简单情景开始、逐版本增加机制、全程可复现可审查**的
模拟链回答它：每个版本只加一个机制（随机路况 → 平台选择 → MC 预测
→ 系统流 → 骑手负担 → 报酬制度 → 动态 ETA → 备餐 → 降雨弹性 →
合单 → 定价 → 路网 → 插入窗口 → 事件触发重估），每个版本都经过
"自检 → 独立复现审查 → 对抗扫描 → 编辑裁决"，旧结论从不改写。

**到目前为止的核心答案（全部为合成域内的 [O] 证据，不构成真实
平台主张）：**

- 单元层面，插单几何可行、MC 预测能修好准入的乐观偏差（216/216）；
- 系统层面，可行带很窄且统计钉稳：**低载世界没有值得卖的提速
  （"提速不值"占拒绝的 49%），高载世界没有可以给的风险余量
  （B 风险约束占 40%）**——"约束过滤决定一切"；
- 平台层面，在 [S] 补偿参数下付费优先结构性不赚钱（B 补偿失衡），
  与机制无关；
- 路网（RGG）让插单更难但方向稳健；R15 的事件触发重估第一次在
  最难的雨天高峰打赢基线（C 提速 +4.4~+12.7 分钟、跨 3 seed），
  但它是单图现象、B 风险未守住、对超时参数极度敏感；
- 近距分析揭示：低载的瓶颈是"价值差 1 分钟"（近失，可救），高载的
  瓶颈是"风险必爆"（远失，不可救）。

**版本归档**：每个版本的完整交付物（代码 + 结果 + 文档）按版本整理在
`versions/<版本>/` 下（副本，工作区文件原位不动）——浏览版本请进归档目录。

**研究纪律**：共同随机数对照、版本等价链（R14(W=0)==R13、
R15(T=0)==R13 等）、证据标签 [F]/[A]/[S]/[O] 永不悬浮、失败案例
全部保留。所有版本代码 + 结果 + 审查记录在此仓库，可逐条复现。

---

> **版本状态**：V1（`priority_simulation.py`，无空间 B/C 队列插入检查器）已标记为
> **历史版本**。其裁决 `REVISE-UNDETERMINED` 保持为历史记录（见
> `docs/v1-editorial-decision.md`）；V1 的代码与结果未改动，但其候选点不构成
> 空间插单可行性证据。**研究蓝图 R0–R7 已全部完成，优化阶段进行中
> （R8 动态 ETA、R9 备餐时间、R10 需求/供给弹性、R11 合单、R12 定价、R13 路网、R13-B 路网临界性重读、R14 插入窗口、R15 事件触发重估、R16 进池资格、R17 顾客耐心、R18 真实街网拓扑、R19 日内双峰需求、R20 供给日内波动、R21 峰期临时运力、R22 骑手接受行为、R23 匹配时机规则、R18B-ext 跨图稳健性、R24 前瞻性等待、R25 负载感知预测器、R26 需求前瞻负载预测、R27 剩余时间加权负载）**：R0 确定性几何、R1 随机路况、R2 平台
> 选择、R3 MC 预测、R4 空间系统流、V5 可行域边界图、V4 统计钉稳、
> R6 骑手负担与拒绝权、R7 报酬与制度、R8 动态 ETA、R9 备餐时间、
> R10 需求/供给弹性、R11 合单机制、R12 价格内生化、R13 路网、
> R13-B 路网临界性重读、R14 插入窗口、R15 事件触发重估、R16 进池资格、R17 顾客耐心、R18 真实街网拓扑、R19 日内双峰需求、R20 供给日内波动、R21 峰期临时运力、R22 骑手接受行为、R23 匹配时机规则、R18B-ext 跨图稳健性、R24 前瞻性等待、R25 负载感知预测器、R26 需求前瞻负载预测、R27 剩余时间加权负载
> （裁决均 `ACCEPT-FEASIBLE` 限定句，`docs/r13-editorial-decision.md` /
> `docs/r13b-editorial-decision.md` / `docs/r14-editorial-decision.md` /
> `docs/r15-editorial-decision.md` / `docs/r16-editorial-decision.md` / `docs/r17-editorial-decision.md` / `docs/r18-editorial-decision.md` / `docs/r19-editorial-decision.md` / `docs/r20-editorial-decision.md` / `docs/r21-editorial-decision.md` / `docs/r22-editorial-decision.md` / `docs/r23-editorial-decision.md` / `docs/r18b-ext-editorial-decision.md` / `docs/r24-editorial-decision.md` / `docs/r25-editorial-decision.md` / `docs/r26-editorial-decision.md` / `docs/r27-editorial-decision.md`），
> 外加 V2 随机 + 选择的空间单元（`docs/v2-editorial-decision.md`）。
> 研究登记表：`PUBLICATIONS.md` / `REVIEWS.md` / `CURRENT_SOLUTION.md`。
>
> **综合研究报告**：R0–R27 完整证据链的叙述性综述见
> `docs/RESEARCH_REPORT.md`（L1 综合卡片，导航至各版本裁决与归档）。

## R23：匹配时机规则（自适应停止是"用性能换稳定"，还输了）

R23 借"何时匹配"代价平衡思想，把固定超时换成自适应停止（saving 不再
增长即停；stop_eps=inf 与 R22 逐订单等价，复现审查强制检查）。
结果：**自适应停止是近视的**——high_peak（radial）插入率 17.2% →
3.4%、B 风险 19.4% → 38.7%、提速 +19.1 → -2.7 分钟（眼前无改善≠
未来无机会，世界非平稳）；**R15 的 T 混沌其实已被 R17 的顾客耐心
自然压平**（有耐心时固定 T 的 T=4/6/8 全同）——R23 修的是一个已
不存在的病，还带来了新伤。匹配时机的正确方向是前瞻性等待（预测
未来候选），而非眼前边际。

```powershell
python .23_matching_timing.py --self-check
python .23_matching_timing.py --stop-eps 0 --csv .23_results.csv > .23_results.json
python .23_reproduction_review.py .23_matching_timing.py
python .23_adversarial_sweep.py
```

## R24：前瞻性等待（预测未来骑手释放——B 风险稳健下降，提速 seed 敏感）

R24 在 R23 自适应停止上加**前瞻预测器**（几何启发式）：C 在等待池
中每次重估时，若眼前 saving 不增长，预测"未来 FORE_LOOKAHEAD 分钟
内是否有骑手释放且顺路经过 C 邻域"；预测有 → 继续等待（保留未来
插入期权），预测无 → 立即放弃（predictor_enabled=False 与 R23
stop_eps=0 逐订单等价，复现审查强制检查）。结果：**前瞻等待稳健
降低 B 风险**——high_peak 下 B 风险 38.7% → 27.4%（-11.3pp），跨
3 seed 全部低于关闭基线（0.153/0.018/0.029 vs 0.387），对所有
lookahead（2/4/6/12）与邻域半径（1/2/3 km）成立（缓解而非转嫁）；
**但 C 提速转正是单 seed 现象**（主 seed +16.1 分钟 vs 关闭 -2.7，
3-seed 稳定性仅 1/3 正）——R23 的"匹配时机应前瞻"方向在 B 风险
维度被验证，提速维度图/seed 敏感；**低载世界预测器有害**（low_offpeak
未兑现 100%、取消 6 vs 2）。负载感知预测器（低载关闭）列入 R25 候选。

```powershell
python r24_forward_waiting.py --self-check
python r24_forward_waiting.py --csv r24_results.csv --json r24_results.json
python r24_forward_waiting.py --no-predictor --json r24_results_nopred.json
python r24_reproduction_review.py
python r24_adversarial_sweep.py
```

## R25：负载感知预测器（低载关闭——修 R24 的低载代价）

R24 前瞻性等待的低载代价：低载世界没骑手可等，预测器却让 C 白等
（low_offpeak 未兑现 100%、取消 6 vs 2）。R25 加**负载感知**：预测器
触发前先查当前负载 `load = 在途订单数/在线骑手数`，`load >=
PRED_MIN_LOAD`（默认 1.0）才开启预测器，低载关闭（走 R23 及时放弃；
pred_min_load=0 == R24 恒开、pred_min_load=inf == R24(False) == R23
逐订单等价，复现审查强制检查）。结果：**低载代价精确消除**（low_
offpeak/low_peak/medium_offpeak 的 R25 与 R23 基线逐值相同——未兑现
100%→0、无白等、提速恢复）；**高载收益完整保留**（high_peak 的 R25
与 R24 逐值相同——提速 +16.11、B 风险 0.274、插入 17.2%）；**阈值
1.0 是甜点**（0.5 太低仍白等、1.5/2.0 伤高载）。提速正效应仍 seed
敏感（继承 R24）。

```powershell
python r25_load_aware.py --self-check
python r25_load_aware.py --csv r25_results.csv --json r25_results.json
python r25_load_aware.py --pred-min-load 999999 --json r25_results_inf.json
python r25_reproduction_review.py
python r25_adversarial_sweep.py
```

## R26：需求前瞻负载预测（预测未来负载——大世界 high_offpeak 收益，配置敏感）

R25 负载感知用当前快照判断预测器开关，不知道未来是涨是跌。R26
用模型内**确定性已知的需求曲线 λ(t)** 投影未来负载（存量视角，
与 R25 同量纲）：`load_future = (当前在途 + λ(now+L/2)×L) / online(now+L)`，
预测器开启条件变成"当前负载 **或** 未来负载 >= 阈值"（la=0 == R25、
min_load=0 == R24、min_load=inf 且 la=0 == R23 三环等价锚点逐订单
成立）。结果：**大世界配置 high_offpeak 收益明确**——提速 -0.56 →
+0.86（从负转正）、B 风险 0.098 → 0.078、平台利润 -10 → 0（不再
亏损）；**但效果配置敏感**——小世界下 high_offpeak 收益不稳健且
high_peak 有代价（提速Δ=-4.24）；**低谷边缘小代价**（low_peak/
medium_offpeak 各多白等 1 次）。开发期修正：投影量纲流量→存量。

```powershell
python r26_future_load.py --self-check
python r26_future_load.py --csv r26_results.csv --json r26_results.json
python r26_future_load.py --load-lookahead 0 --json r26_results_la0.json
python r26_reproduction_review.py
python r26_adversarial_sweep.py
```

## R27：剩余时间加权负载（负载从"数订单"改为"算剩余时间"）

R25/R26 的负载是"在途订单数/在线骑手"——把每个在途订单当一样重。
但两个骑手：一个刚出发（剩余时间长）、一个马上送完（剩余时间短），
在途数相同、真实忙碌度完全不同。R27 把负载改为**按骑手剩余时间
加权**：`load = Σ(在线骑手 legs 剩余配送时间) / 在线骑手`（weight_
mode="time"；"count" 退化为在途/在线 == R25/R26 原样，weight_mode=
"count" 且 load_lookahead=0 == R25 逐订单等价，复现审查强制检查）。
结果：**medium_peak/low_offpeak 有真实收益**（大世界 medium_peak
提速 +0.79 → +1.74、B 风险 0.024 → 0.012；low_offpeak 提速 -1.78 →
-1.01）——time 负载区分"刚出发 vs 马上送完"的骑手，预测器开关更准；
**跨阈值/跨前瞻稳健**（对抗下 medium_peak 的 time 优势在所有阈值与
前瞻成立）；**但 3-seed 下提速 1/3 变差、high_offpeak/low_peak 有
代价**（high_offpeak 抵消 R26 需求前瞻收益、low_peak 变差）。确认
R23-R27 系统模式：**B 风险维度稳健、提速维度 seed 敏感**。

```powershell
python r27_time_weighted.py --self-check
python r27_time_weighted.py --csv r27_results.csv --json r27_results.json
python r27_time_weighted.py --weight-mode count --json r27_results_count.json
python r27_reproduction_review.py
python r27_adversarial_sweep.py
```

## R22：骑手接受行为（会为钱拒绝吗——默认不会，时薪 60 元以上全拒）

R22 给骑手 A 加收入敏感接单意愿（接受当且仅当 优先费分成 + 绕行
补偿 ≥ 机会成本 × 绕行分钟；opp_cost=0 与 R21 逐订单等价，复现
审查强制检查）。结果：**默认补偿（时薪 ~24 元）下收入约束从不绑定**
——A 永远愿意接；**收入拒绝是悬崖**——时薪 ~60 元（opp=1.0）时 A
拒绝所有插单（split=0.3 时插入率 17%→0%，跨 3 seed，阈值在 0.8–1.0
无中间带）；**增援救不了收入拒绝**（行为约束与运力无关）；被拒的 C
预测提速 11.8 分钟（有价值候选被"钱不够"拦下）。第二层人本边界
变成显式经济计算：当前 [S] 补偿恰好覆盖到 ~48 元/时。

```powershell
python .
22_rider_income.py --self-check
python .
22_rider_income.py --opp-cost 0.4 --csv .
22_results.csv > .
22_results.json
python .
22_reproduction_review.py .
22_rider_income.py
python .
22_adversarial_sweep.py
```

## R21：峰期临时运力（救了 B，却杀了付费优先的生意）

R21 补上 R20 的开放问题：需求峰窗口引入临时骑手（加班/众包扩容，
temp_a=0 与 R20 逐订单等价，复现审查强制检查）。结果：**增援剂量-
反应地把 worst-case B 风险压到地板**——high_peak（radial）3 seed：
固定供给 36% → temp=0.5 13% → temp=1.0 7%；同相 41% → 7%；滞后
50% → 11%（3/3 稳健）；平台亏损 -154 → -37。**但插入率同步蒸发
（28→7%）**——增援消除拥挤，而拥挤是"付费优先"价值的存在前提：
平台不可能既让 B 零风险又让 C 付钱插队（救 B 与救生意是同一硬币
两面）。增援效果对窗口宽度稳健。

```powershell
python .
21_surge_capacity.py --self-check
python .
21_surge_capacity.py --temp-a 0.5 --csv .
21_results.csv > .
21_results.json
python .
21_reproduction_review.py .
21_surge_capacity.py
python .
21_adversarial_sweep.py
```

## R20：供给日内波动（现实里骑手上下班，反而更糟）

R20 让可用骑手数也日内波动（N(t)=round(n×s(t))，均值 1，可滞后；
supply_a=0 与 R19 逐订单等价，复现审查强制检查）。结果：**供给波动
（无论同相或滞后）系统性恶化 worst-case 的 B 风险**——high_peak
（radial）3 seed：固定 36% → 同相 41%（+5pp）→ 滞后 30 分 50%
（+14pp）；需求恒定时同样有害（+20pp）。[F]"骑手响应慢"假设得到
支持：滞后让峰期在线只剩 1–2 个骑手 → B 链爆炸。三个结构维度合力：
R18 的拓扑优势（radial 36%）被需求双峰（+13pp）与供给滞后（+14pp）
推回 50% 以上——**结构差距三维度（拓扑/需求/供给）已补齐，现实
结构叠加对"不转嫁 B 风险"不乐观**。

```powershell
python .
20_supply_rhythm.py --self-check
python .
20_supply_rhythm.py --supply-a 2 --csv .
20_results.csv > .
20_results.json
python .
20_reproduction_review.py .
20_supply_rhythm.py
python .
20_adversarial_sweep.py
```

## R19：日内双峰需求（需求集中被拓扑调制）

R19 把恒定 λ 升级为非齐次泊松双峰（午/晚两峰，借 [F] 美团双峰结构；
平均强度守恒、thinning 抽样，peak_a=0 与 R17 逐订单等价，复现审查
强制检查）。结果：**需求集中的效应是拓扑调制的**——high_peak 双峰
vs 恒定（3 seed）：radial 的 B 风险 23%→36%（3/3 上升，+13pp）、
rgg 63%→61%（持平）、grid 76%→76%（持平）；medium_peak（radial）
插入率 3/3 上升（峰期订单密 → 更多插入候选）。**R18"拓扑压 B 风险"
的优势被需求集中部分抵消**——结构维度交互调制，非独立。诚实记录
两个未成立测试（单 seed a/σ 扫描轨迹混沌、峰位扰动无效）。

```powershell
python .
19_daily_demand.py --self-check
python .
19_daily_demand.py --peak-a 2 --csv .
19_results.csv > .
19_results.json
python .
19_reproduction_review.py .
19_daily_demand.py
python .
19_adversarial_sweep.py
```

## R18：真实街网拓扑（拓扑决定 B 风险基线）

R18 给模拟加两个真实风格的路网：曼哈顿式网格（grid）和放射状
（radial，中心枢纽 + 环线），接口不变只换"城市"（topo="rgg" 与
R17 逐订单等价，复现审查强制检查）。结果：**拓扑直接决定 B 风险
基线**——无取消下 high_peak 的 B 风险跨 3 seed：radial（强枢纽，
基尼 0.827）**24–40%** vs rgg 68–80% vs grid（平滑）76–83%；
radial 的 C 提速 +5.9~+16.7 分钟、平台亏损 -40~-164（rgg
-360~-435）——**枢纽是"稳定器"不是"脆弱点"**，修正 R13-B 的
潜在误读；方法学修正：判断枢纽用介数基尼（效率攻击区分不了强
枢纽）；grid 最差（插入 0–4%、提速为负）。

```powershell
python .
18_street_network.py --self-check
python .
18_street_network.py --topo radial --csv .
18_results.csv > .
18_results.json
python .
18_reproduction_review.py .
18_street_network.py
python .
18_adversarial_sweep.py
```

## R17：顾客耐心与取消（现实行为补丁）

R17 补上"现实里顾客不会干等"的行为差距：池中 C 等待超过 PATIENCE
分钟就取消订单（timeout=0==R13、elig=False==R15、P>=T==R16 三条
逐订单等价，复现审查强制检查）。结果：**取消率 70–97% 跨 3 seed
稳定**——等待换提速在真实顾客行为下不成立；取消让系统变松（幸存
C 提速 +36~+166 分钟、B 风险降、平台少亏），但这是用 80–97% 的
付费顾客流失换来的；损失分解：off-peak 取消的是无望候选（预测
提速为负）、high_peak 取消的是有价值候选（+52 分钟）——付费意愿
最高的顾客在最需要优先的天气里走掉了。

```powershell
python .
17_customer_patience.py --self-check
python .
17_customer_patience.py --patience 4 --timeout 6 --csv .
17_results.csv > .
17_results.json
python .
17_reproduction_review.py .
17_customer_patience.py
python .
17_adversarial_sweep.py
```

## R16：进池资格（两个药方都验证完了）

R16 修 R15 的两个弱点：① 进池资格——只有"有候选但没过约束"的 C
进池，no_candidate 当场放弃（timeout=0==R13、elig=False==R15 逐
订单等价，复现审查强制检查）；② delta 微调扫描。结果：**资格过滤是
中性偏弱规则**（27 格点中 9/27 更优、无系统性收益，放弃 low_peak
的 no_candidate 救援机会 3 seed 共 4 例救 2 例）；**delta 微调被
证伪**（跨 seed 逐项相同——低载首评预测提速均值为负 -7.7 分钟，松
门槛够不到任何订单，"近失"只在等待后存在）；high_peak 的 R15 救援
对资格过滤同样脆弱（T=6：+11.0→+0.8）。

```powershell
python .
16_pool_eligibility.py --self-check
python .
16_pool_eligibility.py --timeout 6 --csv .
16_results.csv > .
16_results.json
python .
16_reproduction_review.py .
16_pool_eligibility.py
python .
16_adversarial_sweep.py
```

## R15：事件触发重估（等对时机）

R15 把 R14 的"固定窗口"换成"事件触发"：C 插单失败进等待池，每次
骑手链变化就按 FIFO 重估整个池，捕捉"恰好有骑手路过"的瞬间；
WAIT_TIMEOUT 超时后指派（timeout=0 == R13 逐订单等价，复现审查
强制检查）。结果：**第一次在 worst-case 打赢 R13**——high_peak ×
T∈{6,8} 的 C 净提速跨 3 seed 全正（+4.4 ~ +12.7 分钟，主图插单率
30.4% vs 4.3%）。但四条边界：正效果是单图现象（换 3 图全翻负
-14 ~ -40 分钟，协议外）；B 风险 2/3 seed 反而上升；T 参数混沌
（T=4 -20 → T=6 +11 → T=10 -20）；低载世界全体交税。近距分析
（还 R13-B 的债）：low_peak 的 c_saving 是近失（0.94 分钟贴门槛）、
high_peak 的 b_risk 是远失（风险 1.0 vs 阈值 0.1，提速却 62 分钟）。

```powershell
python .\r15_event_reeval.py --self-check
python .\r15_event_reeval.py --timeout 6 --csv .\r15_results.csv > .\r15_results.json
python .\r15_reproduction_review.py .\r15_event_reeval.py
python .\r15_adversarial_sweep.py
```

## R14：插入窗口（市场厚度试验）

R14 借"市场厚度"（MSOM 2024 [F]）思想：C 插单失败后不立即放弃，等
INSERT_WINDOW 分钟再评估一次（W=0 == R13 逐订单等价，复现审查强制
检查）。结果总体是**阴性**：等待给所有 C 上了"等待税"——6 情景 ×
W=4 中 C 净提速 4/6 为负（high_peak -16.4 分钟），跨 3 seed 7/9 为
负；c_saving 拒单数几乎不变（窗口没救回"提速不值"）。唯一稳健
例外：medium_peak × W=2（B 风险跨 seed 3/3 下降、提速均值 0.93 →
3.16 分钟）。负载交互：关闭降雨需求弹性后 high_peak × W=4 反而
+12.4 分钟——**窗口在不挤的世界有用、在挤的世界有害，而雨天恰是
挤的世界**。

```powershell
python .\r14_insertion_window.py --self-check
python .\r14_insertion_window.py --window 4 --csv .\r14_results.csv > .\r14_results.json
python .\r14_reproduction_review.py .\r14_insertion_window.py
python .\r14_adversarial_sweep.py
```

## R13-B：路网临界性重读（纯重读，不跑新配送模拟）

R13-B 把 R13 的旧数据重读一遍 + 在网络层做关键节点攻击（借电网蓄意
攻击与路网渗流文献的方法）：**卡住插单的不是"没顺路"**——96 个 C
订单中 no_candidate 仅 9.4%，c_saving（提速不足）49.0%、b_risk
（B 无余量）39.6%；RGG 图族枢纽结构"弱-中"（连通分量敏感、效率弱、
密度依赖）；**协议观察**：_derived 派生 key 未拼 seed → R13 全部
情景 × 多 seed 共用单一路网（graph_seed 1047512493），派生流跨
seed 相同（CRN 不受影响）；换图重跑（协议外变体）显示插单塌缩
方向跨图稳健（0–10.5%，均值 1.8%），R13 主图偏保守。

```powershell
python .\r13b_network_criticality.py --self-check
python .\r13b_network_criticality.py --csv .\r13b_results.csv > .\r13b_results.json
python .\r13b_reproduction_review.py
python .\r13b_adversarial_sweep.py
```

## R13：路网（随机几何图）

R13 把欧氏直线升级为随机几何图路网：40 节点撒点、距离 < 1.6 km 连边、
最短路径距离；商家/顾客/骑手落在节点上。图自检与独立重算通过。

```powershell
python .
13_road_network.py --self-check
python .
13_road_network.py --csv .
13_results.csv > .
13_results.json
python .
13_reproduction_review.py .
13_road_network.py
```

核心结论：**路网下插单明显变难**——大多情景插单率归零（欧氏 6–14%
→ 路网 0–5%，图绕行增量被 B 风险约束放大）；节点离散化压短平均
距离（绝对量级不可与 R12 直接对比）；介数"插单热点"假说证据不足
（0–1 插单/情景）。

## R12：价格内生化（四步清单收官）

R12 把优先费变成平台可以转的旋钮：费越贵申请的人越少（需求曲线
`p = 0.20 × (5/fee)^e`）；平台利润 = 优先费收入 − 绕行补偿 − B 迟到
补偿。fee=5 必须与 R11 逐订单一致。

```powershell
python .
12_pricing.py --self-check
python .
12_pricing.py --csv .
12_results.csv > .
12_results.json
python .
12_reproduction_review.py .
12_pricing.py
```

默认 `fee=5`、`elasticity=1.0`；复现审查 3 seed × 6 情景（fee=5 ==
R11 + 需求曲线/利润重算）。核心结论：**平台增量利润在 fee 2.5–20、
弹性 0.5–2 下几乎处处为负**——根因不是优先费太低，是**补偿结构
失衡**（B 补偿 10 元 × 海量 B vs 优先费 20 元 × 少数插单；弹性关闭
仍亏 -87 至 -93 元）；需求弹性越高利润越差。"付费优先"在 [S] 补偿
参数下结构性不赚钱——修复是制度设计问题，不是参数扫描。

## R11：合单机制

R11 把单次插单升级为 FIFO 合单：在途 A（带 B）可连续接收最多
NC_MAX 个付费 C，先接入先送；插入位置 = 链中 B 段之前。NC_MAX=1
必须与 R10 逐订单一致。

```powershell
python .
11_batching.py --self-check
python .
11_batching.py --csv .
11_results.csv > .
11_results.json
python .
11_reproduction_review.py .
11_batching.py
```

默认 `nc-max=2`；复现审查 3 seed × 6 情景（NC=1 == R10 + 合单/等餐
重算）。核心结论：**合单（第二付费 C 接入）几乎从不发生**——30 个
情景-seed 组合仅 1 例（B 风险约束 + 送餐窗口双重过滤）；NC=1/2 结果
相同；与 R7"抢单市场为空"同构——**约束过滤决定一切**。

## R10：雨天需求/供给弹性

R10 给负载加两条会动的轴：需求弹性（λ_eff = λ × (1 + 需求弹性 × 雨强)，
可正可负——雨天订单变多还是变少）与供给弹性（N_eff = N × (1 − 供给
弹性 × 雨强)，雨天骑手变少）。双零弹性必须与 R9 逐订单一致。

```powershell
python .
10_rain_elasticity.py --self-check
python .
10_rain_elasticity.py --csv .
10_results.csv > .
10_results.json
python .
10_reproduction_review.py .
10_rain_elasticity.py
```

默认 `demand-rain=0.5`、`supply-rain=0.3`；复现审查 3 seed × 6 情景
（双零 == R9 + 弹性/等餐重算）；网格见 `r10_grid.csv`。核心结论：
**可行域随弹性组合单调移动**——需求升+供给降（现实常见）压到最少
且 1% 全灭（B 风险 38%–51%），需求降反而新增 low_peak/medium_peak
的 1% 格点；真实需求/供给弹性无公开数据，这是整个研究最关键的外部
不确定参数。

## R9：备餐时间

R9 只加一个机制：订单到达后经过 `prep_time`（[S]：U(0, PREP_MAX)，
独立派生流）餐才可取；骑手到商家若餐未好则等待。等餐计入骑手链、
插单预测与动态 ETA。PREP_MAX=0 必须与 R8 逐订单一致（等价铁证）。

```powershell
python .
9_prep_time.py --self-check
python .
9_prep_time.py --csv .
9_results.csv > .
9_results.json
python .
9_reproduction_review.py .
9_prep_time.py
```

默认 `prep-max=5`、动态 ETA；复现审查 3 seed × 6 情景（PREP=0 == R8
+ 等餐/承诺重算）；网格见 `r9_grid.csv`。核心结论：**备餐时间被骑手
赶路大量吸收**（PREP=10 时平均等餐仅 0.5–2 分钟）；**备餐是双刃剑**
——适度（5 分钟）新增高雨非峰 1% 可行格点（插单相对价值上升），过度
（10 分钟）摧毁全部 1% 可达；备餐×峰期放大 B 风险（high_peak
6.8%→11.4%）与承诺推迟。

## R8：动态 ETA（承诺体系改革）

R8 只改一个机制：承诺从"派单时冻结"（frozen，= R6）改为"骑手链
变化即重估"（dynamic）——每当新订单追加或插单，平台重新计算链上
所有未完成 B 的 ETA。代价指标：承诺被推迟的次数与分钟（承诺稳定性）。

```powershell
python .\r8_dynamic_eta.py --self-check
python .\r8_dynamic_eta.py --csv .\r8_results.csv > .\r8_results.json
python .\r8_reproduction_review.py .\r8_dynamic_eta.py
```

默认 CAP=20、`eta-mode=dynamic`；复现审查 3 seed × 6 情景（frozen
与 R6 逐订单一致 + 承诺指标重算）；网格见 `r8_grid.csv`。核心结论：
**B 违约率从 frozen 的 2%–41% 降到 dynamic 的 0%–6.8%，并出现整个
研究链上第一个 alpha=1% 可达格点**（medium_offpeak 非峰）；代价为
承诺稳定性（每 B 订单平均推迟 0.5–8.6 分钟，峰期最重）；峰期仍
不可达（medium_peak 2.3%、high_peak 6.8%）。

## R7：报酬与制度比较（蓝图收官）

R7 在 R6 世界上加入报酬结算（[S] 参数：基础费 5 元/单、里程费 2 元/km、
绕行补偿 3 元/km、优先费 5 元 A 分 60%、B 迟到补偿 10 元、成本 1 元/km），
比较三种制度：**dispatch**（平台选系统增量最小）/ **grab**（骑手选
自己收益最大）/ **ban**（禁止插单）。

```powershell
python .\r7_compensation_institutions.py --self-check
python .\r7_compensation_institutions.py --csv .\r7_results.csv > .\r7_results.json
python .\r7_reproduction_review.py .\r7_compensation_institutions.py
python .\r7_adversarial_sweep.py
```

默认 CAP=20、`alpha=10%`、`delta=1.0`；复现审查 3 seed × 6 情景
（dispatch 与 R6 逐订单一致 + 结算逐订单重算）；对抗网格 162 格点
（6 情景 × 3 制度 × alpha × CAP）写入 `r7_adversarial_results.csv`。
核心结论：**骑手时薪 25.6–46.1 元/小时、插单贡献仅 +1.5%–6%**；
**平台增量利润 21/54 格点为负**（优先费 5 元盖不住 12 元绕行补偿 +
B 补偿）；**dispatch 与 grab 无差异**（合格候选均数 0.08–0.18，
约束过滤决定一切）；系统总配送时间 Δ ±1.7 分钟。

## R6：骑手负担与拒绝权

R6 给 R4 加两个机制：**负担记账**（每骑手累计 km/分钟；每次插单记录
A 的绕行增量与 B 推迟）与**拒绝权**（A 在期望绕行时间超过
A_DETOUR_CAP 时拒绝；全拒则 C 回退）。CAP=∞（永不拒绝）必须与 R4
逐订单一致（版本等价铁证）。

```powershell
python .\r6_rider_burden.py --self-check
python .\r6_rider_burden.py --csv .\r6_results.csv > .\r6_results.json
python .\r6_reproduction_review.py .\r6_rider_burden.py
python .\r6_adversarial_sweep.py
```

默认 CAP=20、12 骑手、λ 非峰 0.2/峰 0.4、`slack=10`、`alpha=10%`、
`delta=1.0`；复现审查 3 seed × 6 情景（CAP=∞ 与 R4 一致 + 负担重算）；
对抗网格 90 格点（6 情景 × CAP{5,10,15,20,∞} × alpha）写入
`r6_adversarial_results.csv`。核心结论：**A 的插单负担首次量化
（p50：3.3–4.5 km、9.7–16.7 分/次）；拒绝权实质性——CAP=10 分钟时
插单率降为 0**（候选 A 的绕行负担普遍超阈值）；可行格点 7/90；
负担–拒绝权衡无免费区间。

## V4：重复模拟与置信区间

V4 是统计层（不改模型，复用 R4）：8 个关键格点 × **200 组共同随机
seed**，报告 B 风险 95% 单侧 Wilson 上界与 C 提速 pooled 分位数；
判定"统计钉稳的可行"= 插单发生且上界 ≤ alpha 且 p5 ≥ delta。

```powershell
python .\v4_confidence_analysis.py --seeds 200   # → v4_ci_results.csv
```

核心结论：**4/8 格点统计钉稳**（中雨 a=5%/10%、大雨 a=10%、低雨
a=5%）；**alpha=1% 系统层不可达**（B 风险上界 3.99%–6.43% >> 1%，
多为基准承诺崩溃）；窄带右边界陡峭（λ 0.2→0.3 上界 3.99%→7.37%）；
**修正 V5 的"低雨无价值"误判**（200 seed 下低雨格点钉稳可行）。

## V5：可行域边界图

V5 不改模型（复用 R4），把系统负载作为横轴画出完整边界图：432 格点
（6 情景 × λ 八档 × alpha{1%,5%,10%} × delta{0.5,1,2}），每格点分类为
可行且兑现 / 准入但低兑现 / 拒绝插单 / B 风险失控。

```powershell
python .\r5_frontier_map.py            # 主扫描 → r5_frontier_map.csv + 边界表
python .\r5_frontier_map.py --stability  # 关键格点 3-seed 分类复核
```

核心结论：**可行域是一条窄带**——3-seed 多数类仅 14/432 格点可行
（负载率 0.44–0.66、alpha≥5%、中高雨、delta≤1 分钟）；三层结构
（轻载插单无价值 / 中载可行带 / 重载承诺崩溃）跨 seed 稳定；
**单 seed 下 63.9% 格点分类漂移**——精确边界需 V4 多 seed 置信上界；
低雨无可行格点（价值窗口不在风平浪静时）；B 风险失控占多数类 73.6%，
多为 baseline 承诺崩溃而非插单所致。

## R4：空间系统流

R4 是蓝图里唯一的大跳：把单元模型升级为系统层——订单按泊松流到达、
12 名骑手在平面城市中取餐/送餐/空闲、优先订单 C 到达时按 MC 预测
评估是否插入"在途送 B"的骑手。基准与处理共享同一批订单（订单级
CRN）；分配由系统状态决定（插单可改变后续分配，这是被测量的连锁代价）。

```powershell
python .\r4_system_simulation.py --self-check
python .\r4_system_simulation.py --csv .\r4_results.csv > .\r4_results.json
python .\r4_reproduction_review.py .\r4_system_simulation.py
python .\r4_adversarial_sweep.py
```

默认 12 骑手、λ 非峰 0.2/峰 0.4、`slack=10`、`alpha=10%`、`delta=1.0`、
插单 MC `M=100`；复现审查 3 seed × 6 情景（订单生成重放 + 到达链重算 +
MC 插单协议重放）；对抗网格 54 格点 + 24 行负载敏感性写入
`r4_adversarial_results.csv` / `r4_load_sensitivity.csv`。核心结论：
系统层存在可行格点（6/54，非峰期、alpha≥5%），但 **C 提速中位数仅
1.55 分钟**（单元层 5–14 分钟，对照不同导致量级缩水）；**插单价值随
负载上升**（重载时 C 快 12–19 分且系统总配送时间下降——拥堵泄压阀）；
**系统级 B 风险方向混合**（18 降/18 升/18 持平）；基准 B 风险随负载
升至 2%–79%（ETA 承诺被订单链推迟，承诺体系重载下崩溃）。

## R3：蒙特卡洛预测单元

R3 只换 R2 的一个机制：准入预测从"期望时间（B 风险 0/1）"换成
**决策前 M 次抽样**——对每个候选预演 200 次雨天运气，估计
`P(T_B > ETA + SLACK)` 与期望 C 提速；实际运行用**独立**的实际乘数
（预测与实测真正分离）。

```powershell
python .\r3_mc_prediction_unit.py --self-check
python .\r3_mc_prediction_unit.py --csv .\r3_results.csv > .\r3_results.json
python .\r3_reproduction_review.py .\r3_mc_prediction_unit.py
python .\r3_adversarial_sweep.py
```

默认每情景 240 单元、2 个候选、`M=200`、`slack=10`、`alpha=10%`、
`delta=1.0`；复现审查 3 seed × 6 情景（MC 抽样协议独立重放 + 与 R2
主随机流交叉验证）；对抗网格 216 格点 × R2/R3 对比写入
`r3_adversarial_results.csv`。核心结论：**216/216 格点全部可行——
期望预测失败的 33 个 alpha=1% 大雨格点全部被 MC 预测修好且 0 误伤**；
预测校准不再系统性乐观；代价为准入率下降（更保守）。

## R2：平台选择单元

R2 只给 R1 加一个新机制：候选 A 从 1 个变为 2–3 个，平台在合格候选
（预测 B 风险≤alpha 且 C 节省≥delta）中选**预测系统增量配送时间最小**
者；无合格候选则 C 回退基准。与 V2 的 n_candidates=k 规格等价。

```powershell
python .\r2_selection_unit.py --self-check
python .\r2_selection_unit.py --csv .\r2_results.csv > .\r2_results.json
python .\r2_reproduction_review.py .\r2_selection_unit.py
python .\r2_adversarial_sweep.py
```

默认每情景 240 单元、2 个候选 A、`slack=10`、`alpha=10%`、`delta=1.0`；
复现审查 3 seed × 6 情景（与 V2 n=2 逐单元交叉验证 + 与 R1 n=1 等价
对比）；对抗网格 216 格点 × n=1/2/3 归因写入 `r2_adversarial_results.csv`。
核心结论：**平台选择整体压低而非推高 B 实际破线率**（84↓/33↑/99→，
下降集中高风险区如 high_peak slack=5 从 18.2%→7.9%）；可分离性被
弱化为"准入面效应"（delta 经合格集合渗入 B 侧，15/72 组变化）。

## R1：随机路况单元

R1 只给 R0 加一个新机制：每段路的旅行时间乘以随机雨天乘数
`m(u)=1+s*(0.55+0.45u)`（基准/处理共用同一批乘数，CRN）；仍为单 A
（无平台选择）。预测用期望乘数（准入），实际用随机乘数（结果）——
“未兑现”第一次出现。

```powershell
python .\r1_stochastic_unit.py --self-check
python .\r1_stochastic_unit.py --csv .\r1_results.csv > .\r1_results.json
python .\r1_reproduction_review.py .\r1_stochastic_unit.py
python .\r1_adversarial_sweep.py
```

默认每情景 240 单元、`slack=10` 分钟、`alpha=10%`、`delta=1.0`；
复现审查 3 seed × 6 情景（含与 V2 单候选的逐单元交叉验证）；
对抗网格 216 格点（× alpha{1%,5%,10%} × slack{5,10,15,20}）写入
`r1_adversarial_results.csv`。核心结论：随机下可行域非空（171/216），
**alpha=1% 的大雨情景需要 slack ≥ 20 分钟才能守住**（high_peak
slack=5 时实际 B 破线 18.2%）；B/C 可分离性在随机下保持；
未兑现率 ≤1.8%，集中在预测贴线单元。

## R0：确定性几何单元（蓝图基底层）

R0 回答最干净的问题：**没有随机、没有平台选择、没有人犯错时，插单在
几何上可不可能**。单 A、单 B、单 C，路段时间 = 距离/V0 × 期望雨天乘数
（无扰动，预测=实际；未兑现率 0 是确定性结构，非保护成效）。准入：
`T_B ≤ ETA + SLACK` 且 C 快于空闲骑手至少 `delta`。

```powershell
python .\r0_geometry_unit.py --self-check
python .\r0_geometry_unit.py --csv .\r0_results.csv > .\r0_results.json
python .\r0_reproduction_review.py .\r0_geometry_unit.py
python .\r0_adversarial_sweep.py
```

默认每情景 240 单元、`slack=10` 分钟、`delta=1.0`；复现审查固定 seed
`20260909/10/11`；对抗网格 72 格点（6 情景 × slack{5,10,15,20} ×
delta{0.5,1,2}）写入 `r0_adversarial_results.csv`。核心结论：几何可行域
非空（72/72 格点均含可行单元），且 **B 侧边界由 slack 单调决定、C 侧
由 delta/服务器距离决定，两约束可分离**；基线承诺余量很薄（高雨峰期
slack 余量中位数 0.77 分钟），R1 的随机扰动将叠加其上。

## V2：空间插单单元模型

V2 重做最小决策单元 (A,B,C)：A 已取 B 餐在途时，是否让 A 绕到 C 商家取餐、
先送 C 再送 B。平面欧氏几何、逐路段随机旅行时间（同路段乘数在基准/处理中
共用，common random numbers）、B 承诺 ETA = 期望直送时间、B 风险 =
`P(T_B > ETA + 10 分钟)`、C 实际节省 = 同一 C 的基准到达 − 处理到达。
平台只在“预测 B 风险 ≤ alpha 且预测 C 节省 ≥ delta”的候选中，选预期系统
增量配送时间最小者插单；不满足则 C 回退基准（非 A 骑手承接）。

```powershell
python .\v2_spatial_simulation.py --self-check
python .\v2_spatial_simulation.py --csv .\v2_results.csv > .\v2_results.json
python .\v2_reproduction_review.py .\v2_spatial_simulation.py
python .\v2_adversarial_sweep.py
```

默认每情景 240 个单元、2 个候选 A、`alpha=0.10`、`delta=1.0`；JSON 含逐单元
64 字段审计输出（A/B/C 坐标、路段乘数、预测与实际的 ETA/到达/B 风险/C 节省/
系统增量），CSV 为扁平逐单行。复现审查固定 seed `20260909/10/11`；
对抗网格为 6 情景 × alpha{1%,5%,10%} × delta{0.5,1,2} 共 54 个单元格，
结果写入 `v2_adversarial_results.csv`。V2 未实现抢单、拒单、退款、补偿、
价格内生化、骑手收入与平台利润。

## V1（历史版本）：队列插入机制检查器

V1 是历史版本（裁决 `REVISE-UNDETERMINED`，结论 `SUPERSEDED`），保留仅供复现。它是一个可复现的最小离散事件模型，用同一批订单成对运行：

- **普通派单**：新订单追加到预计最早完成的骑手队列尾部。
- **优先插单**：优先订单插入预计最早完成骑手的“尚未开工普通单”之前；已开工订单不重排。
- **common random numbers**：两种策略共享订单释放时间、服务时长、雨天右尾扰动和优先标记，因此差值是配对差值。
- **B**：实际保护风险，即 `actual_arrival > promised_eta + 10` 的 B 订单占比。
- **C**：C 在两种模式都存在；实际节省定义为 `baseline.actual_arrival - priority.actual_arrival`。
- `run_simulation(seed=..., mode=...)` 返回订单级结果、`draw_fingerprint` 和汇总，供独立复现脚本调用。

## V1 准入规则

默认 `delta=1.0` 分钟、`alpha=0.10`。优先策略的 C 只有同时满足以下**预测**条件才 `admitted=true`：

```text
预测 C 节省 >= delta
且 预测 B 风险 <= alpha
```

预测只使用无随机扰动的期望服务时长；实际 B 风险和 C 节省在模拟完成后重新计算。`alpha`、`delta` 是研究者设定的仿真参数，不是平台真实 SLA。

## V1 运行

在仓库根目录执行：

```powershell
python .\priority_simulation.py --self-check
python .\priority_simulation.py --csv .\results.csv > .\results.json
```

默认使用 160 单、18 名骑手，输出 6 个情景：低/中/高雨天 × 非峰期/峰期。可用 `--orders`、`--riders`、`--priority-share`、`--seed`、`--delta`、`--alpha` 改变仿真输入；标准输出是 JSON，`--csv` 额外写出一行一个情景的扁平 CSV。

复现审稿：

```powershell
python .\reproduction_review.py .\priority_simulation.py
```

对抗网格（低/中/高雨天、峰期、`alpha=1%/5%/10%`、三档 `delta`、两档订单量和骑手数）：

```powershell
python .\adversarial_sweep.py
```

该网格是 `[S]` 合成压力测试，不是现实参数估计；结果写入 `adversarial_results.csv`，同时保留候选点和失败区间。

## V1 有意保留的简化

这是机制检查器，不是平台校准器：没有真实路网、备餐过程、骑手异质性、价格/收入分成或平台隐藏规则。B/C 是首轮订单级口径；每个 seed 是一组配对模拟，不提供置信区间。雨天只通过服务时长右尾和峰期到达拥堵表示；这些参数应在取得数据后做敏感性分析。

## 参考文献（文献借用地图）

优化阶段（R13 起）引入复杂网络与平台机制文献，作为建模思想与方法
的借用来源。所有条目元数据（标题/作者/年份/期刊/DOI）经
OpenAlex/Crossref 于 2026-09-15 核验（证据标签 [F]）；机制描述基于
摘要或既有知识，**借入前建议读全文**。完整参数证据表见
`docs/evidence.md`。

| 文献 | 借用到 | 用途 |
|---|---|---|
| Bimpikis, Candogan, Sabán (2017, EC/OR) *Spatial pricing in ride-sharing networks* | R14 候选（区域定价） | 网络结构 → 区域均衡价格的理论先例；"中心性→价格" |
| Liu, He, Shen (2020, Management Science) *On-Time Last-Mile Delivery* | R7/R8 对标 | 行程时间预测器 + 派单优化集成（对标我们的 MC 预测） |
| Zhao, Papier, Teo (2024, MSOM) *Market Thickness* | R14（插入窗口） | 延迟派单让市场变厚——R14 的机制来源（结果：失灵） |
| So & Song (1998, EJOR) *Price, delivery time guarantees and capacity selection* | R8 对标 | 承诺+价格+运力联合最优（我们的 ETA 承诺体系） |
| Hu, Hu, Han (2021, MSOM) *Surge Pricing and Two-Sided Temporal Responses* | R10 对标 | 骑手供给响应滞后于需求——雨天可行带窄的供给侧解释 |
| Castillo et al. (2022, JOM) *Customer tipping on crowdsourced delivery* | R15 候选（小费优先） | 与"付费换优先"最接近的实证先例 |
| Crucitti, Latora, Porta (2006, PRE) / Porta et al. (2006, Physica A; Chaos) *Street centrality* | R13-B 对标 | 真实街网介数强异质——RGG"弱枢纽"的 [F] 对照基线 |
| Abdulla & Birgisson (2020, JCCE) *Road network percolation* | R13-B（枢纽攻击） | 路网渗流/关键节点方法来源 |
| Solé et al. (2008, PRE) *Power grids under intentional attack* | R13-B（枢纽攻击） | 按介数移除→相变的标准方法来源 |
| Li, Krushinsky, Reijers, Van Woensel (2014, EJOR) *The Share-a-Ride Problem* | 插单机制对标 | 乘客+包裹共乘、插单绕行约束的最接近运筹模型 |
| Zhang et al. (2023, IEEE TITS) *Stable Matching for Crowdsourcing Last-Mile Delivery* | 第二层人本边界候选 | 稳定匹配 → 骑手公平的量化概念 |
| Fatehi & Wagner (2021, MSOM) *Crowdsourcing Last-Mile Deliveries* | 背景 | 众包最后一公里运营 |
| Boysen, Fedtke, Schwerdfeger (2020, OR Spectrum) *Last-mile delivery survey* | 背景 | 最后一公里运筹综述 |
| Chen et al. (2021, Complex & Intelligent Systems) *Matching with adaptive tie-breaking (Meituan)* | 背景 | 真实平台（美团）派单匹配算法公开研究 |
