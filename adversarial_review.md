# 雨天优先配送模拟：复现与对抗审查清单

## 运行入口

作者模块应暴露：

```python
def run_simulation(*, seed: int, mode: str) -> dict:
    # mode: "baseline" 或 "priority"
    ...
```

订单级返回值必须能识别 `id`、`kind`（V1 为 B/C）、`actual_arrival`、
`promised_eta`；优先结果中的 C 必须有 `admitted`、`predicted_time_saved` 和
`predicted_b_risk`，`delta` 与 `alpha` 可逐单提供，也可在结果顶层提供。两种模式必须返回相同的
`draw_fingerprint`。优先汇总必须报告 `actual_b_risk`，其定义是实际 B
订单中 `actual_arrival > promised_eta + 10` 的比例。

从仓库根目录运行：

```powershell
python .\reproduction_review.py .\priority_simulation.py
```

固定 seed 为 `20260909`、`20260910`、`20260911`；如需单独复核：

```powershell
python .\reproduction_review.py .\priority_simulation.py --seed 20260909
```

## 必须通过的检查

1. **固定 seed 的成对比较**：普通与优先模式的订单 ID 集合完全相同，且
   `draw_fingerprint` 相同。不能用两次独立抽样的均值差冒充处理效应。
2. **准入条件**：每个 C 都逐项满足
   `predicted_time_saved >= delta` 且 `predicted_b_risk <= alpha` 才能
   `admitted=True`；只有一项满足、或用综合分数替代两项，都判失败。
3. **B 风险口径**：`actual_b_risk` 必须由优先结果的实际到达事件重算，不能
   读取 `predicted_b_risk`。`predicted_b_risk` 是准入输入，不是结果变量。
4. **C 提速口径**：逐订单实际提速必须是
   `baseline.actual_arrival - priority.actual_arrival`。不能把 baseline 的
   到达时间、预测提速或承诺 ETA 复制为优先结果；如报告均值，也必须等于
   订单级实际差的均值。
5. **输出边界**：到达时间和汇总数值必须为有限数；时间不能为负；概率、率和
   风险必须在 `[0, 1]`。空订单集、重复订单 ID、缺关键字段均直接失败。

## 人工对抗抽查

- 把 `alpha` 从 1%、5%、10% 逐一运行；不能因放宽风险阈值而跳过 B 的实际风险
  报告。
- 构造一个预测提速达标但实际 C 未提前的 seed：结果应保留该事实，不能把
  `predicted_time_saved` 写成实际提速。
- 构造一个 B 实际晚于承诺 10 分钟的 seed：`actual_b_risk` 应随事件比例变化，
  不能仍等于预测风险。
- 构造无 C 获准入、无 B 逾期和高峰后队列清空的合法场景；应通过边界检查，但
  不能因“没有改善”被包装成正向效果。
- 检查普通/优先模式的订单数、订单 ID、释放时间和随机输入指纹；若这些
  不一致，停止解释效率、收入或平台增量收入。位置、在途 A 与路线是 V2 扩展，V1 未实现。

## 结论措辞闸门

脚本通过只说明“在给定 seed、参数和 API 输出下，规则可复现且口径未越界”。
它不证明真实平台算法、雨天参数、最优价格或因果效应；若所有合理情景没有
双赢区域，应报告“当前条件下不可行”，不能挑选极端加价或分成继续包装结果。
