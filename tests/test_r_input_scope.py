"""Native R validates declared price scope and gives usable installed paths."""

import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
RSCRIPT = os.environ.get("ETF_RSCRIPT") or shutil.which("Rscript")
pytestmark = [
    pytest.mark.native_r,
    pytest.mark.skipif(not RSCRIPT, reason="Native R runtime is optional for Python users"),
]


def invoke(script, *arguments, cwd):
    return subprocess.run(
        [RSCRIPT, str(script), *map(str, arguments)],
        cwd=cwd, capture_output=True, text=True, timeout=180,
    )


@pytest.fixture
def snapshot(tmp_path):
    prices = tmp_path / "prices.csv"
    with (ROOT / "r/data/us_sessions.csv").open(newline="") as stream:
        days = [row["Date"] for row in csv.DictReader(stream)
                if "2015-12-31" <= row["Date"] <= "2017-12-31"]
    with prices.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["Date", "Ticker", "Adj Close"])
        for index, day in enumerate(days):
            for ticker, initial in [("SPY", 100), ("IEF", 90)]:
                writer.writerow([day, ticker, initial + index / 100])
    provenance = {
        "schema_version": 1,
        "input_kind": "historical",
        "source": {
            "provider": "Yahoo Finance",
            "verification": "ETF, USD and US-listed exchange verified from provider metadata",
        },
        "retrieved_at": "2026-12-01T00:00:00Z",
        "requested": {"tickers": ["SPY", "IEF"]},
        "normalized": {"sha256": hashlib.sha256(prices.read_bytes()).hexdigest()},
        "raw_files": [
            {"ticker": "SPY", "currency": "USD", "exchange": "PCX", "instrument_type": "ETF"},
            {"ticker": "IEF", "currency": "USD", "exchange": "NAS", "instrument_type": "ETF"},
        ],
    }
    return prices, provenance


def compare(snapshot, tmp_path, *, with_provenance=True, script=None, cwd=ROOT):
    prices, provenance = snapshot
    output = tmp_path / "result"
    arguments = [
        "compare", "--prices", prices, "--tickers", "SPY", "IEF",
        "--start", "2017-01", "--end", "2017-12", "--input-kind",
        provenance["input_kind"], "--output-dir", output,
    ]
    if with_provenance:
        record = tmp_path / "provenance.json"
        record.write_text(json.dumps(provenance), encoding="utf-8")
        arguments += ["--provenance", record]
    return invoke(script or ROOT / "r/run.R", *arguments, cwd=cwd), output


@pytest.mark.parametrize("location", ["raw_files", "source"])
@pytest.mark.parametrize("field,value,message", [
    ("currency", "EUR", "USD"),
    ("exchange", "LSE", "U.S."),
    ("instrument_type", "EQUITY", "ETF"),
])
def test_r_compare_rejects_declared_scope_conflicts_before_publication(
    snapshot, tmp_path, location, field, value, message,
):
    metadata = snapshot[1]["raw_files"][1] if location == "raw_files" else snapshot[1]["source"]
    metadata[field] = value

    result, output = compare(snapshot, tmp_path)

    assert result.returncode != 0, result.stdout
    assert field in result.stderr and message in result.stderr
    if location == "raw_files":
        assert "IEF" in result.stderr
    assert not output.exists()
    assert not list(tmp_path.glob(".etf-r-*"))


@pytest.mark.parametrize("ticker", ["ief", " IEF "])
def test_r_compare_normalizes_ticker_before_checking_scope(snapshot, tmp_path, ticker):
    snapshot[1]["raw_files"][1].update(ticker=ticker, currency="EUR")

    result, output = compare(snapshot, tmp_path)

    assert result.returncode != 0, result.stdout
    assert "IEF" in result.stderr and "currency" in result.stderr and "USD" in result.stderr
    assert not output.exists()


@pytest.mark.parametrize("ticker", [["IEF"], ["IEF", "SPY"], {"value": "IEF"}])
def test_r_compare_rejects_malformed_declared_ticker(snapshot, tmp_path, ticker):
    snapshot[1]["raw_files"][1].update(ticker=ticker, currency="EUR")

    result, output = compare(snapshot, tmp_path)

    assert result.returncode != 0, result.stdout
    assert "ticker" in result.stderr.lower()
    assert not output.exists()


def test_r_compare_accepts_normalized_valid_metadata_ticker(snapshot, tmp_path):
    snapshot[1]["raw_files"][1]["ticker"] = " ief "

    result, output = compare(snapshot, tmp_path)

    assert result.returncode == 0, result.stderr
    manifest = json.loads((output / "manifest.json").read_text())
    assert manifest["source"] == snapshot[1]["source"]


@pytest.mark.parametrize("with_provenance", [True, False])
def test_r_compare_missing_scope_evidence_remains_unverified(snapshot, tmp_path, with_provenance):
    # A textual provider claim must not substitute for missing per-ticker fields.
    snapshot[1].pop("raw_files")
    result, output = compare(snapshot, tmp_path, with_provenance=with_provenance)

    assert result.returncode == 0, result.stderr
    manifest = json.loads((output / "manifest.json").read_text())
    assert "unverified" in manifest["source"]["verification"].lower()


def test_r_compare_preserves_complete_yahoo_scope_metadata(snapshot, tmp_path):
    result, output = compare(snapshot, tmp_path)

    assert result.returncode == 0, result.stderr
    manifest = json.loads((output / "manifest.json").read_text())
    assert manifest["source"] == snapshot[1]["source"]
    assert manifest["currency"] == "USD"


def test_r_compare_preserves_explicitly_fictional_source(snapshot, tmp_path):
    record = snapshot[1]
    record["input_kind"] = "synthetic"
    record.pop("raw_files")
    record["source"] = {"provider": "Fictional fixture", "verification": "Fictional; no listing claim"}

    result, output = compare(snapshot, tmp_path)

    assert result.returncode == 0, result.stderr
    manifest = json.loads((output / "manifest.json").read_text())
    assert manifest["source"] == record["source"]


@pytest.fixture
def installed_r(tmp_path):
    directory = tmp_path / "安装 Skill with spaces/assets/r"
    shutil.copytree(ROOT / "r", directory)
    return directory


def test_installed_r_historical_compare_uses_bundled_calendar(snapshot, installed_r, tmp_path):
    result, output = compare(snapshot, tmp_path, script=installed_r / "run.R", cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    assert (output / "summary.csv").is_file()


def test_r_dependency_error_points_to_installed_setup(installed_r, tmp_path):
    expression = (
        f"source({json.dumps(str(installed_r / 'run.R'))}); "
        'etf_require_packages("etf_missing_dependency_fixture")'
    )
    result = invoke("-e", expression, cwd=tmp_path)

    assert result.returncode != 0
    assert str(installed_r / "setup.R") in result.stderr


def test_r_setup_success_gives_copyable_installed_example(installed_r, tmp_path):
    # Never install during a test; the Native R job supplies the report dependencies.
    expression = (
        'install.packages <- function(...) stop("Native R test needs preinstalled report dependencies"); '
        f"source({json.dumps(str(installed_r / 'setup.R'))})"
    )
    result = invoke("-e", expression, cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    assert str(installed_r / "example.R") in result.stdout
    command = re.search(r"Run (source\(.*\)) for the synthetic example", result.stdout)
    assert command, result.stdout
    # Resolve the exact quoted path from the printed source command, including spaces.
    check = invoke("-e", f"example <- {command.group(1)[7:-1]}; stopifnot(file.exists(example))", cwd=tmp_path)
    assert check.returncode == 0, check.stderr
