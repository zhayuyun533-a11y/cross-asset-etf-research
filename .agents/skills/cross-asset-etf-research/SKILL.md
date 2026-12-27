---
name: cross-asset-etf-research
description: Research historical return–risk tradeoffs of equal-weight, cash-control and twelve-month momentum ETF portfolios with local Python and optional Stata. Replay the frozen six-ETF study, compare drawdowns and daily historical VaR/ES across regimes, and preserve reproducible evidence.
---

# Dynamic Portfolio Risk Management and Momentum Strategies across Market Regimes

不同市场环境下的动态投资组合风险管理与动量策略研究

Use the existing Python/Stata research workflow. Preserve the user's universe, dates, strategy rules, execution assumptions and frozen inputs. Investigate return–risk tradeoffs; do not require momentum to outperform.

## Choose the workflow

- First use or installation: read [runtime setup](references/runtime.md), locate the complete Skill or source checkout, and use the exact installed Python interpreter. Run a synthetic example before presenting market results.
- New E/M historical comparison or a fee sensitivity: read [price comparison](references/price-only.md) and [market data](references/market-data.md). Reuse a frozen snapshot for sensitivities. Verify the US trading calendar. Missing coverage requires a concrete explanation before changing the requested scope.
- Original adjusted-price case: read [archived methodology](references/methodology.md) and the bundled [case study](references/case-study.md) (in a source checkout, use `docs/case-study.md`). This original valuation path differs from the later whole-share accounts.
- USD 600 E/F/C/M execution accounts, tail risk, extreme days or market regimes: read [tail-risk workflow](references/tail-risk.md). Use the private Phase 7 and Phase 8 archives only when available, or run the clearly labelled synthetic example. Do not rebuild private daily paths from public monthly differences.
- Stata replication, C decomposition, paired monthly estimates or proxy regressions: read [Stata workflow](references/stata-workflow.md). Exporting inputs alone is not a completed Stata verification. Absence of a working local licence must remain visible in the result status.

## Research invariants

For the six-ETF execution study, DBC/EFA/GLD/IEF/SPY/VNQ remain fixed. E targets 1/6 each. F targets 1/9 each and 1/3 cash. M assigns 1/6 to each ETF whose trailing 12-month adjusted return is strictly positive. C matches M's target cash and equal-weights the invested balance across all six. Whole-share rounding, portfolio drift and independent fees can make actual cash weights differ.

The primary account uses USD 600, whole shares, 10 bp per side and zero-interest cash. Prior-month-end plans execute at the first common next-month close. Existing holdings bear that day's price change. Dividends are recognized on the ex-date using prior holdings, enter NAV as receivables and become spendable after 30 calendar days. Retain the original sizing algorithm, costs and prospective tracking protocol.

Never splice adjusted-price E/M results into the E/F/C/M execution-account comparison. Do not add strategies, market filters, models or optimization in response to weak results. GARCH belongs to a separate article and is outside this project.

## Interpret and deliver

Report final wealth, CAGR, maximum drawdown and daily tail loss together. State which benchmark is being used. A shallower drawdown does not imply smaller same-day losses or higher return. Own-tail ES and common-date comparisons answer different questions; disclose the date-selection rule and tie handling. VaR/ES are historical realized-account descriptions, not next-day forecasts or limits on possible loss.

Use a new output directory. Retain input fingerprints, method, actual sample dates, counts and software versions. Check the run status and generated evidence before saying verification passed. A failed explicit replication must not be replaced by unrelated saved statistics.

All historical segments have already been examined. Regime splits and overlapping windows are descriptive and not independent validation. The future tracking ledger starts empty; its first scheduled full observation is January 2027 under the unchanged protocol. Do not backfill it with historical simulations or synthetic tests.

Share derived research summaries and source code only. Keep raw market data, per-asset daily holdings, private archives, absolute personal paths, vendor responses, logs and licence details local. This workflow does not submit trades or authorize public pushing or publishing.
