# 复现与检查

v1.0.0 使用 Python 3.13 和 Node.js 20 以上版本，只用标准库。无需账户、地图密钥或网络服务。在线网页和离线网页都在浏览器本地计算。

## 完整复算

在解压后的项目根目录或干净的 Git 副本中运行。命令会更新派生表和图片。

```bash
python -B run_simulation.py --full --jobs 4
python -B -m unittest discover -s tests
node tests/test_web.js
```

若使用 Git，运行 `git diff --exit-code -- results figures` 可比较新旧内容。Windows 可能自动转换文本换行。只关心新街区实验时省去 `--full`，八张图中的历史数据会从已提供的文件读取。完整重放不需要另行取得原来的压缩日志。

## 发布前核对

- 从公开提交 [912b05d](https://github.com/meigume/rainy-priority-delivery-simulation/tree/912b05dc92a940b87441cfaeed28f21a1ceeff30) 建立发布分支。778 个历史文件移入 `archive/`，移动提交没有增删正文。早期文件保留了当时的假设与表述。
- 本地使用 Python 3.13.9 和 Node.js 24，在独立检出副本复跑。R35 的 1,800 个单元输入指纹与历史检查点一致。I1−I0 公开表中的计数、平均耗时差、期限违约率差、P95 差、总里程差和工作分钟差均通过核对，数值容差为 0.0000001。T1 未重新运行。
- R36 有 330 行，R37 有 180 行，R38 有 930 行，另有 360 行延误上限敏感性检查。完整复算与提交的 7 个结果文件和 8 个 SVG 在 Git 文本口径下一致。逐单 CSV 最多保留八位小数。
- Python 检查覆盖逐单分解、无雨时的预测以及极端订单截断后续请求的复算。Node 检查覆盖非法参数、无申请、满申请、载量、行程、取消、退款、配额与个人收益分解。共 3 项 Python 测试和 6 项 Node 测试。
- 本地 Chrome 对比交互结果与引擎统计，检查切换规则、时间轴、重置、换种子、扩展参数及手机宽度的页面溢出。检查使用 DOM 和数值，未做截图评审。

## 自动检查

[验证工作流](../.github/workflows/verify.yml)分别执行当前测试、重新生成街区实验与图表、运行历史检查。历史程序会在归档内补出旧的工作副本，如需单独执行，请在另一个干净副本的 `archive/` 下运行 `python run_all_checks.py`。[网页工作流](../.github/workflows/pages.yml)仅部署 `website/`。

复算检查能够核对算法执行和数据一致性，不验证真实平台上的行为或政策效应。
