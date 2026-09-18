---
type: research-result
title: "雨天付费优先外卖配送模拟 R21：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - surge-capacity
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-17
---

# 雨天付费优先外卖配送模拟 R21：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附四条边界记录。

> [O] FEASIBLE：在版本 R21、声明域 D（继承 R20 全部机制 + 峰期临时
> 骑手 n_temp；temp_a=0 == R20 逐订单等价）、约束集 C 下：
> （1）峰期临时增援把 worst-case 的 B 风险压到地板且剂量-反应：
> high_peak（radial，双峰需求）3 seed，固定供给 36% → temp=0.5
> 13% → temp=1.0 7%；同相 41% → 14% → 7%；滞后 50% → 26% → 11%
> （3/3 seed 稳健）——R20 供给波动伤害基本修复，优于 R18 固定基线；
> high_peak 平台亏损 -154 → -37；
> （2）但插入率同步蒸发（固定 28→7%、同相 28→7%）：增援消除拥挤，
> 而拥挤是"付费优先"价值的存在前提——救 B 与救生意是同一硬币两面；
> （3）增援效果对窗口宽度（15/30/60 分钟）稳健。
> 该句只说明合成路网域内、各拓扑单图实例下的结论。

## 版本身份元组

```text
R21 = (
  model_spec_id      = r21-surge-capacity-1.0,
  code_sha256        = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_review = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_adv    = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  python             = 3.13.9,
  random_seed_set    = {20260909}（主结果）+ {20260909, 20260910, 20260911}（复现/对抗）,
  CRN_protocol       = 订单级 CRN（继承 R4）；temp_a=0 == R20 逐订单等价 + 其余等价链
                       （supply_a=0==R19、peak_a=0==R17、timeout=0==R13、
                       elig=False==R15、P>=T==R16，均 temp_a=0）强制检查；
                       派生流协议未改（R13-B 协议观察继承）,
  output_manifest    = r21_results.json, r21_grid.csv,
                       r21_adversarial_results.json, r21_adversarial_results.csv,
                       docs/r21-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| 临时骑手强度 | TEMP_A_DEFAULT=0.5（n_temp=round(n_eff×TEMP_A)；0 = R20） | [S] |
| 峰窗口 | TEMP_WINDOW_DEFAULT=30.0（扫描 15/30/60） | [S] |
| 在线语义 | 基线按 R20 s(t) 波动；临时骑手仅峰窗口在线 | [S] |
| 模型其余参数 | 全部继承 R20（双峰需求/供给波动/拓扑/进池资格/事件触发重估/顾客耐心/近距日志/定价/合单/备餐/弹性/动态 ETA/负担/拒绝权） | [S] |
| 文献锚点 | 车队规模管理/临时运力（[F] 检索，见 r20-directions-literature） | [F] |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| temp_a=0 == R20 逐订单等价（3 seed × 6 情景） | [O] | 自检 + r21_reproduction_review | 实现忠实于 R20 语义 | 真实平台等价 |
| 增援剂量-反应压 B 风险（36-50% → 6-13%） | [O] | r21_results + 对抗 | 峰期增援救 B（该域内） | 真实平台必然 |
| 插入率同步蒸发（付费价值消失） | [O] | r21_results + 对抗 | 拥挤是付费优先价值前提（该域内） | 真实支付意愿 |
| 增援效果对窗口稳健 | [O] | r21_adversarial part 2 | 不依赖窗口精确设置（该域内） | 所有窗口皆然 |
| 平台亏损收窄（-154 → -37） | [O] | r21_results | 增援减少 B 补偿支出（该域内） | 真实利润（增援成本未计） |
| 临时骑手成本/异质性 | [S] | 参数清单（未建模） | 未计入利润 | 增援免费 |

## 复现审查

`python .\r21_reproduction_review.py .\r21_surge_capacity.py`：3 seed ×
6 情景全部 `PASS`。检查：参数清单一致（含 TEMP_A_DEFAULT、
TEMP_WINDOW_DEFAULT）；**temp_a=0 == R20 逐订单等价**（独立加载
r20 模块）；其余等价链（supply_a=0==R19、peak_a=0==R17、
timeout=0==R13、elig=False==R15、P>=T==R16，均 temp_a=0）；
供给形状 + 双峰 profile 独立重算；grid/radial 图独立重算 + 基尼
阶梯；池语义 + 取消语义；近距日志；行内节点坐标 = 图节点坐标；
等餐/承诺/平台利润指标重算。

## 对抗审查

主运行全部保留：剂量-反应、救 B 杀价值、亏损收窄、窗口稳健如实
报告。对抗两部分：剂量-反应（temp 0→1.0 跨三种供给模式 B 风险
单调降、插入率同步降）；窗口宽度（15/30/60 稳健）。未发现标签
错置、约束遗漏或处理/基准不配对。开发期修复：treatment riders
生成漏加临时骑手（generate_riders(n_eff) 未改为 n_eff+n_temp）——
修复后重测，"零效果"结论作废。

## 结论边界与路线图

- 临时骑手成本未计入利润（真实增援花钱）；临时骑手同质化假设；
- 单图实例（协议塌缩继承）；
- "救 B 杀价值"的经济矛盾指向：付费优先的价值依赖系统拥挤——这
  与 R12"平台不赚钱"合流为一个更深结论：**平台需要在"拥挤（B 风险
  高、C 愿付钱）"与"增援（B 稳、C 不付钱）"之间选择，没有两全**；
- 候选下一步：R22 骑手接受行为（收入敏感拒绝）、增援成本入利润、
  跨图稳健性（R18B-ext）。

## 与 R0–R20/V1/V2 的关系

- R20 → R21 是优化阶段第十四版：唯一机制变化 = 峰期临时骑手；
  temp_a=0 == R20 逐订单等价；
- R21 是 R 系列在现实结构（双峰 + 供给波动）下第一个干净的正向
  剂量依赖机制，同时揭示"救 B 与救生意"的经济矛盾；
- R13-B 的协议观察（_derived 不拼 seed）继承：单图实例边界原样保留；
- R0–R20/V1/V2 结论作为历史与基线保留，未被改写。
