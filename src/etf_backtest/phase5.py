"""Fixed and rolling cash controls, cash accrual, and common-window stress events."""

import numpy as np
import pandas as pd

if __package__:
    from .core import (
        WEIGHT_COLUMNS,
        _validate_prices,
        _validate_weights,
        _rebalance_with_cost,
    )
else:
    from core import (
        WEIGHT_COLUMNS,
        _validate_prices,
        _validate_weights,
        _rebalance_with_cost,
    )


def targets(prices, start="2008-01-01"):
    """Use only month-end signals through the month preceding each execution."""
    _validate_prices(prices)
    me = prices.groupby(prices.index.to_period("M")).last()
    dates = (
        prices.loc[start:]
        .groupby(prices.loc[start:].index.to_period("M"))
        .head(1)
        .index
    )
    cal = dates.to_period("M")
    if not cal.equals(pd.period_range(cal[0], cal[-1], freq="M")):
        raise ValueError("missing month")
    mom = me.reindex(cal - 1).to_numpy() / me.reindex(cal - 13).to_numpy() - 1
    if not np.isfinite(mom).all():
        raise ValueError("incomplete history")
    m = (mom > 0).astype(float) / 6
    mc = (6 - (mom > 0).sum(axis=1)) / 6
    roll = pd.Series(mc).shift().rolling(12, min_periods=12).mean().to_numpy(copy=True)
    roll[:12] = 1 / 3

    def equal(c):
        return np.repeat((1 - c[:, None]) / 6, 6, axis=1)

    w = {}
    for name, c in [
        ("E", np.zeros(len(mc))),
        ("F", np.full(len(mc), 1 / 3)),
        ("C", mc),
        ("M", mc),
        ("R", roll),
    ]:
        risk = m if name == "M" else equal(c)
        w[name] = pd.DataFrame(
            np.column_stack((risk, c)), index=dates, columns=WEIGHT_COLUMNS
        )
        _validate_weights(w[name])
    return w


def accrual(dates, rates, spread_bp):
    """Return effective interest for each closing interval, plus its calendar audit."""
    calendar = pd.date_range(dates[0], dates[-1], inclusive="left", freq="D")
    source = calendar.to_period("M") - 2
    raw = rates.reindex(source).to_numpy()
    if not np.isfinite(raw).all():
        raise ValueError("missing FEDFUNDS observation")
    rate = np.maximum(raw - spread_bp / 100, 0)
    end = dates[dates.searchsorted(calendar, side="right")]
    a = pd.DataFrame(
        dict(
            Day=calendar,
            End=end,
            SourceMonth=source.astype(str),
            EligibleFrom=(source + 2).to_timestamp(),
            AnnualPct=raw,
            AppliedPct=rate,
            Factor=1 + rate / 36000,
        )
    )
    if not (a.EligibleFrom <= a.Day).all():
        raise ValueError("look-ahead")
    counts = a.groupby("End").size().reindex(dates, fill_value=0)
    np.testing.assert_array_equal(
        counts.iloc[1:], np.diff(dates.to_numpy().astype("datetime64[D]")).astype(int)
    )
    factor = a.groupby("End").Factor.prod().reindex(dates, fill_value=1.0)
    return factor, a


def simulate(prices, weights, fee_bp, carry, capital=600.0):
    """Reinvest interest before any close-of-day trades. Keep actual cash weights."""
    _validate_prices(prices)
    _validate_weights(weights)
    dates = prices.index
    if (
        weights.index[0] != dates[0]
        or not weights.index.isin(dates).all()
        or not carry.index.equals(dates)
        or carry.iloc[0] != 1
        or not np.isfinite(carry).all()
        or (carry <= 0).any()
        or not 0 <= fee_bp < 10000
        or not (0 < capital < np.inf)
    ):
        raise ValueError("invalid path")
    trades = dict(zip(dates.get_indexer(weights.index), weights.to_numpy()))
    ratios = prices.to_numpy()[1:] / prices.to_numpy()[:-1]
    h = np.zeros(7)
    h[-1] = capital
    rows = np.empty((len(dates), 6))
    executed = []
    for i, fac in enumerate(carry.to_numpy()):
        if i:
            h[:-1] *= ratios[i - 1]
        earned = h[-1] * (fac - 1)
        h[-1] += earned
        before = h.sum()
        cost = turn = 0.0
        if i in trades:
            new, cost = _rebalance_with_cost(h, trades[i], fee_bp / 10000)
            turn = np.abs(new[:-1] - h[:-1]).sum()
            h = new
            if (
                abs(cost - turn * fee_bp / 10000) > 2e-10
                or abs(before - cost - h.sum()) > 1e-9
            ):
                raise ArithmeticError("fee identity")
            executed.append([dates[i], *trades[i], *(h / h.sum()), turn, cost])
        value = h.sum()
        rows[i] = [value, cost, earned, h[-1], h[-1] / value, turn]
    path = pd.DataFrame(
        rows,
        index=dates,
        columns=["Close Value", "Cost", "Interest", "Cash", "CashWeight", "Turnover"],
    )
    path["Daily Return"] = (
        path["Close Value"] / path["Close Value"].shift(fill_value=capital) - 1
    )
    col = (
        ["ExecutionDate"]
        + [p + k for p in ["Target", "Actual"] for k in WEIGHT_COLUMNS]
        + ["TradedUSD", "FeeUSD"]
    )
    return path, pd.DataFrame(executed, columns=col)


def excursions(nav, threshold=0.10):
    """Indices from the last high to its first recovery; keep a terminal open event."""
    if not (0 < threshold < 1 and len(nav) and np.isfinite(nav).all() and min(nav) > 0):
        raise ValueError("invalid event rule")
    peak = trough = 0
    trigger = None
    out = []
    for j, v in enumerate(nav):
        if v >= nav[peak]:
            if trigger is not None:
                out.append((peak, trigger, trough, j))
            peak = trough = j
            trigger = None
        else:
            if v < nav[trough]:
                trough = j
            if trigger is None and v <= nav[peak] * (1 - threshold):
                trigger = j
    if trigger is not None:
        out.append((peak, trigger, trough, None))
    return out


def all_events(paths, threshold=0.10):
    """Use E's event clock. Also record portfolio-specific recoveries from E trough."""
    dates = paths["E"].index

    def stamp(i):
        return (
            ""
            if i is None
            else ("Initial" if i == 0 else dates[i - 1].strftime("%Y-%m-%d"))
        )

    def days(i, j):
        return None if j is None else (dates[j - 1] - dates[max(i - 1, 0)]).days

    def path(k):
        if not dates.equals(paths[k].index):
            raise ValueError("mismatched dates")
        return np.r_[600.0, paths[k]["Close Value"].to_numpy()]

    out = []
    for number, (a, g, b, c) in enumerate(excursions(path("E"), threshold), 1):
        for k in "EFCM":
            x = path(k)
            w = np.r_[1.0, paths[k].CashWeight.to_numpy()]
            hits = np.flatnonzero(x[b:] >= x[a])
            u = b + int(hits[0]) if len(hits) else None
            through = c if c is not None else len(x) - 1
            section = x[a : through + 1]
            out.append(
                dict(
                    Event=number,
                    Strategy=k,
                    Peak=stamp(a),
                    Trigger=stamp(g),
                    Trough=stamp(b),
                    ERecovery=stamp(c),
                    Status="closed" if c is not None else "open",
                    DeclineDays=days(a, b),
                    EReboundDays=days(b, c),
                    FallPct=100 * (x[b] / x[a] - 1),
                    ReboundPct=None if c is None else 100 * (x[c] / x[b] - 1),
                    ThroughPct=100 * (x[through] / x[a] - 1),
                    WindowMDDPct=100
                    * min(section / np.maximum.accumulate(section) - 1),
                    PeakCashPct=100 * w[a],
                    TriggerCashPct=100 * w[g],
                    TroughCashPct=100 * w[b],
                    MeanPreCloseCashPct=100 * w[a:b].mean(),
                    Regained=stamp(u),
                    RegainDays=days(b, u),
                    RegainStatus=(
                        "at_or_above"
                        if u == b
                        else ("open" if u is None else "regained")
                    ),
                    ObservedDaysFromTrough=days(b, u if u is not None else len(x) - 1),
                )
            )
    return out


def max_drawdown(path):
    nav = np.r_[600.0, path["Close Value"].to_numpy()]
    low = int(np.argmin(nav / np.maximum.accumulate(nav)))
    peak = np.flatnonzero(nav[: low + 1] == nav[: low + 1].max())[-1]
    dates = path.index

    def fmt(i):
        return "Initial" if not i else str(dates[i - 1].date())

    rec = np.flatnonzero(nav[low:] >= nav[peak])
    return dict(
        OwnPeak=fmt(peak),
        OwnTrough=fmt(low),
        OwnRecovery=fmt(low + rec[0]) if len(rec) else "",
        OwnMDDPct=100 * (nav[low] / nav[peak] - 1),
    )
