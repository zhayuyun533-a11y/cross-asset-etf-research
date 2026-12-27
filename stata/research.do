*! Optional native Stata audit and paired-return research, version 0.4.0
* Inputs contain derived portfolio paths only: this file never fetches ETF prices.
version 19.0
clear all
set more off
set varabbrev off
args inputdir outputdir initialcapital
if `"`inputdir'"' == "" | `"`outputdir'"' == "" {
    display as error "Supply input directory, output directory, and initial capital."
    exit 198
}
local capital = real(`"`initialcapital'"')
if missing(`capital') | `capital' <= 0 {
    display as error "Initial capital must be a positive finite number."
    exit 198
}

tempfile expectedmonthly dailydata auditdata recoverydata inferencedata subperioddata

* Recompute path statistics independently of the supplied summary/recovery files.
import delimited using `"`inputdir'/portfolio_daily.csv"', varnames(1) case(preserve) asdouble clear
confirm variable Strategy Date NAV DailyReturn Cost
confirm string variable Strategy Date
confirm numeric variable NAV DailyReturn Cost
assert inlist(Strategy, "E", "M")
assert !missing(NAV, DailyReturn, Cost) & NAV > 0 & Cost >= 0
assert regexm(Date, "^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]$")
generate double __date = date(Date, "YMD")
assert !missing(__date) & string(__date, "%tdCCYY-NN-DD") == Date
isid Strategy __date
bysort __date: assert _N == 2
sort Strategy __date
by Strategy: assert _N >= 3
by Strategy: generate double __expectedreturn = NAV / cond(_n == 1, `capital', NAV[_n-1]) - 1
assert abs(DailyReturn - __expectedreturn) <= 1e-10 * max(1, abs(__expectedreturn))
by Strategy: generate double __high = max(`capital', NAV) if _n == 1
by Strategy: replace __high = max(__high[_n-1], NAV) if _n > 1
generate double __drawdown = NAV / __high - 1
by Strategy: generate long __index = _n
save `dailydata'

postfile audit str1 Strategy double(N InitialCapital TotalReturn CAGR Volatility MaxDrawdown FinalValue TotalCost) using `auditdata', replace
postfile recovery str1 Strategy str10(Peak Trough Recovery) double MaxDrawdown str12 RecoveryStatus double(TroughToRecoveryDays PeakToRecoveryDays OngoingDays PeakIsInitialCapital) using `recoverydata', replace
foreach strategy in E M {
    preserve
    keep if Strategy == "`strategy'"
    sort __date
    local n = _N
    scalar __growth = NAV[_N] / `capital'
    scalar __years = (__date[_N] - __date[1]) / 365.25
    assert __years > 0
    quietly summarize DailyReturn if __index > 1
    scalar __vol = r(sd) * sqrt(252)
    quietly summarize __drawdown, meanonly
    scalar __depth = r(min)
    quietly summarize Cost, meanonly
    scalar __cost = r(sum)
    post audit ("`strategy'") (`n') (`capital') (__growth - 1) (__growth ^ (1 / __years) - 1) (__vol) (__depth) (NAV[_N]) (__cost)
    if __depth == 0 {
        post recovery ("`strategy'") ("") ("") ("") (0) ("no_drawdown") (.) (.) (0) (0)
    }
    else {
        quietly summarize __index if __drawdown == __depth, meanonly
        local trough = r(min)
        quietly summarize NAV if __index <= `trough', meanonly
        * Keep the exact double for equality tests. Macro text can round the peak.
        scalar __peakvalue = max(`capital', r(max))
        local initialpeak = r(max) < `capital'
        local peak = 1
        if !`initialpeak' {
            quietly summarize __index if __index <= `trough' & NAV == __peakvalue, meanonly
            local peak = r(max)
        }
        local peakdate = string(__date[`peak'], "%tdCCYY-NN-DD")
        local troughdate = string(__date[`trough'], "%tdCCYY-NN-DD")
        quietly summarize __index if __index >= `trough' & NAV >= __peakvalue, meanonly
        if r(N) > 0 {
            local recovered = r(min)
            local recoverydate = string(__date[`recovered'], "%tdCCYY-NN-DD")
            post recovery ("`strategy'") ("`peakdate'") ("`troughdate'") ("`recoverydate'") (__depth) ("recovered") (__date[`recovered']-__date[`trough']) (__date[`recovered']-__date[`peak']) (0) (`initialpeak')
        }
        else {
            post recovery ("`strategy'") ("`peakdate'") ("`troughdate'") ("") (__depth) ("unrecovered") (.) (.) (__date[_N]-__date[`peak']) (`initialpeak')
        }
    }
    restore
}
postclose audit
postclose recovery

* Establish independently what each calendar-month row must contain.
use `dailydata', clear
generate long __month = mofd(__date)
bysort Strategy __month (__date): generate str10 __StartDate = Date[1]
by Strategy __month: generate str10 __EndDate = Date[_N]
by Strategy __month: keep if _n == _N
sort Strategy __month
by Strategy: generate double __StartValue = cond(_n == 1, `capital', NAV[_n-1])
generate double __EndValue = NAV
generate double __Return = NAV / __StartValue - 1
generate str7 Period = string(year(dofm(__month)), "%04.0f") + "-" + string(month(dofm(__month)), "%02.0f")
keep Strategy Period __StartDate __EndDate __StartValue __EndValue __Return
save `expectedmonthly'

* Pair by literal calendar month; never silently intersect, fill, or drop rows.
import delimited using `"`inputdir'/monthly_returns.csv"', varnames(1) case(preserve) asdouble clear
confirm variable Strategy Period StartDate EndDate StartValue EndValue Return
confirm string variable Strategy Period StartDate EndDate
confirm numeric variable StartValue EndValue Return
assert inlist(Strategy, "E", "M")
assert !missing(StartValue, EndValue, Return) & StartValue > 0 & EndValue > 0
assert regexm(Period, "^[0-9][0-9][0-9][0-9]-[0-9][0-9]$")
generate long __month = monthly(Period, "YM")
assert !missing(__month)
assert string(year(dofm(__month)), "%04.0f") + "-" + string(month(dofm(__month)), "%02.0f") == Period
isid Strategy Period
bysort __month: assert _N == 2
sort Strategy __month
by Strategy: assert __month == __month[_n-1] + 1 if _n > 1
merge 1:1 Strategy Period using `expectedmonthly'
assert _merge == 3
assert StartDate == __StartDate & EndDate == __EndDate
assert abs(StartValue - __StartValue) <= 1e-10 * max(1, abs(__StartValue))
assert abs(EndValue - __EndValue) <= 1e-10 * max(1, abs(__EndValue))
assert abs(Return - __Return) <= 1e-10 * max(1, abs(__Return))
keep Strategy Period __month Return
reshape wide Return, i(Period __month) j(Strategy) string
rename ReturnE EReturn
rename ReturnM MReturn
generate double Difference = MReturn - EReturn
sort __month
order Period EReturn MReturn Difference
preserve
keep Period EReturn MReturn Difference
format EReturn MReturn Difference %21.17g
export delimited using `"`outputdir'/stata_monthly_pairs.csv"', replace datafmt
restore

* Fixed-lag HAC of the paired monthly mean. No overlapping-window tests.
tsset __month, monthly
quietly summarize Difference
local pairedn = r(N)
scalar __mean = r(mean)
scalar __sd = r(sd)
* A range of at most 1e-12 in decimal monthly returns is numerical constancy.
* This also covers cancellation noise in a nominally constant nonzero gap.
scalar __constant = r(max) - r(min) <= 1e-12
postfile inference double(Lag Primary N MeanDifference SE Lower95 Upper95 PValue) str24 Status using `inferencedata', replace
foreach lag in 3 6 12 {
    local primary = `lag' == 6
    if `pairedn' < 24 {
        post inference (`lag') (`primary') (`pairedn') (__mean) (.) (.) (.) (.) ("insufficient_history")
    }
    else if __constant {
        post inference (`lag') (`primary') (`pairedn') (__mean) (0) (__mean) (__mean) (.) ("constant_difference")
    }
    else {
        quietly newey Difference, lag(`lag')
        scalar __se = _se[_cons]
        scalar __critical = invttail(`pairedn'-1, 0.025)
        scalar __p = 2 * ttail(`pairedn'-1, abs(_b[_cons]/__se))
        post inference (`lag') (`primary') (`pairedn') (_b[_cons]) (__se) (_b[_cons]-__critical*__se) (_b[_cons]+__critical*__se) (__p) ("ok")
    }
}
postclose inference

* Historical divisions are descriptive and have already been examined.
postfile subperiod str28 PeriodGroup str7(StartMonth EndMonth) double(N MeanDifference SDDifference EMean MMean) using `subperioddata', replace
foreach group in FullSample Development2008-2015 Validation2016-2020 ExaminedHoldout2021-2025 {
    preserve
    if "`group'" == "Development2008-2015" keep if inrange(__month, ym(2008,1), ym(2015,12))
    if "`group'" == "Validation2016-2020" keep if inrange(__month, ym(2016,1), ym(2020,12))
    if "`group'" == "ExaminedHoldout2021-2025" keep if inrange(__month, ym(2021,1), ym(2025,12))
    if _N > 0 {
        sort __month
        local start = Period[1]
        local end = Period[_N]
        quietly summarize EReturn
        scalar __emean = r(mean)
        quietly summarize MReturn
        scalar __mmean = r(mean)
        quietly summarize Difference
        post subperiod ("`group'") ("`start'") ("`end'") (r(N)) (r(mean)) (r(sd)) (__emean) (__mmean)
    }
    restore
}
postclose subperiod

use `auditdata', clear
format N InitialCapital TotalReturn CAGR Volatility MaxDrawdown FinalValue TotalCost %21.17g
export delimited using `"`outputdir'/stata_audit.csv"', replace datafmt
use `recoverydata', clear
format MaxDrawdown TroughToRecoveryDays PeakToRecoveryDays OngoingDays PeakIsInitialCapital %21.17g
export delimited using `"`outputdir'/stata_recovery.csv"', replace datafmt
use `inferencedata', clear
format Lag Primary N MeanDifference SE Lower95 Upper95 PValue %21.17g
export delimited using `"`outputdir'/stata_inference.csv"', replace datafmt
use `subperioddata', clear
format N MeanDifference SDDifference EMean MMean %21.17g
export delimited using `"`outputdir'/stata_subperiods.csv"', replace datafmt
clear
set obs 1
generate str12 StataVersion = "`c(stata_version)'"
generate str24 OS = "`c(os)'"
export delimited using `"`outputdir'/stata_runtime.csv"', replace

* Write last: an operating-system exit code alone does not prove do-file success.
clear
set obs 1
generate str2 Status = "ok"
export delimited using `"`outputdir'/completion.csv"', replace
