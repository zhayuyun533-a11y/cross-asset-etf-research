"""Optional cash-matched control for attributing the E/M return difference."""
import numpy as np
import pandas as pd

from .core import FULL_SAMPLE, PERIODS, _validate_weights, run_backtest, summarize_window


def cash_matched_targets(momentum, tickers):
    """Match M's target cash at execution, investing the balance in every ETF."""
    _validate_weights(momentum, tickers)
    cols = list(tickers)
    invested = momentum[cols].to_numpy()
    valid = np.isclose(invested, 0, rtol=0, atol=1e-12) | np.isclose(
        invested, 1 / len(cols), rtol=0, atol=1e-12
    )
    if not valid.all():
        raise ValueError("M must hold zero or one equal sleeve of each asset.")
    control = momentum.copy()
    equal = (1.0 - momentum["Cash"]) / len(cols)
    for ticker in cols:
        control[ticker] = equal
    _validate_weights(control, tickers)
    return control


def _weights(momentum, control, tickers):
    dates = control.index
    n = len(tickers)
    return pd.DataFrame({
        "ExecutionDate": dates.repeat(n),
        "Ticker": np.tile(tickers, len(dates)),
        "MWeight": momentum[list(tickers)].to_numpy().ravel(),
        "CWeight": control[list(tickers)].to_numpy().ravel(),
        "MCash": momentum["Cash"].to_numpy().repeat(n),
        "CCash": control["Cash"].to_numpy().repeat(n),
    })


def _performance(paths, capital, fee, archived):
    rows = []
    for group in (FULL_SAMPLE, *PERIODS) if archived else (FULL_SAMPLE,):
        for name, path in paths.items():
            metrics = summarize_window(path, group, capital)
            window = path
            if group != FULL_SAMPLE:
                first, last = PERIODS[group]
                window = path.loc[str(first):str(last)]
            rows.append({
                "PeriodGroup": group, "Strategy": name, "FeeBP": fee,
                "TotalReturn": metrics["Total Return"], "CAGR": metrics["CAGR"],
                "Volatility": metrics["Annualized Volatility"],
                "MaxDrawdown": metrics["Max Drawdown"], "TotalCost": window.Cost.sum(),
            })
    return pd.DataFrame(rows)


def add_control_exports(tables, manifest, prices, targets, paths_by_fee):
    """Keep E/M calculations unchanged. Run C once per fee, on the full path."""
    tickers = tuple(manifest["tickers"])
    capital = manifest["initial_capital"]
    momentum = targets["M"]
    control = cash_matched_targets(momentum, tickers)
    months = prices.index.to_period("M")
    executions = prices.index[~months.duplicated()]
    if not executions.equals(momentum.index) or not executions.equals(targets["E"].index):
        raise ValueError("E, M and C need identical first-session execution dates.")
    weights = _weights(momentum, control, tickers)
    manifest["decomposition"] = "cash-matched-v1"
    manifest["execution_dates"]["C"] = len(control)
    manifest["control_rule"] = (
        "Match M target cash at execution. Split the remainder equally across all ETFs. "
        "Drift between executions and pay own turnover costs."
    )
    for folder, entry in manifest["stata_inputs"].items():
        fee = entry["fee_bp"]
        prefix = f"stata_inputs/{folder}/"
        c = run_backtest(prices, control, capital, fee / 10000, tickers=tickers)
        paths = {**paths_by_fee[fee], "C": c}
        if not all(path.index.equals(c.index) for path in paths.values()):
            raise ValueError("E/M/C daily paths are not aligned.")
        last = ~months.duplicated(keep="last")
        monthly = pd.DataFrame({
            "Period": months[last].astype(str), "ExecutionDate": executions,
            "EndDate": prices.index[last], "MCash": momentum.Cash.to_numpy(),
            "CCash": control.Cash.to_numpy(),
        })
        for name, path in paths.items():
            end = path["Close Value"].to_numpy()[last]
            monthly[name] = end / np.r_[capital, end[:-1]] - 1
        tables[prefix + "control_targets.csv"] = weights
        tables[prefix + "control_daily.csv"] = c.rename_axis("Date").reset_index().rename(
            columns={"Close Value": "NAV", "Daily Return": "DailyReturn"}
        )
        tables[prefix + "decomposition_monthly.csv"] = monthly
        tables[prefix + "decomposition_performance.csv"] = _performance(
            paths, capital, fee, "periods" in manifest
        )
