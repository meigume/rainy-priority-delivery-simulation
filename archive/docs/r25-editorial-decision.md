---
type: research-result
title: "雨天付费优先外卖配送模拟 R25：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - load-aware-predictor
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-23
---

# 雨天付费优先外卖配送模拟 R25：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附三条边界记录。

> [O] FEASIBLE：在版本 R25、声明域 D（继承 R24 全部机制 + 负载感知；
> 等价锚点 pred_min_load=0 == R24(True)、pred_min_load=inf ==
> R24(False) == R23(stop_eps=0) 逐订单等价）、约束集 C 下：
> （1）**负载感知精确修掉 R24 的低载代价**——low_offpeak/low_peak/
> medium_offpeak 的 R25 与 R23 基线逐值相同（未兑现 100%→0、
> fw_waited 0、提速恢复），低载世界不再白等；
> （2）**高载收益完整保留**——high_peak 的 R25 与 R24 逐值相同
> （提速 +16.11、B 风险 0.274、插入 17.2%），跨情景 B 风险稳健
> 下降（3-seed 0.094/0.035/0.029 全低于 R23 基线 0.387）；
> （3）**阈值 1.0 是甜点**——0.5 太低（低载仍白等）、1.5/2.0 太高
> （高载被误关、B 风险反弹 0.224）。提速正效应仍 seed 敏感（继承
> R24，仅 1/3 正）。
> 该句只说明合成路网域内、radial 拓扑单图实例下的结论。

## 版本身份元组

```text
R25 = (
  model_spec_id      = r25-load-aware-predictor-1.0,
  code_sha256        = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_review = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_adv    = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  python             = 3.13.9,
  random_seed_set    = {20260909}（主结果）+ {20260909,20260910,20260911}（复现/对抗）,
  CRN_protocol       = 订单级 CRN（继承 R4/R24）；pred_min_load=0 == R24(True)
                       与 pred_min_load=inf == R24(False) == R23(stop_eps=0)
                       两条等价锚点（3 seed × 6 情景逐订单）；派生流协议未改
                       （R13-B 协议观察继承）,
  output_manifest    = r25_results.json, r25_results.csv,
                       r25_results_inf.json（= R23 基线）,
                       r25_adversarial_results.json, docs/r25-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| PRED_MIN_LOAD | 1.0（默认；扫描 0/0.5/1.0/1.5/2.0；0=恒开==R24，inf=恒关==R23） | [S] |
| 负载指标 | load = 在途订单数 / 在线骑手数（online=0 返回 inf，绝不启用） | [S] |
| 预测器参数 | 全部继承 R24（lookahead 6.0、邻域 2.0 km） | [S] |
| 模型其余参数 | 全部继承 R24（前瞻预测器/自适应停止/收入/运力/拓扑等） | [S] |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| pred_min_load=0 == R24(True)（3 seed × 6 情景逐订单） | [O] | 自检 + 复现审查 | 实现忠实于 R24 语义 | 真实平台等价 |
| pred_min_load=inf == R24(False) == R23（3 seed × 6 情景逐订单） | [O] | 自检 + 复现审查 | 恒关 = R23 原样 | 真实平台等价 |
| 低载代价消除（未兑现 100%→0、fw 0、恢复 R23） | [O] | r25_results + 复现审查 | 低载关预测器避免白等（该域内） | 真实顾客行为 |
| 高载收益保留（high_peak 与 R24 逐值一致，B 风险跨 3 seed 低于 R23） | [O] | r25_results + 对抗 | 高载开预测器等顺路骑手（该域内） | 真实平台/所有配置 |
| 阈值 1.0 甜点（0.5 太低、1.5/2.0 伤高载） | [O] | r25_adversarial | 该域内阈值行为 | 真实参数 |
| 负载阈值/指标 | [S] | 参数清单 | 域内结论的前提 | 真实参数 |

## 复现审查

`python .\r25_reproduction_review.py`：全部 PASS。
- **等价锚点 A**：pred_min_load=inf vs R24(False) vs R23(stop_eps=0)，
  3 seed × 6 情景逐订单等价（delivered_at/eta/eta0/rider/reject_reason/
  inserted/wait_insert/insert_attempts/assigned_at/cancelled + 7 个
  summary 指标）；
- **等价锚点 B**：pred_min_load=0 vs R24(True)，3 seed × 6 情景逐订单；
- **负载指标语义**：online=0 返回 inf；在途/在线正确（2 骑手各 1 腿
  → 1.0）；
- **数据完整性**：6 情景齐备，CSV 行数一致；
- **主结果可复算**：low_offpeak 未兑现 0、fw 0；high_peak 与 R24 逐值
  一致。

## 对抗审查

主运行全部保留（低载代价消除、高载收益保留、中间地带部分开启如实
报告）。对抗三部分：阈值扫描（0/0.5/1.0/1.5/2.0：1.0 甜点，1.5/2.0
伤高载）、3-seed 稳定性（B 风险稳健 / 提速 seed 敏感）、medium_peak
阈值对比（1.0 vs 2.0，中间情景对阈值敏感）。未发现标签错置、约束
遗漏或处理/基准不配对。开发期修复：负载判定逻辑最初写成
`if pred_min_load < inf 才检查`（inf 时跳过 → 预测器恒开，与 R24(False)
锚点冲突）——改为 `pred_on = load >= pred_min_load`，两条等价锚点
自检当场抓住并修正。

## 结论边界与路线图

- 负载阈值 [S]；radial 单图实例（协议塌缩继承）；
- 提速正效应 seed 敏感（继承 R24）：后续需跨 seed 钉稳或换数据驱动
  预测器；
- 负载指标是"在途/在线"静态代理；更细粒度（按骑手剩余时间加权）
  或需求前瞻（预测未来负载）是候选 R26；
- 平台利润结构性亏损（R12）不受影响。

## 与 R0–R24/V1/V2 的关系

- R24 → R25 是优化阶段第十八版：唯一机制变化 = 负载感知（预测器
  触发前查 load >= 阈值）；pred_min_load=0 == R24(True)、
  pred_min_load=inf == R24(False) == R23 逐订单等价；
- R25 精确修掉 R24 的低载代价而不动高载收益——"负载感知"语义验证
  成立（低载及时放弃、高载保留期权）；
- R13-B 的协议观察（_derived 不拼 seed）继承：radial 仍单图实例；
- R0–R24/V1/V2 结论作为历史与基线保留，未被改写。
