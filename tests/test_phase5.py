import numpy as np
import pandas as pd
import pytest


from etf_backtest.phase5 import simulate, targets, excursions, accrual, all_events
from etf_backtest.core import TICKERS, run_backtest


def prices():
    dates = pd.bdate_range("2006-12-01", "2011-04-30")
    return pd.DataFrame(
        np.cumprod(
            1 + np.random.default_rng(12).normal(0, 0.008, (len(dates), 6)), axis=0
        ),
        index=dates,
        columns=TICKERS,
    )


def test_fixed_rolling():
    p = prices()
    w = targets(p)
    np.testing.assert_allclose(w["F"].Cash, 1 / 3)
    np.testing.assert_allclose(w["F"].iloc[:, :6], 1 / 9)
    np.testing.assert_allclose(
        w["R"].Cash.iloc[12:], w["M"].Cash.shift().rolling(12).mean().iloc[12:]
    )
    np.testing.assert_allclose(w["C"].Cash, w["M"].Cash)
    p.loc["2009-05-01":] *= 12
    v = targets(p)
    for k in w:
        pd.testing.assert_frame_equal(v[k].loc[:"2009-05"], w[k].loc[:"2009-05"])


def test_signal_strict_sign_and_gap():
    p = prices()
    p.iloc[:] = 1.0
    assert (targets(p)["M"].Cash == 1).all()
    with pytest.raises(ValueError):
        targets(p[p.index.to_period("M") != pd.Period("2009-05")])


@pytest.mark.parametrize("name", list("EFCMR"))
def test_engine_zero(name):
    p = prices()
    weights = targets(p)[name]
    sub = p.loc["2008":]
    a, tr = simulate(sub, weights, 10, pd.Series(1.0, index=sub.index))
    b = run_backtest(sub, weights, 600, 0.001)
    np.testing.assert_allclose(a[b.columns], b)
    np.testing.assert_allclose(tr.FeeUSD, tr.TradedUSD * 0.001, atol=1e-10)
    np.testing.assert_allclose(a.Interest, 0)


def test_accrual_weekend_month_and_floor():
    d = pd.DatetimeIndex(["2021-01-29", "2021-02-01", "2021-02-02"])
    rates = pd.Series(
        [3.6, 0.15], index=pd.period_range("2020-11", "2020-12", freq="M")
    )
    f, a = accrual(d, rates, 0)
    assert len(a) == 4
    np.testing.assert_allclose(f, [1, (1.0001) ** 3, 1 + 0.15 / 36000], rtol=1e-14)
    assert accrual(d, rates, 50)[0].iloc[-1] == 1.0
    with pytest.raises(ValueError):
        accrual(d, rates.iloc[:1], 0)


def test_interest_before_trade():
    dates = pd.DatetimeIndex(["2020-01-31", "2020-02-03", "2020-02-04"])
    p = pd.DataFrame(1.0, index=dates, columns=TICKERS)
    w = pd.DataFrame(
        [[0.0] * 6 + [1.0], [1 / 6] * 6 + [0.0]],
        index=dates[:2],
        columns=list(TICKERS) + ["Cash"],
    )
    h, _ = simulate(p, w, 0, pd.Series([1.0, 1.01, 1.02], index=dates))
    np.testing.assert_allclose(h.Interest, [0, 6, 0])
    np.testing.assert_allclose(h["Close Value"], [600, 606, 606])


def test_crossings_ties_and_censoring():
    assert excursions([100, 100, 90, 95, 86, 86, 91, 101, 89]) == [
        (1, 2, 4, 7),
        (7, 8, 8, None),
    ]
    assert excursions([100, 91, 100]) == []
    assert excursions([100, 90, 100]) == [(0, 1, 1, 2)]
    dates = pd.date_range("2010-01-01", periods=5)
    paths = {
        k: pd.DataFrame(
            {"Close Value": [610, 620, 550, 540, 560], "CashWeight": 0.3}, index=dates
        )
        for k in "EFCM"
    }
    ev = all_events(paths)
    assert len(ev) == 4 and all(
        row["Status"] == "open"
        and row["ReboundPct"] is None
        and row["RegainStatus"] == "open"
        for row in ev
    )
