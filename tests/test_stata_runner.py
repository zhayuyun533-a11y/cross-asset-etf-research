"""The optional Stata boundary verifies references and keeps runtime details private."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


def module():
    spec = importlib.util.spec_from_file_location('stata_runner', ROOT / 'stata/run.py')
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


@pytest.fixture
def inputs(tmp_path):
    target = tmp_path / 'Portfolio input with spaces'
    target.mkdir()
    dates = pd.date_range('2020-01-01', periods=30, freq='MS')
    daily, monthly, summaries, recoveries = [], [], [], []
    for strategy, phase in (('E', 0), ('M', 1)):
        returns = .01 + .004 * np.sin(np.arange(len(dates)) * .7 + phase)
        values = 10000 * np.cumprod(1 + returns)
        for index, date in enumerate(dates):
            day = date.strftime('%Y-%m-%d')
            daily.append(dict(Strategy=strategy, Date=day, NAV=values[index],
                              DailyReturn=returns[index], Cost=0))
            monthly.append(dict(Strategy=strategy, Period=date.strftime('%Y-%m'),
                                StartDate=day, EndDate=day,
                                StartValue=10000 if index == 0 else values[index-1],
                                EndValue=values[index], Return=returns[index]))
        years = (dates[-1] - dates[0]).days / 365.25
        summaries.append(dict(Strategy=strategy, InitialCapital=10000,
                              TotalReturn=values[-1]/10000-1,
                              CAGR=(values[-1]/10000)**(1/years)-1,
                              Volatility=returns[1:].std(ddof=1)*np.sqrt(252),
                              MaxDrawdown=0, FinalValue=values[-1], FeeBP=10))
        recoveries.append(dict(Strategy=strategy, Peak='', Trough='', Recovery='',
                               MaxDrawdown=0, RecoveryStatus='no_drawdown',
                               TroughToRecoveryDays='', PeakToRecoveryDays='',
                               OngoingDays=0, PeakIsInitialCapital=False))
    for name, rows in (('portfolio_daily', daily), ('monthly_returns', monthly),
                       ('summary', summaries), ('recovery', recoveries)):
        pd.DataFrame(rows).to_csv(target / (name + '.csv'), index=False)
    meta = dict(currency='USD', input_kind='synthetic', initial_capital=10000,
                fee_bp=10, inputs={'local_path': 'PRIVATE_PATH_SENTINEL'})
    (target / 'manifest.json').write_text(json.dumps(meta))
    return target


def fake_native(monkeypatch, runner, inputs, *, corrupt=False, complete=True, mutate=False):
    def execute(command, **kwargs):
        launch = Path(command[-1]).read_text()
        # Wrapper supplies a launch do-file so errors cannot leak native license headers.
        import re
        native_args = re.findall(r'"([^"]+)"', launch)
        output = Path(native_args[2])
        daily = pd.read_csv(inputs / 'portfolio_daily.csv')
        summary = pd.read_csv(inputs / 'summary.csv')
        summary['N'] = [len(daily.loc[daily.Strategy.eq(s)]) for s in summary.Strategy]
        summary['TotalCost'] = [daily.loc[daily.Strategy.eq(s), 'Cost'].sum() for s in summary.Strategy]
        if corrupt:
            summary.loc[0, 'CAGR'] += .01
        summary[['Strategy','N','InitialCapital','TotalReturn','CAGR','Volatility','MaxDrawdown','FinalValue','TotalCost']].to_csv(output/'stata_audit.csv',index=False)
        shutil.copyfile(inputs/'recovery.csv',output/'stata_recovery.csv')
        for name in ('stata_monthly_pairs.csv','stata_inference.csv','stata_subperiods.csv'):
            (output/name).write_text('Status\nok\n')
        (output/'stata_runtime.csv').write_text('StataVersion,OS\n19.5,MacOSX\n')
        if complete:
            (output/'completion.csv').write_text('Status\nok\n')
        if mutate:
            with (inputs/'monthly_returns.csv').open('a') as stream:
                stream.write('\n')
        return SimpleNamespace(returncode=0, stdout='PRIVATE_LICENSE_SENTINEL', stderr='')
    monkeypatch.setattr(runner.subprocess, 'run', execute)


def test_verified_snapshot_and_sanitized_manifest(tmp_path, inputs, monkeypatch):
    runner = module()
    fake_native(monkeypatch,runner,inputs)
    output = tmp_path/'verified'
    runner.run_stata(inputs,output,stata='/licensed/stata')
    meta = json.loads((output/'stata_manifest.json').read_text())
    assert meta['verification']['status'] == 'passed'
    assert meta['lag_settings'] == {'primary':6,'sensitivity':[3,12],'minimum_months':24}
    assert len(meta['output_hashes']) == 6
    assert meta['input_hashes']['summary.csv'] == hashlib.sha256((inputs/'summary.csv').read_bytes()).hexdigest()
    assert 'PRIVATE_' not in json.dumps(meta)
    assert not list(output.rglob('*.log'))
    assert (output/'_inputs/summary.csv').read_bytes() == (inputs/'summary.csv').read_bytes()
    with pytest.raises(FileExistsError):
        runner.run_stata(inputs,output,stata='/licensed/stata')


@pytest.mark.parametrize('fault',['corrupt','incomplete','mutation'])
def test_native_error_or_input_drift_never_publishes(tmp_path, inputs, monkeypatch,fault):
    runner=module()
    fake_native(monkeypatch,runner,inputs,corrupt=fault=='corrupt',complete=fault!='incomplete',mutate=fault=='mutation')
    output=tmp_path/'failed'
    with pytest.raises((ValueError,RuntimeError)):
        runner.run_stata(inputs,output,stata='/licensed/stata')
    assert not output.exists()


@pytest.mark.parametrize('fault',['currency','capital','fee','fractional_fee','missing','symlink'])
def test_input_settings_and_links_fail_before_native(tmp_path,inputs,fault):
    runner=module()
    meta=json.loads((inputs/'manifest.json').read_text())
    if fault=='currency': meta['currency']='GBP'
    if fault=='capital': meta['initial_capital']=0
    if fault=='fee': meta['fee_bp']=-1
    if fault=='fractional_fee': meta['fee_bp']=-.5
    if fault in ('currency','capital','fee','fractional_fee'):
        (inputs/'manifest.json').write_text(json.dumps(meta))
    if fault=='missing': (inputs/'monthly_returns.csv').unlink()
    if fault=='symlink':
        (inputs/'summary.csv').unlink()
        (inputs/'summary.csv').symlink_to(inputs/'portfolio_daily.csv')
    with pytest.raises((ValueError,FileNotFoundError)):
        runner.run_stata(inputs,tmp_path/'invalid',stata='/licensed/stata')
    assert not (tmp_path/'invalid').exists()


def test_licensed_stata_pipeline_and_independent_bartlett_se(tmp_path, inputs):
    import os
    executable=os.environ.get('ETF_STATA')
    if not executable:
        pytest.skip('Licensed Stata check requires ETF_STATA; public CI needs no license')
    output=module().run_stata(inputs,tmp_path/'licensed-result',stata=executable)
    pairs=pd.read_csv(output/'stata_monthly_pairs.csv')
    inference=pd.read_csv(output/'stata_inference.csv')
    values=pairs.Difference.to_numpy()
    residual=values-values.mean()
    n=len(values)
    for lag in (3,6,12):
        covariance=residual@residual+2*sum((1-k/(lag+1))*(residual[k:]@residual[:-k]) for k in range(1,lag+1))
        standard_error=np.sqrt(covariance/n**2*n/(n-1))
        row=inference.loc[inference.Lag.eq(lag)].iloc[0]
        assert row.SE==pytest.approx(standard_error,abs=1e-14)
        assert row.MeanDifference==pytest.approx(values.mean(),abs=1e-14)


def test_windows_batch_exits_without_manual_dialog():
    runner=module()
    assert runner.batch_command('StataMP-64.exe','job.do',platform='nt')==['StataMP-64.exe','/e','do','job.do']
    assert runner.batch_command('stata-mp','job.do',platform='posix')==['stata-mp','-b','do','job.do']
