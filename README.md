<div align="center">

# 跨资产 ETF 策略研究助手

**动量筛选有没有少跌？如果少跌，是否也少赚了？**

用同一份历史行情，比较等权配置与十二个月动量过滤。<br>
从自然语言提问，到可复跑的回测、统计分析与 HTML 研究报告。

继续追问：**现金何时增加？收益由哪些资产带来？不同经济环境里，取舍会怎样变化？**

[![R checks](https://github.com/zhayuyun533-a11y/cross-asset-etf-research/actions/workflows/r-tests.yml/badge.svg?branch=main)](https://github.com/zhayuyun533-a11y/cross-asset-etf-research/actions/workflows/r-tests.yml?query=branch%3Amain)
[![Python checks](https://github.com/zhayuyun533-a11y/cross-asset-etf-research/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/zhayuyun533-a11y/cross-asset-etf-research/actions/workflows/tests.yml?query=branch%3Amain)
[![License: MIT](https://img.shields.io/badge/License-MIT-2563eb.svg)](LICENSE)

**[在线阅读研究报告](https://zhayuyun533-a11y.github.io/cross-asset-etf-research/)** · **[下载 Skill](./cross-asset-etf-research.zip?raw=1)** · **[下载离线报告与数据](./cross-asset-etf-report.zip?raw=1)**

原生 R / RStudio · Python · 可选 Stata · Codex Skill

</div>

[研究发现](#research-findings) · [功能与读者](#research-map) · [快速开始](#quick-start) · [配置与贡献](#exposure-research) · [经济环境](#economic-context) · [结果与下载](#results-and-downloads) · [复现与边界](#reproducibility)

---

<a id="research-findings"></a>

## 先看一个真实的研究发现

**在这组六只 ETF 的 2008–2025 年历史中，动量过滤降低了最大回撤，也降低了收益。**

研究使用 **DBC、EFA、GLD、IEF、SPY、VNQ**，涵盖不同资产类别；初始资金 **10,000 美元**，买入和卖出各按成交金额收 **0.10%**。两组使用相同的复权行情、执行日期和费用规则。

[![六只 ETF 的真实历史研究：美元资产路径与回撤；等权收益较高，动量回撤较浅](docs/assets/research-overview.png)](https://zhayuyun533-a11y.github.io/cross-asset-etf-research/)

| 你关心的问题 | 等权配置 E | 动量过滤 M |
| --- | ---: | ---: |
| 每年平均复合增长多少？**扣费后年化收益** | **6.33%** | **4.31%** |
| 从此前高点到低点，最多跌了多少？**最大回撤** | **−39.93%** | **−18.46%** |
| 10,000 美元最后变成多少？**期末资产** | **$30,200** | **$21,386** |
| 最大回撤触底后，多久回到原高点？ | 578 天 | 410 天 |
| 从原高点到恢复，一共用了多久？ | 871 天 | 441 天 |

行情来自 **2026-10-23 冻结的 Yahoo Finance 美元日频复权收盘价**，实际比较区间为 **2008-01-02 至 2025-12-31**。恢复时间使用日历天；两组最深回撤发生在不同日期，应结合各自事件阅读。数据依据：[主要指标](docs/reports/data/summary.csv) · [恢复日期](docs/reports/data/recovery.csv) · [来源与计算规则](docs/reports/data/manifest.json)。

### 这六只 ETF 覆盖什么资产？

| ETF · 发行人资料 | 本案例中的资产类别 | 在三代理模型中的角色 |
| --- | --- | --- |
| [SPY](https://www.ssga.com/us/en/intermediary/etfs/state-street-spdr-sp-500-etf-trust-spy) | 美国股票 | 股票代理 |
| [EFA](https://www.ishares.com/us/products/239623/ishares-msci-eafe-etf) | 国际股票 | 属于持仓篮子，不单独设回归因子 |
| [IEF](https://www.ishares.com/us/products/239456/ishares-710-year-treasury-bond-etf) | 美国国债 | 国债代理 |
| [GLD](https://www.spdrgoldshares.com/usa/gld/) | 黄金 | 黄金代理 |
| [DBC](https://www.invesco.com/us/en/financial-products/etfs/invesco-db-commodity-index-tracking-fund.html) | 商品 | 属于持仓篮子，不单独设回归因子 |
| [VNQ](https://advisors.vanguard.com/investments/products/vnq/vanguard-real-estate-etf) | 房地产股票 / REIT | 属于持仓篮子，不单独设回归因子 |

类别与来源保存在[资产映射表](docs/reports/data/asset_map.csv)。三只代理不覆盖篮子的全部风险；这组六只 ETF 是本案例已选定的研究对象，不能据此称为最优组合，也未消除标的选择偏差。

> **这是一份历史研究。** 图表和数字描述指定标的、区间与规则下的结果，不能据此判断现在应买哪只 ETF，也不能当作未来收益或胜率。

<a id="research-map"></a>

## 这个项目能帮你研究什么？

研究可以逐步深入：**先比较结果，再解释配置与贡献，最后检查统计不确定性。** 默认路线使用 R；Stata 是可选的独立复核工具。

| 研究问题 | 可以得到什么 |
| --- | --- |
| 加上动量筛选，是否少跌、少赚？ | 同区间的扣费收益、最大回撤、期末资产与净值路径 |
| 跌下去以后，多久回到原高点？ | 各自的见顶、触底、恢复日期；分别计算两种恢复时长 |
| 换一个月开始，历史取舍会变吗？ | 每月从现金独立入场、持有 36 / 60 个月的配对比较 |
| 把每边费率从 0.10% 调到 0.25% 呢？ | 复用同一行情快照，重新计算两种策略并对照原情景 |
| 动量规则什么时候持有现金？ | 目标与实际配置、现金权重、换手和交易费用 |
| 哪些 ETF、哪些年份影响了表现？ | 单只 ETF 年度收益、最大回撤、收益相关性与入选频率；这些是描述统计，不做因果归因 |
| 股票、债券、黄金和现金怎样关联策略表现？ | 实际持仓与收益贡献、三只 ETF 市场代理的敏感度，以及通胀、利率和衰退环境下的历史比较 |
| 月度收益差的估计有多不确定？ | 可选 Stata 同月配对分析、预设 Newey–West 标准误和 95% 区间 |
| 如何让别人复核或分享？ | 可下载的 HTML、派生 CSV、输入与输出文件指纹、来源和设置清单 |

首版范围：**美国上市、美元计价、能使用共同交易日历比较的 ETF**。追踪海外股票、债券、黄金等资产的美元 ETF 也可纳入；所有组合收益按美元计算。

## 选择适合你的入口

| 你想做什么 | 从这里开始 |
| --- | --- |
| 先了解研究，不安装软件 | [在线报告](https://zhayuyun533-a11y.github.io/cross-asset-etf-research/)；或[下载离线版](./cross-asset-etf-report.zip?raw=1)，解压后打开 `index.html` |
| 用自然语言运行研究 | [安装 Codex Skill](docs/installation.md)，先发出下面的合成示例请求 |
| 学习和展示 R / RStudio 能力 | 打开 `cross-asset-etf-research.Rproj`，按[原生 R 指南](docs/r-guide.md)运行 |
| 解释配置、收益来源与经济环境 | 完成一次 R 研究后，按[市场暴露与经济环境指南](docs/exposure-guide.md)添加附录 |
| 学习 Stata 或复核已有结果 | 先完成 R 合成示例，再看[可选 Stata 指南](docs/stata-guide.md) |
| 继续使用 Python | 参考[Python 环境说明](.agents/skills/cross-asset-etf-research/references/runtime.md#python-compatibility-route)与[策略方法](.agents/skills/cross-asset-etf-research/references/methodology.md) |

<a id="quick-start"></a>

## 快速上手：先跑合成示例

**先用虚构价格检查环境和理解结果，再处理真实 ETF 行情。** 首次安装依赖需要网络；依赖就绪后，合成示例无需下载市场行情。

### 路线 A · 在 Codex 中提问

[下载并安装 Skill](docs/installation.md)后，在含有该 Skill 的项目中发送：

> 用 $cross-asset-etf-research 的 R 路线跑合成示例。初始资金 10,000 美元，告诉我哪组年化收益更高、哪组从高点跌得更少、两组是否恢复前高，并说明结果文件在哪里。

需要可分享的 HTML 时，安装 Quarto 后继续提问：

> 把刚才的合成结果整理成 HTML 报告，清楚标注这是演示数据。

### 路线 B · 直接运行 R / RStudio

下载仓库源码，在仓库根目录执行：

```bash
Rscript r/setup.R
Rscript r/run.R demo --output-dir runs/r-demo
```

运行后先打开 `runs/r-demo/summary.csv` 看收益与风险，再看 `recovery.csv` 中的见顶、触底和恢复日期；`manifest.json` 记录本次设置。演示结果会标为 `synthetic`，只用于确认环境和学习读表。

喜欢 RStudio 的读者，打开项目后也可运行：

```r
source("r/setup.R")
source("r/example.R")
```

CSV 结果生成不需要 Quarto。安装 [Quarto](https://quarto.org/docs/get-started/)后，可继续导出独立 HTML：

```bash
Rscript r/run.R report --run-dir runs/r-demo --output runs/r-demo/report.html
```

RStudio 示例在 Quarto 可用时会自动生成 `report.html`，可以直接打开；再次导出时请选择新的文件名。每次回测也使用新的输出目录，已有 `runs/r-demo` 时换一个名称。独立 Skill ZIP 的资源放在 `assets/r/`，与源码中的 `r/` 路径不同，详见[安装说明](docs/installation.md)。**普通 R 回测和报告不依赖 Python 或 Stata。**

## 跑通以后，试试这些请求

### 比较另一组真实 ETF

> 用 $cross-asset-etf-research 的 R 路线比较 SPY、IEF、GLD 在 2016–2020 年的表现。初始资金 10,000 美元，使用公开日频复权行情，每月调仓，买卖各收成交金额的 0.10%。告诉我哪组赚得更多、跌得更少、多久回到前高，并保存行情快照和 HTML 报告。

### 检查交易费用是否改变结论

> 复用刚才的行情、标的、区间和资金，把买入与卖出的费率都改成 0.25%。和 0.10% 并列比较两组的年化收益、最大回撤和恢复时间，先告诉我原来的判断是否改变。

### 比较不同入场月份

> 复用这份行情，比较每月独立入场并持有 36 / 60 个月时的结果。分别展示动量组收益更高、回撤更浅，以及少跌但少赚的窗口数量，并说明这些窗口彼此重叠。

### 加入可选的 Stata 统计附录

> 用本机 Stata 复核刚才的 R 组合结果，解释每月 M 减 E 的平均差及 95% 区间，并把统计附录加入 HTML。沿用预设的 6 阶主结果和 3 / 12 阶敏感性设置。

### 看清市场暴露和经济环境

> 复用刚才的 R 研究和冻结行情，先说明股票、债券、黄金和现金的实际配置及收益贡献，再比较 SPY、IEF、GLD 代理的历史敏感度。加入有来源快照的美国通胀、利率和衰退分组，列出各组月份数量和缺口，把结果整理进 HTML。把事后统计关系与实际持仓分开解释。

<details>
<summary><strong>展开：从终端下载并比较六只 ETF 的真实行情</strong></summary>

下载器会补充生成第一个十二个月动量信号所需的历史数据，并记录来源与文件指纹。

```bash
Rscript r/run.R download --tickers DBC EFA GLD IEF SPY VNQ \
  --start 2008-01 --end 2025-12 --output-dir local-data/r-snapshot
Rscript r/run.R compare --prices local-data/r-snapshot/prices.csv \
  --provenance local-data/r-snapshot/provenance.json \
  --tickers DBC EFA GLD IEF SPY VNQ --start 2008-01 --end 2025-12 \
  --input-kind historical --initial-capital 10000 --fee-bp 10 \
  --output-dir runs/r-study
Rscript r/run.R report --run-dir runs/r-study --output runs/r-study/report.html
```

`--fee-bp 10` 表示每边 0.10%，25 bp 表示 0.25%；初始资金可改为其他正数。2008 年 1 月开始的研究需要从 2006 年 12 月月末开始的有效预热数据。新下载行情可能因供应商修订而与公开案例不同；复现应保留并复用同一份快照。完整数据格式与运行方法见 [R 指南](docs/r-guide.md)。

</details>

## R、Python、Stata 各自负责什么？

| 工具 | 在项目中的作用 | 使用条件 |
| --- | --- | --- |
| **R / RStudio** | 原生下载与校验、持仓与回测、收益贡献、市场代理与经济环境、独立入场研究及 Quarto HTML | 新研究的默认路线；HTML 另需 Quarto |
| **Python** | 保留原有回测路线；同快照交叉核对；Skill 环境与打包工具 | Python 路线或相关辅助步骤使用 |
| **Stata** | 独立复算指标与恢复事件、研究同月 M−E 收益差；另可核对三代理回归 | 可选；需有效的 Stata 19+ 许可及项目 Python 依赖 |
| **Codex Skill** | 把自然语言问题转为上述可复跑流程，并按通俗程度解释结果 | 需在 Codex 中安装完整 Skill |

```mermaid
flowchart LR
    A["ETF 篮子 + 历史月份"] --> B["行情校验与冻结快照"]
    B --> C["原生 R 回测与分析"]
    B -. "按需运行与核对" .-> D["Python 回测"]
    C --> E["HTML 报告 + 派生 CSV"]
    C -. "可选" .-> F["Stata 指标复核与月度分析"]
    F --> E
```

Stata 读取已有派生组合结果，不重新下载行情或决定持仓。没有 Stata，仍可完整使用普通 R / Python 流程。源码仓库还附有[六只 ETF 的公开派生表](docs/reports/data)，可直接练习 Stata，原始价格留在本地。详见 [Stata 指南](docs/stata-guide.md)。

## 报告里还能看到什么？

[完整 HTML 报告](https://zhayuyun533-a11y.github.io/cross-asset-etf-research/)包含组合路径、月度与年度收益、独立入场窗口、回撤恢复、现金配置、费用敏感性、收益贡献及市场与经济环境。离线 ZIP 包含 **38 张派生 CSV**及来源和核对清单；HTML 内嵌 **36 张 CSV**与 Stata 清单下载。

### 不同月份开始，取舍会变化

| 持有时间 | 完整配对窗口 | M 最大回撤较浅的比例 | M 收益较高的比例 |
| --- | ---: | ---: | ---: |
| 36 个月 | 181 | 71.8% | 20.4% |
| 60 个月 | 157 | 88.5% | 19.7% |

各窗口从自己的现金起点独立建仓，并计入入场费用。**窗口彼此重叠，上述比例只描述这份历史样本，不能当作未来胜率。** [查看窗口计数与比例](docs/reports/data/rolling_outcomes.csv) · [查看逐窗口明细](docs/reports/data/rolling_comparison.csv)。

### 提高交易费用，收益排名是否改变？

| 买入和卖出各自的费率 | E 扣费后年化收益 | M 扣费后年化收益 |
| --- | ---: | ---: |
| 0% | 6.38% | 4.47% |
| 0.05% | 6.36% | 4.39% |
| **0.10% · 主情景** | **6.33%** | **4.31%** |
| 0.20% | 6.29% | 4.16% |

在同一快照和区间的这四档费用下，E 的年化收益始终较高，M 的最大回撤始终较浅。[查看费用、回撤和恢复的完整对照](docs/reports/data/fee_tables.csv)。其他标的或区间需要重新比较。

### 月均收益差也有估计的不确定性

六只 ETF 的 **216 个配对月份**中，M−E 的平均月度差为 **−0.1952 个百分点**；预设 Newey–West 6 阶主结果的 **95% 区间为 [−0.5268，+0.1364] 个百分点**。样本平均偏向 E，但区间仍包含零。Stata 对主要收益、风险指标和恢复事件的独立复算与 R 一致。[查看统计结果](docs/reports/data/stata_inference.csv)。

这是**算术月均差**的区间，不是年化复合收益差的区间，也不是因果效果或未来保证。敏感性设置固定为 3 / 12 阶，不按结果挑选；至少需要 24 个连续完整配对月份，短样本只做描述，数值上常数的差值另行标记。

<a id="exposure-research"></a>

### 市场暴露与经济环境：进一步解释历史取舍

新增附录把三个问题分开：**实际拿了什么、各项损益怎样加总、策略与市场环境怎样共同变化**。逐资产收益贡献根据收益发生前的实际持仓计算，交易费单独列负数；月度贡献加总到真实月收益，全区间贡献加总到累计收益。现金直接收益为零，但不能据此说现金的机会成本为零。[查看贡献表](docs/reports/data/attribution_summary.csv) · [查看月度配置](docs/reports/data/exposure_monthly.csv)。

[![六只 ETF 的实际现金配置与三代理敏感度：上图为月度平均收益区间起点现金权重，下图为固定六阶 HAC 的系数及 95% 区间；系数不是仓位比例](docs/assets/exposure-overview.png)](https://zhayuyun533-a11y.github.io/cross-asset-etf-research/#market-exposure-environment)

上图使用实际收益发生前的持仓，覆盖 216 个研究月份；按交易日数加权后，E / M 的平均现金权重为 **0.02% / 34.77%**。E 的微小现金均值来自首日建仓前的全现金起点。下图模型排除首个建仓月，使用 215 个月，不能把回归系数读成持仓百分比。图表由[公开派生表](docs/reports/data)生成，[绘图脚本](tools/render_readme_exposure.py)随仓库提供。

<details>
<summary><strong>重新生成这张图：只需要公开派生表</strong></summary>

在仓库根目录，用自己的 Python 环境安装可选绘图依赖并运行：

```bash
python3 -m pip install -e ".[plot]"
python3 tools/render_readme_exposure.py
```

输出为 `docs/assets/exposure-overview.png`，不读取原始 ETF 行情。脚本会校验这份公开案例的币种、费率、覆盖月份和模型口径；有可用中文字体时使用中文，否则使用英文。也可用 `--language en` 指定英文标签，或用 `--output <新的图片路径>` 另存图片。

</details>

#### 1 万美元本金的收益怎样形成？

下面列出整段历史中各项**实际美元损益**，不是单只 ETF 的买入并持有收益，也不是年化收益的拆分。

| 损益来源 | 等权 E | 动量 M |
| --- | ---: | ---: |
| SPY · 美国股票 | +$5,929.52 | +$4,279.82 |
| EFA · 国际股票 | +$3,060.02 | +$721.73 |
| IEF · 美国国债 | +$1,119.91 | +$1,170.54 |
| GLD · 黄金 | +$5,338.02 | +$3,414.52 |
| DBC · 商品 | +$1,177.40 | +$591.08 |
| VNQ · 房地产股票 / REIT | +$3,676.49 | +$1,575.82 |
| 直接交易费用 | −$101.22 | −$367.54 |
| 现金直接收益 | $0.00 | $0.00 |
| **扣费后净损益** | **+$20,200.14** | **+$11,385.99** |

净损益加回初始的 10,000 美元，得到前面的期末资产。各行显示至美分，合计按原精度计算。SPY 与 GLD 在这段历史中是两组最大的正贡献来源；这不是未来贡献排序。直接交易费也不等于“零费率情景与扣费情景的期末资产差”，后者还包含费用改变后续持仓路径的影响。完整数值见[贡献汇总](docs/reports/data/attribution_summary.csv)与[逐月贡献](docs/reports/data/attribution_monthly.csv)。

#### 股票上涨与下跌的月份，取舍不同

这组六只 ETF 的市场模型和环境描述排除首个建仓月，使用 **215 个月**。在股票代理 SPY 的不同月份里：

| SPY 当月表现 | 月份数 | E 平均月收益 | M 平均月收益 |
| --- | ---: | ---: | ---: |
| 上涨 | 144 | 2.06% | 1.19% |
| 下跌 | 70 | −2.46% | −1.26% |

另有 1 个 SPY 收益为零的月份，完整列在[市场环境表](docs/reports/data/market_regimes.csv)。带截距、同时控制 IEF 与 GLD 代理的模型中，E / M 的股票代理系数分别为 **0.600 / 0.265**；[系数表](docs/reports/data/factor_coefficients.csv)附固定 Newey–West 6 阶主结果的 95% 区间及 3 / 12 阶敏感性。**这些系数是历史共同变动关系，不是股票持仓比例；原始收益模型的截距也不称为风险调整后的 alpha。**

<a id="economic-context"></a>

#### 不同经济环境：既看优势，也看反例

| 历史环境 | 月份数 | E 平均月收益 | M 平均月收益 | 样本说明 |
| --- | ---: | ---: | ---: | --- |
| 通胀同比 ≥3% | 58 | +0.14% | +0.25% | 事后描述 |
| 通胀同比 <3% | 156 | +0.73% | +0.42% | 事后描述 |
| 通胀数据缺失 | 1 | — | — | 不纳入通胀组均值 |
| 有效利率月均值下降 | 23 | −0.24% | +0.15% | 样本有限 |
| 有效利率月均值上升 | 34 | −0.21% | −0.25% | 事后描述 |
| 有效利率月均值稳定 | 158 | +0.86% | +0.55% | 事后描述 |
| 非衰退 | 196 | +0.74% | +0.46% | 事后描述 |
| 衰退 | 19 | −1.15% | −0.50% | 样本有限 |

动量并非在每组环境里表现更好：例如利率月均值上升的 34 个月中，M 的平均月收益略低。表中是各组月份的算术平均收益，**不是年化收益，也不是把这些月份拼接得到的组合路径**。不同维度会覆盖同一批月份，不能跨维度相加；少于 24 个月的组明确标为样本有限。利率分组按月均有效利率相对上月变动超过 ±0.05 个百分点区分，不等同政策目标利率的加息或降息周期。数据见[完整环境表](docs/reports/data/economic_regimes.csv)。

经济环境使用 FRED 的真实 CPI、有效联邦基金利率和衰退历史。上述 215 个月中，**214 个月可作通胀高低分组，2025 年 10 月单列缺失 1 个月**：[BLS 官方说明](https://www.bls.gov/cpi/additional-resources/2025-federal-government-shutdown-impact-cpi-faq.htm)该月 CPI 因政府停摆未发布，不插补；利率与衰退分组仍保留该月。[查看经济环境表](docs/reports/data/economic_regimes.csv)。宏观数据是下载时的修订后历史，按观测月份作事后解释，不是当时可用的交易信号；各组同时展示样本量，少于 24 个月标记样本有限。

先完成合成示例，再添加配置与贡献附录：

```bash
Rscript r/run.R exposure --run-dir runs/r-demo --output-dir runs/r-demo/exposure
Rscript r/run.R report --run-dir runs/r-demo --output runs/r-demo/report-with-exposure.html
```

真实宏观下载、已知 CPI 缺口的显式处理、代理补充和可选 Stata 回归核对，见[完整使用指南](docs/exposure-guide.md)。原组合收益和上方 216 个月配对均值分析保留原口径。

<a id="results-and-downloads"></a>

## 想下载、复核或分享，先找这些文件

| 你需要什么 | 下载内容 | 打开方式 |
| --- | --- | --- |
| 在 Codex 中重复使用 | [Skill ZIP](./cross-asset-etf-research.zip?raw=1) · 45 个文件 | 完整解压后按[安装说明](docs/installation.md)放入项目 |
| 不安装研究环境，离线阅读和分享 | [报告 ZIP](./cross-asset-etf-report.zip?raw=1) · 43 个文件 | 解压后打开 `index.html`；包含 38 张 CSV、3 份 JSON 清单和发布标记 |
| 在线查看全部图表与说明 | [HTML 研究报告](https://zhayuyun533-a11y.github.io/cross-asset-etf-research/) | 可直接阅读；内嵌 36 张 CSV 下载，无需登录 |

公开结果按问题组织，便于从一句结论追到具体数字：

| 想核对的问题 | 先打开 | 继续查看 |
| --- | --- | --- |
| 谁赚得更多，谁从高点跌得更少？ | [主要指标](docs/reports/data/summary.csv) | [最深回撤与恢复](docs/reports/data/recovery.csv) |
| 每天、每月的组合怎样变化？ | [每日组合资产](docs/reports/data/portfolio_daily.csv) | [月收益](docs/reports/data/monthly_returns.csv) |
| 换个入场月，结果怎样？ | [窗口计数与比例](docs/reports/data/rolling_outcomes.csv) | [逐窗口配对比较](docs/reports/data/rolling_comparison.csv) |
| 现金何时增加，收益由哪些资产带来？ | [实际月度配置](docs/reports/data/exposure_monthly.csv) | [逐月损益贡献](docs/reports/data/attribution_monthly.csv) |
| 提高费用是否改变判断？ | [费用情景表](docs/reports/data/fee_tables.csv) | 同一快照下的收益、回撤与恢复 |
| 市场代理与策略怎样共同变化？ | [系数与区间](docs/reports/data/factor_coefficients.csv) | [模型样本与拟合](docs/reports/data/factor_diagnostics.csv) |
| 通胀、利率、衰退月份如何分组？ | [宏观月度表](docs/reports/data/macro_monthly.csv) | [环境描述表](docs/reports/data/economic_regimes.csv) |
| 使用了什么数据和设置？ | [主研究清单](docs/reports/data/manifest.json) | [暴露与宏观清单](docs/reports/data/exposure_manifest.json) · [Stata 核对清单](docs/reports/data/stata_manifest.json) |

CSV 中的收益小数 `0.05` 表示 **5%**；文件中的金额以美元计。`N` 是实际纳入的月份数，不能当作独立样本数量或未来概率。公开派生表便于复核和重新生成图表；重新计算逐资产贡献仍需要研究者保存在本地的同一份原始行情。

<details>
<summary><strong>第一次读报告：四个词怎样理解？</strong></summary>

| 术语 | 通俗解释 | 阅读时要留意 |
| --- | --- | --- |
| 年化收益 CAGR | 这段历史按复利折算，每年相当于增长多少 | 不是每一年都能获得的固定回报 |
| 最大回撤 | 从此前高点到后续低点，最多跌了多少 | 与波动率不同，且必须连同事件日期阅读 |
| 恢复时间 | 触底后多久第一次回到原高点；另列从见顶到恢复的总时长 | 未恢复就保留“截至期末未恢复”，不推算日期 |
| 95% 区间 | 模型估计的不确定性范围 | 不是未来收益有 95% 概率落入其中；不同模型与样本口径不能混用 |

</details>

## 两种策略的共同规则

| 规则 | 具体设置 |
| --- | --- |
| **等权 E** | 每月把所有 ETF 调回 `1/N` |
| **动量 M** | 月末复权价相对十二个月前月末涨幅严格大于零，保留原有 `1/N`；未通过的份额留现金，通过者不重新分摊其他份额 |
| 信号与执行 | 月末形成信号，下一个共同交易日收盘调仓；原持仓先获得进入该收盘价的涨跌，新持仓从执行后的收益区间计入 |
| 默认资金与币种 | 新 R 研究默认 10,000 美元；全部组合收益按美元计算 |
| 现金与期末估值 | 现金利息为 0；期末按最后收盘价估值，不额外假设清仓费用 |
| 费用 | 每边 0.10% 为默认主情景，同时比较每边 0%、0.05%、0.10%、0.20%；用户指定新费率时与 0.10% 对照 |
| 恢复 | 每组使用自己的峰、谷和首次回到原高点的日期；截至样本末未恢复时明确标记 |
| 数据 | 优先使用来源可核验的复权 CSV，否则尝试 Yahoo Finance；校验共同交易日与预热期，保存快照 |

<details>
<summary><strong>数据缺失、历史不足或未安装 Stata 时，怎样处理？</strong></summary>

- **历史不足或缺行情：**指出哪只 ETF、缺哪一段以及对首个信号的影响；保留全部标的时，建议最早可用的候选起始月，等用户确认后再跑。若到指定结束月份仍无可用区间，说明原因。
- **下载或校验失败：**报告具体原因，请用户提供来源可核验的复权 CSV；不补零、不静默删标的或更换起始月。
- **只改变费率：**复用已有行情快照、标的、时间和其他规则，在新目录计算。
- **未恢复前高：**标注“截至期末未恢复”，同时保留实际观察截止日期。
- **没有有效 Stata：**保留 R 结果，说明可选模块的环境问题；不声称完成 Stata 复核。
- **询问当前买什么：**说明这次回测只比较过去规则的表现，可以研究另一组标的或另一段历史，不生成当前买卖或仓位建议。

</details>

<a id="reproducibility"></a>

## 可复现性与公开边界

原生 R 和 Python 已用六只 ETF 的同一快照核对 **4,529 个交易日**的净值、费用和收益，以及 **216 次调仓目标**；Stata 从派生路径独立复算指标和恢复事件。**v0.5.0 本地验证通过 196 项 Python 自动测试**（含 11 项新增 Stata 三代理模型测试），**5 个原生 R 测试文件全部通过**；六只 ETF、215 个月的三代理模型也经本机 Stata 独立复核通过。上方徽章显示当前主分支的检查状态。

**v0.5.1 稳定性更新：** 补强 CSV 来源范围、报告与下载数据的指纹核对、Python / R 测试边界，以及代理分析和大资金的数值处理。六 ETF 的 21 张基础结果表与旧版逐字节一致；完整修复内容见[更新记录](CHANGELOG.md)。

自动检查在提交 PR、更新 PR 或更新 `main` 时运行，也可手动启动。功能分支先补齐文件再提交 PR；同一 PR 或分支有新提交时，自动取消尚未完成的旧检查。徽章入口只显示 `main` 的运行记录；Actions 历史中的旧失败不会因后续修复而消失，应结合分支和提交判断。

| 公开提供 | 由研究者保存在本地 |
| --- | --- |
| 项目代码、合成数据生成器、研究摘要与图表 | 原始 ETF 行情、日度逐资产持仓与收益明细、供应商原始响应 |
| 派生组合结果、HTML 与 CSV、来源和文件指纹 | 私人学习记录、本机路径与原始执行日志 |
| 本项目的 Stata `.do` 文件及学习案例 | Stata 软件、学校或个人许可、账号与激活信息 |

MIT 许可适用于本项目代码。Stata 需要使用者自己的有效许可；已在 macOS Stata 19.5 上实际验证，Windows 启动选项有单元检查，尚未声称完成 Windows 授权实机验证。统计限制与复现方法见 [R 指南](docs/r-guide.md)和 [Stata 指南](docs/stata-guide.md)。

## 归档案例与项目导航

<details>
<summary><strong>原六只 ETF 归档研究：保留少跌也少赚的不利结果</strong></summary>

原 Python 案例以 600 个美元现金单位从 2008 年起连续持有，再划分三段历史。金额与新 R 研究的 10,000 美元起点、独立建仓窗口不能直接混用；以下数字保留原来的计算口径。

| 历史区间 | 等权年化收益 | 动量年化收益 | 等权最大回撤 | 动量最大回撤 |
| --- | ---: | ---: | ---: | ---: |
| 2008–2015 开发期 | 2.99% | 4.62% | −39.93% | −13.11% |
| 2016–2020 验证期 | 8.51% | 0.77% | −22.58% | −18.46% |
| 2021–2025 最终历史留出期 | 9.66% | 7.49% | −17.91% | −11.80% |

最终历史留出期中，动量回撤浅了 **6.11 个百分点**，年化收益低了 **2.17 个百分点**。这些区间已经查看过，不能再称为全新的样本外验证。

![2021–2025 年原归档研究的每日回撤，蓝色为 E，橙色为 M](docs/holdout-drawdown.png)

[查看归档案例的完整规则与结果](docs/case-study.md)。

</details>

<details>
<summary><strong>原 SPY / IEF / GLD 费用变化案例：2016–2020</strong></summary>

这是原 Python 示例，使用 2026-11-12 保存的 Yahoo Finance 美元复权行情，实际覆盖 2016-01-04 至 2020-12-31。提高费率后，等权组年化收益仍较高、恢复仍较快，两组最大回撤仍相当；它与上方六只 ETF 新研究的标的和区间不同。

| 每边费率 | 策略 | 扣费后年化收益 | 最大回撤 | 触底到恢复 | 见顶到恢复 |
| --- | --- | ---: | ---: | ---: | ---: |
| 0.10% | 等权 | 10.98% | −12.67% | 41 天 | 68 天 |
| 0.10% | 动量 | 5.65% | −12.67% | 111 天 | 138 天 |
| 0.25% | 等权 | 10.90% | −12.67% | 41 天 | 68 天 |
| 0.25% | 动量 | 5.40% | −12.67% | 111 天 | 138 天 |

新下载的行情可能因供应商修订而出现差异，复现时应使用同一份原始快照。

</details>

| 目录或文件 | 内容 |
| --- | --- |
| [`r/`](r) · [`cross-asset-etf-research.Rproj`](cross-asset-etf-research.Rproj) | 原生 R 引擎、RStudio 示例和 HTML 模板 |
| [`stata/`](stata) | 可选 Stata 指标复核、月度配对分析、三代理回归核对与注释案例 |
| [`src/etf_backtest/`](src/etf_backtest) · [`examples/`](examples) | Python 回测与合成示例 |
| [`.agents/skills/cross-asset-etf-research/`](.agents/skills/cross-asset-etf-research) | Codex Skill 与执行规则 |
| [`docs/reports/`](docs/reports) | 已发布的历史 HTML 与公开派生结果 |
| [`tests/`](tests) · [`tools/`](tools) | 验证、跨语言核对、打包与公开导出 |

**[打开研究报告](https://zhayuyun533-a11y.github.io/cross-asset-etf-research/)** · [安装 Skill](docs/installation.md) · [R 指南](docs/r-guide.md) · [市场暴露与经济环境](docs/exposure-guide.md) · [Stata 指南](docs/stata-guide.md) · [MIT 许可](LICENSE)
