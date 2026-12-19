* ETF phase 8 | paired attribution in percentage points, original calendar.
version 19
args src dest
if "`src'"=="" local src "results"
if "`dest'"=="" local dest "stata"
mkdir "`dest'"
preserve
quietly {
    local datafile "`src'/monthly.csv"
    if substr("`src'",-4,4)==".csv" local datafile "`src'"
    import delimited using "`datafile'", clear varnames(1) asdouble case(preserve)
    gen int t=monthly(Period,"YM")
    format t %tm
    isid Capital Cost Method t
    bysort Capital Cost Method (t): assert _N==216 & t==tm(2008m1)+_n-1
    assert abs(MF-MC-CF)<1e-9
    assert abs(MF-PricePP-DivPP-Fees)<1e-9
    assert abs(MF-DBC-EFA-GLD-IEF-SPY-VNQ-Fees)<1e-9
    foreach z in Weak High RealisedLoss {
        assert inlist(`z',0,1)
        bysort t: assert `z'==`z'[1]
    }
    egen cell=group(Capital Cost Method)
    summarize cell,meanonly
    local count=r(max)
    tempfile all post
    tempname h
    save "`all'"
    postfile `h' long Capital str8 Cost str8 Method str22 Metric str9 Family int Lag double(Estimate SE Lower Upper P) int N using "`post'"
    forvalues j=1/`count' {
        use "`all'" if cell==`j', clear
        tsset t, monthly
        foreach lag in 3 6 12 {
            foreach v in MF MC CF NetME PricePP DivPP Fees DBC EFA GLD IEF SPY VNQ {
                local family "Across"
                if inlist("`v'","DBC","EFA","GLD","IEF","SPY","VNQ") local family "Asset"
                newey `v', lag(`lag')
                assert e(N)==216
                lincom _cons,level(95)
                post `h' (Capital[1]) (Cost[1]) (Method[1]) ("`v'") ("`family'") (`lag') (r(estimate)) (r(se)) (r(lb)) (r(ub)) (r(p)) (216)
            }
            foreach z in Weak High RealisedLoss {
                newey MF `z', lag(`lag')
                assert e(N)==216 & e(rank)==2
                foreach a in Zero One Gap {
                    local expr _cons
                    if "`a'"=="One" local expr _cons + `z'
                    if "`a'"=="Gap" local expr `z'
                    lincom `expr', level(95)
                    post `h' (Capital[1]) (Cost[1]) (Method[1]) ("`z'`a'") ("Across") (`lag') (r(estimate)) (r(se)) (r(lb)) (r(ub)) (r(p)) (216)
                }
            }
        }
    }
    postclose `h'
    use "`post'", clear
    isid Capital Cost Method Metric Lag
    assert _N==`count'*66 & !missing(Estimate,SE,Lower,Upper,P)
    gen str55 pool=cond(Family=="Asset","A"+string(Capital)+"_"+Cost+"_"+Method,"B"+Metric)
    bysort pool Lag (P Capital Cost Method Metric): gen int FamilyN=_N
    by pool Lag: gen double Holm=min(1,(_N-_n+1)*P)
    by pool Lag: replace Holm=max(Holm,Holm[_n-1]) if _n>1
    drop pool
    sort Capital Cost Method Metric Lag
    format Estimate SE Lower Upper P Holm %24.17g
    export delimited using "`dest'/tests.csv", datafmt
    keep if Capital==600 & Cost=="Base" & Method=="Whole" & Lag==6 & Metric=="WeakGap"
    assert _N==1
    export delimited using "`dest'/main.csv", datafmt
}
list, noobs clean
restore
display "Phase 8 complete"

