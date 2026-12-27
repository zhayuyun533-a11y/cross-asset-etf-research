import numpy as np
import pandas as pd
import pytest

try:
    from phase6 import cost, plan, fill, simulate_lots
except ImportError:
    from etf_backtest.phase6 import cost, plan, fill, simulate_lots


def test_minimum_is_per_traded_ticker():
    fee, slip = cost(np.array([-1, 2, 0]), np.array([30.0, 1200.0, 50.0]), 1, 5)
    assert fee == pytest.approx(3.4)
    assert slip == pytest.approx(1.215)


def test_rounding_compares_cash_and_does_not_buy_zero_signal():
    px = np.array([101.0, 90.0, 200.0, 200.0, 200.0, 200.0])
    w = np.array([0.5, 0.5, 0, 0, 0, 0, 0])
    empty = np.zeros(6, dtype=int)
    assert plan(empty, 200.0, px, w, "nearest", 0, 0).tolist() == [1, 1, 0, 0, 0, 0]
    assert plan(empty, 200.0, px, w, "floor", 0, 0).tolist() == [0, 1, 0, 0, 0, 0]


def test_sells_fund_buys_with_gap():
    px = np.array([100.0, 101.0, 60.0, 10.0, 10.0, 10.0])
    old = np.array([1, 0, 0, 0, 0, 0])
    q, c, f, s = fill(old, np.array([0, 1, 1, 0, 0, 0]), 0.0, px, 1, 0, True)
    assert q.tolist() == [0, 0, 1, 0, 0, 0]
    assert (c, f, s) == (38, 2, 0)


def run(lag=1, days=30, px1=100, rate=1.0):
    ix = pd.to_datetime(
        [
            "2023-01-31",
            "2023-02-01",
            "2023-02-02",
            "2023-02-28",
            "2023-03-01",
            "2023-03-02",
            "2023-03-31",
        ]
    )
    px = np.full((len(ix), 6), 100.0)
    px[1, 0] = px1
    div = np.zeros_like(px)
    div[[1, 3, 4, 6], 0] = 1
    w = np.array([[1, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 1.0]])
    return simulate_lots(
        ix,
        px,
        div,
        w,
        np.array([0, 3]),
        np.r_[1, np.full(6, rate)],
        250,
        "nearest",
        0,
        0,
        lag,
        days,
        "Zero",
    )


def test_precommitted_quantity_survives_price_shock():
    a, left = run()
    b, right = run(px1=135)
    assert left.PlannedDBC.tolist() == right.PlannedDBC.tolist() == [2, 0]
    assert right.HeldDBC.iloc[0] == 1 and right.CutShares.iloc[0] == 1
    assert b.Cash.min() >= 0


def test_lag_two_does_not_use_intervening_close():
    a, t = run(lag=2, px1=2)
    assert t.HeldDBC.tolist() == [2, 0]
    assert str(t.TradeDate.iloc[0].date()) == "2023-02-02"
    assert a.NAV.iloc[0] == 250


@pytest.mark.parametrize("days", [0, 30, 60])
def test_ex_date_before_sale_buy_not_entitled_pending(days):
    a, t = run(days=days)
    assert a.Earned.tolist() == [0, 0, 2, 2, 0, 0]
    assert a.Pending.iloc[-1] == (4 if days == 60 else 0)
    assert a.Released.sum() + a.Pending.iloc[-1] == 4
    assert a.NAV.iloc[-1] == pytest.approx(253.6)
    if days == 30:
        assert a.Released.iloc[-1] == 4


def test_interest_excludes_unavailable_dividends():
    a, _ = run(days=60, rate=1.01)
    np.testing.assert_allclose(a.Interest.iloc[1:], a.Cash.iloc[:-1] * 0.01)
    assert a.Pending.iloc[-1] == 4


def test_bad_target_rejected():
    with pytest.raises(ValueError):
        plan(np.zeros(6), 200, np.ones(6), np.ones(7), "nearest", 0, 0)
