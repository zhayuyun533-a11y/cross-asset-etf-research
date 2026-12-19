# 跨资产 ETF 策略研究助手

**动量筛选有没有少跌？如果少跌，是否也少赚了？**

用同一份历史复权行情，比较每月等权配置与十二个月绝对动量。Python 执行回测、费用比较和回撤恢复计算，Codex Skill 把自然语言问题转成可复跑的研究流程；已有规范组合 CSV 时，可选用本机 Stata 做独立统计分析。

[![Python checks](https://github.com/zhayuyun533-a11y/cross-asset-etf-research/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/zhayuyun533-a11y/cross-asset-etf-research/actions/workflows/tests.yml?query=branch%3Amain)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[下载 Skill](cross-asset-etf-research.zip) · [安装说明](docs/installation.md) · [六只 ETF 历史案例](docs/case-study.md) · [Stata 使用说明](docs/stata-guide.md) · [第八阶段收益归因](docs/phase8.md)

## 能研究什么

| 研究问题 | 输出 |
| --- | --- |
| 动量过滤是否少跌、少赚？ | 扣费后累计收益、年化收益、波动率和最大回撤 |
| 跌下去以后，多久恢复前高？ | 各自的见顶、触底、恢复日期及两种恢复时长 |
| 提高买卖费用会改变收益排名吗？ | 每边 0 / 5 / 10 / 20 bp 情景，以及用户指定费率的对照 |
| 换一组 ETF 或研究区间呢？ | 指定标的与起止月份的完整区间比较 |
| 怎样让别人复跑？ | CSV 结果、行情来源、运行设置及输入文件 SHA-256 |

历史行情范围为美国上市、美元计价、使用共同交易日历的 ETF。合成示例使用虚构价格，只用于检查环境和理解读表。

## 快速开始

在仓库根目录使用 Python 3.11 或更新版本：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[test]"
python -m etf_backtest.demo runs/demo
```

Windows 使用 `.venv\Scripts\Activate.ps1` 激活环境。首次安装需要取得项目依赖；安装完成后，合成示例无需下载市场行情。每次选择新的输出目录。

先打开 `runs/demo/results/performance.csv` 看收益和风险，再查看 `drawdown_events.csv` 中的回撤和恢复日期。终端也会打印百分比摘要。

安装 [Codex Skill](docs/installation.md) 后，可以这样提问：

> 用 $cross-asset-etf-research 跑合成示例，比较等权与动量的收益、最大回撤和恢复情况，说明数据是虚构的，并告诉我结果文件在哪里。

## 比较真实 ETF

先下载包含预热期的日频复权行情，再对同一份快照运行比较：

```bash
python -m etf_backtest.market_data \
  --tickers SPY IEF GLD --start 2016-01 --end 2020-12 \
  --output-dir local-data/three-etfs

python -m etf_backtest compare \
  --prices local-data/three-etfs/prices.csv \
  --provenance local-data/three-etfs/provenance.json \
  --tickers SPY IEF GLD --start 2016-01 --end 2020-12 \
  --input-kind historical --verify-us-calendar \
  --output-dir runs/three-etfs
```

也可提供自己的复权 CSV，字段为 `Date, Ticker, Adj Close`，日期使用 `YYYY-MM-DD`。确认上市市场、美元币种和复权字段，并保存来源记录。起止月份均包含在研究内；例如 2016 年 1 月开始，需要 2014 年 12 月作为第一条动量信号的回看端点。覆盖不全时会指出问题，不自动补价或缩短区间。详见[行情说明](.agents/skills/cross-asset-etf-research/references/market-data.md)。

费用变化只需复用同一份快照、标的和区间，另选输出目录：

```bash
python -m etf_backtest compare \
  --prices local-data/three-etfs/prices.csv \
  --provenance local-data/three-etfs/provenance.json \
  --tickers SPY IEF GLD --start 2016-01 --end 2020-12 \
  --input-kind historical --verify-us-calendar --fee-bp 25 \
  --output-dir runs/three-etfs-25bp
```

`25 bp` 表示买入和卖出各收成交金额的 0.25%。`performance.csv` 始终保留每边 10 bp 的主情景；指定费用与主情景的 CAGR、最大回撤和恢复对照见 `fee_comparison.csv`。

## 两种策略的共同规则

| 规则 | 设置 |
| --- | --- |
| 等权 E | 每月将所有 ETF 各调回 `1/N` |
| 动量 M | 月末复权价相对十二个月前月末涨幅严格大于零，保留 `1/N`；其余份额留现金，通过者不重新分摊 |
| 信号与执行 | 月末形成信号，下一个共同交易日收盘调仓；旧持仓先获得进入执行收盘的收益 |
| 初始资金 | 固定 600 现金单位；真实行情研究按美元计 |
| 现金与期末估值 | 现金利息为零；期末按收盘价估值，不额外假设清仓费用 |
| 费用 | 买入和卖出分别按 ETF 成交金额收费，主情景每边 10 bp |
| 恢复 | 各自使用自己的峰、谷与首次恢复日，时长为自然日；未恢复和无回撤分别标记 |

完整口径见 [Python 比较流程](.agents/skills/cross-asset-etf-research/references/price-only.md)及[归档研究方法](.agents/skills/cross-asset-etf-research/references/methodology.md)。

## 结果文件

| 文件 | 内容 |
| --- | --- |
| `performance.csv` | 每边 10 bp 的扣费收益、波动率、最大回撤 |
| `fee_sensitivity.csv` | 各费率下 E / M 的年化收益及其差值 |
| `drawdowns.csv` | 两组每日回撤 |
| `drawdown_events.csv` | 最深回撤的峰、谷、恢复状态和时长 |
| `fee_comparison.csv` | 使用 `--fee-bp` 时额外生成的费用与恢复对照 |
| `run_manifest.json` | 设置、实际日期、软件版本及输入指纹 |

CSV 收益使用小数，`0.05` 代表 5%；年化收益差用百分点解释。输入行情、原始供应商响应与私人运行记录保存在本地。

## 原六只 ETF 案例

原研究使用 DBC、EFA、GLD、IEF、SPY、VNQ，连续运行 2008–2025 年，并划分开发、验证和最终历史留出期。2021–2025 年留出期每边 10 bp 的结果如下：

| 策略 | 年化收益 | 最大回撤 | 触底到恢复 | 见顶到恢复 |
| --- | ---: | ---: | ---: | ---: |
| 等权 E | 9.66% | −17.91% | 521 天 | 702 天 |
| 动量 M | 7.49% | −11.80% | 281 天 | 813 天 |

![2021–2025 年历史留出期的回撤](docs/holdout-drawdown.png)

这段历史里，动量少跌也少赚；触底后的恢复更快，但从各自高点到恢复的总时间更长。[完整案例](docs/case-study.md)保留不利结果、阶段指标和来源说明。复现归档数字需要同一份 2026 年 10 月 23 日的 Yahoo Finance 行情快照及开发期目标权重；新下载行情可能受供应商修订影响。

## 可选 Stata 分析

`stata/research.do` 独立计算组合指标、恢复事件及同月 M−E 收益差，使用固定 Newey–West 6 阶主结果和 3 / 12 阶敏感性。需要自己的有效 Stata 19+ 许可。

这一入口读取[规定格式的组合 CSV](docs/stata-guide.md)，需要先准备日度净值和月度收益；Python 默认的结果目录不能直接作为它的输入。`stata/run.py` 可冻结输入、与参考指标核对并保存指纹。普通 Python 回测无需 Stata。

## 开发与打包

```bash
python -m pytest -q
python tools/build_skill_bundle.py dist/skill-bundle
```

打包工具输出完整 Skill 文件夹和 ZIP，仅包含项目源码、文档和归档案例，不包含私人行情或软件许可。项目结构：

| 目录 | 内容 |
| --- | --- |
| `src/etf_backtest/`、`examples/` | Python 回测、行情下载和合成示例 |
| `.agents/skills/cross-asset-etf-research/` | Codex 执行流程与环境设置 |
| `stata/` | 可选的组合 CSV 统计分析 |
| `docs/` | 安装说明、历史案例和 Stata 输入说明 |
| `tests/`、`tools/` | 自动检查与打包工具 |

历史结果描述指定数据、区间与规则下的取舍，不代表未来收益或现在的买卖建议。代码采用 [MIT 许可](LICENSE)。
