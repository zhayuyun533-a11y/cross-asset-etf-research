"""Generate fictional weekday prices and run an offline three-ETF comparison."""

import argparse
import csv
import math
import sys
from contextlib import ExitStack
from datetime import date, timedelta
from pathlib import Path

from . import cli


TICKERS = ("DEMOETF1", "DEMOETF2", "DEMOETF3")
START_MONTH = "2023-01"
END_MONTH = "2024-12"
PRICE_START = date(2021, 12, 1)  # Reference month for the first momentum signal.
PRICE_END = date(2024, 12, 31)


def _write_prices(stream, *, exposure=False):
    writer = csv.writer(stream)
    writer.writerow(["Date", "Ticker", "Adj Close"])
    day = date(2018,12,1) if exposure else PRICE_START
    one_day = timedelta(days=1)
    while day <= PRICE_END:
        if day.weekday() < 5:
            years = (day - PRICE_START).days / 365.25
            for index, ticker in enumerate(TICKERS):
                price = (70 + 8 * index) * math.exp(
                    (0.02 + 0.006 * index) * years
                    + 0.30 * math.sin(2.5 * years + 1.8 * index)
                    + 0.10 * math.cos(5.0 * years - 0.55 * index)
                )
                writer.writerow([day.isoformat(), ticker, f"{price:.8f}"])
            if exposure:
                # These synthetic series exercise the interface only.
                for j, symbol in enumerate(("SPY","IEF","GLD")):
                    level = 100 * math.exp(.03*years + .08*math.cos((2.2+j)*years+j))
                    writer.writerow([day.isoformat(), symbol, f"{level:.8f}"])
        day += one_day


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=(
            "Creates prices.csv and a results/ directory containing performance.csv, "
            "fee_sensitivity.csv, drawdowns.csv, drawdown_events.csv, and run_manifest.json. "
            "Prints the E/M comparison at the main 10 bp fee."
        ),
    )
    parser.add_argument(
        "directory", type=Path, help="New directory for the demo; must not already exist."
    )
    parser.add_argument("--export-stata", action="store_true", help="Export Stata inputs for all four fees.")
    parser.add_argument("--decompose", action="store_true", help="Include cash-matched control and Stata inputs.")
    parser.add_argument("--exposure", action="store_true", help="Use 60 fictional months with synthetic proxies.")
    args = parser.parse_args(argv)
    directory = args.directory
    prices = directory / "prices.csv"

    try:
        with ExitStack() as cleanup:
            directory.mkdir(parents=True, exist_ok=False)
            cleanup.callback(directory.rmdir)
            with prices.open("x", newline="", encoding="utf-8") as stream:
                cleanup.callback(prices.unlink)
                _write_prices(stream, exposure=args.exposure)
            status = cli.main([
                "compare", *(["--export-stata"] if args.export_stata else []),
                *(["--decompose"] if args.decompose else []),
                *(["--exposure"] if args.exposure else []),
                f"--prices={prices}",
                "--tickers", *TICKERS,
                "--start", "2020-01" if args.exposure else START_MONTH,
                "--end", END_MONTH,
                "--input-kind", "synthetic",
                f"--output-dir={directory / 'results'}",
            ])
            if status == 0:
                cleanup.pop_all()
    except OSError as error:
        print(f"etf-backtest-demo: {error}", file=sys.stderr)
        return 1

    if status == 0:
        print(f"Saved fictional weekday prices to {prices}")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
