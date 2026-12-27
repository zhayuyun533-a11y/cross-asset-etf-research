# Daily historical tail risk: E / F / C / M

This is the final historical risk layer of **Dynamic Portfolio Risk Management and Momentum Strategies across Market Regimes** (不同市场环境下的动态投资组合风险管理与动量策略研究). It reuses completed stages 1–8 and the primary Phase 7 USD 600 / Base / Whole accounts. Do not infer daily results from public monthly tables or splice these accounts into the older adjusted-price case.

## Run and verify

Use the exact Python interpreter from [runtime setup](runtime.md). For a dependency and workflow check without private market material, choose a new directory:

```bash
"<environment-python>" -m etf_backtest.stage9 --synthetic --output-dir "<new-demo-folder>"
```

This is synthetic data, not an independent strategy backtest or market evidence. To replay the frozen real study, the user must have the original private Phase 7 and Phase 8 ZIPs:

```bash
"<environment-python>" -m etf_backtest.stage9 \
  --phase7-archive "<private-phase7.zip>" \
  --phase8-archive "<private-phase8.zip>" \
  --output-dir "<new-research-folder>"
```

Add `--stata "<licensed-stata-binary>"` for independent native replication. In a pip-installed Skill, also pass `--stata-do "<skill-directory>/assets/stata/tail_risk.do"`. The source checkout can find its adjacent `stata/tail_risk.do`. Check the generated verification status; an exported input or a Python-only run is not a passed Stata run. Keep raw logs and input copies private.

The bundled independent checker can recalculate the original 64 statistics without importing the engine, pandas or NumPy:

```bash
"<environment-python>" "<skill-directory>/assets/tools/verify_tail_independent.py" \
  "<private-phase7.zip>" --output "<new-check.csv>"
```

The private daily source is Phase 7 `results/daily600.csv.gz`, filtered exactly to Capital 600 / Cost Base / Method Whole / Strategies E,F,C,M. Retain each account's true identity and continuous history. Phase 8 provides already defined monthly market labels. Archive fingerprints and file hashes must be verified before interpreting saved results.

## Metric convention

Calculate each simple net daily return from consecutive closing NAV values. The first recorded NAV reflects initial trading costs; it has no prior closing observation, so exclude that one fee-only return from daily tail statistics. Keep it in account wealth, CAGR and maximum drawdown. For the frozen history this leaves 4,528 returns from 4,529 closing NAVs. Zero-return days and later trading fees remain included. Subperiods 2008–2015, 2016–2020 and 2021–2025 use the same accounts without resetting capital or deleting the first return in later periods.

Let loss `L = -r`. At confidence `p`, sort losses ascending and take order statistic `ceil(p*N)` for empirical VaR (inverse empirical CDF). Sort losses descending for ES. Average exactly `N*(1-p)` observations, including only the needed fractional weight at the boundary. Do not replace this by an unweighted mean of observations above VaR; ties and fractional sample counts make that a different estimator. Positive values denote losses; a non-loss tail may legitimately produce zero or negative values.

For the main common-date comparison (`same_day_summary.csv`), use one named portfolio to define exactly the same fractional tail mass as its ES, then apply those date weights to all portfolios. Share the fractional boundary mass equally across tied boundary losses. Distinguish effective weighted days from the integer count of participating dates. Report the anchor, overlap, tie policy and equality tolerance; outperform/tie/underperform weights are historical conditional descriptions, not future probabilities.

The separate `same_day_floor.csv` sensitivity follows the earlier preliminary display: choose `floor(N*(1-p))` complete dates, sorting loss descending and breaking boundary ties by date. Its integer count intentionally differs from the main fractional ES mass. Keep the two conventions labelled; never present the weighted result as a reproduction of the earlier full-date count.

## Regimes, uncertainty and conclusions

Retain Phase 8 labels: `Weak` is previous-month-end SPY trailing 12-month adjusted return nonpositive; `High` is prior 63-session SPY sample volatility times square-root 252 at least 20%; `RealisedLoss` is the current month's negative SPY return and is retrospective. All are descriptions of already examined history. Per-regime tail counts, especially at 99%, may be very small. Do not interpret lower empirical VaR/ES as a statistically established difference, equivalence or forecast accuracy. Monthly Newey–West intervals do not establish ES differences.

Interpret M relative to E, fixed-cash F and target-cash-matched C separately. C and M can have different actual cash due to whole shares, drift and costs; comparisons are descriptive, not a causal attribution. Discuss wealth forgone alongside drawdown and tail loss. Universe and sample selection, a single frozen snapshot, repeated historical inspection, zero-interest cash, dividend release assumptions and omitted real execution/tax frictions limit generalization.

The prospective tracking protocol is unchanged and separate: first signals may be sealed after 2026-12-31 16:00 New York and before 2027-01-04 09:30; planned first simulated execution is January 4 close; the first completed month can be recorded from February 1. Check actual ledger state before claiming new observations. Do not prefill signals, backfill returns, create orders or add a market filter.
