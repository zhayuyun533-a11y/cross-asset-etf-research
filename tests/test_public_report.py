"""Public research exports preserve results and exclude private input records."""

import importlib.util
import json
from pathlib import Path

import pytest


MODULE_PATH = Path(__file__).resolve().parents[1] / "tools/export_public_report.py"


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
    report.write_text("<html><body>Public research</body></html>")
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
    report.write_text('<html>Study</html>')
    output=tmp_path/'published'
    exporter=load_module()
    exporter.export_public(run,report,output,stata_directory=native)
    assert all((output/'data'/name).is_file() for name in files)
    assert not (output/'data/private.log').exists()
    assert 'PRIVATE_' not in (output/'data/stata_manifest.json').read_text()
    meta['input_hashes']['summary.csv']='0'*64
    (native/'stata_manifest.json').write_text(json.dumps(meta))
    with pytest.raises(ValueError,match='fingerprint|hash|match'):
        exporter.export_public(run,report,tmp_path/'stale',stata_directory=native)
    assert not (tmp_path/'stale').exists()
