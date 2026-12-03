# Native R exposure tests: lagged holdings, self-financing contributions and proxies.
source('r/core.R')
if (file.exists('r/exposure.R')) source('r/exposure.R')
check <- function(ok, message) if (!isTRUE(ok)) stop(message, call.=FALSE)
near <- function(actual, expected, tolerance=1e-10) {
  check(length(actual)==length(expected) && all(is.finite(actual)) && all(abs(actual-expected)<tolerance),
        paste('Expected',paste(expected,collapse=','),'got',paste(actual,collapse=',')))
}
fails <- function(expression, pattern) {
  message <- tryCatch({force(expression);NULL},error=function(e) conditionMessage(e))
  check(!is.null(message) && grepl(pattern,message,ignore.case=TRUE),paste('Expected error',pattern,'got',message))
}
check(exists('exposure_research_r', mode='function'),
      'Missing exposure_research_r: lagged holdings and reconciled attribution are not implemented')

fixture <- function(fee=0,last_price=242) {
  dates <- as.Date(c('2020-01-29','2020-01-30','2020-02-03','2020-02-04','2020-03-02','2020-03-03'))
  prices <- data.frame(Date=dates,A=c(100,110,165,200,220,last_price))
  execution <- dates[c(1,3,5)]
  equal <- cbind(A=c(1,0,1),Cash=c(0,1,0)); rownames(equal)<-as.character(execution)
  momentum <- cbind(A=c(0,0,0),Cash=c(1,1,1)); rownames(momentum)<-as.character(execution)
  prepared <- list(prices=prices,history=rbind(data.frame(Date=as.Date('2019-12-31'),A=90),prices),targets=list(E=equal,M=momentum))
  list(prepared=prepared,results=lapply(prepared$targets,function(w) run_backtest_r(prices,w,100,fee)))
}
base <- fixture()
out <- exposure_research_r(base$prepared,base$results,'A',input_kind='synthetic')
expected <- list(
  asset_map=c('Ticker','AssetClass','SourceURL','ClassificationStatus'),
  exposure_monthly=c('Strategy','Period','Ticker','AssetClass','TradingDays','MeanIntervalBeginWeight','MeanCloseWeight','StartWeight','EndWeight'),
  attribution_monthly=c('Strategy','Period','Component','Ticker','AssetClass','Amount','Contribution','StartNAV','EndNAV'),
  attribution_summary=c('Strategy','Component','Ticker','AssetClass','Amount','Contribution'),
  market_factors=c('Period','StockReturn','BondReturn','GoldReturn'),
  market_panel=c('Period','EReturn','MReturn','Difference','ECashWeight','MCashWeight','StockReturn','BondReturn','GoldReturn','IncludeInRegression'),
  market_regimes=c('Dimension','Group','N','EMean','MMean','DifferenceMean','MWinFrequency','ECashMean','MCashMean','MinEMonth','MinMMonth','Status'))
check(identical(names(out$tables),names(expected)), 'All seven core tables need stable names')
for(nm in names(expected)) check(identical(names(out$tables[[nm]]),expected[[nm]]),paste('Unexpected schema',nm))
check(out$metadata$proxy_status=='missing_proxies' && nrow(out$tables$market_panel)==0,'Missing proxies cannot be guessed')
check(identical(out$metadata$unclassified_tickers,'A'),'Unknown ticker must remain unclassified')
near(out$metadata$daily_reconciliation_max_error,0)
exp <- out$tables$exposure_monthly
row <- function(strategy,month,ticker) exp[exp$Strategy==strategy & exp$Period==month & exp$Ticker==ticker,,drop=FALSE]
near(row('E','2020-02','A')$MeanIntervalBeginWeight,.5)
near(row('E','2020-02','A')$MeanCloseWeight,0)
near(row('E','2020-01','Cash')$MeanIntervalBeginWeight,.5)
near(row('E','2020-01','Cash')$StartWeight,1)
near(row('E','2020-03','Cash')$StartWeight,1)
check(all(aggregate(MeanIntervalBeginWeight~Strategy+Period,exp,sum)$MeanIntervalBeginWeight==1),'Begin weights sum to one')
check(all(aggregate(MeanCloseWeight~Strategy+Period,exp,sum)$MeanCloseWeight==1),'Close weights sum to one')
attr <- out$tables$attribution_monthly
feb <- attr[attr$Strategy=='E' & attr$Period=='2020-02',]
near(feb$Amount[feb$Component=='ETF'],55)
near(sum(feb$Contribution),.5)
mar <- attr[attr$Strategy=='E' & attr$Period=='2020-03',]
near(mar$Amount[mar$Component=='ETF'],16.5)
# The March buy receives only March 3's move, not March 2's execution-day move.
near(sum(mar$Contribution),.1)
near(sum(out$tables$attribution_summary$Amount[out$tables$attribution_summary$Strategy=='E']),81.5)
near(sum(out$tables$attribution_summary$Contribution[out$tables$attribution_summary$Strategy=='E']),.815)
check(all(attr$Amount[attr$Component=='Cash']==0),'Zero-interest cash has zero direct PnL')

fee_case <- fixture(fee=10)
fee_out <- exposure_research_r(fee_case$prepared,fee_case$results,'A',input_kind='synthetic')
for(strategy in c('E','M')) {
  daily <- fee_case$results[[strategy]]$daily
  periods <- format(daily$Date,'%Y-%m')
  start <- 100
  for(month in unique(periods)) {
    last <- tail(daily$NAV[periods==month],1)
    part <- fee_out$tables$attribution_monthly
    part <- part[part$Strategy==strategy & part$Period==month,]
    near(sum(part$Amount),last-start)
    near(sum(part$Contribution),last/start-1)
    near(part$Amount[part$Component=='Fees'],-sum(daily$Cost[periods==month]))
    start<-last
  }
  summary <- fee_out$tables$attribution_summary
  summary <- summary[summary$Strategy==strategy,]
  near(sum(summary$Contribution),tail(daily$NAV,1)/100-1)
}
future <- fixture(last_price=400)
future_out <- exposure_research_r(future$prepared,future$results,'A',input_kind='synthetic')
for(nm in c('exposure_monthly','attribution_monthly')) {
  a<-out$tables[[nm]]; b<-future_out$tables[[nm]]
  check(identical(a[a$Period<'2020-03',],b[b$Period<'2020-03',]),'Future prices/positions cannot affect earlier exposure or PnL')
}
map <- data.frame(Ticker='A',AssetClass='UserEquity',SourceURL='https://example.org/fund')
mapped <- exposure_research_r(base$prepared,base$results,'A',asset_map=map,input_kind='synthetic')
check(mapped$tables$asset_map$AssetClass[mapped$tables$asset_map$Ticker=='A']=='UserEquity','User map must be applied explicitly')
check(mapped$metadata$classification_source=='user_supplied','User classification is labelled')
fails(exposure_research_r(base$prepared,base$results,'A',asset_map=rbind(map,map)), 'duplicate')
badmap<-map;badmap$SourceURL<-'file:///private/source';fails(exposure_research_r(base$prepared,base$results,'A',asset_map=badmap),'source|URL')
fails(exposure_research_r(base$prepared,base$results,'A',input_kind='guessed'),'input.kind|input_kind')
bad<-base$results;bad$E$holdings<-bad$E$holdings[-1,];fails(exposure_research_r(base$prepared,bad,'A'),'holdings|position')
bad<-base$results;bad$E$daily$NAV[2]<-999;fails(exposure_research_r(base$prepared,bad,'A'),'reconcil|holdings|NAV')

# External proxies retain literal calendar months, never an intersected or filled join.
proxy <- data.frame(Date=base$prepared$history$Date,
  SPY=c(90,100,110,165,200,220,242), IEF=c(100,100,100,102,102,101,101), GLD=c(100,100,100,99,99,103,103))
proxied<-exposure_research_r(base$prepared,base$results,'A',proxy_history=proxy,input_kind='historical')
factors<-proxied$tables$market_factors
near(factors$StockReturn,c(110/90-1,200/110-1,242/200-1))
near(factors$BondReturn,c(0,.02,101/102-1))
near(proxied$tables$market_panel$EReturn,c(.1,.5,.1))
near(proxied$tables$market_panel$MCashWeight,rep(1,3))
check(identical(proxied$tables$market_panel$IncludeInRegression,c(0L,1L,1L)), 'First funding month is explicit and excluded only in regressions')
check(proxied$metadata$excluded_initial_month=='2020-01','Record the excluded funding month')
check(all(proxied$tables$market_regimes$Status=='limited_sample'),'Small subgroups remain visibly limited')
check(sum(proxied$tables$market_regimes$N[proxied$tables$market_regimes$Dimension=='Stock'])==2,'Regimes use only included months')
proxy_bad<-proxy[format(proxy$Date,'%Y-%m')!='2020-02',];fails(exposure_research_r(base$prepared,base$results,'A',proxy_history=proxy_bad,input_kind='historical'),'proxy.*month|month.*proxy|cover')
proxy_bad<-proxy;proxy_bad$SPY[2]<-NA;fails(exposure_research_r(base$prepared,base$results,'A',proxy_history=proxy_bad,input_kind='historical'),'proxy|price')

# A one-month study keeps usable contribution output but has no regression months.
one_prepared<-base$prepared
one_prepared$prices<-one_prepared$prices[1:2,]
one_prepared$history<-one_prepared$history[1:3,]
one_prepared$targets<-lapply(one_prepared$targets,function(w) w[1,,drop=FALSE])
one_results<-lapply(one_prepared$targets,function(w)run_backtest_r(one_prepared$prices,w,100,10))
one<-exposure_research_r(one_prepared,one_results,'A',proxy_history=proxy[1:3,],input_kind='historical')
check(nrow(one$tables$market_panel)==1 && one$tables$market_panel$IncludeInRegression==0L,
      'A single funding month is represented, not silently dropped')
check(nrow(one$tables$market_regimes)==0,'No descriptive market group may borrow the excluded funding month')

# Default public registry is exact, inspectable and limited to the six verified ETFs.
registry<-read.csv('r/data/asset_classes.csv',stringsAsFactors=FALSE,check.names=FALSE)
check(identical(registry,exposure_default_asset_map_r()),'Registry CSV and pure default map cannot diverge')
check(registry$AssetClass[registry$Ticker=='VNQ']=='REIT_Equity','REIT equity must not be classified as bonds')

# Existing deterministic demo provides explicitly fictional proxies without downloads.
source('r/demo.R')
directory<-tempfile('exposure-demo-');dir.create(directory)
write_demo_prices_r(file.path(directory,'prices.csv'))
spec<-demo_spec_r()
prepared<-prepare_comparison_r(file.path(directory,'prices.csv'),spec$tickers,spec$start,spec$end,verify_us_calendar=FALSE)
results<-lapply(prepared$targets,function(w) run_backtest_r(prepared$prices,w,10000,10))
demo<-exposure_research_r(prepared,results,spec$tickers,input_kind='synthetic')
check(demo$metadata$proxy_status=='synthetic' && nrow(demo$tables$market_panel)==108,'Synthetic proxies are visibly fictional')
check(all(demo$tables$asset_map$ClassificationStatus[demo$tables$asset_map$Ticker!='Cash']=='synthetic'),'Demo instruments cannot claim verified real classifications')
check(sum(demo$tables$market_panel$IncludeInRegression)==107,'Demo first funding month is excluded')
for(strategy in c('E','M')) {
  s<-demo$tables$attribution_summary
  near(sum(s$Contribution[s$Strategy==strategy]),tail(results[[strategy]]$daily$NAV,1)/10000-1)
}
# Capital changes units, not strategy returns. Floating-point dollar residuals
# at a billion dollars must use a relative allowance as well as an absolute floor.
large_results<-lapply(prepared$targets,function(w) run_backtest_r(prepared$prices,w,1e9,10))
large<-exposure_research_r(prepared,large_results,spec$tickers,input_kind='synthetic')
near(large$tables$attribution_summary$Contribution,demo$tables$attribution_summary$Contribution)
check(large$metadata$daily_reconciliation_max_error>1e-7,'Fixture must exercise dollar roundoff beyond the absolute floor')
bad<-large_results;bad$E$holdings$Value[1]<-bad$E$holdings$Value[1]+1
fails(exposure_research_r(prepared,bad,spec$tickers,input_kind='synthetic'),'holdings|NAV')
bad<-large_results;bad$E$daily$Cost[2]<-bad$E$daily$Cost[2]+1
fails(exposure_research_r(prepared,bad,spec$tickers,input_kind='synthetic'),'PnL|reconcil')
unlink(directory,recursive=TRUE)
cat('Native R exposure tests passed.\n')
