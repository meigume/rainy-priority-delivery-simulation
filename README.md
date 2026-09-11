# 雨天优先插单最小仿真

这是一个可复现的最小离散事件模型，用同一批订单成对运行：

- **普通派单**：新订单追加到预计最早完成的骑手队列尾部。
- **优先插单**：优先订单插入预计最早完成骑手的“尚未开工普通单”之前；已开工订单不重排。
- **common random numbers**：两种策略共享订单释放时间、服务时长、雨天右尾扰动和优先标记，因此差值是配对差值。
- **B**：实际保护风险，即 `actual_arrival > promised_eta + 10` 的 B 订单占比。
- **C**：C 在两种模式都存在；实际节省定义为 `baseline.actual_arrival - priority.actual_arrival`。
- `run_simulation(seed=..., mode=...)` 返回订单级结果、`draw_fingerprint` 和汇总，供独立复现脚本调用。

## 准入规则

默认 `delta=1.0` 分钟、`alpha=0.10`。优先策略的 C 只有同时满足以下**预测**条件才 `admitted=true`：

```text
预测 C 节省 >= delta
且 预测 B 风险 <= alpha
```

预测只使用无随机扰动的期望服务时长；实际 B 风险和 C 节省在模拟完成后重新计算。`alpha`、`delta` 是研究者设定的仿真参数，不是平台真实 SLA。

## 运行

在仓库根目录执行：

```powershell
python .\priority_simulation.py --self-check
python .\priority_simulation.py --csv .\results.csv > .\results.json
```

默认使用 160 单、18 名骑手，输出 6 个情景：低/中/高雨天 × 非峰期/峰期。可用 `--orders`、`--riders`、`--priority-share`、`--seed`、`--delta`、`--alpha` 改变仿真输入；标准输出是 JSON，`--csv` 额外写出一行一个情景的扁平 CSV。

复现审稿：

```powershell
python .\reproduction_review.py .\priority_simulation.py
```

对抗网格（低/中/高雨天、峰期、`alpha=1%/5%/10%`、三档 `delta`、两档订单量和骑手数）：

```powershell
python .\adversarial_sweep.py
```

该网格是 `[S]` 合成压力测试，不是现实参数估计；结果写入 `adversarial_results.csv`，同时保留候选点和失败区间。

## 有意保留的简化

这是机制检查器，不是平台校准器：没有真实路网、备餐过程、骑手异质性、价格/收入分成或平台隐藏规则。B/C 是首轮订单级口径；每个 seed 是一组配对模拟，不提供置信区间。雨天只通过服务时长右尾和峰期到达拥堵表示；这些参数应在取得数据后做敏感性分析。
