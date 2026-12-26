# R33 比较基准与核算版本

状态 `REVISE-UNDETERMINED`；2026-10-04；54实验单元/162策略世界。

- [结果、公式与边界](../../docs/r33-results.md)
- [编辑状态](../../docs/r33-editorial-decision.md)
- [运行与配对比较](r33_benchmark.py)
- [从冻结R32派生的引擎](r33_engine.py)
- [核算模块](r33_accounting.py)
- [逐订单原始结果与版本清单](r33_results.json)
- [六组摘要表](r33_summary.csv)、[验证记录](r33_validation.json)
- [核算手算测试](test_r33_accounting.py)、[引擎验证](test_r33_engine.py)、[复现审查](r33_reproduction_review.py)

此版本直接在当前目录导入同目录模块，验证入口不恢复根目录副本。历史R32代码与输出保持原样，新旧数值不等价。
