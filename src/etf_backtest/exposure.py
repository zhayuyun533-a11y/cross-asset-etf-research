"""Match monthly net returns with SPY, IEF and GLD from the same frozen file."""

import numpy as np

from .core import load_prices

PROXIES = {"StockReturn": "SPY", "BondReturn": "IEF", "GoldReturn": "GLD"}


def add_exposure_exports(tables, manifest, prices_path, run_prices):
    """Add three market returns, without adding assets to the user's basket."""
    symbols = list(PROXIES.values())
    days = run_prices.index
    periods = days.to_period("M")
    if set(symbols).issubset(run_prices.columns):
        prices = run_prices[symbols]
    else:
        # Keep one portfolio ticker as an anchor even if all three proxies are absent.
        requested = tuple(dict.fromkeys([*symbols, run_prices.columns[0]]))
        panel = load_prices(
            prices_path,
            tickers=requested,
            month_range=(periods[0], periods[-1]),
            allow_incomplete=True,
        )
        if not panel.index.equals(days):
            raise ValueError("Proxy sessions must match the portfolio calendar.")
        prices = panel[symbols]
        info = manifest.get("price_provenance")
        if info:
            allowed = set(info["record"]["requested"]["tickers"])
            if not set(prices.dropna(axis=1, how="all").columns).issubset(allowed):
                raise ValueError(
                    "Provenance does not cover all observed market proxies."
                )
    missing = [symbol for symbol in symbols if prices[symbol].isna().all()]
    for symbol in symbols:
        if symbol not in missing and prices[symbol].isna().any():
            day = prices[symbol].isna().idxmax()
            raise ValueError(
                f"Incomplete {symbol} proxy on {day.date()}; no forward fill."
            )
    last = ~periods.duplicated(keep="last")
    returns = prices.loc[last].pct_change(fill_method=None)
    if not np.isfinite(returns.drop(columns=missing).iloc[1:].to_numpy()).all():
        raise ValueError("Non-finite market proxy return.")
    manifest["exposure"] = {
        "schema": "three-proxy-v1",
        "proxies": PROXIES.copy(),
        "missing": missing,
        "first_month_excluded": True,
        "minimum_months": 36,
        "primary_lag": 6,
        "sensitivity_lags": [3, 12],
    }
    for folder in manifest["stata_inputs"]:
        prefix = f"stata_inputs/{folder}/"
        monthly = tables[prefix + "decomposition_monthly.csv"]
        if not monthly.EndDate.tolist() == list(returns.index):
            raise ValueError("Month ends for the portfolios and market proxies differ.")
        panel = monthly[["Period", "EndDate", "E", "M", "C"]].copy()
        for column, ticker in PROXIES.items():
            panel[column] = returns[ticker].to_numpy()
        # Only inception is partial. Keep January 2016 and January 2021.
        panel["IncludeInRegression"] = (
            (np.arange(len(panel)) > 0) & (not missing)
        ).astype(int)
        tables[prefix + "market_panel.csv"] = panel
