"""The native R command works through its documented entry point."""

import os
from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
RSCRIPT = os.environ.get("ETF_RSCRIPT") or shutil.which("Rscript")
pytestmark = [pytest.mark.native_r, pytest.mark.skipif(not RSCRIPT, reason="Native R runtime is optional for Python users")]


def invoke(*arguments):
    return subprocess.run(
        [RSCRIPT, str(ROOT / "r/run.R"), *map(str, arguments)],
        cwd=ROOT, capture_output=True, text=True, timeout=180,
    )


def test_r_help_exposes_independent_workflows():
    result = invoke("--help")
    assert result.returncode == 0, result.stderr
    assert all(word in result.stdout for word in ("demo", "compare", "download", "report"))


def test_r_demo_writes_shareable_research_tables(tmp_path):
    output = tmp_path / "research"
    result = invoke("demo", "--output-dir", output)
    assert result.returncode == 0, result.stderr
    import json
    manifest = json.loads((output / "manifest.json").read_text())
    assert manifest["input_kind"] == "synthetic"
    assert manifest["initial_capital"] == 10000
    for name in ("summary", "portfolio_daily", "monthly_returns", "rolling_windows", "rolling_outcomes", "etf_correlations", "trade_statistics", "fee_tables"):
        assert (output / f"{name}.csv").is_file(), name
    assert not (output / "prices.csv").exists()
    single_output = tmp_path / "single-etf"
    single = invoke("compare", "--prices", output / "_inputs/prices.csv",
                    "--tickers", "DEMOETF1", "--start", "2017-01", "--end", "2017-12",
                    "--input-kind", "synthetic", "--output-dir", single_output)
    assert single.returncode == 0, single.stderr
    single_manifest = json.loads((single_output / "manifest.json").read_text())
    assert single_manifest["tickers"] == ["DEMOETF1"]
    repeated = invoke("demo", "--output-dir", output)
    assert repeated.returncode != 0
    assert "exists" in repeated.stderr.lower()


def test_r_command_rejects_unknown_options(tmp_path):
    result = invoke("demo", "--output-dir", tmp_path / "bad", "--feee-bp", "25")
    assert result.returncode != 0
    assert "feee-bp" in result.stderr
