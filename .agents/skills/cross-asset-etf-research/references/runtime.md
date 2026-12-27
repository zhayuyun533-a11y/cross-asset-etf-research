# Set up the Python runtime

Current research: **Dynamic Portfolio Risk Management and Momentum Strategies across Market Regimes** / **不同市场环境下的动态投资组合风险管理与动量策略研究**, version 1.0.0. Dated acceptance records preserve the original verification runs; they are historical evidence rather than a statement about the repository's current publication status.

Use Python 3.11 or newer. This release was tested with Python 3.14. Reuse an environment already installed for this copy of the Skill, typically `.venv/bin/python` on macOS or Linux and `.venv/Scripts/python.exe` on Windows. Check that `"<environment-python>" -m etf_backtest compare --help` includes `--fee-bp`, `--verify-us-calendar`, `--export-stata` and `--decompose`. If it does not, set up a fresh environment from this release. Use the exact Python path for every run.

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

For the four-portfolio risk workflow, run `"<environment-python>" -m etf_backtest.stage9 --synthetic --output-dir "<new-tail-demo-folder>"`. The portable package includes no private history. See [tail-risk workflow](tail-risk.md) for private archive replay and independent Stata verification.

Use the same environment for `compare` and original replay. An existing output directory requires a new name. If setup reports missing engine source, obtain the complete locally built bundle or use the source checkout. If dependencies are unavailable, report the installation error and keep execution pending. Saved tables and the bundled case study can still be read.

## Source checkout and portable bundle

The source checkout maintains one engine under `src/etf_backtest`. Build a copy of the Skill with that engine and the archived case-study explanation using:

```bash
python tools/build_skill_bundle.py "<new-bundle-parent>"
```

The result contains `cross-asset-etf-research/` and `cross-asset-etf-research.zip`, with Python source under `assets/engine/`, optional Stata scripts under `assets/stata/`, and the reference materials. It includes no raw market data, Stata application or licence. Keep the complete folder when installing the ZIP.

The generated `MANIFEST.json` records each included file's SHA-256 and byte count without personal paths. The ZIP uses a deterministic file order, timestamps and permissions. It is a code-and-instructions package; private Phase 7/8 archives, daily holdings and local logs remain outside it.

## Optional local Stata

Stata needs the user's existing Stata 19+ licence and the project Python environment. Use repository `stata/run.py` or installed `assets/stata/run.py` with compatible portfolio tables; see [Stata workflow](stata-workflow.md). Add `--export-stata` to the Python command and use `--run-dir` on the resulting report. A summary file alone cannot reconstruct daily returns. Use `--decompose` for cash matching or `--exposure` for cash matching and direct regression. Use `report.do` to summarise a verified batch. The independent `research.do` and `factors.do` calculations remain available.

For stage 9 use its integrated `--stata` option. A pip-installed engine also needs `--stata-do "<skill-directory>/assets/stata/tail_risk.do"`, because its installed Python package is separate from the Skill's script folder. This does not alter the research rules.

For a project-local installation, place the complete `cross-asset-etf-research` folder under that project's `.agents/skills/`. Invocation depends on the host's available interpreter and shell access. No other Skill or connector is required.
