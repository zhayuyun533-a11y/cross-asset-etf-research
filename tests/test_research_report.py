"""Report provenance guards use hand-built summary fixtures, never private data.

The fixture imitates the frozen run's envelope to exercise report validation.
Its arbitrary values are not simulated ETF performance and never leave tmp_path.
"""
import csv
from hashlib import sha256
import importlib.util
import json
from pathlib import Path

import pytest


MODULE_PATH = Path(__file__).resolve().parents[1] / 'tools/render_research_report.py'
SPEC = importlib.util.spec_from_file_location('etf_research_renderer', MODULE_PATH)
renderer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(renderer)


def dump(path, payload):
    path.write_text(json.dumps(payload), encoding='utf-8')


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)


def refresh(source, name):
    manifest = json.loads((source/'manifest.json').read_text())
    key = 'verification_sha256' if name == 'verification.json' else 'output_hashes'
    digest = sha256((source/name).read_bytes()).hexdigest()
    if key == 'verification_sha256':
        manifest[key] = digest
    else:
        manifest[key][name] = digest
    dump(source/'manifest.json', manifest)


@pytest.fixture
def report_fixture(tmp_path, monkeypatch):
    project = tmp_path/'isolated-project'; project.mkdir()
    docs = project/'docs'; docs.mkdir()
    source = tmp_path/'arbitrary-guard-input'; source.mkdir()
    monkeypatch.setattr(renderer, 'ROOT', project)
    block = lambda name: f'<!-- {name}:START -->\nfixture\n<!-- {name}:END -->'
    (project/'README.md').write_text('# Fixture\n'+block('RESULTS'))
    (docs/'executive-summary.md').write_text('# Fixture summary\n'+block('RESULTS'))
    (docs/'research-report.md').write_text('# Fixture report\n'+'\n'.join(block(q) for q in ['RESULTS','TAIL99','SEGMENTS','SAMEDAY','REGIMES','VERIFICATION']))
    strategies = ('E','F','C','M')
    write_csv(source/'performance.csv', [dict(Strategy=s,EndUSD=600,CAGR=.02,MDD=-.1,Volatility=.1,FirstClose='2008-01-02',LastClose='2025-12-31',NReturns=4528) for s in strategies])
    write_csv(source/'tail_summary.csv', [dict(Strategy=s,Window=w,Level=p,N=1000,TailWeight=50 if p==95 else 10,VaR=.01,ES=.02,Status='ok') for s in strategies for w in ['full_sample','development','validation','holdout'] for p in [95,99]])
    write_csv(source/'same_day_summary.csv', [dict(AnchorStrategy=a,Level=p,Strategy=s,MeanLoss=.02,TailWeight=50) for a in strategies for s in strategies for p in [95,99]])
    write_csv(source/'same_day_floor.csv', [dict(AnchorStrategy='E',SelectedDays=50,MeanLoss=.02)])
    write_csv(source/'regime_tail.csv', [dict(Strategy=s,Window=f'{state}={flag}',Level=p,N=1000,TailWeight=50 if p==95 else 10,VaR=.01,ES=.02,Status='ok') for state in ['Weak','High','RealisedLoss'] for flag in [0,1] for s in strategies for p in [95,99]])
    verification = dict(status='passed',native_stata='completed',stata_version='fixture',scalar_checks=64,all_tail_scalar_checks=160,daily_return_checks=18112,max_abs_tail_error=0)
    dump(source/'verification.json', verification)
    manifest = dict(input_kind='historical',source={'phase7':{'sha256':'b9e4399c6d3fa1d6383fb9e040fe18f6d8a7a0bb34cff9fc01cada1331aa6aca'},'phase8':{'sha256':'a42e91b5b8e7a9634395d0d8efc42803c80e0230810d1b6314412fd16f2ed54a'}},output_hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in source.glob('*.csv')},verification_sha256=sha256((source/'verification.json').read_bytes()).hexdigest())
    dump(source/'manifest.json',manifest)
    return project, source, docs


def snapshot(project):
    return {str(p.relative_to(project)):p.read_bytes() for p in project.rglob('*') if p.is_file()}


def reject_without_writes(report_fixture, pattern):
    project, source, docs = report_fixture
    before = snapshot(project)
    with pytest.raises(ValueError, match=pattern):
        renderer.render(source,docs)
    assert snapshot(project) == before


def test_valid_envelope_renders_only_isolated_artifacts(report_fixture):
    project,source,docs = report_fixture
    manifest=renderer.render(source,docs)
    assert manifest['generated_only'] is True and manifest['remote_publication'] == 'not_assessed' and manifest['raw_data_embedded'] is False
    assert '$600.00' in (docs/'research-report.html').read_text()
    for name,digest in manifest['outputs'].items():
        assert sha256((docs/name).read_bytes()).hexdigest()==digest
    assert all(('/'+'Users/') not in p.read_text() for p in docs.rglob('*') if p.is_file())


@pytest.mark.parametrize('name',['performance.csv','tail_summary.csv','regime_tail.csv','same_day_summary.csv','same_day_floor.csv'])
def test_changed_summary_fingerprint_rejected_before_writes(report_fixture,name):
    _,source,_ = report_fixture
    with (source/name).open('a') as handle:handle.write('\nchanged\n')
    reject_without_writes(report_fixture,'Result fingerprint mismatch')


def test_changed_verification_receipt_rejected(report_fixture):
    _,source,_ = report_fixture
    verification=json.loads((source/'verification.json').read_text());verification['native_stata']='not_requested'
    dump(source/'verification.json',verification)
    reject_without_writes(report_fixture,'Verification fingerprint mismatch')


@pytest.mark.parametrize('wrong',['synthetic','other'])
def test_different_data_scope_rejected_even_with_consistent_hashes(report_fixture,wrong):
    _,source,_ = report_fixture
    manifest=json.loads((source/'manifest.json').read_text());manifest['input_kind']=wrong;dump(source/'manifest.json',manifest)
    reject_without_writes(report_fixture,'original linked historical')


def test_different_linked_archive_rejected(report_fixture):
    _,source,_ = report_fixture
    manifest=json.loads((source/'manifest.json').read_text());manifest['source']['phase7']['sha256']='0'*64;dump(source/'manifest.json',manifest)
    reject_without_writes(report_fixture,'original linked historical')


@pytest.mark.parametrize('native',['not_requested','not_run',None])
def test_native_stata_required_even_when_receipt_hash_matches(report_fixture,native):
    _,source,_ = report_fixture
    verification=json.loads((source/'verification.json').read_text());verification['native_stata']=native;dump(source/'verification.json',verification);refresh(source,'verification.json')
    reject_without_writes(report_fixture,'verified native Stata run')


def test_failed_verification_not_promoted_to_report(report_fixture):
    _,source,_ = report_fixture
    verification=json.loads((source/'verification.json').read_text());verification['status']='failed';dump(source/'verification.json',verification);refresh(source,'verification.json')
    reject_without_writes(report_fixture,'must pass')


def test_different_historical_window_rejected(report_fixture):
    _,source,_ = report_fixture
    rows=renderer.read_csv(source/'performance.csv');rows[0]['LastClose']='2024-12-31';write_csv(source/'performance.csv',rows);refresh(source,'performance.csv')
    reject_without_writes(report_fixture,'only for the frozen')


def test_nan_tail_not_displayed_as_a_result(report_fixture):
    _,source,_ = report_fixture
    rows=renderer.read_csv(source/'tail_summary.csv');rows[0]['ES']='nan';write_csv(source/'tail_summary.csv',rows);refresh(source,'tail_summary.csv')
    reject_without_writes(report_fixture,'Non-finite ES')


def test_tail_order_violation_rejected(report_fixture):
    _,source,_ = report_fixture
    rows=renderer.read_csv(source/'tail_summary.csv');rows[0]['ES']='0.001';write_csv(source/'tail_summary.csv',rows);refresh(source,'tail_summary.csv')
    reject_without_writes(report_fixture,'Invalid required historical tail')
