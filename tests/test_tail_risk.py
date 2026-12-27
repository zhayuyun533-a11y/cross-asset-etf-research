"""Independent small-sample checks for exact descriptive historical tail risk."""

import numpy as np
import pandas as pd
import pytest

from etf_backtest.tail_risk import analyze, historical_tail, tail_weights, validate_nav


def nav_fixture(n=601, start="2020-01-02"):
    dates = pd.bdate_range(start, periods=n)
    t = np.arange(n - 1)
    r = np.column_stack([
        0.002 * np.sin(t / 7), 0.001 * np.sin(t / 9),
        0.0005 * np.cos(t / 5), 0.0015 * np.cos(t / 13),
    ])
    values = np.vstack([np.ones(4), np.cumprod(1 + r, axis=0)]) * 599.4
    return pd.DataFrame(values, columns=["E", "F", "C", "M"], index=dates)


def test_inverse_cdf_and_fractional_expected_shortfall():
    loss = np.arange(101) / 1000
    got = historical_tail(-loss, 95)
    assert got["N"] == 101 and got["TailWeight"] == 5.05
    assert got["VaR"] == 0.095
    assert got["ES"] == pytest.approx((0.1 + 0.099 + 0.098 + 0.097 + 0.096 + 0.05 * 0.095) / 5.05)
    assert got["Status"] == "limited_lt20"
    w = tail_weights(-loss, 95)
    assert w.sum() == pytest.approx(5.05)
    assert w[-6] == pytest.approx(0.05)
    assert (w[-5:] == 1).all()


def test_integer_quantile_does_not_interpolate():
    got = historical_tail(-np.arange(100) / 1000, 95)
    assert got["VaR"] == 0.094
    assert got["ES"] == pytest.approx(np.mean(np.arange(95, 100) / 1000))


def test_boundary_ties_share_dates_and_preserve_es():
    loss = np.r_[np.zeros(90), np.repeat(0.1, 8), 0.2, 0.3]
    w = tail_weights(-loss, 95)
    assert np.all(w[90:98] == 3 / 8)
    assert np.all(w[-2:] == 1)
    assert w[:90].sum() == 0
    got = historical_tail(-loss, 95)
    assert got["VaR"] == 0.1
    assert got["ES"] == pytest.approx((0.2 + 0.3 + 3 * 0.1) / 5)
    # Reordering tied days cannot alter their inclusion or the estimate.
    permutation = np.random.default_rng(3).permutation(100)
    np.testing.assert_allclose(tail_weights(-loss[permutation], 95), w[permutation])


@pytest.mark.parametrize("n,level,status", [(99, 95, "suppressed_lt5"), (100, 95, "limited_lt20"), (399, 95, "limited_lt20"), (400, 95, "ok"), (499, 99, "suppressed_lt5"), (500, 99, "limited_lt20"), (2000, 99, "ok")])
def test_effective_sample_size_reporting(n, level, status):
    got = historical_tail(np.zeros(n), level)
    assert got["Status"] == status
    if status == "suppressed_lt5":
        assert np.isnan(got["VaR"]) and np.isnan(got["ES"])
    else:
        assert got["VaR"] == got["ES"] == 0


@pytest.mark.parametrize("r", [[], [[0, 0]], [0, np.nan], [np.inf], [-1], [-1.1]])
def test_reject_invalid_returns(r):
    with pytest.raises(ValueError):
        historical_tail(r, 95)


@pytest.mark.parametrize("level", [0, 100, -1, np.nan, np.inf, True, "bad"])
def test_reject_invalid_level(level):
    with pytest.raises(ValueError):
        historical_tail(np.zeros(500), level)


def test_all_gain_samples_keep_signed_loss_quantiles():
    got = historical_tail(np.repeat(0.01, 500), 95)
    assert got["VaR"] == pytest.approx(-0.01)
    assert got["ES"] == pytest.approx(-0.01)
    np.testing.assert_allclose(tail_weights(np.zeros(500), 95), np.repeat(0.05, 500))


def test_initial_implementation_fee_stays_in_performance_but_not_tail():
    nav = nav_fixture(601)
    nav[:] = 540
    got = analyze(nav, expected_calendar=nav.index)
    np.testing.assert_allclose(got["performance"].MDD, -0.1)
    np.testing.assert_allclose(got["performance"].InitialCostReturn, -0.1)
    assert got["performance"].NReturns.eq(600).all()
    full = got["tail_summary"].query("Window == 'full_sample'")
    assert full.VaR.eq(0).all() and full.ES.eq(0).all()
    assert got["daily_returns"].index[0] == nav.index[1]
    assert got["same_day_summary"].MeanReturn.eq(0).all()


def test_four_continuous_windows_and_own_tail_same_day_identity():
    nav = nav_fixture(4700, "2007-12-31")
    got = analyze(nav)
    summary = got["tail_summary"]
    assert len(summary) == 32
    assert set(summary.Window) == {"full_sample", "development", "validation", "holdout"}
    for row in summary.itertuples():
        if row.Status != "suppressed_lt5":
            assert row.ES >= row.VaR - 1e-14
    full = summary.query("Window == 'full_sample'").set_index(["Strategy", "Level"])
    same = got["same_day_summary"]
    for row in same.itertuples():
        assert row.OutperformWeight + row.TieWeight + row.UnderperformWeight == pytest.approx(row.TailWeight)
        if row.Strategy == row.AnchorStrategy:
            assert row.MeanLoss == pytest.approx(full.loc[(row.Strategy, row.Level), "ES"])
    # The first 2008 return uses the previous close, rather than resetting NAV.
    d = got["daily_returns"]
    e = d.loc[d.index.year == 2008, "E"].iloc[0]
    assert e == pytest.approx(nav.E.iloc[1] / nav.E.iloc[0] - 1)
    assert d.index[0] == nav.index[1]
    assert got["extreme_days"].query("Event == 'fixed_2020-03-16'").shape[0] == 4


def test_same_day_comparison_uses_anchor_weights_not_comparator_tail():
    nav = nav_fixture(601)
    r = np.zeros((600, 4))
    r[:30, 0] = -0.05
    r[30:60, 1] = -0.03
    nav.iloc[0] = 600
    nav.iloc[1:] = np.cumprod(1 + r, axis=0) * 600
    got = analyze(nav)
    same = got["same_day_summary"].query("AnchorStrategy == 'E' and Level == 95 and Strategy == 'F'").iloc[0]
    own_f = got["tail_summary"].query("Window == 'full_sample' and Level == 95 and Strategy == 'F'").iloc[0]
    assert same.MeanLoss == 0
    assert own_f.ES == pytest.approx(0.03)
    assert same.OutperformWeight == pytest.approx(30)


@pytest.mark.parametrize("bad", ["zero", "negative", "nan", "inf", "duplicate", "unsorted", "timezone", "intraday", "wrong_columns", "boolean", "missing_day"])
def test_reject_invalid_or_incomplete_nav(bad):
    nav = nav_fixture()
    calendar = nav.index
    if bad in {"zero", "negative", "nan", "inf"}:
        nav.iloc[3, 2] = {"zero": 0, "negative": -1, "nan": np.nan, "inf": np.inf}[bad]
    elif bad == "duplicate":
        nav.index = pd.DatetimeIndex([nav.index[0], *nav.index[:-1]])
    elif bad == "unsorted":
        nav = nav.iloc[::-1]
    elif bad == "timezone":
        nav.index = nav.index.tz_localize("UTC")
    elif bad == "intraday":
        nav.index = nav.index + pd.Timedelta(hours=12)
    elif bad == "wrong_columns":
        nav = nav[["F", "E", "C", "M"]]
    elif bad == "boolean":
        nav["E"] = True
    elif bad == "missing_day":
        nav = nav.drop(nav.index[10])
    with pytest.raises(ValueError):
        validate_nav(nav, calendar)


def regimes_for(nav):
    months = nav.index.to_period("M")
    first = nav.index[~months.duplicated()]
    return pd.DataFrame({
        "Period": months.unique().astype(str),
        "Weak": np.arange(len(first)) % 2,
        "High": np.arange(len(first)) % 3 == 0,
        "RealisedLoss": np.arange(len(first)) % 4 == 0,
        "SignalDate": first - pd.Timedelta(days=1),
        "TradeDate": first,
    })


def test_regimes_use_archived_monthly_labels_without_changing_nav():
    nav = nav_fixture()
    regimes = regimes_for(nav)
    before = nav.copy()
    got = analyze(nav, regimes)
    pd.testing.assert_frame_equal(nav, before)
    state = got["regime_tail"]
    assert len(state) == 48
    assert set(state.Window) == {"Weak=0", "Weak=1", "High=0", "High=1", "RealisedLoss=0", "RealisedLoss=1"}
    for name in ["Weak", "High", "RealisedLoss"]:
        both = state[state.Window.str.startswith(name + "=") & state.Level.eq(95)]
        assert both.groupby("Strategy").N.sum().eq(len(nav) - 1).all()
    altered = regimes.copy()
    altered["RealisedLoss"] = 1 - altered.RealisedLoss.astype(int)
    alternative = analyze(nav, altered)
    pd.testing.assert_frame_equal(got["daily_returns"], alternative["daily_returns"])
    pd.testing.assert_frame_equal(got["tail_summary"], alternative["tail_summary"])


@pytest.mark.parametrize("bad", ["missing", "duplicate", "nan", "nonbinary", "same_day_signal", "bad_trade", "wrong_format", "unsorted"])
def test_reject_missing_ambiguous_or_lookahead_regimes(bad):
    nav = nav_fixture()
    regimes = regimes_for(nav)
    if bad == "missing":
        regimes = regimes.iloc[1:]
    elif bad == "duplicate":
        regimes = pd.concat([regimes, regimes.tail(1)])
    elif bad == "nan":
        regimes.loc[2, "Weak"] = np.nan
    elif bad == "nonbinary":
        regimes.loc[2, "Weak"] = 2
    elif bad == "same_day_signal":
        regimes.loc[2, "SignalDate"] = regimes.loc[2, "TradeDate"]
    elif bad == "bad_trade":
        regimes.loc[2, "TradeDate"] += pd.Timedelta(days=1)
    elif bad == "wrong_format":
        regimes.loc[2, "Period"] += "-01"
    elif bad == "unsorted":
        regimes = regimes.iloc[::-1]
    with pytest.raises(ValueError):
        analyze(nav, regimes)


@pytest.mark.parametrize("capital", [0, -1, np.nan, np.inf, True, "bad"])
def test_reject_invalid_initial_capital(capital):
    with pytest.raises(ValueError):
        analyze(nav_fixture(), initial_capital=capital)


def test_independent_excess_loss_formula_on_skewed_samples():
    rng = np.random.default_rng(593)
    sample = np.clip(rng.standard_t(4, 4528) * 0.01, -0.9, None)
    for level in (95, 99):
        got = historical_tail(sample, level)
        loss = -sample
        quantile = np.quantile(loss, level / 100, method="inverted_cdf")
        excess_es = quantile + np.maximum(loss - quantile, 0).sum() / (len(loss) * (100 - level) / 100)
        assert got["VaR"] == pytest.approx(quantile)
        assert got["ES"] == pytest.approx(excess_es)


def test_tied_same_day_weights_keep_exact_sample_status():
    nav = nav_fixture(401)
    nav[:] = 600
    got = analyze(nav)
    assert got["same_day_summary"].query("Level == 95").Status.eq("ok").all()
    assert got["same_day_summary"].query("Level == 95").TailWeight.eq(20).all()


def test_complete_day_sensitivity_truncates_fraction_without_changing_main_es():
    nav = nav_fixture(102)
    loss = np.arange(101) / 1000
    nav.iloc[0] = 600
    paths = np.cumprod(1 - np.column_stack([loss, loss / 2, loss / 3, loss / 4]), axis=0) * 600
    nav.iloc[1:] = paths
    got = analyze(nav)
    floor = got["same_day_floor"].query("AnchorStrategy == 'E' and Level == 95 and Strategy == 'E'").iloc[0]
    main = got["same_day_summary"].query("AnchorStrategy == 'E' and Level == 95 and Strategy == 'E'").iloc[0]
    assert floor.SelectedDays == 5
    assert floor.MeanLoss == pytest.approx(np.mean(loss[-5:]))
    assert floor.MeanLoss > main.MeanLoss
    assert floor.TieDays == 5
    assert floor.OutperformDays == floor.UnderperformDays == 0
    assert main.TailWeight == 5.05
    assert floor.Status == "limited_lt20"


def test_complete_day_boundary_ties_use_earliest_dates():
    nav = nav_fixture(201)
    r = np.zeros((200, 4))
    # All E returns are tied. F wins only on the earliest ten days.
    r[:10, 1] = 0.02
    r[10:20, 1] = -0.02
    nav.iloc[0] = 600
    nav.iloc[1:] = np.cumprod(1 + r, axis=0) * 600
    got = analyze(nav)
    floor = got["same_day_floor"].query("AnchorStrategy == 'E' and Level == 95 and Strategy == 'F'").iloc[0]
    main = got["same_day_summary"].query("AnchorStrategy == 'E' and Level == 95 and Strategy == 'F'").iloc[0]
    assert floor.SelectedDays == 10
    assert floor.MeanReturn == pytest.approx(0.02)
    assert floor.OutperformDays == 10
    assert floor.TieDays == floor.UnderperformDays == 0
    assert main.MeanReturn == pytest.approx(0, abs=1e-14)
    assert main.SelectedDays == 200


def test_complete_day_sensitivity_suppresses_fewer_than_five_dates():
    got = analyze(nav_fixture(100))["same_day_floor"]
    assert got.SelectedDays.le(4).all()
    assert got.Status.eq("suppressed_lt5").all()
    assert got.MeanReturn.isna().all() and got.MeanLoss.isna().all()
    assert (got.OutperformDays + got.TieDays + got.UnderperformDays).equals(got.SelectedDays)


def test_complete_day_sensitivity_matches_main_for_untied_integer_mass():
    nav = nav_fixture(2001)
    got = analyze(nav)
    floor = got["same_day_floor"].set_index(["AnchorStrategy", "Level", "Strategy"])
    main = got["same_day_summary"].set_index(["AnchorStrategy", "Level", "Strategy"])
    # No material ties at a cutoff in these deterministic sinusoidal paths.
    np.testing.assert_allclose(floor.MeanReturn, main.MeanReturn, atol=1e-14)
    np.testing.assert_allclose(floor.MeanLoss, main.MeanLoss, atol=1e-14)
    np.testing.assert_allclose(floor.SelectedDays, main.TailWeight, atol=1e-14)
    assert floor.Status.eq("ok").all()
