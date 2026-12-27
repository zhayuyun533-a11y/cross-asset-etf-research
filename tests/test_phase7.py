import numpy as np
import pandas as pd
import pytest

try:
    from phase7 import fund, propose, rebalance, risk_match, simulate, bootstrap
    from phase6 import trim, plan
except ImportError:
    from etf_backtest.phase7 import (
        fund,
        propose,
        rebalance,
        risk_match,
        simulate,
        bootstrap,
    )
    from etf_backtest.phase6 import trim, plan


def test_bisection_matches_unit_reduction():
    rng = np.random.default_rng(1037)
    for _ in range(80):
        old = rng.integers(0, 5, size=6)
        p = rng.uniform(0.05, 8.0, 6)
        proposed = rng.integers(1, 50, size=6)
        np.testing.assert_array_equal(
            fund(old, proposed, p, 12, 1, 5), trim(old, proposed, 12, p, 1, 5)
        )


def test_ties_and_minimum():
    p = np.ones(6) * 100
    z = np.zeros(6, dtype=int)
    assert fund(z, np.ones(6, dtype=int), p, 505, 1, 0).tolist() == [0, 1, 1, 1, 1, 1]


def test_report_infeasible_sell():
    with pytest.raises(ArithmeticError):
        fund(np.ones(6, dtype=int), np.zeros(6, dtype=int), np.full(6, 0.5), 0, 1, 0)


def test_legacy_compatibility():
    old = np.array([1, 1, 1, 0, 1, 0])
    w = np.array([1, 1, 1, 0, 1, 0, 2]) / 6
    for mult in [1, 0.01]:
        p = mult * np.array([20, 50, 70, 200, 605, 100.0])
        assert np.array_equal(
            propose(old, p, 800, w, 1, 5), plan(old, 800, p, w, "nearest", 1, 5)
        )


@pytest.mark.parametrize("cash,trade", [(52, False), (53, True), (50, False)])
def test_band(cash, trade):
    assert (
        rebalance(
            np.array([100 - cash, 0, 0, 0, 0, 0]),
            np.ones(6),
            cash,
            np.array([0.5, 0, 0, 0, 0, 0, 0.5]),
            0.02,
        )
        == trade
    )


def test_band_always_allows_entry_and_exit():
    w = np.array([0.01, 0, 0, 0, 0, 0, 0.99])
    assert rebalance(np.zeros(6), np.ones(6), 99, w, 0.02)
    assert rebalance(
        np.array([1, 0, 0, 0, 0, 0]), np.ones(6), 99, np.r_[np.zeros(6), 1], 0.02
    )


def example(execution=100):
    ix = pd.to_datetime(
        [
            "2020-01-31",
            "2020-02-03",
            "2020-02-28",
            "2020-03-02",
            "2020-03-31",
            "2020-04-01",
            "2020-04-30",
        ]
    )
    p = np.full((len(ix), 6), 100.0)
    p[1, 0] = execution
    div = np.zeros_like(p)
    div[[1, 2, 3], 0] = 1
    w = np.array(
        [[1, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 1], [0, 0, 0, 0, 0, 0, 1.0]]
    )
    return ix, p, div, w, 250, np.full(6, 0.01)


def test_decision_is_before_execution():
    a, x, _ = simulate(*example())
    b, y, _ = simulate(*example(180))
    assert x.PlanLotsDBC.iloc[0] == y.PlanLotsDBC.iloc[0]
    assert x.LotsDBC.iloc[0] > y.LotsDBC.iloc[0]
    assert min(a.Cash.min(), b.Cash.min()) >= 0


def test_no_reinvestment_before_credit():
    a, x, stop = simulate(*example(), band=0.02)
    assert not stop and x.Skipped.tolist() == [False, False, True]
    assert a.Earned.iloc[0] == 0 and a.Earned.iloc[2] > 0
    assert a.Released.iloc[:3].sum() == 0 and a.Released.iloc[3] > 0
    assert a.Pending.iloc[-1] == pytest.approx(0)
    assert a.NAV.iloc[-1] == pytest.approx(250 + a.Earned.sum() - a.Fee.sum())


def test_bad_inputs():
    ix, p, d, w, c, lots = example()
    p[1, 1] = np.nan
    with pytest.raises(ValueError):
        simulate(ix, p, d, w, c, lots)


def test_prior_volatility_only():
    m = np.linspace(-1.0, 1.0, 50)
    f = 0.5 * m
    a = risk_match(m, f)
    m[36] = 0.95
    b = risk_match(m, f)
    assert a.MatchedMF.iloc[:36].isna().all()
    assert a.ScaleM.iloc[36] == b.ScaleM.iloc[36] == pytest.approx(0.5)
    assert a.MatchedMF.iloc[36] == pytest.approx(0.0)
    assert b.MatchedMF.iloc[36] > 0


def test_paired_blocks():
    x = np.arange(216) / 1000
    np.testing.assert_allclose(bootstrap(x, x, reps=100), [0, 0], atol=1.0e-13)
    with pytest.raises(ValueError):
        bootstrap(x[:-1], x[:-1])
