# Pure market exposure and dollar-PnL analysis of existing native R results.
# Sourcing defines functions only. It never downloads prices or reads a registry.

exposure_default_asset_map_r <- function() {
  data.frame(
    Ticker=c('DBC','EFA','GLD','IEF','SPY','VNQ'),
    AssetClass=c('Commodities','International_Equity','Gold','US_Treasury','US_Equity','REIT_Equity'),
    SourceURL=c(
      'https://www.invesco.com/us/en/financial-products/etfs/invesco-db-commodity-index-tracking-fund.html',
      'https://www.ishares.com/us/products/239623/ishares-msci-eafe-etf',
      'https://www.spdrgoldshares.com/usa/gld/',
      'https://www.ishares.com/us/products/239456/ishares-710-year-treasury-bond-etf',
      'https://www.ssga.com/us/en/intermediary/etfs/state-street-spdr-sp-500-etf-trust-spy',
      'https://advisors.vanguard.com/investments/products/vnq/vanguard-real-estate-etf'),
    ClassificationStatus=rep('verified',6), stringsAsFactors=FALSE)
}

exposure_asset_map_r <- function(tickers, input_kind, asset_map) {
  default <- exposure_default_asset_map_r()
  source <- 'official_registry'
  if (!is.null(asset_map)) {
    required <- c('Ticker','AssetClass','SourceURL')
    if (!is.data.frame(asset_map) || !identical(names(asset_map),required))
      stop('User asset map must contain exactly Ticker, AssetClass and SourceURL.',call.=FALSE)
    if (anyNA(asset_map) || anyDuplicated(asset_map$Ticker) || any(!nzchar(trimws(asset_map$Ticker))))
      stop('User asset map contains missing, empty or duplicate tickers.',call.=FALSE)
    if (any(!nzchar(trimws(asset_map$AssetClass))) ||
        any(!grepl('^https://[^[:space:]]+$',asset_map$SourceURL)))
      stop('Every user classification needs an asset class and a public HTTPS source URL.',call.=FALSE)
    if ('Cash' %in% asset_map$Ticker) stop('Cash is reserved and cannot be reclassified.',call.=FALSE)
    if (any(!asset_map$Ticker %in% tickers)) stop('User asset map contains a ticker outside the research basket.',call.=FALSE)
    source <- 'user_supplied'
  }
  rows <- lapply(tickers,function(ticker) {
    selected <- if(!is.null(asset_map)) asset_map[asset_map$Ticker==ticker,,drop=FALSE] else default[default$Ticker==ticker,,drop=FALSE]
    status <- if(nrow(selected)) if(is.null(asset_map)) 'verified' else 'user_supplied' else 'unclassified'
    if(!nrow(selected)) selected <- data.frame(Ticker=ticker,AssetClass='Unclassified',SourceURL='',stringsAsFactors=FALSE)
    if(is.null(asset_map) && input_kind=='synthetic' && ticker %in% c('DEMOETF1','DEMOETF2','DEMOETF3')) {
      selected <- data.frame(Ticker=ticker,AssetClass=paste0('Synthetic_',match(ticker,c('DEMOETF1','DEMOETF2','DEMOETF3'))),SourceURL='',stringsAsFactors=FALSE)
      status <- 'synthetic'
    }
    selected$ClassificationStatus <- status
    selected
  })
  rows[[length(rows)+1L]] <- data.frame(Ticker='Cash',AssetClass='Cash',SourceURL='',ClassificationStatus='verified',stringsAsFactors=FALSE)
  list(table=exposure_bind_r(rows),source=source)
}

exposure_bind_r <- function(rows, empty=data.frame()) {
  if(!length(rows)) return(empty)
  out <- do.call(rbind,rows)
  rownames(out) <- NULL
  out
}

exposure_empty_regimes_r <- function() {
  data.frame(Dimension=character(),Group=character(),N=integer(),EMean=double(),MMean=double(),DifferenceMean=double(),
    MWinFrequency=double(),ECashMean=double(),MCashMean=double(),MinEMonth=double(),MinMMonth=double(),Status=character(),stringsAsFactors=FALSE)
}

market_regimes_r <- function(panel) {
  empty <- exposure_empty_regimes_r()
  if(!nrow(panel)) return(empty)
  part <- panel[panel$IncludeInRegression==1L,,drop=FALSE]
  if(!nrow(part)) return(empty)
  classify <- function(x) ifelse(x>0,'Up',ifelse(x<0,'Down','Flat'))
  groups <- list(Stock=classify(part$StockReturn),Bond=classify(part$BondReturn),Gold=classify(part$GoldReturn),
    CashGroupM=ifelse(part$MCashWeight<=1e-12,'None',ifelse(part$MCashWeight<=1/3,'Low',ifelse(part$MCashWeight<=2/3,'Mid','High'))))
  rows <- list()
  for(dimension in names(groups)) {
    levels <- if(dimension=='CashGroupM') c('None','Low','Mid','High') else c('Up','Down','Flat')
    for(group in levels) {
      ii <- which(groups[[dimension]]==group)
      if(!length(ii)) next
      rows[[length(rows)+1L]] <- data.frame(Dimension=dimension,Group=group,N=as.integer(length(ii)),
        EMean=mean(part$EReturn[ii]),MMean=mean(part$MReturn[ii]),DifferenceMean=mean(part$Difference[ii]),
        MWinFrequency=mean(part$Difference[ii]>1e-12),ECashMean=mean(part$ECashWeight[ii]),MCashMean=mean(part$MCashWeight[ii]),
        MinEMonth=min(part$EReturn[ii]),MinMMonth=min(part$MReturn[ii]),
        Status=if(length(ii)>=24L) 'descriptive' else 'limited_sample',stringsAsFactors=FALSE)
    }
  }
  exposure_bind_r(rows,empty)
}

exposure_reconciliation_tolerances_r <- function() {
  list(daily_money_tolerance=1e-7,daily_money_relative_tolerance=1e-10,
    daily_money_scale='reference_nav',monthly_rate_tolerance=1e-10)
}

exposure_money_tolerance_r <- function(reference_nav) {
  tolerances <- exposure_reconciliation_tolerances_r()
  tolerances$daily_money_tolerance+tolerances$daily_money_relative_tolerance*abs(reference_nav)
}

exposure_research_r <- function(prepared,results,tickers,input_kind='historical',asset_map=NULL,proxy_history=NULL) {
  if(length(input_kind)!=1L || is.na(input_kind) || !input_kind %in% c('historical','synthetic'))
    stop('input_kind must be historical or synthetic.',call.=FALSE)
  validate_tickers_r(tickers)
  if(!is.list(prepared) || is.null(prepared$prices)) stop('Prepared research needs validated prices.',call.=FALSE)
  prices <- prepared$prices
  validate_wide_prices_r(prices,tickers)
  dates <- prices$Date
  n <- nrow(prices)
  if(n<1L) stop('Exposure analysis needs portfolio observations.',call.=FALSE)
  months <- unique(format(dates,'%Y-%m'))
  expected_months <- format(seq(as.Date(paste0(months[1],'-01')),as.Date(paste0(tail(months,1),'-01')),by='month'),'%Y-%m')
  if(!identical(months,expected_months)) stop('Research months must be consecutive.',call.=FALSE)
  if(!is.list(results) || !setequal(names(results),c('E','M')))
    stop('Results must contain exactly E and M.',call.=FALSE)
  classification <- exposure_asset_map_r(tickers,input_kind,asset_map)
  asset_table <- classification$table
  all_tickers <- c(tickers,'Cash')
  classes <- asset_table$AssetClass[match(all_tickers,asset_table$Ticker)]
  k <- length(all_tickers)
  quotes <- as.matrix(prices[tickers])
  returns <- matrix(0,nrow=n,ncol=length(tickers))
  if(n>1L) returns[-1,] <- quotes[-1,,drop=FALSE]/quotes[-n,,drop=FALSE]-1
  period_index <- format(dates,'%Y-%m')
  exposure_rows <- attribution_rows <- summary_rows <- list()
  monthly_returns <- cash_weights <- list()
  max_error <- 0
  tolerances <- exposure_reconciliation_tolerances_r()
  rate_tolerance <- tolerances$monthly_rate_tolerance
  capital <- NULL
  for(strategy in c('E','M')) {
    result <- results[[strategy]]
    daily <- result$daily
    if(!is.data.frame(daily) || !all(c('Date','NAV','DailyReturn','Cost') %in% names(daily)) ||
       nrow(daily)!=n || !identical(as.Date(daily$Date),dates))
      stop('Portfolio daily rows and dates must match prepared prices for ',strategy,'.',call.=FALSE)
    start_capital <- result$initial_capital
    if(length(start_capital)!=1L || !is.finite(start_capital) || start_capital<=0)
      stop('Initial capital must be positive and finite.',call.=FALSE)
    if(is.null(capital)) capital <- start_capital else if(capital!=start_capital) stop('E and M must use the same initial capital.',call.=FALSE)
    if(any(!is.finite(as.matrix(daily[c('NAV','DailyReturn','Cost')]))) || any(daily$NAV<=0) || any(daily$Cost<0))
      stop('Portfolio NAV, returns and costs must be valid.',call.=FALSE)
    holdings <- result$holdings
    if(!is.data.frame(holdings) || !all(c('Date','Ticker','Value','Weight') %in% names(holdings)) || nrow(holdings)!=n*k)
      stop('Complete daily holdings positions are required for ',strategy,'.',call.=FALSE)
    hd <- as.Date(holdings$Date)
    if(anyNA(hd) || anyDuplicated(data.frame(Date=hd,Ticker=holdings$Ticker)) ||
       !setequal(holdings$Ticker,all_tickers) || any(!hd %in% dates))
      stop('Holdings positions must have unique matching dates and tickers.',call.=FALSE)
    if(any(!is.finite(holdings$Value)) || any(holdings$Value<0) || any(!is.finite(holdings$Weight)))
      stop('Holdings positions must have finite nonnegative values and weights.',call.=FALSE)
    close <- matrix(NA_real_,nrow=n,ncol=k)
    close_weight <- close
    for(j in seq_along(all_tickers)) {
      selected <- holdings$Ticker==all_tickers[j]
      ii <- match(dates,hd[selected])
      close[,j] <- holdings$Value[selected][ii]
      close_weight[,j] <- holdings$Weight[selected][ii]
    }
    if(anyNA(close) || any(abs(rowSums(close)-daily$NAV)>exposure_money_tolerance_r(daily$NAV)) ||
       max(abs(close_weight-close/daily$NAV))>rate_tolerance)
      stop('Holdings positions do not reconcile to portfolio NAV and weights.',call.=FALSE)
    begin <- rbind(c(rep(0,k-1L),start_capital),if(n>1L) close[-n,,drop=FALSE] else NULL)
    previous_nav <- c(start_capital,if(n>1L) head(daily$NAV,-1L) else NULL)
    begin_weight <- begin/previous_nav
    gross <- cbind(begin[,seq_along(tickers),drop=FALSE]*returns,Cash=rep(0,n))
    net <- rowSums(gross)-daily$Cost
    dollar_error <- abs(net-(daily$NAV-previous_nav))
    error <- max(dollar_error)
    max_error <- max(max_error,error)
    if(any(dollar_error>exposure_money_tolerance_r(previous_nav)) ||
       max(abs(daily$DailyReturn-(daily$NAV/previous_nav-1)))>rate_tolerance)
      stop('Daily dollar PnL reconciliation failed for ',strategy,'.',call.=FALSE)
    if(max(abs(rowSums(begin_weight)-1))>rate_tolerance || max(abs(rowSums(close_weight)-1))>rate_tolerance)
      stop('Exposure weights must sum to one.',call.=FALSE)
    monthly_returns[[strategy]] <- numeric(length(months))
    cash_weights[[strategy]] <- numeric(length(months))
    for(m in seq_along(months)) {
      ii <- which(period_index==months[m])
      month_start <- previous_nav[ii[1]]
      month_end <- daily$NAV[tail(ii,1)]
      monthly_returns[[strategy]][m] <- month_end/month_start-1
      cash_weights[[strategy]][m] <- mean(begin_weight[ii,k])
      amounts <- colSums(gross[ii,,drop=FALSE])
      components <- c(rep('ETF',length(tickers)),'Cash','Fees')
      component_tickers <- c(all_tickers,'')
      component_classes <- c(classes,'TransactionCosts')
      amounts <- c(amounts,-sum(daily$Cost[ii]))
      contributions <- amounts/month_start
      if(abs(sum(contributions)-(month_end/month_start-1))>rate_tolerance)
        stop('Monthly return attribution reconciliation failed.',call.=FALSE)
      attribution_rows[[length(attribution_rows)+1L]] <- data.frame(Strategy=strategy,Period=months[m],
        Component=components,Ticker=component_tickers,AssetClass=component_classes,
        Amount=as.numeric(amounts),Contribution=as.numeric(contributions),StartNAV=month_start,EndNAV=month_end,stringsAsFactors=FALSE)
      exposure_rows[[length(exposure_rows)+1L]] <- data.frame(Strategy=strategy,Period=months[m],
        Ticker=all_tickers,AssetClass=classes,TradingDays=as.integer(length(ii)),
        MeanIntervalBeginWeight=colMeans(begin_weight[ii,,drop=FALSE]),MeanCloseWeight=colMeans(close_weight[ii,,drop=FALSE]),
        StartWeight=as.numeric(begin_weight[ii[1],]),EndWeight=as.numeric(close_weight[tail(ii,1),]),stringsAsFactors=FALSE)
    }
    amounts <- c(colSums(gross),-sum(daily$Cost))
    summary_rows[[strategy]] <- data.frame(Strategy=strategy,Component=c(rep('ETF',length(tickers)),'Cash','Fees'),
      Ticker=c(all_tickers,''),AssetClass=c(classes,'TransactionCosts'),Amount=as.numeric(amounts),
      Contribution=as.numeric(amounts/start_capital),stringsAsFactors=FALSE)
    if(abs(sum(amounts/start_capital)-(tail(daily$NAV,1)/start_capital-1))>rate_tolerance)
      stop('Whole-period return attribution reconciliation failed.',call.=FALSE)
  }
  factors <- data.frame(Period=character(),StockReturn=double(),BondReturn=double(),GoldReturn=double(),stringsAsFactors=FALSE)
  panel <- data.frame(Period=character(),EReturn=double(),MReturn=double(),Difference=double(),
    ECashWeight=double(),MCashWeight=double(),StockReturn=double(),BondReturn=double(),GoldReturn=double(),IncludeInRegression=integer(),stringsAsFactors=FALSE)
  proxy_tickers <- if(input_kind=='synthetic') c('DEMOETF1','DEMOETF2','DEMOETF3') else c('SPY','IEF','GLD')
  available <- if(is.null(proxy_history)) prepared$history else proxy_history
  proxy_status <- if(is.null(available) || !all(c('Date',proxy_tickers) %in% names(available))) 'missing_proxies' else if(input_kind=='synthetic') 'synthetic' else 'available'
  excluded <- months[1]
  if(proxy_status!='missing_proxies') {
    available <- available[c('Date',proxy_tickers)]
    tryCatch(validate_wide_prices_r(available,proxy_tickers),
      error=function(error) stop('Proxy prices: ',conditionMessage(error),call.=FALSE))
    if(any(!dates %in% available$Date)) stop('Proxy prices must cover every portfolio trading date.',call.=FALSE)
    prior <- format(shift_month_r(months[1],-1L),'%Y-%m')
    needed <- c(prior,months)
    observed <- format(available$Date,'%Y-%m')
    for(month in needed) if(!month %in% observed) stop('Proxy history is missing month ',month,'.',call.=FALSE)
    last_index <- vapply(needed,function(month) tail(which(observed==month),1L),integer(1))
    monthly_quotes <- as.matrix(available[last_index,proxy_tickers,drop=FALSE])
    factor_returns <- monthly_quotes[-1,,drop=FALSE]/monthly_quotes[-nrow(monthly_quotes),,drop=FALSE]-1
    factors <- data.frame(Period=months,StockReturn=factor_returns[,1],BondReturn=factor_returns[,2],GoldReturn=factor_returns[,3],stringsAsFactors=FALSE)
    panel <- data.frame(Period=months,EReturn=monthly_returns$E,MReturn=monthly_returns$M,
      Difference=monthly_returns$M-monthly_returns$E,ECashWeight=cash_weights$E,MCashWeight=cash_weights$M,
      StockReturn=factors$StockReturn,BondReturn=factors$BondReturn,GoldReturn=factors$GoldReturn,
      IncludeInRegression=c(0L,rep(1L,max(0L,length(months)-1L))),stringsAsFactors=FALSE)
  }
  list(tables=list(asset_map=asset_table,exposure_monthly=exposure_bind_r(exposure_rows),
    attribution_monthly=exposure_bind_r(attribution_rows),attribution_summary=exposure_bind_r(summary_rows),
    market_factors=factors,market_panel=panel,market_regimes=market_regimes_r(panel)),
    metadata=list(proxy_status=proxy_status,proxy_tickers=unname(proxy_tickers),excluded_initial_month=excluded,
      daily_reconciliation_max_error=max_error,reconciliation_tolerances=tolerances,
      unclassified_tickers=unname(asset_table$Ticker[asset_table$ClassificationStatus=='unclassified']),
      classification_source=classification$source))
}
