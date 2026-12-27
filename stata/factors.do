*! Optional native Stata three-proxy verification, version 0.5.0
* Raw monthly returns; coefficients are sensitivities, not holding weights.
* The intercept is not a risk-free-adjusted alpha or a causal estimate.
version 19.0
clear all
set more off
set varabbrev off
args inputdir outputdir inputrows
local expected = real(`"`inputrows'"')
if missing(`expected') | `expected' < 0 | `expected' != floor(`expected') exit 198
local n = 0
local rank = 0
if `expected' > 0 {
    import delimited using `"`inputdir'/market_panel.csv"', varnames(1) case(preserve) asdouble clear
    assert _N == `expected'
    confirm variable Period EReturn MReturn Difference ECashWeight MCashWeight StockReturn BondReturn GoldReturn IncludeInRegression
    confirm string variable Period
    confirm numeric variable EReturn MReturn Difference ECashWeight MCashWeight StockReturn BondReturn GoldReturn IncludeInRegression
    assert !missing(EReturn,MReturn,Difference,ECashWeight,MCashWeight,StockReturn,BondReturn,GoldReturn,IncludeInRegression)
    assert inrange(ECashWeight,0,1) & inrange(MCashWeight,0,1)
    assert regexm(Period,"^[0-9][0-9][0-9][0-9]-[0-9][0-9]$")
    generate long __month = monthly(Period,"YM")
    assert !missing(__month)
    assert string(year(dofm(__month)),"%04.0f") + "-" + string(month(dofm(__month)),"%02.0f") == Period
    isid __month
    assert __month > __month[_n-1] if _n > 1
    assert __month == __month[_n-1] + 1 if _n > 1
    assert IncludeInRegression == 0 in 1
    assert IncludeInRegression == 1 if _n > 1
    assert abs(Difference-(MReturn-EReturn)) <= 1e-12
    keep if IncludeInRegression == 1
    local n = _N
    if `n' >= 36 {
        quietly regress EReturn StockReturn BondReturn GoldReturn
        local rank = e(rank)
        tsset __month, monthly
    }
}
tempfile coefficientdata diagnosticdata
postfile coefficient str12 Model double(Lag Primary) str12 Term double(N Estimate SE Lower95 Upper95 PValue) str24 Status using `coefficientdata', replace
postfile diagnostic str12 Model double(Lag Primary N K R2 AdjustedR2 ResidualSD) str24 Status using `diagnosticdata', replace
foreach model in E M Difference {
    local outcome "`model'Return"
    if "`model'" == "Difference" local outcome Difference
    local status ok
    if `expected' == 0 local status missing_proxies
    else if `n' < 36 local status insufficient_history
    else if `rank' < 4 local status rank_deficient
    else {
        quietly summarize `outcome', meanonly
        if r(max)-r(min) <= 1e-12 local status constant_outcome
    }
    scalar __r2 = .
    scalar __adjusted = .
    scalar __residualsd = .
    if "`status'" == "ok" {
        quietly regress `outcome' StockReturn BondReturn GoldReturn
        scalar __r2 = e(r2)
        scalar __adjusted = e(r2_a)
        scalar __residualsd = e(rmse)
    }
    foreach lag in 3 6 12 {
        local primary = `lag' == 6
        if "`status'" == "ok" quietly newey `outcome' StockReturn BondReturn GoldReturn, lag(`lag')
        foreach variable in _cons StockReturn BondReturn GoldReturn {
            local term "`variable'"
            if "`variable'" == "_cons" local term Intercept
            scalar __estimate = .
            scalar __se = .
            scalar __lower = .
            scalar __upper = .
            scalar __pvalue = .
            if "`status'" == "ok" {
                scalar __estimate = _b[`variable']
                scalar __se = _se[`variable']
                scalar __critical = invttail(`n'-4,.025)
                scalar __lower = __estimate-__critical*__se
                scalar __upper = __estimate+__critical*__se
                if __se > 0 scalar __pvalue = 2*ttail(`n'-4,abs(__estimate/__se))
            }
            post coefficient ("`model'") (`lag') (`primary') ("`term'") (`n') (__estimate) (__se) (__lower) (__upper) (__pvalue) ("`status'")
        }
        post diagnostic ("`model'") (`lag') (`primary') (`n') (4) (__r2) (__adjusted) (__residualsd) ("`status'")
    }
}
postclose coefficient
postclose diagnostic
use `coefficientdata', clear
format Lag Primary N Estimate SE Lower95 Upper95 PValue %21.17g
export delimited using `"`outputdir'/stata_factor_coefficients.csv"', replace datafmt
use `diagnosticdata', clear
format Lag Primary N K R2 AdjustedR2 ResidualSD %21.17g
export delimited using `"`outputdir'/stata_factor_diagnostics.csv"', replace datafmt
clear
set obs 1
generate str12 StataVersion = "`c(stata_version)'"
generate str24 OS = "`c(os)'"
export delimited using `"`outputdir'/stata_factor_runtime.csv"', replace
clear
set obs 1
generate str2 Status = "ok"
export delimited using `"`outputdir'/factor_completion.csv"', replace
