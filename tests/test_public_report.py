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
