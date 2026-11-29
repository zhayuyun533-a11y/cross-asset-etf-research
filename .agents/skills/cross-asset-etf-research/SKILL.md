---
name: cross-asset-etf-research
description: Use when comparing historical monthly equal-weight and 12-month absolute-momentum strategies for US-listed USD ETFs, studying independent 36/60-month entry windows, changing trading fees or initial capital, checking drawdown recovery, using the native R/RStudio research workflow, or running the bundled synthetic demo.
---

# 跨资产 ETF 策略研究助手

Compare E (monthly equal weight) and M (12-month absolute momentum) using the bundled native R engine. M retains `1/N` in an ETF only when momentum is strictly positive; remaining sleeves stay in zero-interest cash. Both use identical adjusted closes, execution dates and per-side fees. The original Python engine and archived 600-unit study remain available.

## Select the workflow

- **First run or R / RStudio.** Prefer R for new research and HTML reports. Resolve the local or bundled R directory using [runtime setup](references/runtime.md), then follow [R workflow](references/r-workflow.md). Run the synthetic demo before obtaining real prices when verifying a new installation. Label fictional inputs and results as synthetic. R needs no Python or other Skill.
- **New historical comparison.** Use the user's US-listed USD ETFs and inclusive start/end months; bare years mean January through December. Default initial capital is USD 10,000, editable without changing rules. Use a user-supplied adjusted-close CSV of verifiable origin when available; otherwise obtain Yahoo Finance prices. Read [market data](references/market-data.md) for provenance, listings, currency and coverage checks. R historical runs verify the bundled US session calendar automatically.
- **Change fee, capital or replay.** Locate the frozen CSV, provenance and manifest. Match the price fingerprint and preserve the other settings. R retains its inputs under `<run>/_inputs/`. Run in a fresh output directory. A new fee is `--fee-bp` (0.25% = 25 bp per side); compare its rows with 10 bp in `fee_tables.csv`. If frozen inputs are missing, request the saved files; a new download is a separate comparison.
- **Python or archived study.** Respect an explicit Python preference and use [Python comparison](references/price-only.md) plus [runtime setup](references/runtime.md). Explain the archived case using bundled `references/case-study.md` or source `docs/case-study.md`. Replay the original 600-unit continuous path only when requested, following [archived protocol](references/methodology.md). Keep its figures distinct from fresh R results.

## Execute and check

Use `Rscript "<r-directory>/run.R"`, or the exact Python environment path for Python. An installed Skill may be outside the current project; resolve its absolute location rather than assuming `r/` exists in the working directory. Verify the exit status and actual output manifest before reporting success.

Keep the requested basket and end month. If history is insufficient, report affected ETFs/dates and the earliest verified candidate start; wait for confirmation before narrowing the window. Do not replace prices, shorten dates or drop symbols silently.

R exports independent monthly-entry 36/60-month cohorts. Each starts from cash with its own entry fee and pre-fee capital high; use the same complete eligible windows for E/M. Recovery is censored at each window's end. Overlapping windows describe this sample, not independent observations or a future win probability. Read the rolling tables instead of treating slices of a continuous path as new investments.

## Explain and deliver

Lead in the user's language with which strategy earned the higher net CAGR and which had the smaller maximum drawdown. Compare recovery separately: own peak, trough, recovery date, trough-to-recovery days, then peak-to-recovery days. Label unrecovered events “截至期末未恢复” in Chinese and distinguish no-drawdown paths. Two unrecovered paths do not establish which recovered faster.

Default reporting uses 10 bp per side. Show the 0/5/10/20 bp comparison and whether return ranking changes. For a requested fee, lead with changes versus 10 bp, then show both. In R, `summary.csv`, rolling tables and HTML use the requested fee; `fee_tables.csv` contains the baseline and all fee scenarios. Python's original `performance.csv` remains the 10 bp table. Treat numerical noise as ties and align conclusions with display precision.

State input kind, capital/currency, actual dates, warmup coverage, price source/retrieval date and per-side fees. Link local tables, manifest and frozen inputs for replay. Generate HTML when requested using the R report command. Publish or share only the HTML and derived CSVs; exclude `_inputs/`, raw prices, raw vendor responses and personal paths. Attribute portfolio behavior from allocations, trades and ETF statistics, distinguishing association from causal proof. Keep conclusions within the tested historical rules and sample.
