---
name: cross-asset-etf-research
description: Compare historical equal-weight and 12-month momentum strategies for US-listed USD ETFs with Python, study fees and drawdown recovery, replay the six-ETF archive, or analyze prepared portfolio CSVs with optional native Stata.
---

# 跨资产 ETF 策略研究助手

使用 Python 比较 E（每月等权）与 M（12 个月绝对动量）。M 仅给动量严格大于零的 ETF 保留 `1/N`，其余份额留在零息现金。两组使用相同复权价格、执行日期与每边费用。初始资金固定为 600 现金单位，真实行情按美元计。

## 执行流程

- 首次使用先读[环境说明](references/runtime.md)，确定实际解释器和源码位置，运行合成示例并明确标注虚构输入与结果。
- 新比较按 [Python 比较](references/price-only.md)执行。保留用户指定的 ETF 与起止月份；只给年份时包含当年 1–12 月。行情按[来源与覆盖规则](references/market-data.md)核验，优先使用来源可核验的复权 CSV，否则尝试 Yahoo Finance。历史数据使用 `--verify-us-calendar`。
- 改费用时，复用原冻结 CSV 与来源记录并核对指纹，选择新输出目录。`--fee-bp 25` 表示每边 0.25%；主情景 `performance.csv` 保持 10 bp，额外费率见 `fee_comparison.csv`。
- 只有用户要求时，按[归档规则](references/methodology.md)复跑原六只 ETF 的连续净值路径。解释数字时查源码 `docs/case-study.md` 或安装包 `references/case-study.md`，并保留原快照与阶段口径。
- 用户明确需要 Stata 时，读 [Stata 流程](references/stata-workflow.md)。它读取规范组合 CSV；默认 Python 输出不能直接传入。需要本机有效 Stata 19+ 许可，不索取账号或许可。未运行时不得声称已经完成统计复核。

历史不足时，报告缺失标的、日期及其影响，给出最早已验证候选起始月，等用户确认后再缩短区间。不悄悄补价格、改日期或删除标的。

## 解释与交付

先说明哪组扣费后年化收益更高、哪组最大回撤更浅。最大回撤解释为从此前高点到低点最多跌了多少。恢复分别使用各自峰、谷和首次恢复日，先说明触底到恢复，再说明见顶到恢复；未恢复与无回撤分别解释。

默认比较每边 0 / 5 / 10 / 20 bp。指定新费率时，先说明相对 10 bp 的判断是否改变，再给数字。CSV 小数转成百分比，收益差用百分点；数值噪声按并列处理。

核对命令退出状态与实际结果文件。交付结果表、运行清单与冻结输入的位置，注明合成或历史输入、实际区间、资金口径、预热覆盖、行情来源和费用。复现需要原价格快照，重新下载应作为另一份比较。

Stata 的同月 M−E 算术均值不是 CAGR 差、因果收益或未来保证。固定 HAC6 主设置、3/12 敏感性，至少 24 个连续完整月；短样本与常数差值保留明确状态。

仅分享用户授权的派生结果。原始行情、供应商响应、本机路径、原始执行日志和软件许可留在本地。解释历史取舍时区分关联与因果；本项目不根据历史结果生成当前买卖或仓位建议。
