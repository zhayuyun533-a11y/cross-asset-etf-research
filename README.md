# Dynamic Portfolio Risk Management and Momentum Strategies across Market Regimes

**不同市场环境下的动态投资组合风险管理与动量策略研究**

A reproducible Python and Stata study of the return–risk trade-offs of cross-asset ETF momentum, cash allocation and small-account execution.

[![Tests](https://github.com/zhayuyun533-a11y/cross-asset-etf-research/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/zhayuyun533-a11y/cross-asset-etf-research/actions/workflows/tests.yml) · [Validation evidence](docs/publication-validation.json)

**Validation:** 370 automated tests passed locally with licensed Stata; the public CI runs without a Stata licence and marks native checks as optional.

**Main finding:** momentum had a shallower maximum drawdown than a fixed-cash portfolio in this historical sample, but lower terminal wealth and similar, slightly higher, average losses in its own worst 5% of trading days. The benchmark and the risk measure change the conclusion.

[Research report](docs/research-report.md) · [Report PDF](docs/research-report.pdf) · [One-page summary](docs/executive-summary.md) ([PDF](docs/executive-summary.pdf)) · [Download Codex Skill](cross-asset-etf-research.zip?raw=1) · [Installation](docs/installation.md)

Read the reports without installing Python or Stata. [The v1.0.0 release](https://github.com/zhayuyun533-a11y/cross-asset-etf-research/releases/tag/v1.0.0) also provides offline reports, source, the Skill and checksums.

**v1.0.0 research materials:** source code, derived results, English reports and an installable Codex Skill. [Release notes](docs/release-notes-v1.0.0.md) document the completed scope and verification. All account results are historical simulations.

## The research question

How do dynamic cash exposure and twelve-month absolute momentum change portfolio losses, recoveries and long-run wealth across market environments? The purpose is to explain the trade-off; the analysis does not assume momentum should win.

The primary account starts with **USD 600**, trades whole shares, pays **10 bp on each side**, earns zero cash interest and recognises dividends as receivables until they become spendable after 30 calendar days. The frozen history covers **2008–2025**, six ETFs and 216 months. Its 4,529 closing NAV observations provide 4,528 close-to-close risk returns.

| Portfolio | Monthly target | Role |
| --- | --- | --- |
| E | Each of six ETFs gets 1/6 | Fully invested equal-weight benchmark |
| F | Each gets 1/9; cash gets 1/3 | Simple fixed-cash benchmark |
| C | Match M's target cash; divide the rest equally across all six | Cash-matched diagnostic |
| M | Each ETF with strictly positive trailing twelve-month adjusted return gets 1/6; otherwise its share stays in cash | Momentum portfolio |

The ETFs are DBC, EFA, GLD, IEF, SPY and VNQ. Targets are determined at month-end; execution is at the next common session's close. Whole shares and trading costs make realised cash differ from target cash. These comparisons are historical diagnostics, not a causal identification of stock selection or timing skill.

## Read the result

<!-- RESULTS:START -->
| Portfolio | Terminal wealth | CAGR | Maximum drawdown | 95% VaR | 95% ES |
| --- | --- | --- | --- | --- | --- |
| E | $1,697.43 | 5.95% | −37.67% | 1.15% | 1.94% |
| F | $1,263.05 | 4.22% | −25.00% | 0.74% | 1.27% |
| C | $1,137.84 | 3.62% | −17.85% | 0.71% | 1.20% |
| M | $1,175.98 | 3.81% | −18.92% | 0.78% | 1.29% |
<!-- RESULTS:END -->

VaR and ES are historical daily loss measures, shown as positive loss magnitudes here. Each portfolio's own tail uses its own loss dates. A separate same-day comparison holds event dates constant: on 16 March 2020, M lost 6.16% while F lost 3.46%. Neither table establishes future loss bounds or statistical equivalence.

![Return, drawdown and daily tail-risk trade-offs](docs/assets/tail-risk-overview.svg)

The full report separates the whole-share account from the earlier adjusted-price, fractional-share case. It also explains market regimes, transaction-cost sensitivity, attribution, the 99% tail and sample limitations.

## Run a synthetic example

Use Python 3.11+ and Git. The commands below clone the public repository and enter its root before installation. If you already downloaded and extracted the source ZIP, open the folder containing `pyproject.toml` and start at the virtual-environment command. Installation may need network access; subsequent synthetic runs use no market download.

```bash
git clone https://github.com/zhayuyun533-a11y/cross-asset-etf-research.git
cd cross-asset-etf-research
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[test]"
.venv/bin/python -m etf_backtest.stage9 --synthetic --output-dir runs/tail-demo
.venv/bin/python -m pytest -q
```

Use a fresh output directory for every run. On Windows, replace `.venv/bin/python` with `.venv/Scripts/python.exe`. Synthetic results test the workflow and do not represent observed ETF performance. The [visitor installation check](docs/visitor-validation.json) records fresh public-download installation, source tests and synthetic reproduction.

## Reproduce the frozen four-portfolio study

The private Stage 7 and Stage 8 archives are required for exact historical reproduction. They are not included in a public package. Replace the example archive arguments with local files you are authorised to use.

```bash
.venv/bin/python -m etf_backtest.stage9 \
  --phase7-archive /path/to/ETF-Stata-Phase7.zip \
  --phase8-archive /path/to/ETF-Stata-Phase8.zip \
  --output-dir runs/historical-tail \
  --stata /path/to/stata-mp
.venv/bin/python tools/render_research_report.py --results runs/historical-tail
```

Python checks archive fingerprints, scenario identity and aligned daily accounts. Stata independently reconstructs returns from NAV and computes ordered losses and fractional tail weights. A Python-only run remains available; the verification record states whether Stata was actually run. The renderer binds its tables to the selected result files. No earlier exploratory calculation is accepted as a new verification.

HTML and Markdown rendering use the Python standard library. To also rebuild the shareable PDFs, install the optional report dependency and add `--pdf`:

```bash
.venv/bin/python -m pip install -e ".[report]"
.venv/bin/python tools/render_research_report.py --results runs/historical-tail --pdf
```

PDF rendering uses available system fonts with a standard-font fallback. `--font-regular`, `--font-bold` and `--font-cjk` accept your own TrueType font files for other platforms; a TTC can also use `--font-cjk-index`. The report manifest records renderer and font fingerprints without storing local font paths.

For the established E/M adjusted-price workflow, the export and Stata checks are already connected:

```bash
.venv/bin/python -m etf_backtest.demo runs/em-demo --export-stata
.venv/bin/python stata/run.py --run-dir runs/em-demo/results --output-dir runs/em-checked
```

See the [Stata guide](docs/stata-guide.md) for the licensed local runtime and optional monthly inference. The four-portfolio whole-share inputs retain their own schema and identities; they are not relabelled as E/M inputs.

## Research history and scope

Eight completed stages established data exchange, cash-matched controls, report and exposure analysis, market-state sensitivity, fixed cash and a prospective protocol, execution constraints, risk-adjusted diagnostics, and asset attribution. Stage 9 adds daily 95%/99% historical VaR and Expected Shortfall, independent Stata checks and a final synthesis. [The report](docs/research-report.md) brings that evidence together; [Stage 8](docs/phase8.md) and the [original adjusted-price case](docs/case-study.md) remain archived with their original assumptions.

All 2008–2025 segments have been inspected. **Prospective observations: 0 completed months as of 27 December 2026.** Existing tracking rules remain frozen; future observations are recorded separately. The GARCH article is a separate work and contributes no model or result to this project. No machine learning or new trading rule is introduced.

## Reuse, inspect and install

- [Install the Codex Skill](docs/installation.md) for a repeatable natural-language workflow.
- [Read the statistical and data limitations](docs/research-report.md#limitations).
- [Use the English résumé description](docs/resume-project.md).
- [Read the v1.0.0 release notes](docs/release-notes-v1.0.0.md) and [dated local acceptance archive](docs/acceptance-v1.0.0.md).

Raw vendor prices, detailed private account ledgers, personal files and software licence information are excluded from release artifacts. Shared tables contain derived research summaries. Code is licensed under [MIT](LICENSE); third-party data and Stata retain their own terms.
