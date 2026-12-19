"""Attribute a monthly ETF account from closing prices and executed holdings.

All inputs must be aligned. Row zero is the previous month-end with no shares.
The first common session of each month is the only allowed trade date.
Distributions enter P&L on the ex-date. No interest, tax or external cash flows.
"""

import numpy as np
import pandas as pd


def attribution(
    close, dividends, positions, capital, fee_bp=10.0, minimum=0.0, slip_bp=0.0
):
    """Return monthly per-symbol dollar P&L and contributions in percentage points.

    close and dividends are daily DataFrames on the same DatetimeIndex.
    positions contains share balances AFTER the first close of each month,
    with the exact trade date as its index. Starting capital is all cash.
    Commission and slippage are returned as signed negative contributions.
    """
    if not all(isinstance(x, pd.DataFrame) for x in (close, dividends, positions)):
        raise ValueError("expected three DataFrames")
    ix = close.index
    if (
        not isinstance(ix, pd.DatetimeIndex)
        or ix.tz is not None
        or len(ix) < 2
        or not ix.is_monotonic_increasing
        or not ix.is_unique
        or not ix.normalize().equals(ix)
        or not ix.equals(dividends.index)
        or not close.columns.is_unique
        or not len(close.columns)
        or not close.columns.equals(dividends.columns)
        or not close.columns.equals(positions.columns)
    ):
        raise ValueError("unaligned inputs")
    changes = np.diff(ix.to_period("M").asi8)
    trade = np.flatnonzero(changes) + 1
    if (
        len(trade) == 0
        or trade[0] != 1
        or (changes > 1).any()
        or not ix[trade].equals(positions.index)
    ):
        raise ValueError("need previous close and one balance on every first session")
    c, d, h = [q.to_numpy(dtype=float) for q in (close, dividends, positions)]
    rates = np.array([capital, fee_bp, minimum, slip_bp], float)
    if (
        not all(np.isfinite(q).all() for q in [rates, c, d, h])
        or (c <= 0).any()
        or (d < 0).any()
        or (h < 0).any()
        or capital <= 0
        or (rates < 0).any()
    ):
        raise ValueError("bad price, share balance, distribution or rate")
    initial = np.zeros((1, h.shape[1]))
    held = np.vstack([initial, h])[
        np.searchsorted(trade, np.arange(len(ix) - 1), side="right")
    ]

    def total(values):
        return np.add.reduceat(values, trade - 1, axis=0)

    price = total(held * np.diff(c, axis=0))
    income = total(held * d[1:])
    amount = np.abs(np.diff(h, axis=0, prepend=initial)) * c[trade]
    fees = -np.where(amount > 0, np.maximum(amount * fee_bp / 10000, minimum), 0.0)
    slip = -amount * slip_bp / 10000
    net = price + income + fees + slip
    nav = capital + np.cumsum(net.sum(axis=1))
    if (nav <= 0).any():
        raise ValueError("nonpositive month-end NAV")
    start = np.r_[capital, nav[:-1]]
    months = ix[trade].to_period("M").astype(str)
    rows = pd.DataFrame(
        {
            "Period": np.repeat(months, h.shape[1]),
            "ETF": np.tile(close.columns, len(h)),
            "OpeningUSD": np.repeat(start, h.shape[1]),
            "ClosingUSD": np.repeat(nav, h.shape[1]),
        }
    )
    for label, val in [
        ("Price", price),
        ("Div", income),
        ("Fee", fees),
        ("Slip", slip),
        ("Net", net),
    ]:
        rows[label + "USD"] = val.ravel()
        rows[label + "PP"] = (val * 100 / start[:, None]).ravel()
    return rows


def market_states(gross, starts, threshold=0.20):
    """Label each first session using prior SPY returns. RealisedLoss is ex post."""
    idx = gross.index
    if (
        not isinstance(idx, pd.DatetimeIndex)
        or not idx.is_unique
        or not idx.is_monotonic_increasing
        or idx.tz is not None
        or not isinstance(starts, pd.DatetimeIndex)
        or not len(starts)
        or not np.isfinite(gross).all()
        or (gross <= 0).any()
        or not np.isfinite(threshold)
        or threshold <= 0
    ):
        raise ValueError("invalid market history")
    m = idx.to_period("M")
    if (np.diff(m.asi8) > 1).any():
        raise ValueError("calendar gap")
    first = idx[~m.duplicated()]
    if not starts.equals(first[first >= starts[0]]):
        raise ValueError("unaligned trade calendar")
    monthly = gross.groupby(m).prod()
    periods = starts.to_period("M")
    prior = monthly.shift().rolling(12).apply(np.prod, raw=True).loc[periods].values - 1
    vol = (gross - 1).shift().rolling(63).std(ddof=1).loc[starts].values * np.sqrt(252)
    if not np.isfinite(prior + vol).all():
        raise ValueError("insufficient history")
    realised = monthly.loc[periods].values - 1
    return pd.DataFrame(
        dict(
            Period=periods.astype(str),
            SignalDate=idx[idx.get_indexer(starts) - 1],
            TradeDate=starts,
            Prior12=prior,
            Vol63=vol,
            Realised=realised,
            Weak=(prior <= 0).astype(int),
            High=(vol >= threshold).astype(int),
            RealisedLoss=(realised < 0).astype(int),
        )
    )


def decompose(m, f, beta):
    """Compare two fully matched attribution tables. Beta is constant over time."""
    if not np.isfinite(beta) or not m[["Period", "ETF"]].equals(f[["Period", "ETF"]]):
        raise ValueError("incompatible attribution tables")
    result = m[["Period", "ETF"]].copy()
    for k in ["Price", "Div", "Fee", "Slip", "Net"]:
        for unit in ["PP", "USD"]:
            result[k + unit] = m[k + unit] - f[k + unit]
    result["AlphaPP"] = m.NetPP - beta * f.NetPP
    return result
