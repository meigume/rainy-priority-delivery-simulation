---
type: research-result
title: "雨天付费优先外卖配送模拟 R20：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - supply-rhythm
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-17
---

# 雨天付费优先外卖配送模拟 R20：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附四条边界记录。

> [O] FEASIBLE：在版本 R20、声明域 D（继承 R19 全部机制 + 供给日内
> 波动 N(t)=round(n×s(t))；supply_a=0 == R19 逐订单等价）、约束集 C 下：
> （1）供给波动（无论同相或滞后）系统性恶化 worst-case 的 B 风险——
> high_peak（radial，双峰需求）3 seed：固定 36/38/33（均值 36）→
> 同相 50/46/27（+5pp，2/3）→ 滞后 30 分 59/44/48（+14pp，3/3）；
> 需求恒定时同样有害（fix 23% → lag30 43%，+20pp）——供给节奏本身
> 有害，非双峰叠加效应；
> （2）[F]"骑手响应慢"假设得到支持：滞后让峰期供给不足（在线
> 1–2 个）→ B 链爆炸；滞后 15–30 分钟明显恶化、60 分钟混沌摆动；
> （3）同相设计自我拆台（峰期超额被全在线上限浪费、谷期真减员）；
> 三个结构维度合力：R18 拓扑优势（radial 36%）被需求双峰（+13pp）
> 与供给滞后（+14pp）推回 50% 以上。
> 该句只说明合成路网域内、各拓扑单图实例下的结论。

## 版本身份元组

```text
R20 = (
  model_spec_id      = r20-supply-rhythm-1.0,
  code_sha256        = 7A50288E656277477CAA8F730AC0D136AD1F64CF1D7FDFB09B4B7A95663EA080
                       （r20_supply_rhythm.py，LF 规范化）
  code_sha256_review = F6184BEB32495FCE3F88FE44605499E42603632A61CB56E75EC91FDF49D9552A
                       （r20_reproduction_review.py，LF 规范化）
  code_sha256_adv    = F645C473A9246206380EB1BB97E1B718C4C7BC5D9ACE2E680501F85400E24519
                       （r20_adversarial_sweep.py，LF 规范化）
  python             = 3.13.9,
  random_seed_set    = {20260909}（主结果）+ {20260909, 20260910, 20260911}（复现/对抗）,
  CRN_protocol       = 订单级 CRN（继承 R4）；supply_a=0 == R19 逐订单等价 + 其余
                       等价链（timeout=0==R13、elig=False==R15、P>=T==R16、
                       peak_a=0==R17，均 supply_a=0）强制检查；派生流协议未改,
  output_manifest    = r20_results.json, r20_grid.csv,
                       r20_adversarial_results.json, r20_adversarial_results.csv,
                       docs/r20-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| 供给峰强 | SUPPLY_A_DEFAULT=2.0（0 = 恒定 = R19） | [S] |
| 供给峰宽 | SUPPLY_SIGMA_DEFAULT=30.0 | [S] |
| 供给滞后 | SUPPLY_LAG_DEFAULT=0.0（扫描 0/15/30/60） | [S] |
| 在线语义 | rider_id < N(t) 可接新单；进行中链不受影响 | [S] |
| 模型其余参数 | 全部继承 R19（双峰需求/拓扑/进池资格/事件触发重估/顾客耐心/近距日志/定价/合单/备餐/弹性/动态 ETA/负担/拒绝权） | [S] |
| 文献锚点 | 骑手响应慢于顾客（MSOM 2021） | [F] |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| supply_a=0 == R19 逐订单等价（3 seed × 6 情景） | [O] | 自检 + r20_reproduction_review | 实现忠实于 R19 语义 | 真实平台等价 |
| 供给波动恶化 B 风险（同相 +5pp、滞后 +14pp） | [O] | r20_results + 对抗 | 供给固定是最优抽象（该域内） | 真实平台必然 |
| 需求恒定时同样有害（+20pp） | [O] | r20_adversarial part 1 | 供给节奏本身有害（该域内） | 所有供给制度皆然 |
| [F] 骑手响应慢假设支持（滞后更挤） | [O] | r20_adversarial part 2 | 滞后 15–30 分钟明显恶化 | 真实响应时间 |
| 同相设计自我拆台（峰期 cap 浪费） | [O] | r20_grid（在线数） | 均值=1 + 全在线基线的后果 | 平台无法临时增援 |
| 三结构维度合力抵消拓扑优势 | [O] | R18+R19+R20 汇总 | 现实结构维度叠加不利（该域内） | 真实城市必然 |
| 供给形状/滞后/在线语义 | [S] | 参数清单 | 域内结论的前提 | 真实骑手面板 |

## 复现审查

`python .\r20_reproduction_review.py .\r20_supply_rhythm.py`：3 seed ×
6 情景全部 `PASS`。检查：参数清单一致（含 SUPPLY_A_DEFAULT、
SUPPLY_SIGMA_DEFAULT、SUPPLY_LAG_DEFAULT）；**supply_a=0 == R19
逐订单等价**（独立加载 r19 模块）；其余等价链（timeout=0==R13、
elig=False==R15、P>=T==R16、peak_a=0==R17，均 supply_a=0）；
供给形状独立重算（均值守恒 + 峰期 > 谷期）；双峰 profile 重算；
grid/radial 图独立重算 + 基尼阶梯；池语义 + 取消语义；近距日志；
行内节点坐标 = 图节点坐标；等餐/承诺/平台利润指标重算。

## 对抗审查

主运行全部保留：供给波动恶化、滞后更挤、同相拆台、三维度合力如实
报告。对抗两部分：需求×供给交互（需求恒定和双峰时供给波动都有害）；
滞后扫描（15–30 分钟明显恶化、60 分钟混沌摆动）。未发现标签错置、
约束遗漏或处理/基准不配对。开发期修复：treatment run_world 调用
漏传 supply 参数（缩进不匹配，R17 同款陷阱）——修复后自检 + 审查
全过，修复前"零效果"结论作废并重新实测。

## 结论边界与路线图

- 供给形状为 [S]；真实骑手出勤面板无公开数据；
- 峰期临时增援（加班/众包扩容）未建模——可表达"峰期供给 > 基线"；
- 单图实例（协议塌缩继承）；
- 结构差距三维度（拓扑 R18、需求 R19、供给 R20）已补齐；剩余洞：
  协议层（派生协议修复=范围决策）、数据层（真实参数校准）、行为层
  （骑手挑单/拒单）。

## 与 R0–R19/V1/V2 的关系

- R19 → R20 是优化阶段第十三版：唯一机制变化 = 供给日内波动；
  supply_a=0 == R19 逐订单等价；
- R20 与 R18/R19 构成"结构差距"三维度完整图景：拓扑压风险、需求
  集中与供给滞后合力抵消；
- R13-B 的协议观察（_derived 不拼 seed）继承：单图实例边界原样保留；
- R0–R19/V1/V2 结论作为历史与基线保留，未被改写。
