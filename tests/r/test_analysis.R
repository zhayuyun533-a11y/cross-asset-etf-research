# Run from the repository root: Rscript tests/r/test_analysis.R
# These assertions catch loss of first-entry fees, arithmetic period aggregation,
# peak-tie mistakes, forward-looking recovery, and sliced rolling entry paths.
if (file.exists("r/core.R")) source("r/core.R")
if (file.exists("r/analysis.R")) source("r/analysis.R")
check <- function(ok, message) if (!isTRUE(ok)) stop(message, call. = FALSE)
near <- function(actual, expected, tolerance = 1e-10) {
  check(length(actual) == length(expected) && all(abs(actual - expected) < tolerance),
        sprintf("Expected %s; got %s", paste(expected, collapse=","), paste(actual, collapse=",")))
}
check(exists("period_returns_r", mode = "function"), "Missing period_returns_r: analysis must preserve initial fees")

fixture <- list(initial_capital = 100,
  daily = data.frame(Date = as.Date(c("2020-12-30", "2020-12-31", "2021-01-04", "2021-01-29")),
                     NAV = c(99, 108.9, 98.01, 117.612)))
monthly <- period_returns_r(fixture, "month")
near(monthly$Return, c(.089, .08))
annual <- period_returns_r(fixture, "year")
near(annual$Return, c(.089, .08))
near(prod(1 + monthly$Return) - 1, .17612)

episode_fixture <- list(initial_capital = 100,
  daily = data.frame(Date = as.Date("2020-01-01") + 0:6,
                     NAV = c(100, 100, 90, 90, 100, 95, 96)))
episodes <- drawdown_episodes_r(episode_fixture)
check(nrow(episodes) == 2, "Recovered and open drawdowns must be separate episodes")
check(episodes$Peak[1] == as.Date("2020-01-02"), "Repeated high uses the last peak before the first deepest trough")
check(episodes$Trough[1] == as.Date("2020-01-03"), "A repeated deepest trough uses its first occurrence")
check(episodes$Recovery[1] == as.Date("2020-01-05"), "Recovery occurs on the first return to the prior high")
check(episodes$RecoveryStatus[2] == "unrecovered" && is.na(episodes$Recovery[2]),
      "An open episode must not borrow future observations")
near(episodes$MaxDrawdown, c(-.1, -.05))
near(episodes$DrawdownAmount, c(10, 5))
near(episodes$OngoingDays[2], 2)
fee_episode <- drawdown_episodes_r(list(initial_capital=100,
  daily=data.frame(Date=as.Date(c("2020-01-01", "2020-01-02")), NAV=c(99,100))))
near(fee_episode$MaxDrawdown, -.01)
check(nrow(drawdown_episodes_r(list(initial_capital=100,
  daily=data.frame(Date=as.Date("2020-01-01")+0:1, NAV=c(100,101))))) == 0,
  "A monotonic path has no drawdown episode")

check(exists("prepare_from_history_r", mode="function"), "Native R core is required for rolling tests")
dates <- seq(as.Date("2017-11-01"), as.Date("2022-12-30"), by="day")
dates <- dates[as.POSIXlt(dates)$wday %in% 1:5]
history <- data.frame(Date=dates, A=100, B=100)
prepared <- prepare_from_history_r(history, c("A", "B"), "2019-01", "2022-12")
results <- lapply(prepared$targets, function(w) run_backtest_r(prepared$prices,w,100,10))
out <- analyze_research_r(prepared, results, c("A","B"), "2019-01", "2022-12", 10,
                          horizons=c(36L,60L), initial_capital=100)
expected_tables <- c("summary","portfolio_daily","monthly_returns","annual_returns","rolling_windows",
                     "rolling_comparison","rolling_outcomes","rolling_tradeoffs","drawdown_episodes","recovery",
                     "allocation_summary","target_allocations","trade_statistics","etf_annual_returns",
                     "etf_max_drawdown","etf_correlations","etf_selection_rates")
check(all(expected_tables %in% names(out)), "Every documented output table must be returned")
check(nrow(out$rolling_windows) == 26, "48 run months have 13 independent paired 36-month entries and no 60-month entry")
check(all(out$rolling_windows$HorizonMonths == 36), "Incomplete 60-month cohorts must be excluded")
near(out$rolling_windows$TotalReturn[out$rolling_windows$Strategy=="E"], rep(1/1.001-1,13))
near(out$rolling_windows$TotalReturn[out$rolling_windows$Strategy=="M"], rep(0,13))
check(all(out$rolling_windows$RecoveryStatus[out$rolling_windows$Strategy=="E"] == "unrecovered"),
      "Each fresh invested cohort includes its own first fee and stays censored")
check(all(is.na(out$rolling_windows$Recovery[out$rolling_windows$Strategy=="E"])),
      "Cohort recovery cannot inspect beyond its own end")
check(nrow(out$rolling_comparison)==13 && out$rolling_outcomes$Windows[1]==13,
      "Counts use paired common eligible windows")
near(out$rolling_outcomes$MWinFrequency[1],1)
check(sum(out$rolling_tradeoffs$Count[out$rolling_tradeoffs$HorizonMonths==36])==13,
      "Return and drawdown tradeoff quadrants account for each paired window exactly once")
near(sum(out$rolling_tradeoffs$Frequency[out$rolling_tradeoffs$HorizonMonths==36]),1)
check(!anyDuplicated(names(out$rolling_windows)), "Rolling schema cannot repeat metric columns")
near(out$summary$MaxDrawdownAmount[out$summary$Strategy=="E"],100-100/1.001)
near(out$monthly_returns$Return[out$monthly_returns$Strategy=="E"][1],1/1.001-1)
near(out$allocation_summary$MeanActualCashWeight[out$allocation_summary$Strategy=="M"],1)
near(out$etf_max_drawdown$MaxDrawdown,c(0,0))
check(all(out$etf_selection_rates$SelectedMonths==0), "Strict zero momentum selects no ETF")

short <- prepare_from_history_r(history,c("A","B"),"2022-11","2022-12")
short_results <- lapply(short$targets,function(w) run_backtest_r(short$prices,w,100,10))
short_out <- analyze_research_r(short,short_results,c("A","B"),"2022-11","2022-12",initial_capital=100)
check(nrow(short_out$rolling_windows)==0 && all(short_out$rolling_outcomes$Windows==0),
      "Short studies retain usable empty rolling schemas")

long_dates <- seq(as.Date("2017-11-01"),as.Date("2023-12-29"),by="day")
long_dates <- long_dates[as.POSIXlt(long_dates)$wday %in% 1:5]
long_history <- data.frame(Date=long_dates,A=100,B=100)
long_prepared <- prepare_from_history_r(long_history,c("A","B"),"2019-01","2023-12")
long_results <- lapply(long_prepared$targets,function(w) run_backtest_r(long_prepared$prices,w,100,10))
long_out <- analyze_research_r(long_prepared,long_results,c("A","B"),"2019-01","2023-12",initial_capital=100)
check(sum(long_out$rolling_windows$HorizonMonths==60)==2,
      "Exactly 60 run months must admit one common 60-month entry per strategy")
check(all(long_out$rolling_windows$EntryMonth[long_out$rolling_windows$HorizonMonths==60]=="2019-01"),
      "A 60-month window starts at the first eligible month")
cat("All R analysis tests passed.\n")
