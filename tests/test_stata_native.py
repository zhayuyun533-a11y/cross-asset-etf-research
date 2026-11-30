"""Native Stata checks exercise observed paths without requiring licensed CI."""

import csv
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
STATA = os.environ.get("ETF_STATA") or shutil.which("stata-mp") or shutil.which("stata")
pytestmark = pytest.mark.skipif(not STATA, reason="A licensed Stata runtime is optional")


def invoke_native(tmp_path, daily, monthly, capital=10000):
    inputs, outputs = (tmp_path / name for name in ("input with spaces", "outputs"))
    # Batch logs can contain local runtime identity; never place them in a repo.
    logs = Path(tempfile.mkdtemp(prefix="etf-native-private-"))
    inputs.mkdir(parents=True)
    outputs.mkdir()
    daily.to_csv(inputs / "portfolio_daily.csv", index=False)
    monthly.to_csv(inputs / "monthly_returns.csv", index=False)
    launch = logs / "launch.do"
    launch.write_text(f'version 19.0\ndo "{(ROOT / "stata/research.do").as_posix()}" "{inputs.as_posix()}" "{outputs.as_posix()}" {capital}\nexit, clear\n', encoding="utf-8")
    subprocess.run([STATA, "/e" if os.name == "nt" else "-b", "do", str(launch)], cwd=logs, capture_output=True, text=True, timeout=120)
    # Stata's process status may be zero after a do-file error; only this marker proves success.
    return outputs


def fixture(months=30, constant=False, gap=None):
    dates = pd.date_range("2020-01-01", periods=months, freq="MS")
    e = np.asarray([0.01 + 0.008 * math.sin(i * .7) for i in range(months)])
    m = e + ((0 if constant else np.asarray([.003 * math.cos(i * .4) for i in range(months)])) if gap is None else gap)
    rows, monthly = [], []
    for strategy, returns in (("E", e), ("M", m)):
        nav = 10000 * np.cumprod(1 + returns)
        for i, date in enumerate(dates):
            rows.append({"Strategy": strategy, "Date": date.strftime("%Y-%m-%d"), "NAV": nav[i], "DailyReturn": returns[i], "Cost": 0})
            monthly.append({"Strategy": strategy, "Period": date.strftime("%Y-%m"), "StartDate": date.strftime("%Y-%m-%d"), "EndDate": date.strftime("%Y-%m-%d"), "StartValue": 10000 if i == 0 else nav[i-1], "EndValue": nav[i], "Return": returns[i]})
    return pd.DataFrame(rows), pd.DataFrame(monthly)


def test_native_metrics_and_paired_inference(tmp_path):
    daily, monthly = fixture()
    output = invoke_native(tmp_path, daily, monthly)
    assert (output / "completion.csv").is_file(), "Native Stata did not complete; private log retained in fixture directory"
    audit = pd.read_csv(output / "stata_audit.csv").set_index("Strategy")
    for strategy in ("E", "M"):
        path = daily.loc[daily.Strategy.eq(strategy)]
        nav = path.NAV.to_numpy()
        assert audit.at[strategy, "N"] == len(path)
        assert audit.at[strategy, "TotalReturn"] == pytest.approx(nav[-1]/10000 - 1, abs=1e-11)
        assert audit.at[strategy, "Volatility"] == pytest.approx(path.DailyReturn.iloc[1:].std(ddof=1)*math.sqrt(252), abs=1e-11)
    pairs = pd.read_csv(output / "stata_monthly_pairs.csv")
    assert len(pairs) == 30
    np.testing.assert_allclose(pairs.Difference, pairs.MReturn-pairs.EReturn, atol=1e-13)
    inference = pd.read_csv(output / "stata_inference.csv")
    assert list(inference.Lag) == [3, 6, 12]
    assert inference.Status.eq("ok").all()
    assert inference.loc[inference.Lag.eq(6), "Primary"].item() == 1
    assert (inference.Lower95 < inference.MeanDifference).all()
    assert (inference.Upper95 > inference.MeanDifference).all()


def test_native_initial_fee_peak_and_recovery(tmp_path):
    dates = ["2020-01-02", "2020-01-03", "2020-01-06", "2020-01-07"]
    navs = {"E": [9990, 9000, 9500, 10000], "M": [10000, 11000, 9900, 10000]}
    rows = []
    months = []
    for strategy, nav in navs.items():
        for i, date in enumerate(dates):
            rows.append({"Strategy": strategy, "Date": date, "NAV": nav[i], "DailyReturn": nav[i]/(10000 if i==0 else nav[i-1])-1, "Cost": 10 if i==0 and strategy=="E" else 0})
        months.append({"Strategy": strategy, "Period": "2020-01", "StartDate": dates[0], "EndDate": dates[-1], "StartValue":10000, "EndValue":nav[-1], "Return":nav[-1]/10000-1})
    output = invoke_native(tmp_path, pd.DataFrame(rows), pd.DataFrame(months))
    assert (output / "completion.csv").is_file()
    event = pd.read_csv(output / "stata_recovery.csv").set_index("Strategy")
    assert event.at["E", "Peak"] == dates[0]
    assert event.at["E", "Trough"] == dates[1]
    assert event.at["E", "Recovery"] == dates[3]
    assert event.at["E", "PeakIsInitialCapital"] == 1
    assert event.at["E", "TroughToRecoveryDays"] == 4
    assert event.at["E", "PeakToRecoveryDays"] == 5
    assert event.at["M", "RecoveryStatus"] == "unrecovered"
    inf = pd.read_csv(output / "stata_inference.csv")
    assert inf.Status.eq("insufficient_history").all()
    assert inf.SE.isna().all()


@pytest.mark.parametrize("gap", [0, .003])
def test_native_constant_gap_has_no_manufactured_significance(tmp_path, gap):
    daily, monthly = fixture(constant=True, gap=gap)
    output = invoke_native(tmp_path, daily, monthly)
    assert (output / "completion.csv").is_file()
    inference = pd.read_csv(output / "stata_inference.csv")
    assert inference.Status.eq("constant_difference").all()
    assert inference.SE.eq(0).all()
    assert inference.PValue.isna().all()
    assert inference.Lower95.eq(inference.Upper95).all()
    np.testing.assert_allclose(inference.MeanDifference, gap, atol=1e-14)
    recovery = pd.read_csv(output / "stata_recovery.csv")
    assert recovery.RecoveryStatus.eq("no_drawdown").all()
    assert recovery.Recovery.isna().all()


@pytest.mark.parametrize("fault", ["duplicate", "unpaired", "gap", "bad_return", "bad_nav", "different_dates", "wrong_month", "bad_month_start", "bad_month_value", "negative_cost", "missing_cost"])
def test_native_rejects_invalid_input_without_completion(tmp_path, fault):
    daily, monthly = fixture()
    if fault == "duplicate": monthly = pd.concat([monthly,monthly.iloc[:1]])
    elif fault == "unpaired": monthly = monthly.iloc[1:]
    elif fault == "gap": monthly = monthly.loc[~monthly.Period.eq("2020-03")]
    elif fault == "bad_return": daily.loc[0,"DailyReturn"] = .5
    elif fault == "bad_nav": daily.loc[0,"NAV"] = 0
    elif fault == "different_dates": daily.loc[0,"Date"] = "2019-12-31"
    elif fault == "wrong_month": monthly.loc[monthly.Period.eq("2020-03"),"Period"] = "2020-13"
    elif fault == "bad_month_start": monthly.loc[0,"StartDate"] = "2020-01-02"
    elif fault == "bad_month_value": monthly.loc[0,"EndValue"] += 1
    elif fault == "negative_cost": daily.loc[0,"Cost"] = -1
    elif fault == "missing_cost": daily.loc[0,"Cost"] = np.nan
    output = invoke_native(tmp_path, daily, monthly)
    assert not (output / "completion.csv").exists()
