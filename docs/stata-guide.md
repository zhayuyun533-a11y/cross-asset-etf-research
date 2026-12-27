# Python and Stata verification

**Dynamic Portfolio Risk Management and Momentum Strategies across Market Regimes**  
不同市场环境下的动态投资组合风险管理与动量策略研究

## Four-account tail-risk workflow (v1.0.0)

Stage 9 analyzes the original E/F/C/M USD 600 whole-share accounts. Python validates the private Phase 7/8 archives, calculates historical risk from NAV and prepares compatible inputs. Native Stata independently derives returns from NAV, sorts losses and weights fractional tail boundaries. Ordinary use requires only Python; Stata verification requires a licensed local Stata 19+ executable.

Use a new output directory. From the source checkout:

```bash
python3 -m etf_backtest.stage9 --synthetic --output-dir runs/tail-demo \
  --stata /path/to/licensed-stata-binary
python3 -m etf_backtest.stage9 \
  --phase7-archive /path/to/private-phase7.zip \
  --phase8-archive /path/to/private-phase8.zip \
  --output-dir runs/tail-history --stata /path/to/licensed-stata-binary
```

The first command is a fictional workflow check. The second requires the user's original private archives and does not download data. For a pip-installed Skill, add `--stata-do /path/to/skill/assets/stata/tail_risk.do` to either command. Use the same Python environment throughout.

Check the generated verification record and actual outputs before saying the independent calculation passed. A Python-only run or exported CSV is not Stata verification. A failed explicit Stata run must remain a failed run; do not replace it with saved statistics. Inputs and logs copied into a local run folder are private and are excluded from the public code bundle.

For each account, daily risk excludes the first fee-only observation and retains subsequent costs and zero returns. The original sample contains 4,528 closing-to-closing returns; wealth and maximum drawdown still include the initial cost. Historical VaR is inverse empirical CDF at 95%/99%. ES averages exactly `N*(1-p)` worst observations with a fractional boundary. The main same-date comparison applies the anchor account's exact fractional ES date weights to all four accounts, sharing boundary mass equally across tied losses. Disclose weighted effective days and integer participating dates separately. The separate `same_day_floor.csv` sensitivity uses `floor(N*(1-p))` full dates with boundary ties broken by date, preserving the earlier preliminary display convention. These labelled outputs answer different conditional questions and need not have identical counts.

The original 64 checks cover four accounts, the full period plus three continuous historical segments, and two levels for VaR and ES. Regime analyses retain Phase 8's definitions and identify current-month labels as retrospective. Full-period and overlapping subset results are not independent observations. Small 99% regime tails warrant particular restraint.

The standalone standard-library checker offers a separate implementation:

```bash
python3 tools/verify_tail_independent.py /path/to/private-phase7.zip \
  --output runs/independent64.csv
```

In an installed Skill use `assets/tools/verify_tail_independent.py`. It checks archive member hashes before computing the original 64 risk metrics and refuses to overwrite an existing CSV. Neither checker accesses a broker or writes future tracking observations.

## Existing adjusted-price and monthly inference interfaces

The interfaces below belong to the earlier E/M adjusted-price workflow and its C decomposition. They remain available, but their paths must not be relabelled or combined with the four whole-share accounts above.


在回测时加 `--export-stata`，Python 会把同一次运行中的 E、M 日净值和费用整理成可供 Stata 直接读取的表。默认回测和导出都能在没有 Stata 的机器上运行。复核需要本机有效的 Stata 19+ 许可。

## 两步跑通离线示例

在仓库根目录使用安装项目所用的 Python 解释器。两次运行都需要全新的输出目录。

```bash
python3 -m etf_backtest.demo runs/demo --export-stata
python3 stata/run.py --run-dir runs/demo/results --output-dir runs/demo-checked
```

第一步生成虚构行情以及四个费率目录。第二步核对全部费率。看到 `runs/demo-checked/stata_batch.json` 中的 `status` 为 `passed` 后，打开 `runs/demo-checked/fee_10bp/stata_audit.csv` 查看主情景。只有 Python 文件时，复核尚未执行。

使用独立安装包时，在安装目录下把第二条命令的 `stata/run.py` 换成 `assets/stata/run.py`。可用 `--stata` 指定本机可执行文件，或设置 `ETF_STATA`。未指定时尝试自动查找。许可问题在 Stata 本机界面处理。

## 历史数据与指定费率

给现有的 `compare` 或原六只 ETF 归档回放命令追加 `--export-stata`。历史比较示例使用已准备好的美元复权价及匹配的来源清单。

```bash
python3 -m etf_backtest compare --prices local-data/prices.csv \
  --provenance local-data/provenance.json --tickers SPY IEF GLD \
  --start 2016-01 --end 2020-12 --input-kind historical \
  --verify-us-calendar --fee-bp 12.5 --export-stata --output-dir runs/basket
python3 stata/run.py --run-dir runs/basket --output-dir runs/basket-checked
```

主费率为买卖每边 10 bp。预设 0、5、10、20 bp 各有一份输入。自定义 12.5 bp 会另外生成 `fee_12.5bp`。重复指定已有费率会复用同一份结果。单独复核一个费率时可用原入口。

```bash
python3 stata/run.py --input-dir runs/basket/stata_inputs/fee_12.5bp \
  --output-dir runs/only-12.5bp
```

`--run-dir` 指向含 `run_manifest.json` 的回测目录，`--input-dir` 指向一个费率目录。两者二选一。旧报告若仅有绩效汇总和回撤，使用相同冻结行情、规则和区间重新导出。汇总表无法恢复完整的日净值和费用。

## 五份输入

每个 `stata_inputs/fee_*bp/` 下包含以下文件。独立准备的旧格式输入仍可以用 `--input-dir` 复核。

| 文件 | 内容 |
| --- | --- |
| `portfolio_daily.csv` | `Strategy, Date, NAV, DailyReturn, Cost`。E 和 M 各自每天一行，日期一致。 |
| `monthly_returns.csv` | `Strategy, Period, StartDate, EndDate, StartValue, EndValue, Return`。首月从初始资金起算，后续从上月末净值起算。 |
| `summary.csv` | `Strategy, InitialCapital, TotalReturn, CAGR, Volatility, MaxDrawdown, FinalValue, FeeBP`。整条连续路径的指标。 |
| `recovery.csv` | `Strategy, Peak, Trough, Recovery, MaxDrawdown, RecoveryStatus, TroughToRecoveryDays, PeakToRecoveryDays, OngoingDays, PeakIsInitialCapital`。时长按自然日计算。 |
| `manifest.json` | 美元、数据类型、初始资金及每边费率。新版另存行情指纹、日期、各表的 SHA-256 等信息。 |

收益使用小数。首日建仓费用计入累计收益、首月收益和回撤。日波动率排除最初仅含建仓费用的一行。归档模式从 2008 年起连续计算，2016 年与 2021 年承接上年末净值和实际持仓。Stata 审计的是整段路径，原归档的分段指标仍在 Python 主表里。最大回撤从初始资金或此前最高净值算起。相同高点取谷底之前最后一次，区分已恢复、未恢复和没有回撤。

## 如何判断核对成功

批量复核先核对每个费率目录、来源指纹和表文件，再分别运行原生 Stata。Stata 从日净值复算收益和峰谷恢复事件，核对月初月末值、月份连续性、策略配对和指标。总费用按每日记录加总对账，成交额计算仍由 Python 负责。输入重复、断月、费用冲突、结果不一致或执行期间文件变化都会中止。任何一档失败，整批结果都不会发布。输入和既有结果保持原样。

| 输出 | 用途 |
| --- | --- |
| `stata_batch.json` | 仅批量运行产生。记录整批状态、各档配对月数及清单指纹。 |
| `stata_manifest.json` | 各档核验状态、软件版本与输入输出校验值。 |
| `stata_audit.csv`、`stata_recovery.csv` | 日路径复算指标及高点、低点、恢复日期。 |
| `stata_monthly_pairs.csv`、`stata_inference.csv` | 同月 M − E 算术收益差及估计区间。 |
| `stata_subperiods.csv`、`stata_runtime.csv` | 分段描述、运行版本。合成数据的日期标签仅用于测试。 |
| `_inputs/` | 本次复核用的五份冻结输入。 |

同月算术平均收益差与年化复合收益率差的口径不同。Newey–West 主设置为 6 阶、95% 区间，3 和 12 阶用于敏感性检查。少于 24 个配对月仅做描述，数值上恒定的差单独标记。已查看的历史区间仅作回顾。原始行情、私人路径、原始日志与许可信息留在本机。

## 现金比例相同的 C 对照组

使用 `--decompose` 时会同时导出第一阶段表格。Stata 的复核入口保持不变。以下命令用虚构数据演示。

```bash
python3 -m etf_backtest.demo runs/demo-c --decompose
python3 stata/run.py --run-dir runs/demo-c/results --output-dir runs/checked-c
```

真实数据可在原六只 ETF 归档命令或 `compare` 命令中加 `--decompose`。E、M 继续按原规则运行。每次收盘调仓时，C 的目标现金比例等于 M，每只 ETF 的目标权重为 `(1 − M 的目标现金比例) / ETF 数量`。调仓前的价格变化由旧持仓承担。C 使用自己的持仓、净值及成交额计算费用。调仓后各组权重可以漂移。每档费率目录额外提供四张表。

| Python 文件 | 核查内容 |
| --- | --- |
| `control_targets.csv` | 每个执行日、每只 ETF 的 M 和 C 目标权重。同行的现金比例是组合层面的数值，每月只取一次。 |
| `control_daily.csv` | C 的逐日净值、交易费和日收益 |
| `decomposition_monthly.csv` | 同月 E、M、C 净收益和两组目标现金比例，均为小数 |
| `decomposition_performance.csv` | 三组的累计收益、年化收益率、波动率、最大回撤和累计费用 |

`stata/run.py` 先按原有标准核对 E 与 M，再运行 `decomposition.do`。新模式要求 `stata_manifest.json` 中 `verification.control` 为 `matched`。仅原有的完成标记不足以确认 C 组核对完成。

| Stata 文件 | 含义 |
| --- | --- |
| `stata_control_audit.csv` | 根据 C 组逐日路径复算整段和适用历史分段的收益与风险，TotalCost 为日费用之和 |
| `stata_decomposition_monthly.csv` | E、M、C 月收益与现金比例用小数。Net、LossSaved、GainForgone 均用当月百分点。 |
| `stata_decomposition.csv` | 每个比较、指标及滞后设定的均值、标准误、95% 区间和 p 值。MeanPP、SEPP、LowerPP、UpperPP 用每月百分点。 |

ME 表示 M 减 E，CE 表示 C 减 E，MC 表示 M 减 C。CE 反映总投资比例变化及相关费用，MC 反映目标现金相同时的 ETF 筛选及相应费用。各组的价格波动也会造成日内持仓比例差异。

对任意一组 A 与参照组 B，以小数形式的月净收益 a、b 计算。少亏等于 100 × [max(−b, 0) − max(−a, 0)]，少赚等于 100 × [max(b, 0) − max(a, 0)]。所有月份都计入均值。每月分别校验净差等于少亏减少赚，三个指标均满足 ME 等于 CE 加 MC。年化复合收益率、波动率、最大回撤须单独比较。

普通区间只报告实际全段。六只 ETF 的归档模式还按 2008–2015、2016–2020、2021–2025 分段。每段延续此前投资组合，后两段以上年末净值为起点。设置 `Primary=1` 对应 6 阶估计，3 和 12 阶用作敏感性检查。区间属于逐项探索性分析，未作多重检验校正。少于 24 个月或数值为常数时不做显著性判断。

## 生成历史绩效与配对区间报告

`--decompose` 和 `--exposure` 两种批次都能生成报告。先检查 `stata_batch.json` 中的 `status` 为 `passed`，再进入 Stata，以下命令接上面的 C 组示例。第二个路径必须是新目录，最后的数字是所选单边费率，单位为基点。

```stata
do "stata/report.do" "runs/checked-c" "runs/report-c" 10
```

`performance.csv` 记录各组的历史绩效，收益率和风险以百分数显示，费用以美元显示。`paired.csv` 给出指定费率、6 阶设定下同月差值的均值和逐项区间，单位为百分点。`paired.png` 绘制全期净差。`sensitivity.csv` 同时列出所有费率、各段样本、3、6、12 阶估计和状态。样本不足等情况下，图中只列有依据的数值和状态。仅查看结果时可省略后两个参数，默认展示 10 bp。

## 直接估计三个市场代理的敏感度

```bash
python3 -m etf_backtest.demo runs/demo-x --exposure
python3 stata/run.py --run-dir runs/demo-x/results --output-dir runs/checked-x
```

示例为虚构数据。实际使用时给 `compare` 或原六只 ETF 归档命令加 `--exposure`，自动包含 `--decompose`。使用同一个复权价格文件和相同的交易日。SPY、IEF、GLD 即使出现在文件中也不会自动加入投资篮子。`market_panel.csv` 以月末对齐，`IncludeInRegression` 标记有效月。首个建仓月的代理收益留空。后续分段保留第一月。

Stata 用带常数的 OLS 分别拟合 E、M、C、M−E、C−E、M−C 对当月 SPY、IEF 和 GLD 收益的回归。差值直接回归。6 阶 Newey–West 为主，另列 3 和 12 阶。核对 `verification.exposure` 为 `checked`，再看各模型的 `Status`。归档的三个子区间与全期重叠，不能合并为更多独立样本。

| 文件 | 读法 |
| --- | --- |
| `stata_exposure_coefficients.csv` | `Primary=1` 取 6 阶。截距、相应标准误和区间端点乘 100 得月度百分点。其余三项系数为敏感度，保持原值。 |
| `stata_exposure_diagnostics.csv` | 样本边界、N、R²、调整 R²、残差标准差。截距加各系数乘对应样本内代理收益均值等于模型因变量均值，收益用小数。 |

只对 `ok` 行做推断。整列代理缺失标 `missing_proxies`，价格中途缺失或日期错位则中止。少于 36 个完整月、代理完全共线、因变量为常数依次标 `insufficient_history`、`rank_deficient`、`constant_outcome`。`perfect_fit` 只保留点估计。NumPy 另行核对系数、拟合统计量和 Bartlett 加权协方差。原始收益未扣无风险利率，截距不能作为风险调整后超额收益的证明。系数无法替代实际持仓记录。

## 单独的市场代理核对

`stata/factor_run.py` 和 `stata/factors.do` 仍使用独立的 `market_panel.csv`、`factor_coefficients.csv`、`factor_diagnostics.csv` 和 `exposure_manifest.json`。C 组分解不生成市场代理表。独立代理核对要求美元、明确数据类型、已对账的来源、至少 36 个有效月的设定、6 阶主结果、3 和 12 阶敏感性及三张表的 SHA-256。列结构见该入口的表头常量。

[返回首页](../README.md) · [安装说明](installation.md)

## 生成可离线阅读的表格

对带有 `--decompose` 或 `--exposure` 的回测结果，可在仓库根目录用同一 Python 环境运行下面两种命令。第一种只读 Python 路径，生成绩效表并标明统计模块未运行。第二种需要通过核验的 Stata 批次和本机 Stata 19+。此处沿用上文的 C 组示例目录。

```bash
python3 stata/report.py --run-dir runs/demo-c/results --output-dir runs/performance-only
python3 stata/report.py --run-dir runs/demo-c/results --verified-dir runs/checked-c --output-dir runs/summary-checked --fee-bp 10
```

打开新目录中的 `tables.html`。完整模式调用 `report.do`，也会合并市场回归批次中已有的系数和诊断表。手动指定的批次如果缺少任何费率或未通过指纹核验，报告生成会中止。输出必须在输入和核验文件夹之外。无许可时用第一条命令，已保存的报告无需运行 Stata 即可阅读。报告清单中的 `statistics` 标记为 `not_run` 或 `verified`，具体模型的可用性以各自状态为准。
