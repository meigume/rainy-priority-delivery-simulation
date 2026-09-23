# 接手 Prompt：雨天付费优先外卖配送模拟

> 本文件是完整接手说明。交给任何 AI 编码 agent 时，让它先读本文件 +
> 根目录 `README.md` + `CURRENT_SOLUTION.md`，即可不带对话历史开始工作。

## 你在接手什么

这是一个**合成的、可复现的、逐版本审查的运营模拟研究**，回答一个具体
问题：

> 雨天外卖爆单时，平台想卖"付费优先送达"：顾客 C 多付优先费，把 C
> 插进忙碌骑手 A 正在配送的订单 B 之前。**C 能否获得真实提速，同时
> 不把超出承诺的延误风险转嫁给 B，也不把未被记录的额外压力转嫁给
> 骑手 A？**

项目用"从最简单情景开始、逐版本加一个机制"的版本链回答它，每个版本
都经过"自检 → 独立复现审查 → 对抗扫描 → 编辑裁决"。

**当前最重要的结论（合成域内 [O]，不构成真实平台主张）**：付费优先
在平台利润（R12）与顾客留存（R17）两个独立维度被证据否决；R21 的
峰期临时增援能把 B 风险压到地板但让"付费优先"的价值蒸发（救 B 杀
生意）；R22 骑手收入约束默认不绑定、时薪 60+ 元时全拒；R23 匹配
时机规则（自适应停止）是近视负结果。

## 必须遵守的研究纪律（最高优先级，任何改动不得违反）

1. **版本协议**：每个新机制/参数变化 = 新版本，走
   `PROTOCOL → SUBMITTED → REPRODUCED(V) → ADVERSARIAL(V) → EDITORIAL(FEASIBLE/INFEASIBLE/UNDETERMINED)`。
   模型/参数/随机协议任何变化都会使先前结论失效——旧版本标历史，绝不改写。
2. **证据标签**：`[F]` 外部事实、`[A]` 外部锚点、`[S]` 合成值、
   `[O]` 模拟观察。永不混用、永不把观察升级为因果/机制主张。
   禁止 causal；禁止"真实平台效果/最优价格/福利"主张。
3. **逐订单等价链**：新版本必须有"参数归零 == 旧版本"的等价检查
   （如 `R23(stop_eps=inf)==R22`、`R22(opp_cost=0)==R21`、
   `R21(temp_a=0)==R20`、`R20(supply_a=0)==R19`、`R19(peak_a=0)==R17`、
   `R15(T=0)==R13` 等），复现审查强制检查（3 seed × 6 情景）。
4. **不覆盖、不挑选**：V1 代码/结果永不改动；不挑 seed（固定
   {20260909, 20260910, 20260911}）；失败案例与反例永久保留。
5. **派生协议塌缩（已知协议缺陷，勿"顺手修复"）**：`_derived(seed,
   *parts)` 的派生 key 未拼入 seed → 所有世界 seed 派生同一路网
   （graph_seed 1047512493）+ 派生流跨 seed 相同（CRN 不受影响）。
   后果：所有版本是**单图实例**。修复 = 重跑 R4–R23 全部重审，
   **属范围决策，必须由用户授权**，不得自行修复。
6. **代码风格**：中文注释；标准库 only（不新增外部依赖，matplotlib
   等都不可用）；文件 SHA-256 统一按 LF 规范化（`\r\n→\n`）计算
   （跨平台 CI 一致，R13B 修过此坑）。
7. **记录诚实**：无效测试/负结果如实写入编辑决议；开发期发现的
   bug 修复要记录"修复前结论作废"。

## 仓库地图（analysis/rainy_priority/）

```
README.md                 # 置顶"项目解决什么问题" + 版本状态 + 各版本章节 + 文献
PUBLICATIONS.md           # P-V1..P-r23 登记（每版 Claim/Method/Results/Limits/Depends）
REVIEWS.md                # 每版复现+对抗审查记录
CURRENT_SOLUTION.md       # 当前最佳解释（frontier）+ 边界 + 等价链
run_all_checks.py         # 一键验证：所有版本 self-check + 复现审查（52 项）
docs/<ver>-results.md     # 每版结果页（"好的经济学故事"叙事 + [O] 数字）
docs/<ver>-editorial-decision.md  # 每版裁决（身份元组/claim ledger/审查记录）
docs/evidence.md          # 参数证据表 + 文献借用地图（[F]）
docs/r20-directions-literature.md # R21+ 优化方向文献地图（RCS 评分）
docs/research-protocol.md # 研究协议
versions/<ver>/           # 每个版本完整交付物归档（复制，工作区原位不动）
paper-search-results/     # 文献检索原始结果
.git/workflows/verify.yml # GitHub Actions：跑 run_all_checks.py
```

文件命名：`r{NN}_{topic}.py`（主模拟）+ `r{NN}_reproduction_review.py`
+ `r{NN}_adversarial_sweep.py` + `r{NN}_results.json/csv` +
`r{NN}_grid.csv` + `r{NN}_adversarial_results.json/csv`。

## 版本史与结论（速查）

- **V1**（历史，`REVISE-UNDETERMINED`）：无空间队列插入检查器，结论不作数。
- **V2**（`ACCEPT-FEASIBLE`）：空间单元可行域非空（历史合体）。
- **R0** 确定性几何 → **R1** 随机路况承诺厚度 → **R2** 平台选择保护 B
  → **R3** MC 预测修好准入乐观（216/216）→ **R4** 空间系统流
  （可行带窄、统计钉稳 4/8 格点）→ **R5/V4** 可行域边界图 + 200-seed
  统计钉稳。
- **R6** A 的负担与拒绝权（插单 3.3–4.5 km/次）→ **R7** 报酬与制度
  （平台利润 21/54 格点为负）。
- **R8** 动态 ETA（B 违约率 2–41% → 0–6.8%）→ **R9** 备餐时间 →
  **R10** 需求/供给弹性（可行域随弹性组合单调移动）→ **R11** 合单
  （FIFO 多 C，几乎从不发生）→ **R12** 定价（平台结构性不赚钱，B 补偿
  失衡）→ **R13** 路网（RGG，插单更难）→ **R13B** 重读（拒绝分解：
  no_candidate 9.4% / c_saving 49% / b_risk 39.6%；派生协议塌缩发现）。
- **R14** 插入窗口（固定窗口失灵，等待税）→ **R15** 事件触发重估
  （首次 worst-case 打赢 R13 但单图 + B 风险未守住 + T 混沌）→
  **R16** 进池资格（中性）+ delta 证伪 → **R17** 顾客耐心（取消率
  70–97%，等待换提速不成立）。
- **R18** 真实街网拓扑（radial 强枢纽把 B 风险压到 24–40%，枢纽是
  稳定器）→ **R19** 日内双峰需求（需求集中被拓扑调制）→ **R20** 供给
  日内波动（同相/滞后恶化 B 风险）→ **R21** 峰期临时增援（B 风险
  36–50% → 6–13% 但插入率蒸发，救 B 杀生意）→ **R22** 骑手收入敏感
  拒绝（默认不绑定，时薪 60+ 悬崖全拒）→ **R23** 匹配时机规则
  （自适应停止近视负结果；R15 混沌已被 R17 patience 压平）。

等价链全表见 `CURRENT_SOLUTION.md`。

## 当前状态与下一步候选

- **最新版本**：R23（2026-09-18，`ACCEPT-FEASIBLE` 限定句）。
- **开放问题**：派生协议修复（范围决策）；跨图稳健性（R18B-ext，
  直接扫图 seed）；真实参数校准（全部 [S]）；前瞻性等待（预测未来
  骑手释放——R23 指出的正确方向）。
- **文献地图**：`docs/r20-directions-literature.md` 给了 5 个方向
  （骑手行为/公平/匹配时机/峰期增援/真实路径），R21–R23 已推进前三个
  相关主题。新方向前先读它。

## 操作手册

- **运行环境**：`C:\Users\123\claude-obsidian\.venv\Scripts\python.exe`
  （Windows Git Bash；系统 `python3` 是商店占位符，勿用）。
- **常用命令**（在项目目录）：
  ```bash
  python r{NN}_*.py --self-check                 # 版本自检
  python r{NN}_*.py --csv r{NN}_results.csv > r{NN}_results.json
  python r{NN}_reproduction_review.py r{NN}_*.py # 独立复现审查
  python r{NN}_adversarial_sweep.py              # 对抗扫描
  python run_all_checks.py                       # 全量验证（52 项）
  ```
- **完成一个新版本的 checklist**：新 `.py`（复制上一版本改机制，保持
  等价链）→ 自检 → 主结果 + grid → 复现审查 → 对抗 → docs 两页 →
  登记 PUBLICATIONS/REVIEWS/README/CURRENT_SOLUTION/run_all_checks →
  归档进 `versions/<ver>/` → 全量 run_all_checks → commit → push。
- **CI**：`.github/workflows/verify.yml` 跑 `run_all_checks.py`；push
  后会自动触发，用 `gh run watch` 确认 success。
- **网络注意事项**：github push 常断流（`Recv failure`），用重试循环
  （`for i in 1..6; do git push && break; sleep 12; done`）；先 fetch
  协调历史，不 force push；arXiv API 当日可能 429/503。
- **历史教训（别重犯）**：① 多处参数"漏传给 treatment 世界"的
  bug（R17/R20/R21 都踩过——baseline 与 treatment 调用的缩进不同，
  patch 只命中一个；改完必须跑等价链验证）；② 列表推导式里用了外层
  残留变量而非推导式变量（R17 deadline 分支）；③ "off 哨兵"用 inf
  时条件 `x < inf` 恒真（R23）。

## 接手后第一件事

1. 读本文件 + `README.md`（置顶问题） + `CURRENT_SOLUTION.md` +
   最近一个版本的 `docs/<ver>-editorial-decision.md`。
2. 跑一次 `python run_all_checks.py` 确认基线全绿（应 52/52）。
3. 向用户确认**要推进哪个方向**（下一版本 / 派生协议修复 / 文献
   检索 / 归档整理），再动手。不要自行开始新版本或修复协议。
