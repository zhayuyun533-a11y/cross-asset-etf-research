# Set up and invoke the local engines

## Native R (default for new research)

Use a locally installed R interpreter. Resolve the actual Skill directory first. If it contains `assets/r/run.R`, use its absolute `assets/r/` path as `<r-directory>`. In a source checkout, use the repository's `r/` next to `pyproject.toml`; the Skill lives at `.agents/skills/cross-asset-etf-research` under that root. Do not assume the current working directory contains the Skill's code.

```bash
Rscript --version
Rscript "<r-directory>/setup.R"
Rscript "<r-directory>/run.R" --help
Rscript "<r-directory>/run.R" demo --output-dir "runs/r-demo"
```

If `Rscript` is not on the executable search path, use its actual absolute path. On Windows PowerShell, precede a quoted executable path with `&`. `setup.R` installs `jsonlite`, `digest`, `ggplot2`, `knitr` and `rmarkdown` from CRAN. Initial setup needs CRAN access or packages already installed locally; subsequent synthetic runs need no download. Real historical runs use the bundled US session calendar without Python. HTML rendering additionally requires the [Quarto CLI](https://quarto.org/docs/get-started/); missing Quarto does not prevent CSV generation.

Use [R workflow](r-workflow.md) for downloading, comparing, fee reruns, RStudio and report export. Always invoke `.R` files through `Rscript` or R's `source()`. If a required interpreter/package is unavailable, report the actual setup error; do not claim the example ran. Saved research tables remain readable.

## 可选本机 Stata

需要用户已有的有效 Stata 19 或更新版本许可；不分发软件、账号或许可。入口还需本项目的 Python 3.11 或更新版本环境（含 NumPy、pandas）。源码可用同一 Python 运行 `-m pip install -e "<repository-directory>"` 安装项目依赖；独立 Skill 按下方 Python 环境步骤准备并使用其实际解释器。源码使用仓库 `stata/run.py`；独立 Skill 使用实际安装位置的 `assets/stata/run.py`。用 `--stata` 指定实际可执行文件绝对路径，或省略以尝试本机发现。分析、输入检查和 HTML 附录见 [Stata 流程](stata-workflow.md)。未安装或未激活时说明实际情况，普通 R 功能照常使用。

## Python compatibility route

Use Python 3.11 or newer. This release was tested with Python 3.14. Reuse an environment already installed for this copy of the Skill, typically `.venv/bin/python` on macOS or Linux and `.venv/Scripts/python.exe` on Windows. Check that `"<environment-python>" -m etf_backtest compare --help` includes `--fee-bp` and `--verify-us-calendar`. If it does not, set up a fresh environment from this release. Use the exact Python path for every run.

When installation is needed, use the included setup script from the Skill directory:

```bash
"<python-3.11-or-newer>" "<skill-directory>/scripts/setup_runtime.py" "<new-environment-directory>"
```

The setup script installs the local source in `assets/engine` from a portable bundle. When invoked from the source checkout, it validates the adjacent project and installs that local source. It creates a fresh virtual environment and prints the exact Python path to use afterward. On macOS and Linux this is `<environment>/bin/python`, and on Windows it is `<environment>/Scripts/python.exe`.

Initial installation needs access to a package index or a local directory of compatible wheels. For offline installation, prepare wheels for the selected Python and operating system, including the build requirements and all dependencies from `pyproject.toml`. Then tell pip to use that directory. On macOS or Linux, run:

```bash
PIP_NO_INDEX=1 PIP_FIND_LINKS="file:///absolute/path/to/wheelhouse" \
  "<python-3.11-or-newer>" "<skill-directory>/scripts/setup_runtime.py" "<new-environment-directory>"
```

Use a file URL for the wheel directory, with spaces encoded as `%20`. On Windows, set the same environment variables before invoking the setup script. After installation, the synthetic demo generates its own data locally:

```bash
"<environment-python>" -m etf_backtest.demo "<new-demo-folder>"
```

Use the same environment for `compare` and original replay. An existing output directory requires a new name. If setup reports missing engine source, obtain the complete locally built bundle or use the source checkout. If dependencies are unavailable, report the installation error and keep execution pending. Saved tables and the bundled case study can still be read.

## Source checkout and portable bundle

The source checkout maintains one engine under `src/etf_backtest`. Build a copy of the Skill with that engine and the archived case-study explanation using:

```bash
python tools/build_skill_bundle.py "<new-bundle-parent>"
```

The result contains `cross-asset-etf-research/` and `cross-asset-etf-research.zip`. It includes native R source, its US session calendar and report template under `assets/r/`, optional Stata project code under `assets/stata/`, Python source under `assets/engine/`, and the reference materials. No Stata application or license is included. Historical price snapshots and development weight files remain separate user inputs. Unzip the complete folder when using the zip. Building the release bundle uses Python; installing and running its ordinary R route does not.

For a project-local installation, place the complete `cross-asset-etf-research` folder under that project's `.agents/skills/`. Invocation depends on the host's available interpreter and shell access. No other Skill or connector is required.
