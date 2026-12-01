#!/usr/bin/env python3
"""Independently verify native R three-proxy models in licensed native Stata."""
import argparse
import importlib.util
import json
import math
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory, mkdtemp

import numpy as np
import pandas as pd

_spec=importlib.util.spec_from_file_location('etf_stata_shared',Path(__file__).resolve().with_name('run.py'))
_shared=importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_shared)
find_stata,batch_command,safe_path,hashes=(_shared.find_stata,_shared.batch_command,_shared.safe_path,_shared.hashes)
INPUTS=('market_panel.csv','factor_coefficients.csv','factor_diagnostics.csv','exposure_manifest.json')
OUTPUTS=('stata_factor_coefficients.csv','stata_factor_diagnostics.csv','stata_factor_runtime.csv')
PANEL_COLUMNS=['Period','EReturn','MReturn','Difference','ECashWeight','MCashWeight','StockReturn','BondReturn','GoldReturn','IncludeInRegression']
COEFFICIENT_COLUMNS=['Model','Lag','Primary','Term','N','Estimate','SE','Lower95','Upper95','PValue','Status']
DIAGNOSTIC_COLUMNS=['Model','Lag','Primary','N','K','R2','AdjustedR2','ResidualSD','Status']


def _read(directory,name,columns):
    frame=pd.read_csv(directory/name)
    if list(frame.columns)!=columns:
        raise ValueError(f'Unexpected model schema: {name}')
    return frame


def validate_inputs(directory):
    meta=json.loads((directory/'exposure_manifest.json').read_text(encoding='utf-8'))
    if meta.get('engine')!='native-R-exposure' or meta.get('currency')!='USD' or meta.get('input_kind') not in ('historical','synthetic'):
        raise ValueError('Expected verified native R USD exposure research.')
    if meta.get('reconciliation',{}).get('status')!='passed' or meta.get('min_model_months')!=36 or meta.get('lag_settings')!={'primary':6,'sensitivity':[3,12]}:
        raise ValueError('Exposure model settings do not match the fixed verification rules.')
    for name in INPUTS[:3]:
        if hashes(directory,[name])[name]!=meta.get('output_hashes',{}).get(name):
            raise ValueError(f'Exposure input fingerprint does not match: {name}')
    for field in ('initial_capital','fee_bp'):
        value=meta.get(field)
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<0 or (field=='initial_capital' and value==0) or (field=='fee_bp' and value>=10000):
            raise ValueError(f'Invalid exposure setting: {field}')
    panel=_read(directory,'market_panel.csv',PANEL_COLUMNS)
    _read(directory,'factor_coefficients.csv',COEFFICIENT_COLUMNS)
    _read(directory,'factor_diagnostics.csv',DIAGNOSTIC_COLUMNS)
    if len(panel)==0:
        if meta.get('proxy_status')!='missing_proxies':
            raise ValueError('Empty model panel must explicitly state missing_proxies.')
    elif meta.get('proxy_status') not in ('available','synthetic'):
        raise ValueError('Nonempty model panel needs available proxies.')
    return meta,panel


def compare_results(inputs,outputs):
    errors={}
    for base,keys,columns in (
        ('factor_coefficients',['Model','Lag','Term'],COEFFICIENT_COLUMNS),
        ('factor_diagnostics',['Model','Lag'],DIAGNOSTIC_COLUMNS)):
        expected=_read(inputs,base+'.csv',columns)
        actual=_read(outputs,'stata_'+base+'.csv',columns)
        if expected.duplicated(keys).any() or actual.duplicated(keys).any() or len(actual)!=len(expected):
            raise ValueError(f'Duplicate or missing native model rows: {base}')
        expected=expected.sort_values(keys).reset_index(drop=True)
        actual=actual.sort_values(keys).reset_index(drop=True)
        for key in keys+['Status']:
            if not actual[key].equals(expected[key]):
                raise ValueError(f'Stata model reference mismatch: {base} {key}')
        differences=[]
        for column in set(columns)-set(keys)-{'Status'}:
            left=pd.to_numeric(actual[column],errors='raise').to_numpy(dtype=float)
            right=pd.to_numeric(expected[column],errors='raise').to_numpy(dtype=float)
            if not np.allclose(left,right,atol=1e-8,rtol=1e-8,equal_nan=True):
                raise ValueError(f'Stata model reference mismatch: {base} {column}')
            good=np.isfinite(left)&np.isfinite(right)
            if good.any():differences.append(float(np.max(np.abs(left[good]-right[good]))))
        errors[base+'_max_abs_error']=max(differences,default=0.)
    return errors


def run_factor_verification(input_directory,output_directory,*,stata=None):
    source=Path(input_directory).absolute()
    requested=Path(output_directory).absolute()
    if requested.exists() or requested.is_symlink():
        raise FileExistsError(f'Factor output already exists: {requested}')
    for name in INPUTS:
        path=source/name
        if source.is_symlink() or path.is_symlink():raise ValueError('Factor inputs must be regular files, not symlinks.')
        if not path.is_file():raise FileNotFoundError(f'Missing exposure input: {name}')
    source=source.resolve();output=requested.resolve()
    safe_path(output)
    if source==output or source.is_relative_to(output):raise ValueError('Factor output must not contain or replace inputs.')
    meta,panel=validate_inputs(source)
    original_hashes=hashes(source,INPUTS)
    native=safe_path(Path(__file__).resolve().with_name('factors.do'))
    if not native.is_file():raise FileNotFoundError('Missing native Stata factors.do.')
    executable=find_stata(stata)
    private_logs=Path(mkdtemp(prefix='etf-factor-private-'))
    output.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix='.etf-factor-',dir=output.parent) as temporary:
        stage=Path(temporary);frozen=stage/'_inputs';frozen.mkdir()
        for name in INPUTS:shutil.copyfile(source/name,frozen/name)
        if hashes(frozen,INPUTS)!=original_hashes:raise ValueError('Exposure input changed while freezing factor verification.')
        native_output=stage/'native';native_output.mkdir()
        launch=private_logs/'launch.do'
        launch.write_text(f'version 19.0\ndo "{native.as_posix()}" "{safe_path(frozen).as_posix()}" "{safe_path(native_output).as_posix()}" {len(panel)}\nexit, clear\n',encoding='utf-8')
        try:
            result=subprocess.run(batch_command(executable,launch),cwd=private_logs,capture_output=True,text=True,timeout=180)
        except (OSError,subprocess.TimeoutExpired) as error:
            raise RuntimeError(f'Could not run licensed Stata; private diagnostics: {private_logs}') from error
        marker=native_output/'factor_completion.csv'
        if result.returncode or not marker.is_file() or pd.read_csv(marker).to_dict('list')!={'Status':['ok']}:
            raise RuntimeError(f'Native Stata factor check did not complete; private diagnostics: {private_logs}')
        if hashes(source,INPUTS)!=original_hashes or hashes(frozen,INPUTS)!=original_hashes:
            raise ValueError('Exposure inputs changed during factor verification.')
        errors=compare_results(frozen,native_output)
        runtime=pd.read_csv(native_output/'stata_factor_runtime.csv',dtype=str)
        if list(runtime.columns)!=['StataVersion','OS'] or len(runtime)!=1:
            raise ValueError('Unexpected factor runtime metadata.')
        if not runtime.StataVersion.iloc[0].replace('.','').isdigit() or runtime.OS.iloc[0] not in ('MacOSX','Mac OS X','Windows','Unix','Linux'):
            raise ValueError('Unexpected factor runtime version or OS.')
        public={key:meta[key] for key in ('input_kind','currency','initial_capital','fee_bp','proxy_status')}
        public.update(schema_version=1,software_version='0.5.0',engine='native-Stata-factor-check',
            stata_version=runtime.StataVersion.iloc[0],input_hashes=original_hashes,output_hashes=hashes(native_output,OUTPUTS),
            included_months=int(pd.to_numeric(panel.IncludeInRegression).sum()) if len(panel) else 0,
            min_model_months=36,lag_settings={'primary':6,'sensitivity':[3,12]},
            verification={'status':'passed','absolute_tolerance':1e-8,'relative_tolerance':1e-8,**errors})
        for name in OUTPUTS:shutil.move(native_output/name,stage/name)
        shutil.rmtree(native_output)
        (stage/'factor_verification.json').write_text(json.dumps(public,indent=2)+'\n',encoding='utf-8')
        if output.exists() or output.is_symlink():raise FileExistsError(f'Output already exists: {output}')
        stage.rename(output)
    return output


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir',type=Path,required=True)
    parser.add_argument('--output-dir',type=Path,required=True)
    parser.add_argument('--stata',help='Path to your licensed Stata 19+ executable')
    args=parser.parse_args(argv)
    try: result=run_factor_verification(args.input_dir,args.output_dir,stata=args.stata)
    except (OSError,ValueError,RuntimeError,KeyError) as error:parser.exit(1,f'Stata factor verification failed: {error}\n')
    print(f'Verified native Stata factors saved to {result}')


if __name__=='__main__':main()
