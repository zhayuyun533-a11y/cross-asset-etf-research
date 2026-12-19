"""Synthetic checks for the historical attribution engine. No network or vendor data."""

import numpy as np
import pandas as pd
import pytest

try:
    from etf_backtest.phase8 import attribution, market_states, decompose
except ModuleNotFoundError:
    from phase8 import attribution, market_states, decompose


def fixture():
    d = pd.to_datetime(
        ["2020-12-31", "2021-01-04", "2021-01-29", "2021-02-01", "2021-02-26"]
    )
    c = pd.DataFrame(
        {"A": [30.0, 100, 110, 90, 80], "B": [60.0, 50, 45, 42, 40]}, index=d
    )
    div = c * 0
    div.iloc[1, 0] = 7.0
    div.iloc[3] = [1.0, 2.0]
    pos = pd.DataFrame({"A": [2.0, 0.0], "B": [0.0, 1.5]}, index=d[[1, 3]])
    return c, div, pos


def test_ex_date_prior_shares_and_execution_return():
    x = attribution(*fixture(), 600, fee_bp=0)
    assert x.PriceUSD.tolist() == [20.0, 0.0, -40.0, -3.0]
    assert x.DivUSD.tolist() == [0.0, 0.0, 2.0, 0.0]
    assert x.OpeningUSD.tolist() == [600.0, 600.0, 620.0, 620.0]
    assert x.ClosingUSD.iloc[-1] == 579.0
    np.testing.assert_allclose(x.NetPP.iloc[-2:], np.array([-38, -3]) / 6.2)


def test_minimum_commission_slippage_and_fractional_shares():
    x = attribution(*fixture(), 600, minimum=1, slip_bp=5)
    assert x.FeeUSD.tolist() == [-1.0, 0.0, -1.0, -1.0]
    np.testing.assert_allclose(x.SlipUSD, [-0.1, 0, -0.09, -0.0315])
    assert x.ClosingUSD.iloc[-1] == pytest.approx(579 - 3 - 0.2215)


def test_flat_holdings_no_fresh_fees():
    c, d, p = fixture()
    p.iloc[1] = p.iloc[0]
    x = attribution(c, d, p, 600, minimum=1)
    assert x.FeeUSD.sum() == -1 and x.ClosingUSD.iloc[-1] == 561.0


def test_comparison_keeps_each_denominator():
    c, d, p = fixture()
    a = attribution(c, d, p, 600)
    b = attribution(c, d, p / 2, 600)
    diff = decompose(a, b, 0.7)
    assert diff.NetUSD.sum() == pytest.approx(
        a.ClosingUSD.iloc[-1] - b.ClosingUSD.iloc[-1]
    )
    assert diff.AlphaPP.sum() == pytest.approx(a.NetPP.sum() - 0.7 * b.NetPP.sum())
    with pytest.raises(ValueError):
        decompose(a, b.iloc[::-1], 0.7)


@pytest.mark.parametrize(
    "bad",
    ["negative", "missing", "duplicate", "gap", "symbol", "month", "unsorted", "fee"],
)
def test_reject_bad_ledger(bad):
    c, d, p = fixture()
    if bad == "negative":
        p.iloc[0, 0] = -1.0
    if bad == "missing":
        d.iloc[0, 0] = np.nan
    if bad == "duplicate":
        c.index = [c.index[0]] * len(c)
    if bad == "gap":
        p = p.iloc[:-1]
    if bad == "symbol":
        d = d[["B", "A"]]
    if bad == "month":
        p.index = c.index[[2, 3]]
    if bad == "unsorted":
        c = c.iloc[::-1]
    with pytest.raises(ValueError):
        attribution(c, d, p, 600, minimum=-1 if bad == "fee" else 0)


def test_no_same_month_information():
    idx = pd.bdate_range("2019-01-01", "2020-02-28")
    g = pd.Series(1.0001, index=idx)
    starts = pd.to_datetime(["2020-01-01", "2020-02-03"])
    a = market_states(g, starts)
    g.loc[starts[0]] = 0.5
    b = market_states(g, starts)
    assert b.RealisedLoss.iloc[0] == 1 and a.RealisedLoss.iloc[0] == 0
    assert b.Weak.tolist() == [0, 1] and b.High.tolist() == [0, 1]
    np.testing.assert_allclose(a.Prior12.iloc[0], b.Prior12.iloc[0])
    assert b.Vol63.iloc[0] == a.Vol63.iloc[0]


def test_zero_trend_and_incomplete_warmup():
    idx = pd.bdate_range("2019-01-01", "2020-01-31")
    g = pd.Series(1.0, index=idx)
    start = pd.to_datetime(["2020-01-01"])
    s = market_states(g, start)
    assert s.Weak.iat[0] == 1 and s.RealisedLoss.iat[0] == 0
    with pytest.raises(ValueError):
        market_states(g.iloc[100:], start)
