"""Long-only closing-price execution experiments for the existing six-ETF protocol."""

from itertools import product
import numpy as np
import pandas as pd

if __package__:
    from .core import _rebalance_with_cost, TICKERS
else:
    from core import _rebalance_with_cost, TICKERS
GRID = np.array(list(product([0, 1], repeat=6)), dtype=int)


def cost(trade, price, minimum, slip_bp):
    v = np.abs(trade) * price
    commissions = np.where(v > 0, np.maximum(minimum, v * 0.001), 0.0).sum(axis=-1)
    return commissions, v.sum(axis=-1) * (slip_bp / 10000)


def trim(shares, proposed, cash, price, minimum, slip_bp):
    """Reduce the most expensive remaining purchase one unit at a time if underfunded."""
    q = proposed.copy()
    while True:
        changes = q - shares
        fee, slip = cost(changes, price, minimum, slip_bp)
        left = cash - changes @ price - fee - slip
        if left >= -1.0e-9:
            return q
        if not (changes > 0).any():
            raise ArithmeticError("unfunded sells")
        q[np.argmax(np.where(changes > 0, price, -1))] -= 1


def plan(shares, cash, price, w, lot, minimum, slip_bp):
    """Price is the last *known* close, except in the explicitly idealised Same case."""
    if not (
        np.isfinite(price).all()
        and (price > 0).all()
        and np.isfinite(w).all()
        and (w >= 0).all()
        and abs(w.sum() - 1) < 1.0e-10
        and (shares >= 0).all()
        and cash >= -1.0e-8
    ):
        raise ValueError("bad holdings, prices, or target")
    if lot == "fraction":
        if minimum or slip_bp:
            raise ValueError("fractional bridge uses only the base fee")
        holdings, _ = _rebalance_with_cost(np.r_[shares * price, cash], w, 0.001)
        return holdings[:-1] / price
    if lot not in ("floor", "nearest", "simultaneous"):
        raise ValueError("unknown lot method")
    total = cash + shares @ price
    ideal = total * w[:-1] / price
    base = np.floor(ideal).astype(int)
    if lot == "floor":
        return trim(shares, base, cash, price, minimum, slip_bp)
    # Deterministic enumeration of at most 64 adjacent roundings; retain zero signals.
    choices = base + GRID * (ideal > base)
    changes = choices - shares
    fee, slip = cost(changes, price, minimum, slip_bp)
    left = cash - changes @ price - fee - slip
    wealth = total - fee - slip
    actual = np.column_stack([choices * price, left])
    score = ((actual - wealth[:, None] * w) ** 2).sum(axis=1)
    score[left < -1.0e-9] = np.inf
    if not np.isfinite(score).any():
        return trim(shares, base, cash, price, minimum, slip_bp)
    return choices[score.argmin()].copy()


def fill(old, order, cash, price, minimum, slip_bp, integer):
    q = trim(old, order, cash, price, minimum, slip_bp) if integer else order.copy()
    delta = q - old
    fee, slip = cost(delta, price, minimum, slip_bp)
    remaining = cash - delta @ price - fee - slip
    if remaining < -1.0e-8 or (q < 0).any() or (integer and (q != np.floor(q)).any()):
        raise ArithmeticError("violated no leverage or lot condition")
    return q, max(remaining, 0.0), float(fee), float(slip)


def simulate_lots(
    dates,
    prices,
    divs,
    weights,
    sig_ix,
    factors,
    capital,
    lot,
    minimum,
    slip_bp,
    lag,
    days,
    rate,
):
    """Index 0 is the close before launch. Ex-date payments enter NAV as receivables."""
    n = len(dates)
    if len(weights) != len(sig_ix) or lag not in (1, 2) or days < 0 or capital <= 0:
        raise ValueError("invalid simulation")
    if (
        not np.isfinite(prices).all()
        or not np.isfinite(divs).all()
        or (prices <= 0).any()
        or (divs < 0).any()
        or not np.isfinite(factors).all()
        or (factors <= 0).any()
        or not np.all(np.diff(sig_ix) > 0)
    ):
        raise ValueError("invalid inputs")
    integer = lot != "fraction"
    shares = np.zeros(6, dtype=int if integer else float)
    cash = float(capital)
    due = np.zeros(n + 1)
    receivable = 0.0
    release = dates.searchsorted(dates + pd.Timedelta(days=days))
    signal = dict(zip(sig_ix, weights))
    trades = []
    ledger = np.empty((n - 1, 10))
    ordered = None
    for i in range(n):
        if i:
            prior = cash
            cash *= factors[i]
            interest = cash - prior
            entitled = shares @ divs[i]
            receivable += entitled
            due[release[i]] += entitled
            cash += due[i]
            receivable -= due[i]
            if abs(receivable) < 1.0e-10:
                receivable = 0.0
            fee = slip = volume = 0.0
            traded = 0
            if i - lag in signal:
                w = signal[i - lag]
                if ordered is None:
                    ordered = plan(shares, cash, prices[i], w, lot, minimum, slip_bp)
                prev = shares
                liquid = cash + prev @ prices[i]
                shares, cash, fee, slip = fill(
                    prev, ordered, cash, prices[i], minimum, slip_bp, integer
                )
                delta = shares - prev
                volume = np.abs(delta) @ prices[i]
                traded = int((np.abs(delta) > 1.0e-9).sum())
                nav = shares @ prices[i] + cash + receivable
                actual = np.r_[shares * prices[i], cash + receivable] / nav
                tv = np.abs(actual - w).sum() * 0.5
                if abs(nav - (liquid - fee - slip + receivable)) > 1.0e-7:
                    raise ArithmeticError("trade conservation")
                trades.append(
                    [
                        dates[i - lag],
                        dates[i],
                        nav,
                        fee,
                        slip,
                        volume,
                        traded,
                        int(((w[:-1] > 0) & (shares == 0)).sum()),
                        int((ordered - shares).sum()) if integer else 0,
                        w[-1],
                        cash / nav,
                        receivable / nav,
                        tv,
                        *ordered,
                        *shares,
                        *actual[:-1],
                    ]
                )
                ordered = None
            ledger[i - 1] = [
                shares @ prices[i] + cash + receivable,
                cash,
                receivable,
                entitled,
                due[i],
                interest,
                fee,
                slip,
                volume,
                traded,
            ]
        if i in signal and lot not in ("simultaneous", "fraction"):
            ordered = plan(shares, cash, prices[i], signal[i], lot, minimum, slip_bp)
    if len(trades) != len(weights) or abs(receivable - due[-1]) > 1.0e-7:
        raise ArithmeticError("schedule")
    panel = pd.DataFrame(
        ledger,
        index=dates[1:],
        columns="NAV Cash Pending Earned Released Interest Fee Slip Notional Tickets".split(),
    )
    order_cols = "SignalDate TradeDate NAV Fee Slip Notional Tickets UnfilledTargets CutShares TargetCash CashWeight PendingWeight HalfL1".split() + [
        x + t for x in ("Planned", "Held", "Weight") for t in TICKERS
    ]
    return panel, pd.DataFrame(trades, columns=order_cols)
