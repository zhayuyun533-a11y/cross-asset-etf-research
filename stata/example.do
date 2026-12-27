*! Annotated native Stata example. Run from the repository root.
version 19.0
set more off
args inputdir outputdir initialcapital

* Recommended production entry: stata/run.py. It snapshots derived inputs,
* verifies results against the supplied reference tables, and records file hashes.
* This direct teaching entry illustrates the native calculations independently.
*
* First run python3 -m etf_backtest.demo runs/demo --export-stata
* do "stata/example.do" "runs/demo/results/stata_inputs/fee_10bp" "runs/demo/stata-native" 600
* The output directory must not exist. Parent directories must already exist.
* Use the initial capital in the input manifest, not a new capital assumption.
if `"`inputdir'"' == "" | `"`outputdir'"' == "" | `"`initialcapital'"' == "" {
    display as error "Supply input directory, a fresh output directory, and original initial capital."
    exit 198
}
mkdir `"`outputdir'"'
do "stata/research.do" `"`inputdir'"' `"`outputdir'"' `initialcapital'

* Daily audit: entry fees are measured against original initial capital;
* volatility excludes the fee-only opening row. Drawdown includes that row.
import delimited using `"`outputdir'/stata_audit.csv"', case(preserve) asdouble clear
format TotalReturn CAGR Volatility MaxDrawdown %9.4f
list Strategy CAGR Volatility MaxDrawdown, noobs

* Monthly paired mean = M return minus E return, in decimal return units.
* The fixed six-lag Newey-West estimate is primary; three and twelve are checks.
* This monthly mean is neither a CAGR difference nor evidence of causal alpha.
* Fewer than 24 paired months exports descriptive data, without inference.
* Numerically constant gaps (range <= 1e-12) export no significance claim.
import delimited using `"`outputdir'/stata_inference.csv"', case(preserve) asdouble clear
format MeanDifference SE Lower95 Upper95 PValue %9.5f
list Lag Primary N MeanDifference SE Lower95 Upper95 PValue Status, noobs

* The development/validation/holdout labels refer to already examined history.
* No t-tests are applied to overlapping 36- or 60-month windows.
import delimited using `"`outputdir'/stata_subperiods.csv"', case(preserve) asdouble clear
format MeanDifference SDDifference EMean MMean %9.5f
list, noobs
