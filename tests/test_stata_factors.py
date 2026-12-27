"""Optional Stata model checks use self-contained synthetic table inputs."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
STATA = os.environ.get('ETF_STATA') or shutil.which('stata-mp')


def runner():
    spec = importlib.util.spec_from_file_location('factor_runner', ROOT/'stata/factor_run.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fixture(tmp_path, kind='short'):
    api = runner()
    n = 0 if kind == 'missing' else 20
    x = np.arange(n)
    panel = pd.DataFrame(dict(Period=pd.date_range('2018-01-01',periods=n,freq='MS').strftime('%Y-%m'),
        EReturn=.01+.002*np.sin(x), MReturn=.005+.003*np.cos(x),
        Difference=(.005+.003*np.cos(x))-(.01+.002*np.sin(x)), ECashWeight=np.zeros(n), MCashWeight=np.ones(n)*.3,
        StockReturn=.01*np.sin(x*.61), BondReturn=.003*np.cos(x*.37), GoldReturn=.02*np.sin(x*.21),
        IncludeInRegression=([0]+[1]*(n-1)) if n else []),columns=api.PANEL_COLUMNS)
    status = 'missing_proxies' if not n else 'insufficient_history'
    coefficients, diagnostics = [], []
    for model in ('E','M','Difference'):
        for lag in (3,6,12):
            for term in ('Intercept','StockReturn','BondReturn','GoldReturn'):
                coefficients.append([model,lag,int(lag==6),term,max(0,n-1),*[np.nan]*5,status])
            diagnostics.append([model,lag,int(lag==6),max(0,n-1),4,*[np.nan]*3,status])
    target = tmp_path/'model input'
    target.mkdir()
    panel.to_csv(target/'market_panel.csv',index=False)
    pd.DataFrame(coefficients,columns=api.COEFFICIENT_COLUMNS).to_csv(target/'factor_coefficients.csv',index=False)
    pd.DataFrame(diagnostics,columns=api.DIAGNOSTIC_COLUMNS).to_csv(target/'factor_diagnostics.csv',index=False)
    meta=dict(input_kind='synthetic',currency='USD',initial_capital=10000,fee_bp=10,
        proxy_status='missing_proxies' if not n else 'synthetic',min_model_months=36,
        lag_settings={'primary':6,'sensitivity':[3,12]},reconciliation={'status':'passed'},
        private_path='PRIVATE_PATH_SENTINEL',
        output_hashes={name:hashlib.sha256((target/name).read_bytes()).hexdigest() for name in api.INPUTS[:3]})
    (target/'exposure_manifest.json').write_text(json.dumps(meta))
    return target


def test_bad_fingerprint_never_starts_a_native_run(tmp_path):
    source=fixture(tmp_path)
    with (source/'market_panel.csv').open('a') as stream:
        stream.write('\n')
    with pytest.raises(ValueError,match='fingerprint|hash'):
        runner().run_factor_verification(source,tmp_path/'invalid',stata='/not/a/runtime')
    assert not (tmp_path/'invalid').exists()


@pytest.mark.skipif(not STATA,reason='Licensed Stata is optional')
@pytest.mark.parametrize('kind',['short','missing'])
def test_native_factors_preserve_explicit_unavailable_statuses(tmp_path,kind):
    source=fixture(tmp_path,kind)
    output=runner().run_factor_verification(source,tmp_path/'native results',stata=STATA)
    meta=json.loads((output/'factor_verification.json').read_text())
    assert meta['verification']['status']=='passed'
    assert 'PRIVATE_' not in json.dumps(meta)
    assert not list(output.rglob('*.log'))
    coefficients=pd.read_csv(output/'stata_factor_coefficients.csv')
    assert coefficients.Status.eq('missing_proxies' if kind=='missing' else 'insufficient_history').all()
    assert coefficients.SE.isna().all()
    with pytest.raises(FileExistsError):
        runner().run_factor_verification(source,output,stata=STATA)
