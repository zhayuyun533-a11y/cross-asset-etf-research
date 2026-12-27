"""Ex-ante sizing in integer lots with an optional portfolio rebalance threshold."""

import numpy as np
import pandas as pd

if __package__:
    from .core import TICKERS
    from .phase6 import GRID, cost
else:
    from core import TICKERS
    from phase6 import GRID, cost


def rebalance(old, price, cash, target, band):
    """The six positions are in tradable lots and price is per lot."""
    if band is None:
        return True
    w = target[:-1]
    if np.any((old > 0) != (w > 0)):
        return True
    current = old * price / (old @ price + cash)
    return bool(np.any(np.abs(current - w) > band + 1.0e-14))


def remaining(old, units, price, cash, minimum, slip):
    d = units - old
    f, s = cost(d, price, minimum, slip)
    return cash - d @ price - f - s


def fund(old, units, price, cash, minimum, slip):
    """Same purchase reduction priority as Phase 6. Find the smallest cut by bisection."""
    q = units.copy()
    if remaining(old, q, price, cash, minimum, slip) >= -1.0e-9:
        return q
    for j in np.argsort(-price, kind="stable"):
        if q[j] <= old[j]:
            continue
        lo, hi = old[j], q[j]
        q[j] = lo
        if remaining(old, q, price, cash, minimum, slip) < -1.0e-9:
            continue
        while hi - lo > 1:
            mid = (lo + hi) // 2
            q[j] = mid
            if remaining(old, q, price, cash, minimum, slip) >= -1.0e-9:
                lo = mid
            else:
                hi = mid
        q[j] = lo
        return q
    raise ArithmeticError("sale fees exceed available funds")


def propose(old, price, cash, w, minimum, slip):
    """Minimise the dollar tracking loss among adjacent integer roundings."""
    wealth = old @ price + cash
    goal = wealth * w[:-1] / price
    down = np.floor(goal).astype(int)
    candidates = down + GRID * (goal > down)
    change = candidates - old
    f, s = cost(change, price, minimum, slip)
    left = cash - change @ price - f - s
    realised = np.column_stack([candidates * price, left])
    loss = np.sum((realised - (wealth - f - s)[:, None] * w) ** 2, axis=1)
    loss[left < -1.0e-9] = np.inf
    if not np.isfinite(loss).any():
        return fund(old, down, price, cash, minimum, slip)
    return candidates[np.argmin(loss)].copy()


def simulate(
    dates, close, div, weights, capital, lots, minimum=0.0, slip=0.0, band=None
):
    """First index is the pre-sample close. Dividends are paid after 30 calendar days."""
    n = len(dates)
    lots = np.asarray(lots, float)
    if (
        n < 2
        or not dates.is_monotonic_increasing
        or not dates.is_unique
        or close.shape != (n, 6)
        or div.shape != close.shape
        or lots.shape != (6,)
        or not np.isfinite(close).all()
        or not (close > 0).all()
        or not np.isfinite(div).all()
        or (div < 0).any()
        or not np.isfinite(lots).all()
        or (lots <= 0).any()
        or not np.isfinite([capital, minimum, slip]).all()
        or capital <= 0
        or minimum < 0
        or slip < 0
        or (band is not None and not 0 <= band < 1)
    ):
        raise ValueError("invalid price, dates, distributions or scenario")
    sig = np.where(np.diff(dates.to_period("M").asi8) != 0)[0]
    if (
        not len(sig)
        or sig[0] != 0
        or not np.all(np.diff(dates.to_period("M").asi8) <= 1)
        or weights.shape != (len(sig), 7)
        or not np.isfinite(weights).all()
        or (weights < 0).any()
        or not np.allclose(weights.sum(axis=1), 1, rtol=0, atol=1.0e-11)
    ):
        raise ValueError("invalid signal panel")
    prices = close * lots
    release = dates.searchsorted(dates + pd.Timedelta(days=30))
    due = np.zeros(n + 1)
    units = np.zeros(6, dtype=np.int64)
    cash = float(capital)
    pending = 0.0
    daily = np.full((n - 1, 9), np.nan)
    orders = []
    ptr = 0
    stop = ""
    for i in range(1, n):
        scheduled = ptr < len(sig) and sig[ptr] + 1 == i
        if scheduled:
            w = weights[ptr]
            act = rebalance(units, prices[i - 1], cash, w, band)
            try:
                planned = (
                    propose(units, prices[i - 1], cash, w, minimum, slip)
                    if act
                    else units.copy()
                )
            except ArithmeticError:
                stop = str(dates[i].date())
                break
        earned = (units * lots) @ div[i]
        due[release[i]] += earned
        pending += earned - due[i]
        if abs(pending) < 1.0e-10:
            pending = 0.0
        cash += due[i]
        fee = impact = volume = 0.0
        tickets = 0
        if scheduled:
            try:
                q = fund(units, planned, prices[i], cash, minimum, slip)
            except ArithmeticError:
                stop = str(dates[i].date())
                break
            change = q - units
            volume = np.abs(change) @ prices[i]
            tickets = np.count_nonzero(change)
            fee, impact = cost(change, prices[i], minimum, slip)
            cash = cash - change @ prices[i] - fee - impact
            if cash < -1.0e-8 or (q < 0).any() or np.any((w[:-1] == 0) & (q != 0)):
                raise ArithmeticError("illegal position")
            cash = max(cash, 0.0)
            units = q
            ptr += 1
        nav = cash + pending + units @ prices[i]
        if nav <= 0:
            raise ArithmeticError("nonpositive NAV")
        daily[i - 1] = [
            nav,
            cash,
            pending,
            earned,
            due[i],
            fee,
            impact,
            volume,
            tickets,
        ]
        if scheduled:
            post = np.r_[units * prices[i], cash + pending] / nav
            miss = (units == 0) & (w[:-1] > 0)
            orders.append(
                [
                    dates[i - 1],
                    dates[i],
                    nav,
                    not act,
                    int((planned > units).any()),
                    fee,
                    impact,
                    tickets,
                    volume,
                    cash / nav,
                    pending / nav,
                    50 * np.abs(post - w).sum(),
                    int(miss.sum()),
                    int(miss[4]),
                    *w[:-1],
                    *planned,
                    *units,
                    *post[:-1],
                ]
            )
    names = "SignalDate TradeDate NAV Skipped Cut Fee Slip Tickets Notional CashWeight PendingWeight DevPct Miss MissSPY".split()
    names.extend(
        p + s for p in ["Target", "PlanLots", "Lots", "Weight"] for s in TICKERS
    )
    length = n - 1 if not stop else i - 1
    st = pd.DataFrame(
        daily[:length],
        index=dates[1 : 1 + length],
        columns="NAV Cash Pending Earned Released Fee Slip Notional Tickets".split(),
    )
    return st, pd.DataFrame(orders, columns=names), stop


def risk_match(m, f, lookback=36):
    """Use strictly prior observations to scale the higher-volatility leg down."""
    x = pd.DataFrame({"M": m, "F": f})
    vol = x.shift(1).rolling(lookback).std()
    target = vol.min(axis=1, skipna=False)
    scale = vol.rdiv(target, axis=0).mask(vol == 0, 1.0)
    return pd.DataFrame(
        {
            "ScaleM": scale.M,
            "ScaleF": scale.F,
            "MatchedMF": 100 * (scale.M * x.M - scale.F * x.F),
        }
    )


def bootstrap(m, f, seed=20261219, reps=10000, block=12):
    """Circular block resampling of paired monthly observations, conditional on paths."""
    n = len(m)
    if n < block or n != len(f) or n % block:
        raise ValueError("bad length")
    starts = np.random.default_rng(seed).integers(n, size=(reps, n // block))

    def ratios(r):
        values = np.asarray(r, dtype=float)
        samples = np.take(values, (np.arange(n)[:, None] + np.arange(block)) % n)
        total = samples.sum(1)[starts].sum(1)
        square = (samples**2).sum(1)[starts].sum(1)
        return np.sqrt(12) * total / n / np.sqrt((square - total**2 / n) / (n - 1))

    return np.quantile(ratios(m) - ratios(f), [0.025, 0.975])
