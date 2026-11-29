# Native R monthly ETF strategy engine. Sourcing this file runs no examples.

parse_month_r <- function(value, label = "month") {
  if (inherits(value, "Date")) value <- format(value, "%Y-%m")
  if (length(value) != 1L || is.na(value) || !grepl("^[0-9]{4}-(0[1-9]|1[0-2])$", value) || substr(value, 1, 4) == "0000")
    stop(label, " must be a calendar month in YYYY-MM format", call. = FALSE)
  as.Date(paste0(value, "-01"))
}

shift_month_r <- function(month, offset) {
  month <- parse_month_r(month)
  number <- as.integer(format(month, "%Y")) * 12L + as.integer(format(month, "%m")) - 1L + offset
  as.Date(sprintf("%04d-%02d-01", number %/% 12L, number %% 12L + 1L))
}

validate_tickers_r <- function(tickers) {
  if (!is.character(tickers) || !length(tickers) || anyNA(tickers) || any(!nzchar(trimws(tickers))) || anyDuplicated(tickers))
    stop("Provide one or more distinct nonempty tickers", call. = FALSE)
  if ("Cash" %in% tickers) stop("Cash is reserved for the uninvested sleeve", call. = FALSE)
  invisible(tickers)
}

validate_wide_prices_r <- function(prices, tickers = setdiff(names(prices), "Date")) {
  validate_tickers_r(tickers)
  if (!is.data.frame(prices) || !identical(names(prices), c("Date", tickers)))
    stop("Prices must have Date followed by the selected ticker columns in order", call. = FALSE)
  if (!inherits(prices$Date, "Date") || !nrow(prices) || anyNA(prices$Date) || anyDuplicated(prices$Date) || is.unsorted(prices$Date, strictly = TRUE))
    stop("Prices need nonempty, unique, sorted calendar dates", call. = FALSE)
  if (any(!vapply(prices[tickers], is.numeric, logical(1)))) stop("Adjusted closes must be numeric", call. = FALSE)
  values <- as.matrix(prices[tickers])
  if (any(!is.finite(values)) || any(values <= 0)) stop("Adjusted closes must be complete, finite and positive", call. = FALSE)
  invisible(prices)
}

load_prices_r <- function(path, tickers, allow_incomplete = FALSE, month_range = NULL, first_date = NULL) {
  validate_tickers_r(tickers)
  if (!file.exists(path)) stop("Prices CSV does not exist: ", path, call. = FALSE)
  bytes <- readBin(path, "raw", n = file.info(path)$size)
  if (any(bytes == as.raw(0))) stop("Prices CSV contains a NUL byte", call. = FALSE)
  # Check records before read.csv can infer row names or rename duplicate columns.
  counts <- tryCatch(count.fields(path, sep = ",", quote = '"', comment.char = "", blank.lines.skip = TRUE), error = function(e) stop("Malformed CSV: ", conditionMessage(e), call. = FALSE))
  counts <- counts[!is.na(counts)]
  if (!length(counts) || any(counts != counts[1])) stop("CSV records have inconsistent field counts", call. = FALSE)
  rows <- tryCatch(read.csv(path, check.names = FALSE, stringsAsFactors = FALSE, colClasses = "character", na.strings = NULL, strip.white = FALSE, comment.char = ""), error = function(e) stop("Malformed prices CSV: ", conditionMessage(e), call. = FALSE))
  required <- c("Date", "Ticker", "Adj Close")
  if (any(vapply(required, function(name) sum(names(rows) == name) != 1L, logical(1))))
    stop("Prices CSV needs exactly one Date, Ticker and Adj Close column", call. = FALSE)
  rows <- rows[rows$Ticker %in% tickers, required, drop = FALSE]
  valid_date <- grepl("^[0-9]{4}-[0-9]{2}-[0-9]{2}$", rows$Date)
  parsed <- suppressWarnings(as.Date(rows$Date, format = "%Y-%m-%d"))
  bad_date <- !valid_date | is.na(parsed) | format(parsed, "%Y-%m-%d") != rows$Date
  if (any(bad_date)) {
    bad <- which(bad_date)[1]
    stop("Prices Date must be a valid literal YYYY-MM-DD calendar date; ticker ", rows$Ticker[bad], ", received ", rows$Date[bad], call. = FALSE)
  }
  rows$Date <- parsed
  if (!is.null(month_range)) rows <- rows[rows$Date >= parse_month_r(month_range[1]) & rows$Date < shift_month_r(month_range[2], 1L), , drop = FALSE]
  if (!is.null(first_date)) rows <- rows[rows$Date >= first_date, , drop = FALSE]
  if (!nrow(rows)) stop("Prices CSV has no rows for selected tickers: ", paste(tickers, collapse = ", "), " in the required date window", call. = FALSE)
  if (anyDuplicated(rows[c("Date", "Ticker")])) stop("Prices CSV contains a duplicate Date/Ticker price", call. = FALSE)
  values <- suppressWarnings(as.numeric(rows$`Adj Close`))
  invalid <- !is.finite(values) | values <= 0
  if (any(invalid)) {
    bad <- which(invalid)[1]
    stop("Invalid adjusted close for ", rows$Ticker[bad], " on ", rows$Date[bad], "; provide a finite positive price", call. = FALSE)
  }
  dates <- sort(unique(rows$Date))
  result <- data.frame(Date = dates)
  for (ticker in tickers) {
    part <- rows[rows$Ticker == ticker, , drop = FALSE]
    result[[ticker]] <- values[rows$Ticker == ticker][match(dates, part$Date)]
  }
  if (!allow_incomplete) validate_wide_prices_r(result, tickers)
  result
}

prepare_from_history_r <- function(history, tickers, start, end) {
  start <- parse_month_r(start, "start")
  end <- parse_month_r(end, "end")
  if (start > end) stop("start must be no later than end", call. = FALSE)
  validate_tickers_r(tickers)
  if (!all(c("Date", tickers) %in% names(history))) stop("History is missing a selected ticker or Date", call. = FALSE)
  history <- history[c("Date", tickers)]
  warmup <- shift_month_r(start, -13L)
  history <- history[history$Date >= warmup & history$Date < shift_month_r(end, 1L), , drop = FALSE]
  validate_wide_prices_r(history, tickers)
  months <- format(history$Date, "%Y-%m")
  expected <- format(seq(warmup, end, by = "month"), "%Y-%m")
  missing <- setdiff(expected, months)
  if (length(missing)) stop("Prices are missing required warmup or run months: ", paste(missing, collapse = ", "), call. = FALSE)
  month_ends <- which(!duplicated(months, fromLast = TRUE))
  monthly <- as.matrix(history[month_ends, tickers, drop = FALSE])
  rownames(monthly) <- months[month_ends]
  run <- history[history$Date >= start, , drop = FALSE]
  run_months <- format(run$Date, "%Y-%m")
  execution <- run$Date[!duplicated(run_months)]
  signal_months <- format(seq(shift_month_r(start, -1L), shift_month_r(end, -1L), by = "month"), "%Y-%m")
  base_months <- format(seq(shift_month_r(start, -13L), shift_month_r(end, -13L), by = "month"), "%Y-%m")
  numerator <- monthly[signal_months, , drop = FALSE]
  denominator <- monthly[base_months, , drop = FALSE]
  selected <- numerator > denominator
  momentum <- numerator / denominator - 1
  sleeve <- 1 / length(tickers)
  equal <- matrix(sleeve, nrow = length(execution), ncol = length(tickers), dimnames = list(as.character(execution), tickers))
  equal <- cbind(equal, Cash = 0)
  absolute <- cbind(selected * sleeve, Cash = rowSums(!selected) * sleeve)
  dimnames(absolute) <- dimnames(equal)
  signal_dates <- history$Date[month_ends][match(signal_months, months[month_ends])]
  signals <- data.frame(SignalDate = rep(signal_dates, each = length(tickers)), ExecutionDate = rep(execution, each = length(tickers)), Ticker = rep(tickers, times = length(execution)), Momentum = as.vector(t(momentum)), Selected = as.vector(t(selected)), stringsAsFactors = FALSE)
  rownames(run) <- rownames(history) <- NULL
  list(prices = run, history = history, targets = list(E = equal, M = absolute), signals = signals)
}

prepare_comparison_r <- function(prices_path, tickers, start, end, verify_us_calendar = TRUE, calendar_path = NULL) {
  start <- parse_month_r(start, "start")
  end <- parse_month_r(end, "end")
  if (start > end) stop("start must be no later than end", call. = FALSE)
  warmup <- shift_month_r(start, -13L)
  sessions <- NULL
  if (verify_us_calendar) {
    if (!exists("expected_sessions_r", mode = "function")) stop("Source r/market_data.R before validating the US calendar", call. = FALSE)
    sessions <- expected_sessions_r(warmup, end, calendar_path)
  }
  history <- load_prices_r(prices_path, tickers, allow_incomplete = verify_us_calendar, month_range = c(format(warmup, "%Y-%m"), format(end, "%Y-%m")), first_date = if (verify_us_calendar) sessions[1] else NULL)
  if (verify_us_calendar) {
    observed <- setNames(lapply(tickers, function(ticker) history$Date[!is.na(history[[ticker]])]), tickers)
    validate_session_coverage_r(observed, sessions, start, end)
  }
  answer <- prepare_from_history_r(history, tickers, start, end)
  attr(answer, "prices_path") <- normalizePath(prices_path, mustWork = TRUE)
  answer
}

rebalance_with_cost_r <- function(current, target, rate) {
  capital <- sum(current)
  fee <- 0
  for (iteration in seq_len(20L)) {
    next_values <- (capital - fee) * target
    new_fee <- sum(abs(head(next_values - current, -1L))) * rate
    if (abs(new_fee - fee) < 1e-10) return(list(values = next_values, fee = fee))
    fee <- new_fee
  }
  lower <- 0
  upper <- capital
  for (iteration in seq_len(64L)) {
    fee <- lower + (upper - lower) / 2
    next_values <- (capital - fee) * target
    new_fee <- sum(abs(head(next_values - current, -1L))) * rate
    if (fee == lower || fee == upper || new_fee == fee) break
    if (new_fee > fee) lower <- fee else upper <- fee
  }
  list(values = next_values, fee = fee)
}

run_backtest_r <- function(prices, weights, initial_capital = 10000, fee_bp = 10, record_details = TRUE) {
  tickers <- setdiff(names(prices), "Date")
  validate_wide_prices_r(prices, tickers)
  weights <- as.matrix(weights)
  columns <- c(tickers, "Cash")
  if (!is.numeric(weights) || !nrow(weights) || !identical(colnames(weights), columns) || any(!is.finite(weights)) || any(weights < 0 | weights > 1) || any(abs(rowSums(weights) - 1) > 1e-12))
    stop("Targets need ticker columns then Cash, finite weights between zero and one summing to one", call. = FALSE)
  target_dates <- suppressWarnings(as.Date(rownames(weights), format = "%Y-%m-%d"))
  if (length(target_dates) != nrow(weights) || anyNA(target_dates) || any(!grepl("^[0-9]{4}-[0-9]{2}-[0-9]{2}$", rownames(weights))) || any(as.character(target_dates) != rownames(weights)) || anyDuplicated(target_dates) || is.unsorted(target_dates, strictly = TRUE))
    stop("Targets need unique sorted ISO date row names", call. = FALSE)
  if (length(initial_capital) != 1L || !is.finite(initial_capital) || initial_capital <= 0) stop("Initial capital must be finite and positive", call. = FALSE)
  if (length(fee_bp) != 1L || !is.finite(fee_bp) || fee_bp < 0 || fee_bp >= 10000) stop("Fee bp must be finite and between 0 inclusive and 10000 exclusive", call. = FALSE)
  target_index <- match(prices$Date, target_dates)
  if (is.na(target_index[1])) stop("The first price date needs an execution target", call. = FALSE)
  if (any(!target_dates %in% prices$Date)) stop("Execution targets must fall on supplied trading dates", call. = FALSE)
  n <- nrow(prices)
  k <- length(columns)
  rate <- fee_bp / 10000
  quotes <- as.matrix(prices[tickers])
  nav <- costs <- turnover <- cash_weight <- numeric(n)
  current <- c(rep(0, k - 1L), initial_capital)
  if (record_details) {
    positions <- matrix(0, nrow = n, ncol = k)
    trades <- matrix(0, nrow = nrow(weights), ncol = k - 1L)
    trade_costs <- trades
  }
  for (day in seq_len(n)) {
    if (day > 1L) current[-k] <- current[-k] * quotes[day, ] / quotes[day - 1L, ]
    target <- target_index[day]
    if (!is.na(target)) {
      before <- current
      rebalance <- rebalance_with_cost_r(current, weights[target, ], rate)
      current <- rebalance$values
      amounts <- head(current - before, -1L)
      notional <- sum(abs(amounts))
      costs[day] <- rebalance$fee
      turnover[day] <- notional / sum(before)
      if (record_details) {
        trades[target, ] <- amounts
        trade_costs[target, ] <- if (notional > 0) abs(amounts) / notional * rebalance$fee else 0
      }
    }
    nav[day] <- sum(current)
    cash_weight[day] <- current[k] / nav[day]
    if (record_details) positions[day, ] <- current
  }
  returns <- c(nav[1] / initial_capital - 1, nav[-1] / head(nav, -1L) - 1)
  daily <- data.frame(Date = prices$Date, NAV = nav, DailyReturn = returns, Cost = costs, CashWeight = cash_weight, Turnover = turnover)
  holdings <- data.frame(Date = as.Date(character()), Ticker = character(), Value = numeric(), Weight = numeric())
  trade_rows <- data.frame(Date = as.Date(character()), Ticker = character(), Amount = numeric(), Cost = numeric())
  allocations <- data.frame(Date = as.Date(character()), Ticker = character(), TargetWeight = numeric())
  if (record_details) {
    holdings <- data.frame(Date = rep(prices$Date, each = k), Ticker = rep(columns, times = n), Value = as.vector(t(positions)), Weight = as.vector(t(positions / nav)))
    trade_rows <- data.frame(Date = rep(target_dates, each = k - 1L), Ticker = rep(tickers, times = nrow(weights)), Amount = as.vector(t(trades)), Cost = as.vector(t(trade_costs)))
    trade_rows <- trade_rows[trade_rows$Amount != 0, , drop = FALSE]
    allocations <- data.frame(Date = rep(target_dates, each = k), Ticker = rep(columns, times = nrow(weights)), TargetWeight = as.vector(t(weights)))
  }
  list(daily = daily, holdings = holdings, trades = trade_rows, allocations = allocations, initial_capital = initial_capital)
}

summarize_r <- function(result) {
  daily <- result$daily
  if (nrow(daily) < 3L) stop("Summary needs at least three observed closes", call. = FALSE)
  growth <- tail(daily$NAV, 1L) / result$initial_capital
  years <- as.numeric(tail(daily$Date, 1L) - daily$Date[1]) / 365.25
  drawdown <- daily$NAV / cummax(pmax(daily$NAV, result$initial_capital)) - 1
  data.frame(TotalReturn = growth - 1, CAGR = growth ^ (1 / years) - 1, Volatility = sd(daily$DailyReturn[-1]) * sqrt(252), MaxDrawdown = min(drawdown), FinalValue = tail(daily$NAV, 1L))
}

recovery_r <- function(result) {
  daily <- result$daily
  nav <- daily$NAV
  drawdown <- nav / cummax(pmax(nav, result$initial_capital)) - 1
  trough <- which.min(drawdown)
  depth <- drawdown[trough]
  blank <- as.Date(NA_character_)
  if (depth == 0) return(data.frame(Peak = blank, Trough = blank, Recovery = blank, MaxDrawdown = 0, RecoveryStatus = "no_drawdown", TroughToRecoveryDays = NA_integer_, PeakToRecoveryDays = NA_integer_, OngoingDays = 0L, PeakIsInitialCapital = FALSE))
  peak_value <- max(result$initial_capital, nav[seq_len(trough)])
  initial_peak <- max(nav[seq_len(trough)]) < result$initial_capital
  peak <- if (initial_peak) 1L else tail(which(nav[seq_len(trough)] == peak_value), 1L)
  recovered <- which(seq_along(nav) >= trough & nav >= peak_value)
  recovery <- if (length(recovered)) recovered[1] else NA_integer_
  has_recovered <- !is.na(recovery)
  data.frame(Peak = daily$Date[peak], Trough = daily$Date[trough], Recovery = if (has_recovered) daily$Date[recovery] else blank, MaxDrawdown = depth, RecoveryStatus = if (has_recovered) "recovered" else "unrecovered", TroughToRecoveryDays = if (has_recovered) as.integer(daily$Date[recovery] - daily$Date[trough]) else NA_integer_, PeakToRecoveryDays = if (has_recovered) as.integer(daily$Date[recovery] - daily$Date[peak]) else NA_integer_, OngoingDays = if (has_recovered) 0L else as.integer(tail(daily$Date, 1) - daily$Date[peak]), PeakIsInitialCapital = initial_peak)
}
