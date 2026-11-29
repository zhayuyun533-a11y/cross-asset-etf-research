"""Compare native R research results with Python using the same frozen CSV."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd

from etf_backtest.compare import prepare_comparison
from etf_backtest.core import run_backtest, summarize_window, FULL_SAMPLE
from etf_backtest.cli import recovery_events


MONEY_ATOL = 1e-7
RATE_ATOL = 1e-10
RTOL = 1e-10


def verify(prices_path, results_directory):
    manifest = json.loads((results_directory / "manifest.json").read_text())
    if sha256(prices_path.read_bytes()).hexdigest() != manifest["price_sha256"]:
        raise ValueError("Frozen price hash does not match the R run.")
    tickers = manifest["tickers"]
    if isinstance(tickers, str):
        tickers = [tickers]
    prices, targets = prepare_comparison(
        prices_path, tickers, manifest["requested_start"], manifest["requested_end"],
        verify_us_calendar=manifest["input_kind"] == "historical",
    )
    capital, fee = manifest["initial_capital"], manifest["fee_bp"]
    daily = pd.read_csv(results_directory / "portfolio_daily.csv", parse_dates=["Date"])
    summary = pd.read_csv(results_directory / "summary.csv").set_index("Strategy")
    recovery = pd.read_csv(results_directory / "recovery.csv", keep_default_na=False).set_index("Strategy")
    allocations = pd.read_csv(results_directory / "target_allocations.csv", parse_dates=["Date"])
    for strategy in ("E", "M"):
        result = run_backtest(prices, targets[strategy], capital, fee / 10000, tickers=tickers)
        actual = daily.loc[daily.Strategy.eq(strategy)].set_index("Date")
        if not actual.index.equals(result.index):
            raise AssertionError(f"{strategy}: daily dates differ")
        for expected_column, r_column in (("Close Value", "NAV"), ("Cost", "Cost"), ("Daily Return", "DailyReturn")):
            tolerance = RATE_ATOL if r_column == "DailyReturn" else MONEY_ATOL
            np.testing.assert_allclose(actual[r_column], result[expected_column], atol=tolerance, rtol=RTOL, err_msg=f"{strategy} {r_column}")
        actual_targets = allocations.loc[allocations.Strategy.eq(strategy)].pivot(index="Date", columns="Ticker", values="TargetWeight")
        actual_targets = actual_targets.loc[:, [*tickers, "Cash"]]
        if not actual_targets.index.equals(targets[strategy].index):
            raise AssertionError(f"{strategy}: execution dates differ")
        np.testing.assert_allclose(actual_targets, targets[strategy], atol=RATE_ATOL, rtol=0, err_msg=f"{strategy} target weights")
        # Python's legacy metrics anchor uses its 600-unit archive; normalize the
        # arbitrary-capital R path to that reference before checking percentages.
        normalized = result.copy()
        normalized["Close Value"] *= 600 / capital
        normalized["Cost"] *= 600 / capital
        metrics = summarize_window(normalized, FULL_SAMPLE)
        for python_name, r_name in (("Total Return", "TotalReturn"), ("CAGR", "CAGR"), ("Annualized Volatility", "Volatility"), ("Max Drawdown", "MaxDrawdown")):
            np.testing.assert_allclose(summary.at[strategy, r_name], metrics[python_name], atol=RATE_ATOL, rtol=RTOL, err_msg=f"{strategy} {r_name}")
        events = recovery_events({strategy: normalized}, FULL_SAMPLE).iloc[0]
        for column in ("Peak", "Trough", "Recovery"):
            if str(recovery.at[strategy, column]) != str(events[column]):
                raise AssertionError(f"{strategy}: {column} differs")
        if recovery.at[strategy, "RecoveryStatus"] != events["Recovery Status"]:
            raise AssertionError(f"{strategy}: recovery status differs")
    return {"matched": True, "strategies": 2, "daily_rows_per_strategy": len(prices),
            "execution_dates": len(targets["E"]), "fee_bp": fee,
            "money_absolute_tolerance": MONEY_ATOL, "rate_absolute_tolerance": RATE_ATOL,
            "relative_tolerance": RTOL}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prices", required=True, type=Path)
    parser.add_argument("--results", required=True, type=Path)
    arguments = parser.parse_args()
    print(json.dumps(verify(arguments.prices, arguments.results), indent=2))


if __name__ == "__main__":
    main()
