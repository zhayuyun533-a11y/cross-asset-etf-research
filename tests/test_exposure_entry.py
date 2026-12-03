"""The optional exposure workflow replays frozen inputs and reconciles outputs."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

import pandas as pd
import pytest

ROOT=Path(__file__).resolve().parents[1]
R=os.environ.get('ETF_RSCRIPT') or shutil.which('Rscript')
pytestmark=[pytest.mark.native_r,pytest.mark.skipif(not R,reason='Native R runtime is optional')]


def invoke(*args):
    return subprocess.run([R,str(ROOT/'r/run.R'),*map(str,args)],cwd=ROOT,capture_output=True,text=True,timeout=180)


@pytest.fixture(scope='module')
def demo(tmp_path_factory):
    output=tmp_path_factory.mktemp('exposure-base')/'R demo'
    result=invoke('demo','--output-dir',output)
    assert result.returncode==0,result.stderr
    return output


def test_help_exposes_macro_snapshot_and_exposure_workflows():
    result=invoke('--help')
    assert result.returncode==0,result.stderr
    assert 'macro-download' in result.stdout and 'exposure' in result.stdout


def test_exposure_replays_same_inputs_and_adds_reconciled_derived_tables(demo,tmp_path):
    output=tmp_path/'new exposure'
    result=invoke('exposure','--run-dir',demo,'--output-dir',output)
    assert result.returncode==0,result.stderr
    meta=json.loads((output/'exposure_manifest.json').read_text())
    assert meta['reconciliation']['status']=='passed'
    assert meta['input_kind']=='synthetic'
    assert meta['macro']['status']=='not_requested'
    assert meta['min_model_months']==36
    assert meta['lag_settings']=={'primary':6,'sensitivity':[3,12]}
    expected={'asset_map','exposure_monthly','attribution_monthly','attribution_summary','market_factors','market_panel','market_regimes','factor_coefficients','factor_diagnostics'}
    assert {p.stem for p in output.glob('*.csv')}==expected
    for name,digest in meta['input_hashes'].items():
        assert hashlib.sha256((demo/name).read_bytes()).hexdigest()==digest
    for name,digest in meta['output_hashes'].items():
        assert hashlib.sha256((output/name).read_bytes()).hexdigest()==digest
    attribution=pd.read_csv(output/'attribution_monthly.csv')
    monthly=pd.read_csv(demo/'monthly_returns.csv').set_index(['Strategy','Period'])
    actual=attribution.groupby(['Strategy','Period']).Contribution.sum()
    pd.testing.assert_series_equal(actual.sort_index(),monthly.Return.sort_index(),check_names=False,atol=1e-10,rtol=1e-10)
    weights=pd.read_csv(output/'exposure_monthly.csv')
    sums=weights.groupby(['Strategy','Period']).MeanIntervalBeginWeight.sum()
    assert (abs(sums-1)<1e-10).all()
    models=pd.read_csv(output/'factor_coefficients.csv')
    assert models.N.eq(107).all() and models.Status.eq('ok').all()
    assert not list(output.glob('prices*'))
    repeat=invoke('exposure','--run-dir',demo,'--output-dir',output)
    assert repeat.returncode!=0 and 'exists' in repeat.stderr.lower()


@pytest.mark.parametrize('fault',['daily_path','price_snapshot'])
def test_exposure_rejects_changed_original_evidence_without_partial_output(demo,tmp_path,fault):
    copy=tmp_path/'changed-source'
    shutil.copytree(demo,copy)
    if fault=='daily_path':
        data=pd.read_csv(copy/'portfolio_daily.csv')
        data.loc[7,'NAV']*=1.01
        data.to_csv(copy/'portfolio_daily.csv',index=False)
    else:
        with (copy/'_inputs/prices.csv').open('a') as stream:stream.write('\n')
    output=tmp_path/'rejected'
    result=invoke('exposure','--run-dir',copy,'--output-dir',output)
    assert result.returncode!=0
    assert any(word in result.stderr.lower() for word in ('match','replay','fingerprint','hash'))
    assert not output.exists()
