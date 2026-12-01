---
name: cross-asset-etf-research
description: Use when comparing historical equal-weight and 12-month momentum strategies for US-listed USD ETFs, studying entry windows, recovery, fees, asset contributions, market exposures or retrospective inflation/rate/recession environments, running native R reports, or adding optional native Stata replication and monthly-return inference.
---

# 跨资产 ETF 策略研究助手

使用原生 R 引擎比较 E（每月等权）与 M（12 个月绝对动量）。M 仅给动量严格大于零的 ETF 保留 `1/N`，其余份额留在零息现金。两组使用相同复权价格、执行日期与每边费用。保留原 Python 引擎和 600 单位归档研究；本机 Stata 是可选的统计复核与月度收益差研究模块。

## 选择流程

- **首次使用、R / RStudio。** 新研究和 HTML 默认走 R。按[环境说明](references/runtime.md)定位源码或安装包的 R 目录，再读 [R 流程](references/r-workflow.md)。检查新安装时先跑合成示例，再获取真实行情；明确标注虚构输入和结果。普通 R 流程无需 Python 或 Stata。
- **新的历史比较。** 使用用户指定的美国上市、美元计价 ETF 和起止月份；仅给年份时包含当年 1–12 月。默认初始资金 10,000 美元，可修改。优先使用来源可核验的用户复权 CSV，否则获取 Yahoo Finance 行情。按[行情说明](references/market-data.md)核验来源、上市地、币种与覆盖。R 自动检查内附美国交易日历。
- **改变费用、资金或复跑。** 定位原冻结 CSV、来源记录和清单，核对价格指纹，保留其他设置。R 输入位于 `<run>/_inputs/`，输出选择新目录。费率用 `--fee-bp`，0.25% 即每边 25 bp；在 `fee_tables.csv` 与 10 bp 对照。缺失原快照时索取保存文件；重新下载应视为另一份比较。
- **Stata 复核或统计研究。** 用户需要 Stata 学习、指标复核或月度收益差区间时，读 [Stata 流程](references/stata-workflow.md)。从现有 R 派生结果开始，不重新下载价格或改变持仓；需要有效的本机 Stata 19 或更新版本及 Python 入口。Stata 不可用时说明实际原因，仍可阅读 R 结果。不能声称已经运行 Stata，也不索取许可或账号。
- **市场暴露与经济环境。** 用户需要实际配置、收益贡献、股票/债券/黄金代理敏感度，或通胀/利率/衰退环境研究时，读[暴露与环境流程](references/exposure-workflow.md)。复用原 R 冻结价格与设置并对账；真实宏观数据另存 FRED 快照，仅作修订后历史的事后解释，不当作当时已知信号。实际持仓权重、会计贡献与统计 β 分开解释，现金零收益不等于零机会成本。
- **Python 或归档研究。** 用户明确选择 Python 时，读 [Python 比较](references/price-only.md)及[环境说明](references/runtime.md)。归档解释使用安装包的 `references/case-study.md` 或源码的 `docs/case-study.md`。仅在用户要求时按[归档规则](references/methodology.md)复跑原 600 单位连续路径，数字与新 R 研究分别标注。

## 执行与检查

通过 `Rscript "<r-directory>/run.R"` 调用 R；Python 使用实际环境路径。Skill 可能安装在当前项目之外，先确认绝对位置，不假定工作目录内存在 `r/`。报告成功前检查退出状态与实际输出清单；Stata 还需入口完成文件指纹及跨语言核对。

保留用户篮子和结束月份。历史不足时报告具体 ETF、缺失日期及影响，给出最早已验证候选起始月，等用户确认后再缩短区间。不悄悄补价格、改日期或删标的。

R 的 36 / 60 个月窗口按月独立入场，每个从现金重新开始，包含自身建仓费和扣费前资金高点。E / M 使用相同完整窗口，恢复观察止于该窗口末。读取滚动表，不把连续净值切片当成新投资。重叠窗口仅描述样本，不是独立观测或未来胜率，也不用于普通独立样本 t 检验。

## 解释与交付

先用用户的语言说明哪组扣费后年化复合收益更高、哪组最大回撤更浅。最大回撤解释为“从此前高点到低点，最多跌了多少”。恢复分别使用各自峰、谷和首次恢复日，先说触底到恢复，再说见顶到恢复。未恢复写“截至期末未恢复”，与无回撤区分；两组都未恢复时不能判断谁恢复更快。

默认每边 10 bp，展示 0 / 5 / 10 / 20 bp 对照及收益排名是否变化。指定新费率时，先说明相对 10 bp 的判断是否改变，再给数字。R 的 `summary.csv`、窗口与 HTML 使用指定费用；`fee_tables.csv` 包含基准和全部费用情景。原 Python 的 `performance.csv` 仍是 10 bp。数值噪声按并列处理，结论与显示精度一致。

Stata 配对均值附录说明平均的对象是**同月 M−E 收益差**，不是 CAGR 差或因果收益；固定 HAC6 主设置、3/12 敏感性，至少24连续完整月。三代理市场模型是另一口径：排除首个建仓月，至少36月，t自由度 N−K 含截距，系数不是持仓权重，原始收益截距不是风险调整后 alpha。短样本/常数/秩不足明确标记。已查看的开发、验证和留出历史仅作描述，不包装为新验证；宏观环境不得拼接不连续组的 CAGR 或回撤。

注明输入类型、资金及美元口径、实际日期、预热覆盖、行情来源及获取时间、每边费用。链接本地结果表、清单与冻结输入以便复跑。HTML 的 Stata/暴露附录必须对应同一份 R 结果指纹与设置。公开仅 HTML、月度暴露与贡献等派生 CSV、安全清单；排除 `_inputs/`、原始价格、日度逐 ETF 持仓与收益明细、供应商响应、本机路径、Stata 原始日志、软件及许可。

结合配置、交易与单 ETF 统计解释历史取舍，区分关联与因果。遇到“现在买什么、配多少”时说明本次历史比较无法作出该判断，可继续比较另一组 ETF 或区间，不生成当前买卖建议或仓位方案。
