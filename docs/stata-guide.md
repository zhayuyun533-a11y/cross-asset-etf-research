# 可选的 Stata 组合 CSV 分析

此模块读取已经准备好的组合净值与月收益，独立计算收益、风险、恢复事件及同月 M−E 收益差。需要本机有效的 Stata 19 或更新版本许可，Python 入口还需 NumPy 和 pandas。普通 Python 回测不依赖 Stata。

## 输入要求

`--input-dir` 目录需要以下五个文件，E / M 使用相同日期与资金口径：

| 文件 | 必需字段 |
| --- | --- |
| `portfolio_daily.csv` | `Strategy, Date, NAV, DailyReturn, Cost` |
| `monthly_returns.csv` | `Strategy, Period, StartDate, EndDate, StartValue, EndValue, Return` |
| `summary.csv` | `Strategy, InitialCapital, TotalReturn, CAGR, Volatility, MaxDrawdown, FinalValue, FeeBP` |
| `recovery.csv` | `Strategy, Peak, Trough, Recovery, MaxDrawdown, RecoveryStatus, TroughToRecoveryDays, PeakToRecoveryDays, OngoingDays, PeakIsInitialCapital` |
| `manifest.json` | `currency: "USD"`、`input_kind: "historical"` 或 `"synthetic"`、正数 `initial_capital`、非负 `fee_bp` |

日期用 `YYYY-MM-DD`，月份用 `YYYY-MM`，收益为小数。日收益从原始初始资金或前一日净值计算；首行包含建仓费用，波动率排除首行。月收益以首月初始资金或前月末净值为起点，包含该月全部损益。月度记录必须连续、配对，不能补造缺失月份。

`summary.csv` 每组一行，`recovery.csv` 每组一行。恢复状态使用 `recovered`、`unrecovered` 或 `no_drawdown`；没有恢复日时留空。`PeakIsInitialCapital` 表明高点是否来自扣费前初始资金。

Python 默认生成的 `performance.csv`、`drawdown_events.csv` 和 `run_manifest.json` **与这里的输入格式不同**；当前不提供从默认结果目录到该格式的自动转换。只在已有合规组合数据及参考指标时运行，不能通过改文件名代替准备和核验。

## 执行

在仓库根目录，用安装本项目依赖的 Python 执行：

```bash
python stata/run.py --input-dir local-data/portfolio \
  --output-dir runs/stata-check --stata /absolute/path/to/stata
```

也可用 `ETF_STATA` 指定可执行文件，或让入口尝试本机发现。输出目录必须是新目录。入口冻结输入、记录 SHA-256，检查文件是否在运行期间变化，再将 Stata 计算结果与参考指标及恢复表核对。失败时不发布成功结果。

直接学习 `.do` 计算时，可在仓库根目录的 Stata 中运行：

```stata
do "stata/example.do" "local-data/portfolio" "runs/stata-native" 600
```

最后的资金参数必须与输入数据一致。直接入口的上级目录需已存在；它演示计算，不执行 Python 入口的指纹与参考表核对。独立 Skill 包使用 `assets/stata/` 中的实际路径；直接教学入口请从仓库根目录运行。

## 读结果

| 文件 | 内容 |
| --- | --- |
| `stata_audit.csv` | 独立重算累计收益、CAGR、波动率、最大回撤、费用与期末净值 |
| `stata_recovery.csv` | 两组各自的峰、谷、恢复日期和时长 |
| `stata_monthly_pairs.csv` | 同月 E、M 和 M−E 收益 |
| `stata_inference.csv` | 固定 Newey–West 6 阶主结果及 3 / 12 阶敏感性 |
| `stata_subperiods.csv` | 已查看历史阶段的描述统计 |
| `stata_runtime.csv`、`stata_manifest.json` | 运行版本、设置及输入输出指纹 |

平均的对象是同月 M−E 的算术收益差，不是 CAGR 差或因果收益。至少 24 个连续完整月才进行区间推断；短样本和常数差值保留明确状态。不根据显著性挑选滞后阶数，不将重叠窗口当作独立样本。

原始运行日志和软件许可留在本地；本项目不分发 Stata 软件、账号或激活信息。

[返回首页](../README.md)
