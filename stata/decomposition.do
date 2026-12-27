*! Cash-matched control, version 0.7.0. Run after research.do on the same frozen files.
version 19.0
clear all
set more off
set varabbrev off
args inputdir outputdir initialcapital feebp nassets archive
scalar __capital = real("`initialcapital'")
scalar __rate = real("`feebp'") / 10000
local k = real("`nassets'")
if missing(__capital, __rate, `k') | __capital <= 0 | __rate < 0 | __rate >= 1 | `k' < 1 exit 198
local groups full_sample
if "`archive'" == "1" local groups full_sample development validation holdout
tempfile targets dates control pairs stats audit

* Each execution matches target cash only. Holdings can drift after execution.
import delimited using `"`inputdir'/control_targets.csv"', varnames(1) case(preserve) stringcols(2) asdouble clear
isid ExecutionDate Ticker
assert !missing(MWeight,CWeight,MCash,CCash)
assert inrange(MCash,0,1) & inrange(CCash,0,1) & abs(CCash-MCash) < 1e-12
assert inrange(CWeight,0,1) & inrange(MWeight,0,1)
assert abs(CWeight - (1-CCash)/`k') < 1e-12
assert abs(MWeight) < 1e-12 | abs(MWeight-1/`k') < 1e-12
bysort ExecutionDate (Ticker): assert _N == `k' & MCash == MCash[1] & CCash == CCash[1]
by ExecutionDate: generate double __m = sum(MWeight)
by ExecutionDate: generate double __c = sum(CWeight)
by ExecutionDate: keep if _n == _N
assert abs(__m+MCash-1) < 1e-12 & abs(__c+CCash-1) < 1e-12
rename MCash __mcash
rename CCash __ccash
keep ExecutionDate __mcash __ccash
save `targets'

import delimited using `"`inputdir'/portfolio_daily.csv"', varnames(1) case(preserve) asdouble clear
keep if Strategy=="E"
keep Date
isid Date
save `dates'
import delimited using `"`inputdir'/control_daily.csv"', varnames(1) case(preserve) asdouble clear
merge 1:1 Date using `dates', assert(match) nogen
generate long __day = date(Date,"YMD")
isid __day, sort
assert !missing(NAV, Cost, DailyReturn) & NAV>0 & Cost>=0
generate double __start = cond(_n==1,__capital,NAV[_n-1])
assert abs(DailyReturn-(NAV/__start-1)) < 1e-10*max(1,abs(DailyReturn))
generate long __month = mofd(__day)
bysort __month (__day): assert Cost==0 if _n>1
generate long __anchor = cond(_n==1,__day,__day[_n-1])
generate long __row = _n
* For a later segment, use the previous close and include the first day's move.
postfile aud str16 PeriodGroup double(N TotalReturn CAGR Volatility MaxDrawdown TotalCost) using `audit', replace
foreach group of local groups {
    preserve
    if "`group'"=="development" keep if inrange(year(__day),2008,2015)
    if "`group'"=="validation" keep if inrange(year(__day),2016,2020)
    if "`group'"=="holdout" keep if inrange(year(__day),2021,2025)
    assert _N>=3
    scalar __growth = NAV[_N]/__start[1]
    scalar __annual = __growth^(365.25/(__day[_N]-__anchor[1]))-1
    quietly summarize DailyReturn if __row>1
    scalar __vol = r(sd)*sqrt(252)
    generate double __high = max(__start[1],NAV) in 1
    replace __high = max(__high[_n-1],NAV) if _n>1
    generate double __dd = NAV/__high-1
    quietly summarize __dd, meanonly
    scalar __depth = r(min)
    quietly summarize Cost, meanonly
    post aud ("`group'") (_N) (__growth-1) (__annual) (__vol) (__depth) (r(sum))
    restore
}
postclose aud
bysort __month (__day): generate str10 ExecutionDate = Date[1]
by __month: generate double __C = NAV[_N]/__start[1]-1
by __month: keep if _n==_N
generate str7 Period = string(year(__day),"%04.0f")+"-"+string(month(__day),"%02.0f")
rename Date __end
keep Period ExecutionDate __end __C
merge 1:1 ExecutionDate using `targets', assert(match) nogen
rename ExecutionDate __exec
save `control'

* Use the E/M returns already checked against daily NAV by research.do.
import delimited using `"`outputdir'/stata_monthly_pairs.csv"', varnames(1) case(preserve) asdouble clear
keep Period EReturn MReturn
save `pairs'
import delimited using `"`inputdir'/decomposition_monthly.csv"', varnames(1) case(preserve) asdouble clear
merge 1:1 Period using `control', assert(match) nogen
merge 1:1 Period using `pairs', assert(match) nogen
assert !missing(E,M,C,MCash,CCash)
assert ExecutionDate==__exec & EndDate==__end
assert abs(MCash-__mcash)<1e-12 & abs(CCash-__ccash)<1e-12
assert abs(E-EReturn)<1e-10 & abs(M-MReturn)<1e-10 & abs(C-__C)<1e-10
generate long t = monthly(Period,"YM")
isid t, sort
assert t==t[_n-1]+1 if _n>1
if "`archive'"=="1" {
    assert _N==216
    assert t==ym(2008,1)+_n-1
}
* All months count, including months in which a gain or a loss is zero.
* Returns are fractions. Gaps, losses saved and gains forgone use percentage points.
foreach pair in ME CE MC {
    local a = substr("`pair'",1,1)
    local b = substr("`pair'",2,1)
    generate double Net`pair' = 100*(`a'-`b')
    generate double LossSaved`pair' = 100*(max(-`b',0)-max(-`a',0))
    generate double GainForgone`pair' = 100*(max(`b',0)-max(`a',0))
    assert abs(Net`pair'-LossSaved`pair'+GainForgone`pair')<1e-10
}
foreach x in Net LossSaved GainForgone {
    assert abs(`x'ME-`x'CE-`x'MC)<1e-10
}
preserve
keep Period ExecutionDate EndDate E M C MCash CCash Net* LossSaved* GainForgone*
format E M C MCash CCash Net* LossSaved* GainForgone* %21.17g
export delimited using `"`outputdir'/stata_decomposition_monthly.csv"', replace datafmt
restore

postfile report str16 PeriodGroup str7(StartMonth EndMonth) double(FeeBP Lag Primary N) str2 Pair str14 Measure double(MeanPP SEPP LowerPP UpperPP PValue) str24 Status using `stats', replace
foreach group of local groups {
    preserve
    if "`group'"=="development" keep if inrange(t,ym(2008,1),ym(2015,12))
    if "`group'"=="validation" keep if inrange(t,ym(2016,1),ym(2020,12))
    if "`group'"=="holdout" keep if inrange(t,ym(2021,1),ym(2025,12))
    tsset t, monthly
    local n = _N
    local start = Period[1]
    local end = Period[_N]
    foreach pair in ME CE MC {
        foreach x in Net LossSaved GainForgone {
            quietly summarize `x'`pair', meanonly
            scalar __mean = r(mean)
            local constant = (r(max)-r(min)<=1e-10)
            foreach lag in 6 3 12 {
                local status ok
                scalar __se = .
                scalar __lo = .
                scalar __hi = .
                scalar __p = .
                if `n'<24 local status insufficient_history
                else if `constant' {
                    local status constant_difference
                    scalar __se = 0
                    scalar __lo = __mean
                    scalar __hi = __mean
                }
                else {
                    quietly newey `x'`pair', lag(`lag')
                    scalar __se = _se[_cons]
                    if missing(__se) | __se<=0 local status undefined_se
                    else {
                        scalar __crit = invttail(e(df_r),.025)
                        scalar __lo = __mean-__crit*__se
                        scalar __hi = __mean+__crit*__se
                        scalar __p = 2*ttail(e(df_r),abs(__mean/__se))
                    }
                }
                post report ("`group'") ("`start'") ("`end'") (`feebp') (`lag') (`lag'==6) (`n') ///
                    ("`pair'") ("`x'") (__mean) (__se) (__lo) (__hi) (__p) ("`status'")
            }
        }
    }
    restore
}
postclose report
use `stats', clear
format FeeBP MeanPP SEPP LowerPP UpperPP PValue %21.17g
export delimited using `"`outputdir'/stata_decomposition.csv"', replace datafmt
use `audit', clear
format TotalReturn CAGR Volatility MaxDrawdown TotalCost %21.17g
export delimited using `"`outputdir'/stata_control_audit.csv"', replace datafmt
clear
set obs 1
generate str2 Status = "ok"
export delimited using `"`outputdir'/decomposition_complete.csv"', replace
