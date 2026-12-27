# Dynamic Portfolio Risk Management and Momentum Strategies across Market Regimes

**不同市场环境下的动态投资组合风险管理与动量策略研究**

Executive Summary · Historical research · v1.0.0

**Question.** How do momentum screening and cash exposure change the trade-off between cumulative drawdown, severe daily loss and long-run wealth?

**Design.** Four independent USD 600 whole-share accounts invest in DBC, EFA, GLD, IEF, SPY and VNQ over 2008–2025. E is fully invested equal weight; F holds one-third cash; C matches M's target cash and equal-weights its risky portion; M allocates 1/6 to each ETF with positive twelve-month adjusted return. Signals are fixed at month-end and execute at the next common session's close. Costs are 10 bp per side, cash earns zero and dividends become spendable after 30 calendar days. There are 216 months and 4,528 close-to-close risk returns; initial fees remain in account performance.

<!-- RESULTS:START -->
| Portfolio | Terminal wealth | CAGR | Maximum drawdown | 95% VaR | 95% ES |
| --- | --- | --- | --- | --- | --- |
| E | $1,697.43 | 5.95% | −37.67% | 1.15% | 1.94% |
| F | $1,263.05 | 4.22% | −25.00% | 0.74% | 1.27% |
| C | $1,137.84 | 3.62% | −17.85% | 0.71% | 1.20% |
| M | $1,175.98 | 3.81% | −18.92% | 0.78% | 1.29% |
<!-- RESULTS:END -->

**Main result.** Against F, M's maximum drawdown was 6.08 percentage points shallower, but terminal wealth was USD 87.07 lower. Their own-tail 95% ES estimates were close, with M slightly higher. At 99%, ES was 2.29% for M and 2.25% for F. These point estimates do not establish equivalence. On the same day, 16 March 2020, M lost 6.16% and F lost 3.46%: a smaller full-history drawdown does not guarantee a smaller daily shock.

**Across environments.** M's 95% ES was lower than F's in 2008–2015 and higher in both later historical segments. Existing prior-SPY state regressions and risk-adjusted monthly diagnostics have intervals spanning zero. Stage 8 attributed the lower M terminal wealth mainly to smaller EFA and VNQ contributions; 113 winning months out of 216 did not offset the size of losses and missed gains.

**Interpretation.** Cash exposure accounts for a substantial part of the defensive comparison with E. C shows another trade-off: M accumulated more wealth, but suffered larger drawdown and own-tail losses. Costs, weight drift and whole-share constraints prevent a pure causal attribution to ETF selection. Momentum does not dominate the simple cash benchmarks in this sample.

**Validation and limits.** Python and native Stata independently reconstruct returns and empirical 95%/99% VaR and fractionally weighted ES from unchanged NAV. The formal run rechecks the 64 core scalar comparisons; its saved verification record states the actual checks. Selected surviving ETFs, one data snapshot, repeated historical inspection, small extreme-event samples and simplified execution limit external validity. Historical labels are not new sample evidence. Prospective observations are **0 completed months as of 27 December 2026**; the frozen first-36-month evaluation protocol is unchanged. The separate GARCH article is outside this project. All account results are simulations; no real trading performance is claimed.

[Full report](research-report.md) ([PDF](research-report.pdf)) · [Code and workflow](../README.md)
