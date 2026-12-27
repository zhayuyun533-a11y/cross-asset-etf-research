"""Price-to-Stata acceptance tests for the cash-matched control."""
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
from etf_backtest.core import run_backtest
from etf_backtest.decomposition import cash_matched_targets

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("control_runner", ROOT / "stata/run.py")
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)
native = pytest.mark.skipif(not os.getenv("ETF_STATA"), reason="Native Stata is optional")


def test_control_uses_all_assets_and_leaves_m_intact():
    m = pd.DataFrame([[0,0,1],[.5,0,.5],[.5,.5,0]], columns=["A","B","Cash"],
                     index=pd.date_range("2020-01-01", periods=3, freq="MS"))
    before = m.copy()
    c = cash_matched_targets(m, ("A","B"))
    np.testing.assert_allclose(c, [[0,0,1],[.25,.25,.5],[.5,.5,0]])
    pd.testing.assert_frame_equal(m, before)
    with pytest.raises(ValueError):
        cash_matched_targets(m.assign(Cash=.1), ("A","B"))
    with pytest.raises(ValueError):
        cash_matched_targets(m.assign(A=.3, B=.7, Cash=0), ("A","B"))


def test_execution_day_belongs_to_outgoing_holdings():
    dates = pd.to_datetime(["2020-01-02", "2020-01-31", "2020-02-03", "2020-02-04"])
    prices = pd.DataFrame({"A":[100,100,200,400], "B":[100]*4}, index=dates)
    m = pd.DataFrame([[.5,0,.5],[0,0,1]], columns=["A","B","Cash"], index=dates[[0,2]])
    c = cash_matched_targets(m, ("A","B"))
    path = run_backtest(prices,c,600,0,tickers=("A","B"))
    np.testing.assert_allclose(path["Close Value"], [600,600,750,750])
    with_fee = run_backtest(prices,c,600,.001,tickers=("A","B"))
    assert with_fee.Cost.iloc[0] == pytest.approx(600*.0005/1.0005)
    assert with_fee.Cost.iloc[2] == pytest.approx(.00075*with_fee["Close Value"].iloc[0])
    assert with_fee.Cost.iloc[[1,3]].eq(0).all()


@pytest.fixture
def sample(tmp_path):
    assert demo.main([str(tmp_path/"demo"),"--decompose"]) == 0
    return tmp_path/"demo/results"


def test_keep_original_em_interface_and_verify_inputs(sample, tmp_path):
    assert demo.main([str(tmp_path/"old"),"--export-stata"]) == 0
    old = tmp_path/"old/results"
    for f in old.rglob("*.csv"):
        assert f.read_bytes() == (sample/f.relative_to(old)).read_bytes()
    for bp in (0,5,10,20):
        path = sample/f"stata_inputs/fee_{bp}bp"
        assert set(pd.read_csv(path/"summary.csv").Strategy) == {"E","M"}
        assert len(runner.settings(path)["table_hashes"]) == 8
        w = pd.read_csv(path/"control_targets.csv")
        assert len(w)==72
        assert w.MCash.eq(w.CCash).all()
        np.testing.assert_allclose(w.CWeight, (1-w.MCash)/3)
        np.testing.assert_allclose(w.groupby("ExecutionDate").CWeight.sum()+w.groupby("ExecutionDate").CCash.first(),1)
        m = pd.read_csv(path/"decomposition_monthly.csv")
        assert len(m)==24
        d = pd.read_csv(path/"control_daily.csv")
        np.testing.assert_allclose((1+d.DailyReturn).groupby(d.Date.str[:7]).prod()-1,m.C,atol=1e-12)
        np.testing.assert_allclose(d.Cost.iloc[0],d.NAV.iloc[0]*(1-w.CCash.iloc[0])*bp/10000,atol=1e-9)
        assert set(pd.read_csv(path/"decomposition_performance.csv").Strategy) == {"E","M","C"}
    assert pd.read_csv(sample/"stata_inputs/fee_0bp/control_daily.csv").Cost.sum()==0
    assert pd.read_csv(sample/"stata_inputs/fee_10bp/control_daily.csv").Cost.sum()>0


@pytest.mark.parametrize("name",["control_targets","control_daily","decomposition_monthly","decomposition_performance"])
def test_mixed_input_batch_fails_before_stata(sample,tmp_path,monkeypatch,name):
    file = sample/"stata_inputs/fee_10bp"/(name+".csv")
    file.write_bytes(file.read_bytes()+b"\n")
    monkeypatch.setattr(runner.subprocess,"run",lambda *a,**k:pytest.fail("No native run allowed"))
    with pytest.raises(ValueError):
        runner.run_all(sample,tmp_path/"rejected")
    assert not (tmp_path/"rejected").exists()


def test_custom_fee_and_single_asset_when_fully_invested(tmp_path):
    source = tmp_path/"prices.csv"
    dates = pd.date_range("2020-12-01","2023-12-31",freq="B")
    pd.DataFrame({"Date":dates,"Ticker":"NA","Adj Close":np.arange(len(dates))+20}).to_csv(source,index=False)
    out = tmp_path/"single"
    assert cli.main(["compare","--prices",str(source),"--tickers","NA","--start","2022-01",
                     "--end","2023-12","--input-kind","synthetic","--fee-bp","12.5",
                     "--output-dir",str(out),"--decompose"])==0
    inputs = out/"stata_inputs/fee_12.5bp"
    assert runner.settings(inputs)["fee_bp"] == 12.5
    assert len(list((out/"stata_inputs").iterdir()))==5
    monthly = pd.read_csv(inputs/"decomposition_monthly.csv")
    assert monthly.CCash.eq(0).all()
    np.testing.assert_allclose(monthly.C,monthly.M)
    np.testing.assert_allclose(monthly.C,monthly.E)
    if os.getenv("ETF_STATA"):
        dest=runner.run_stata(inputs,tmp_path/"native")
        res=pd.read_csv(dest/"stata_decomposition.csv")
        assert res.PValue.isna().all() and res.Status.eq("constant_difference").all()


def test_flat_all_cash_and_short_history(tmp_path):
    source = tmp_path/"prices.csv"
    dates = pd.date_range("2021-12-01","2023-01-31",freq="B")
    pd.DataFrame({"Date":dates,"Ticker":"X","Adj Close":100.}).to_csv(source,index=False)
    out = tmp_path/"flat"
    assert cli.main(["compare","--prices",str(source),"--tickers","X","--start","2023-01",
                     "--end","2023-01","--input-kind","synthetic","--output-dir",str(out),"--decompose"])==0
    inputs = out/"stata_inputs/fee_10bp"
    monthly = pd.read_csv(inputs/"decomposition_monthly.csv")
    assert monthly.CCash.eq(1).all() and monthly.C.eq(0).all() and monthly.M.eq(0).all()
    assert pd.read_csv(inputs/"control_daily.csv").Cost.eq(0).all()
    if os.getenv("ETF_STATA"):
        dest=runner.run_stata(inputs,tmp_path/"native")
        res=pd.read_csv(dest/"stata_decomposition.csv")
        assert len(res)==27 and res.Status.eq("insufficient_history").all() and res.PValue.isna().all()


@native
def test_native_monthly_components_and_batch(sample,tmp_path):
    checked = runner.run_all(sample,tmp_path/"native reports")
    assert json.loads((checked/"stata_batch.json").read_text())["decomposition"]=="cash-matched-v1"
    for fee in (0,5,10,20):
        path=checked/f"fee_{fee}bp"
        monthly=pd.read_csv(path/"stata_decomposition_monthly.csv")
        for term in ("Net","GainForgone","LossSaved"):
            np.testing.assert_allclose(monthly[term+"ME"], monthly[term+"CE"]+monthly[term+"MC"],atol=1e-12)
        for pair in ("ME","CE","MC"):
            np.testing.assert_allclose(monthly["Net"+pair],monthly["LossSaved"+pair]-monthly["GainForgone"+pair],atol=1e-12)
        stats=pd.read_csv(path/"stata_decomposition.csv")
        assert len(stats)==27 and stats.N.eq(24).all()
        assert stats.Lag.eq(6).equals(stats.Primary.eq(1))
        em=pd.read_csv(path/"stata_inference.csv").set_index("Lag")
        est=stats.query("Measure=='Net' and Pair=='ME'").set_index("Lag").loc[em.index]
        np.testing.assert_allclose(est.MeanPP,100*em.MeanDifference,atol=1e-12)
        np.testing.assert_allclose(est.SEPP,100*em.SE,atol=1e-12)
        assert not list(path.rglob("*.log"))


@native
def test_archive_all_periods_and_identical_execution_dates(tmp_path):
    data = tmp_path/"data"
    subprocess.run([sys.executable,str(ROOT/"examples/generate_demo.py"),str(data)],check=True)
    out = tmp_path/"report"
    assert cli.main(["--prices",str(data/"prices.csv"),"--dev-e",str(data/"dev-e.csv"),
                     "--dev-m",str(data/"dev-m.csv"),"--input-kind","synthetic",
                     "--output-dir",str(out),"--decompose"])==0
    inputs = out/"stata_inputs/fee_10bp"
    result=runner.run_stata(inputs,tmp_path/"archive-checked")
    stats=pd.read_csv(result/"stata_decomposition.csv")
    assert len(stats)==108
    assert stats.groupby("PeriodGroup").N.first().to_dict()=={
        "full_sample":216,"development":96,"validation":60,"holdout":60}
    daily = pd.read_csv(inputs/"control_daily.csv")
    monthly=pd.read_csv(result/"stata_decomposition_monthly.csv").set_index("Period")
    for year in [2016,2021]:
        end=daily[daily.Date.str.startswith(f"{year}-01")].NAV.iloc[-1]
        start=daily[daily.Date.str.startswith(f"{year-1}-12")].NAV.iloc[-1]
        assert monthly.at[f"{year}-01","C"]==pytest.approx(end/start-1)
    changed=pd.read_csv(result/"stata_decomposition.csv")
    changed.loc[0,"MeanPP"]+=.01
    changed.to_csv(result/"stata_decomposition.csv",index=False)
    with pytest.raises(ValueError,match="mean"):
        runner._verify_decomposition(inputs,result,runner.settings(inputs))


def test_reject_rehashed_weight_mismatch(sample):
    path=sample/"stata_inputs/fee_5bp"
    w=pd.read_csv(path/"control_targets.csv")
    w.loc[0,"CCash"]+=.01
    w.to_csv(path/"control_targets.csv",index=False)
    meta=json.loads((path/"manifest.json").read_text())
    meta["table_hashes"].update(runner.hashes(path,["control_targets.csv"]))
    (path/"manifest.json").write_text(json.dumps(meta))
    with pytest.raises(ValueError,match="cash targets"):
        runner.settings(path)
