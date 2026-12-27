# v1.0.0 release notes

**Dynamic Portfolio Risk Management and Momentum Strategies across Market Regimes**  
不同市场环境下的动态投资组合风险管理与动量策略研究

27 December 2026

v1.0.0 completes the historical research with daily tail-risk evaluation and a synthesis of momentum, cash allocation and execution trade-offs. The research materials include reproducible code, derived results, English reports and an installable Codex Skill.

## Added

- Daily historical 95%/99% VaR and exact fractional-tail ES for the primary E/F/C/M whole-share accounts.
- Separate own-tail estimates, anchor-based same-day comparisons, complete-day sensitivity and unchanged market-regime definitions.
- Independent native Stata arithmetic, automated Python reconciliation and input/output fingerprints.
- A full English [research report](research-report.md) ([PDF](research-report.pdf)), [one-page executive summary](executive-summary.md) ([PDF](executive-summary.pdf)) and [résumé wording](resume-project.md).
- An updated [Codex Skill download](../cross-asset-etf-research.zip?raw=1), [installation guide](installation.md) and synthetic examples.

## Preserved

The eight-stage research snapshot, all original strategy rules, USD 600 primary account, costs and dividend assumptions are retained. Historical reports remain archives. The prospective protocol is unchanged and contains **0 completed observations as of 27 December 2026**. The older fractional adjusted-price case remains distinct from the whole-share primary study. The GARCH article is a separate work outside this project's research scope.

## Research conclusion

Momentum had a shallower historical maximum drawdown than fixed cash, but lower terminal wealth and similar, slightly greater, own-tail daily losses. Results vary across benchmarks and historical segments. The evidence does not establish stable excess returns, ES equivalence or strategy dominance.

## Reproducibility and data access

The [report manifest](report-manifest.json) identifies the selected formal run and rendered report files. All 64 core trial comparisons are recalculated as formal results, independently of the exploratory output. Synthetic runs test the workflow and carry no market-performance claim. Exact historical reproduction requires the private linked Stage 7/8 archives; source code and synthetic examples remain usable without them.

The [dated local acceptance record](acceptance-v1.0.0.md) and its [machine-readable record](acceptance-v1.0.0.json) preserve the pre-publication review as an unchanged archive. Their description of local preparation refers to that review stage, rather than the ongoing availability of the research materials.

Shared artifacts exclude raw vendor data, detailed private ledgers, personal files and software licence information. Public summaries are derived research outputs. Publishing the materials does not add new prospective observations or convert simulated account results into live trading performance.
