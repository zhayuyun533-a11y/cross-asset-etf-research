# 更新记录

## 1.0.0 · Tail risk and research synthesis

Research title: **Dynamic Portfolio Risk Management and Momentum Strategies across Market Regimes** / **不同市场环境下的动态投资组合风险管理与动量策略研究**.

- Add historical 95%/99% daily VaR and fractional-boundary Expected Shortfall for the original E/F/C/M USD 600 whole-share accounts. Keep account-specific tails separate from returns on a common selected date set and preserve the first day's fees in wealth and drawdown.
- Reuse the completed eight research stages, frozen execution paths, dividend timing and prospective tracking protocol. Separate retrospective market regimes and historical subperiods from genuinely new observations.
- Add a Python-to-native-Stata tail-risk workflow, synthetic example, independent archive check, reproducibility evidence and an English report with a one-page executive summary.
- Package the current Python/Stata runtime as an installable Codex Skill with an explicit file allowlist, content manifest and reproducible ZIP. Raw prices, daily holdings, private archives and local logs are excluded.
- Provide the v1.0.0 research materials with an updated README, complete English report and executive summary. Preserve dated local acceptance as historical evidence; no live returns or strategy-superiority claim is added.
- Correct native Stata batch invocation for Windows while retaining the POSIX workflow and original calculations.

## 2026-12-15 · 0.8.0 报告补充

新增 `stata/report.py`，核对批次和输入输出文件指纹后，生成离线表格及报告清单。未指定 Stata 批次时仅显示 Python 绩效，并把统计状态标为 `not_run`。交易逻辑及冻结数据保持不变。

## 2026-12-13 · 0.8.0

新增 `stata/report.do`，从已经核对的 C 组批次生成历史绩效表、同月差值表、区间图和多档费用与滞后期的敏感性表。新增 `--exposure`，从相同行情提取 SPY、IEF、GLD，交由 Stata 对 E、M、C 和三个差值直接估计，并用 NumPy 复核。保留既有入口。

## 2026-12-13 · 0.7.0

新增可选的 `--decompose`。Python 通过原回测引擎生成 C 的独立路径和调仓记录。Stata 复算 C 的收益风险，按费率和历史区间估计三组月度差值，逐月检查分解恒等式。原有 E/M 复核流程保持可用。

## 2026-12-12 · 0.6.0

新增 `--export-stata` 和 `stata/run.py --run-dir`。同一次回测可以按全部费率生成 E/M 组合表，校验输入指纹后批量复核。单费率接口保留。修复 Stata 在高精度净值下可能遗漏回撤高点日期的问题。

## 2026-12-11

项目精简为 Python 回测与可选 Stata 研究。保留等权与十二个月绝对动量规则、费用敏感性、回撤恢复和原六只 ETF 的 Python 归档案例。安装包仅包含当前流程所需的代码与参考材料。
