# Run from the repository root: Rscript tests/r/test_core.R
if (file.exists("r/core.R")) source("r/core.R")
if (file.exists("r/market_data.R")) source("r/market_data.R")
if (file.exists("r/demo.R")) source("r/demo.R")
stopifnot("Native R core must be implemented" = exists("prepare_from_history_r"))

near <- function(actual, expected, tolerance = 1e-10) {
  stopifnot(isTRUE(all.equal(as.numeric(actual), as.numeric(expected), tolerance = tolerance, check.attributes = FALSE)))
}
fails <- function(expr, pattern) {
  message <- tryCatch({ force(expr); "" }, error = function(e) conditionMessage(e))
  stopifnot(nzchar(message), grepl(pattern, message, ignore.case = TRUE))
  invisible(message)
}

# Signals use prior actual month ends, strictly positive 12-month momentum.
days <- seq(as.Date("2019-12-01"), as.Date("2021-03-31"), by = "day")
days <- days[as.POSIXlt(days)$wday %in% 1:5]
month_number <- as.integer(format(days, "%Y")) * 12 + as.integer(format(days, "%m"))
history <- data.frame(Date = days, A = 100 + month_number - min(month_number), B = 100)
prepared <- prepare_from_history_r(history, c("A", "B"), "2021-01", "2021-03")
stopifnot(nrow(prepared$targets$M) == 3L, inherits(prepared$history$Date, "Date"))
near(prepared$targets$M[1, ], c(0.5, 0, 0.5))
near(prepared$targets$E[1, ], c(0.5, 0.5, 0))
stopifnot(prepared$signals$SignalDate[1] == as.Date("2020-12-31"),
          prepared$signals$ExecutionDate[1] == as.Date("2021-01-01"),
          identical(prepared$signals$Selected[1:2], c(TRUE, FALSE)))
prepared_date <- prepare_from_history_r(history, c("A", "B"), as.Date("2021-01-01"), as.Date("2021-03-31"))
near(prepared_date$targets$M, prepared$targets$M)
fails(prepare_from_history_r(history[history$Date >= as.Date("2020-01-01"), ], c("A", "B"), "2021-01", "2021-03"), "warmup")

# The old sleeve earns the execution close's move, then buys/sells pay fees.
prices <- data.frame(Date = as.Date(c("2020-01-02", "2020-01-03", "2020-02-03")), A = c(100, 110, 121), B = c(100, 100, 100))
weights <- rbind(c(A = 1, B = 0, Cash = 0), c(A = 0, B = 1, Cash = 0))
rownames(weights) <- as.character(prices$Date[c(1, 3)])
bt <- run_backtest_r(prices, weights, initial_capital = 10000, fee_bp = 10)
near(bt$daily$NAV[1], 10000 / 1.001)
near(bt$daily$NAV[2], bt$daily$NAV[1] * 1.1)
near(bt$daily$NAV[3], bt$daily$NAV[2] * 1.1 * 0.999 / 1.001)
near(sum(bt$trades$Cost), sum(bt$daily$Cost))
near(sum(bt$trades$Amount[bt$trades$Date == prices$Date[3]]) + bt$daily$Cost[3], 0)
near(bt$daily$Turnover[3], (bt$daily$NAV[2] * 1.1 + bt$daily$NAV[3]) / (bt$daily$NAV[2] * 1.1))
stopifnot(nrow(bt$holdings) == 9L, nrow(bt$allocations) == 6L)
compact <- run_backtest_r(prices, weights, initial_capital = 10000, fee_bp = 10, record_details = FALSE)
stopifnot(identical(compact$daily, bt$daily), nrow(compact$holdings) == 0L)
near(tapply(bt$holdings$Weight, bt$holdings$Date, sum), rep(1, 3))
near(summarize_r(bt)$TotalReturn, tail(bt$daily$NAV, 1) / 10000 - 1)
fails(run_backtest_r(prices, weights, fee_bp = 10000), "fee")
fails(run_backtest_r(prices, weights[2, , drop = FALSE]), "first")
bad_weights <- weights
rownames(bad_weights)[1] <- "2020-01-02T00:00:00"
fails(run_backtest_r(prices, bad_weights), "ISO")
near(summarize_r(bt)$Volatility, sd(bt$daily$DailyReturn[-1]) * sqrt(252))
near(summarize_r(bt)$CAGR, (tail(bt$daily$NAV, 1) / 10000) ^ (365.25 / as.numeric(tail(prices$Date, 1) - prices$Date[1])) - 1)

# Drawdown includes pre-fee cash and recovery is censored at the supplied end.
path <- function(nav, initial = 10000) list(daily = data.frame(Date = as.Date("2020-01-01") + seq_along(nav) - 1, NAV = nav, DailyReturn = c(nav[1] / initial - 1, nav[-1] / head(nav, -1) - 1)), initial_capital = initial)
event <- recovery_r(path(c(9900, 9800, 9900)))
near(event$MaxDrawdown, -0.02)
stopifnot(event$RecoveryStatus == "unrecovered", is.na(event$Recovery), event$OngoingDays == 2)
event <- recovery_r(path(c(10000, 10100, 10100, 9500, 10100)))
stopifnot(event$Peak == as.Date("2020-01-03"), event$Trough == as.Date("2020-01-04"), event$Recovery == as.Date("2020-01-05"), event$PeakToRecoveryDays == 2)
stopifnot(recovery_r(path(c(10000, 10100, 10200)))$RecoveryStatus == "no_drawdown")
near(summarize_r(path(c(20000, 21000, 22000), 20000))$TotalReturn, 0.1)

# Local CSV dates are literal ISO dates; duplicate or ragged prices cannot pass.
csv <- tempfile(fileext = ".csv")
writeLines(c("Date,Ticker,Adj Close", "2020-01-02T00:00:00,A,100"), csv)
fails(load_prices_r(csv, "A"), "YYYY-MM-DD")
writeLines(c("Date,Ticker,Adj Close", "2020-01-02,A,100", "2020-01-02,A,101"), csv)
fails(load_prices_r(csv, "A"), "duplicate")
writeLines(c("Date,Ticker,Adj Close", "2020-01-02,A,100,extra"), csv)
fails(load_prices_r(csv, "A"), "field")
connection <- file(csv, "wb")
writeBin(c(charToRaw("Date,Ticker,Adj Close\n2020-01-02,A,10"), as.raw(0), charToRaw("0\n")), connection)
close(connection)
fails(load_prices_r(csv, "A"), "NUL")

# Only required price months are validated; malformed dates still fail globally.
price_rows <- data.frame(Date = rep(history$Date, each = 2), Ticker = rep(c("A", "B"), nrow(history)), `Adj Close` = as.vector(t(as.matrix(history[c("A", "B")]))), check.names = FALSE)
price_rows <- rbind(price_rows, data.frame(Date = as.Date("2010-01-04"), Ticker = "A", `Adj Close` = -1, check.names = FALSE))
write.csv(price_rows, csv, row.names = FALSE)
filtered <- prepare_comparison_r(csv, c("A", "B"), "2021-01", "2021-03", verify_us_calendar = FALSE)
near(filtered$targets$M, prepared$targets$M)

# A midmonth listing makes that month's final session usable as the base.
sessions <- expected_sessions_r("2019-12", "2022-03", "r/data/us_sessions.csv")
observed <- list(A = sessions, B = sessions[sessions >= as.Date("2020-02-14")])
message <- fails(validate_session_coverage_r(observed, sessions, "2021-01", "2022-03"), "Earliest valid start.*2021-03")
missing_middle <- sessions[sessions != as.Date("2021-07-07")]
fails(validate_session_coverage_r(list(A = missing_middle), sessions, "2021-01", "2022-03"), "missing.*2021-07-07")

# Native Yahoo parsing verifies the actual adjusted field and listing metadata.
stamp <- as.numeric(as.POSIXct("2020-01-02 21:00:00", tz = "UTC"))
payload <- list(chart = list(result = list(list(meta = list(symbol = "A", instrumentType = "ETF", currency = "USD", exchangeName = "PCX", exchangeTimezoneName = "America/New_York", firstTradeDate = stamp), timestamp = list(stamp), indicators = list(adjclose = list(list(adjclose = list(100)))))), error = NULL))
raw <- jsonlite::toJSON(payload, auto_unbox = TRUE, null = "null")
parsed <- parse_yahoo_response_r(raw, "A", as.Date("2020-01-01"), as.Date("2020-02-01"))
near(parsed$rows$`Adj Close`, 100)
payload$chart$result[[1]]$meta$currency <- "EUR"
fails(parse_yahoo_response_r(jsonlite::toJSON(payload, auto_unbox = TRUE, null = "null"), "A", as.Date("2020-01-01"), as.Date("2020-02-01")), "USD")
payload$chart$result[[1]]$meta$currency <- "USD"
payload$chart$result[[1]]$meta$instrumentType <- "EQUITY"
fails(parse_yahoo_response_r(jsonlite::toJSON(payload, auto_unbox = TRUE, null = "null"), "A", as.Date("2020-01-01"), as.Date("2020-02-01")), "ETF")
payload$chart$result[[1]]$meta$instrumentType <- "ETF"
payload$chart$result[[1]]$meta$exchangeName <- "LSE"
fails(parse_yahoo_response_r(jsonlite::toJSON(payload, auto_unbox = TRUE, null = "null"), "A", as.Date("2020-01-01"), as.Date("2020-02-01")), "U.S. listing")
payload$chart$result[[1]]$meta$exchangeName <- "PCX"
payload$chart$result[[1]]$indicators$adjclose <- NULL
fails(parse_yahoo_response_r(jsonlite::toJSON(payload, auto_unbox = TRUE, null = "null"), "A", as.Date("2020-01-01"), as.Date("2020-02-01")), "actual adjusted close")
# A fresh nonexistent destination must reach calendar validation, not look occupied.
fails(download_data_r("SPY", "1988-01", "1988-12", tempfile("fresh-data-")), "calendar.*cover")

# Reproducible offline demo has enough full history for fresh 36/60-month runs.
demo_dir <- tempfile("native-r-demo-")
demo <- generate_demo_r(demo_dir)
demo2 <- generate_demo_r(tempfile("native-r-demo-"))
stopifnot(identical(readBin(demo$prices_path, "raw", file.info(demo$prices_path)$size), readBin(demo2$prices_path, "raw", file.info(demo2$prices_path)$size)))
demo_prepared <- prepare_comparison_r(demo$prices_path, demo$tickers, demo$start, demo$end, verify_us_calendar = FALSE)
stopifnot(nrow(demo_prepared$targets$E) >= 96, length(demo$tickers) == 3L)
unlink(c(csv, demo_dir, dirname(demo2$prices_path)), recursive = TRUE)
cat("Native R core tests passed.\n")
