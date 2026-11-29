# Yahoo adjusted-close ingestion and frozen XNYS session checks, all native R.

default_calendar_path_r <- local({
  source_file <- tryCatch(sys.frame(1)$ofile, error = function(e) NULL)
  bundled <- if (length(source_file)) file.path(dirname(normalizePath(source_file, mustWork = FALSE)), "data", "us_sessions.csv") else NULL
  function() {
    candidates <- c(bundled, file.path("r", "data", "us_sessions.csv"), file.path("data", "us_sessions.csv"))
    found <- candidates[file.exists(candidates)]
    if (!length(found)) stop("Cannot locate r/data/us_sessions.csv; provide calendar_path", call. = FALSE)
    found[1]
  }
})

expected_sessions_r <- function(warmup_month, end, calendar_path = NULL) {
  warmup_month <- parse_month_r(warmup_month, "warmup month")
  end <- parse_month_r(end, "end")
  if (is.null(calendar_path)) calendar_path <- default_calendar_path_r()
  calendar <- read.csv(calendar_path, stringsAsFactors = FALSE)
  if (!identical(names(calendar), "Date")) stop("Trading calendar needs a Date column", call. = FALSE)
  dates <- suppressWarnings(as.Date(calendar$Date, format = "%Y-%m-%d"))
  if (!length(dates) || anyNA(dates) || anyDuplicated(dates) || is.unsorted(dates, strictly = TRUE)) stop("Invalid trading calendar dates", call. = FALSE)
  last_day <- shift_month_r(end, 1L) - 1L
  if (warmup_month < as.Date(format(min(dates), "%Y-%m-01")) || last_day > max(dates))
    stop("Bundled XNYS calendar does not cover ", format(warmup_month, "%Y-%m"), " through ", format(end, "%Y-%m"), "; provide an updated calendar_path", call. = FALSE)
  first_month <- dates[format(dates, "%Y-%m") == format(warmup_month, "%Y-%m")]
  if (!length(first_month)) stop("No XNYS month-end session for warmup month", call. = FALSE)
  dates[dates >= tail(first_month, 1L) & dates <= last_day]
}

validate_session_coverage_r <- function(observed, sessions, start, end, first_trade_dates = NULL) {
  start <- parse_month_r(start)
  end <- parse_month_r(end)
  issues <- character()
  last_missing <- as.Date(NA_character_)
  has_extra <- FALSE
  for (ticker in names(observed)) {
    dates <- observed[[ticker]]
    missing <- sessions[!sessions %in% dates]
    extra <- dates[dates >= sessions[1] & !dates %in% sessions]
    if (length(extra)) {
      has_extra <- TRUE
      issues <- c(issues, paste0(ticker, ": date(s) outside the XNYS trading calendar (", paste(head(extra, 5L), collapse = ", "), ")"))
    }
    if (length(missing)) {
      last_missing <- max(c(last_missing, missing), na.rm = TRUE)
      positions <- match(missing, sessions)
      groups <- cumsum(c(TRUE, diff(positions) != 1L))
      intervals <- vapply(split(as.character(missing), groups), function(days) if (length(days) == 1L) days else paste(days[1], tail(days, 1), sep = " to "), character(1))
      listing <- if (!is.null(first_trade_dates[[ticker]])) paste0("; provider first trade date ", first_trade_dates[[ticker]]) else ""
      issues <- c(issues, paste0(ticker, ": missing ", length(missing), " required session(s) (", paste(head(intervals, 8L), collapse = ", "), if (length(intervals) > 8L) ", ..." else "", ")", listing))
    }
  }
  if (!length(issues)) return(invisible(TRUE))
  message <- paste0("Incomplete or inconsistent adjusted-close calendar coverage. ", paste(issues, collapse = ". "), ".")
  if (has_extra) stop(message, call. = FALSE)
  month_ends <- sessions[!duplicated(format(sessions, "%Y-%m"), fromLast = TRUE)]
  clean <- month_ends[month_ends > last_missing]
  if (length(clean)) {
    candidate <- shift_month_r(as.Date(format(clean[1], "%Y-%m-01")), 13L)
    if (candidate <= end && sum(sessions >= candidate) >= 3L)
      stop(message, " The requested window from ", format(start, "%Y-%m"), " needs complete 12-month signal history and prices through the end. Earliest valid start keeping all tickers and end ", format(end, "%Y-%m"), ": ", format(candidate, "%Y-%m"), ". Change start explicitly to use that period.", call. = FALSE)
  }
  stop(message, " No valid later start keeping all tickers and end ", format(end, "%Y-%m"), " has both a usable 12-month signal and complete coverage.", call. = FALSE)
}

parse_yahoo_response_r <- function(raw, ticker, first_date, end_exclusive) {
  if (!requireNamespace("jsonlite", quietly = TRUE)) stop("Install the R package jsonlite to read Yahoo responses", call. = FALSE)
  payload <- tryCatch(jsonlite::fromJSON(raw, simplifyVector = FALSE), error = function(e) stop(ticker, ": malformed provider JSON: ", conditionMessage(e), call. = FALSE))
  chart <- payload$chart
  if (is.null(chart) || !is.null(chart$error)) stop(ticker, ": provider chart error or missing result", call. = FALSE)
  if (!is.list(chart$result) || length(chart$result) != 1L) stop(ticker, ": provider must return exactly one chart result", call. = FALSE)
  result <- chart$result[[1]]
  meta <- result$meta
  if (!identical(meta$symbol, ticker)) stop(ticker, ": provider symbol mismatch", call. = FALSE)
  if (!identical(meta$instrumentType, "ETF")) stop(ticker, ": provider instrumentType must be ETF", call. = FALSE)
  if (!identical(meta$currency, "USD")) stop(ticker, ": currency must be USD", call. = FALSE)
  if (!is.character(meta$exchangeName) || length(meta$exchangeName) != 1L || !meta$exchangeName %in% c("ASE", "BTS", "NAS", "NGM", "NCM", "NMS", "NYQ", "PCX"))
    stop(ticker, ": U.S. listing could not be verified from exchangeName", call. = FALSE)
  timezone <- meta$exchangeTimezoneName
  scalar_number <- function(x) is.numeric(x) && length(x) == 1L && is.finite(x)
  if (!is.character(timezone) || length(timezone) != 1L || !timezone %in% OlsonNames() || !scalar_number(meta$firstTradeDate) || meta$firstTradeDate <= 0 || meta$firstTradeDate != floor(meta$firstTradeDate))
    stop(ticker, ": invalid exchange timezone or firstTradeDate", call. = FALSE)
  stamp_to_date <- function(x) as.Date(format(as.POSIXct(x, origin = "1970-01-01", tz = "UTC"), tz = timezone, format = "%Y-%m-%d"))
  first_trade_date <- stamp_to_date(meta$firstTradeDate)
  adjusted <- result$indicators$adjclose
  if (!is.list(adjusted) || length(adjusted) != 1L || is.null(adjusted[[1]]$adjclose)) stop(ticker, ": actual adjusted close field is missing or malformed", call. = FALSE)
  stamps <- result$timestamp
  values <- adjusted[[1]]$adjclose
  if (!is.list(stamps) || !length(stamps) || !is.list(values) || length(stamps) != length(values)) stop(ticker, ": timestamps and adjusted close values must be nonempty equal-length arrays", call. = FALSE)
  if (any(!vapply(stamps, function(x) scalar_number(x) && x == floor(x), logical(1)))) stop(ticker, ": invalid daily timestamp", call. = FALSE)
  dates <- stamp_to_date(unlist(stamps, use.names = FALSE))
  if (anyNA(dates)) stop(ticker, ": invalid exchange-local date", call. = FALSE)
  keep <- dates >= as.Date(first_date) & dates < as.Date(end_exclusive)
  dates <- dates[keep]
  values <- values[keep]
  if (anyDuplicated(dates)) stop(ticker, ": duplicate exchange-local trading date", call. = FALSE)
  if (any(!vapply(values, function(x) scalar_number(x) && x > 0, logical(1)))) stop(ticker, ": adjusted close must be finite and strictly positive", call. = FALSE)
  rows <- data.frame(Date = dates, Ticker = rep(ticker, length(dates)), `Adj Close` = as.numeric(unlist(values, use.names = FALSE)), check.names = FALSE)
  rows <- rows[order(rows$Date), , drop = FALSE]
  metadata <- list(currency = meta$currency, exchange = meta$exchangeName, exchange_timezone = timezone, instrument_type = meta$instrumentType, provider_symbol = meta$symbol, first_trade_timestamp = meta$firstTradeDate, first_trade_date = as.character(first_trade_date), coverage = list(first_date = if (nrow(rows)) as.character(rows$Date[1]) else NULL, last_date = if (nrow(rows)) as.character(tail(rows$Date, 1)) else NULL, observations = nrow(rows)))
  list(rows = rows, metadata = metadata)
}

write_price_csv_r <- function(rows, path) {
  rows <- rows[order(rows$Date, rows$Ticker), , drop = FALSE]
  lines <- paste(as.character(rows$Date), rows$Ticker, sprintf("%.17g", rows$`Adj Close`), sep = ",")
  writeLines(c("Date,Ticker,Adj Close", lines), path, useBytes = TRUE)
  invisible(path)
}

download_data_r <- function(tickers, start, end, output_dir, calendar_path = NULL) {
  if (!requireNamespace("jsonlite", quietly = TRUE) || !requireNamespace("digest", quietly = TRUE)) stop("Install R packages jsonlite and digest before downloading data", call. = FALSE)
  tickers <- toupper(tickers)
  validate_tickers_r(tickers)
  if (any(!grepl("^[A-Z][A-Z0-9.-]{0,19}$", tickers))) stop("Tickers must use ETF symbols with letters, digits, dots or hyphens", call. = FALSE)
  start <- parse_month_r(start, "start")
  end <- parse_month_r(end, "end")
  if (start > end) stop("start must be no later than end", call. = FALSE)
  link <- Sys.readlink(output_dir)
  if (file.exists(output_dir) || dir.exists(output_dir) || (!is.na(link) && nzchar(link))) stop("Output directory already exists: ", output_dir, call. = FALSE)
  sessions <- expected_sessions_r(shift_month_r(start, -13L), end, calendar_path)
  first_date <- sessions[1]
  end_exclusive <- shift_month_r(end, 1L)
  timestamp <- function(day) as.numeric(as.POSIXct(day, tz = "UTC"))
  query <- paste0("period1=", sprintf("%.0f", timestamp(first_date)), "&period2=", sprintf("%.0f", timestamp(end_exclusive)), "&interval=1d&includeAdjustedClose=true")
  parent <- dirname(path.expand(output_dir))
  dir.create(parent, recursive = TRUE, showWarnings = FALSE)
  stage <- tempfile(".etf-data-", tmpdir = parent)
  dir.create(file.path(stage, "raw"), recursive = TRUE)
  on.exit(unlink(stage, recursive = TRUE), add = TRUE)
  previous_timeout <- getOption("timeout")
  options(timeout = max(30L, previous_timeout))
  on.exit(options(timeout = previous_timeout), add = TRUE)
  downloads <- setNames(vector("list", length(tickers)), tickers)
  for (ticker in tickers) {
    url <- paste0("https://query1.finance.yahoo.com/v8/finance/chart/", ticker, "?", query)
    raw_path <- file.path(stage, "raw", paste0(ticker, ".json"))
    tryCatch({
      status <- suppressWarnings(utils::download.file(url, raw_path, method = "libcurl", mode = "wb", quiet = TRUE, headers = c("User-Agent" = "Mozilla/5.0 (compatible; native-r-etf-research/1.0)", "Accept" = "application/json")))
      if (status != 0L) stop("download status ", status)
    }, error = function(e) stop(ticker, ": Yahoo Finance download failed: ", conditionMessage(e), call. = FALSE))
    raw <- readBin(raw_path, "raw", n = file.info(raw_path)$size)
    parsed <- parse_yahoo_response_r(rawToChar(raw), ticker, first_date, end_exclusive)
    parsed$metadata <- c(parsed$metadata, list(ticker = ticker, path = paste0("raw/", ticker, ".json"), sha256 = digest::digest(raw, algo = "sha256", serialize = FALSE), request_url = url, retrieved_at = format(Sys.time(), "%Y-%m-%dT%H:%M:%SZ", tz = "UTC")))
    downloads[[ticker]] <- parsed
  }
  validate_session_coverage_r(lapply(downloads, function(x) x$rows$Date), sessions, start, end, lapply(downloads, function(x) x$metadata$first_trade_date))
  rows <- do.call(rbind, lapply(downloads, function(x) x$rows))
  prices_path <- file.path(stage, "prices.csv")
  write_price_csv_r(rows, prices_path)
  provenance <- list(schema_version = 1L, input_kind = "historical", source = list(provider = "Yahoo Finance", endpoint = "chart", interval = "1d", price_field = "indicators.adjclose[0].adjclose", verification = "ETF, USD and US-listed exchange verified from provider metadata"), retrieved_at = format(Sys.time(), "%Y-%m-%dT%H:%M:%SZ", tz = "UTC"), requested = list(tickers = tickers, start = format(start, "%Y-%m"), end = format(end, "%Y-%m"), warmup_start = format(shift_month_r(start, -13L), "%Y-%m")), normalized = list(path = "prices.csv", columns = c("Date", "Ticker", "Adj Close"), sha256 = digest::digest(file = prices_path, algo = "sha256")), trading_calendar = list(name = "XNYS", version = "exchange_calendars 4.13.2 frozen 1990-2026"), raw_files = unname(lapply(downloads[sort(tickers)], function(x) x$metadata)), transformations = c("Read actual provider adjusted closes; never substitute ordinary close.", "Convert timestamps to exchange-local calendar dates.", "Require every frozen XNYS session; no forward fill or deletion of null prices.", "Sort CSV by Date then Ticker and preserve raw response bytes unchanged."))
  jsonlite::write_json(provenance, file.path(stage, "provenance.json"), pretty = TRUE, auto_unbox = TRUE, null = "null")
  # Atomic directory rename prevents exposing a partially completed download.
  if (file.exists(output_dir) || dir.exists(output_dir) || !file.rename(stage, path.expand(output_dir))) stop("Could not create fresh output directory: ", output_dir, call. = FALSE)
  normalizePath(output_dir, mustWork = TRUE)
}
