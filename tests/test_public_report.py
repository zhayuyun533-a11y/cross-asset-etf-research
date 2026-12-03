"""Public research exports preserve results and exclude private input records."""

import importlib.util
import hashlib
import json
from pathlib import Path

import pytest


MODULE_PATH = Path(__file__).resolve().parents[1] / "tools/export_public_report.py"
TABLE_NAMES = (
    "summary", "portfolio_daily", "monthly_returns", "annual_returns", "rolling_windows",
    "rolling_comparison", "rolling_outcomes", "rolling_tradeoffs", "drawdown_episodes",
    "recovery", "allocation_summary", "allocation_weights", "target_allocations",
    "trade_statistics", "etf_annual_returns", "etf_max_drawdown", "etf_correlations",
    "etf_selection_rates", "fee_tables", "signals", "trade_summary",
)
SETTING_NAMES = (
    "schema_version", "software_version", "engine", "input_kind", "currency", "tickers",
    "requested_start", "requested_end", "first_close", "last_close", "initial_capital",
    "fee_bp", "fee_scenarios_bp", "cash_interest", "lookback_months", "momentum_threshold",
    "price_sha256",
)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_report(path, run, *, stata=None, exposure=None):
    """Model the public contract independently of the exporter's validator."""
    manifest = json.loads((run / "manifest.json").read_text())
    receipt = {
        "schema_version": 1,
        "manifest_sha256": sha256(run / "manifest.json"),
        "settings": {name: manifest[name] for name in SETTING_NAMES if name in manifest},
        "table_hashes": {
            name + ".csv": sha256(run / (name + ".csv"))
            for name in TABLE_NAMES if (run / (name + ".csv")).is_file()
        },
        "appendices": {},
    }
    for kind, directory in (("stata", stata), ("exposure", exposure)):
        if directory is None:
            continue
        filename = kind + "_manifest.json"
        metadata = json.loads((directory / filename).read_text())
        receipt["appendices"][kind] = {
            "manifest_sha256": sha256(directory / filename),
            "input_hashes": {name: metadata["input_hashes"][name] for name in (
                "portfolio_daily.csv", "monthly_returns.csv", "summary.csv", "recovery.csv", "manifest.json"
            )},
            "table_hashes": metadata["output_hashes"],
        }
    payload = json.dumps(receipt, ensure_ascii=True).replace("<", "\\u003c")
    path.write_text('<html><body>Public research<script id="etf-report-source-receipt" '
                    'type="application/json">' + payload + '</script></body></html>')
    return path


def make_run(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    (run / "summary.csv").write_text("Strategy,CAGR\nE,0.05\n")
    (run / "manifest.json").write_text(json.dumps({
        "input_kind": "historical", "currency": "USD", "tickers": ["SPY"],
        "initial_capital": 10000, "fee_bp": 10,
    }))
    return run


def load_module():
    spec = importlib.util.spec_from_file_location("export_public_report", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_public_export_uses_an_explicit_allowlist(tmp_path):
    run = tmp_path / "local-run"
    run.mkdir()
    (run / "summary.csv").write_text("Strategy,CAGR\nE,0.05\n")
    (run / "raw-prices.csv").write_text("PRIVATE_PRICE_SENTINEL")
    (run / "_inputs").mkdir()
    (run / "_inputs/prices.csv").write_text("PRIVATE_PRICE_SENTINEL")
    (run / "manifest.json").write_text(json.dumps({
        "input_kind": "historical", "source": {"provider": "Yahoo Finance", "local_path": "PRIVATE_PATH_SENTINEL"},
        "inputs": {"prices": "PRIVATE_PATH_SENTINEL"}, "initial_capital": 10000,
        "table_files": ["summary.csv", "raw-prices.csv"],
    }))
    report = tmp_path / "report.html"
    write_report(report, run)
    output = tmp_path / "published"
    load_module().export_public(run, report, output)
    assert (output / "index.html").read_bytes() == report.read_bytes()
    assert (output / "data/summary.csv").is_file()
    assert not (output / "data/raw-prices.csv").exists()
    texts = [path.read_text() for path in output.rglob("*") if path.is_file()]
    assert "PRIVATE_" not in "".join(texts)
    manifest = json.loads((output / "data/manifest.json").read_text())
    assert manifest["table_files"] == ["summary.csv"]
    with pytest.raises(FileExistsError):
        load_module().export_public(run, report, output)


def test_public_stata_export_rejects_stale_results_and_keeps_only_allowlist(tmp_path):
    import hashlib
    root = Path(__file__).resolve().parents[1]
    run = root/'docs/reports/data'
    native = tmp_path/'native'
    native.mkdir()
    files = ['stata_audit.csv','stata_recovery.csv','stata_monthly_pairs.csv','stata_inference.csv','stata_subperiods.csv','stata_runtime.csv']
    for name in files:
        (native/name).write_text('Status\nok\n')
    (native/'private.log').write_text('PRIVATE_LICENSE_SENTINEL')
    settings=json.loads((run/'manifest.json').read_text())
    meta={key:settings[key] for key in ('initial_capital','currency','fee_bp','input_kind')}
    meta.update(schema_version=1,software_version='0.4.0',engine='native-Stata',stata_version='19.5',paired_months=216,
                lag_settings={'primary':6,'sensitivity':[3,12],'minimum_months':24},verification={'status':'passed','recovery':'matched'},
                input_hashes={name:hashlib.sha256((run/name).read_bytes()).hexdigest() for name in ('summary.csv','portfolio_daily.csv','monthly_returns.csv','recovery.csv','manifest.json')},
                output_hashes={name:hashlib.sha256((native/name).read_bytes()).hexdigest() for name in files},
                private_path='PRIVATE_PATH_SENTINEL')
    (native/'stata_manifest.json').write_text(json.dumps(meta))
    report=tmp_path/'index.html'
    write_report(report, run, stata=native)
    output=tmp_path/'published'
    exporter=load_module()
    exporter.export_public(run,report,output,stata_directory=native)
    assert all((output/'data'/name).is_file() for name in files)
    assert not (output/'data/private.log').exists()
    assert 'PRIVATE_' not in (output/'data/stata_manifest.json').read_text()
    public_meta = json.loads((output/'data/stata_manifest.json').read_text())
    assert public_meta['input_hashes']['manifest.json'] == sha256(output/'data/manifest.json')
    assert public_meta['source_manifest_sha256'] == sha256(run/'manifest.json')
    # The downloaded sanitized tables and metadata remain a valid input after rerendering.
    rerender = write_report(tmp_path/'rerender.html', output/'data', stata=output/'data')
    exporter.export_public(output/'data', rerender, tmp_path/'republished', stata_directory=output/'data')
    meta['input_hashes']['summary.csv']='0'*64
    (native/'stata_manifest.json').write_text(json.dumps(meta))
    with pytest.raises(ValueError,match='fingerprint|hash|match'):
        exporter.export_public(run,report,tmp_path/'stale',stata_directory=native)
    assert not (tmp_path/'stale').exists()


def test_public_exposure_export_checks_identity_and_excludes_private_inputs(tmp_path):
    import hashlib
    root=Path(__file__).resolve().parents[1]
    run=root/'docs/reports/data'
    directory=tmp_path/'exposure';directory.mkdir()
    files=[name+'.csv' for name in ('asset_map','exposure_monthly','attribution_monthly','attribution_summary','market_factors','market_panel','market_regimes','factor_coefficients','factor_diagnostics')]
    for name in files:(directory/name).write_text('Status\nok\n')
    (directory/'_inputs').mkdir()
    (directory/'_inputs/prices.csv').write_text('PRIVATE_PRICE_SENTINEL')
    (directory/'local.log').write_text('PRIVATE_LOG_SENTINEL')
    source=json.loads((run/'manifest.json').read_text())
    meta={k:source[k] for k in ('input_kind','currency','initial_capital','fee_bp','tickers','price_sha256')}
    meta.update(schema_version=1,software_version='0.5.0',engine='native-R-exposure',first_month='2008-01',last_month='2025-12',
      table_files=files,input_hashes={n:hashlib.sha256((run/n).read_bytes()).hexdigest() for n in ('portfolio_daily.csv','monthly_returns.csv','summary.csv','recovery.csv','manifest.json')},
      output_hashes={n:hashlib.sha256((directory/n).read_bytes()).hexdigest() for n in files},
      reconciliation={'status':'passed','daily_money_tolerance':1e-7,'daily_money_relative_tolerance':1e-10,
                      'daily_money_scale':'reference_nav','monthly_rate_tolerance':1e-10},
      proxy_status='available',proxy_tickers=['SPY','IEF','GLD'],excluded_initial_month='2008-01',min_model_months=36,
      lag_settings={'primary':6,'sensitivity':[3,12]},macro={'status':'not_requested'},private_path='PRIVATE_PATH_SENTINEL')
    (directory/'exposure_manifest.json').write_text(json.dumps(meta))
    report=write_report(tmp_path/'report.html',run,exposure=directory)
    published=tmp_path/'published'
    load_module().export_public(run,report,published,exposure_directory=directory)
    assert all((published/'data'/name).is_file() for name in files)
    assert not (published/'data/_inputs').exists()
    assert not (published/'data/local.log').exists()
    assert 'PRIVATE_' not in (published/'data/exposure_manifest.json').read_text()
    public_meta=json.loads((published/'data/exposure_manifest.json').read_text())
    assert public_meta['input_hashes']['manifest.json']==sha256(published/'data/manifest.json')
    assert public_meta['source_manifest_sha256']==sha256(run/'manifest.json')
    assert public_meta['reconciliation']==meta['reconciliation']
    rerender=write_report(tmp_path/'rerender.html',published/'data',exposure=published/'data')
    load_module().export_public(published/'data',rerender,tmp_path/'republished',exposure_directory=published/'data')
    meta['reconciliation']['daily_money_relative_tolerance']=1
    (directory/'exposure_manifest.json').write_text(json.dumps(meta))
    invalid=write_report(tmp_path/'invalid-tolerance.html',run,exposure=directory)
    with pytest.raises(ValueError,match='tolerance|reconciliation'):
        load_module().export_public(run,invalid,tmp_path/'invalid-tolerance',exposure_directory=directory)
    assert not (tmp_path/'invalid-tolerance').exists()
    meta['reconciliation']['daily_money_relative_tolerance']=1e-10
    meta['input_hashes']['summary.csv']='0'*64
    (directory/'exposure_manifest.json').write_text(json.dumps(meta))
    with pytest.raises(ValueError,match='hash|fingerprint|match'):
        load_module().export_public(run,report,tmp_path/'stale',exposure_directory=directory)
    assert not (tmp_path/'stale').exists()


@pytest.mark.parametrize("fault", ["missing", "duplicate", "malformed", "settings", "table", "manifest"])
def test_export_rejects_missing_or_stale_html_atomically(tmp_path, fault):
    run=make_run(tmp_path)
    report=write_report(tmp_path/'report.html',run)
    if fault=='missing':
        report.write_text('<html>Old historical report without a source receipt</html>')
    elif fault=='duplicate':
        report.write_text(report.read_text()+report.read_text())
    elif fault=='malformed':
        report.write_text('<script id="etf-report-source-receipt" type="application/json">{</script>')
    elif fault=='settings':
        manifest=json.loads((run/'manifest.json').read_text())
        manifest.update(input_kind='synthetic',fee_bp=25,tickers=['DEMOETF1'])
        (run/'manifest.json').write_text(json.dumps(manifest))
    elif fault=='table':
        (run/'summary.csv').write_text('Strategy,CAGR\nE,0.25\n')
    else:
        manifest=json.loads((run/'manifest.json').read_text())
        manifest['source']={'provider':'A different source after rendering'}
        (run/'manifest.json').write_text(json.dumps(manifest))
    output=tmp_path/'published'
    with pytest.raises(ValueError,match='receipt|fingerprint|match'):
        load_module().export_public(run,report,output)
    assert not output.exists()
    assert not list(tmp_path.glob('.etf-public-*'))


@pytest.mark.parametrize("kind", ['stata','exposure'])
def test_appendix_rejects_changed_source_manifest_even_with_same_csvs(tmp_path, kind):
    """A fresh HTML receipt must not bless appendix results from an earlier manifest."""
    root=Path(__file__).resolve().parents[1]
    import shutil
    run=tmp_path/'run'
    shutil.copytree(root/'docs/reports/data',run)
    directory=tmp_path/'appendix';directory.mkdir()
    files=(['stata_audit','stata_recovery','stata_monthly_pairs','stata_inference','stata_subperiods','stata_runtime']
           if kind=='stata' else ['asset_map','exposure_monthly','attribution_monthly','attribution_summary',
                                 'market_factors','market_panel','market_regimes','factor_coefficients','factor_diagnostics'])
    for name in files:(directory/(name+'.csv')).write_text('Status\nok\n')
    source=json.loads((run/'manifest.json').read_text())
    metadata={name:source[name] for name in ('input_kind','currency','initial_capital','fee_bp','tickers','price_sha256')}
    metadata.update(schema_version=1,software_version='0.5.0',engine='native-Stata' if kind=='stata' else 'native-R-exposure',
      stata_version='19.5',paired_months=216,first_month='2008-01',last_month='2025-12',
      lag_settings={'primary':6,'sensitivity':[3,12],'minimum_months':24},
      verification={'status':'passed','recovery':'matched'},reconciliation={'status':'passed'},
      table_files=[n+'.csv' for n in files],
      input_hashes={n:sha256(run/n) for n in ('portfolio_daily.csv','monthly_returns.csv','summary.csv','recovery.csv','manifest.json')},
      output_hashes={n+'.csv':sha256(directory/(n+'.csv')) for n in files},
      proxy_status='available',proxy_tickers=['SPY','IEF','GLD'],excluded_initial_month='2008-01',
      min_model_months=36,macro={'status':'not_requested'})
    (directory/(kind+'_manifest.json')).write_text(json.dumps(metadata))
    source['rules']['execution']='Changed source manifest after appendix execution'
    (run/'manifest.json').write_text(json.dumps(source))
    kwargs={kind+'_directory':directory}
    report=write_report(tmp_path/'report.html',run,**{kind:directory})
    with pytest.raises(ValueError,match='manifest.json|fingerprint|match'):
        load_module().export_public(run,report,tmp_path/'published',**kwargs)
    assert not (tmp_path/'published').exists()


def test_export_rejects_html_with_unpublished_appendix(tmp_path):
    run=make_run(tmp_path)
    report=write_report(tmp_path/'report.html',run)
    receipt=json.loads(report.read_text().split('type="application/json">')[1].split('</script>')[0])
    receipt['appendices']['stata']={'manifest_sha256':'0'*64,'input_hashes':{},'table_hashes':{}}
    report.write_text('<script id="etf-report-source-receipt" type="application/json">'+json.dumps(receipt)+'</script>')
    with pytest.raises(ValueError,match='appendi|receipt|match'):
        load_module().export_public(run,report,tmp_path/'published')
    assert not (tmp_path/'published').exists()


@pytest.mark.parametrize('fault', ['missing','changed'])
def test_export_rejects_html_without_matching_requested_appendix(tmp_path, fault):
    run=make_run(tmp_path)
    for name in ('portfolio_daily.csv','monthly_returns.csv','recovery.csv'):
        (run/name).write_text('Status\nok\n')
    directory=tmp_path/'stata';directory.mkdir()
    names=('stata_audit.csv','stata_recovery.csv','stata_monthly_pairs.csv','stata_inference.csv',
           'stata_subperiods.csv','stata_runtime.csv')
    for name in names:(directory/name).write_text('Status\nok\n')
    metadata=json.loads((run/'manifest.json').read_text())
    metadata.update(schema_version=1,software_version='0.5.0',engine='native-Stata',stata_version='19.5',paired_months=216,
      lag_settings={'primary':6,'sensitivity':[3,12],'minimum_months':24},verification={'status':'passed','recovery':'matched'},
      input_hashes={n:sha256(run/n) for n in ('portfolio_daily.csv','monthly_returns.csv','summary.csv','recovery.csv','manifest.json')},
      output_hashes={n:sha256(directory/n) for n in names})
    (directory/'stata_manifest.json').write_text(json.dumps(metadata))
    report=write_report(tmp_path/'report.html',run,stata=directory if fault=='changed' else None)
    if fault=='changed':
        (directory/'stata_audit.csv').write_text('Status\nnew audit result\n')
        metadata['output_hashes']['stata_audit.csv']=sha256(directory/'stata_audit.csv')
        (directory/'stata_manifest.json').write_text(json.dumps(metadata))
    with pytest.raises(ValueError,match='appendi|receipt|match'):
        load_module().export_public(run,report,tmp_path/'published',stata_directory=directory)
    assert not (tmp_path/'published').exists()


@pytest.mark.parametrize('kind', ['base','stata','exposure'])
def test_export_rejects_tables_changed_during_copy_atomically(tmp_path, monkeypatch, kind):
    run=make_run(tmp_path)
    for name in ('portfolio_daily.csv','monthly_returns.csv','recovery.csv'):
        (run/name).write_text('Status\nok\n')
    kwargs={}
    report_kwargs={}
    target=run/'summary.csv'
    if kind!='base':
        directory=tmp_path/'appendix';directory.mkdir()
        names=(('stata_audit.csv','stata_recovery.csv','stata_monthly_pairs.csv','stata_inference.csv',
                'stata_subperiods.csv','stata_runtime.csv') if kind=='stata' else
               ('asset_map.csv','exposure_monthly.csv','attribution_monthly.csv','attribution_summary.csv',
                'market_factors.csv','market_panel.csv','market_regimes.csv','factor_coefficients.csv','factor_diagnostics.csv'))
        for name in names:(directory/name).write_text('Status\nok\n')
        metadata=json.loads((run/'manifest.json').read_text())
        metadata.update(schema_version=1,software_version='0.5.1',
          engine='native-Stata' if kind=='stata' else 'native-R-exposure',stata_version='19.5',paired_months=216,
          first_month='2008-01',last_month='2025-12',price_sha256=None,
          lag_settings={'primary':6,'sensitivity':[3,12],'minimum_months':24},
          verification={'status':'passed','recovery':'matched'},reconciliation={'status':'passed'},
          table_files=list(names),
          input_hashes={n:sha256(run/n) for n in ('portfolio_daily.csv','monthly_returns.csv','summary.csv','recovery.csv','manifest.json')},
          output_hashes={n:sha256(directory/n) for n in names},proxy_status='available',proxy_tickers=['SPY','IEF','GLD'],
          excluded_initial_month='2008-01',min_model_months=36,macro={'status':'not_requested'})
        (directory/(kind+'_manifest.json')).write_text(json.dumps(metadata))
        kwargs[kind+'_directory']=directory
        report_kwargs[kind]=directory
        target=directory/names[0]
    report=write_report(tmp_path/'report.html',run,**report_kwargs)
    exporter=load_module()
    original_copy=exporter.shutil.copyfile

    def change_before_copy(source, destination, *args, **kwargs):
        if Path(source)==target:
            target.write_text('Status\nchanged after receipt validation\n')
        return original_copy(source,destination,*args,**kwargs)

    monkeypatch.setattr(exporter.shutil,'copyfile',change_before_copy)
    output=tmp_path/'published'
    with pytest.raises(ValueError,match='staged|fingerprint|match'):
        exporter.export_public(run,report,output,**kwargs)
    assert 'changed after receipt validation' in target.read_text()
    assert not output.exists()
    assert not list(tmp_path.glob('.etf-public-*'))


@pytest.mark.native_r
def test_report_currency_survives_quarto_without_becoming_math(tmp_path):
    """Currency in generated HTML must not swallow table tags as dollar math."""
    import os
    import re
    import shutil
    import subprocess
    from html.parser import HTMLParser

    rscript = os.environ.get('ETF_RSCRIPT') or shutil.which('Rscript')
    quarto = os.environ.get('ETF_QUARTO') or shutil.which('quarto')
    if not rscript or not quarto:
        pytest.skip('Native R and Quarto are optional for Python users')
    root = MODULE_PATH.parents[1]
    chunks = re.findall(r'```\{r\}\n(.*?)\n```', (root/'r/report.qmd').read_text(), re.S)
    setup = next(chunk for chunk in chunks if '#| label: setup\n' in chunk)
    overview = next(chunk for chunk in chunks if 'class="study-band"' in chunk)
    parameters = {'run_dir': str(root/'docs/reports/data'), 'stata_dir': None, 'exposure_dir': None}
    prefix = 'params <- jsonlite::fromJSON('+json.dumps(json.dumps(parameters))+',simplifyVector=FALSE)\n'
    fixture = tmp_path/'currency.qmd'
    fixture.write_text('---\nformat:\n  html:\n    theme: none\nexecute:\n  echo: false\n---\n\n'
                       '```{r}\n'+prefix+setup+'\n```\n\n```{r}\n'+overview+'\n```\n\n'
                       '```{r}\n#| results: asis\n'
                       'html_table(data.frame(Component=c("REIT M","fee E"),Amount=money(c(1576,-101))))\n```\n')
    environment = dict(os.environ, QUARTO_R=str(Path(rscript).resolve().parent))
    result = subprocess.run([quarto, 'render', str(fixture), '--to', 'html'], cwd=tmp_path,
                            env=environment, capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, result.stderr

    class CurrencyHTML(HTMLParser):
        def __init__(self):
            super().__init__()
            self.cells = []
            self.cell = None
            self.math = []

        def handle_starttag(self, tag, attrs):
            if tag == 'td':
                self.cell = ''
            if 'math' in dict(attrs).get('class', '').split():
                self.math.append(tag)

        def handle_data(self, data):
            if self.cell is not None:
                self.cell += data

        def handle_endtag(self, tag):
            if tag == 'td' and self.cell is not None:
                self.cells.append(self.cell.strip())
                self.cell = None

    rendered = (tmp_path/'currency.html').read_text()
    parser = CurrencyHTML()
    parser.feed(rendered)
    assert parser.math == [], 'Currency became a math node containing adjacent HTML'
    assert parser.cells == ['REIT M', '$1,576', 'fee E', '$-101']
    assert re.search(r'class="metric-value">\s*\$[\d,]+\s*</div>', rendered)


@pytest.mark.native_r
@pytest.mark.parametrize('target', [None,'legacy_public_manifest','summary.csv','manifest.json','stata_audit.csv','stata_manifest.json',
                                   'exposure_monthly.csv','exposure_manifest.json'])
def test_report_receipt_rejects_inputs_changed_after_loading(tmp_path, target):
    """Exercise the report's real setup and receipt chunks without rendering plots."""
    import os
    import re
    import shutil
    import subprocess

    rscript=os.environ.get('ETF_RSCRIPT') or shutil.which('Rscript')
    if not rscript:
        pytest.skip('Native R runtime is optional for Python users')
    root=MODULE_PATH.parents[1]
    run=tmp_path/'run'
    shutil.copytree(root/'docs/reports/data',run)
    if target=='legacy_public_manifest':
        (run/'public_manifest.json').write_text(json.dumps(json.loads((run/'manifest.json').read_text())))
    kind='stata' if target and target.startswith('stata_') else 'exposure' if target and target.startswith('exposure_') else None
    if kind:
        path=run/(kind+'_manifest.json')
        metadata=json.loads(path.read_text())
        metadata['input_hashes']['manifest.json']=sha256(run/'manifest.json')
        path.write_text(json.dumps(metadata))
    chunks=re.findall(r'```\{r\}\n(.*?)\n```',(root/'r/report.qmd').read_text(),re.S)
    setup=next(chunk for chunk in chunks if '#| label: setup\n' in chunk)
    receipt=next(chunk for chunk in chunks if '#| label: report-source-receipt\n' in chunk)
    appendix_setup=''
    if kind=='exposure':
        appendix_setup=re.findall(r'```\{r\}\n(.*?)\n```',(root/'r/exposure-report.qmd').read_text(),re.S)[0]
    script=tmp_path/'report-chunks.R'
    parameters={'run_dir':str(run),'stata_dir':str(run) if kind=='stata' else None,
                'exposure_dir':str(run) if kind=='exposure' else None}
    prefix='params <- jsonlite::fromJSON('+json.dumps(json.dumps(parameters))+',simplifyVector=FALSE)\n'
    mutation=('cat("\\n",file='+json.dumps(str(run/target))+',append=TRUE)\n') if target and target!='legacy_public_manifest' else ''
    script.write_text(prefix+setup+'\n'+appendix_setup+'\nhas_exposure <- '+('TRUE' if kind=='exposure' else 'FALSE')+'\n'+mutation+receipt)
    result=subprocess.run([rscript,str(script)],cwd=tmp_path,capture_output=True,text=True,timeout=30)
    if target in (None,'legacy_public_manifest'):
        assert result.returncode==0,result.stderr
        assert 'etf-report-source-receipt' in result.stdout
        report=tmp_path/'report.html'
        report.write_text(result.stdout)
        load_module().export_public(run,report,tmp_path/'published')
    else:
        assert result.returncode!=0,'The report emitted a receipt for inputs changed after its tables were loaded'
        assert re.search('changed.*render|render.*changed|snapshot',result.stderr,re.I),result.stderr
