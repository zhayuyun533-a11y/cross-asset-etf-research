# Native R entry points for historical ETF research.

etf_script_directory <- function() {
  frames <- sys.frames()
  files <- vapply(frames, function(frame) {
    if (is.null(frame$ofile)) "" else as.character(frame$ofile)
  }, character(1))
  source_files <- files[nzchar(files)]
  if (length(source_files)) return(dirname(normalizePath(tail(source_files, 1))))
  argument <- grep("^--file=", commandArgs(FALSE), value = TRUE)
  if (length(argument)) {
    # Rscript encodes spaces in its --file entry, including an absolute install path.
    entry <- gsub("~+~", " ", sub("^--file=", "", argument[1]), fixed = TRUE)
    return(dirname(normalizePath(entry, mustWork = TRUE)))
  }
  stop("Source r/run.R or execute it with Rscript.", call. = FALSE)
}

.etf_r_directory <- etf_script_directory()
options(etf.r.directory = .etf_r_directory)

etf_require_packages <- function(packages) {
  missing <- packages[!vapply(packages, requireNamespace, logical(1), quietly = TRUE)]
  if (length(missing)) {
    setup <- encodeString(file.path(.etf_r_directory, "setup.R"), quote = '"')
    stop(paste0("Install the R dependencies with source(", setup, "). Missing ", paste(missing, collapse = ", ")), call. = FALSE)
  }
}

etf_parse_options <- function(arguments, allowed) {
  options <- list()
  index <- 1L
  while (index <= length(arguments)) {
    key <- arguments[index]
    if (!startsWith(key, "--") || !substring(key, 3) %in% allowed) {
      stop(paste("Unknown option", key), call. = FALSE)
    }
    name <- substring(key, 3)
    if (!is.null(options[[name]])) stop(paste("Duplicate option", key), call. = FALSE)
    index <- index + 1L
    first <- index
    while (index <= length(arguments) && !startsWith(arguments[index], "--")) index <- index + 1L
    if (first == index) stop(paste("Missing value for", key), call. = FALSE)
    values <- arguments[first:(index - 1L)]
    if (name != "tickers" && length(values) != 1L) stop(paste("Provide one value for", key), call. = FALSE)
    options[[name]] <- values
  }
  options
}

etf_option <- function(options, name, default = NULL) {
  value <- options[[name]]
  if (is.null(value)) value <- default
  if (is.null(value)) stop(paste("Required option --", name, sep = ""), call. = FALSE)
  value
}

etf_number <- function(value, label, lower, upper = Inf) {
  parsed <- suppressWarnings(as.numeric(value))
  if (length(parsed) != 1L || !is.finite(parsed) || parsed < lower || parsed >= upper) {
    stop(paste(label, "must be finite, at least", lower, "and less than", upper), call. = FALSE)
  }
  parsed
}

etf_load_modules <- function() {
  etf_require_packages(c("jsonlite", "digest"))
  for (filename in c("core.R", "market_data.R", "demo.R", "analysis.R")) {
    source(file.path(.etf_r_directory, filename), local = .GlobalEnv)
  }
}

etf_provenance_source <- function(provenance, tickers, input_kind) {
  source <- provenance$source
  if (is.null(source)) source <- list(provider = "User-supplied adjusted-close CSV")
  if (!is.list(source)) stop("Price provenance source must be an object.", call. = FALSE)
  # These are the same Yahoo U.S. exchange codes accepted by market_data.R.
  allowed <- list(currency = "USD", exchange = c("ASE", "BTS", "NAS", "NGM", "NCM", "NMS", "NYQ", "PCX"), instrument_type = "ETF")
  aliases <- list(currency = "currency", exchange = c("exchange", "exchangeName"), instrument_type = c("instrument_type", "instrumentType"))
  check <- function(record, label) {
    if (!is.list(record)) stop(paste(label, "metadata must be an object."), call. = FALSE)
    complete <- vapply(names(allowed), function(field) {
      present <- FALSE
      for (name in aliases[[field]]) {
        value <- record[[name]]
        if (is.null(value) || identical(value, "")) next
        requirement <- switch(field, currency = "USD", exchange = "a supported U.S.-listed exchange", instrument_type = "ETF")
        if (!is.character(value) || length(value) != 1L || is.na(value) || !toupper(trimws(value)) %in% allowed[[field]])
          stop(paste0(label, ": ", name, " must be ", requirement, "."), call. = FALSE)
        present <- TRUE
      }
      present
    }, logical(1))
    all(complete)
  }
  check(source, "Price provenance source")
  # Scope claims can also appear at the provenance root, applying to the whole CSV.
  if (!is.null(provenance)) check(provenance, "Price provenance")
  verified <- setNames(rep(FALSE, length(tickers)), tickers)
  for (record in provenance$raw_files) {
    if (!is.list(record)) stop("Price provenance raw_files entries must be objects.", call. = FALSE)
    ticker <- record[["ticker"]]
    if (is.null(ticker)) next
    if (!is.character(ticker) || length(ticker) != 1L || is.na(ticker))
      stop("Price provenance raw_files ticker must be a single ETF symbol.", call. = FALSE)
    ticker <- toupper(trimws(ticker))
    if (!grepl("^[A-Z][A-Z0-9.-]{0,19}$", ticker))
      stop("Price provenance raw_files ticker must be a valid ETF symbol.", call. = FALSE)
    if (ticker %in% tickers) {
      complete <- check(record, paste("Price provenance", ticker))
      verified[[ticker]] <- verified[[ticker]] || complete
    }
  }
  if (input_kind == "historical" && !all(verified)) {
    if (!is.null(source$verification)) source$declared_verification <- source$verification
    source$verification <- paste0("Unverified: ETF, USD and U.S.-listed exchange metadata is incomplete for ", paste(names(verified)[!verified], collapse = ", "), ". Source documentation is still required.")
  } else if (input_kind == "historical" && is.null(source$verification)) {
    source$verification <- "ETF, USD and U.S.-listed exchange scope checked against supplied per-ticker metadata."
  }
  source
}

etf_write_research <- function(prepared, output, tickers, start, end, input_kind,
                               capital, fee_bp, prices_path, provenance_path = NULL) {
  output <- path.expand(output)
  if (file.exists(output) || dir.exists(output)) stop(paste("Output directory already exists:", output), call. = FALSE)
  parent <- dirname(output)
  dir.create(parent, recursive = TRUE, showWarnings = FALSE)
  stage <- tempfile(".etf-r-", tmpdir = parent)
  dir.create(stage)
  on.exit(unlink(stage, recursive = TRUE), add = TRUE)

  fingerprint <- digest::digest(file = prices_path, algo = "sha256")
  provenance <- NULL
  if (!is.null(provenance_path)) {
    provenance <- jsonlite::fromJSON(provenance_path, simplifyVector = FALSE)
    source_hash <- provenance$normalized$sha256
    if (is.null(source_hash) || !identical(source_hash, fingerprint)) stop("Price provenance does not match the frozen CSV hash.", call. = FALSE)
    if (!identical(provenance$input_kind, input_kind)) stop("Price provenance conflicts with input kind.", call. = FALSE)
    if (!all(tickers %in% unlist(provenance$requested$tickers))) stop("Price provenance does not cover selected ETFs.", call. = FALSE)
  }
  source <- etf_provenance_source(provenance, tickers, input_kind)

  results <- lapply(prepared$targets, function(weights) run_backtest_r(prepared$prices, weights, capital, fee_bp))
  tables <- analyze_research_r(prepared, results, tickers, start, end, fee_bp, c(36L, 60L), capital)
  rates <- sort(unique(c(0, 5, 10, 20, fee_bp)))
  fee_rows <- list()
  for (rate in rates) {
    for (strategy in names(prepared$targets)) {
      result <- if (rate == fee_bp) results[[strategy]] else run_backtest_r(prepared$prices, prepared$targets[[strategy]], capital, rate, record_details = FALSE)
      metrics <- summarize_r(result)
      event <- recovery_r(result)
      fee_rows[[length(fee_rows) + 1L]] <- cbind(
        data.frame(Strategy = strategy, FeeBP = rate), metrics,
        event[, setdiff(names(event), names(metrics)), drop = FALSE],
        data.frame(TotalFees = sum(result$daily$Cost))
      )
    }
  }
  tables$fee_tables <- do.call(rbind, fee_rows)
  tables$signals <- prepared$signals
  tables$trade_summary <- do.call(rbind, lapply(names(results), function(strategy) {
    rows <- results[[strategy]]$trades
    cbind(data.frame(Strategy = rep(strategy, nrow(rows))), rows)
  }))
  if (!identical(digest::digest(file = prices_path, algo = "sha256"), fingerprint)) stop("Input changed during the run. Use a stable snapshot.", call. = FALSE)
  for (name in names(tables)) write.csv(tables[[name]], file.path(stage, paste0(name, ".csv")), row.names = FALSE, na = "")
  dir.create(file.path(stage, "_inputs"))
  if (!file.copy(prices_path, file.path(stage, "_inputs/prices.csv"))) stop("Could not retain the frozen input.", call. = FALSE)
  if (!is.null(provenance_path)) file.copy(provenance_path, file.path(stage, "_inputs/provenance.json"))
  manifest <- list(
    schema_version = 1, software_version = "0.5.1", engine = "native-R", input_kind = input_kind,
    currency = "USD", tickers = unname(as.list(tickers)), requested_start = start, requested_end = end,
    first_close = as.character(min(prepared$prices$Date)), last_close = as.character(max(prepared$prices$Date)),
    initial_capital = capital, fee_bp = fee_bp, fee_scenarios_bp = rates,
    cash_interest = 0, lookback_months = 12, momentum_threshold = 0,
    price_sha256 = fingerprint,
    inputs = list(prices = "_inputs/prices.csv", provenance = if (is.null(provenance_path)) NULL else "_inputs/provenance.json"),
    source = source,
    retrieved_at = if (is.null(provenance)) NULL else provenance$retrieved_at,
    calendar = if (input_kind == "historical") jsonlite::fromJSON(file.path(.etf_r_directory, "data/calendar-source.json"), simplifyVector = FALSE) else list(name = "synthetic weekdays"),
    rules = list(signal = "Previous month-end adjusted close vs 12 months earlier; strictly positive retains 1/N.",
                 execution = "First common session close; old holdings earn the execution-day move.",
                 fees = "Buy and sell notional, post-fee target portfolio value.",
                 valuation = "Final close mark to market; no terminal liquidation fee.",
                 annualization = "Elapsed calendar days / 365.25; volatility sample SD times sqrt(252), excluding first fee-only return.",
                 rolling = "Independent fresh-cash starts, 36/60 calendar months, complete windows only; recovery censored at window end."),
    R_version = as.character(getRversion()),
    packages = as.list(vapply(c("jsonlite", "digest"), function(package) as.character(utils::packageVersion(package)), character(1))),
    table_files = paste0(names(tables), ".csv")
  )
  jsonlite::write_json(manifest, file.path(stage, "manifest.json"), auto_unbox = TRUE, pretty = TRUE, null = "null", digits = 16)
  if (!file.rename(stage, output)) stop("Could not atomically publish the output directory.", call. = FALSE)
  cat("Native R research saved to", normalizePath(output), "\n")
  print(tables$summary, row.names = FALSE)
  invisible(list(tables = tables, manifest = manifest))
}

etf_render_report <- function(run_directory, output, stata_directory = NULL, exposure_directory = NULL) {
  quarto <- Sys.which("quarto")
  if (!nzchar(quarto)) stop("Install Quarto and make the quarto command available to render HTML.", call. = FALSE)
  run_directory <- normalizePath(run_directory, mustWork = TRUE)
  if (!file.exists(file.path(run_directory, "manifest.json"))) stop("Run directory needs manifest.json.", call. = FALSE)
  output <- path.expand(output)
  if (file.exists(output)) stop(paste("Report already exists:", output), call. = FALSE)
  dir.create(dirname(output), recursive = TRUE, showWarnings = FALSE)
  stage <- tempfile("etf-report-")
  dir.create(stage)
  on.exit(unlink(stage, recursive = TRUE), add = TRUE)
  for (name in c("report.qmd", "report.css", "exposure-report.qmd")) file.copy(file.path(.etf_r_directory, name), stage)
  if (!is.null(stata_directory)) stata_directory <- normalizePath(stata_directory, mustWork = TRUE)
  if (!is.null(exposure_directory)) exposure_directory <- normalizePath(exposure_directory, mustWork = TRUE)
  old <- getwd()
  on.exit(setwd(old), add = TRUE)
  setwd(stage)
  parameters <- c("-P", shQuote(paste0("run_dir:", run_directory)))
  if (!is.null(stata_directory)) {
    parameters <- c(parameters, "-P", shQuote(paste0("stata_dir:", stata_directory)))
  }
  if (!is.null(exposure_directory)) parameters <- c(parameters, "-P", shQuote(paste0("exposure_dir:", exposure_directory)))
  status <- system2(quarto, c("render", "report.qmd", "--to", "html", parameters, "--output", "report.html"))
  setwd(old)
  if (status != 0L || !file.exists(file.path(stage, "report.html"))) stop("Quarto report rendering failed.", call. = FALSE)
  if (!file.copy(file.path(stage, "report.html"), output)) stop("Could not copy the rendered report.", call. = FALSE)
  cat("HTML report saved to", normalizePath(output), "\n")
}

etf_main <- function(arguments = commandArgs(TRUE)) {
  if (!length(arguments) || arguments[1] %in% c("--help", "-h", "help")) {
    cat("Native R ETF research\n",
        "  demo --output-dir PATH [--initial-capital 10000] [--fee-bp 10]\n",
        "  download --tickers SPY IEF GLD --start YYYY-MM --end YYYY-MM --output-dir PATH\n",
        "  compare --prices FILE --tickers SPY IEF GLD --start YYYY-MM --end YYYY-MM --input-kind historical --output-dir PATH [--provenance FILE] [--initial-capital 10000] [--fee-bp 10]\n",
        "  exposure --run-dir PATH --output-dir PATH [--macro-dir PATH] [--proxy-prices CSV --proxy-provenance JSON] [--asset-map CSV]\n",
        "  macro-download --start YYYY-MM --end YYYY-MM --output-dir PATH [--allow-known-cpi-gap yes]\n",
        "  report --run-dir PATH --output report.html [--stata-dir PATH] [--exposure-dir PATH]\n", sep = "")
    return(invisible(NULL))
  }
  command <- arguments[1]
  allowed <- switch(command,
    demo = c("output-dir", "initial-capital", "fee-bp"),
    compare = c("prices", "provenance", "tickers", "start", "end", "input-kind", "output-dir", "initial-capital", "fee-bp"),
    download = c("tickers", "start", "end", "output-dir"),
    exposure = c("run-dir", "output-dir", "macro-dir", "proxy-prices", "proxy-provenance", "asset-map"),
    `macro-download` = c("start", "end", "output-dir", "allow-known-cpi-gap"),
    report = c("run-dir", "output", "stata-dir", "exposure-dir"),
    stop(paste("Unknown command", command), call. = FALSE))
  options <- etf_parse_options(arguments[-1], allowed)
  if (command == "report") {
    etf_render_report(etf_option(options, "run-dir"), etf_option(options, "output", "report.html"), options[["stata-dir"]], options[["exposure-dir"]])
    return(invisible(NULL))
  }
  etf_load_modules()
  output <- etf_option(options, "output-dir")
  if (file.exists(output)) stop(paste("Output directory already exists:", output), call. = FALSE)
  if (command == "macro-download") {
    source(file.path(.etf_r_directory, "macro_data.R"), local = .GlobalEnv)
    gap <- etf_option(options, "allow-known-cpi-gap", "no")
    if (!gap %in% c("yes", "no")) stop("--allow-known-cpi-gap must be yes or no.", call. = FALSE)
    download_macro_snapshot_r(etf_option(options, "start"), etf_option(options, "end"), output,
      allow_known_cpi_gap = identical(gap, "yes"))
    return(invisible(NULL))
  }
  if (command == "exposure") {
    source(file.path(.etf_r_directory, "exposure_run.R"), local = .GlobalEnv)
    etf_write_exposure(etf_option(options, "run-dir"), output, options[["macro-dir"]],
      options[["proxy-prices"]], options[["proxy-provenance"]], options[["asset-map"]])
    return(invisible(NULL))
  }
  if (command == "download") {
    download_data_r(etf_option(options, "tickers"), etf_option(options, "start"), etf_option(options, "end"), output,
      calendar_path = file.path(.etf_r_directory, "data/us_sessions.csv"))
    return(invisible(NULL))
  }
  capital <- etf_number(etf_option(options, "initial-capital", "10000"), "Initial capital", .Machine$double.eps)
  fee <- etf_number(etf_option(options, "fee-bp", "10"), "Fee basis points", 0, 10000)
  if (command == "demo") {
    source_directory <- tempfile("etf-synthetic-")
    on.exit(unlink(source_directory, recursive = TRUE), add = TRUE)
    demo <- generate_demo_r(source_directory)
    prices <- demo$prices_path
    tickers <- demo$tickers
    start <- demo$start
    end <- demo$end
    kind <- "synthetic"
    provenance <- file.path(source_directory, "provenance.json")
  } else {
    prices <- etf_option(options, "prices")
    tickers <- toupper(etf_option(options, "tickers"))
    start <- etf_option(options, "start")
    end <- etf_option(options, "end")
    kind <- etf_option(options, "input-kind", "historical")
    provenance <- options$provenance
  }
  if (!kind %in% c("historical", "synthetic")) stop("Input kind must be historical or synthetic.", call. = FALSE)
  prepared <- prepare_comparison_r(prices, tickers, start, end, verify_us_calendar = kind == "historical",
    calendar_path = file.path(.etf_r_directory, "data/us_sessions.csv"))
  etf_write_research(prepared, output, tickers, start, end, kind, capital, fee, prices, provenance)
}

if (sys.nframe() == 0L) {
  tryCatch(etf_main(), error = function(error) {
    cat("ETF R research:", conditionMessage(error), "\n", file = stderr())
    quit(status = 1L)
  })
}
