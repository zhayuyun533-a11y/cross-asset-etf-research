# 可选 Stata 复核与月度收益差研究

适用于用户希望学习 Stata、复核已有 R 指标，或估计同月 M−E 收益平均差的请求。普通 R 回测与 HTML 不需要 Stata；首次检查安装仍先跑 R 合成示例。统计由本机 Stata 原生执行，Python 入口仅准备、调用并核对。这里不生成持仓，不是第三套独立回测引擎。

## 定位与执行

从[环境说明](runtime.md)确认本 Skill 的实际位置。源码使用仓库根目录的 `stata/`；独立安装包使用 `<skill-directory>/assets/stata/`。入口为 `run.py`，原生分析为 `research.do`，学习示例为 `example.do`。需要本项目的 Python 3.11 或更新版本环境（含 NumPy、pandas）及已安装激活的 Stata 19 或更新版本。源码用 `"<python>" -m pip install -e "<repository-directory>"` 安装依赖，独立 Skill 按环境说明准备 Python，再使用其实际路径。

```bash
"<python>" "<stata-directory>/run.py" \
  --input-dir "<R-run-directory>" --output-dir "<new-stata-directory>" \
  --stata "<absolute-Stata-executable>"
```

可省略 `--stata` 尝试发现本机安装；发现失败时报告原因，并请求实际可执行文件路径。不能猜测 SE / MP 文件名或把应用文件夹当作可执行文件。许可未激活时，由用户在 Stata 自身界面处理，不请求账号、序列号或授权文件；继续保留可读的 R 结果，不伪造 Stata 运行。

入口为 Windows 选择 `/e` 自动退出，为 macOS / Unix 选择 `-b`；见 [Stata 官方 Windows 批处理说明](https://www.stata.com/support/faqs/windows/batch-mode/)。实际已授权运行验证来自 macOS Stata 19.5；Windows 启动选择仅有单元检查，不声称已在 Windows 授权环境执行。

输出目录必须尚不存在。初始资金来自输入 `manifest.json`，不另传资金参数。需要改费用、资金、篮子或区间时，先按 [R 流程](r-workflow.md)形成新的研究，再运行对应 Stata；不能直接改 Stata 表格。

## 输入与核对

输入目录需包含以下同次 R 输出：

- `portfolio_daily.csv`：组合日度净值、收益及费用；
- `monthly_returns.csv`：组合月度收益；
- `summary.csv`、`recovery.csv`：待复核指标及最大回撤恢复事件；
- `manifest.json`：资金、币种、费用、数据类型、期间及来源。

源码仓库的 `docs/reports/data/` 可用作已公开真实案例；它只有批准公开的派生结果，不是原始 ETF 行情。用它可离线复核统计，不能声称从原价格重跑了交易。合成 R 结果仍标为 `synthetic`，不能解释成真实市场证据。

入口冻结上述五份文件并记录指纹；检查恰好 E / M 两组、日历一致、净值与日收益相符，月度无缺失、重复、断月或无法配对。错误时报告具体问题，不补零、不插值、不静默删除月份。对照 R 的主要指标与恢复事件后才写成功状态。仅 Stata 进程退出为零不足以确认 `.do` 成功；读取入口返回、完成标记和 `stata_manifest.json` 的核对状态。

## 固定分析逻辑

1. 从日度组合路径重算总收益、CAGR、波动率、最大回撤、期末金额与总费用。以扣费前初始资金作为高点锚；波动率排除首次纯费用行，年化规则沿用 R。
2. 各策略独立找最大回撤的峰、谷和恢复日，重算触底到恢复及见顶到恢复自然日。未恢复和无回撤分别保留状态，不把空值当作零天。
3. 按原自然月配对 E / M，计算 `Difference = MReturn − EReturn`。对完整配对差值估计平均月度差；使用 Newey–West，主滞后固定 6 阶，敏感性为 3 / 12 阶，95% 区间使用与 Stata 一致的 t 临界值、自由度 N−1。不能按显著性选择主滞后或筛选月份。
4. 推断至少 24 个连续完整配对月；不足时输出 `insufficient_history`，保留描述性结果。月度小数差值的极差不超过 `1e-12` 时按数值常数处理，输出 `constant_difference`、零标准误、位于平均值的点区间、空 P 值，不制造显著性。
5. 描述全样本，以及实际月份与 2008–2015、2016–2020、2021–2025 的交集。后者标为已查看过的历史，不把原留出段称为新的样本外发现。没有交集的分段不输出。

不对重叠的 36 / 60 个月窗口做普通独立样本 t 检验，不从窗口胜出比例估计未来胜率。本模块不添加因子数据、当前买卖建议或因果收益主张。

## 解释与交付

先确认 Stata 是否核对通过，再解释月均差方向与 95% 区间。小数 `0.001` 表示每月相差 0.10 个百分点。区间含零表示当前估计仍与零差相容，不证明两者相同；不含零也不保证未来结果。**算术月均差不能替代年化复合收益差**；“谁赚得更多、谁少跌、多久恢复”继续参考原 CAGR、最大回撤与恢复事件。

主要产物为 `stata_audit.csv`、`stata_recovery.csv`、`stata_monthly_pairs.csv`、`stata_inference.csv`、`stata_subperiods.csv`、`stata_runtime.csv` 和 `stata_manifest.json`。后者记录输入 / 输出指纹、Stata 版本、设置与核对结果，不公开私人路径、用户或许可信息。保留本地冻结副本与诊断日志；分享仅使用经过整理的结果和清单，不含原日志、Stata 软件、账号或授权。有效用户许可由使用者自行提供，不宣称学校许可对公众免费。

对应的 R HTML 命令：

```bash
Rscript "<r-directory>/run.R" report --run-dir "<R-run-directory>" \
  --stata-dir "<Stata-result-directory>" --output "<new-report.html>"
```

若 `<R-run-directory>/stata/` 含 `stata_manifest.json`，报告也会尝试自动加载。报告核对输入指纹、数据类型、资金、币种与费用；不匹配时停止，不绕过校验。无 Stata 结果时使用普通 R 报告，不影响默认功能。
