# 雨天付费优先外卖配送模拟 R30：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附四条边界记录。

> [O] FEASIBLE：在版本 R30、声明域 D、约束集 C 下，盈亏门槛
> （margin_gate=True：插单仅当 fee ≥ 3×detour_km + 边际补偿预测，口径与
> 会计一致）在不增加任何情景插单数的前提下改善平台利润——6 情景合计
> fixed -69.03 → -37.43、dynamic -56.18 → -33.81，medium_peak 插单归零
> 利润转 0（复现审查 3 seed × 6 情景 PASS，锚点 margin_gate=False == R29
> 逐订单 fixed/dynamic 双口径 + 上溯 R28）。
> 边界记录一：门槛按期望乘数预测边际，事后实现有噪声——3 seed 中唯一
> 例外 medium_peak seed 20260911 Δ=-2.5（放行的插单事后产生 2.32 元
> 补偿）；改善是"平均占优"而非"逐世界占优"；
> 边界记录二：默认定价（fee=5）下被门槛放行的插单全部为救援型
> （comp_marg<0，赚的是省下的 B 补偿而非 fee）——付费优先的唯一盈利
> 形态依赖补偿基准 [S] 与"顺路救援"的可识别性（未测）；
> 边界记录三：门槛不产生盈利——盈利世界出现在 fee≥10 的 medium_peak
> （+2.98），而 fee=40 时高费率自毁（B 替补进需求流 124→150，迟到 B
> 2→7，补偿 13.56→73.75）；
> 边界记录四：全部 [S] 合成参数 + radial 单图实例（派生协议塌缩继承），
> 不说明真实平台定价、真实需求弹性或真实补偿制度。
> 该句只说明合成域内、给定 [S] 参数下"成本内生化决策改善利润"的可行性
> 与其结构来源（救援型插单 + 低费率拦亏），不说明真实平台的盈亏水平。

## 版本身份元组

```text
R30 = (
  model_spec_id      = r30-margin-gate-1.0,
  code_sha256        = 90C2614CADDE09BF814101320914751A106A694122A126B8F9A3042211B7BA28
                       （r30_margin_gate.py，LF 规范化）
  code_sha256_review = 5FFC39FD2625053524391882E82950EEF4FD8F65B79462C2E978B76EC99BC270
                       （r30_reproduction_review.py，LF 规范化）
  code_sha256_adv    = E14B3F0EEECF82F16622EA4C70EED4AC061D0F94B097DFA67BE2088101894822
                       （r30_adversarial_sweep.py，LF 规范化）
  python             = 3.13.9,
  random_seed_set    = {20260909, 20260910, 20260911}（复现审查 + 对抗 3-seed）,
  CRN_protocol       = 订单级 CRN + 路网 seed 派生（继承 R13）；门槛为决策端
                       机制，margin_gate=False 时与 R29 逐订单等价,
  output_manifest    = r30_results.json/csv, r30_results_gate.json/csv,
                       r30_results_dyn.json/csv, r30_results_gate_dyn.json/csv,
                       r30_adversarial_results.json, docs/r30-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| margin_gate | False（默认，== R29）/ True | [S] |
| 门槛规则 | margin = fee − DETOUR_FEE×detour_km − 边际补偿预测 ≥ 0 才插单；拒绝记 reject_reason="margin_refused" | [S] |
| 边际补偿口径 | dynamic = B_COMP×(late_after−late_before)/slack；fixed = B_COMP×(1{late_after>0}−1{late_before>0}) ∈ {−B_COMP,0,+B_COMP}；late = max(0, 预测送达 − 承诺 − slack) | [S] |
| 边际补偿上界声明 | 动态 ETA 下承诺会被推后 → 决策时口径是插单致赔的上界（门槛偏保守） | [S] |
| 模型其余参数 | 全部继承 R29（动态补偿、阈值、负载、前瞻、耐心、供给、双峰、拓扑、定价、合单、备餐、弹性、动态 ETA、负担、拒绝权） | [S]（[A]/[F] 见 `evidence.md`） |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| margin_gate=False == R29 逐订单（双口径 3 seed × 6 情景） | [O] | r30_reproduction_review.py | 结果可复现、等价链完整 | 推广到真实平台 |
| 门槛开启后插单数逐情景单调不增、利润合计改善 | [O] | r30_results_gate*.json | 域内门槛是干净的亏损过滤器 | 逐世界必然改善（发现二反例） |
| medium_peak 门槛开插单归零、利润 0 | [O] | r30_results_gate*.json | 该情景插单在默认定价下边际全负 | 真实情景同样全负 |
| 被接受插单全部救援型（comp_marg<0，fixed −10 精确 / dynamic −12.7~−14.6） | [O] | 行级 insert_margin + detour_km 恢复 | 默认定价下盈利插单形态是救援 | 真实平台存在同等救援机会 |
| fee=40 亏损暴涨机制（B 124→150、迟到 B 2→7） | [O] | 对抗 fee 扫描行级 | [S] 弹性流组成下高费率自毁 | 真实需求弹性同构 |
| B_COMP 扫描：插单 1→3→3→3、利润 +0.10→−55.99 | [O] | r30_adversarial_results.json | 补偿基准定标赌注大小 | 基准可任意调节盈利 |
| 门槛/口径/B_COMP/fee 参数 | [S] | 参数清单 | 域内结论前提 | 真实定价数据 |
| 文献背景（Pigouvian/边际成本内生化） | [F]/[A] | `evidence.md`、theory-map P16 | 建模动机 | 外推为真实制度 |

## 复现审查

`python .\r30_reproduction_review.py`：全部 PASS。检查：锚点 M
（margin_gate=False == R29，fixed/dynamic 双口径，3 seed × 6 情景逐订单，
含 platform_profit 会计）；锚点继承（gate=False + fixed == R28）；
`_marginal_comp` 会计单测（dynamic 连续 / fixed 阶梯 / 救援负边际）；
门槛记账一致性（4 配置行级：边际非负、fixed 阶梯、dynamic 上界、
插单单调不增、reject_reason 口径）；P16 主结果可复算（合计与 medium_peak
归零）；数据完整性（4 配置 × 6 情景、CSV 行数）。

## 对抗审查

`python .\r30_adversarial_sweep.py`（主对抗 + 自检）：
1. 费率扫描（fee ∈ {5,10,20,40} × 门槛开/关，大世界）：门槛在 fee=5/10
   改善（fee=10 medium_peak 转正 +2.98）、fee=20/40 无咬合；fee=40
   high_peak 亏损暴涨 -73.75，机制核实为 B 替补进需求流（124→150）→
   迟到 B 2→7；
2. B_COMP 基准扫描（0/5/10/20，大世界）：插单 1→3→3→3、利润
   +0.10/−17.33/−30.22/−55.99——救援价值与赔偿赌注同基准放大；
   B_COMP=0 门槛退化为 fee vs 绕行（自检断言恢复边际 == fee−3×km）；
3. 3-seed × 6 情景（小世界）：5 情景 Δ 全非负；medium_peak seed 20260911
   Δ=-2.5，分解确认门槛放行另一单事后产生 2.32 元补偿（预测-实现噪声）；
4. 救援记账 + 迟到归因：high_peak 被接受 3 单全部救援型（fixed −10 精确/
   dynamic −12.7~−14.6）；迟到 B 部分为基线性（b_risk 基线 0.04），门槛
   拦不掉。

## 结论边界与路线图

- 门槛是**必要筛选器不是盈利机制**：盈利 = 门槛筛选 × 定价结构的联合
  设计——直接指向 theory-map P15（联合定价+准入优于分离设计）为下一版
  候选；
- 收入端（P9/P14 编号冲突后为 P9）高费率自毁的警告：弹性需求流组成假设
  下涨价引灾——真实平台需要总需求收缩建模；
- 救援型插单的可识别性（预测质量）是真实部署的关键未知数；
- 派生协议塌缩（单图实例）继续继承，跨图稳健性留待 R18B-ext 式扫描。

## 与 R0–R29/V1/V2 的关系

- R29 → R30 是机制设计线第三版（R12 定价 → R29 补偿会计 → R30 补偿进
  决策）：决策端内生化补完了"补偿=真实成本"的完整链条——**会计改了
  利润数字，决策改了行为**；
- R30 修正了 R29 结论的表述边界："动态补偿是必要不充分的修复"细化为
  "会计端动态补偿 + 决策端盈亏门槛联合是低费率域的完整修复，盈利仍需
  定价端"；
- R0–R29/V1/V2 结论作为历史与基线保留，未被改写。
