"""Workflow boundaries, frozen-input integrity and native integration."""
from hashlib import sha256
import io
import json
import os
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest

from etf_backtest import stage9


def archive(path, *, corrupt=False, duplicate=False, unsafe=False):
    prefix='ETF-Stata-Phase8/'
    files={'results/states.csv':b'Period,Weak,High,RealisedLoss\n',
           'public/phase8_monthly.csv':b'Period,MF,MC,CF,NetME\n',
           'design8.json':b'{}'}
    checks=''.join(f'{sha256(data).hexdigest()}  {name}\n' for name,data in files.items())
    with ZipFile(path,'w') as z:
        for name,data in files.items(): z.writestr(prefix+name,data+b'changed' if corrupt else data)
        z.writestr(prefix+'checks/files.sha256',checks)
        if duplicate: z.writestr(prefix+'design8.json',b'{}')
        if unsafe: z.writestr(prefix+'../outside',b'no')


def test_verified_archive_identity(tmp_path):
    p=tmp_path/'a.zip';archive(p)
    data,meta=stage9.verified_archive(p,8)
    assert meta['verified_files']==3
    assert meta['sha256']==sha256(p.read_bytes()).hexdigest()
    assert data['design8.json']==b'{}'


@pytest.mark.parametrize('bad',['corrupt','duplicate','unsafe'])
def test_archive_tampering_stops(tmp_path,bad):
    p=tmp_path/'a.zip'
    with pytest.warns(UserWarning) if bad=='duplicate' else __import__('contextlib').nullcontext():
        archive(p,**{bad:True})
    with pytest.raises(ValueError): stage9.verified_archive(p,8)


def test_synthetic_manifest_and_fresh_output(tmp_path):
    output=stage9.run(tmp_path/'new',demo=True)
    meta=json.loads((output/'manifest.json').read_text())
    assert meta['input_kind']=='synthetic' and meta['forward_months']==0
    for name,digest in meta['output_hashes'].items():
        assert sha256((output/name).read_bytes()).hexdigest()==digest
    assert json.loads((output/'verification.json').read_text())['status']=='python_only'
    tail=pd.read_csv(output/'tail_summary.csv')
    assert tail.query("Window=='development'").N.eq(0).all()
    assert tail.query("Window=='development'").VaR.isna().all()
    assert (output/'same_day_floor.csv').is_file()
    before={p.name:p.read_bytes() for p in output.iterdir()}
    with pytest.raises(FileExistsError): stage9.run(output,demo=True)
    assert before=={p.name:p.read_bytes() for p in output.iterdir()}


def test_native_failure_does_not_publish(tmp_path,monkeypatch):
    def fail(*a,**k): raise RuntimeError('native failed')
    monkeypatch.setattr(stage9,'run_native',fail)
    output=tmp_path/'not-published'
    with pytest.raises(RuntimeError): stage9.run(output,demo=True,stata='unused')
    assert not output.exists()
    assert not list(tmp_path.glob('.stage9-*'))


def test_comparison_rejects_nan_and_identity_errors():
    expected=pd.DataFrame({'ID':['E','M'],'v':[0.01,0.02]})
    for actual in [expected.assign(v=[np.nan,.02]), expected.iloc[:1],
                   pd.concat([expected,expected.iloc[:1]])]:
        with pytest.raises(ValueError): stage9._compare(actual,expected,['ID'],['v'])


@pytest.mark.parametrize('value',['bad"quote','bad`macro','bad$macro','bad\nline'])
def test_stata_path_syntax_rejected(value):
    with pytest.raises(ValueError): stage9._safe_stata_path(Path('/tmp')/value)


@pytest.mark.parametrize('system,mode', [('nt','/e'),('posix','-b')])
def test_native_command_selects_platform_batch_mode_and_preserves_paths(system,mode):
    executable = r'C:\Program Files\Stata19\StataMP-64.exe'
    launch = r'C:\Research project\launch.do'
    assert stage9.native_command(executable,launch,os_name=system) == [
        executable,mode,'do',launch,
    ]


def test_frozen_reconciliation_rejects_missing_public_value(monkeypatch):
    dates=pd.bdate_range('2008-01-02','2025-12-31')
    # Retain all month endpoints, remove other synthetic dates to match archive dimensions.
    first=~dates.to_period('M').duplicated();last=~dates.to_period('M').duplicated(keep='last')
    remove=np.flatnonzero(~first & ~last)[:len(dates)-4529]
    dates=dates.delete(remove)
    nav=pd.DataFrame(600*np.cumprod(np.full((len(dates),4),1.0001),axis=0),index=dates,columns=stage9.STRATEGIES)
    daily=nav.rename_axis('Date').reset_index().melt(id_vars='Date',var_name='Strategy',value_name='NAV')
    daily=daily.assign(Capital=600,Cost='Base',Method='Whole')
    ends=nav.groupby(nav.index.to_period('M')).last();monthly=ends/ends.shift()-1;monthly.iloc[0]=ends.iloc[0]/600-1
    monthly.index=monthly.index.astype(str);monthly.index.name='Period'
    original=monthly.reset_index().assign(Capital=600,Cost='Base',Method='Whole')
    public=pd.DataFrame({'Period':monthly.index,'MF':(monthly.M-monthly.F).to_numpy()*100,
                         'MC':(monthly.M-monthly.C).to_numpy()*100,'CF':(monthly.C-monthly.F).to_numpy()*100,
                         'NetME':(monthly.M-monthly.E).to_numpy()*100})
    public.loc[0,'NetME']=np.nan
    states=pd.DataFrame({'Period':monthly.index,'Weak':0,'High':0,'RealisedLoss':0})
    def data(frame,gzip=False):
        b=io.BytesIO();frame.to_csv(b,index=False,compression='gzip' if gzip else None);return b.getvalue()
    seven={'results/daily600.csv.gz':data(daily,True),'inputs/gross.csv':data(pd.DataFrame({'Date':dates})),
           'results/monthly.csv':data(original),'results/performance.csv':b'Strategy\nE\n'}
    eight={'design8.json':b'{"prior_sha256":"frozen7"}','public/phase8_monthly.csv':data(public),
           'results/states.csv':data(states)}
    monkeypatch.setattr(stage9,'verified_archive',lambda p,k:(seven,{'sha256':'frozen7'}) if k==7 else (eight,{'sha256':'frozen8'}))
    with pytest.raises(ValueError,match='nonfinite'): stage9.load_history('unused','unused')


@pytest.mark.skipif(not os.getenv('ETF_STATA'),reason='Licensed local Stata optional')
def test_native_synthetic_has_correct_empty_windows_and_counts(tmp_path):
    out=stage9.run(tmp_path/'native with spaces',demo=True,stata=os.environ['ETF_STATA'])
    v=json.loads((out/'verification.json').read_text())
    table=pd.read_csv(out/'tail_summary.csv')
    assert v['status']=='passed'
    assert v['native_stata']=='completed'
    assert v['scalar_checks']==int(np.isfinite(table[['VaR','ES']].to_numpy()).sum())
    assert v['scalar_checks']<64
    assert not list(out.rglob('*.log')) and not list(out.rglob('*.dta'))
