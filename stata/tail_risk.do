version 19.0
clear all
set more off
set type double
args inputdir outputdir capital
if "`capital'" == "" local capital 600
import delimited using "`inputdir'/nav.csv", clear varnames(1) case(preserve) asdouble
confirm string variable Strategy
assert inlist(Strategy,"E","F","C","M")
assert NAV > 0 & !missing(NAV)
gen double day = daily(Date,"YMD")
assert !missing(day)
isid Strategy day
sort Strategy day
by Strategy: gen double Return = NAV/NAV[_n-1]-1 if _n>1
by Strategy: gen double peak = max(`capital',NAV) if _n==1
by Strategy: replace peak = max(peak[_n-1],NAV) if _n>1
gen double dd = NAV/peak-1
tempfile nav returns groups stats same perf
save `nav'
postfile pf str1 Strategy double EndUSD double CAGR double MDD double Volatility using `perf'
foreach s in E F C M {
    preserve
    keep if Strategy=="`s'"
    sort day
    scalar ending = NAV[_N]
    scalar growth = (ending/`capital')^(365.25/(day[_N]-day[1]))-1
    quietly summarize dd, meanonly
    scalar draw = r(min)
    quietly summarize Return
    scalar vol = r(sd)*sqrt(252)
    post pf ("`s'") (ending) (growth) (draw) (vol)
    restore
}
postclose pf
drop if missing(Return)
gen double Loss = -Return
keep Strategy Date day NAV Return Loss
save `returns'
format NAV Return Loss %24.17g
export delimited using "`outputdir'/stata_daily.csv", replace
import delimited using "`inputdir'/groups.csv", clear varnames(1) case(preserve) asdouble
isid Date Window
save `groups'
use `returns', clear
joinby Date using `groups'
save `stats'
local windows "full_sample development validation holdout"
levelsof Window if !inlist(Window,"full_sample","development","validation","holdout"), local(regimewindows)
local windows "`windows' `regimewindows'"
postfile ts str1 Strategy str40 Window int Level long N double TailWeight double VaR double ES str16 Status using "`outputdir'/tail.dta", replace
foreach window of local windows {
    foreach s in E F C M {
        foreach p in 95 99 {
            use `stats', clear
            keep if Strategy=="`s'" & Window=="`window'"
            quietly count
            local n = r(N)
            scalar mass = `n'*(100-`p')/100
            local status "ok"
            if mass < 20 local status "limited_lt20"
            scalar v = .
            scalar es = .
            if mass < 5 local status "suppressed_lt5"
            if mass >= 5 {
                sort Loss
                scalar v = Loss[ceil(`p'*`n'/100)]
                gsort -Loss
                gen double weight = max(0,min(1,mass-_n+1))
                gen double weighted = weight*Loss
                quietly summarize weighted, meanonly
                scalar es = r(sum)/mass
            }
            post ts ("`s'") ("`window'") (`p') (`n') (mass) (v) (es) ("`status'")
        }
    }
}
postclose ts
postfile ss str1 AnchorStrategy int Level str1 Strategy double TailWeight double SelectedDays double MeanReturn double MeanLoss double OutperformWeight double TieWeight double UnderperformWeight str16 Status using `same'
foreach a in E F C M {
    foreach p in 95 99 {
        use `returns', clear
        keep if Strategy=="`a'"
        quietly count
        scalar mass = r(N)*(100-`p')/100
        local status "ok"
        if mass < 20 local status "limited_lt20"
        if mass < 5 local status "suppressed_lt5"
        gsort -Loss
        scalar boundary = Loss[ceil(mass)]
        quietly count if Loss>boundary
        scalar above = r(N)
        quietly count if Loss==boundary
        scalar ties = r(N)
        gen double Weight = cond(Loss>boundary,1,cond(Loss==boundary,(mass-above)/ties,0))
        keep if Weight>0
        rename Return AnchorReturn
        keep Date Weight AnchorReturn
        quietly count
        scalar selected = r(N)
        tempfile weights
        save `weights'
        use `returns', clear
        merge m:1 Date using `weights', keep(match) nogen
        foreach s in E F C M {
            preserve
            keep if Strategy=="`s'"
            gen double product = Weight*Return
            quietly summarize product, meanonly
            scalar mr = r(sum)/mass
            gen double win = Weight*(Return-AnchorReturn>1e-12)
            gen double tie = Weight*(abs(Return-AnchorReturn)<=1e-12)
            gen double lose = Weight*(Return-AnchorReturn< -1e-12)
            quietly summarize win, meanonly
            scalar wins = r(sum)
            quietly summarize tie, meanonly
            scalar eqs = r(sum)
            quietly summarize lose, meanonly
            scalar losses = r(sum)
            if mass < 5 scalar mr = .
            post ss ("`a'") (`p') ("`s'") (mass) (selected) (mr) (-mr) (wins) (eqs) (losses) ("`status'")
            restore
        }
    }
}
postclose ss
use "`outputdir'/tail.dta", clear
format TailWeight VaR ES %24.17g
export delimited using "`outputdir'/stata_tail.csv", replace
use `same', clear
format TailWeight SelectedDays MeanReturn MeanLoss OutperformWeight TieWeight UnderperformWeight %24.17g
export delimited using "`outputdir'/stata_same_day.csv", replace
use `perf', clear
format EndUSD CAGR MDD Volatility %24.17g
export delimited using "`outputdir'/stata_performance.csv", replace
clear
set obs 1
gen str12 Status = "completed"
gen str8 StataVersion = string(c(stata_version))
export delimited using "`outputdir'/completion.csv", replace
