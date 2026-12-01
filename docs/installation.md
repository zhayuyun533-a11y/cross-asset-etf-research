# 在 Codex 中安装

这个 Skill 自带原生 R 路线和原 Python 路线，并提供市场暴露与经济环境研究、可选 Stata 统计模块。新用户建议先用 **R 合成示例**跑通，再使用真实行情。R 回测、配置与收益贡献、代理模型和普通 HTML 报告无需 Python；HTML 另需 Quarto。可选 Stata 模块需本机有效的 Stata 19 或更新版本及 Python 3.11 或更新版本。只想在 RStudio 中使用仓库代码，可以直接看 [R / RStudio 使用说明](r-guide.md)。

## 1. 放好 Skill 文件夹

[下载 Skill ZIP](../cross-asset-etf-research.zip?raw=1)并解压。把整个 `cross-asset-etf-research` 文件夹复制到目标项目的 `.agents/skills/` 中，保留 `assets`、`references` 和 `scripts` 等子文件夹。若项目还没有 `.agents/skills/`，先创建它。

```text
你的项目/
└── .agents/
    └── skills/
        └── cross-asset-etf-research/
            ├── SKILL.md
            ├── agents/
            ├── assets/
            │   ├── r/
            │   ├── stata/
            │   └── engine/
            ├── references/
            └── scripts/
```

在 Codex 中打开这个项目。如果当前会话没识别到新 Skill，重新打开项目或开始新会话。如果使用 GitHub 仓库源码，直接打开仓库根目录即可，其中已包含 `.agents/skills/cross-asset-etf-research`。

## 2. 准备 R 环境

先安装 [R](https://cran.r-project.org/)。安装后，在终端确认 `Rscript --version` 能找到它。RStudio 是可选的交互界面；Codex 运行时使用 R 自带的 `Rscript`。

**使用仓库源码时**，在仓库根目录执行：

```bash
Rscript r/setup.R
Rscript r/run.R demo --output-dir runs/r-demo
```

**使用解压后的 Skill 时**，在目标项目根目录执行：

```bash
Rscript .agents/skills/cross-asset-etf-research/assets/r/setup.R
Rscript .agents/skills/cross-asset-etf-research/assets/r/run.R demo --output-dir runs/r-demo
```

Windows PowerShell 中也可使用以上命令；若 `Rscript` 未加入系统路径，使用实际安装位置，例如 `& "C:\实际安装位置\Rscript.exe" ...`。

安装脚本从 CRAN 安装 `jsonlite`、`digest`、`ggplot2`、`knitr` 和 `rmarkdown`。首次安装需要网络访问 CRAN；已安装依赖后，合成示例可以离线运行。合成输入和研究输出会清楚标记为 `synthetic`。不要把合成数据结果当成历史发现。每次运行选择新的输出目录。

Ubuntu / Debian 从源码安装报告依赖时，如果提示找不到 `uv.h`，先运行 `sudo apt-get update` 和 `sudo apt-get install -y libuv1-dev`，再重跑 `Rscript r/setup.R`。这是 `fs` 包所需的 Linux 系统库。

需要 HTML 时，再按 [Quarto 官方安装说明](https://quarto.org/docs/get-started/)安装 Quarto。CSV 研究结果的生成不依赖 Quarto。直接运行 R 的完整示例、真实数据步骤和报告导出见 [R 使用说明](r-guide.md)。

## 3. 在 Codex 中先跑合成示例

把下面的请求发给 Codex：

> 用 $cross-asset-etf-research 的 R 路线跑合成示例，初始资金 10,000 美元，并用通俗的话解释年化收益、最大回撤和恢复情况。告诉我结果在哪里。

跑通后再换成真实行情：

> 用 $cross-asset-etf-research 的 R 路线比较 DBC、EFA、GLD、IEF、SPY、VNQ 在 2008–2025 年的表现。初始资金 10,000 美元，每边费用 0.10%，保存行情快照，生成完整区间和每月独立入场 36 / 60 个月的结果，并导出 HTML 报告。

只有费率变化时，要求复用上次保存的行情：

> 复用上次的价格快照和设置，把每边费率改成 0.25%。并列比较 0.10% 和 0.25%，先说明收益、回撤和恢复的判断是否改变。

## 4. 读取结果和复跑

R 路线的 `summary.csv`、`recovery.csv` 和 `manifest.json` 分别提供主要结果、最大回撤恢复事件和运行来源。`portfolio_daily.csv` 可检查每日组合净值、费用和现金权重。滚动窗口、年度收益及单只 ETF 统计见 [结果文件表](r-guide.md#结果文件)。CSV 中收益和回撤使用小数，`-0.05` 即 `−5%`。

真实行情比较请保留本次 `prices.csv`、`provenance.json` 和运行目录。只改费用时使用相同的价格文件、标的、日期、初始资金和交易规则，在新目录输出。公开分享时使用报告及派生 CSV；原始行情、供应商响应和私人记录留在本地。

## 5. 按需加入 Stata

Stata 不影响前面的默认流程。需要统计附录时，先自行安装并激活 **Stata 19 或更新版本**。使用个人或学校提供的有效许可；学校账号能否获得许可，以所属机构规定为准。这个项目不分发 Stata 安装程序、授权信息或账号，也不要求向 Codex 提供这些信息。

Stata 模块使用本项目的 Python 3.11 或更新版本环境（含 NumPy、pandas）准备输入、调用本机 Stata 并核对结果；统计计算在 Stata 中执行。源码用户可在自己的 Python 环境中运行 `python3 -m pip install -e .` 安装项目依赖；独立 Skill 用户按下方“原 Python 路线”的安装步骤准备环境，再使用其打印的 Python 路径。源码入口是 `stata/run.py`，独立 Skill 的入口是 `.agents/skills/cross-asset-etf-research/assets/stata/run.py`。可以把这条请求发给 Codex：

> 在本机 Stata 可用时，用 $cross-asset-etf-research 对刚才的 R 合成结果做统计复核，解释每月 M 减 E 的平均差和 95% 区间，并把附录加入 HTML。如果月份不足，只描述结果并说明原因。

找不到 Stata 时应提供实际可执行文件的完整路径，不要提供许可证或账号。许可未激活时，先在 Stata 自己的界面完成激活；此时 R 结果仍可正常阅读。完整命令、公开六只 ETF 离线练习和输出文件说明见 [Stata 使用说明](stata-guide.md)。

## 6. 继续研究市场暴露与经济环境

已有 R 运行结果后，可用同一份冻结行情添加实际配置、逐资产收益贡献和市场代理模型。它沿用前面安装的 R 依赖，不增加 Python 要求。源码命令为：

```bash
Rscript r/run.R exposure --run-dir runs/r-demo --output-dir runs/r-demo/exposure
Rscript r/run.R report --run-dir runs/r-demo --output runs/r-demo/report-with-exposure.html
```

独立 Skill 用户把 `r/run.R` 换成 `.agents/skills/cross-asset-etf-research/assets/r/run.R`。完整安装包包含新增的 R 分析文件、资产分类表和报告附录模板；保留整个 `assets/r/`，不要只复制入口文件。分析还需要原运行本地的 `_inputs/prices.csv`；公开派生表本身不能替代原行情。

真实历史研究可以进一步下载并冻结 FRED 的 CPI、有效利率和衰退数据。六只 ETF 的 2008–2025 年案例保留完整回测，并显式允许官方 2025 年 10 月 CPI 缺口：

```bash
Rscript r/run.R macro-download --start 2008-01 --end 2025-12 \
  --output-dir local-data/macro-snapshot --allow-known-cpi-gap yes
Rscript r/run.R exposure --run-dir runs/r-study --output-dir runs/r-study/exposure \
  --macro-dir local-data/macro-snapshot
Rscript r/run.R report --run-dir runs/r-study \
  --output runs/r-study/report-with-economic-context.html
```

这段命令用于已经完成的真实 `runs/r-study`，不把真实宏观数据附到合成示例上。默认未传 `--allow-known-cpi-gap yes` 时严格报缺失；选项只接受已记录的特定官方缺口，不插值或放行其他缺月。先阅读[经济环境与缺口说明](exposure-guide.md#加入真实通胀利率与衰退数据)，再选择这一处理。数据为下载时可见的修订后历史，仅用于事后解释。

可选 Stata 三代理回归核对另用 `stata/factor_run.py`，安装包对应 `assets/stata/factor_run.py`；它与第 5 步的同月收益差分析是不同入口。完整来源、代理补充、月度输出和核对命令见[市场暴露与经济环境指南](exposure-guide.md)。输出目录和 HTML 文件均使用新名称。

## 原 Python 路线（兼容保留）

已有 Python 用户可以继续使用 Python 3.11 或更新版本；原发布版在 Python 3.14 上验证。首次安装需要 Python 包索引，或当前操作系统和 Python 版本适用的离线安装包。

**macOS 或 Linux**

```bash
python3 --version
python3 .agents/skills/cross-asset-etf-research/scripts/setup_runtime.py .venv
.venv/bin/python -m etf_backtest.demo runs/python-demo
```

**Windows PowerShell**

```powershell
py -3.14 --version
py -3.14 .agents/skills/cross-asset-etf-research/scripts/setup_runtime.py .venv
& ".venv\Scripts\python.exe" -m etf_backtest.demo runs/python-demo
```

脚本会输出之后应使用的 Python 路径。如果 `.venv` 已存在，请为新环境换一个名字。离线安装和运行说明见 [环境说明](../.agents/skills/cross-asset-etf-research/references/runtime.md)。Python 原输出包括 `performance.csv`、`fee_sensitivity.csv`、`drawdowns.csv`、`drawdown_events.csv` 和 `run_manifest.json`；指定额外费用时还有 `fee_comparison.csv`。

[返回首页](../README.md) · [查看在线研究报告](https://zhayuyun533-a11y.github.io/cross-asset-etf-research/)
