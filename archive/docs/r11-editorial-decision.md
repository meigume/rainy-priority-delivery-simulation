---
type: research-result
title: "雨天付费优先外卖配送模拟 R11：编辑裁决"
tags:
  - research-design
  - simulation
  - peer-review
  - rainy-food-delivery
status: accept-feasible
created: 2026-09-11
---

# 雨天付费优先外卖配送模拟 R11：编辑裁决

## 裁决

`ACCEPT-FEASIBLE`（限定句，`[O]`），附两条边界记录。

> [O] FEASIBLE：在版本 R11、声明域 D、约束集 C 下，合单机制域内
> 插单可行性与 R10 一致（NC_MAX=1 与 2 默认参数下全部结果相同，
> 合单上限的边际影响为零；复现审查 3 seed × 6 情景 PASS，NC=1 与
> R10 逐订单一致、合单插入路径经单元测试验证）。
> 边界记录一：合单（第二付费 C 接入）在该参数域内几乎从不发生——
> 30 个情景-seed 组合仅 1 例（B 风险约束 + 送餐窗口稀缺双重过滤）；
> 边界记录二：FIFO 下先接入 C 不受后来合单影响（稀释为零），合单
> 代价由 B（更晚）与 A（更重）承担。
> 该句只说明合成系统域内、FIFO 合单规则下的可行性，不说明真实平台
> 批次优化、合单频率或制度结论。

## 版本身份元组

```text
R11 = (
  model_spec_id      = r11-batching-1.0,
  code_sha256        = F328122A80914BEEBCA689BF1E8EEA780BD9EA2177930DB5A35928C3F973AE2E
                       （r11_batching.py）
  code_sha256_review = 5A551F97231615FB5D2674DB7780E49D1BE0E30B8D6179A1C8DC41E33BE6E45F
                       （r11_reproduction_review.py）
  python             = 3.13.9,
  random_seed_set    = {20260909, 20260910, 20260911}（复现）；多 seed 扫描（合单实例）,
  CRN_protocol       = 继承 R10；NC_MAX=1 必须与 R10 逐订单一致,
  output_manifest    = r11_results.json, r11_results.csv, docs/r11-results.md
)
```

## 参数清单与证据标签

| 参数 | 值 | 标签 |
|---|---|---|
| 合单上限 NC_MAX（扫描） | {1, 2}，默认 2 | [S] |
| 合单规则 | FIFO（先接入先送）；插入位置 = 链中 B 段之前；B 段重算（起点 = 新 C 顾客） | [S] |
| 预测 | MC 只对新 C 取送段抽样，B 段用同一协议（NC=1 时 3 乘数 = R10） | [S] |
| 模型其余参数 | 全部继承 R10（备餐、弹性、动态 ETA、负担、拒绝权） | [S]（[A]/[F] 见 `evidence.md`） |

## Claim ledger

| claim | 标签 | 来源/输出 | 允许推断 | 禁止推断 |
|---|---|---|---|---|
| NC_MAX=1 与 R10 逐订单一致 | [O] | r11_reproduction_review.py | 单 C 插单 = R10 | 推广到其他版本 |
| 合单插入路径可用（单元测试：FIFO 顺序、计数、B 段重算正确） | [O] | self-check 单元测试 | 机制实现正确 | 机制在现实必然常见 |
| 合单几乎从不发生（30 组合 1 例；NC=1/2 结果相同） | [O] | r11_results.json + 多 seed 扫描 | 约束+窗口双重过滤（该域内） | 真实平台合单稀少 |
| FIFO 下先接入 C 不受后来合单影响（稀释为零） | [O] | 机制结构（self-check） | 代价由 B/A 承担 | 合单无代价 |
| 合单规则（FIFO、插入位置、NC_MAX） | [S] | 参数清单 | 域内结论的前提 | 平台批次算法 |
| 文献背景 | [F]/[A] | `evidence.md` | 建模对象与量级背景 | 外推为真实参数 |

## 复现审查

`python .\r11_reproduction_review.py .\r11_batching.py`：3 seed × 6
情景全部 `PASS`。检查：参数清单一致；NC_MAX=1 与 R10 逐订单行为字段
与汇总一致；合单字段重算（carried 非负；合单订单 legs 含既有 C 段与
B 段）；等餐与承诺指标重算（继承 R10）；边界。

## 对抗审查

多 seed × 6 情景扫描合单实例：30 个组合仅 1 例（seed 20260910
high_peak）——如实记录而非删除；NC=1/2 默认参数结果一致；单元测试
验证插入路径；未发现标签错置、约束遗漏或处理/基准不配对。

## 结论边界与路线图

- 更宽松约束/更高 C 比例的合单频率未系统扫描；
- FIFO 是公平性简化：真实批次按商家顺路优化；
- 下一步 ④：价格内生化（C 需求随优先费变化）——唯一可能让合单
  市场"开张"的方向，也是把 R7 的账做成闭环的最后一环。

## 与 R0–R10/V1/V2 的关系

- R10 → R11 是优化阶段第四版：把单次插单升级为 FIFO 合单；NC=1 与
  R10 逐订单一致证明新机制未污染旧世界。
- R11 与 R7 同构：约束过滤决定一切——"抢单市场为空"（R7）与
  "合单市场几乎为空"（R11）互相印证。
- R0–R10/V1/V2 结论作为历史与基线保留，未被改写。
