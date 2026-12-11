# Set up and invoke the Python engine

Use Python 3.11 or newer. Resolve the actual Skill directory before running commands; it may be outside the current project. Reuse a compatible environment and use its exact Python path for every command. Check that `python -m etf_backtest compare --help` includes `--fee-bp` and `--verify-us-calendar`.

## Source checkout

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[test]"
python -m etf_backtest.demo runs/demo
```

On Windows use `.venv\Scripts\Activate.ps1`. Choose a fresh demo/output directory. Initial installation needs a package index or compatible local wheels; the installed synthetic demo needs no market download.

## Portable Skill

The bundle contains engine source under `assets/engine/`. Set up a fresh environment with:

```bash
"<python-3.11-or-newer>" "<skill-directory>/scripts/setup_runtime.py" "<new-environment-directory>"
```

The setup script prints the exact interpreter path: `<environment>/bin/python` on macOS/Linux or `<environment>/Scripts/python.exe` on Windows. From a source checkout it validates and installs the adjacent project instead. If offline, supply all compatible dependencies and build requirements from `pyproject.toml` through pip's local wheelhouse configuration.

```bash
"<environment-python>" -m etf_backtest.demo "<new-demo-folder>"
```

If setup or dependencies fail, report the actual error. Saved tables and the bundled case study remain readable; do not claim a run completed.

## Build and install a bundle

From the source repository:

```bash
python tools/build_skill_bundle.py "<new-bundle-parent>"
```

The result contains `cross-asset-etf-research/` and `cross-asset-etf-research.zip`, including Python source, reference materials and optional Stata portfolio-analysis code. Historical prices and development weight files remain separate user inputs. Unzip the complete Skill folder under a project's `.agents/skills/` to install it.

## Optional Stata

Use the same Python environment for `stata/run.py` in the source checkout, or `assets/stata/run.py` in an installed bundle. A licensed Stata 19+ executable can be selected with `--stata PATH` or `ETF_STATA`; no software or license is included. Read [Stata workflow](stata-workflow.md) for the required portfolio CSV schema. Missing Stata does not prevent Python comparisons.
