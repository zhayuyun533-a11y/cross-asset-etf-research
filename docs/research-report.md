# Dynamic Portfolio Risk Management and Momentum Strategies across Market Regimes

**不同市场环境下的动态投资组合风险管理与动量策略研究**

English research report · v1.0.0 · Historical sample: January 2008–December 2025

## Abstract

This study examines how twelve-month absolute momentum and cash allocation change the risk–return profile of a six-ETF portfolio across market environments. The primary comparison uses four independent USD 600 whole-share accounts: fully invested equal weight (E), fixed one-third cash (F), cash matched to momentum targets (C), and absolute momentum (M). It preserves the existing trading rule, a 10 bp fee on each side, zero cash interest and a 30-calendar-day delay before dividends become spendable. The historical account is evaluated through terminal wealth, compound return, maximum drawdown, historical daily Value-at-Risk (VaR), Expected Shortfall (ES), common-date events and regime diagnostics.

The findings depend on the benchmark and the risk measure. Momentum had lower wealth and shallower maximum drawdown than E. Against F, its maximum drawdown was also shallower, while its own-tail daily losses were close to, and slightly greater than, F's. C had lower terminal wealth than M and smaller drawdown and daily tail losses. Existing monthly inference and asset attribution do not establish a stable return advantage for momentum. The results support a description of particular historical trade-offs, not universal strategy superiority. All reported historical segments have already been inspected; genuine prospective observations remain zero.

## Research question and contribution

The central question is: **what form of risk protection, if any, accompanied momentum's opportunity cost in this history?** A lower maximum drawdown need not imply lower losses on a given market day, smaller own-tail ES or higher risk-adjusted return. These measures answer different questions and must be compared separately.

The research connects a reproducible Python account engine to independent local Stata calculations. Its contribution is the integrated diagnosis: cash exposure, ETF screening, path dependence, small-account execution, costs and dividends are evaluated within a frozen research history. The closing tail-risk analysis adds a missing loss dimension without changing the strategy to fit the observed result.

## Data, accounts and timing

The universe consists of DBC (commodity futures exposure), EFA (developed-market equities outside the United States), GLD (gold), IEF (intermediate US Treasury bonds), SPY (US large-cap equities) and VNQ (US real estate equities). This is a selected, surviving universe rather than an exhaustive investable opportunity set. The historical snapshot was obtained on 23 October 2026. The evaluated account period is 2 January 2008–31 December 2025; earlier prices supply signal warm-up.

Each account begins independently with USD 600. The primary whole-share scenario, labelled `600 / Base / Whole` in the archived study, pays 0.10% of each buy or sell amount. Cash earns zero. Adjusted prices generate momentum signals; unadjusted closing prices and cash dividends support the whole-share ledger. Dividends accrue on the ex-date to the previous closing shares, enter NAV as receivables, and become spendable after 30 calendar days. Their subsequent release is a transfer inside the account, not a second return. The account does not liquidate at the sample endpoint.

| Portfolio | Target at monthly rebalance | Interpretation |
| --- | --- | --- |
| E | Each of six ETFs receives 1/6 | Full risky exposure, equal weight |
| F | Each receives 1/9; 1/3 remains cash | Simple fixed-cash benchmark |
| C | Match M's target cash; distribute risky capital equally across all six | Cash-exposure diagnostic |
| M | Each ETF with strictly positive trailing twelve-month adjusted return receives 1/6; all other shares remain cash | Absolute momentum filter |

Plans use information available at the previous month-end. They execute at the first common session's close in the next month, after the old positions earn that day's return. Whole shares, available funds, price changes and costs affect realised weights. C matches M's **target** cash at a rebalance, not its realised daily cash path. C–M differences therefore include selection, drift and turnover; the comparison is not a causal identification of selection skill.

The canonical daily source contains 4,529 NAV observations and 216 continuous account months. Daily volatility uses the sample standard deviation of close-to-close returns multiplied by √252. Archived monthly volatility and Sharpe figures use monthly returns and their own annualisation; they are not interchangeable with a daily estimate. The first row records initial establishment costs rather than a close-to-close market return. Performance and drawdown retain this initial cost; daily volatility and tail-risk analysis use the subsequent 4,528 returns. There is no reset at historical segment boundaries.

## Evidence from the eight completed stages

The earlier stages remain part of the research record. They are not rerun or reclassified as new observations merely because a final report is produced.

| Completed stage | Research role | Evidence carried into the synthesis |
| --- | --- | --- |
| 1 | Python–Stata exchange and account audit | Fee-specific daily, monthly, summary and recovery inputs reconcile; first-month costs remain in wealth |
| 2 | Cash-matched comparison | C distinguishes reduced risky exposure from further ETF screening; differences vary by historical segment |
| 3 | Reporting and market exposure | Paired monthly inference and SPY/IEF/GLD proxy regressions describe uncertainty and exposures |
| 4 | Market environments and sensitivity | Down-month protection and gains forgone coexist; realised market direction is retrospective |
| 5 | Fixed-cash benchmark and prospective protocol | F provides a simple alternative; common-date drawdown windows and future tracking are fixed |
| 6 | Execution and dividend realism | Whole shares, delayed dividends, fees, slippage and account scale alter feasible paths |
| 7 | Fractional execution and risk-adjusted diagnostics | Fractional shares reduce allocation gaps, but minimum commissions can offset the benefit; monthly alpha remains uncertain |
| 8 | Asset attribution and prior-information states | Price, income and costs explain M–F wealth differences; state diagnostics do not justify a new filter |

The original adjusted-price fractional-share case is analytically distinct from the later whole-share account. For example, its E/M CAGR figures of 6.33%/4.31% are archived results under its own implementation assumptions. They are not substituted for the primary whole-share results below. Likewise, the 85.3% down-month cash-matching ratio in an earlier case is not a proportion of maximum-drawdown improvement and is not transferred to this account.

## Daily tail-risk method

For close-to-close net account return r, loss is L = −r. Given N observations and confidence p, the historical VaR is the loss at ascending rank ceil(pN), the inverse empirical CDF convention. ES is the exact weighted mean of the worst N(1−p) observations. A fractional boundary observation contributes only the weight needed to make that total. This avoids replacing a fractional tail with an arbitrarily rounded number of days. The treatment follows the empirical-tail interpretation discussed by [Acerbi and Tasche, *On the coherence of Expected Shortfall*](https://arxiv.org/abs/cond-mat/0104295).

Results are calculated at 95% and 99%. Values are signed losses in the underlying tables; a negative value would describe a gain rather than being silently clipped to zero. In this account the reported full-sample values are positive. ES is not obtained by simply averaging all observations greater than or equal to VaR: ties and fractional tail mass require care. The implementation apportions boundary ties proportionally for event-date comparisons.

An effective tail weight below 20 observations is flagged as limited; below 5, the estimate is suppressed. These are reporting safeguards, not evidence that a larger sample makes the historical estimate predictive. The full-period 99% tail represents only about 45 trading days, and many regime tails are smaller.

Two event questions are kept separate. **Own-tail risk** selects each portfolio's own worst observations and measures its own ES. **Same-day comparison** selects an anchor portfolio's tail, then applies the identical date weights to E, F, C and M. The latter is conditional on the anchor and is not the other portfolios' ES. Common-date snapshots and each portfolio's own worst day are also reported separately. Event selection affects the apparent comparison and cannot be interpreted as a future win probability.

## Primary historical results

<!-- RESULTS:START -->
| Portfolio | Terminal wealth | CAGR | Maximum drawdown | 95% VaR | 95% ES |
| --- | --- | --- | --- | --- | --- |
| E | $1,697.43 | 5.95% | −37.67% | 1.15% | 1.94% |
| F | $1,263.05 | 4.22% | −25.00% | 0.74% | 1.27% |
| C | $1,137.84 | 3.62% | −17.85% | 0.71% | 1.20% |
| M | $1,175.98 | 3.81% | −18.92% | 0.78% | 1.29% |
<!-- RESULTS:END -->

![Return, drawdown and daily tail-risk trade-offs](assets/tail-risk-overview.svg)

E–M compares a full risky allocation with a momentum strategy that can hold cash. Against E, M reduced realised drawdown and daily tail losses, while accumulating less wealth. The F comparison is more demanding: a simple static cash reserve already absorbed a substantial portion of risky exposure. M's shallower maximum drawdown did not carry through to a lower full-sample own-tail ES. Close point estimates do not establish equality or equivalence; no ES-difference hypothesis test is claimed.

M ended with more wealth than C, but C had a smaller maximum drawdown and smaller own-tail losses. This is another return–risk trade-off, not evidence that the screening step dominates a matched-cash alternative. The different account paths, cash drift and trading costs prevent interpreting the contrast as a pure selection effect.

<!-- TAIL99:START -->
| Portfolio | 99% VaR | 99% ES |
| --- | --- | --- |
| E | 2.32% | 3.43% |
| F | 1.67% | 2.25% |
| C | 1.49% | 2.07% |
| M | 1.60% | 2.29% |
<!-- TAIL99:END -->

M's 99% VaR threshold is lower than F's while its 99% ES is higher. The loss quantile and the average of the more severe losses need not rank portfolios identically. Neither measure is a maximum possible daily loss.

## Extreme days and matched dates

On 16 March 2020, the account's M portfolio lost approximately 6.16%, compared with F's 3.46%. This counterexample is compatible with M having a smaller maximum drawdown over the entire history. Drawdown concerns a cumulative peak-to-trough path; a daily tail statistic concerns a one-day distribution. F's own worst day and M's own worst day also occur under different exposures.

<!-- SAMEDAY:START -->
| 95% tail dates chosen by | E mean loss | F mean loss | C mean loss | M mean loss | Effective days |
| --- | --- | --- | --- | --- | --- |
| E | 1.94% | 1.21% | 1.04% | 0.93% | 226.40 |
| F | 1.85% | 1.27% | 1.06% | 0.92% | 226.40 |
| C | 1.63% | 1.08% | 1.20% | 1.11% | 226.40 |
| M | 1.39% | 0.87% | 1.04% | 1.29% | 226.40 |

These are anchor-conditional losses on identical weighted dates, not four independently selected ES estimates. A separate complete-day sensitivity uses floor[N(1−p)] dates, with earlier dates breaking equal-loss ties. Its results are saved in same_day_floor.csv; that rounded event sample is not substituted for exact weighted ES.
<!-- SAMEDAY:END -->

The anchor is explicit in every comparison. Choosing E's extreme dates, M's extreme dates or a calendar event creates different conditional samples. Fractional boundary weighting preserves the same effective mass as ES. The event record includes joint returns rather than implying that independent worst days happened together.

## Market regimes and historical segments

The continuous segments are 2008–2015, 2016–2020 and 2021–2025. Returns at each new segment begin from the preceding closing NAV; positions and wealth continue unchanged. These segments are descriptions of viewed history, including the period originally designated as a historical holdout. Their labels do not restore unseen status.

<!-- SEGMENTS:START -->
| Historical segment | F 95% ES | M 95% ES | Effective 5% tail weight |
| --- | --- | --- | --- |
| 2008–2015 | 1.59% | 1.36% | 100.70 |
| 2016–2020 | 0.93% | 1.32% | 62.95 |
| 2021–2025 | 0.94% | 1.10% | 62.75 |
<!-- SEGMENTS:END -->

The ordering changes between segments. Full-sample similarity therefore conceals different historical episodes and exposures. Segment observations are parts of one account path, not independent replications.

Stage 8 supplies two prior-information regime labels at the monthly decision date: trailing twelve-month SPY adjusted return is nonpositive (`Weak`), and the sample standard deviation of the previous 63 daily SPY returns, annualised by √252, is at least 20% (`High`). Their definitions and thresholds are retained. A third label, the sign of the completed month's SPY return (`RealisedLoss`), is explicitly retrospective. No contemporaneous realised label is used to create a trading rule.

<!-- REGIMES:START -->
| State | Portfolio | Level | N | Tail weight | VaR | ES | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Weak=0 | E | 95% | 3711 | 185.55 | 0.97% | 1.58% | ok |
| Weak=0 | E | 99% | 3711 | 37.11 | 1.82% | 2.76% | ok |
| Weak=0 | F | 95% | 3711 | 185.55 | 0.63% | 1.01% | ok |
| Weak=0 | F | 99% | 3711 | 37.11 | 1.22% | 1.75% | ok |
| Weak=0 | C | 95% | 3711 | 185.55 | 0.72% | 1.24% | ok |
| Weak=0 | C | 99% | 3711 | 37.11 | 1.53% | 2.16% | ok |
| Weak=0 | M | 95% | 3711 | 185.55 | 0.81% | 1.37% | ok |
| Weak=0 | M | 99% | 3711 | 37.11 | 1.63% | 2.41% | ok |
| Weak=1 | E | 95% | 817 | 40.85 | 1.92% | 2.93% | ok |
| Weak=1 | E | 99% | 817 | 8.17 | 3.43% | 4.57% | limited_lt20 |
| Weak=1 | F | 95% | 817 | 40.85 | 1.36% | 2.03% | ok |
| Weak=1 | F | 99% | 817 | 8.17 | 2.31% | 2.85% | limited_lt20 |
| Weak=1 | C | 95% | 817 | 40.85 | 0.68% | 1.04% | ok |
| Weak=1 | C | 99% | 817 | 8.17 | 1.28% | 1.61% | limited_lt20 |
| Weak=1 | M | 95% | 817 | 40.85 | 0.59% | 0.91% | ok |
| Weak=1 | M | 99% | 817 | 8.17 | 1.03% | 1.48% | limited_lt20 |
| High=0 | E | 95% | 3438 | 171.90 | 0.96% | 1.53% | ok |
| High=0 | E | 99% | 3438 | 34.38 | 1.73% | 2.69% | ok |
| High=0 | F | 95% | 3438 | 171.90 | 0.62% | 0.96% | ok |
| High=0 | F | 99% | 3438 | 34.38 | 1.06% | 1.68% | ok |
| High=0 | C | 95% | 3438 | 171.90 | 0.66% | 1.15% | ok |
| High=0 | C | 99% | 3438 | 34.38 | 1.37% | 2.11% | ok |
| High=0 | M | 95% | 3438 | 171.90 | 0.78% | 1.30% | ok |
| High=0 | M | 99% | 3438 | 34.38 | 1.55% | 2.40% | ok |
| High=1 | E | 95% | 1090 | 54.50 | 1.88% | 2.74% | ok |
| High=1 | E | 99% | 1090 | 10.90 | 3.32% | 4.26% | limited_lt20 |
| High=1 | F | 95% | 1090 | 54.50 | 1.29% | 1.89% | ok |
| High=1 | F | 99% | 1090 | 10.90 | 2.23% | 2.71% | limited_lt20 |
| High=1 | C | 95% | 1090 | 54.50 | 0.86% | 1.33% | ok |
| High=1 | C | 99% | 1090 | 10.90 | 1.56% | 1.89% | limited_lt20 |
| High=1 | M | 95% | 1090 | 54.50 | 0.78% | 1.27% | ok |
| High=1 | M | 99% | 1090 | 10.90 | 1.66% | 1.94% | limited_lt20 |
| RealisedLoss=0 | E | 95% | 3020 | 151.00 | 0.86% | 1.37% | ok |
| RealisedLoss=0 | E | 99% | 3020 | 30.20 | 1.69% | 2.29% | ok |
| RealisedLoss=0 | F | 95% | 3020 | 151.00 | 0.60% | 0.99% | ok |
| RealisedLoss=0 | F | 99% | 3020 | 30.20 | 1.11% | 1.78% | ok |
| RealisedLoss=0 | C | 95% | 3020 | 151.00 | 0.60% | 0.92% | ok |
| RealisedLoss=0 | C | 99% | 3020 | 30.20 | 1.10% | 1.50% | ok |
| RealisedLoss=0 | M | 95% | 3020 | 151.00 | 0.62% | 0.96% | ok |
| RealisedLoss=0 | M | 99% | 3020 | 30.20 | 1.14% | 1.56% | ok |
| RealisedLoss=1 | E | 95% | 1508 | 75.40 | 1.71% | 2.68% | ok |
| RealisedLoss=1 | E | 99% | 1508 | 15.08 | 3.22% | 4.57% | limited_lt20 |
| RealisedLoss=1 | F | 95% | 1508 | 75.40 | 1.03% | 1.68% | ok |
| RealisedLoss=1 | F | 99% | 1508 | 15.08 | 2.19% | 2.63% | limited_lt20 |
| RealisedLoss=1 | C | 95% | 1508 | 75.40 | 1.02% | 1.65% | ok |
| RealisedLoss=1 | C | 99% | 1508 | 15.08 | 1.97% | 2.71% | limited_lt20 |
| RealisedLoss=1 | M | 95% | 1508 | 75.40 | 1.11% | 1.80% | ok |
| RealisedLoss=1 | M | 99% | 1508 | 15.08 | 1.98% | 3.17% | limited_lt20 |

Weak and High use prior information; RealisedLoss is retrospective. Limited or suppressed tails should not be used to rank protection with confidence.
<!-- REGIMES:END -->

Regime tail estimates are conditional descriptions, not forecasts or controlled causal comparisons. They use the month's pre-existing state to group daily returns. The earlier Stage 4/5 volatility label used a twelve-month monthly-return window and a 15% threshold; it answers a different archived specification and is not silently merged with Stage 8's 63-session, 20% definition.

The existing Stage 8 monthly M–F mean difference was −0.5097 percentage points in weak prior-SPY months and +0.0713 in positive months. The spread was −0.5810 points, with a 6-lag Newey–West 95% interval of [−1.4797, +0.3176] and two-sided p = 0.2039. These estimates do not establish a reliable state-switching opportunity. Monthly mean intervals also do not quantify uncertainty in the daily ES difference.

## Return attribution and implementation

The Stage 8 primary account ended USD 87.07 behind F despite leading it in 113 of 216 months. The difference in cumulative dollar P&L decomposes into price changes (−USD 67.89), dividends (−USD 4.18) and costs (−USD 15.01), with rounding applied separately. The main asset differences were EFA (−USD 105.55), VNQ (−USD 44.87) and an offset from SPY (+USD 41.32). Both accounts made money on EFA; a negative contribution difference means M made less. Dollar contributions can be added through time. Monthly return contributions use each account's own opening NAV and cannot be multiplied by initial capital to recover terminal dollars.

Stage 7's M-on-F monthly intercept was +0.0646 percentage points, with a 95% interval of [−0.1505, +0.2796] and p = 0.5546 under the principal 6-lag Newey–West setting. The estimate controls a specified linear benchmark relation and does not by itself measure timing ability. The annualised monthly Sharpe difference M–F was −0.050, with a paired-block interval of [−0.458, +0.334]. The history does not establish a stable risk-adjusted advantage.

Whole shares matter with USD 600. In the archived execution comparison, allowing only SPY fractional shares reduced M's missed target months from 60 to 2. A fractional strategy with a rebalance threshold ended at USD 1,287.05 under proportional fees, but at USD 623.81 when the archived minimum commission and slippage assumptions were combined. Its whole-share counterpart ended at USD 956.37 under those same stressed costs. These are sensitivity accounts, not replacements for the primary Whole/Base path. Fees change future resources and trades, so terminal differences cannot be attributed solely to the sum of saved fees.

The complete Stage 7 grid contained stopped and impaired paths under expensive fractional scenarios. They remain documented rather than being filled with zero returns. Stage 8 required all four paths to be complete and unimpaired, retaining 46 of 48 scenarios. Those 46 scenarios share the same market history and are not 46 independent validation trials. The primary four accounts used here meet the archived eligibility rule.

## Reproducibility and validation

The current report is generated from the formal Stage 9 outputs. The source archives and every relevant input are fingerprinted; the preserved Stage 7–8 link is checked. Python reconstructs net daily returns from unchanged NAV and applies an empirical-quantile/excess-loss calculation. Native Stata independently reconstructs the same returns from NAV, sorts losses and accumulates exact fractional tail weights. This independent arithmetic addresses implementation agreement, not statistical or economic certainty.

The previously reported 64 exploratory checks consist of four portfolios × four windows × two confidence levels × two measures. Formal execution recalculates all 64 from the archives and compares the two software implementations again. It does not promote a trial output into accepted evidence by copying it. Further checks cover regime grouping, common-date conditional loss comparisons, input alignment, ties, exact and fractional tails, all-cash returns, non-finite data and limited samples.

<!-- VERIFICATION:START -->
The selected fresh run records **passed** formal verification using native Stata 19.5. It recalculates **64 core VaR/ES scalar estimates**, **160 tail estimates including regime groups**, and **18112 daily return values**. The maximum absolute Python–Stata tail discrepancy is 5.2e-17 in decimal-return units. Same-day conditional averages and independent performance calculations also pass reconciliation. The exploratory reference is separately checked at its saved precision; it is not reused as a formal calculation. The report manifest hashes the exact selected input tables and generated outputs.
<!-- VERIFICATION:END -->

The archived eight-stage acceptance records document their original validation. In particular, Stage 8 verified 3,036 Stata estimates, while its public single-scenario example contains 66 estimates. Those counts describe different comparison scopes. Current Stage 9 validation is stated separately rather than added to earlier test totals, which overlap.

HTML and Markdown generation require only the Python standard library. Optional PDF rendering uses ReportLab 4.4.10, installed with the project’s `report` extra. The renderer detects available system fonts; other platforms fall back to standard PDF Latin and predefined CJK fonts. Optional TrueType font arguments allow an explicit embedded font selection, and the report manifest records rendering versions and font fingerprints without local paths. Page count and visual layout should be checked after changing fonts.

Exact historical reproduction requires the private source archives. The public code and synthetic example remain usable without the private prices or detailed ledger. A successful synthetic run validates workflow behaviour and must never be presented as observed ETF performance. The shared research materials include source code, derived summary tables, reports and an installable Skill, selected through an explicit allowlist. Private source archives and detailed account ledgers are excluded.

## Limitations

- **Selection and survivorship:** six retrospectively selected, surviving ETFs omit alternatives, failed funds and other asset classes. Universe and inception constraints affect the result.
- **Repeated historical inspection:** the full 2008–2025 history, including its original holdout segment, has been viewed repeatedly. New risk summaries are further description of that history, not a fresh sample.
- **Benchmark dependence:** E changes risky exposure, F imposes a fixed reserve and C follows M's target reserve. None isolates a causal source of performance. F itself was introduced after earlier historical inspection.
- **Sample and tail uncertainty:** a handful of crises drive severe tails. Serial dependence, nonstationarity and small conditional samples limit interpretation. Point estimates are not calibrated future guarantees; close ES values do not demonstrate equivalence.
- **Regime design:** threshold-based labels are coarse. Prior-information states differ from realised within-month direction. Archived regime specifications are retained with their own definitions rather than blended.
- **Execution realism:** closing-price fills, same-day use of sale proceeds, the dividend delay and the cost schedule are modelling assumptions. Tax, foreign-exchange conversion, settlement constraints, bid–ask dynamics, market impact and actual broker fills are not modelled.
- **Data and revisions:** the work relies on one vendor snapshot. Adjusted histories can be revised, and complete contemporaneous data vintages are unavailable. Historical cash-rate sensitivity used lagged monthly proxies, not personal realised account rates.
- **Inference and multiplicity:** the earlier monthly Newey–West and Holm procedures apply to their specified comparisons. They do not supply an ES confidence interval or control error across every exploratory choice. Scenario exclusion can also create selection effects.
- **Implementation agreement:** Python–Stata agreement and automated tests can detect errors but do not prove the strategy is economically valid. Some shared data errors could affect both implementations.

## Prospective observation and scope closure

The genuine prospective record contains **0 completed months as of 27 December 2026**. The existing protocol was frozen in December 2026 and uses independent USD 600 adjusted-price fractional accounts with zero cash interest and 10 bp each side. That prospective account specification is distinct from this report's whole-share historical primary account.

The first signal may be sealed after 16:00 New York time on 31 December 2026 and before 09:30 on 4 January 2027. Simulated execution is scheduled for 4 January's close; the first completed month can be recorded from 1 February 2027. The first fixed evaluation uses the initial 36 completed months and the existing M–F mean, Newey–West interval and drawdown rules. Local hashes do not provide independent third-party timestamps. No signal, future return or live trade is fabricated or prefilled.

This closes the main historical research question. VaR and ES add a final risk diagnostic; they do not create a new strategy. The separate GARCH article remains a separate research work, with no fitted GARCH result used here. No machine-learning extension or new trading filter is introduced.

## Conclusion

Momentum's historical risk protection was conditional on what was measured and what it was compared against. It reduced maximum drawdown relative to full equal weight and fixed cash, while giving up wealth. Relative to fixed cash, the protection did not extend to consistently smaller severe one-day losses. Cash matching, attribution and execution analysis further weaken a simple claim that screening alone created the observed benefit. The evidence describes a return–risk trade-off across market environments; it does not establish stable excess return, universal tail protection or dominance over a simple cash allocation.

## Sources and reproducible materials

The primary source is the project's frozen local Stage 7 daily account archive and its linked Stage 8 attribution/state archive, with SHA-256 values recorded in the formal run manifest. Original phase reports and acceptance records remain unchanged. [Stage 8's public summary](phase8.md) and [original adjusted-price case](case-study.md) document distinct parts of the history. The empirical ES convention is informed by [Acerbi and Tasche (2002)](https://arxiv.org/abs/cond-mat/0104295). The code, synthetic examples and saved verification record allow the stated arithmetic to be inspected and reproduced without implying access to unpublished vendor data.

Derived outputs: [performance](data/performance.csv), [core tail estimates](data/tail_summary.csv), [regime tails](data/regime_tail.csv), [exact weighted same-day comparison](data/same_day_summary.csv), [complete-day sensitivity](data/same_day_floor.csv), and [formal verification](data/verification.json). These summaries do not contain the private daily account ledger or vendor prices.
