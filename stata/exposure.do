*! Three-proxy OLS estimates and Newey-West inference from paired monthly returns.
* Full-sample results and the three archived periods use one continuous portfolio.
* All inputs and intercepts use fractions. Betas are sensitivities, not weights.
version 19.0
clear all
set more off
set varabbrev off
args inputdir outputdir feebp archive missingproxy
tempfile pairs coefs fits
import delimited using `"`outputdir'/stata_decomposition_monthly.csv"', varnames(1) case(preserve) asdouble clear
keep Period EndDate E M C
rename (E M C EndDate) (e_ref m_ref c_ref end_ref)
save `pairs'
import delimited using `"`inputdir'/market_panel.csv"', varnames(1) case(preserve) asdouble clear
generate long t = monthly(Period,"YM")
isid t
assert t==t[_n-1]+1 if _n>1
merge 1:1 Period using `pairs', assert(match) nogen
sort t
assert end_ref==EndDate & !missing(E,M,C)
assert abs(E-e_ref)<1e-10 & abs(M-m_ref)<1e-10 & abs(C-c_ref)<1e-10
assert IncludeInRegression==(_n>1 & `missingproxy'==0)
local regressors StockReturn BondReturn GoldReturn
foreach x of local regressors {
    assert missing(`x') in 1
    if !`missingproxy' assert !missing(`x') if _n>1
}
if `archive' {
    assert _N==216
    assert t==ym(2008,1)+_n-1
}
generate double ME = M-E
generate double CE = C-E
generate double MC = M-C
local groups full_sample
if `archive' local groups full_sample development validation holdout
postfile coef str16 PeriodGroup double FeeBP str2 Model str12 Term double(Lag Primary N Estimate SE Lower95 Upper95 PValue) str24 Status using `coefs', replace
postfile fit str16 PeriodGroup double FeeBP str2 Model str7(StartMonth EndMonth) double(N K R2 AdjustedR2 ResidualSD MeanReturn Intercept StockPart BondPart GoldPart) str24 Status using `fits', replace

foreach group of local groups {
    preserve
    keep if IncludeInRegression==1
    if "`group'"=="development" keep if inrange(t,ym(2008,1),ym(2015,12))
    if "`group'"=="validation" keep if inrange(t,ym(2016,1),ym(2020,12))
    if "`group'"=="holdout" keep if inrange(t,ym(2021,1),ym(2025,12))
    local n = _N
    local start ""
    local end ""
    local shared ok
    if `n'>0 {
        sort t
        local start = Period[1]
        local end = Period[_N]
    }
    if `missingproxy' local shared missing_proxies
    else if `n'<36 local shared insufficient_history
    else {
        tsset t, monthly
        * Rank depends on the design matrix. Check it once for this window.
        quietly regress E `regressors'
        if e(df_m)<3 local shared rank_deficient
        foreach x of local regressors {
            quietly summarize `x', meanonly
            scalar avg_`x' = r(mean)
        }
    }
    foreach y in E M C ME CE MC {
        local status `shared'
        foreach value in r2 adj rmse avg const stock bond gold {
            scalar __`value' = .
        }
        if `n'>0 {
            quietly summarize `y', meanonly
            scalar __avg = r(mean)
            if "`status'"=="ok" & r(max)-r(min)<=1e-12 local status constant_outcome
        }
        if "`status'"=="ok" {
            quietly regress `y' `regressors'
            assert e(N)==`n' & e(df_m)==3
            scalar __r2 = e(r2)
            scalar __adj = e(r2_a)
            * Measure tiny residuals directly to avoid cancellation in a perfect fit.
            quietly predict double errorsq, residuals
            quietly replace errorsq = errorsq^2
            quietly summarize errorsq, meanonly
            scalar __rmse = sqrt(r(sum)/(`n'-4))
            drop errorsq
            scalar __const = _b[_cons]
            scalar __stock = _b[StockReturn]*avg_StockReturn
            scalar __bond = _b[BondReturn]*avg_BondReturn
            scalar __gold = _b[GoldReturn]*avg_GoldReturn
            assert abs(__avg-__const-__stock-__bond-__gold)<1e-10
            if __rmse<=1e-12 local status perfect_fit
        }
        post fit ("`group'") (`feebp') ("`y'") ("`start'") ("`end'") (`n') (4) ///
            (__r2) (__adj) (__rmse) (__avg) (__const) (__stock) (__bond) (__gold) ("`status'")
        foreach lag in 6 3 12 {
            if "`status'"=="ok" {
                quietly newey `y' `regressors', lag(`lag')
                assert e(N)==`n'
                scalar __critical = invttail(e(df_r),0.025)
            }
            foreach x in _cons `regressors' {
                local term `x'
                if "`x'"=="_cons" local term Intercept
                foreach value in estimate se lo hi p {
                    scalar __`value' = .
                }
                if inlist("`status'","ok","perfect_fit") scalar __estimate = _b[`x']
                if "`status'"=="ok" {
                    scalar __se = _se[`x']
                    assert __se>0 & __se<.
                    scalar __lo = __estimate - __critical*__se
                    scalar __hi = __estimate + __critical*__se
                    scalar __p = 2*ttail(e(df_r),abs(__estimate/__se))
                }
                post coef ("`group'") (`feebp') ("`y'") ("`term'") (`lag') (`lag'==6) (`n') ///
                    (__estimate) (__se) (__lo) (__hi) (__p) ("`status'")
            }
        }
    }
    restore
}
postclose coef
postclose fit
use `coefs', clear
format FeeBP Estimate SE Lower95 Upper95 PValue %21.17g
export delimited using `"`outputdir'/stata_exposure_coefficients.csv"', replace datafmt
use `fits', clear
format FeeBP R2 AdjustedR2 ResidualSD MeanReturn Intercept StockPart BondPart GoldPart %21.17g
export delimited using `"`outputdir'/stata_exposure_diagnostics.csv"', replace datafmt
clear
set obs 1
generate str2 Status = "ok"
export delimited using `"`outputdir'/exposure_complete.csv"', replace
