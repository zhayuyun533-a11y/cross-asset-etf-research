# 用 Stata 复核和研究组合结果

Stata 模块适合两类用途：学习和展示可复现的 Stata 分析，以及让熟悉 Stata 的读者继续研究已有结果。R 负责行情、持仓和回测；Stata 读取这些组合结果，独立重算主要指标，再研究同月两种策略的收益差。它不另建一套交易引擎。首次使用仍先运行 [R 合成示例](r-guide.md#用终端跑合成示例)。

## 准备环境

需要本机安装并激活 Stata 19 或更新版本，以及本项目的 Python 3.11 或更新版本环境（含 NumPy、pandas）。Python 入口准备文件、调用 Stata 并核对结果，统计由 Stata 执行。生成带附录的 HTML 还需原来的 R 环境和 Quarto。

源码用户在自己的 Python 环境中，从仓库根目录安装依赖：

```bash
python3 -m pip install -e .
```

后续使用同一 Python。独立 Skill 用户按[安装说明中的 Python 环境步骤](installation.md#原-python-路线兼容保留)准备环境，再使用安装脚本打印的 Python 路径。

Stata 使用你自己合法取得的个人或机构许可。学校是否提供许可、适用对象和期限由学校决定。仓库的 MIT 许可适用于本项目代码，不能替代 Stata 软件许可。公开 ZIP 不包含 Stata 软件、账号、序列号、激活信息或本机原始日志；普通自动测试不依赖学校授权。

## 先对合成结果运行

以下命令在仓库根目录执行。先生成 R 合成结果；已有该目录时换一个新名称。

```bash
Rscript r/run.R demo --output-dir runs/r-demo
python3 stata/run.py --input-dir runs/r-demo --output-dir runs/stata-demo
```

入口会尝试寻找本机 Stata。找不到时，使用 `--stata` 指定**实际可执行文件的绝对路径**，而非应用文件夹。例如 macOS 上确实安装在下面位置时：

```bash
python3 stata/run.py --input-dir runs/r-demo --output-dir runs/stata-demo \
  --stata "/Applications/StataNow/StataMP.app/Contents/MacOS/stata-mp"
```

其他安装位置、SE / MP 版本应使用各自的实际文件，不照抄示例路径。Windows PowerShell 可将 `python3` 换成 `py -3`，并用 `--stata "C:\实际安装目录\实际可执行文件.exe"`；确认该 Python 为 3.11 或更新版本。输出目录必须是尚不存在的新目录。

入口在 Windows 使用可自动退出的 `/e` 批处理选项，macOS / Unix 使用 `-b`；Windows 选项说明见 [Stata 官方批处理 FAQ](https://www.stata.com/support/faqs/windows/batch-mode/)。本版已在 macOS 的已激活 Stata 19.5 上实际运行；Windows 启动选项经过单元检查，尚未在 Windows 的已授权 Stata 中实际执行。

独立 Skill ZIP 中，把 `stata/run.py` 改为 `.agents/skills/cross-asset-etf-research/assets/stata/run.py`；R 命令中的 `r/run.R` 同样改为 `assets/r/run.R` 的实际位置。

## 用已公开的六只 ETF 结果练习

源码仓库已经附有六只 ETF 的派生组合结果，安装好环境后可离线运行：

```bash
python3 stata/run.py --input-dir docs/reports/data --output-dir runs/stata-public
```

这里读取的是真实历史研究的**组合结果**，不是合成数据，也不是原始 ETF 价格。无需重新下载行情。它能复核这些结果并计算统计附录；从行情重新生成持仓和回测，仍需要本地保存的原行情快照。独立 Skill 用户可从仓库取得该公开结果目录，或使用自己生成的 R 结果。

输入目录必须同时包含 `portfolio_daily.csv`、`monthly_returns.csv`、`summary.csv`、`recovery.csv` 和 `manifest.json`。初始资金、美元口径、费用、数据类型和期间沿用该次 R 研究。入口会冻结并记录文件指纹，检查 E / M 日期、净值、收益和月度配对；缺失月份、重复记录或核对不一致时停止并说明原因，不自动补值。

## 看懂统计结果

每个自然月先计算 `M 月收益 − E 月收益`，再对这些**同月配对差值**求平均。正数表示 M 在这份样本中平均每月较高，负数表示 E 较高。结果采用小数单位；例如 `0.001` 是每月相差 0.10 个百分点。

月度收益可能随时间相关，误差大小采用 Newey–West 方法调整。主结果预先固定为 **6 阶滞后、95% 区间**，同时展示 3 / 12 阶；不根据哪个结果更好看来改主设置。至少需要 **24 个连续、完整的配对月份**；不足时仍保留复核和描述表，推断状态标为 `insufficient_history`。差值在数值精度内为常数时标为 `constant_difference`，区间退化到该平均值，P 值留空，不人为生成显著性。

区间包含零，表示在这套估计方法下，数据仍与月均差为零相容；不能解释为两种策略完全相同。区间未包含零，也不能解释为未来保证、动量的因果收益或适合现在买入。**算术月均差不是年化复合收益差**：回答“长期赚得更多”仍需查看原来的扣费后 CAGR，回答“跌得更少”仍查看最大回撤和各自恢复事件。

公开六只 ETF 案例有 216 个配对月份，月均 M−E 为 −0.1952 个百分点，6 阶主结果的 95% 区间为 [−0.5268，+0.1364] 个百分点。平均值偏向 E，但区间包含零；3 / 12 阶敏感性区间也包含零。这与单独查看样本 CAGR 回答的问题不同。Stata 对日度主要指标和最大回撤恢复事件的核对通过，原始小数结果可从统计附录 CSV 检查。

分段表保留 2008–2015、2016–2020、2021–2025 与实际样本的交集；其他日期仍纳入全样本。原开发、验证和最终留出期都已经被查看过，此处仅做历史描述，不称为新发现的留出验证。36 / 60 个月入场窗口彼此重叠，不拿它们做普通独立样本 t 检验，也不把胜出比例变成未来概率。

## 输出文件

| 文件 | 用途 |
| --- | --- |
| `stata_audit.csv` | 从日度组合净值重算累计收益、CAGR、波动率、最大回撤、费用与期末金额，并与 R 汇总核对 |
| `stata_recovery.csv` | 重算各策略最大回撤的峰、谷、恢复日期和两种恢复天数；区分已恢复、未恢复和无回撤 |
| `stata_monthly_pairs.csv` | 每个配对月份的 E、M 收益与 M−E 差值 |
| `stata_inference.csv` | 固定 6 阶主结果和 3 / 12 阶敏感性结果，包括月均差、标准误、95% 区间、P 值及状态 |
| `stata_subperiods.csv` | 全样本与已查看过的历史分段的描述统计 |
| `stata_runtime.csv` | 不含用户与许可信息的 Stata 版本和操作系统 |
| `stata_manifest.json` | 输入 / 输出指纹、资金、费用、数据类型、方法设置及核对状态 |

成功以入口完成核对并写出结果清单为准，不能仅凭 Stata 进程退出就认定成功。输入冻结副本用于本地追溯；公开分享只使用经过整理的 CSV 和结果清单，原始执行日志、许可信息与私人路径留在本地。

## 加入 HTML 报告

使用同一份 R 结果及其对应的 Stata 目录：

```bash
Rscript r/run.R report --run-dir runs/r-demo \
  --stata-dir runs/stata-demo --output runs/r-demo/report-with-stata.html
```

如果 Stata 结果位于 R 结果目录下的 `stata/`，报告也会自动识别其中的 `stata_manifest.json`。附录核对来源指纹和设置；更换了费用、资金或 R 结果后，必须为那份结果重新运行 Stata。不能把旧附录接到新研究上。没有 Stata 目录时，普通报告保持原样。

学习代码可从带注释的 `stata/example.do` 和 `stata/research.do` 入手：先理解路径、输入检查和月度配对，再看日度指标、回撤恢复、Newey–West 与 CSV 导出。正式复核建议使用上面的入口，让文件冻结和跨语言核对一起完成。

[返回首页](../README.md) · [R 使用说明](r-guide.md) · [Codex 安装说明](installation.md)
