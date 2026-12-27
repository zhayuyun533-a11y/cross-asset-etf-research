"""Reproduce historical tail risk from verified frozen account archives.

No market downloads, orders, strategy changes, or prospective observations.
"""
from __future__ import annotations

import argparse
import ast
from hashlib import sha256
import io
import json
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import subprocess
from tempfile import TemporaryDirectory, mkdtemp
from zipfile import ZipFile

import numpy as np
import pandas as pd

from . import __version__
from .tail_risk import analyze

STRATEGIES = ['E', 'F', 'C', 'M']
WINDOWS = {'full_sample': (2008, 2025), 'development': (2008, 2015),
           'validation': (2016, 2020), 'holdout': (2021, 2025)}


def verified_archive(path, phase):
    """Verify the whole archived manifest before reading any research tables."""
    path = Path(path)
    prefix = f'ETF-Stata-Phase{phase}/'
    with ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or any(
            PurePosixPath(n).is_absolute() or '..' in PurePosixPath(n).parts
            or not n.startswith(prefix) for n in names
        ):
            raise ValueError('Unsafe or duplicate archive members')
        manifest = archive.read(prefix+'checks/files.sha256').decode()
        checked = {}
        for line in manifest.splitlines():
            digest, name = line.split('  ', 1)
            if name in checked or PurePosixPath(name).is_absolute() or '..' in PurePosixPath(name).parts:
                raise ValueError('Unsafe or duplicate archive checksum entry')
            data = archive.read(prefix+name)
            if sha256(data).hexdigest() != digest:
                raise ValueError(f'Archive integrity failed: {name}')
            checked[name] = digest
        def read(name):
            if name not in checked:
                raise ValueError(f'Unverified archive input: {name}')
            return archive.read(prefix+name)
        required = ['results/daily600.csv.gz', 'results/performance.csv', 'results/monthly.csv',
                    'inputs/gross.csv'] if phase == 7 else [
                    'results/states.csv', 'public/phase8_monthly.csv', 'design8.json']
        data = {name: read(name) for name in required}
    return data, {'sha256': sha256(path.read_bytes()).hexdigest(),
                  'verified_files': len(checked), 'table_hashes': {n: checked[n] for n in required}}


def frame(data, name):
    return pd.read_csv(io.BytesIO(data[name]), compression='gzip' if name.endswith('.gz') else None,
                       float_precision='round_trip')


def load_history(phase7, phase8):
    seven, meta7 = verified_archive(phase7, 7)
    eight, meta8 = verified_archive(phase8, 8)
    if json.loads(eight['design8.json'])['prior_sha256'] != meta7['sha256']:
        raise ValueError('Phase8 archive does not refer to this Phase7 archive')
    daily = frame(seven, 'results/daily600.csv.gz')
    selected = daily.loc[(daily.Capital == 600) & (daily.Cost == 'Base') & (daily.Method == 'Whole')]
    if selected.duplicated(['Date', 'Strategy']).any() or set(selected.Strategy) != set(STRATEGIES):
        raise ValueError('Incomplete or duplicate primary account panel')
    nav = selected.pivot(index='Date', columns='Strategy', values='NAV').loc[:, STRATEGIES]
    nav.index = pd.to_datetime(nav.index, format='%Y-%m-%d')
    gross = frame(seven, 'inputs/gross.csv')
    calendar = pd.DatetimeIndex(pd.to_datetime(gross.Date))
    calendar = calendar[(calendar >= '2008-01-01') & (calendar <= '2025-12-31')]
    if not nav.index.equals(calendar) or len(nav) != 4529:
        raise ValueError('Primary NAV does not match the frozen trading calendar')
    monthly = frame(seven, 'results/monthly.csv')
    monthly = monthly.loc[(monthly.Capital == 600) & (monthly.Cost == 'Base') & (monthly.Method == 'Whole')]
    observed = nav.groupby(nav.index.to_period('M')).last()
    expected = observed / observed.shift(1) - 1
    expected.iloc[0] = observed.iloc[0]/600 - 1
    if len(monthly) != 216 or not np.array_equal(monthly.Period, expected.index.astype(str)):
        raise ValueError('Monthly calendar mismatch')
    if not np.isfinite(monthly[STRATEGIES].to_numpy(float)).all():
        raise ValueError('Original monthly return table contains nonfinite values')
    monthly_error = float(np.max(np.abs(monthly[STRATEGIES].to_numpy() - expected.to_numpy())))
    if monthly_error > 1e-12:
        raise ValueError('NAV does not reconcile to the original monthly paths')
    public = frame(eight, 'public/phase8_monthly.csv').set_index('Period')
    if not np.array_equal(public.index, expected.index.astype(str)):
        raise ValueError('Phase8 comparison calendar mismatch')
    comparisons = {'MF': ('M','F'), 'MC': ('M','C'), 'CF': ('C','F'), 'NetME': ('M','E')}
    if not np.isfinite(public[list(comparisons)].to_numpy(float)).all():
        raise ValueError('Phase8 comparison table contains nonfinite values')
    phase8_error = max(float(np.max(np.abs(public[k].to_numpy()/100 -
                     (expected[a]-expected[b]).to_numpy()))) for k,(a,b) in comparisons.items())
    if phase8_error > 1e-12:
        raise ValueError('NAV does not reconcile to the Phase8 four comparisons')
    regimes = frame(eight, 'results/states.csv')
    if not np.array_equal(regimes.Period, monthly.Period):
        raise ValueError('Regime calendar mismatch')
    perf = frame(seven, 'results/performance.csv')
    perf = perf.loc[(perf.Capital==600)&(perf.Cost=='Base')&(perf.Method=='Whole')].copy()
    return nav, regimes, calendar, perf, {
        'phase7': meta7, 'phase8': meta8, 'monthly_max_abs_error': monthly_error,
        'phase8_monthly_max_abs_error': phase8_error, 'monthly_comparisons': 216*4}


def synthetic():
    """Deterministic fictitious NAVs for software demonstration, not a strategy."""
    dates = pd.bdate_range('2020-01-02', '2025-12-31')
    rng = np.random.default_rng(20261227)
    common = rng.standard_t(5, len(dates)-1)*0.007
    r = np.column_stack([common, common*0.65, common*0.55,
                         common*0.6+rng.normal(0,0.002,len(common))])+0.00015
    nav = pd.DataFrame(np.vstack([np.full(4,599.5),599.5*np.cumprod(1+r,axis=0)]),
                       index=dates, columns=STRATEGIES)
    nav.index.name='Date'
    periods=dates.to_period('M').unique()
    regimes=pd.DataFrame({'Period':periods.astype(str),'Weak':np.arange(len(periods))%2,
                          'High':(np.arange(len(periods))//2)%2,
                          'RealisedLoss':(np.arange(len(periods))//3)%2})
    return nav, regimes


def groups_for(nav, regimes):
    dates=nav.index[1:]
    groups=[]
    for window,(first,last) in WINDOWS.items():
        for day in dates[(dates.year>=first)&(dates.year<=last)]:
            groups.append({'Date':day.strftime('%Y-%m-%d'),'Window':window})
    for label in ['Weak','High','RealisedLoss']:
        mapping=regimes.set_index('Period')[label]
        values=mapping.reindex(dates.to_period('M').astype(str)).to_numpy()
        for day,value in zip(dates,values):
            groups.append({'Date':day.strftime('%Y-%m-%d'),'Window':f'{label}={int(value)}'})
    return pd.DataFrame(groups)


def _safe_stata_path(path):
    value=str(Path(path).resolve())
    if any(c in value for c in ['"', '`', '$', '\n', '\r']):
        raise ValueError('Stata paths cannot contain quotes, macro syntax or line breaks')
    return value


def stata_script(override=None):
    if override:
        result=Path(override).resolve()
        if not result.is_file(): raise FileNotFoundError(result)
        return result
    here=Path(__file__).resolve()
    for base in here.parents:
        candidate=base/'stata/tail_risk.do'
        if candidate.is_file(): return candidate
    raise FileNotFoundError('Pass --stata-do with the path to tail_risk.do')


def _compare(actual, expected, keys, values, tol=1e-11):
    if actual.duplicated(keys).any() or expected.duplicated(keys).any():
        raise ValueError('Duplicate verification keys')
    a=actual.set_index(keys).sort_index()
    b=expected.set_index(keys).sort_index()
    if not a.index.equals(b.index): raise ValueError('Verification keys differ')
    delta=[]
    for col in values:
        av,bv=a[col].to_numpy(float),b[col].to_numpy(float)
        if not np.allclose(av,bv,atol=tol,rtol=0,equal_nan=True):
            raise ValueError(f'Independent Stata comparison failed: {col}')
        finite=np.isfinite(av)&np.isfinite(bv)
        if finite.any(): delta.append(float(np.max(np.abs(av[finite]-bv[finite]))))
    return max(delta,default=0)


def native_command(executable, launch, *, os_name=None):
    """Build a batch command while retaining paths as separate arguments."""
    system = os.name if os_name is None else os_name
    return [str(executable), '/e' if system == 'nt' else '-b', 'do', str(launch)]


def run_native(nav, regimes, tables, output, executable, do_path=None):
    """Run Stata only on NAV, never Python returns or Python tail estimates."""
    with TemporaryDirectory(prefix='etf-tail-native-') as name:
        private=Path(name);inputs=private/'input';inputs.mkdir();native=private/'output';native.mkdir()
        nav.rename_axis('Date').reset_index().melt(id_vars='Date',var_name='Strategy',value_name='NAV').to_csv(inputs/'nav.csv',index=False,float_format='%.17g',date_format='%Y-%m-%d')
        groups_for(nav,regimes).to_csv(inputs/'groups.csv',index=False)
        launch=private/'launch.do'
        script=_safe_stata_path(stata_script(do_path));ind=_safe_stata_path(inputs);outd=_safe_stata_path(native)
        launch.write_text(f'version 19.0\ndo "{script}" "{ind}" "{outd}" 600\nexit, clear\n')
        process=subprocess.run(native_command(executable,launch),cwd=private,capture_output=True,timeout=120)
        completion=native/'completion.csv'
        if process.returncode or not completion.is_file():
            # Private diagnostic only: no runtime identity or license text in public evidence.
            logs=Path(mkdtemp(prefix='.private-stata-diagnostics-',dir=output.parent))
            for file in private.glob('*.log'): shutil.copy2(file,logs/file.name)
            raise RuntimeError(f'Native Stata did not finish; private diagnostics: {logs}')
        tail=pd.read_csv(native/'stata_tail.csv')
        expected=pd.concat([tables['tail_summary'],tables['regime_tail']],ignore_index=True)
        risk_error=_compare(tail,expected,['Strategy','Window','Level'],['N','TailWeight','VaR','ES'])
        if not tail.set_index(['Strategy','Window','Level']).Status.sort_index().equals(expected.set_index(['Strategy','Window','Level']).Status.sort_index()):
            raise ValueError('Stata suppression status differs')
        day=pd.read_csv(native/'stata_daily.csv');day['Date']=pd.to_datetime(day.Date)
        ref=tables['daily_returns'].rename_axis('Date').reset_index().melt(id_vars='Date',var_name='Strategy',value_name='Return')
        daily_error=_compare(day,ref,['Date','Strategy'],['Return'])
        perf=pd.read_csv(native/'stata_performance.csv')
        perf_error=_compare(perf,tables['performance'],['Strategy'],['EndUSD','CAGR','MDD','Volatility'],tol=1e-9)
        same=pd.read_csv(native/'stata_same_day.csv')
        same_error=_compare(same,tables['same_day_summary'],['AnchorStrategy','Level','Strategy'],['TailWeight','SelectedDays','MeanReturn','MeanLoss','OutperformWeight','TieWeight','UnderperformWeight'],tol=1e-9)
        same_keys=['AnchorStrategy','Level','Strategy']
        if not same.set_index(same_keys).Status.sort_index().equals(tables['same_day_summary'].set_index(same_keys).Status.sort_index()):
            raise ValueError('Stata same-day suppression status differs')
        for filename in ['stata_tail.csv','stata_same_day.csv','stata_performance.csv','completion.csv']:
            shutil.copy2(native/filename,output/filename)
        runtime=pd.read_csv(completion).StataVersion.iloc[0]
        return {'status':'passed','native_stata':'completed','stata_version':str(runtime),
                'scalar_checks':int(np.isfinite(tables['tail_summary'][['VaR','ES']].to_numpy()).sum()),
                'all_tail_scalar_checks':int(np.isfinite(tail[['VaR','ES']].to_numpy()).sum()),
                'tail_slots_checked':len(tail)*2,'daily_return_checks':len(ref),
                'max_abs_tail_error':risk_error,'max_abs_daily_error':daily_error,
                'max_abs_performance_error':perf_error,'max_abs_same_day_error':same_error,
                'stata_script_sha256':sha256(Path(script).read_bytes()).hexdigest()}


def recheck_trial(path, table):
    """Compare all 64 printed preliminary figures at their original precision."""
    rows=[];window=None
    for line in Path(path).read_text().splitlines():
        if line[:4].isdigit():
            first,last,_n,n=line.split();window=next(k for k,v in WINDOWS.items() if v==(int(first),int(last)))
        elif line.startswith('VaR '):
            level=int(line.split()[1]);vtext,etext=line.split(' ES ')
            vals=ast.literal_eval(vtext[vtext.index('{'):]);ess=ast.literal_eval(etext)
            for s in STRATEGIES:
                actual=table.loc[(table.Strategy==s)&(table.Window==window)&(table.Level==level)].iloc[0]
                for metric,expected in [('VaR',vals[s]/100),('ES',ess[s]/100)]:
                    error=abs(float(actual[metric])-expected)
                    if error>5.01e-8: raise ValueError('Preliminary printed result mismatch')
                    rows.append({'Strategy':s,'Window':window,'Level':level,'Metric':metric,
                                 'PriorRounded':expected,'Formal':float(actual[metric]),'AbsError':error})
    if len(rows)!=64: raise ValueError('Expected all 64 preliminary figures')
    return pd.DataFrame(rows)


def run(output, *, phase7=None, phase8=None, demo=False, stata=None, stata_do=None, prior_trial=None):
    output=Path(output).absolute()
    if output.exists() or output.is_symlink(): raise FileExistsError(f'Output already exists: {output}')
    if demo:
        nav,regimes=synthetic();calendar=nav.index;archived=None;source={'input_kind':'synthetic'}
    else:
        if phase7 is None or phase8 is None: raise ValueError('Both frozen archives are required')
        nav,regimes,calendar,archived,source=load_history(phase7,phase8);source['input_kind']='historical'
    tables=analyze(nav,regimes,expected_calendar=calendar)
    if archived is not None:
        ref=archived[['Strategy','EndUSD','CAGR','MDD']].copy();ref[['CAGR','MDD']]/=100
        source['original_performance_max_abs_error']=_compare(tables['performance'],ref,['Strategy'],['EndUSD','CAGR','MDD'],tol=1e-9)
    output.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix='.stage9-',dir=output.parent) as name:
        staged=Path(name)
        for key,value in tables.items():
            value.to_csv(staged/f'{key}.csv',index=key=='daily_returns',float_format='%.17g',date_format='%Y-%m-%d')
        regimes.to_csv(staged/'regime_definitions.csv',index=False)
        verification={'status':'python_only','scalar_checks':0,'native_stata':'not_requested'}
        if stata: verification.update(run_native(nav,regimes,tables,staged,stata,stata_do))
        if prior_trial:
            trial=recheck_trial(prior_trial,tables['tail_summary']);trial.to_csv(staged/'prior_trial_recheck.csv',index=False)
            verification['prior_trial_rechecked']=64;verification['prior_trial_precision']='0.00001 percentage point'
        manifest={'schema':'etf-tail-v1','version':__version__,'input_kind':source['input_kind'],
            'source':source,'python':platform.python_version(),'packages':{'numpy':np.__version__,'pandas':pd.__version__},
            'daily_closes':len(nav),'daily_returns':len(nav)-1,'first_close':str(nav.index[0].date()),
            'last_close':str(nav.index[-1].date()),'initial_capital':600,'strategies':STRATEGIES,
            'tail_levels':[95,99],'initial_day':'fee only; retained performance, excluded close-to-close risk',
            'VaR':'inverse empirical CDF ceil(p*N)','ES':'exact worst N*(1-p) losses, fractional boundary',
            'tie_policy':'equal boundary weights across tied losses','short_tail':'<5 suppressed; <20 limited',
            'forward_months':0,'code_hashes':{n:sha256(Path(__file__).with_name(n).read_bytes()).hexdigest() for n in ['stage9.py','tail_risk.py']}}
        (staged/'verification.json').write_text(json.dumps(verification,indent=2,allow_nan=False)+'\n')
        manifest['output_hashes']={p.name:sha256(p.read_bytes()).hexdigest() for p in sorted(staged.glob('*.csv'))}
        manifest['verification_sha256']=sha256((staged/'verification.json').read_bytes()).hexdigest()
        (staged/'manifest.json').write_text(json.dumps(manifest,indent=2,allow_nan=False)+'\n')
        staged.rename(output)
    return output


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase7-archive',type=Path);parser.add_argument('--phase8-archive',type=Path)
    parser.add_argument('--synthetic',action='store_true');parser.add_argument('--output-dir',type=Path,required=True)
    parser.add_argument('--stata',help='Licensed local Stata executable');parser.add_argument('--stata-do',type=Path)
    parser.add_argument('--prior-trial',type=Path,help='Optional local record of the 64 rounded preliminary figures')
    args=parser.parse_args(argv)
    if args.synthetic and (args.phase7_archive or args.phase8_archive): parser.error('Choose synthetic or archived inputs')
    try:
        out=run(args.output_dir,phase7=args.phase7_archive,phase8=args.phase8_archive,demo=args.synthetic,
                stata=args.stata,stata_do=args.stata_do,prior_trial=args.prior_trial)
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as error:
        parser.exit(1,f'Stage9 stopped: {error}\n')
    print(out)
    return 0


if __name__=='__main__': raise SystemExit(main())
