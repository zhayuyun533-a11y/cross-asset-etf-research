"""Descriptive historical daily tail risk on unchanged account NAV paths.

Returns, VaR, ES and performance rates are decimals. A positive loss is -return;
no Gaussian approximation, interpolation, annualisation or forecast is applied.
The first NAV records opening implementation costs. It remains in performance
and drawdown, but is excluded from close-to-close daily tail estimation.
"""

from fractions import Fraction
import math

import numpy as np
import pandas as pd

STRATEGIES = ("E", "F", "C", "M")
LEVELS = (95, 99)
WINDOWS = {
    "development": (2008, 2015),
    "validation": (2016, 2020),
    "holdout": (2021, 2025),
}
REGIMES = ("Weak", "High", "RealisedLoss")
FIXED_EVENTS = (
    "2008-12-01", "2020-03-09", "2020-03-12", "2020-03-16",
    "2021-11-26", "2025-04-04",
)


def _returns(values):
    try:
        values = np.asarray(values, dtype=float)
    except (TypeError, ValueError) as error:
        raise ValueError("returns must be numeric") from error
    if values.ndim != 1 or not len(values) or not np.isfinite(values).all():
        raise ValueError("returns must be a finite, nonempty one-dimensional array")
    if (values <= -1).any():
        raise ValueError("positive NAV requires returns strictly greater than -1")
    return values


def _level(level):
    if isinstance(level, (bool, np.bool_)):
        raise ValueError("confidence level must be between 0 and 100")
    try:
        p = Fraction(str(level)) / 100
    except (ValueError, TypeError, ZeroDivisionError) as error:
        raise ValueError("confidence level must be between 0 and 100") from error
    if not 0 < p < 1:
        raise ValueError("confidence level must be between 0 and 100")
    return p


def _status(tail_mass):
    if tail_mass < 5:
        return "suppressed_lt5"
    if tail_mass < 20:
        return "limited_lt20"
    return "ok"


def tail_weights(returns, level):
    """Weights summing to exactly N*(1-p), with ties shared at the boundary.

    The worst losses have unit weight. All observations tied at the cutoff
    share the remaining mass equally. These weights retain exactly the same
    empirical ES as fractional order-statistic weighting and do not select
    arbitrary tied dates for same-day portfolio comparisons.
    """
    values = _returns(returns)
    mass = len(values) * (1 - _level(level))
    loss = -values
    cutoff = np.sort(loss)[-math.ceil(mass)]
    weights = np.zeros(len(loss), dtype=float)
    weights[loss > cutoff] = 1.0
    tied = loss == cutoff
    weights[tied] = (float(mass) - weights.sum()) / tied.sum()
    return weights


def historical_tail(returns, level):
    """Empirical inverse-CDF VaR and exact fractional-tail ES.

    VaR is loss order statistic ceil(p*N), ascending. ES averages the worst
    N*(1-p) loss mass, including only the needed fraction at the boundary.
    Values are suppressed below five effective tail days; below twenty they
    are descriptive estimates marked as limited. All-gain samples can have
    negative loss quantiles: the mathematics is not clipped to zero.
    """
    values = _returns(returns)
    p = _level(level)
    n = len(values)
    mass = float(n * (1 - p))
    status = _status(mass)
    var = float(np.sort(-values)[math.ceil(p * n) - 1])
    # Excess-loss identity is independent of the ranked-weight accumulation in
    # native Stata and the standard-library checker. It is exact for the
    # inverse empirical CDF, including ties and a fractional boundary.
    es = float(var + np.maximum(-values - var, 0).sum() / mass)
    if status == "suppressed_lt5":
        var = es = np.nan
    return {"N": n, "TailWeight": mass, "VaR": var, "ES": es, "Status": status}


def _dates(index, label):
    if (
        not isinstance(index, pd.DatetimeIndex)
        or index.empty
        or index.hasnans
        or index.tz is not None
        or not index.normalize().equals(index)
        or not index.is_unique
        or not index.is_monotonic_increasing
    ):
        raise ValueError(f"{label} must contain unique, sorted, timezone-free calendar dates")


def validate_nav(nav, expected_calendar=None):
    """Validate one aligned four-account scenario without filling missing days.

    A supplied calendar must be the exact expected session index, including
    the opening NAV. No inferred weekday calendar is substituted for an
    exchange calendar. Scenario columns or duplicate account identities must
    be resolved by the caller before pivoting into this wide representation.
    """
    if not isinstance(nav, pd.DataFrame) or list(nav.columns) != list(STRATEGIES):
        raise ValueError("NAV must have exactly the ordered columns E, F, C, M")
    _dates(nav.index, "NAV index")
    if len(nav) < 2:
        raise ValueError("NAV requires at least two closes")
    if any(pd.api.types.is_bool_dtype(t) for t in nav.dtypes):
        raise ValueError("NAV must be numeric and positive")
    try:
        values = nav.to_numpy(dtype=float)
    except (TypeError, ValueError) as error:
        raise ValueError("NAV must be numeric and positive") from error
    if not np.isfinite(values).all() or (values <= 0).any():
        raise ValueError("NAV must be finite and positive, without missing account days")
    if expected_calendar is not None:
        _dates(expected_calendar, "Expected calendar")
        if not nav.index.equals(expected_calendar):
            raise ValueError("NAV does not match the complete expected session calendar")
    return nav.astype(float)


def _regime_masks(nav, returns, regimes):
    if regimes is None:
        return {}
    if not isinstance(regimes, pd.DataFrame) or not {"Period", *REGIMES}.issubset(regimes.columns):
        raise ValueError("regimes need Period, Weak, High and RealisedLoss columns")
    data = regimes.copy()
    try:
        periods = pd.PeriodIndex(data.Period, freq="M")
    except (TypeError, ValueError) as error:
        raise ValueError("invalid regime months") from error
    if periods.hasnans or not periods.is_unique or not periods.is_monotonic_increasing:
        raise ValueError("regime months must be unique and sorted")
    if periods.astype(str).tolist() != data.Period.astype(str).tolist():
        raise ValueError("regime months must use YYYY-MM")
    data.index = periods
    months = nav.index.to_period("M")
    needed = months.unique()
    if not needed.isin(data.index).all():
        raise ValueError("missing regime month; no labels are carried forward")
    for name in REGIMES:
        if not data[name].isin([0, 1]).all() or data[name].isna().any():
            raise ValueError(f"{name} regime labels must be binary")
    # When supplied, the archived timing columns must establish prior-close
    # information for ex-ante Weak/High; RealisedLoss is explicitly ex post.
    first = nav.index[~months.duplicated()]
    if "SignalDate" in data:
        signal = pd.to_datetime(data.loc[needed, "SignalDate"], errors="raise")
        if signal.isna().any() or signal.dt.tz is not None:
            raise ValueError("invalid regime signal dates")
        if not (signal.to_numpy() < first.to_numpy()).all():
            raise ValueError("regime signal must precede its first portfolio close")
    if "TradeDate" in data:
        trade = pd.to_datetime(data.loc[needed, "TradeDate"], errors="raise")
        if not pd.DatetimeIndex(trade).equals(first):
            raise ValueError("regime trade dates do not match first monthly sessions")
    daily_months = returns.index.to_period("M")
    return {
        f"{name}={value}": data.loc[daily_months, name].to_numpy() == value
        for name in REGIMES for value in (0, 1)
    }


def _summary(returns, masks):
    rows = []
    for window, mask in masks.items():
        sample = returns.loc[mask]
        for strategy in STRATEGIES:
            for level in LEVELS:
                metrics = historical_tail(sample[strategy], level) if len(sample) else {
                    "N": 0, "TailWeight": 0.0, "VaR": np.nan, "ES": np.nan,
                    "Status": "suppressed_lt5",
                }
                rows.append({"Strategy": strategy, "Window": window, "Level": level, **metrics})
    return pd.DataFrame(rows, columns=[
        "Strategy", "Window", "Level", "N", "TailWeight", "VaR", "ES", "Status",
    ])


def analyze(nav, regimes=None, *, expected_calendar=None, initial_capital=600.0):
    """Analyze one continuous account snapshot, with no trade-rule changes.

    Window labels development/validation/holdout name historical archive
    segments already inspected. None is a new or genuinely prospective test.
    Weak and High use archived prior-close labels; RealisedLoss is ex post.
    """
    nav = validate_nav(nav, expected_calendar)
    if isinstance(initial_capital, (bool, np.bool_)):
        raise ValueError("initial capital must be finite and positive")
    try:
        initial_capital = float(initial_capital)
    except (TypeError, ValueError) as error:
        raise ValueError("initial capital must be finite and positive") from error
    if not np.isfinite(initial_capital) or initial_capital <= 0:
        raise ValueError("initial capital must be finite and positive")
    returns = nav.pct_change(fill_method=None).iloc[1:]
    returns.index.name = "Date"
    masks = {"full_sample": np.ones(len(returns), dtype=bool)}
    masks.update({
        name: (returns.index.year >= first) & (returns.index.year <= last)
        for name, (first, last) in WINDOWS.items()
    })
    regime_masks = _regime_masks(nav, returns, regimes)
    elapsed = (nav.index[-1] - nav.index[0]).days / 365.25
    performance = []
    for strategy in STRATEGIES:
        values = nav[strategy].to_numpy()
        peak = np.maximum.accumulate(np.r_[initial_capital, values])[1:]
        performance.append({
            "Strategy": strategy, "EndUSD": values[-1],
            "CAGR": (values[-1] / initial_capital) ** (1 / elapsed) - 1,
            "MDD": float(np.min(values / peak - 1)),
            "Volatility": returns[strategy].std(ddof=1) * np.sqrt(252),
            "InitialCostReturn": values[0] / initial_capital - 1,
            "FirstClose": nav.index[0], "LastClose": nav.index[-1],
            "NReturns": len(returns),
        })
    own, same, floor_same = [], [], []
    for anchor in STRATEGIES:
        for level in LEVELS:
            weights = tail_weights(returns[anchor], level)
            mass = float(len(returns) * (1 - _level(level)))
            status = _status(mass)
            selected = weights > 0
            own.append(pd.DataFrame({
                "Strategy": anchor, "Level": level, "Date": returns.index[selected],
                "Weight": weights[selected], "Return": returns.loc[selected, anchor].to_numpy(),
                "Loss": -returns.loc[selected, anchor].to_numpy(), "Status": status,
            }))
            for strategy in STRATEGIES:
                values = returns[strategy].to_numpy()
                difference = values - returns[anchor].to_numpy()
                mean = float(np.dot(weights, values) / mass)
                if status == "suppressed_lt5":
                    mean = np.nan
                same.append({
                    "AnchorStrategy": anchor, "Level": level, "Strategy": strategy,
                    "TailWeight": mass, "SelectedDays": int(selected.sum()),
                    "MeanReturn": mean, "MeanLoss": -mean,
                    "OutperformWeight": float(weights[difference > 1.0e-12].sum()),
                    "TieWeight": float(weights[np.abs(difference) <= 1.0e-12].sum()),
                    "UnderperformWeight": float(weights[difference < -1.0e-12].sum()),
                    "Status": status,
                })
    # Complete-day sensitivity only: truncate fractional tail mass downward.
    # Date order is already ascending, so a stable sort resolves equal returns
    # by ascending date. Unlike the main estimator, tied boundary dates are not
    # shared. This is a disclosed event-selection convention, not another ES.
    for anchor in STRATEGIES:
        anchor_returns = returns[anchor].to_numpy()
        ordered = np.argsort(anchor_returns, kind="stable")
        for level in LEVELS:
            count = math.floor(len(returns) * (1 - _level(level)))
            chosen = ordered[:count]
            status = _status(count)
            for strategy in STRATEGIES:
                values = returns[strategy].to_numpy()[chosen]
                difference = values - anchor_returns[chosen]
                mean = float(values.mean()) if count >= 5 else np.nan
                floor_same.append({
                    "AnchorStrategy": anchor, "Level": level, "Strategy": strategy,
                    "SelectedDays": count, "MeanReturn": mean, "MeanLoss": -mean,
                    "OutperformDays": int(np.count_nonzero(difference > 1.0e-12)),
                    "TieDays": int(np.count_nonzero(np.abs(difference) <= 1.0e-12)),
                    "UnderperformDays": int(np.count_nonzero(difference < -1.0e-12)),
                    "Status": status,
                })
    events = [("worst_" + s, s, returns[s].idxmin()) for s in STRATEGIES]
    events.extend(("fixed_" + d, "", pd.Timestamp(d)) for d in FIXED_EVENTS if pd.Timestamp(d) in returns.index)
    extreme = [{
        "Event": event, "AnchorStrategy": anchor, "Date": date, "Strategy": s,
        "DailyReturn": returns.at[date, s], "Loss": -returns.at[date, s],
    } for event, anchor, date in events for s in STRATEGIES]
    return {
        "tail_summary": _summary(returns, masks),
        "regime_tail": _summary(returns, regime_masks),
        "performance": pd.DataFrame(performance),
        "own_tails": pd.concat(own, ignore_index=True),
        "same_day_summary": pd.DataFrame(same),
        "same_day_floor": pd.DataFrame(floor_same),
        "extreme_days": pd.DataFrame(extreme),
        "daily_returns": returns,
    }
