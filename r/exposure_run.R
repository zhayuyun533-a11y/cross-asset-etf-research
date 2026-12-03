# Optional exposure research orchestration. Called by r/run.R, never at source time.

.exposure_is_link_r <- function(path) {
  target <- Sys.readlink(path)
  length(target)==1L && !is.na(target) && nzchar(target)
}

.exposure_hashes_r <- function(directory,files) {
  answer <- lapply(files,function(name) digest::digest(file=file.path(directory,name),algo="sha256"))
  setNames(answer,files)
}

.exposure_read_r <- function(directory,name) {
  read.csv(file.path(directory,paste0(name,".csv")),stringsAsFactors=FALSE,check.names=FALSE,na.strings=c("","NA"))
}

.exposure_compare_r <- function(actual,expected,keys,label,tolerance=1e-10) {
  if(!identical(sort(names(actual)),sort(names(expected))) || nrow(actual)!=nrow(expected))
    stop("Exposure replay does not match the original ",label," schema/rows.",call.=FALSE)
  if(anyDuplicated(actual[keys]) || anyDuplicated(expected[keys]))
    stop("Exposure replay found duplicate original ",label," rows.",call.=FALSE)
  order_rows <- function(data) do.call(order,lapply(data[keys],as.character))
  actual <- actual[order_rows(actual),,drop=FALSE]
  expected <- expected[order_rows(expected),,drop=FALSE]
  for(name in names(expected)) {
    a <- actual[[name]]; b <- expected[[name]]
    if(inherits(a,"Date")) a <- as.character(a)
    if(is.numeric(a) && is.numeric(b)) {
      money <- name %in% c("NAV","Cost","StartValue","EndValue","FinalValue","InitialCapital")
      keep <- !is.na(a) & !is.na(b)
      allowance <- if(money) exposure_money_tolerance_r(b[keep]) else tolerance+1e-10*abs(b[keep])
      if(!identical(is.na(a),is.na(b)) || any(!is.finite(a[keep])) || any(!is.finite(b[keep])) ||
         any(abs(a[keep]-b[keep])>allowance))
        stop("Exposure replay does not match original ",label,": ",name,call.=FALSE)
    } else if(!identical(as.character(a),as.character(b))) {
      stop("Exposure replay does not match original ",label,": ",name,call.=FALSE)
    }
  }
  invisible(TRUE)
}

.exposure_proxy_history_r <- function(path,proxies,prepared,start,end,verify_us_calendar,calendar_path) {
  prior <- shift_month_r(start,-1L)
  if(verify_us_calendar) {
    required_dates <- expected_sessions_r(prior,end,calendar_path)
  } else {
    prior_dates <- prepared$history$Date[format(prepared$history$Date,'%Y-%m')==format(prior,'%Y-%m')]
    if(!length(prior_dates)) stop('Source research has no preceding proxy month-end date.',call.=FALSE)
    required_dates <- c(tail(prior_dates,1L),prepared$prices$Date)
  }
  # Proxies measure returns; they never generate a twelve-month trading signal.
  # Read their own coverage window without running strategy preparation.
  history <- load_prices_r(path,proxies,allow_incomplete=TRUE,
    month_range=c(format(prior,'%Y-%m'),format(parse_month_r(end),'%Y-%m')))
  for(ticker in proxies) {
    observed <- history$Date[!is.na(history[[ticker]])]
    missing <- required_dates[!required_dates %in% observed]
    extra <- observed[observed>=required_dates[1] & !observed %in% required_dates]
    if(length(missing)) stop('Proxy prices for ',ticker,' are missing required date(s): ',
      paste(head(missing,8L),collapse=', '),'.',call.=FALSE)
    if(length(extra)) stop('Proxy prices for ',ticker,' contain date(s) outside the ',
      if(verify_us_calendar) 'XNYS trading calendar' else 'source research calendar',': ',
      paste(head(extra,8L),collapse=', '),'.',call.=FALSE)
  }
  history <- history[history$Date %in% required_dates,,drop=FALSE]
  validate_wide_prices_r(history,proxies)
  history
}

etf_write_exposure <- function(run_directory,output,macro_directory=NULL,proxy_prices=NULL,
                               proxy_provenance=NULL,asset_map_path=NULL) {
  etf_require_packages(c("jsonlite","digest"))
  for(filename in c("exposure.R","market_models.R","macro_data.R"))
    source(file.path(.etf_r_directory,filename),local=.GlobalEnv)
  run_directory <- normalizePath(run_directory,mustWork=TRUE)
  output <- path.expand(output)
  if(file.exists(output) || dir.exists(output) || .exposure_is_link_r(output))
    stop("Exposure output directory already exists: ",output,call.=FALSE)
  inputs <- c("portfolio_daily.csv","monthly_returns.csv","summary.csv","recovery.csv","manifest.json")
  for(name in inputs) {
    path <- file.path(run_directory,name)
    if(!file.exists(path) || dir.exists(path) || .exposure_is_link_r(path))
      stop("Missing regular R research input: ",name,call.=FALSE)
  }
  original_hashes <- .exposure_hashes_r(run_directory,inputs)
  manifest <- jsonlite::fromJSON(file.path(run_directory,"manifest.json"),simplifyVector=FALSE)
  if(!identical(manifest$engine,"native-R") || !identical(manifest$currency,"USD") ||
     !manifest$input_kind %in% c("synthetic","historical"))
    stop("Exposure requires native R USD research labelled historical or synthetic.",call.=FALSE)
  tickers <- unname(unlist(manifest$tickers))
  capital <- manifest$initial_capital; fee <- manifest$fee_bp
  if(!is.numeric(capital) || length(capital)!=1 || !is.finite(capital) || capital<=0 ||
     !is.numeric(fee) || length(fee)!=1 || !is.finite(fee) || fee<0 || fee>=10000)
    stop("Invalid source capital or fee.",call.=FALSE)
  # Only the frozen run-relative price copy is used. Public derived results alone
  # do not contain enough information to reconstruct per-asset contributions.
  price_source <- file.path(run_directory,"_inputs/prices.csv")
  if(!file.exists(price_source) || .exposure_is_link_r(price_source))
    stop("Exposure replay needs the original frozen _inputs/prices.csv; do not infer it from public derived tables.",call.=FALSE)
  if(!identical(digest::digest(file=price_source,algo="sha256"),manifest$price_sha256))
    stop("Frozen price fingerprint does not match the original R run.",call.=FALSE)
  parent <- dirname(output)
  dir.create(parent,recursive=TRUE,showWarnings=FALSE)
  stage <- tempfile(".etf-exposure-",tmpdir=parent)
  dir.create(stage)
  on.exit(unlink(stage,recursive=TRUE),add=TRUE)
  frozen <- file.path(stage,"_inputs")
  dir.create(frozen)
  for(name in inputs) {
    if(!file.copy(file.path(run_directory,name),file.path(frozen,name))) stop("Could not freeze ",name,call.=FALSE)
  }
  if(!file.copy(price_source,file.path(frozen,"prices.csv"))) stop("Could not freeze original prices.",call.=FALSE)
  if(!identical(original_hashes,.exposure_hashes_r(frozen,inputs)) ||
     !identical(digest::digest(file=file.path(frozen,"prices.csv"),algo="sha256"),manifest$price_sha256))
    stop("Input changed while freezing exposure replay.",call.=FALSE)
  prepared <- prepare_comparison_r(file.path(frozen,"prices.csv"),tickers,manifest$requested_start,manifest$requested_end,
    verify_us_calendar=manifest$input_kind=="historical",calendar_path=file.path(.etf_r_directory,"data","us_sessions.csv"))
  results <- lapply(prepared$targets,function(w) run_backtest_r(prepared$prices,w,capital,fee))
  original_daily <- .exposure_read_r(frozen,"portfolio_daily")
  monthly <- summaries <- recoveries <- list()
  for(strategy in c("E","M")) {
    result <- results[[strategy]]
    expected <- original_daily[original_daily$Strategy==strategy,,drop=FALSE]
    actual <- result$daily
    expected <- expected[,names(actual),drop=FALSE]
    .exposure_compare_r(actual,expected,"Date",paste(strategy,"daily path"))
    monthly[[strategy]] <- cbind(Strategy=strategy,period_returns_r(result,"month"))
    summaries[[strategy]] <- cbind(Strategy=strategy,summarize_r(result))
    recoveries[[strategy]] <- cbind(Strategy=strategy,recovery_r(result))
  }
  monthly <- do.call(rbind,monthly)
  .exposure_compare_r(monthly,.exposure_read_r(frozen,"monthly_returns"),c("Strategy","Period"),"monthly returns")
  reference_summary <- .exposure_read_r(frozen,"summary")
  actual_summary <- do.call(rbind,summaries)
  .exposure_compare_r(actual_summary,reference_summary[names(actual_summary)],"Strategy","summary")
  actual_recovery <- do.call(rbind,recoveries)
  .exposure_compare_r(actual_recovery,.exposure_read_r(frozen,"recovery"),"Strategy","recovery")
  if(any(reference_summary$InitialCapital!=capital) || any(reference_summary$FeeBP!=fee))
    stop("Original summary settings do not match its manifest.",call.=FALSE)
  asset_map <- NULL
  auxiliary_hashes <- list()
  if(!is.null(asset_map_path)) {
    asset_map_path <- normalizePath(asset_map_path,mustWork=TRUE)
    auxiliary_hashes$asset_map <- digest::digest(file=asset_map_path,algo="sha256")
    file.copy(asset_map_path,file.path(frozen,"asset_map.csv"))
    asset_map <- read.csv(file.path(frozen,"asset_map.csv"),stringsAsFactors=FALSE,check.names=FALSE)
  }
  proxy_history <- NULL
  proxy_metadata <- NULL
  if(!is.null(proxy_prices)) {
    if(is.null(proxy_provenance)) stop("External proxy prices require --proxy-provenance.",call.=FALSE)
    proxy_prices <- normalizePath(proxy_prices,mustWork=TRUE)
    proxy_provenance <- normalizePath(proxy_provenance,mustWork=TRUE)
    record <- jsonlite::fromJSON(proxy_provenance,simplifyVector=FALSE)
    hash <- digest::digest(file=proxy_prices,algo="sha256")
    if(!identical(record$normalized$sha256,hash) || !identical(record$input_kind,manifest$input_kind))
      stop("Proxy provenance hash or data type does not match the proxy CSV.",call.=FALSE)
    proxies <- if(manifest$input_kind=="synthetic") c("DEMOETF1","DEMOETF2","DEMOETF3") else c("SPY","IEF","GLD")
    if(!all(proxies %in% unlist(record$requested$tickers))) stop("Proxy provenance must cover all three fixed proxies.",call.=FALSE)
    source <- etf_provenance_source(record,proxies,manifest$input_kind)
    file.copy(proxy_prices,file.path(frozen,"proxy_prices.csv"))
    file.copy(proxy_provenance,file.path(frozen,"proxy_provenance.json"))
    auxiliary_hashes$proxy_prices <- hash
    auxiliary_hashes$proxy_provenance <- digest::digest(file=proxy_provenance,algo="sha256")
    proxy_history <- .exposure_proxy_history_r(file.path(frozen,"proxy_prices.csv"),proxies,prepared,
      manifest$requested_start,manifest$requested_end,verify_us_calendar=manifest$input_kind=="historical",
      calendar_path=file.path(.etf_r_directory,"data","us_sessions.csv"))
    proxy_metadata <- list(provider=source$provider,price_field=source$price_field,
      currency=source$currency,verification=source$verification,retrieved_at=record$retrieved_at,price_sha256=hash)
  } else if(!is.null(proxy_provenance)) stop("--proxy-provenance needs --proxy-prices.",call.=FALSE)
  result <- exposure_research_r(prepared,results,tickers,input_kind=manifest$input_kind,
                               asset_map=asset_map,proxy_history=proxy_history)
  tables <- result$tables
  tables <- c(tables,market_models_r(tables$market_panel))
  macro_metadata <- list(status="not_requested")
  if(!is.null(macro_directory)) {
    if(manifest$input_kind=="synthetic") stop("Do not attach real economic observations to fictional ETF returns.",call.=FALSE)
    macro_permission <- jsonlite::fromJSON(file.path(macro_directory,"manifest.json"),simplifyVector=FALSE)
    allow_gap <- isTRUE(macro_permission$allow_known_cpi_gap) && identical(macro_permission$missing_policy,"explicit_known_cpi_gap")
    macro_snapshot <- load_macro_snapshot_r(macro_directory,manifest$requested_start,manifest$requested_end,allow_known_cpi_gap=allow_gap)
    dir.create(file.path(frozen,"macro"))
    for(name in c("manifest.json","CPIAUCSL.csv","FEDFUNDS.csv","USREC.csv")) {
      path <- file.path(macro_directory,name)
      if(!file.exists(path) || dir.exists(path) || .exposure_is_link_r(path)) stop("Macro snapshot needs regular normalized files.",call.=FALSE)
      if(!file.copy(path,file.path(frozen,"macro",name))) stop("Could not retain the macro snapshot.",call.=FALSE)
    }
    macro_snapshot <- load_macro_snapshot_r(file.path(frozen,"macro"),manifest$requested_start,manifest$requested_end,allow_known_cpi_gap=allow_gap)
    macro_metadata <- c(list(status="available"),macro_snapshot$metadata)
    tables$macro_monthly <- macro_snapshot$monthly
    economic_panel <- tables$market_panel
    if(!nrow(economic_panel)) {
      months <- sort(unique(as.character(monthly$Period)))
      economic_panel <- data.frame(Period=months)
      for(strategy in c("E","M")) {
        part <- monthly[monthly$Strategy==strategy,,drop=FALSE]
        economic_panel[[paste0(strategy,"Return")]] <- part$Return[match(months,part$Period)]
        part <- tables$exposure_monthly[tables$exposure_monthly$Strategy==strategy & tables$exposure_monthly$Ticker=="Cash",,drop=FALSE]
        economic_panel[[paste0(strategy,"CashWeight")]] <- part$MeanIntervalBeginWeight[match(months,part$Period)]
      }
      economic_panel$Difference <- economic_panel$MReturn-economic_panel$EReturn
      economic_panel$IncludeInRegression <- c(0L,rep(1L,max(0,length(months)-1L)))
      if(anyNA(economic_panel)) stop("Economic pairing cannot omit a portfolio month.",call.=FALSE)
    }
    tables$economic_regimes <- economic_regimes_r(economic_panel,macro_snapshot$monthly)
  }
  if(!identical(original_hashes,.exposure_hashes_r(run_directory,inputs)) ||
     !identical(digest::digest(file=price_source,algo="sha256"),manifest$price_sha256))
    stop("Original evidence changed during exposure replay.",call.=FALSE)
  for(name in names(tables)) write.csv(tables[[name]],file.path(stage,paste0(name,".csv")),row.names=FALSE,na="")
  files <- paste0(names(tables),".csv")
  metadata <- result$metadata
  exposure_manifest <- list(schema_version=1L,software_version="0.5.1",engine="native-R-exposure",
    input_kind=manifest$input_kind,currency="USD",initial_capital=capital,fee_bp=fee,tickers=as.list(tickers),
    first_month=manifest$requested_start,last_month=manifest$requested_end,input_hashes=original_hashes,
    price_sha256=manifest$price_sha256,auxiliary_hashes=auxiliary_hashes,table_files=files,
    output_hashes=.exposure_hashes_r(stage,files),proxy_status=metadata$proxy_status,
    proxy_tickers=metadata$proxy_tickers,proxy_source=proxy_metadata,excluded_initial_month=metadata$excluded_initial_month,
    min_model_months=36L,lag_settings=list(primary=6L,sensitivity=c(3L,12L)),
    reconciliation=c(list(status="passed"),metadata$reconciliation_tolerances,
      list(daily_reconciliation_max_error=metadata$daily_reconciliation_max_error)),
    classification=list(unclassified_tickers=metadata$unclassified_tickers,source=metadata$classification_source),
    macro=macro_metadata,
    methods=list(attribution="Dollar PnL / period start NAV; fees separate; additive to actual return, not CAGR.",
      weights="Interval-begin actual weights; first date is fully funded in cash.",
      regression="Raw monthly returns; three fixed ETF proxies; first build month excluded; Bartlett HAC N/(N-K), t N-K; no causal alpha.",
      groups="Retrospective descriptive noncontiguous months; no subgroup CAGR, drawdown or hypothesis tests.",
      cash="Cash earns zero; macro interest data does not alter backtest cash returns."))
  jsonlite::write_json(exposure_manifest,file.path(stage,"exposure_manifest.json"),auto_unbox=TRUE,pretty=TRUE,null="null",digits=16)
  if(!file.rename(stage,output)) stop("Could not atomically publish exposure research.",call.=FALSE)
  cat("Verified exposure research saved to",normalizePath(output),"\n")
  invisible(list(tables=tables,manifest=exposure_manifest))
}
