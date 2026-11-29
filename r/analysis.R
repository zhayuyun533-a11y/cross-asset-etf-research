# Native R research tables. Sourcing this file performs no I/O or analysis.

bind_rows_r <- function(rows, empty = data.frame()) {
  if (!length(rows)) return(empty)
  rownames_out <- do.call(rbind, rows)
  rownames(rownames_out) <- NULL
  rownames_out
}

period_returns_r <- function(result, period = c("month", "year")) {
  period <- match.arg(period)
  daily <- result$daily
  label <- format(as.Date(daily$Date), if (period == "month") "%Y-%m" else "%Y")
  groups <- split(seq_len(nrow(daily)), factor(label, levels = unique(label)))
  previous <- result$initial_capital
  rows <- lapply(names(groups), function(key) {
    ii <- groups[[key]]
    ending <- daily$NAV[max(ii)]
    answer <- data.frame(Period = key, StartDate = as.Date(daily$Date[min(ii)]),
                         EndDate = as.Date(daily$Date[max(ii)]),
                         StartValue = previous, EndValue = ending,
                         Return = ending / previous - 1, stringsAsFactors = FALSE)
    previous <<- ending
    answer
  })
  bind_rows_r(rows)
}

drawdown_episodes_r <- function(result) {
  empty <- data.frame(Episode=integer(), Peak=as.Date(character()), Trough=as.Date(character()),
    Recovery=as.Date(character()), MaxDrawdown=double(), PeakValue=double(),
    TroughValue=double(), DrawdownAmount=double(), RecoveryStatus=character(),
    TroughToRecoveryDays=double(), PeakToRecoveryDays=double(), OngoingDays=double(),
    stringsAsFactors=FALSE)
  daily <- result$daily
  if (!nrow(daily)) return(empty)
  dates <- as.Date(daily$Date)
  high <- result$initial_capital
  peak <- dates[1]
  open <- FALSE
  deepest <- 0
  trough <- as.Date(NA)
  rows <- list()
  save_episode <- function(recovered, date) {
    data.frame(Episode=length(rows)+1L, Peak=peak, Trough=trough,
      Recovery=if (recovered) date else as.Date(NA), MaxDrawdown=deepest,
      PeakValue=high,TroughValue=high*(1+deepest),DrawdownAmount=-high*deepest,
      RecoveryStatus=if (recovered) "recovered" else "unrecovered",
      TroughToRecoveryDays=if (recovered) as.numeric(date-trough) else NA_real_,
      PeakToRecoveryDays=if (recovered) as.numeric(date-peak) else NA_real_,
      OngoingDays=if (recovered) 0 else as.numeric(date-peak), stringsAsFactors=FALSE)
  }
  for (i in seq_len(nrow(daily))) {
    value <- daily$NAV[i]
    if (value >= high) {
      if (open) rows[[length(rows)+1L]] <- save_episode(TRUE, dates[i])
      high <- value
      peak <- dates[i]
      open <- FALSE
      deepest <- 0
    } else {
      decline <- value / high - 1
      if (!open || decline < deepest) {
        deepest <- decline
        trough <- dates[i]
      }
      open <- TRUE
    }
  }
  if (open) rows[[length(rows)+1L]] <- save_episode(FALSE, tail(dates,1))
  bind_rows_r(rows, empty)
}

rolling_research_r <- function(prepared, tickers, start, end, fee_bp, horizons, initial_capital) {
  empty <- data.frame(Strategy=character(), HorizonMonths=integer(), EntryMonth=character(),
    ExitMonth=character(), StartDate=as.Date(character()), EndDate=as.Date(character()),
    InitialCapital=double(), FeeBP=double(), TotalReturn=double(), CAGR=double(),
    Volatility=double(), MaxDrawdown=double(), FinalValue=double(), Peak=as.Date(character()),
    Trough=as.Date(character()), Recovery=as.Date(character()), RecoveryStatus=character(),
    TroughToRecoveryDays=double(), PeakToRecoveryDays=double(), OngoingDays=double(),
    PeakIsInitialCapital=logical(),
    stringsAsFactors=FALSE)
  empty_pair <- data.frame(HorizonMonths=integer(),EntryMonth=character(),ExitMonth=character(),
    ETotalReturn=double(),MTotalReturn=double(),MMinusE=double(),EMaxDrawdown=double(),
    MMaxDrawdown=double(),MDrawdownAdvantage=double(),ReturnWinner=character(),
    LowerDrawdown=character(),stringsAsFactors=FALSE)
  month_date <- function(x) as.Date(paste0(substr(as.character(x),1,7),"-01"))
  first <- month_date(start)
  last <- month_date(end)
  history <- prepared$history
  if (is.null(history)) history <- prepared$prices
  history$Date <- as.Date(history$Date)
  # A cohort needs every warmup and run month. It always runs from its own cash.
  observed <- unique(format(history$Date,"%Y-%m"))
  run_months <- seq(first,last,by="month")
  rows <- list()
  paired <- list()
  for (horizon in horizons) {
    for (entry in as.character(run_months)) {
      entry <- as.Date(entry)
      exit <- seq(entry,by="month",length.out=horizon)[horizon]
      if (exit > last) next
      warmup <- seq(entry,by="-1 month",length.out=14L)[14L]
      required <- format(seq(warmup,exit,by="month"),"%Y-%m")
      if (!all(required %in% observed)) next
      prepared_window <- prepare_from_history_r(history,tickers,format(entry,"%Y-%m"),format(exit,"%Y-%m"))
      window_rows <- list()
      for (strategy in c("E","M")) {
        result <- run_backtest_r(prepared_window$prices,prepared_window$targets[[strategy]],
                                 initial_capital,fee_bp,record_details=FALSE)
        metrics <- summarize_r(result)
        recovery <- recovery_r(result)
        # Recovery sees only the current cohort, never a longer parent path.
        row <- cbind(data.frame(Strategy=strategy,HorizonMonths=as.integer(horizon),
            EntryMonth=format(entry,"%Y-%m"),ExitMonth=format(exit,"%Y-%m"),
            StartDate=min(result$daily$Date),EndDate=max(result$daily$Date),
            InitialCapital=initial_capital,FeeBP=fee_bp,stringsAsFactors=FALSE),metrics,
            recovery[,setdiff(names(recovery),names(metrics)),drop=FALSE])
        rows[[length(rows)+1L]] <- row
        window_rows[[strategy]] <- row
      }
      e <- window_rows$E
      m <- window_rows$M
      delta <- m$TotalReturn-e$TotalReturn
      advantage <- m$MaxDrawdown-e$MaxDrawdown
      paired[[length(paired)+1L]] <- data.frame(HorizonMonths=as.integer(horizon),
        EntryMonth=e$EntryMonth,ExitMonth=e$ExitMonth,ETotalReturn=e$TotalReturn,
        MTotalReturn=m$TotalReturn,MMinusE=delta,EMaxDrawdown=e$MaxDrawdown,
        MMaxDrawdown=m$MaxDrawdown,MDrawdownAdvantage=advantage,
        ReturnWinner=if (abs(delta)<=1e-12) "Tie" else if (delta>0) "M" else "E",
        LowerDrawdown=if (abs(advantage)<=1e-12) "Tie" else if (advantage>0) "M" else "E",
        stringsAsFactors=FALSE)
    }
  }
  windows <- bind_rows_r(rows,empty)
  comparison <- bind_rows_r(paired,empty_pair)
  outcomes <- bind_rows_r(lapply(horizons,function(horizon) {
    part <- comparison[comparison$HorizonMonths==horizon,,drop=FALSE]
    n <- nrow(part)
    count <- function(column,value) sum(part[[column]]==value)
    data.frame(HorizonMonths=as.integer(horizon),Windows=n,
      MWinCount=count("ReturnWinner","M"),EWinCount=count("ReturnWinner","E"),
      TieCount=count("ReturnWinner","Tie"),
      MWinFrequency=if(n) count("ReturnWinner","M")/n else NA_real_,
      EWinFrequency=if(n) count("ReturnWinner","E")/n else NA_real_,
      TieFrequency=if(n) count("ReturnWinner","Tie")/n else NA_real_,
      MLowerDrawdownCount=count("LowerDrawdown","M"),
      ELowerDrawdownCount=count("LowerDrawdown","E"),
      EqualDrawdownCount=count("LowerDrawdown","Tie"),
      MLowerDrawdownFrequency=if(n) count("LowerDrawdown","M")/n else NA_real_,
      ELowerDrawdownFrequency=if(n) count("LowerDrawdown","E")/n else NA_real_,
      EqualDrawdownFrequency=if(n) count("LowerDrawdown","Tie")/n else NA_real_,
      MedianMMinusE=if(n) median(part$MMinusE) else NA_real_,
      MinMMinusE=if(n) min(part$MMinusE) else NA_real_,
      MaxMMinusE=if(n) max(part$MMinusE) else NA_real_)
  }))
  tradeoffs <- bind_rows_r(lapply(horizons,function(horizon) {
    part <- comparison[comparison$HorizonMonths==horizon,,drop=FALSE]
    combinations <- expand.grid(ReturnWinner=c("E","M","Tie"),
      LowerDrawdown=c("E","M","Tie"),stringsAsFactors=FALSE)
    combinations$HorizonMonths <- as.integer(horizon)
    combinations$Windows <- nrow(part)
    combinations$Count <- vapply(seq_len(nrow(combinations)),function(i)
      sum(part$ReturnWinner==combinations$ReturnWinner[i] &
          part$LowerDrawdown==combinations$LowerDrawdown[i]),integer(1))
    combinations$Frequency <- if(nrow(part)) combinations$Count/nrow(part) else NA_real_
    combinations[,c("HorizonMonths","ReturnWinner","LowerDrawdown","Windows","Count","Frequency")]
  }))
  list(rolling_windows=windows,rolling_comparison=comparison,rolling_outcomes=outcomes,
       rolling_tradeoffs=tradeoffs)
}

analyze_research_r <- function(prepared, results, tickers, start, end, fee_bp=10,
                               horizons=c(36L,60L), initial_capital=10000) {
  if (!all(c("E","M") %in% names(results))) stop("results must contain E and M")
  if (!length(horizons) || any(!is.finite(horizons)) || any(horizons<1) || any(horizons!=as.integer(horizons)))
    stop("horizons must be positive whole months")
  horizons <- unique(as.integer(horizons))
  portfolio <- monthly <- annual <- summaries <- episodes <- recoveries <- list()
  allocations <- targets <- trades <- weights <- list()
  for (strategy in c("E","M")) {
    result <- results[[strategy]]
    add_strategy <- function(x) cbind(data.frame(Strategy=rep(strategy,nrow(x))),x)
    d <- result$daily
    d$Drawdown <- d$NAV/cummax(c(result$initial_capital,d$NAV))[-1]-1
    d$WealthIndex <- d$NAV/result$initial_capital
    portfolio[[strategy]] <- add_strategy(d)
    monthly[[strategy]] <- add_strategy(period_returns_r(result,"month"))
    annual[[strategy]] <- add_strategy(period_returns_r(result,"year"))
    drawdowns <- drawdown_episodes_r(result)
    loss <- if(nrow(drawdowns)) drawdowns$DrawdownAmount[which.min(drawdowns$MaxDrawdown)] else 0
    summaries[[strategy]] <- cbind(data.frame(Strategy=strategy,InitialCapital=result$initial_capital,
      FeeBP=fee_bp,StartDate=min(d$Date),EndDate=max(d$Date)),summarize_r(result),
      data.frame(MaxDrawdownAmount=loss))
    episodes[[strategy]] <- add_strategy(drawdowns)
    recoveries[[strategy]] <- add_strategy(recovery_r(result))
    targets[[strategy]] <- add_strategy(result$allocations)
    cash_target <- result$allocations$TargetWeight[result$allocations$Ticker=="Cash"]
    allocations[[strategy]] <- data.frame(Strategy=strategy,
      MeanTargetCashWeight=if(length(cash_target)) mean(cash_target) else NA_real_,
      MeanActualCashWeight=mean(d$CashWeight),MinActualCashWeight=min(d$CashWeight),
      MaxActualCashWeight=max(d$CashWeight),TotalCost=sum(d$Cost),
      CostOfInitialCapital=sum(d$Cost)/result$initial_capital,
      MeanDailyTurnover=mean(d$Turnover),TotalTurnover=sum(d$Turnover),
      RebalanceCount=length(unique(result$allocations$Date)))
    tr <- result$trades
    trades[[strategy]] <- data.frame(Strategy=strategy,TradeCount=nrow(tr),
      BuyCount=sum(tr$Amount>0),SellCount=sum(tr$Amount<0),
      GrossTradedNotional=sum(abs(tr$Amount)),TotalCost=sum(tr$Cost),
      TotalTurnover=sum(d$Turnover),MeanDailyTurnover=mean(d$Turnover),
      RebalanceCount=length(unique(result$allocations$Date)))
    weights[[strategy]] <- bind_rows_r(lapply(c(tickers,"Cash"),function(ticker) {
      actual <- result$holdings$Weight[result$holdings$Ticker==ticker]
      target <- result$allocations$TargetWeight[result$allocations$Ticker==ticker]
      data.frame(Strategy=strategy,Ticker=ticker,
        MeanTargetWeight=if(length(target)) mean(target) else NA_real_,
        MeanActualWeight=if(length(actual)) mean(actual) else NA_real_,
        MinActualWeight=if(length(actual)) min(actual) else NA_real_,
        MaxActualWeight=if(length(actual)) max(actual) else NA_real_)
    }))
  }
  prices <- prepared$prices
  etf_annual <- etf_dd <- selection <- list()
  daily_returns <- matrix(NA_real_,nrow(prices),length(tickers),dimnames=list(NULL,tickers))
  for (ticker in tickers) {
    p <- prices[[ticker]]
    instrument <- list(initial_capital=p[1],daily=data.frame(Date=prices$Date,NAV=p))
    etf_annual[[ticker]] <- cbind(data.frame(Ticker=ticker),period_returns_r(instrument,"year"))
    etf_dd[[ticker]] <- data.frame(Ticker=ticker,StartDate=min(prices$Date),EndDate=max(prices$Date),
      TotalReturn=tail(p,1)/p[1]-1,MaxDrawdown=min(p/cummax(p)-1))
    if(length(p)>1) daily_returns[-1,ticker] <- p[-1]/p[-length(p)]-1
    sg <- prepared$signals[prepared$signals$Ticker==ticker,,drop=FALSE]
    selection[[ticker]] <- data.frame(Ticker=ticker,EligibleMonths=nrow(sg),
      SelectedMonths=sum(sg$Selected),SelectionRate=if(nrow(sg)) mean(sg$Selected) else NA_real_)
  }
  correlations <- expand.grid(TickerA=tickers,TickerB=tickers,stringsAsFactors=FALSE)
  correlations$Observations <- nrow(prices)-1L
  correlations$Correlation <- vapply(seq_len(nrow(correlations)),function(i) {
    a <- daily_returns[-1,correlations$TickerA[i]]
    b <- daily_returns[-1,correlations$TickerB[i]]
    if(length(a)<2 || sd(a)==0 || sd(b)==0) NA_real_ else cor(a,b)
  },numeric(1))
  rolling <- rolling_research_r(prepared,tickers,start,end,fee_bp,horizons,initial_capital)
  c(list(summary=bind_rows_r(summaries),portfolio_daily=bind_rows_r(portfolio),
    monthly_returns=bind_rows_r(monthly),annual_returns=bind_rows_r(annual)),rolling,
    list(drawdown_episodes=bind_rows_r(episodes),recovery=bind_rows_r(recoveries),
      allocation_summary=bind_rows_r(allocations),allocation_weights=bind_rows_r(weights),
      target_allocations=bind_rows_r(targets),trade_statistics=bind_rows_r(trades),
      etf_annual_returns=bind_rows_r(etf_annual),etf_max_drawdown=bind_rows_r(etf_dd),
      etf_correlations=correlations,etf_selection_rates=bind_rows_r(selection)))
}
