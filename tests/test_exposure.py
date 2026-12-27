"""End-to-end checks for estimating three-proxy exposures from the source prices."""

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
spec = importlib.util.spec_from_file_location("exposure_runner", ROOT / "stata/run.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
native = pytest.mark.skipif(not os.getenv("ETF_STATA"), reason="Optional native Stata")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def sample(tmp_path):
    assert demo.main([str(tmp_path / "case with spaces"), "--exposure"]) == 0
    return tmp_path / "case with spaces/results"


def test_panel_same_close_no_lookahead(sample):
    source = pd.read_csv(sample.parent / "prices.csv")
    prices = source.pivot(index="Date", columns="Ticker", values="Adj Close")
    prices = prices.loc["2020-01-01":]
    levels = prices.groupby(prices.index.str[:7]).last()
    manifest = read(sample / "run_manifest.json")
    assert manifest["tickers"] == list(demo.TICKERS)
    assert manifest["input_kind"] == "synthetic"
    assert manifest["exposure"]["missing"] == []
    for bp in [0, 5, 10, 20]:
        inp = sample / f"stata_inputs/fee_{bp}bp"
        assert runner.settings(inp)["exposure"] == manifest["exposure"]
        panel = pd.read_csv(inp / "market_panel.csv")
        assert len(panel) == 60 and panel.IncludeInRegression.tolist() == [0] + [1] * 59
        assert panel.Period.tolist() == levels.index.tolist()
        for col, symbol in zip(
            ["StockReturn", "BondReturn", "GoldReturn"], ["SPY", "IEF", "GLD"]
        ):
            np.testing.assert_allclose(
                panel[col], levels[symbol].pct_change(), atol=1e-13
            )
        monthly = pd.read_csv(inp / "decomposition_monthly.csv")
        for name in ["E", "M", "C"]:
            np.testing.assert_allclose(panel[name], monthly[name])


def test_export_only_keeps_original_data(tmp_path):
    path = tmp_path / "base"
    assert demo.main([str(path), "--decompose"]) == 0
    manifest = read(path / "results/run_manifest.json")
    assert "exposure" not in manifest
    assert not list(path.rglob("market_panel.csv"))


def run_compare(csv, target, end="2024-12"):
    return cli.main(
        [
            "compare",
            "--prices",
            str(csv),
            "--tickers",
            *demo.TICKERS,
            "--start",
            "2020-01",
            "--end",
            end,
            "--input-kind",
            "synthetic",
            "--exposure",
            "--fee-bp",
            "12.5",
            "--output-dir",
            str(target),
        ]
    )


def test_incomplete_proxy_observations_are_not_filled(sample, tmp_path):
    source = pd.read_csv(sample.parent / "prices.csv")
    source = source[~((source.Date == "2023-07-31") & (source.Ticker == "GLD"))]
    source.to_csv(tmp_path / "gap.csv", index=False)
    assert run_compare(tmp_path / "gap.csv", tmp_path / "fail") == 1
    assert not (tmp_path / "fail").exists()


def test_panel_swapped_between_fees_stops_batch_before_stata(
    sample, tmp_path, monkeypatch
):
    path = sample / "stata_inputs/fee_10bp/market_panel.csv"
    path.write_bytes((sample / "stata_inputs/fee_0bp/market_panel.csv").read_bytes())
    monkeypatch.setattr(
        runner.subprocess,
        "run",
        lambda *a, **k: pytest.fail("no native execution allowed"),
    )
    with pytest.raises(ValueError):
        runner.run_all(sample, tmp_path / "out")
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("fault", ["skip", "return", "time", "proxy", "missing"])
def test_false_panel_rejected_even_with_fresh_digest(sample, fault):
    source = sample / "stata_inputs/fee_5bp"
    panel = pd.read_csv(source / "market_panel.csv")
    if fault == "skip":
        panel.loc[3, "IncludeInRegression"] = 0
    elif fault == "return":
        panel.loc[2, "C"] += 0.01
    elif fault == "time":
        panel.loc[5, "Period"] = "2020-05"
    elif fault == "proxy":
        panel.loc[4, "BondReturn"] = np.nan
    elif fault == "missing":
        panel.loc[0, "StockReturn"] = 0
    panel.to_csv(source / "market_panel.csv", index=False)
    meta = read(source / "manifest.json")
    meta["table_hashes"].update(runner.hashes(source, ["market_panel.csv"]))
    (source / "manifest.json").write_text(json.dumps(meta))
    with pytest.raises(ValueError):
        runner.settings(source)


@pytest.mark.parametrize(
    "case,status,n",
    [
        ("missing", "missing_proxies", 0),
        ("rank", "rank_deficient", 59),
        ("short", "insufficient_history", 35),
        ("threshold", "ok", 36),
        ("empty", "insufficient_history", 0),
    ],
)
def test_explicit_availability_status(sample, tmp_path, case, status, n):
    prices = pd.read_csv(sample.parent / "prices.csv")
    if case == "missing":
        prices = prices[prices.Ticker.ne("GLD")]
    if case == "rank":
        prices.loc[prices.Ticker.eq("IEF"), "Adj Close"] = prices.loc[
            prices.Ticker.eq("SPY"), "Adj Close"
        ].to_numpy()
    prices.to_csv(tmp_path / "variant.csv", index=False)
    end = {"short": "2022-12", "threshold": "2023-01", "empty": "2020-01"}.get(
        case, "2024-12"
    )
    out = tmp_path / "variant"
    assert run_compare(tmp_path / "variant.csv", out, end) == 0
    source = out / "stata_inputs/fee_12.5bp"
    meta = runner.settings(source)
    assert meta["exposure"]["missing"] == (["GLD"] if case == "missing" else [])
    assert pd.read_csv(source / "market_panel.csv").IncludeInRegression.sum() == n
    if os.getenv("ETF_STATA"):
        target = runner.run_stata(source, tmp_path / "checked")
        co = pd.read_csv(target / "stata_exposure_coefficients.csv")
        assert len(co) == 72 and co.Status.eq(status).all() and co.N.eq(n).all()
        if status != "ok":
            assert co[["Estimate", "Lower95", "Upper95", "PValue"]].isna().all().all()


@native
def test_native_direct_models_and_manifests(sample, tmp_path):
    verified = runner.run_all(sample, tmp_path / "verified")
    batch = read(verified / "stata_batch.json")
    assert batch["exposure"] == "three-proxy-v1"
    for key, entry in batch["scenarios"].items():
        assert entry["sample_months"] == {"full_sample": 59}
        assert entry["model_status_counts"] == {"ok": 6}
        path = verified / key
        cfg = read(path / "stata_manifest.json")
        assert cfg["verification"]["control"] == "matched"
        assert cfg["verification"]["exposure"] == "checked"
        assert cfg["paired_months"] == 60
        assert "market_panel.csv" in cfg["input_hashes"]
        assert "stata_exposure_coefficients.csv" in cfg["output_hashes"]
        co = pd.read_csv(path / "stata_exposure_coefficients.csv")
        assert set(co.Term) == {"Intercept", "StockReturn", "BondReturn", "GoldReturn"}
        assert len(co) == 72 and co.Primary.eq(co.Lag.eq(6).astype(int)).all()
        betas = co.pivot(index=["Term", "Lag"], columns="Model", values="Estimate")
        for lhs, rhs in ["ME", "MC", "CE"]:
            np.testing.assert_allclose(
                betas[lhs + rhs], betas[lhs] - betas[rhs], atol=1e-10
            )
    check_report(tmp_path)
    co.loc[0, "SE"] += 0.01
    co.to_csv(path / "stata_exposure_coefficients.csv", index=False)
    with pytest.raises(ValueError, match="standard error"):
        runner._exposure_module().verify(
            path / "_inputs", path, read(path / "_inputs/manifest.json"), False
        )


@native
def test_real_archive_protocol_on_fictional_prices(tmp_path):
    original = tmp_path / "six"
    subprocess.run(
        [sys.executable, str(ROOT / "examples/generate_demo.py"), str(original)],
        check=True,
    )
    out = tmp_path / "run"
    assert (
        cli.main(
            [
                "--prices",
                str(original / "prices.csv"),
                "--dev-e",
                str(original / "dev-e.csv"),
                "--dev-m",
                str(original / "dev-m.csv"),
                "--input-kind",
                "synthetic",
                "--exposure",
                "--output-dir",
                str(out),
            ]
        )
        == 0
    )
    result = runner.run_stata(out / "stata_inputs/fee_10bp", tmp_path / "archive")
    diag = pd.read_csv(result / "stata_exposure_diagnostics.csv")
    assert len(diag) == 24
    assert diag.groupby("PeriodGroup").N.first().to_dict() == {
        "full_sample": 215,
        "development": 95,
        "validation": 60,
        "holdout": 60,
    }
    assert diag.groupby("PeriodGroup").StartMonth.first().to_dict() == {
        "full_sample": "2008-02",
        "development": "2008-02",
        "validation": "2016-01",
        "holdout": "2021-01",
    }


@native
def test_perfect_fit_and_constant_gaps(sample, tmp_path):
    source = pd.read_csv(sample.parent / "prices.csv")
    source.loc[source.Ticker.eq("SPY"), "Adj Close"] = 100 + np.arange(
        source.Ticker.eq("SPY").sum()
    )
    source.to_csv(tmp_path / "increasing.csv", index=False)
    out = tmp_path / "monotone"
    assert (
        cli.main(
            [
                "compare",
                "--prices",
                str(tmp_path / "increasing.csv"),
                "--tickers",
                "SPY",
                "--input-kind",
                "synthetic",
                "--start",
                "2020-01",
                "--end",
                "2024-12",
                "--output-dir",
                str(out),
                "--exposure",
            ]
        )
        == 0
    )
    result = runner.run_stata(out / "stata_inputs/fee_10bp", tmp_path / "exact")
    co = pd.read_csv(result / "stata_exposure_coefficients.csv")
    assert (
        co.loc[co.Model.isin(["MC", "ME", "CE"]), "Status"].eq("constant_outcome").all()
    )
    assert co.loc[co.Model.isin(["M", "C", "E"]), "Status"].eq("perfect_fit").all()
    assert co[["PValue", "SE", "Lower95", "Upper95"]].isna().all().all()


def check_report(tmp_path):
    # Confirm a report is derived from the checked CSVs and leaves the data intact.
    launch = tmp_path / "reportcheck.do"
    launch.write_text(
        "clear\nset obs 2\ngenerate byte retained=7\n"
        f'do "{ROOT / "stata/report.do"}" "verified" "report with spaces" 10\n'
        'assert retained==7 & _N==2\nsave "retained.dta"\nexit, clear\n'
    )
    subprocess.run(
        [os.environ["ETF_STATA"], "-b", "do", launch.name],
        cwd=tmp_path,
        check=True,
        timeout=90,
    )
    assert (tmp_path / "retained.dta").exists()
    report = tmp_path / "report with spaces"
    assert (report / "paired.png").read_bytes().startswith(b"\x89PNG")
    assert len(pd.read_csv(report / "performance.csv")) == 12
    assert len(pd.read_csv(report / "sensitivity.csv")) == 108
    paired = pd.read_csv(report / "paired.csv")
    assert len(paired) == 9 and paired.Lag.eq(6).all() and paired.FeeBP.eq(10).all()
    source = pd.read_csv(tmp_path / "verified/fee_10bp/stata_decomposition.csv")
    keys = ["Pair", "Measure"]
    expected = source.loc[source.Primary.eq(1)].sort_values(keys)
    for col in ("MeanPP", "LowerPP", "UpperPP"):
        np.testing.assert_allclose(
            paired.sort_values(keys)[col], expected[col], atol=1e-12
        )
