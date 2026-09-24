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

## 版本导航

每个版本的机制、结果与运行命令见 `docs/VERSIONS.md`（版本详情卷）；逐版本
裁决/结果/归档见 `docs/<ver>-editorial-decision.md`、`docs/<ver>-results.md`
与 `versions/<ver>/`。版本史速查：

| 版本 | 机制 | 关键结论（[O]） |
|---|---|---|
| V1 | 队列检查器 | 历史，`REVISE-UNDETERMINED`，候选点不构成可行性证据 |
| V2 | 空间单元 | 可行域非空 |
| R0-R3 | 几何→随机→选择→MC | 单元层可行性建立（216/216 准入修好） |
| R4-R7 | 系统流→负担→报酬 | 可行带窄；平台利润 21/54 格点为负（第一声警报） |
| R8-R12 | ETA→备餐→弹性→合单→定价 | **R12：利润结构性不赚钱（补偿失衡）** |
| R13/R13-B | 路网/重读 | 插单更难；拒绝分解；协议塌缩发现 |
| R14-R17 | 窗口→重估→资格→耐心 | **R17：取消率 70–97%，留存维度否决** |
| R18/R18B-ext | 拓扑/跨图 | 枢纽是稳定器；R18 结论跨 24 图稳健 |
| R19-R22 | 需求→供给→增援→收入 | 现实结构系统性让机制更难 |
| R23-R27 | 匹配时机线 | B 风险稳健下降；提速 seed 敏感；负载感知/需求前瞻/时间加权 |

> 全部 `ACCEPT-FEASIBLE`（除 V1 历史 `REVISE-UNDETERMINED`）。完整证据链
> 叙述见 `docs/RESEARCH_REPORT.md`。

## 操作手册

- **运行环境**：`C:\Users\123\claude-obsidian\.venv\Scripts\python.exe`
  （系统 python3 是商店占位符，勿用）
- **全量验证**：`python run_all_checks.py`（62 项，应全绿）
- **单版本**：`python r{NN}_*.py --self-check`、`python r{NN}_reproduction_review.py r{NN}_*.py`、
  `python r{NN}_adversarial_sweep.py`（详见 `docs/VERSIONS.md` 各版本运行命令）
- **新版本 checklist**：复制上一版本改机制（保持等价链）→ 自检 → 主结果 +
  grid → 复现审查 → 对抗 → docs 两页 → 登记五个文件 → 归档进
  `versions/<ver>/` → 全量检查 → commit → push
- **CI**：`.github/workflows/verify.yml` 跑 `run_all_checks.py`
- **网络**：github push 走系统代理 127.0.0.1:7897（已配置）；断流用重试循环

## 文件布局

```
README.md / PUBLICATIONS.md / REVIEWS.md / CURRENT_SOLUTION.md / HANDOFF.md  # 导航与登记（L0/L1）
docs/          # RESEARCH_REPORT.md（综合报告）+ VERSIONS.md（版本详情）+ 各版本裁决/结果（L1/L2）
versions/      # 28 个版本完整归档（代码+结果+文档）
r*.py          # 各版本主代码 + 复现审查 + 对抗扫描（run_all_checks 依赖，留根目录）
paper-search-results/ / .github/  # 文献检索原始结果 / CI
```