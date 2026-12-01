# Native R research and HTML workflow

Read [runtime setup](runtime.md) first. Resolve `<r-directory>` to an absolute path: the repository's `r/`, or the installed Skill's `assets/r/`. Run through R's interpreter, never by executing a `.R` path alone. Outputs may be in the user's project regardless of where the Skill is installed.

## Verify with synthetic input

```bash
Rscript "<r-directory>/run.R" demo --output-dir "runs/r-demo"
```

Default capital is USD 10,000 and per-side fee 10 bp. `--initial-capital` and `--fee-bp` can override them. Read `manifest.json` to confirm `input_kind: synthetic`, actual dates and requested settings. Frozen fictional prices are retained at `runs/r-demo/_inputs/prices.csv`. The demo creates its own inputs and needs no market-data download.

In a source checkout, RStudio users can open `cross-asset-etf-research.Rproj`, then run `source("r/setup.R")` and `source("r/example.R")` from its root. `example.R` runs a synthetic study; reusable modules can be sourced without triggering a backtest. For an installed bundle, source files using the resolved `assets/r/` absolute paths.

## Historical comparison

First verify the US-listed ETF symbols, USD currency and adjusted-close source following [market data](market-data.md). The native downloader records its verification and requests warmup:

```bash
Rscript "<r-directory>/run.R" download \
  --tickers DBC EFA GLD IEF SPY VNQ --start 2008-01 --end 2025-12 \
  --output-dir "local-data/r-snapshot"
Rscript "<r-directory>/run.R" compare \
  --prices "local-data/r-snapshot/prices.csv" \
  --provenance "local-data/r-snapshot/provenance.json" \
  --tickers DBC EFA GLD IEF SPY VNQ --start 2008-01 --end 2025-12 \
  --input-kind historical --initial-capital 10000 --fee-bp 10 \
  --output-dir "runs/r-study"
```

Dates are inclusive months. A January 2008 entry compares December 2007 with December 2006 actual month-end adjusted closes. Each monthly target executes at the next common close; old holdings earn the move into later execution closes first. There is no terminal liquidation fee. Historical comparison automatically checks the bundled exchange session calendar. Synthetic comparison skips the real exchange calendar and remains labeled synthetic. Do not invent a `--verify-us-calendar` flag for this R command.

For a local historical CSV, retain a matching source record; the command's ability to parse an unaccompanied CSV does not establish its provenance. Source verification must precede presenting it as verified historical evidence.

## Rerun a fee or capital setting

Verify the old manifest's price hash, source, tickers, dates and capital before a fee-only change. Reuse its original local `_inputs/prices.csv` and `_inputs/provenance.json`, or the exact matching download snapshot. Omit the provenance argument only when that run never had one and its source verification remains explicit. Use a new output path.

```bash
Rscript "<r-directory>/run.R" compare \
  --prices "runs/r-study/_inputs/prices.csv" \
  --provenance "runs/r-study/_inputs/provenance.json" \
  --tickers DBC EFA GLD IEF SPY VNQ --start 2008-01 --end 2025-12 \
  --input-kind historical --initial-capital 10000 --fee-bp 25 \
  --output-dir "runs/r-study-25bp"
```

R's requested rate becomes the main rate for `summary.csv`, cohorts and HTML. `fee_tables.csv` contains 0/5/10/20 bp plus the requested rate, with return, drawdown, recovery and cost fields for each strategy. Use the 10 and requested rows for fee comparison. The same frozen prices serve every fee case. A capital change should be identified explicitly and is a separate run.

## Results and interpretation

- `summary.csv`, `recovery.csv`, `portfolio_daily.csv`: main-fee strategy metrics, deepest-drawdown event and daily portfolio paths.
- `monthly_returns.csv`, `annual_returns.csv`: geometrically compounded portfolio returns.
- `rolling_windows.csv`, `rolling_comparison.csv`: independent fresh-cash 36/60-month entry cohorts and paired E/M comparisons. Use only complete common windows; state denominators. Recovery cannot use observations after a cohort's own end.
- `drawdown_episodes.csv`: episode-level peak/trough/recovery with recovered, unrecovered and no-drawdown status distinguished.
- `allocation_summary.csv`, `target_allocations.csv`, `trade_statistics.csv`: holdings exposure, target history, cash, turnover and cost evidence.
- `etf_annual_returns.csv`, `etf_max_drawdown.csv`, `etf_correlations.csv`, `etf_selection_rates.csv`: per-ETF context, distinct from portfolio results.
- `fee_tables.csv`, `manifest.json`: fee comparison, settings, source and fingerprints. Additional derived tables may be listed in the manifest.

Rates and weights use decimal fractions. CAGR uses elapsed actual days / 365.25; volatility is sample daily standard deviation × sqrt(252), excluding the initial fee-only row. Return/drawdown include the pre-fee initial capital anchor. At a fresh entry, the initial fee is part of its return and drawdown. Recovery blanks require reading the status before interpreting them.

## Render and share

With Quarto installed:

```bash
Rscript "<r-directory>/run.R" report --run-dir "runs/r-study" --output "runs/r-study/report.html"
```

The wrapper resolves paths and renders an independent HTML from existing results; it does not download or recompute prices. Alternatively, render the source template with `quarto render "<r-directory>/report.qmd" -P "run_dir:<absolute-run-directory>" --output report.html`. Use an absolute run directory for direct rendering, and a new HTML output path.

For public sharing, keep only the HTML and derived portfolio/summary CSVs plus sanitized source/period/fees/status/hashes. Exclude `_inputs/`, full daily ETF price tables, raw provider responses and personal paths. Local `manifest.json` and original snapshot support private replay; public artifacts must not imply they include raw inputs. The original 600-unit Python archive and fresh USD 10,000 R research answer different questions and must be labeled separately.

## Market exposure and economic environments

For reconciled per-asset contributions, actual interval-begin allocations, three ETF proxy sensitivities, or retrospective FRED CPI/rate/recession groups, follow [exposure workflow](exposure-workflow.md). Run the optional `exposure` command against the original frozen R run; `report --exposure-dir` validates and includes its output. This does not alter trading or cash interest.
