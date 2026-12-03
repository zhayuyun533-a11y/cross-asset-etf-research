if (file.exists("r/market_models.R")) source("r/market_models.R")
stopifnot("Missing market_models_r: three-proxy OLS and fixed-lag HAC not implemented"=exists("market_models_r",mode="function"))
near <- function(a,b,tolerance=1e-10) stopifnot(isTRUE(all.equal(as.numeric(a),as.numeric(b),tolerance=tolerance,check.attributes=FALSE)))
fails <- function(expr,pattern) {
  message <- tryCatch({force(expr);""},error=function(e) conditionMessage(e))
  stopifnot(nzchar(message),grepl(pattern,message,ignore.case=TRUE))
}
i <- seq_len(61L)
panel <- data.frame(Period=format(seq(as.Date("2019-01-01"),by="month",length.out=61),"%Y-%m"),
  EReturn=.002+.6*(.02*sin(i*.7))+.3*(.01*cos(i*.21))+.1*(.03*sin(i*.39))+.002*cos(i*.83),
  MReturn=.001+.3*(.02*sin(i*.7))+.1*(.01*cos(i*.21))+.2*(.03*sin(i*.39))+.003*sin(i*.92),
  ECashWeight=0,MCashWeight=.3,StockReturn=.02*sin(i*.7),BondReturn=.01*cos(i*.21),GoldReturn=.03*sin(i*.39),
  IncludeInRegression=c(0L,rep(1L,60)))
panel$Difference <- panel$MReturn-panel$EReturn
out <- market_models_r(panel)
stopifnot(nrow(out$factor_coefficients)==36,nrow(out$factor_diagnostics)==9,
  all(out$factor_coefficients$Status=="ok"),all(out$factor_coefficients$N==60),
  sum(out$factor_coefficients$Primary)==12)
y <- panel$EReturn[-1]
X <- cbind(1,as.matrix(panel[-1,c("StockReturn","BondReturn","GoldReturn")]))
# Independent least-squares solve plus explicit Bartlett double loop.
b <- solve(crossprod(X),crossprod(X,y))
u <- as.numeric(y-X%*%b)
lag <- 6L
meat <- matrix(0,4,4)
for(t in seq_len(nrow(X))) meat <- meat+u[t]^2*tcrossprod(X[t,])
for(k in seq_len(lag)) for(t in (k+1L):nrow(X)) {
  term <- u[t]*u[t-k]*tcrossprod(X[t,],X[t-k,])
  meat <- meat+(1-k/(lag+1))*(term+t(term))
}
bread <- solve(crossprod(X))
V <- bread%*%meat%*%bread*60/(60-4)
row <- out$factor_coefficients[out$factor_coefficients$Model=="E" & out$factor_coefficients$Lag==6,]
row <- row[match(c("Intercept","StockReturn","BondReturn","GoldReturn"),row$Term),]
near(row$Estimate,b)
near(row$SE,sqrt(diag(V)))
near(row$Lower95,b-qt(.975,56)*sqrt(diag(V)))
near(row$Upper95,b+qt(.975,56)*sqrt(diag(V)))
# Initial build month is excluded, and cannot alter a regression result.
changed <- panel
changed$EReturn[1] <- .8
changed$Difference <- changed$MReturn-changed$EReturn
near(market_models_r(changed)$factor_coefficients$Estimate,out$factor_coefficients$Estimate)
# Statuses preserve missing/insufficient/constant/rank-deficient evidence.
stopifnot(all(market_models_r(panel[1:20,])$factor_coefficients$Status=="insufficient_history"))
empty <- panel[FALSE,]
stopifnot(all(market_models_r(empty)$factor_coefficients$Status=="missing_proxies"))
constant <- panel
constant$EReturn <- .01
constant$Difference <- constant$MReturn-constant$EReturn
stopifnot(all(market_models_r(constant)$factor_coefficients$Status[market_models_r(constant)$factor_coefficients$Model=="E"]=="constant_outcome"))
singular <- panel
singular$GoldReturn <- singular$StockReturn
stopifnot(all(market_models_r(singular)$factor_coefficients$Status=="rank_deficient"))
# Full-rank proxies can make X'X numerically singular. Their model must remain
# reportable (or carry an explicit status), rather than abort the whole appendix.
nearly_singular <- panel
nearly_singular$GoldReturn <- nearly_singular$StockReturn+1e-9*cos(i*.39)
near_X <- cbind(1,as.matrix(nearly_singular[-1,c("StockReturn","BondReturn","GoldReturn")]))
stopifnot(qr(near_X,tol=1e-10)$rank==4L)
near_models <- market_models_r(nearly_singular)
stopifnot(nrow(near_models$factor_coefficients)==36,
  all(near_models$factor_coefficients$Status %in% c("ok","non_estimable")))
for(model in c("E","M","Difference")) {
  rows <- near_models$factor_coefficients[near_models$factor_coefficients$Model==model,]
  if(all(rows$Status=="ok")) {
    stopifnot(all(is.finite(as.matrix(rows[c("Estimate","SE","Lower95","Upper95","PValue")]))))
    fit_rows <- rows[rows$Lag==6L,]
    near_y <- if(model=="Difference") nearly_singular$Difference[-1] else nearly_singular[[paste0(model,"Return")]][-1]
    # An independent SVD gives fitted values without squaring the condition number.
    decomposition <- svd(near_X)
    reference <- decomposition$u%*%crossprod(decomposition$u,near_y)
    near(near_X%*%fit_rows$Estimate,reference,tolerance=1e-7)
  } else stopifnot(all(is.na(rows$Estimate)),all(is.na(rows$SE)))
}
fails(market_models_r(panel[-10,]),"consecutive|contiguous")
fails(market_models_r(rbind(panel,panel[1,])),"duplicate|sorted")
bad <- panel; bad$BondReturn[5] <- NA
fails(market_models_r(bad),"finite|missing")
bad <- panel; bad$Difference[5] <- .1
fails(market_models_r(bad),"Difference|paired")
cat("Market OLS/HAC tests passed.\n")
stopifnot("Missing economic_regimes_r: aligned descriptive economic groups are not implemented"=exists("economic_regimes_r",mode="function"))
p <- data.frame(Period=c("2020-01","2020-02","2020-03"),EReturn=c(.9,-.1,.2),MReturn=c(.8,-.05,.1),
  Difference=c(-.1,.05,-.1),ECashWeight=0,MCashWeight=c(.8,.5,.25),IncludeInRegression=c(0,1,1))
macro <- data.frame(Period=p$Period,InflationGroup=c("InflationBelow3","InflationBelow3","InflationAtLeast3"),
  RateGroup=c("Stable","Falling","Falling"),RecessionGroup=c("Expansion","Recession","Recession"))
groups <- economic_regimes_r(p,macro)
rate <- groups[groups$Dimension=="Rate",]
near(rate$EMean,.05);near(rate$MMean,.025);near(rate$DifferenceMean,-.025)
near(rate$N,2);near(rate$MCashMean,.375);near(rate$MinEMonth,-.1);near(rate$MinMMonth,-.05)
stopifnot(all(groups$Status=="limited_sample"),!any(grepl("CAGR|Drawdown|PValue",names(groups))))
fails(economic_regimes_r(p,macro[-2,]),"period|match")
fails(economic_regimes_r(p,rbind(macro,macro[1,])),"one row|month")
cat("Economic group tests passed.\n")
# An explicitly documented missing CPI month remains in coverage counts, never
# contributes a fabricated high/low inflation classification or group return.
macro$InflationGroup[2] <- "Missing"
groups <- economic_regimes_r(p,macro)
missing <- groups[groups$Dimension=="Inflation" & groups$Group=="Missing",]
stopifnot(nrow(missing)==1,missing$N==1,missing$Status=="missing_data",is.na(missing$EMean),is.na(missing$MMean))
stopifnot(sum(groups$N[groups$Dimension=="Inflation"])==2,
          sum(groups$N[groups$Dimension=="Rate"])==2,
          sum(groups$N[groups$Dimension=="Recession"])==2)
cat("Explicit missing macro coverage tests passed.\n")
# Macro groups do not require the ETF proxy columns.
minimal <- p[c("Period","EReturn","MReturn","Difference","ECashWeight","MCashWeight","IncludeInRegression")]
stopifnot(identical(economic_regimes_r(minimal,macro),economic_regimes_r(p,macro)))
