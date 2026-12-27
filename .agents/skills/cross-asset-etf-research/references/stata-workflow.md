# Optional local Stata

For the four original whole-share accounts and daily VaR/ES, use the integrated stage 9 command described in [tail-risk workflow](tail-risk.md). It retains E/F/C/M identities and derives daily returns from NAV independently in Stata. The two-strategy and C-decomposition interfaces below remain separate adjusted-price workflows; do not relabel their outputs as four-account execution results.

Use the project Python interpreter. Add `--export-stata` to the comparison, archived replay or offline demo without changing any dates, input files, tickers or fees. This writes E/M tables for all preset fees and the optional requested fee. Export requires no Stata. For an old report, rerun from the same frozen input and settings into a new directory. A summary alone cannot recover daily NAV or costs.

Use the repository's `stata/` or installed `assets/stata/`. Verification requires the user's licensed Stata 19+ runtime. For the offline example, choose fresh directories and run

```bash
"<environment-python>" -m etf_backtest.demo runs/demo --export-stata
"<environment-python>" "<stata-directory>/run.py" --run-dir runs/demo/results --output-dir runs/verified
```

For a real comparison, pass the folder containing run_manifest.json as --run-dir. For a single fee, use --input-dir with the relevant stata_inputs/fee_10bp directory or another entry listed in the manifest. Independent five-file inputs are still supported. Set --stata to the executable path when auto-discovery fails.

Check the batch status in stata_batch.json and each selected fee's stata_manifest.json verification status. Inspect the corresponding audit and recovery outputs. Preserve hashes, original input kind, USD capital, and actual first and last dates. Never label export alone as verified. Keep raw logs, private paths and licence information local.

Inference concerns the arithmetic mean of same-month M minus E. Use HAC lag 6 as primary, 3 and 12 as sensitivity checks. Require 24 consecutive paired months for inference. Identify constant differences, short history and examined historical intervals explicitly. Do not treat overlapping windows as independent or interpret monthly mean differences as differences in CAGR.

The three-proxy factor_run.py still needs separately prepared market-panel, coefficient and diagnostic tables. Proxy coefficients are sensitivities and raw-return intercepts do not establish risk-adjusted alpha.

## Cash-matched comparison

For selection versus exposure questions use `--decompose` on the demo, comparison or archive command. It also enables the E/M export. Run the same Stata entry. Check verification.control equals matched, then read stata_decomposition.csv (Primary=1) and stata_control_audit.csv. In stata_decomposition_monthly.csv the raw returns use fractions and the nine gap columns already use percentage points.

C allocates M's target invested fraction equally to all selected universe members at each execution, with its own fees and drift. CE estimates the change associated with time-varying exposure and costs, MC the additional difference associated with screening and costs. ME = CE + MC and Net = LossSaved − GainForgone each month. Use all months when averaging. Report interval uncertainty, period and fee. Do not attribute maximum drawdown or CAGR using the arithmetic decomposition. Historical periods have already been examined.

## Paired report and direct market estimates

After a passed cash-matched batch, run `do "stata/report.do" "verified" "report" 10` in Stata with the actual batch path, a new destination and the selected fee in bp. The installed path is `assets/stata/report.do`. Review performance.csv (percent and USD), paired.csv (primary lag, percentage points per month), paired.png and sensitivity.csv (available fees and lags). Do not reconstruct an interval for the difference from separate portfolio intervals.

Use `--exposure` to include cash matching and run direct estimates from the same frozen prices. This needs SPY, IEF and GLD on the same calendar. Do not add them to the investment basket. Omit the initial partial month only. Check verification.exposure equals checked, then inspect Status for each model in stata_exposure_coefficients.csv and stata_exposure_diagnostics.csv. Use primary lag 6, with 3 and 12 as checks. Estimate E, M, C, ME, CE and MC directly. Report dates, sample size and the minimum of 36 complete months. Do not infer significance for missing proxies, short samples, collinearity, constant outcomes or perfect fits. Intercepts use fractions per month. Betas measure sensitivities. Do not interpret a raw-return intercept as proven alpha.

## Readable report and Python-only mode

Run the local Python interpreter with `stata/report.py --run-dir RUN --verified-dir VERIFIED --output-dir NEW` after verification. The installed path is `assets/stata/report.py`. This validates the result fingerprints, invokes native Stata for tables and interval plotting, and writes tables.html plus report_manifest.json. Omit --verified-dir when Stata is unavailable to create a Python performance-only report explicitly marked not_run. If an explicit batch fails validation, stop and explain the problem. Do not substitute unverified statistics. Both modes require a --decompose or --exposure export and a new directory outside the inputs.
