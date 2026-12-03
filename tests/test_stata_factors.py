"""Optional native Stata factor verification; licensed execution stays local."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess

import numpy as np
import pandas as pd
import pytest

ROOT=Path(__file__).resolve().parents[1]
STATA=os.environ.get('ETF_STATA') or shutil.which('stata-mp')
RSCRIPT=os.environ.get('ETF_RSCRIPT') or shutil.which('Rscript')


def runner():
    spec=importlib.util.spec_from_file_location('factor_runner',ROOT/'stata/factor_run.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fixture(tmp_path,kind='regular'):
    n=20 if kind=='short' else 61
    x=np.arange(n)
    stock=.025*np.sin(x*.61)+.003
    bond=.009*np.cos(x*.37)+.001
    gold=.02*np.sin(x*.21+.4)
    if kind=='rank': gold=stock.copy()
    e=.001+.7*stock+.15*bond+.2*gold+.005*np.sin(x*.92)
    m=.002+.4*stock+.3*bond+.1*gold+.007*np.cos(x*.43)
    if kind=='constant': m=np.repeat(.01,n)
    panel=pd.DataFrame({'Period':pd.date_range('2018-01-01',periods=n,freq='MS').strftime('%Y-%m'),
        'EReturn':e,'MReturn':m,'Difference':m-e,'ECashWeight':0.,'MCashWeight':.3,
        'StockReturn':stock,'BondReturn':bond,'GoldReturn':gold,'IncludeInRegression':[0]+[1]*(n-1)})
    if kind=='missing': panel=panel.iloc[:0]
    target=tmp_path/'R exposure input'
    target.mkdir()
    panel.to_csv(target/'market_panel.csv',index=False)
    launch=tmp_path/'reference.R'
    launch.write_text('source(commandArgs(TRUE)[1]); p<-read.csv(commandArgs(TRUE)[2],stringsAsFactors=FALSE); r<-market_models_r(p);for(n in names(r))write.csv(r[[n]],file.path(commandArgs(TRUE)[3],paste0(n,".csv")),row.names=FALSE,na="")',encoding='utf-8')
    result=subprocess.run([RSCRIPT,str(launch),str(ROOT/'r/market_models.R'),str(target/'market_panel.csv'),str(target)],capture_output=True,text=True,timeout=30)
    assert result.returncode==0,result.stderr
    meta={'engine':'native-R-exposure','input_kind':'synthetic','currency':'USD','initial_capital':10000,'fee_bp':10,
        'first_month':'2018-01','last_month':'2023-01','proxy_status':'missing_proxies' if kind=='missing' else 'synthetic',
        'proxy_tickers':['DEMOETF1','DEMOETF2','DEMOETF3'],'excluded_initial_month':'2018-01',
        'min_model_months':36,'lag_settings':{'primary':6,'sensitivity':[3,12]},'reconciliation':{'status':'passed'},
        'private_path':'PRIVATE_PATH_SENTINEL',
        'output_hashes':{name:hashlib.sha256((target/name).read_bytes()).hexdigest() for name in ('market_panel.csv','factor_coefficients.csv','factor_diagnostics.csv')}}
    (target/'exposure_manifest.json').write_text(json.dumps(meta),encoding='utf-8')
    return target


def test_factor_boundary_module_is_available():
    assert callable(runner().run_factor_verification)


@pytest.mark.native_r
@pytest.mark.skipif(not STATA or not RSCRIPT,reason='Licensed Stata and native R are optional')
@pytest.mark.parametrize('kind',['regular','short','constant','rank','missing'])
def test_native_factors_match_independent_r_hac_and_statuses(tmp_path,kind):
    source=fixture(tmp_path,kind)
    output=runner().run_factor_verification(source,tmp_path/'native results',stata=STATA)
    meta=json.loads((output/'factor_verification.json').read_text())
    assert meta['verification']['status']=='passed'
    assert 'PRIVATE_' not in json.dumps(meta)
    assert not list(output.rglob('*.log'))
    coefficients=pd.read_csv(output/'stata_factor_coefficients.csv')
    expected='missing_proxies' if kind=='missing' else 'insufficient_history' if kind=='short' else 'rank_deficient' if kind=='rank' else None
    if expected: assert coefficients.Status.eq(expected).all()
    if kind=='constant':
        assert coefficients.loc[coefficients.Model.eq('M'),'Status'].eq('constant_outcome').all()
        assert coefficients.loc[coefficients.Model.eq('M'),'SE'].isna().all()
    if kind=='regular':
        reference=pd.read_csv(source/'factor_coefficients.csv')
        np.testing.assert_allclose(coefficients.Estimate,reference.Estimate,atol=1e-10,rtol=1e-9)
        np.testing.assert_allclose(coefficients.SE,reference.SE,atol=1e-10,rtol=1e-9)
        assert coefficients.N.eq(60).all()
    with pytest.raises(FileExistsError):
        runner().run_factor_verification(source,output,stata=STATA)


@pytest.mark.native_r
@pytest.mark.skipif(not RSCRIPT,reason='Reference fixture needs R')
def test_bad_fingerprint_never_starts_a_native_run(tmp_path):
    source=fixture(tmp_path)
    (source/'market_panel.csv').write_text((source/'market_panel.csv').read_text()+'\n')
    with pytest.raises(ValueError,match='fingerprint|hash'):
        runner().run_factor_verification(source,tmp_path/'invalid',stata='/not/a/runtime')
    assert not (tmp_path/'invalid').exists()


@pytest.mark.native_r
@pytest.mark.skipif(not STATA or not RSCRIPT,reason='Licensed Stata and native R are optional')
@pytest.mark.parametrize('fault',['calendar_gap','include_flag','paired_difference','reference_value'])
def test_native_or_reference_failure_never_publishes(tmp_path,fault):
    source=fixture(tmp_path)
    filename='factor_coefficients.csv' if fault=='reference_value' else 'market_panel.csv'
    frame=pd.read_csv(source/filename)
    if fault=='calendar_gap':frame=frame.drop(index=5)
    elif fault=='include_flag':frame.loc[5,'IncludeInRegression']=0
    elif fault=='paired_difference':frame.loc[5,'Difference']+=.2
    else:frame.loc[0,'Estimate']+=.01
    frame.to_csv(source/filename,index=False)
    metadata=json.loads((source/'exposure_manifest.json').read_text())
    metadata['output_hashes'][filename]=hashlib.sha256((source/filename).read_bytes()).hexdigest()
    (source/'exposure_manifest.json').write_text(json.dumps(metadata),encoding='utf-8')
    output=tmp_path/'failed-result'
    with pytest.raises((RuntimeError,ValueError)):
        runner().run_factor_verification(source,output,stata=STATA)
    assert not output.exists()
