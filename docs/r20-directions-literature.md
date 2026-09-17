---
type: research
title: "雨天付费优先外卖配送模拟：R21+ 优化方向文献地图（2026-09-17 检索）"
tags:
  - research-design
  - literature
  - direction
  - rainy-food-delivery
status: results
created: 2026-09-17
---

# R21+ 优化方向文献地图

本文档是 2026-09-17 用 paper-search-pro（agent 模式，OpenAlex 引擎，
4 组查询，~240 篇去重）检索的"下一步优化方向"文献地图。所有论文
元数据经 OpenAlex 核验（[F]）；RCS 评分（0–10）为本研究者的语义
判断，非机器分数。原始结果存于 `paper-search-results/r20_directions/`。

## 项目当前状态与剩余缺口

R0–R20 已覆盖：机制链（几何→随机→选择→MC→系统→负担→制度→
动态 ETA→备餐→弹性→合单→定价→路网）+ 优化版（R8–R20）。结构
差距三维度（拓扑 R18、需求 R19、供给 R20）已补齐，结论：付费优先
在合成域内于平台利润（R12）与顾客留存（R17）双维度被否决；R18
拓扑优势被 R19/R20 现实结构抵消。剩余缺口：**骑手侧行为（"机器人
骑手"）**、**第二层人本边界（A 的未被记录压力）**、**峰期临时运力**
（R20 开放问题）、**匹配时机规则**（R15 参数混沌）。

## 文献方向（RCS 评分 + 映射）

### 方向 A：骑手接受行为（付费 + 收入敏感拒绝）→ R21 候选

- **Pricing, bundling, and driver behavior in crowdsourced delivery**
  （arXiv 2507.03634，RCS 8）：定价与打包如何改变骑手行为——直接
  对应我们"付费优先费 + A 的接受/拒绝"机制。给 A 加**收入敏感的
  接单意愿**（对优先费分成概率性敏感，而非简单阈值拒绝）。
- **Request Acceptance Prediction and Couriers' Continued Participation**
  in Crowdsourcing（RCS 7）：骑手接单意愿预测与持续参与——量化
  "A 会不会接这个插单"。
- **Acceptance of crowd-sourced delivery tasks using diverse
  transportation modes**（Transp. Policy，RCS 6）：任务接受的多
  模式选择。

### 方向 B：骑手公平（第二层人本边界的量化）→ R22 候选

- **FairAssign: Stochastically Fair Driver Assignment in Gig Delivery
  Platforms**（CIKM，RCS 8）：随机公平的骑手指派——把"插单给谁"
  从纯 min-EET 改成带**负担方差约束**的指派，量化我们一直记录的
  "A 的未被记录额外压力"。
- **Incremental Fairness in Two-Sided Market Platforms**（AAAI，
  RCS 6）：公平性的平滑增量更新——平台边跑边调公平约束。

### 方向 C：匹配时机规则（消解 R15 参数混沌）→ R23 候选

- **When to Match: A Cost-Balancing Principle for Dynamic Markets**
  （RCS 7）：何时匹配的**代价平衡原理**——把 R15 的事件触发重估
  换成正式的"等待成本 vs 匹配收益"决策规则，可能消解 T 参数的
  混沌敏感性。

### 方向 D：峰期临时运力（修 R20 最大开放问题）→ R24 候选

- **Optimizing fleet size management in crowdsourced delivery**
  （RCS 6）：车队规模管理——峰期引入**临时骑手**（加班/众包扩容），
  检验"峰期供给 > 基线"能否抵消 R20 的供给滞后伤害（R20 明确未建模）。
- **Modelling Supply Dynamics in Large-Scale Ride-Hailing Systems**
  （RCS 7）：供给动态建模——为我们的供给日内波动（R20）提供更
  真实的供给端结构。

### 方向 E：骑手真实路径行为（"机器人骑手"）→ R25 候选

- **ILRoute: Graph-based Imitation Learning to Unveil Riders' Routing
  Strategies**（KDD，RCS 7）：从真实数据学骑手路径策略——我们的
  A 走的是机械最短路，真实骑手有绕行偏好/经验捷径，ILRoute 是
  把 A 变成"会绕行的真实骑手"的现成方法。
- **Heterogeneous instant delivery orders scheduling and routing**
  （COR，RCS 6）；**Stochastic scheduling and routing decisions in
  online meal delivery**（EJOR 2024，RCS 6）：异构订单/随机调度的
  新进展。

### 方法学背景（已入借用地图，不重复）

动态定价（众包物流，RCS 6）、稳定匹配（已借）、市场厚度（已借）、
空间定价（已借）、骑手响应滞后（已借，R20 支持）。

## 推荐排序

1. **R24 峰期临时运力**（直接修 R20 的开放问题，文献对口，机制清晰）；
2. **R21 骑手接受行为**（第二层人本边界的核心——"付费优先"能否被
   骑手接受，是机制能否成立的前置条件）；
3. **R22 骑手公平**（把"未记录的额外压力"变成可量化的公平约束）；
4. **R23 匹配时机规则**（消解 R15 混沌的理论基础）；
5. **R25 真实骑手路径**（行为层收官，实现最重）。

证据纪律：以上 RCS 为研究者判断（[S] 标签）；具体机制借入前需读
全文。全部为合成域扩展候选，不构成真实平台主张。
