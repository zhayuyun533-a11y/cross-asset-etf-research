*! Summarise a verified --decompose or --exposure batch. No external packages.
* Run: do "stata/report.do" "verified" "report" 10
* Use a new report directory. Without a destination, just list and plot.
version 19.0
args batch out main
if "`main'"=="" local main 10
confirm number `main'
confirm file "`batch'/stata_batch.json"
preserve
set more off
tempfile estimates performance
local fees : dir "`batch'" dirs "fee_*bp"
local count 0
foreach name of local fees {
    local dir "`batch'/`name'"
    confirm file "`dir'/stata_manifest.json"
    import delimited using "`dir'/stata_decomposition.csv", varnames(1) case(preserve) asdouble clear
    assert abs(FeeBP-real(substr("`name'",5,strlen("`name'")-6)))<1e-10
    assert Primary==(Lag==6) & inlist(Lag,3,6,12)
    assert inlist(Pair,"ME","CE","MC") & inlist(Measure,"Net","LossSaved","GainForgone")
    assert !missing(MeanPP) & (Status!="ok" | (!missing(SEPP,LowerPP,UpperPP,PValue) & LowerPP<=MeanPP & UpperPP>=MeanPP))
    if `count'>0 append using `estimates'
    save `estimates', replace
    import delimited using "`dir'/_inputs/decomposition_performance.csv", varnames(1) case(preserve) asdouble clear
    assert inlist(Strategy,"E","M","C")
    if `count'>0 append using `performance'
    save `performance', replace
    local ++count
}
assert `count'>=4
use `performance', clear
isid FeeBP PeriodGroup Strategy
bysort FeeBP PeriodGroup: assert _N==3
foreach x in TotalReturn CAGR Volatility MaxDrawdown {
    generate double `x'Pct = 100*`x'
    drop `x'
}
order PeriodGroup FeeBP Strategy TotalReturnPct CAGRPct VolatilityPct MaxDrawdownPct TotalCost
format *Pct %10.4f
format TotalCost %10.4f
display as text "Historical performance. Returns and risk in percent. Costs in USD."
list Strategy CAGRPct VolatilityPct MaxDrawdownPct TotalCost if PeriodGroup=="full_sample" & FeeBP==`main', noobs
save `performance', replace

use `estimates', clear
isid PeriodGroup FeeBP Pair Measure Lag
bysort FeeBP PeriodGroup: assert _N==27
bysort FeeBP PeriodGroup Pair Measure (Lag): assert abs(MeanPP-MeanPP[1])<1e-9
quietly count if PeriodGroup=="full_sample" & FeeBP==`main' & Primary & Measure=="Net"
assert r(N)==3
generate byte ordering=cond(Pair=="ME",1,cond(Pair=="CE",2,3))
sort PeriodGroup FeeBP ordering Measure Lag
format MeanPP SEPP LowerPP UpperPP PValue %12.6f
display as text "Same-month differences. Percentage points per month. Primary lag = 6."
list Pair Measure N MeanPP LowerPP UpperPP Status if PeriodGroup=="full_sample" & FeeBP==`main' & Primary, sepby(Pair) noobs
display as text "Fee and lag sensitivity for M minus E."
list FeeBP Lag MeanPP SEPP LowerPP UpperPP PValue if PeriodGroup=="full_sample" & Pair=="ME" & Measure=="Net", sepby(FeeBP) noobs
if "`out'"!="" {
    mkdir "`out'"
    export delimited PeriodGroup StartMonth EndMonth FeeBP Lag Primary N Pair Measure MeanPP SEPP LowerPP UpperPP PValue Status using "`out'/sensitivity.csv"
    export delimited PeriodGroup StartMonth EndMonth FeeBP Lag N Pair Measure MeanPP SEPP LowerPP UpperPP PValue Status if FeeBP==`main' & Primary using "`out'/paired.csv"
}
keep if PeriodGroup=="full_sample" & FeeBP==`main' & Primary & Measure=="Net"
generate byte pos = 4-ordering
local n = N[1]
assert N==`n'
generate str65 label = strtrim(string(MeanPP,"%8.4f"))+"   ["+strtrim(string(LowerPP,"%8.4f"))+", "+strtrim(string(UpperPP,"%8.4f"))+"]"
replace label=strtrim(string(MeanPP,"%8.4f"))+"   ("+Status+")" if Status!="ok"
quietly summarize MeanPP, meanonly
local left = min(0,r(min))
local right = max(0,r(max))
quietly summarize LowerPP, meanonly
local left = min(`left',r(min))
quietly summarize UpperPP, meanonly
local right = max(`right',r(max))
local width = max(0.01,`right'-`left')
local x1 = `left'-0.08*`width'
local x2 = `right'+0.93*`width'
generate double textx=`right'+0.06*`width'
twoway ///
 (rcap LowerPP UpperPP pos if pos==3, horizontal lcolor("0 108 100") lwidth(thick) msize(medium)) ///
 (rcap LowerPP UpperPP pos if pos<3, horizontal lcolor("70 102 145") lwidth(medthick) msize(medium)) ///
 (scatter pos MeanPP if pos==3, mcolor("0 108 100") msymbol(D) msize(large)) ///
 (scatter pos MeanPP if pos<3, mcolor("70 102 145") msymbol(O) msize(medlarge)) ///
 (scatter pos textx, msymbol(none) mlabel(label) mlabposition(3) mlabcolor("22 47 69") mlabsize(medsmall)), ///
 ylabel(3 "M minus E" 2 "C minus E" 1 "M minus C", angle(horizontal) noticks nogrid labsize(medsmall)) ///
 xlabel(0 "0", labsize(small) nogrid) xscale(range(`x1' `x2') noline) yscale(range(.65 3.35) noline) ///
 xline(0, lcolor("44 73 94") lpattern(dash) lwidth(thin)) yline(2.5, lcolor("208 220 230") lwidth(vthin)) ///
 xtitle("") ytitle("") legend(off) ///
 title("Monthly return differences after trading costs", position(11) span size(medlarge) color("23 46 65")) ///
 subtitle("`n' months    |    `main' bp per side    |    Percentage points per month", position(11) span size(medsmall) color("55 81 103") margin(b=4)) ///
 note("E is equal weight. M is momentum. C matches M's target cash and equal-weights the ETFs." "Points show paired means. Lines show available 95% Newey-West intervals with six lags.", span size(small) color("55 81 103") margin(t=4)) ///
 graphregion(fcolor(white) lcolor(white) margin(l=5 r=5 t=4 b=4)) plotregion(fcolor(white) lcolor(white)) ///
 xsize(9.6) ysize(4.8) name(etf_paired, replace)
if "`out'"!="" {
    graph export "`out'/paired.png", name(etf_paired) width(1650)
    use `performance', clear
    export delimited using "`out'/performance.csv"
}
restore
