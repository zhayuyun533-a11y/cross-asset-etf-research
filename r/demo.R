# Reproducible fictional prices. No downloads, randomness or source-time actions.

demo_spec_r <- function() {
  list(tickers = c("DEMOETF1", "DEMOETF2", "DEMOETF3"), start = "2017-01", end = "2025-12", input_kind = "synthetic")
}

write_demo_prices_r <- function(path) {
  spec <- demo_spec_r()
  days <- seq(as.Date("2015-12-01"), as.Date("2025-12-31"), by = "day")
  days <- days[as.POSIXlt(days)$wday %in% 1:5]
  years <- as.numeric(days - as.Date("2015-12-01")) / 365.25
  rows <- lapply(seq_along(spec$tickers), function(index) {
    i <- index - 1L
    price <- (70 + 8 * i) * exp((0.02 + 0.006 * i) * years + 0.30 * sin(2.5 * years + 1.8 * i) + 0.10 * cos(5.0 * years - 0.55 * i))
    data.frame(Date = days, Ticker = spec$tickers[index], `Adj Close` = round(price, 8), check.names = FALSE)
  })
  rows <- do.call(rbind, rows)
  rows <- rows[order(rows$Date, rows$Ticker), , drop = FALSE]
  lines <- paste(rows$Date, rows$Ticker, sprintf("%.8f", rows$`Adj Close`), sep = ",")
  if (file.exists(path)) stop("Demo price file already exists: ", path, call. = FALSE)
  writeLines(c("Date,Ticker,Adj Close", lines), path, useBytes = TRUE)
  invisible(path)
}

generate_demo_r <- function(directory) {
  if (file.exists(directory) || dir.exists(directory)) stop("Demo directory already exists: ", directory, call. = FALSE)
  if (!dir.create(directory, recursive = TRUE)) stop("Could not create demo directory: ", directory, call. = FALSE)
  complete <- FALSE
  on.exit(if (!complete) unlink(directory, recursive = TRUE), add = TRUE)
  path <- file.path(directory, "prices.csv")
  write_demo_prices_r(path)
  spec <- demo_spec_r()
  if (requireNamespace("jsonlite", quietly = TRUE) && requireNamespace("digest", quietly = TRUE)) {
    provenance <- list(schema_version = 1L, input_kind = "synthetic", source = list(provider = "Deterministic fictional native R demo", verification = "Fictional ETF symbols; no real exchange/listing claim"), requested = spec, normalized = list(path = "prices.csv", sha256 = digest::digest(file = path, algo = "sha256")), calendar = "Monday-Friday fictional sessions; US calendar verification intentionally disabled")
    jsonlite::write_json(provenance, file.path(directory, "provenance.json"), pretty = TRUE, auto_unbox = TRUE)
  }
  complete <- TRUE
  c(list(prices_path = normalizePath(path, mustWork = TRUE)), spec)
}
