"""The Python comparison and archived replay share one opt-in Stata format."""
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from etf_backtest import cli, demo


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("stata_check", ROOT / "stata/run.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def exported(tmp_path):
    target = tmp_path / "demo with spaces"
    assert demo.main([str(target), "--export-stata"]) == 0
    return target / "results"


def test_export_reuses_paths_and_keeps_original_tables(tmp_path, monkeypatch):
    original = tmp_path / "original"
    assert demo.main([str(original)]) == 0
    out = tmp_path / "new"
    calls = []
    backtest = cli.run_backtest

    def counted(prices, weights, capital, rate, **kwargs):
        calls.append(rate)
        return backtest(prices, weights, capital, rate, **kwargs)

    monkeypatch.setattr(cli, "run_backtest", counted)
    assert demo.main([str(out), "--export-stata"]) == 0
    assert len(calls) == 8
    for path in (original / "results").glob("*.csv"):
        assert path.read_bytes() == (out / "results" / path.name).read_bytes()
    assert "stata_inputs" not in read(original / "results/run_manifest.json")
    assert not (original / "results/stata_inputs").exists()


def test_fees_dates_hashes_and_reconciliation(exported):
    root = read(exported / "run_manifest.json")
    sensitivity = pd.read_csv(exported / "fee_sensitivity.csv").set_index("Cost (bp)")
    assert set(root["stata_inputs"]) == {f"fee_{bp}bp" for bp in [0, 5, 10, 20]}
    for name, entry in root["stata_inputs"].items():
        path = exported / "stata_inputs" / name
        assert {p.name for p in path.iterdir()} == set(runner.INPUTS)
        meta = read(path / "manifest.json")
        assert entry["manifest_sha256"] == sha256((path / "manifest.json").read_bytes()).hexdigest()
        assert meta["fee_bp"] == entry["fee_bp"]
        assert meta["source_hashes"]["prices"] == root["inputs"]["prices"]["sha256"]
        assert meta["first_close"] == root["first_close"] and meta["last_close"] == root["last_close"]
        assert meta["input_kind"] == "synthetic" and meta["currency"] == "USD"
        assert meta["table_hashes"] == runner.hashes(path, runner.INPUTS[:-1])
        daily = pd.read_csv(path / "portfolio_daily.csv")
        monthly = pd.read_csv(path / "monthly_returns.csv")
        stats = pd.read_csv(path / "summary.csv").set_index("Strategy")
        assert not daily.duplicated(["Strategy", "Date"]).any()
        assert not monthly.duplicated(["Strategy", "Period"]).any()
        for s in ["E", "M"]:
            d = daily[daily.Strategy.eq(s)]
            m = monthly[monthly.Strategy.eq(s)]
            assert list(m.Period) == list(pd.period_range("2023-01", "2024-12", freq="M").astype(str))
            assert m.StartValue.iloc[0] == 600
            np.testing.assert_allclose(m.StartValue.iloc[1:], m.EndValue.iloc[:-1])
            np.testing.assert_allclose(m.Return, m.EndValue/m.StartValue-1, atol=1e-14)
            assert d.NAV.iloc[0] == pytest.approx(600 - d.Cost.iloc[0])
            assert (d.Cost.sum() > 0) == (entry["fee_bp"] > 0)
            assert (1 + m.Return).prod() == pytest.approx(d.NAV.iloc[-1]/600)
            assert stats.at[s, "Volatility"] == pytest.approx(d.DailyReturn.iloc[1:].std()*np.sqrt(252))
            assert stats.at[s, "CAGR"] == pytest.approx(sensitivity.at[entry["fee_bp"], s])


@pytest.mark.parametrize("fee", ["12.5", "10", "0"])
def test_user_fee_is_separate_and_does_not_expand_comparison(exported, tmp_path, fee):
    path = tmp_path / "custom"
    args = ["compare", "--prices", str(exported.parent / "prices.csv"), "--tickers", *demo.TICKERS,
            "--start", demo.START_MONTH, "--end", demo.END_MONTH, "--input-kind", "synthetic",
            "--fee-bp", fee, "--output-dir", str(path), "--export-stata"]
    assert cli.main(args) == 0
    assert set(read(path / "run_manifest.json")["stata_inputs"]) == {
        f"fee_{bp}bp" for bp in ["0", "5", "10", "20", fee]
    }
    summary = pd.read_csv(path / "stata_inputs" / f"fee_{fee}bp" / "summary.csv")
    assert summary.FeeBP.eq(float(fee)).all()
    assert set(pd.read_csv(path / "fee_comparison.csv")["Cost (bp)"]) == {10, float(fee)}


@pytest.mark.parametrize("defect", ["duplicate", "missing_month", "fee", "swapped"])
def test_changed_input_stops_before_execution(exported, tmp_path, defect, monkeypatch):
    path = exported / "stata_inputs/fee_10bp"
    monthly = path / "monthly_returns.csv"
    if defect == "fee":
        meta = read(path / "manifest.json")
        meta["fee_bp"] = 0
        (path / "manifest.json").write_text(json.dumps(meta))
    elif defect == "swapped":
        monthly.write_bytes((path.parent / "fee_5bp/monthly_returns.csv").read_bytes())
    else:
        frame = pd.read_csv(monthly)
        if defect == "duplicate":
            frame = pd.concat([frame, frame.head(1)])
        else:
            frame = frame[frame.Period.ne("2023-08")]
        frame.to_csv(monthly, index=False)
    monkeypatch.setattr(runner.subprocess, "run", lambda *a, **k: pytest.fail("Should stop before Stata"))
    with pytest.raises(ValueError):
        runner.run_stata(path, tmp_path / "single", stata="unused")
    with pytest.raises(ValueError):
        runner.run_all(exported, tmp_path / "batch", stata="unused")
    assert not (tmp_path / "single").exists() and not (tmp_path / "batch").exists()


def test_archived_replay_exports_one_continuous_path(tmp_path):
    source = tmp_path / "replay"
    subprocess.run([sys.executable, str(ROOT / "examples/generate_demo.py"), str(source)], check=True)
    out = tmp_path / "report"
    assert cli.main(["--prices", str(source/"prices.csv"), "--dev-e", str(source/"dev-e.csv"),
                     "--dev-m", str(source/"dev-m.csv"), "--input-kind", "synthetic",
                     "--output-dir", str(out), "--export-stata"]) == 0
    path = out / "stata_inputs/fee_10bp"
    assert set(read(path / "manifest.json")["source_hashes"]) == {"prices","dev_e","dev_m"}
    monthly = pd.read_csv(path / "monthly_returns.csv")
    assert len(monthly) == 432
    if os.getenv("ETF_STATA"):
        # A 17-digit NAV peak used to round when passed through Stata macro text.
        verified = runner.run_stata(path, tmp_path / "replay-verified")
        recovery = pd.read_csv(verified / "stata_recovery.csv").set_index("Strategy")
        assert recovery.at["M", "Peak"] == "2017-04-17"
        assert read(verified / "stata_manifest.json")["paired_months"] == 216
    for s in ["E", "M"]:
        m = monthly[monthly.Strategy.eq(s)].set_index("Period")
        for year in (2016, 2021):
            assert m.at[f"{year}-01","StartValue"] == m.at[f"{year-1}-12","EndValue"]


@pytest.mark.skipif(not os.getenv("ETF_STATA"), reason="Requires local Stata")
def test_native_batch(exported, tmp_path):
    out = tmp_path / "all fees"
    runner.main(["--run-dir", str(exported), "--output-dir", str(out)])
    for bp in [0, 5, 10, 20]:
        path = out / f"fee_{bp}bp"
        manifest = read(path / "stata_manifest.json")
        assert manifest["fee_bp"] == bp and manifest["paired_months"] == 24
        assert manifest["verification"]["status"] == "passed"
        assert manifest["input_hashes"] == runner.hashes(exported / "stata_inputs" / path.name, runner.INPUTS)
        assert len(pd.read_csv(path / "stata_monthly_pairs.csv")) == 24
    assert not list(out.rglob("*.log"))


def test_no_drawdown_and_ongoing_peak(tmp_path):
    # E loses only its initial fee. A zero momentum signal leaves M entirely in cash.
    dates = pd.date_range("2022-12-01", "2024-01-31", freq="B")
    prices = tmp_path / "flat.csv"
    pd.DataFrame({"Date": dates, "Ticker": "FLAT", "Adj Close": 100}).to_csv(prices, index=False)
    out = tmp_path / "flat"
    assert cli.main(["compare", "--prices", str(prices), "--tickers", "FLAT", "--start", "2024-01",
                     "--end", "2024-01", "--input-kind", "synthetic", "--export-stata",
                     "--output-dir", str(out)]) == 0
    folder = out / "stata_inputs/fee_10bp"
    events = pd.read_csv(folder / "recovery.csv").set_index("Strategy")
    assert events.at["M","RecoveryStatus"] == "no_drawdown"
    assert pd.isna(events.at["M","Peak"]) and events.at["M","OngoingDays"] == 0
    assert events.at["E","RecoveryStatus"] == "unrecovered"
    assert events.at["E","PeakIsInitialCapital"] and events.at["E","OngoingDays"] == 30
    assert pd.isna(events.at["E","Recovery"])
    if os.getenv("ETF_STATA"):
        verified = runner.run_stata(folder, tmp_path / "flat-check")
        assert pd.read_csv(verified / "stata_inference.csv").Status.eq("insufficient_history").all()


def test_an_incomplete_batch_is_never_published(exported, monkeypatch, tmp_path):
    calls = []
    out = tmp_path / "partial"

    def stop_on_second(source, destination, *, stata):
        calls.append(source.name)
        if len(calls) == 2:
            raise RuntimeError("second fee failed")
        destination.mkdir()
        (destination/"stata_manifest.json").write_text(json.dumps({
            "fee_bp": 0, "paired_months": 24, "input_hashes": runner.hashes(source, runner.INPUTS),
            "verification": {"status": "passed"},
        }))
        return destination

    monkeypatch.setattr(runner, "run_stata", stop_on_second)
    with pytest.raises(RuntimeError, match="second fee"):
        runner.run_all(exported, out)
    assert len(calls) == 2 and not out.exists()
    assert not list(tmp_path.glob(".etf-stata-all-*"))
    out.mkdir()
    with pytest.raises(FileExistsError):
        runner.run_all(exported, out)


def test_changed_parent_or_symlink_is_rejected(exported, tmp_path):
    manifest = exported / "run_manifest.json"
    data = read(manifest)
    data["first_close"] = "2000-01-01"
    manifest.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="do not match"):
        runner.run_all(exported, tmp_path / "dates")
    link = tmp_path / "symlink"
    link.symlink_to(exported, target_is_directory=True)
    with pytest.raises(ValueError, match="symbolic"):
        runner.run_all(link, tmp_path / "links")


def test_entry_fee_detects_consistently_mislabelled_tables(exported):
    path = exported / "stata_inputs/fee_10bp"
    meta = read(path / "manifest.json")
    meta["fee_bp"] = 20
    table = path / "summary.csv"
    summary = pd.read_csv(table)
    summary["FeeBP"] = 20
    summary.to_csv(table, index=False)
    meta["table_hashes"]["summary.csv"] = sha256(table.read_bytes()).hexdigest()
    (path / "manifest.json").write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="entry fee"):
        runner.settings(path)


def test_monthly_reconciliation_detects_incorrect_native_results(exported, tmp_path):
    path = exported / "stata_inputs/fee_10bp"
    source = pd.read_csv(path / "monthly_returns.csv")
    frame = source.pivot(index="Period", columns="Strategy", values="Return")
    pairs = frame.rename(columns={"E": "EReturn", "M": "MReturn"})
    pairs["Difference"] = pairs.MReturn - pairs.EReturn
    pairs.to_csv(tmp_path / "stata_monthly_pairs.csv")
    runner.verify_monthly_pairs(path, tmp_path)
    pairs.loc["2023-01", "Difference"] += .01
    pairs.to_csv(tmp_path / "stata_monthly_pairs.csv")
    with pytest.raises(ValueError, match="Difference"):
        runner.verify_monthly_pairs(path, tmp_path)
