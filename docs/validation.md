# 复现与检查

v1.1.0 使用 Python 3.13 和 Node.js 20 以上版本，只用标准库。无需账户、地图密钥或网络服务。双城模拟在浏览器本地计算，专送实验室从同一目录的静态文件读取批量结果。

## 完整复算

在解压后的项目根目录或干净的 Git 副本中运行。命令会更新派生表和图片。

```bash
python -B run_simulation.py --full --jobs 4
python -B -m unittest discover -s tests -p "*.py"
node tests/test_web.js
node tests/test_lab.js
```

若使用 Git，运行 `git diff --exit-code -- results figures website/data.js` 可比较新旧内容。Windows 可能自动转换文本换行。省去 `--full` 可只重跑街区实验，使用已有的历史与专送结果重绘九张图。换成 `--dedicated` 可同时更新专送结果。完整重放不需要另行取得原来的压缩日志。

## 发布前核对

- 从公开提交 [912b05d](https://github.com/meigume/rainy-priority-delivery-simulation/tree/912b05dc92a940b87441cfaeed28f21a1ceeff30) 建立发布分支。778 个历史文件移入 `archive/`，移动提交没有增删正文。早期文件保留了当时的假设与表述。
- 在 Python 3.13.9 和 Node.js 24 下分模块完整执行。R35 在 1,800 个单元重跑 T0、T1、I0、I1，逐一比较输入指纹与四组差分。[四张原表](r35.md)合计 8,044 行检查通过。三份逐单复盘结果与上一版逐字节一致。
- R36 有 330 行，R37 有 180 行，R38 有 930 行，另有 360 行延误上限敏感性检查。复算后原有七个结果文件和八幅图无差异。
- R39 运行 2,940 批配对实验，每批含一个普通对照和五个收费制度，共 17,640 次模拟。按批保存 14,700 行，汇总为 735 格。独立读取逐批表重算均值、最大值和取消代价差，核对网页数据与汇总表。重新执行七种情景的样本和最长等待所在批次。详见[结果检查](../tests/check_results.py)。
- 12 项 Python 测试和 9 项 Node 测试覆盖历史分解、配对输入、独占约束、载量、停售、取消、分成、退款、配额、个人收益分解以及汇总表。浏览器核对 735 格时间与账目，检查切换页面、重置、回放和小屏宽度。使用 DOM 和数值，未做截图评审。

## 自动检查

[验证工作流](../.github/workflows/verify.yml)分别执行当前测试、重新生成街区实验与图表、运行历史检查。自动测试抽取历史和专送批次重放，完整计算使用上面的 `--full`。历史程序会在归档内补出旧的工作副本，如需单独执行，请在另一个干净副本的 `archive/` 下运行 `python run_all_checks.py`。[网页工作流](../.github/workflows/pages.yml)仅部署 `website/`。

复算检查能够核对算法执行和数据一致性，不验证真实平台上的行为或政策效应。
