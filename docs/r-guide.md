# 用 R / RStudio 运行研究

这条路线在 R 中直接下载、校验和计算，不调用 Python。建议先跑合成数据，确认环境可用，再处理真实 ETF 行情。完整代码来自仓库的 `r/`；独立 Skill ZIP 中对应 `assets/r/`。

## 在 RStudio 中开始

1. 安装 [R](https://cran.r-project.org/)，再安装 RStudio。
2. 下载并解压整个仓库，打开 `cross-asset-etf-research.Rproj`。项目根目录应能看到 `r/`。
3. 在 RStudio 的 Console 中运行：

```r
source("r/setup.R")
source("r/example.R")
```

`setup.R` 从 CRAN 准备 `jsonlite`、`digest`、`ggplot2`、`knitr`、`rmarkdown`。`example.R` 演示合成数据流程。合成数据是虚构价格，用来学习运行、看表和检查图表。再次运行时使用新的输出目录；要调整标的、日期、初始资金或费用，使用下面的命令或参考 `example.R`。

## 用终端跑合成示例

以下命令都在仓库根目录执行：

```bash
Rscript r/setup.R
Rscript r/run.R demo --output-dir runs/r-demo
```

`Rscript` 是 R 自带的命令。若系统找不到它，使用 R 安装目录中的完整路径。Windows PowerShell 调用带空格的完整路径时，在前面加 `&`。使用独立 Skill 时，把命令中的 `r/run.R` 改为 `.agents/skills/cross-asset-etf-research/assets/r/run.R`，`setup.R` 同理；结果仍写入当前项目的 `runs/`。

## 下载并冻结真实行情

以下例子使用美国上市、美元计价的六只 ETF：DBC、EFA、GLD、IEF、SPY、VNQ。研究月份为 2008 年 1 月至 2025 年 12 月，下载器还会请求形成首个动量信号所需的历史数据。

```bash
Rscript r/run.R download --tickers DBC EFA GLD IEF SPY VNQ \
  --start 2008-01 --end 2025-12 --output-dir local-data/r-snapshot
```

下载器使用 Yahoo Finance 日频复权收盘价，记录来源、获取时间、覆盖日期和文件指纹。下载后保留 `prices.csv`、`provenance.json` 和本地原始响应。供应商可能修订历史数据，复现时应使用已冻结的文件。遇到服务限流或覆盖缺失时，请保留诊断信息；不要用未复权收盘价填补。

也可使用来源可核验的本地 CSV，列名为 `Date`、`Ticker`、`Adj Close`。日期使用 `YYYY-MM-DD`，每只 ETF 在所需共同交易日均需有唯一、有限、正的价格，并提供复权口径、美国上市和美元计价的来源记录。历史比较会校验美国交易日历；真实行情缺失时不会把缺口当作现金收益，也不会自动改变篮子或起始月份。

## 比较两种策略

```bash
Rscript r/run.R compare --prices local-data/r-snapshot/prices.csv \
  --provenance local-data/r-snapshot/provenance.json \
  --tickers DBC EFA GLD IEF SPY VNQ --start 2008-01 --end 2025-12 \
  --input-kind historical --initial-capital 10000 --fee-bp 10 \
  --output-dir runs/r-study
```

`--initial-capital 10000` 表示初始 10,000 美元，可改为其他正数。`--fee-bp 10` 表示买入和卖出各收成交金额的 0.10%；25 bp 即 0.25%。结果同时保留标准的 0、5、10、20 bp 费用对照。指定其他费用时，`summary.csv`、滚动窗口和 HTML 使用该费用，`fee_tables.csv` 中仍可对照 10 bp。只改费率时，继续使用相同价格快照和其他设置，在新的输出目录运行。每次运行也会在结果目录的 `_inputs/` 中保存冻结价格及可用的来源文件。

E 每月把每只 ETF 恢复为 `1/N`。M 按上一月实际月末价格相对 12 个月前月末价格的涨幅筛选：严格大于零的 ETF 保留 `1/N`，其余份额进入零息现金。信号在下一个共同交易日收盘时执行；此前持仓先获得进入该收盘价的涨跌，再扣交易费并调仓。期末按最后收盘价估值，不另收假设清仓费。

### 怎样读 36 / 60 个月结果

每个入场月都重新从现金开始，分别持有连续 36 或 60 个完整自然月，计入该窗口自己的入场费用和初始高点。比如 2008 年 1 月的 36 个月窗口到 2010 年 12 月结束。E / M 比较相同的完整窗口；历史不足、期末不足的窗口不加入分母。

这些窗口彼此重叠，所以历史胜出比例是样本描述，不是独立试验得到的未来胜率。恢复只观察到各自窗口末；“截至期末未恢复”不表示永不恢复。阅读恢复统计时同时检查已恢复、未恢复和无回撤事件的数量，不能只比较已恢复事件的平均天数。

## 导出 HTML 报告

先安装 [Quarto](https://quarto.org/docs/get-started/)。CSV 结果生成后，在仓库根目录执行：

```bash
Rscript r/run.R report --run-dir runs/r-study --output runs/r-study/report.html
```

报告命令处理路径并调用 Quarto，输出文件应选择新的路径。独立 Skill 使用 `assets/r/run.R` 的实际路径。报告读取现有 CSV，不重新下载行情或改变回测；生成的独立 HTML 可在浏览器打开和分享。

也可直接运行 `quarto render r/report.qmd -P "run_dir:/完整路径/runs/r-study" --output report.html`。这里必须把参数换成运行目录的绝对路径；独立 Skill 使用 `assets/r/report.qmd` 的实际路径。

也可直接查看[已发布的六只 ETF 报告](https://zhayuyun533-a11y.github.io/cross-asset-etf-research/)。公开版本只包含派生研究结果，不附原始行情或本机私人路径。

## 结果文件

| 文件 | 用途 |
| --- | --- |
| `summary.csv` | 各策略累计收益、年化收益、年化波动率、最大回撤、期末金额 |
| `portfolio_daily.csv` | 每日组合净值、收益、费用、现金权重、换手及回撤 |
| `monthly_returns.csv` / `annual_returns.csv` | 组合月度 / 年度复合收益 |
| `rolling_windows.csv` | 每月独立入场 36 / 60 个月的完整窗口结果 |
| `rolling_comparison.csv` | E / M 在相同窗口的比较与汇总 |
| `drawdown_episodes.csv` / `recovery.csv` | 回撤事件及最大回撤的峰、谷、恢复日期和状态 |
| `allocation_summary.csv` / `target_allocations.csv` | 资产与现金配置摘要及调仓目标 |
| `trade_statistics.csv` | 组合交易和费用统计 |
| `etf_annual_returns.csv` | 单只 ETF 年度收益 |
| `etf_max_drawdown.csv` | 单只 ETF 最大回撤 |
| `etf_correlations.csv` | 单只 ETF 收益相关性 |
| `etf_selection_rates.csv` | ETF 在动量信号中的入选频率 |
| `fee_tables.csv` | 0 / 5 / 10 / 20 bp 及指定费用的比较 |
| `manifest.json` | 输入类型、资金、费用、实际日期、来源和文件指纹 |

CSV 中收益、回撤和权重是小数，`0.10` 为 10%，`-0.05` 为 −5%；年化收益差换成百分数后按“百分点”解释。总收益包含首次建仓费；年化波动率排除首次纯费用行。年化收益按实际经过天数除以 365.25 计算。最大回撤相对该路径此前高点，初始扣费前现金也可构成高点。

## 与原归档案例的关系

[原六只 ETF 案例](case-study.md)保留 Python 引擎、2008 年 600 单位初始现金及连续净值划分开发 / 验证 / 留出期的口径。新 R 主研究默认初始资金为 10,000 美元，滚动窗口则逐个独立建仓。这些口径对应不同问题，金额和窗口结果应分别阅读。复现原归档数字还需要同一份原价格快照与开发期目标权重；仅换用相同代码不能保证新下载行情复现旧快照。

[返回首页](../README.md) · [在 Codex 中安装](installation.md)
