"""Check the two report modes and reject an altered or incomplete batch."""

import json
import os
from pathlib import Path
import subprocess
import sys

import pandas as pd
import pytest

from etf_backtest import demo

ROOT = Path(__file__).resolve().parents[1]


def render(source, target, *args):
    return subprocess.run(
        [
            sys.executable,
            str(ROOT / "stata/report.py"),
            "--run-dir",
            str(source),
            "--output-dir",
            str(target),
            *args,
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_only_python_performance_no_inference(tmp_path):
    assert demo.main([str(tmp_path / "sample"), "--decompose"]) == 0
    source, out = tmp_path / "sample/results", tmp_path / "python only"
    status = render(source, out, "--stata", str(tmp_path / "no executable"))
    assert status.returncode == 0, status.stderr
    assert set(p.name for p in out.iterdir()) == {
        "performance.csv",
        "report_manifest.json",
        "tables.html",
    }
    assert (
        json.loads((out / "report_manifest.json").read_text())["statistics"]
        == "not_run"
    )
    html = (out / "tables.html").read_text(encoding="utf-8")
    assert "统计模块未运行" in html and "虚构行情" in html
    assert len(pd.read_csv(out / "performance.csv")) == 12
    assert render(source, out).returncode != 0
    assert render(source, tmp_path / "bad", "--fee-bp", "99").returncode != 0
    assert not (tmp_path / "bad").exists()


def test_no_silent_downgrade(tmp_path):
    assert demo.main([str(tmp_path / "sample"), "--exposure"]) == 0
    source = tmp_path / "sample/results"
    out = tmp_path / "incomplete"
    assert (
        render(source, out, "--verified-dir", str(tmp_path / "not-a-batch")).returncode
        != 0
    )
    assert not out.exists()
    with (source / "stata_inputs/fee_5bp/decomposition_performance.csv").open("a") as f:
        f.write("changed")
    assert render(source, out).returncode != 0
    assert not out.exists()


@pytest.mark.skipif(not os.environ.get("ETF_STATA"), reason="Optional native Stata")
def test_native_published_tables_and_edited_batch(tmp_path):
    assert demo.main([str(tmp_path / "sample"), "--exposure"]) == 0
    source = tmp_path / "sample/results"
    batch = tmp_path / "checked sample"
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "stata/run.py"),
            "--run-dir",
            str(source),
            "--output-dir",
            str(batch),
        ],
        check=True,
        timeout=180,
    )
    options = ["--verified-dir", str(batch), "--fee-bp", "5"]
    out = tmp_path / "report with spaces"
    status = render(source, out, *options)
    assert status.returncode == 0, status.stderr
    assert pd.read_csv(out / "paired.csv").FeeBP.eq(5).all()
    assert len(pd.read_csv(out / "exposure_coefficients.csv")) == 288
    assert (
        json.loads((out / "report_manifest.json").read_text())["statistics"]
        == "verified"
    )
    with (batch / "fee_5bp/stata_decomposition.csv").open("a") as f:
        f.write("\n")
    failed = render(source, tmp_path / "altered", *options)
    assert failed.returncode != 0 and "changed" in failed.stderr
    assert not (tmp_path / "altered").exists()
