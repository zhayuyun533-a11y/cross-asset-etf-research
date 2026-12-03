"""External exposure proxies need one prior month-end, not a momentum warmup."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
R = os.environ.get("ETF_RSCRIPT") or shutil.which("Rscript")
pytestmark = [pytest.mark.native_r, pytest.mark.skipif(not R, reason="Native R runtime is optional")]


def invoke(*args, cwd=ROOT):
    return subprocess.run(
        [R, str(ROOT / "r/run.R"), *map(str, args)],
        cwd=cwd, capture_output=True, text=True, timeout=180,
    )


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    output = tmp_path_factory.mktemp("short-proxies") / "source"
    result = invoke("demo", "--output-dir", output)
    assert result.returncode == 0, result.stderr
    return output


def proxy_snapshot(demo, directory, fault=None):
    prices = pd.read_csv(demo / "_inputs/prices.csv")
    prices = prices[prices.Date >= "2016-12-30"].copy()
    if fault == "prior_month_end":
        prices = prices[prices.Date != "2016-12-30"]
    elif fault == "study_date":
        prices = prices[~((prices.Date == "2017-02-08") & (prices.Ticker == "DEMOETF2"))]
    elif fault == "invalid_date":
        prices.loc[prices.Date == "2017-02-08", "Date"] = "2017-02-30"
    path = directory / "proxies.csv"
    prices.to_csv(path, index=False)
    record = {
        "input_kind": "synthetic",
        "source": {"provider": "Deterministic fictional test proxies", "currency": "USD", "price_field": "adjusted close"},
        "requested": {"tickers": ["DEMOETF1", "DEMOETF2", "DEMOETF3"]},
        "normalized": {"sha256": hashlib.sha256(path.read_bytes()).hexdigest()},
    }
    provenance = directory / "proxy-provenance.json"
    provenance.write_text(json.dumps(record))
    return path, provenance


def check_report_setup(source, exposure, directory):
    """Run the report's real validation chunk without requiring a Quarto install."""
    script = directory / "report-setup.R"
    script.write_text('''
args <- commandArgs(TRUE)
params <- list(exposure_dir=args[3])
run_dir <- args[2]
manifest <- jsonlite::fromJSON(file.path(run_dir,"manifest.json"),simplifyVector=FALSE)
tables <- list(monthly_returns=read.csv(file.path(run_dir,"monthly_returns.csv"),stringsAsFactors=FALSE))
summary <- read.csv(file.path(run_dir,"summary.csv"),stringsAsFactors=FALSE)
lines <- readLines(file.path(args[1],"r","exposure-report.qmd"),warn=FALSE)
last <- which(lines=="```")[1]
eval(parse(text=lines[2:(last-1)]))
cat(model_label_exposure("non_estimable"),"\\n")
cat(jsonlite::toJSON(exposure_public_metadata$reconciliation,auto_unbox=TRUE),"\\n")
''')
    return subprocess.run([R, str(script), str(ROOT), str(source), str(exposure)],
                          cwd=directory, capture_output=True, text=True, timeout=30)


def refresh_exposure_hashes(directory, filenames):
    path = directory / "exposure_manifest.json"
    metadata = json.loads(path.read_text())
    for name in filenames:
        metadata["output_hashes"][name] = hashlib.sha256((directory / name).read_bytes()).hexdigest()
    path.write_text(json.dumps(metadata))


def test_complete_proxy_prices_starting_at_prior_month_end_are_sufficient(demo, tmp_path):
    prices, provenance = proxy_snapshot(demo, tmp_path)
    output = tmp_path / "exposure"
    result = invoke("exposure", "--run-dir", demo, "--output-dir", output,
                    "--proxy-prices", prices, "--proxy-provenance", provenance)
    assert result.returncode == 0, result.stderr
    panel = pd.read_csv(output / "market_panel.csv")
    assert len(panel) == 108 and panel.IncludeInRegression.sum() == 107
    models = pd.read_csv(output / "factor_coefficients.csv")
    assert models.Status.eq("ok").all()
    assert (output / "attribution_monthly.csv").is_file()


@pytest.mark.parametrize("fault", ["prior_month_end", "study_date", "invalid_date"])
def test_proxy_coverage_errors_reject_atomically(demo, tmp_path, fault):
    prices, provenance = proxy_snapshot(demo, tmp_path, fault)
    output = tmp_path / "rejected"
    result = invoke("exposure", "--run-dir", demo, "--output-dir", output,
                    "--proxy-prices", prices, "--proxy-provenance", provenance)
    assert result.returncode != 0
    assert any(word in result.stderr.lower() for word in ("proxy", "price", "date", "close"))
    assert not output.exists()


def test_large_capital_exposure_declares_scale_aware_reconciliation(demo, tmp_path):
    source = tmp_path / "large-source"
    result = invoke("compare", "--prices", demo / "_inputs/prices.csv",
                    "--tickers", "DEMOETF1", "DEMOETF2", "DEMOETF3",
                    "--start", "2017-01", "--end", "2025-12", "--input-kind", "synthetic",
                    "--initial-capital", "1000000000", "--output-dir", source)
    assert result.returncode == 0, result.stderr
    output = tmp_path / "large-exposure"
    result = invoke("exposure", "--run-dir", source, "--output-dir", output)
    assert result.returncode == 0, result.stderr
    reconciliation = json.loads((output / "exposure_manifest.json").read_text())["reconciliation"]
    assert reconciliation["status"] == "passed"
    assert reconciliation["daily_money_tolerance"] == 1e-7
    assert reconciliation["daily_money_relative_tolerance"] == 1e-10
    assert reconciliation["daily_money_scale"] == "reference_nav"
    assert reconciliation["daily_reconciliation_max_error"] > reconciliation["daily_money_tolerance"]
    # Independent CSV rounding can differ by a few floating-point ULPs at this
    # scale; the report must apply the same NAV-relative allowance as replay.
    path = output / "attribution_monthly.csv"
    attribution = pd.read_csv(path)
    attribution.StartNAV += 1e-6
    attribution.EndNAV += 1e-6
    attribution.to_csv(path, index=False)
    refresh_exposure_hashes(output, [path.name])
    report = check_report_setup(source, output, tmp_path)
    assert report.returncode == 0, report.stderr
    public_reconciliation = json.loads(report.stdout.splitlines()[-1])
    assert public_reconciliation["daily_money_relative_tolerance"] == 1e-10
    assert public_reconciliation["daily_money_scale"] == "reference_nav"


def test_report_setup_keeps_non_estimable_model_status_with_valid_contributions(demo, tmp_path):
    output = tmp_path / "exposure"
    result = invoke("exposure", "--run-dir", demo, "--output-dir", output)
    assert result.returncode == 0, result.stderr
    for filename, numeric in [
        ("factor_coefficients.csv", ["Estimate", "SE", "Lower95", "Upper95", "PValue"]),
        ("factor_diagnostics.csv", ["R2", "AdjustedR2", "ResidualSD"]),
    ]:
        path = output / filename
        frame = pd.read_csv(path)
        frame.loc[frame.Model.eq("E"), "Status"] = "non_estimable"
        frame.loc[frame.Model.eq("E"), numeric] = float("nan")
        frame.to_csv(path, index=False)
    refresh_exposure_hashes(output, ["factor_coefficients.csv", "factor_diagnostics.csv"])
    report = check_report_setup(demo, output, tmp_path)
    assert report.returncode == 0, report.stderr
    assert "无法估计" in report.stdout
    assert (output / "attribution_monthly.csv").is_file()


@pytest.fixture(scope="module")
def historical_calendar_source(demo, tmp_path_factory):
    directory = tmp_path_factory.mktemp("proxy-calendar")
    # Fictional prices isolate the calendar contract; no market observations or
    # listing verification are claimed by this deliberately unverified fixture.
    prices = pd.read_csv(demo / "_inputs/prices.csv")
    sessions = pd.read_csv(ROOT / "r/data/us_sessions.csv").Date
    prices = prices[prices.Date.isin(sessions)].copy()
    prices.Ticker = prices.Ticker.replace({"DEMOETF1": "SPY", "DEMOETF2": "IEF", "DEMOETF3": "GLD"})
    path = directory / "calendar-prices.csv"
    prices.to_csv(path, index=False)
    source = directory / "source"
    result = invoke("compare", "--prices", path, "--tickers", "SPY", "IEF", "GLD",
                    "--start", "2017-01", "--end", "2017-06", "--output-dir", source)
    assert result.returncode == 0, result.stderr
    return source, prices[(prices.Date >= "2016-12-30") & (prices.Date < "2017-07-01")].copy()


@pytest.mark.parametrize("fault", [None, "prior_month_end", "study_date", "non_session"])
def test_historical_proxy_coverage_uses_exact_xnys_dates_from_any_directory(historical_calendar_source, tmp_path, fault):
    source, prices = historical_calendar_source
    prices = prices.copy()
    if fault == "prior_month_end":
        prices.loc[prices.Date == "2016-12-30", "Date"] = "2016-12-29"
    elif fault == "study_date":
        prices = prices[~((prices.Date == "2017-02-08") & (prices.Ticker == "IEF"))]
    elif fault == "non_session":
        extra = prices[prices.Date == "2017-01-03"].copy()
        extra.Date = "2017-01-02"
        prices = pd.concat([prices, extra], ignore_index=True)
    path = tmp_path / "proxies.csv"
    prices.to_csv(path, index=False)
    provenance = tmp_path / "proxy-provenance.json"
    provenance.write_text(json.dumps({
        "input_kind": "historical", "source": {"currency": "USD"},
        "requested": {"tickers": ["SPY", "IEF", "GLD"]},
        "normalized": {"sha256": hashlib.sha256(path.read_bytes()).hexdigest()},
    }))
    output = tmp_path / "exposure"
    result = invoke("exposure", "--run-dir", source, "--output-dir", output,
                    "--proxy-prices", path, "--proxy-provenance", provenance, cwd=tmp_path)
    if fault is None:
        assert result.returncode == 0, result.stderr
        assert len(pd.read_csv(output / "market_panel.csv")) == 6
        assert (output / "attribution_monthly.csv").is_file()
        metadata = json.loads((output / "exposure_manifest.json").read_text())
        assert "Unverified" in metadata["proxy_source"]["verification"]
    else:
        assert result.returncode != 0
        assert not output.exists()
        assert any(word in result.stderr.lower() for word in ("proxy", "date", "calendar"))


@pytest.mark.parametrize(("field", "value"), [("currency", "EUR"), ("exchange", "LSE"), ("instrument_type", "MUTUALFUND")])
def test_proxy_source_usd_claim_cannot_mask_per_ticker_conflicts(historical_calendar_source, tmp_path, field, value):
    source, prices = historical_calendar_source
    path = tmp_path / "proxies.csv"
    prices.to_csv(path, index=False)
    conflicting = {"ticker": "IEF", "currency": "USD", "exchange": "NYQ", "instrument_type": "ETF"}
    conflicting[field] = value
    provenance = tmp_path / "proxy-provenance.json"
    provenance.write_text(json.dumps({
        "input_kind": "historical", "source": {"currency": "USD"},
        "requested": {"tickers": ["SPY", "IEF", "GLD"]}, "raw_files": [conflicting],
        "normalized": {"sha256": hashlib.sha256(path.read_bytes()).hexdigest()},
    }))
    output = tmp_path / "rejected"
    result = invoke("exposure", "--run-dir", source, "--output-dir", output,
                    "--proxy-prices", path, "--proxy-provenance", provenance)
    assert result.returncode != 0
    assert "IEF" in result.stderr and field in result.stderr
    assert not output.exists()
