---
type: research-result
title: "雨天付费优先外卖配送模拟 R24：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - forward-waiting
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-23
---

# 雨天付费优先外卖配送模拟 R24：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附三条边界记录。

> [O] FEASIBLE：在版本 R24、声明域 D（继承 R23 全部机制 + 前瞻
> 预测器；等价锚点 predictor_enabled=False == R23(stop_eps=0) 逐订单
> 等价）、约束集 C 下：
> （1）**前瞻性等待稳健降低 B 风险**——high_peak 下 B 风险 38.7% →
> 27.4%（-11.3pp），跨 3 seed 全部低于关闭基线（0.153/0.018/0.029
> vs 0.387），且对所有 fore_lookahead（2/4/6/12）与邻域半径
> （1/2/3 km）成立——预测器等到并抓住顺路骑手，缓解而非转嫁 B 风险；
> （2）**C 提速转正是单 seed 现象**——high_peak 主 seed 提速
> +16.1 分钟（vs 关闭 -2.7），但 3-seed 稳定性检查为
> +5.95 / -0.90 / -4.03（仅 1/3 正）——提速收益 seed 敏感，不能
> 作为稳健结论；
> （3）**低载代价确认**——low_offpeak 前瞻等待把 C 拖进无望等待
> （未兑现率 100%、取消 6 vs 2、提速 -1.12 vs +0.35）。
> 该句只说明合成路网域内、radial 拓扑单图实例下的结论。

## 版本身份元组

```text
R24 = (
  model_spec_id      = r24-forward-waiting-1.0,
  code_sha256        = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_review = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  code_sha256_adv    = <运行期 LF 规范化 SHA，见 PUBLICATIONS.md>,
  python             = 3.13.9,
  random_seed_set    = {20260909}（主结果）+ {20260909,20260910,20260911}（复现/对抗）,
  CRN_protocol       = 订单级 CRN（继承 R4/R23）；预测器关闭 = R23(stop_eps=0)
                       逐订单等价（3 seed × 6 情景）+ lookahead=0 == 关闭；
                       派生流协议未改（R13-B 协议观察继承）,
  output_manifest    = r24_results.json, r24_results.csv,
                       r24_results_nopred.json（= R23 基线）,
                       r24_adversarial_results.json, docs/r24-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| PREDICTOR_ENABLED | True（默认）；False = R23(stop_eps=0) 等价 | [S] |
| FORE_LOOKAHEAD | 6.0 分钟（默认；扫描 0/2/4/6/12） | [S] |
| PRED_NEIGHBOR_KM | 2.0 km（默认；扫描 1.0/2.0/3.0） | [S] |
| 预测器语义 | 眼前 saving 不增长时，预测未来视野内骑手释放且顺路则继续等 | [S] |
| 模型其余参数 | 全部继承 R23（自适应停止/收入/运力/供给/拓扑等） | [S] |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| predictor=False == R23(stop_eps=0)（3 seed × 6 情景逐订单） | [O] | 自检 + 复现审查 | 实现忠实于 R23 语义 | 真实平台等价 |
| 前瞻等待降低 B 风险（high_peak -11.3pp，跨 3 seed） | [O] | r24_results + 对抗 | 等顺路骑手缓解 B 风险（该域内） | 真实平台/所有配置 |
| C 提速转正（主 seed +16.1 分钟） | [O] | r24_results | 单 seed 现象（仅 1/3 正） | 前瞻等待提升提速 |
| 低载代价（未兑现/取消/负提速） | [O] | r24_results + 对抗 | 低载无望等待（该域内） | 真实顾客行为 |
| 预测器参数（lookahead/邻域） | [S] | 参数清单 | 域内结论的前提 | 真实参数 |

## 复现审查

`python .\r24_reproduction_review.py`：全部 PASS。
- **等价锚点**：predictor_enabled=False vs R23(stop_eps=0)，3 seed ×
  6 情景逐订单等价（delivered_at/eta/eta0/rider/reject_reason/inserted/
  wait_insert/insert_attempts/assigned_at/cancelled + 7 个 summary
  指标）；
- **lookahead=0 == predictor=False**（无预测视野 = 无预测器）；
- **预测器语义**：关闭时 n_fw_waited/forecast_hits 恒 0；开启时在
  池中 C 上累加且不越界（<= n_c）；
- **数据完整性**：6 情景齐备，CSV 行数一致。

## 对抗审查

主运行全部保留（B 风险下降、提速 seed 敏感、低载代价如实报告）。
对抗四部分：fore_lookahead 扫描（0/2/4/6/12：正视野全降 B 风险、
剂量非单调）、PRED_NEIGHBOR_KM 扫描（1/2/3 km：邻域越小越精准）、
3-seed 稳定性（B 风险稳健 / 提速 1/3 正）、低载代价（取消 6 vs 2）。
未发现标签错置、约束遗漏或处理/基准不配对。开发期修复：
**predictor_enabled 漏传给 treatment 世界的 bug**（等价锚点自检
当场抓住，补参后 PASS——HANDOFF 历史教训①的又一次实例）。

## 结论边界与路线图

- 预测器参数 [S]；radial 单图实例（协议塌缩继承）；
- **提速正效应 seed 敏感**：后续若继续匹配时机线，需跨 seed 钉稳
  或换预测器（数据驱动而非几何启发式）；
- 低载世界预测器有害：需"负载感知"开关（低载关闭预测器）——候选
  R25；
- 平台利润结构性亏损（R12）不受影响。

## 与 R0–R23/V1/V2 的关系

- R23 → R24 是优化阶段第十七版：唯一机制变化 = 前瞻预测器（自适应
  停止基础上加"未来骑手释放预测"）；predictor=False == R23(stop_eps=0)
  逐订单等价；
- R24 部分验证 R23 的"正确方向"判断：前瞻等待**确实**降低 B 风险
  （缓解而非转嫁），但提速收益未跨 seed 钉稳——方向对了一半；
- R13-B 的协议观察（_derived 不拼 seed）继承：radial 仍单图实例；
- R0–R23/V1/V2 结论作为历史与基线保留，未被改写。
