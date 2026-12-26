# 雨天付费优先外卖配送模拟 R32：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附四条边界记录。

> [O] FEASIBLE：在版本 R32、声明域 D、约束集 C 下，需求内生化
> （demand_mode="wtp"：订单级支付意愿 w=−μ·ln(1−u)，申请 iff w≥fee，
> μ 校准使 fee=FEE_REF 申请率=P_PRIORITY）机制正确性成立（等价锚点 W：
> power==R31 双配置 3 seed × 6 情景逐订单 PASS；行级 C⟺w≥fee 记账一致）；
> 收入端响应恢复——low_peak 首现正利润（fee=10 +7.03），费率最优在
> fee=5（合计 -21.44，高于 5 后 B 替代惩罚陡增）；**付费优先的可行性由
> WTP 分布右尾决定：μ 翻倍（6.21）后 medium_peak（+2.36）与 high_peak
> （fee=10，+5.75）系统性转正**。B 替代机制保持（n_b 110→153 随 fee）、
> 门槛拦亏价值保持（fee=5 high_peak 少亏 6.03）。
> 边界记录一：WTP 分布族（指数）为 [S] 选择——常数风险率右尾，"μ 翻倍
> 才转正"的量化结论对分布形状敏感，重尾族未测；
> 边界记录二：继承协议塌缩——WTP 流 key 不含 seed，wtp 模式 C/B 标签
> 跨 seed 相同（组合方差被压低）；wtp 与 power 在 fee=5 的利润差异
> （-21.44 vs -33.81）是组成重排而非模型优劣（两模式申请率同为 0.20）；
> 边界记录三：μ 校准（fee=5 申请率 0.20）是与版本链连续的选择，非真实
> 客群主张；战略顾客行为（P9 完整版）未建模；
> 边界记录四：全部 [S] 参数 + radial 单图实例。
> 该句只说明合成域内、给定 [S] 分布下"需求内生化恢复收入端响应、可行
> 性随 WTP 右尾翻转"的机制结论，不说明真实平台的需求弹性、客群结构或
> 盈亏水平。

## 版本身份元组

```text
R32 = (
  model_spec_id      = r32-wtp-demand-1.0,
  code_sha256        = 26A4F68E6732ECFE96D218B784BBF4E02DC6A3DE0AFE07852AB5E6D6092BEC14
                       （r32_wtp_demand.py，LF 规范化）
  code_sha256_review = 6E9BB832D2D51FA76BB1DC86F2B787728FB84FBF02FD1B4E242D9CB8F2AE8A24
                       （r32_reproduction_review.py，LF 规范化）
  code_sha256_adv    = 5A019907CDF4B370D7E96B1A0DA7E7B0F6AE8DD76DAB328F82AA21E40E937D55
                       （r32_adversarial_sweep.py，LF 规范化）
  python             = 3.13.9,
  random_seed_set    = {20260909, 20260910, 20260911}（复现审查 + 对抗 3-seed）,
  CRN_protocol       = 订单级 CRN + 路网 seed 派生（继承 R13）；power 模式与
                       R31 逐订单等价；wtp 模式新增独立派生流（不触碰共享流），
                       流 key 不含 seed（塌缩继承，标签跨 seed 相同）,
  output_manifest    = r32_results_wtp_fee{5,10,20,40}.json/csv,
                       r32_adversarial_results.json, docs/r32-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| demand_mode | "power"（默认，== R31）/ "wtp" | [S] |
| WTP 分布 | w = −μ·ln(1−u)（指数），u ~ _derived(seed,"wtp",order_id) | [S] |
| wtp_mu | None → 校准值 FEE_REF/ln(1/P_PRIORITY) ≈ 3.107（fee=5 申请率=0.20）；敏感性 0.5×/2× | [S] |
| 共享流对齐 | C/B 标签抽签两模式都消费（wtp 抽了弃用），跨模式节点对齐 | [S] |
| 模型其余参数 | 全部继承 R31/R30/R29 | [S]（[A]/[F] 见 `evidence.md`） |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| power == R31（双配置 3 seed × 6 逐订单） | [O] | r32_reproduction_review.py | 等价链完整 | 推广到真实平台 |
| C ⟺ w ≥ fee；n_applied = #{w≥fee}；跨 seed 标签相同 | [O] | 行级 wtp 字段 + 审查 | wtp 实现正确；塌缩继承 | 塌缩已修复 |
| 收入端响应恢复（low_peak fee=10 +7.03 首现正利润） | [O] | r32_results_wtp_fee10.json | WTP 世界收入端活了 | 真实平台同构 |
| fee=5 合计最优（-21.44），高费率 B 替代惩罚陡增 | [O] | 4 费率文件 + B 替代检查 | 收入势 vs B 替代的权衡形态 | 真实最优费率 |
| μ=6.21 时 medium_peak/high_peak 转正（+2.36/+5.75） | [O] | r32_adversarial_results.json | 可行性由 WTP 右尾决定（该分布族内） | 真实客群同结论 |
| 门槛价值保持（fee=5 high_peak 少亏 6.03） | [O] | gate_off_scan | P16 与 P9 互补 | 同 |
| 模式/分布/μ/fee 参数 | [S] | 参数清单 | 域内结论前提 | 真实需求数据 |
| 文献背景（需求内生化/动态定价） | [F]/[A] | `evidence.md`、theory-map P9 | 建模动机 | 外推为真实制度 |

## 复现审查

`python .\r32_reproduction_review.py`：全部 PASS。检查：锚点 W
（power==R31，gate on dyn + gate off fixed 双配置，3 seed × 6 情景逐订单，
含利润会计）；WTP 行级记账（C⟺w≥fee、n_applied 重算一致、跨 seed 标签
相同=塌缩继承的可复算表述）；P9 主结果可复算（n_applied 随 fee 单调递减、
fee=5 合计 -21.44）；数据完整性（4 费率 × 6 情景、CSV）。

## 对抗审查

`python .\r32_adversarial_sweep.py`（自检 + 四组扫描）：
1. gate on/off（wtp）：门槛在 fee=5 继续拦亏（medium_peak -3.90→0、
   high_peak -19.25→-13.22）；fee=10/20 无咬合（申请太少）；
2. WTP 尺度敏感性：μ=1.55 全负更惨、校准 μ=3.11 全负、μ=6.21 双情景
   转正——可行性随右尾翻转（见裁决引文）；μ=6.21 时 high_peak 最优
   fee=10（向"revenue-max fee≈μ"方向移动）；
3. 3-seed（小世界）：fee=5 最稳（medium_peak [2.24,2.78,0] 全非负），
   fee=10/20 出现负值——高费率脆弱；
4. B 替代检查：high_peak n_b 110→144→152→153、迟到 B 1→4→6→5 随
   fee 5→40（机制保持）；medium_peak 迟到恒 0（低负荷免疫）。
自检：收入势 fee·exp(−fee/μ) 在 fee=μ 处最大（闭式性质断言）；gate-off
记账重算一致。

## 结论边界与路线图

- **根因链定位完成**：平台不赚钱 = 补偿结构（R29 修）+ 决策未内生化
  （R30/R31 修）+ 支付意愿不足（R32 定位，未修）；
- P9 第二阶段：真实 WTP 数据校准（客群结构）——机制侧工作到此完整，
  参数侧需要数据；
- P15 完整检验：在 WTP 世界重跑 fee×μ 联合网格（R31 的网格在 power
  世界做的，其结论受单位弹性退化影响）；
- 继承协议塌缩（单图实例 + 标签共享）继续记录，修复需用户授权。

## 与 R0–R31/V1/V2 的关系

- R31 → R32 是机制设计线第五版、需求侧第一版：需求从"幂律稀释参数"
  变成"分布对象"——R10 的弹性机制在 power 模式原样保留（历史可复现），
  wtp 模式为其真分布替代；
- R32 修正了 R31 结论的适用边界：R31 的"定价端被锁死"是 power 模式的
  性质；WTP 模式解锁定价端后，联合设计（P15）的完整检验成为可能；
- R0–R31/V1/V2 结论作为历史与基线保留，未被改写。
