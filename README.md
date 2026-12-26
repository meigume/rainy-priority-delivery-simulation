# 下雨天，多花 5 元，外卖真的会更快吗？

[**双城模拟**](https://meigume.github.io/rainy-priority-delivery-simulation/)　·　[**专送实验室**](https://meigume.github.io/rainy-priority-delivery-simulation/#dedicated)　·　[研究报告](docs/report.md)　·　[研究背景](docs/literature.md)　·　[English](README_EN.md)　·　[下载](https://github.com/meigume/rainy-priority-delivery-simulation/releases/latest)

骑手手里已有两份外卖。你申请优先配送，系统预计可以让你提前几分钟拿到餐。接下来，又有人申请了优先配送。你的时间优势还能保住吗？

如果改成让一名骑手送完旧单就只送你这一单呢？这次你不用担心别人再插单，其他顾客却少了一名可用的骑手。

这是一个计算经济学小实验。用同一批合成订单和骑手，分别测量申请者、其他顾客和骑手承担的时间与里程变化。价格只用于算账，无法推断真实平台效果或最优定价。

## 先试一个会翻转的结果

打开[专送实验室](https://meigume.github.io/rainy-priority-delivery-simulation/#dedicated)，保留高峰大雨、需求增加 30%、24 名骑手和独占专送。把派单方法从「兼顾全车队」改成「优先考虑新单」。

| 相对各自的普通配送 | 申请者 | 未申请者 | 900 笔成交中至少提前 5 分钟 |
|---|---:|---:|---:|
| 兼顾全车队 | 慢 11.12 分钟 | 慢 7.24 分钟 | 60 笔 |
| 优先考虑新单 | 快 25.18 分钟 | 慢 13.70 分钟 | 354 笔 |

为什么同样的专送服务会有相反的结果？只追求最新一单快，手里的旧单就可能被反复推迟。专送能阻止后续插单，但也会减少拼送机会。**普通配送本来怎么派单，决定了这两种力量如何影响结果。** [读完整分析](docs/report.md) · [查看模型假设](docs/frontier.md)

![申请者和未申请者在不同运力下节省的时间](figures/frontier.svg)

专送实验室可以切换 735 组预先计算的比较，检查运力、停售、备餐、退款与取消代价。另一页的双城模拟在浏览器内实时计算，可以跟踪具体订单。两个模型的路网、需求和时钟各自独立。

## 先看一笔订单

打开[模拟网页](https://meigume.github.io/rainy-priority-delivery-simulation/)，默认种子为 42。点击播放，观察两张地图上的骑手。选中一笔获准订单，跳到下单时刻，对照当场预计提速与最终送达。然后把右边的规则切到「限制优先名额」，看看同一笔订单发生了什么。

网页直接在浏览器计算。每一个雨量档位都代表一组假设的行驶时间。改变价格只影响收费，申请意愿由独立参数控制。下载后双击 [website/index.html](website/index.html) 也可以离线运行。

## 多数获准单更快，平均值却更慢

在原始模拟的 1,800 组比较中，25,932 笔申请有 5,155 笔获准。与同样能灵活安排路线的普通配送相比，**58.37% 的获准订单实际更快**。中位数提前 1.62 分钟，平均值却晚了 18.58 分钟。

![获准订单的预计与实际提速](figures/figure5.svg)

为什么会这样？后来的订单还会改变骑手的路线。原模型中，普通旧单有每次调整的延误上限，已经申请过优先的旧单缺少同样的保障。再加上订单必须全部送完，少数订单出现了很长的等待。仅延后超过一小时的获准单就有 576 笔。

[查看一笔极端订单的完整经历](docs/r35.md) · [下载逐单对照表](results/orders.csv)

## 给骑手限制优先名额，结果会怎样？

在新街区模型的 30 批实验里，基础优先批准了 233 笔，其中 110 笔实际更快。限制每位骑手同时只承担一笔优先任务后，获准数降至 150 笔，其中 111 笔更快。两种制度批准的顾客并不完全相同。

![不同规则下申请者、其他顾客和骑手的时间变化](figures/figure7.svg)

[完整报告](docs/report.md)还讨论了另外三个问题。

- 别人都申请时，我也申请会怎样？
- 如果必须保护此前的申请者，还能批准多少新申请？
- 下雨、骑手不足或顾客取消时，只看完成订单的平均时间会漏掉什么？

**所有结果均来自合成模拟。** 历史复盘、双城模拟与专送实验分别报告，各自使用相同条件下的普通配送作比较。

## 在本地重算

使用 Python 3.13 与 Node.js 20 或更新版本，无需安装第三方包。在仓库根目录运行以下命令。

```bash
python -B run_simulation.py
```

这会重新计算街区实验，结合已提供的历史复盘表和专送表生成九张图。增加 `--dedicated` 会重算专送实验和网页数据。用下面的命令可以重跑全部三套模型。

```bash
python -B run_simulation.py --full --jobs 4
```

两条命令会更新相应的 `results/` 和 `figures/` 文件。建议在干净副本中运行。详见[核验说明](docs/validation.md)。

## 文件导航

| 想看什么 | 从这里开始 |
|---|---|
| 模拟设定与各项指标 | [实验设计](docs/protocol.md) · [研究依据](docs/references.md) |
| 逐单调度、地图和回放 | [网页](website/) · [共用引擎](website/engine.js) |
| R35 逐笔时间分解 | [程序](experiments/audit.py) · [汇总](results/audit.json) · [轨迹](results/trace.csv) |
| R36 个人选择 | [四个反事实](results/personal.csv) |
| R37 制度比较 | [按批次的结果](results/policies.csv) · [补充门槛检查](results/sensitivity.csv) |
| R38 天气与运力 | [压力测试](results/stress.csv) |
| R39 一对一专送、派单和停售 | [方法](docs/frontier.md) · [模型](sim/model.py) · [逐批结果](results/frontier.csv) · [汇总](results/summary.csv) |
| 专送模型的来源和更正 | [版本记录](sim/VERSIONS.md) · [文献讨论](docs/literature.md) |
| 复现与检查 | [实验程序](experiments/) · [测试](tests/) · [图表](figures/) |
| 历史推导、失败案例和版本记录 | [原版 V1–R34](archive/README.md) |

历史内容保持原样，早期结论以对应版本的设定为限。当前版本的口径和更正请看[研究报告](docs/report.md)。
