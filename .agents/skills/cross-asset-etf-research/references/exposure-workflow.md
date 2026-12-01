# 市场暴露与经济环境

用于用户询问股票、国债、黄金与现金配置如何关联历史策略表现，或希望解释收益贡献、三代理敏感度、通胀 / 利率 / 衰退环境时。先定位实际 `<r-directory>`；源码为 `r/`，Skill 安装包为 `assets/r/`。不改变既定篮子、信号、费用、现金零息或执行时点。

## 执行

已有原生 R 研究后：

```bash
Rscript "<r-directory>/run.R" exposure --run-dir "<original-R-run>" --output-dir "<new-exposure-directory>"
Rscript "<r-directory>/run.R" report --run-dir "<original-R-run>" \
  --exposure-dir "<new-exposure-directory>" --output "<new-report.html>"
```

原运行需四张组合 CSV、manifest 和本地冻结 `_inputs/prices.csv`。入口按同一资金、费率、月份和代码重跑，核对净值、月收益、汇总和恢复后才允许附录成功；来源或价格指纹不匹配就停止。只有公开派生表时不反推原价格，说明需要同一份原行情与本地原运行。旧 R 结果不提供新表时，普通报告仍可生成；不能从平均权重伪造贡献。

需要真实经济环境时，先取得或复用用户授权的独立 FRED 快照：

```bash
Rscript "<r-directory>/run.R" macro-download --start YYYY-MM --end YYYY-MM --output-dir "<new-macro-snapshot>"
Rscript "<r-directory>/run.R" exposure --run-dir "<original-R-run>" \
  --macro-dir "<macro-snapshot>" --output-dir "<new-exposure-directory>"
```

序列固定 CPIAUCSL / FEDFUNDS / USREC，来源为 FRED 官方，保留 BLS / Federal Reserve / StLouisFed 与 NBER 解释的引用。CPI 同比至少需十二个月历史；利率用有效利率月均变化。缺月、重复或数值缺失明确报错，不填值、不取静默交集。下载失败请求来源可核验的月度 CSV 和清单，不改用无来源的数值。不能把真实宏观数据贴到虚构 ETF 上。

例外需明确知情：BLS 官方说明 2025-10 CPI 未发布。请求覆盖该月时先说明影响，由用户决定是否保留完整回测并单列通胀未知月份。用户选择该处理后，可用 `macro-download ... --allow-known-cpi-gap yes` 显式记录这个特定例外，其他缺失仍报错。缺值不插补、不纳入高低通胀均值，利率与衰退保留全样本；2026-10 同比若缺前一年基数也应标未知。复用已记录该选择的快照时不重复索取确认。

## 计算边界

- **实际暴露：**当日收益区间起点用前收盘实际持仓；首日全为现金。月均区间起点权重与月均收盘权重分开命名。默认六 ETF 分类附发行人来源；未知标的 Unclassified。`--asset-map CSV` 三列 Ticker,AssetClass,SourceURL，明确标为 user_supplied。
- **会计贡献：**上一收盘资产价值乘当日复权收益，交易费单列负数；每日金额对账组合变化。月损益除月初 NAV 加总到实际月收益，全区间损益除初始现金加总到累计收益；不是 CAGR 分解。现金收益为零不代表现金机会成本为零，不作未经定义的因果归因。
- **市场代理：**历史固定 SPY / IEF / GLD；篮子缺代理时实际配置与贡献可继续，代理模型标缺失。补充代理用 `--proxy-prices CSV --proxy-provenance JSON` 并校验来源、美元、日历及指纹，不把代理加入交易篮子。合成仅用 DEMOETF1/2/3 并标为虚构。
- **回归：**E、M、M−E 原始月收益对三个代理带截距回归。系数不是持仓百分比，截距不是无风险调整后 alpha。固定 HAC6 主结果与3/12敏感性，最低36连续完整月，自由度 N−K 含截距。只排除首个建仓月并记录；原累计收益与既有 Stata216月配对均值口径不变。秩不足、常数结果、短样本保留状态，不删因子、不挑显著滞后。
- **经济分组：**CPI同比>=3%/<3%；FEDFUNDS月均变化>+.05pp/<−.05pp/其余；USREC1/0衰退扩张。阈值预设、非优化，也不是通胀目标或政策目标利率周期。股票/债券/黄金涨跌组和当月现金比例组亦为描述。
- **回看限定：**下载时修订后宏观历史按观察月合并；没有当时版本和发布日期滞后。USREC事后认定，所有环境分组只作事后解释，不能作为当时可用信号。不连续组只给平均月收益/差值/频率/现金/最差单月与N；N<24标样本有限。不拼接CAGR/回撤、不做因果或分组显著性结论，历史频率不是未来概率。

## 交付

先回答实际配置和贡献，再解释β与经济环境的不同问题。报告关键数字、样本月数、首月排除、单位及来源；明确区分美元、收益小数、百分比与百分点。提供月度暴露、逐资产贡献、代理系数、环境表及清单下载。附录必须与主研究四张组合 CSV、价格指纹、资金和费率一致。

公开仅月度派生结果、安全来源清单与图表。排除 `_inputs/`、原价格、日度每只ETF的持仓与收益明细、供应商原始响应、私人路径、Stata 原始日志和许可。普通 R / Python 路线及原 Stata配对均值功能保持可用；没有外部宏观或 Stata时说明实际可用范围，不伪造。

按需用本机 Stata 独立核对新回归：源码 `python3 stata/factor_run.py --input-dir EXPOSURE --output-dir FRESH`；独立包用 `assets/stata/factor_run.py`。可用 `--stata` 指定实际执行文件。它沿用同一模型和固定滞后，输出系数、拟合与安全核对 JSON，不索取许可、不公开原始日志。原配对均值与三代理回归的 N、自由度和问题不同，不混用结论。
