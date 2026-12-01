# 市场暴露与经济环境研究

这一模块继续回答：两种策略在过去为什么呈现不同的收益和回撤？它把证据分成实际配置与收益贡献、ETF 市场代理关系、宏观环境描述三层。会计贡献能够解释收益如何加总；统计关系和环境分组不能证明因果，也不能据此生成现在的买卖或仓位建议。

## 先沿用一份已经完成的 R 研究

先按 [R 指南](r-guide.md)完成合成示例或真实历史比较。暴露研究需要原运行目录的四张组合表、`manifest.json`，以及仍保存在本地的 `_inputs/prices.csv`。它会重新运行同一份价格、规则、资金和费率，并核对净值、月收益、主要指标和恢复事件；不一致就停止。公开派生表本身不足以重新计算逐资产贡献，不从它们反推价格。

```bash
Rscript r/run.R exposure --run-dir runs/r-demo --output-dir runs/r-demo/exposure
Rscript r/run.R report --run-dir runs/r-demo --output runs/r-demo/report-with-exposure.html
```

`<原运行目录>/exposure/` 会被报告自动识别。放在其他位置时明确传入 `--exposure-dir`：

```bash
Rscript r/run.R report --run-dir runs/r-demo \
  --exposure-dir runs/r-demo/exposure --output runs/r-demo/report-with-exposure-2.html
```

所有输出目录和报告文件都选新名称。原有 R 回测及普通 HTML 不要求运行这一模块；旧结果缺少暴露附录时仍可正常阅读。独立 Skill ZIP 使用其实际 `assets/r/run.R` 路径。

## 实际配置和收益贡献怎样算？

当日收益使用前一交易日收盘后、今天涨跌发生前的实际持仓；首个建仓日从 100% 现金开始。收盘调仓后才买入的 ETF，不能被算作当天涨跌的来源。ETF 当日损益等于前收盘持仓价值乘以该 ETF 的当日复权收益，交易费单独列为负数。

逐日检查：各 ETF 与现金损益之和，减去交易费，必须等于组合资产的当日变化。月度贡献用该月的美元损益除以月初组合资产，各项加总等于组合真实月收益。全区间贡献用总美元损益除以初始资金，各项加总等于累计收益；**它不是 CAGR 的分解**。不能用“月均权重 × ETF 月收益”代替实际贡献，也不能把日贡献百分数直接相加当作月收益。

现金按原规则不计息，因此直接账面收益为零；这不表示现金没有影响收益取舍。与保持投资相比的机会成本，需要另行定义清楚的反事实，不能从零现金收益这一列推断出来。

分类表说明每只 ETF 属于什么资产类别。六只原标的的默认类别与发行人来源链接可在 `r/data/asset_classes.csv` 查到；REIT 股权与债券分别显示。未知 ETF 标记为 `Unclassified`，不根据代码猜分类。用户可提供三列映射 CSV：`Ticker,AssetClass,SourceURL`，通过 `--asset-map` 使用；其状态明确标为用户提供，而非独立核验。

## 三个市场代理回答什么问题？

真实历史固定使用 SPY、IEF、GLD 的完整月末到月末复权收益，分别作为美国股票、中期美国国债与黄金 ETF 代理。它们不涵盖所有全球股票、所有债券或所有风险来源。对 E、M 和 M−E 分别估计带截距的三代理原始月收益回归。

系数表示：在模型内控制另外两个代理后，本策略与某代理的历史共同变动关系；**它不是实际持仓百分比**。模型使用原始收益，未减无风险收益，截距不能称为风险调整后的 alpha。现金零收益列不作为回归因子，当月现金配置与表现的关系只做描述。

主设置为 Newey–West 6 阶，另列 3 / 12 阶敏感性；最少 36 个连续完整月份，t 区间自由度为 N−K（K 含截距）。首个建仓月中组合最初持有现金、执行日先建仓，与整月持有代理的起点不同，因此**只在这一层市场模型及环境描述中排除首个建仓月**。原来的组合累计收益、贡献表，以及 Stata 216 个月配对均值分析保留各自原口径。

若历史篮子包含三个代理，直接复用同一价格快照。缺代理时，实际配置和贡献仍可生成，代理模型明确标记缺失，不猜替代品。需要补充代理时，提供来源可核验且覆盖同一日历的复权 CSV 与匹配来源清单：

```bash
Rscript r/run.R exposure --run-dir runs/r-study --output-dir runs/r-study/exposure \
  --proxy-prices local-data/proxies/prices.csv \
  --proxy-provenance local-data/proxies/provenance.json
```

补充代理不会进入策略持仓或改变原回测篮子。缺月、重复月和非有限值不能静默删除；样本太短、代理矩阵秩不足或结果近似常数时保留明确状态，不制造统计显著性。合成示例使用三个 DEMOETF 作为虚构代理，不能把它们当作真实股票、债券或黄金市场证据。

方法参考：[Stata 官方 Newey–West 说明](https://www.stata.com/manuals/tsnewey.pdf)。

## 加入真实通胀、利率与衰退数据

从 FRED 官方观测下载并保存一份独立快照，再附加到真实历史运行中：

```bash
Rscript r/run.R macro-download --start 2008-01 --end 2025-12 \
  --output-dir local-data/macro-snapshot --allow-known-cpi-gap yes
Rscript r/run.R exposure --run-dir runs/r-study --output-dir runs/r-study/exposure \
  --macro-dir local-data/macro-snapshot
Rscript r/run.R report --run-dir runs/r-study \
  --output runs/r-study/report-with-economic-context.html
```

| 官方序列 | 本模块的含义与固定分组 |
| --- | --- |
| [CPIAUCSL](https://fred.stlouisfed.org/series/CPIAUCSL) | 美国城市消费者物价、季调指数。计算同比百分比，以 3% 为描述性分界，分为至少 3% 与低于 3%；这不是美联储目标值 |
| [FEDFUNDS](https://fred.stlouisfed.org/series/FEDFUNDS) | 日有效联邦基金利率的月均值，单位为百分比。相对上月变化大于 +0.05 个百分点为上升、小于 −0.05 为下降，其余为稳定；它不是目标利率加息周期 |
| [USREC](https://fred.stlouisfed.org/series/USREC) | 圣路易斯联储对 NBER 周期日期的月度解释，峰值之后至谷底的约定，1 为衰退、0 为扩张。保留来源和引用说明 |

下载会请求至少十二个月预热期以计算第一期 CPI 同比，并记录序列、单位、季调口径、实际下载地址、时间和文件指纹。保存后复用快照，不因每次下载的历史修订而混用数据。下载或覆盖失败时指出具体序列和缺失月份，要求来源可核验的数据，不插值、不补零，也不擅自缩短研究。

**已知的官方缺口：2025 年 10 月 CPI 未发布。** [BLS 说明](https://www.bls.gov/cpi/additional-resources/2025-federal-government-shutdown-impact-cpi-faq.htm)记录了政府停摆导致的这一缺失。上述示例显式使用 `--allow-known-cpi-gap yes`：保留完整 ETF 研究与该月利率、衰退值，CPI 和通胀分组留缺失，单独显示缺口数量，不纳入高低通胀比较。默认不传此选项时严格报错；它只允许这个有来源的特定缺口，不放行其他月份。若研究到 2026 年 10 月，该月 CPI 同比也会因为缺少前一年基数而留空，不推测填入。

**这些是下载时可见的修订后历史数据，按观测所属月份做事后分组。** 没有恢复当时真实发布版本或建模发布日期延迟；NBER 衰退认定也具有滞后性。分组不能当作当时已经知道的信号，不能用于预测、交易执行或新的无前视回测。真实宏观数据不附到虚构 ETF 演示上。

各环境只比较样本月份的平均收益、M−E 月均差、M 收益较高的历史频率、现金配置和最差单月收益，同时列出月份数量。少于 24 月的组标记样本有限；不做分组显著性检验，也不把不连续的月份拼成假想净值、CAGR 或最大回撤。分组的利率数据不会改变策略现金零息假设。

## 结果文件与分享

| 输出文件 | 内容 |
| --- | --- |
| `asset_map.csv` | ETF 与现金的类别、来源和分类状态 |
| `exposure_monthly.csv` | 各标的和现金的月均收益区间起点权重、月均收盘权重、月初 / 月末权重 |
| `attribution_monthly.csv` | 月度逐资产损益、费用和可加总收益贡献 |
| `attribution_summary.csv` | 全区间美元损益与累计收益贡献，单独列费用 |
| `market_factors.csv` / `market_panel.csv` | 固定代理月收益、配对组合月收益、现金权重和模型纳入标记 |
| `market_regimes.csv` | 股票、国债、黄金代理涨跌及 M 现金比例分组的描述统计 |
| `factor_coefficients.csv` / `factor_diagnostics.csv` | 三种模型的系数、固定 HAC 区间、拟合和不足状态 |
| `macro_monthly.csv` / `economic_regimes.csv` | 传入真实宏观快照时才生成的月度数据和环境描述 |
| `exposure_manifest.json` | 源研究与输出指纹、对账状态、代理与宏观口径、方法设置 |

有本机 Stata 19+ 及项目 Python 环境时，还可独立核对三代理回归：

```bash
python3 stata/factor_run.py --input-dir runs/r-study/exposure --output-dir runs/stata-factors
```

它使用 Stata 原生 `newey`，核对全部固定滞后下的系数、标准误、区间与拟合；成功后生成安全的 `factor_verification.json`。这与原来针对同月 M−E 均值的 [Stata 模块](stata-guide.md)是两项不同检查。回归仍由相同原始月收益、相同三只 ETF 代理和首月排除规则定义。

HTML 会核对附录与主研究的文件指纹和设置，旧附录不能接到新费率、新篮子或另一份净值上。公开分享月度派生结果与安全清单；日度每只 ETF 的持仓价值、收益和原始价格留本地，不把能重建完整日价格路径的细节打包出去。原始 FRED 响应与本地输入也不进入公开报告 ZIP。

[返回首页](../README.md) · [R 指南](r-guide.md) · [Stata 指南](stata-guide.md)
