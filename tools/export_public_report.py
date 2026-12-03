"""Export an HTML report and approved derived CSVs for GitHub Pages."""

import argparse
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory


PUBLIC_TABLES = {
    "summary", "portfolio_daily", "monthly_returns", "annual_returns",
    "rolling_windows", "rolling_comparison", "rolling_outcomes", "rolling_tradeoffs",
    "drawdown_episodes", "recovery", "allocation_summary", "allocation_weights",
    "target_allocations", "trade_statistics", "etf_annual_returns",
    "etf_max_drawdown", "etf_correlations", "etf_selection_rates",
    "fee_tables", "signals", "trade_summary",
}
PUBLIC_MANIFEST_FIELDS = {
    "schema_version", "software_version", "engine", "input_kind", "currency",
    "tickers", "requested_start", "requested_end", "first_close", "last_close",
    "initial_capital", "fee_bp", "fee_scenarios_bp", "cash_interest",
    "lookback_months", "momentum_threshold", "price_sha256", "retrieved_at",
    "calendar", "rules", "R_version", "packages", "verification",
}
STATA_FILES = ("stata_audit.csv", "stata_recovery.csv", "stata_monthly_pairs.csv", "stata_inference.csv", "stata_subperiods.csv", "stata_runtime.csv")
STATA_INPUTS = ("portfolio_daily.csv", "monthly_returns.csv", "summary.csv", "recovery.csv")
EXPOSURE_TABLES = ("asset_map", "exposure_monthly", "attribution_monthly", "attribution_summary",
                   "market_factors", "market_panel", "market_regimes", "factor_coefficients", "factor_diagnostics")
REPORT_SETTINGS = (
    "schema_version", "software_version", "engine", "input_kind", "currency", "tickers",
    "requested_start", "requested_end", "first_close", "last_close", "initial_capital",
    "fee_bp", "fee_scenarios_bp", "cash_interest", "lookback_months", "momentum_threshold", "price_sha256",
)


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class _ReceiptParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.receipts = []
        self.active = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if attributes.get("id") == "etf-report-source-receipt":
            if tag != "script" or attributes.get("type") != "application/json":
                raise ValueError("The report source receipt must be a JSON script.")
            self.active = []
            self.receipts.append(self.active)

    def handle_data(self, data):
        if self.active is not None:
            self.active.append(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self.active = None


def validate_report_receipt(report_bytes, run_directory, manifest, filenames, appendices):
    parser = _ReceiptParser()
    try:
        parser.feed(report_bytes.decode("utf-8"))
        parser.close()
        if len(parser.receipts) != 1 or parser.active is not None:
            raise ValueError("The HTML must contain exactly one complete report source receipt.")
        receipt = json.loads("".join(parser.receipts[0]))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("The report source receipt is invalid.") from error
    expected = {
        "schema_version": 1,
        "manifest_sha256": file_hash(run_directory / "manifest.json"),
        "settings": {key: manifest[key] for key in REPORT_SETTINGS if key in manifest},
        "table_hashes": {name: file_hash(run_directory / name) for name in filenames},
        "appendices": {},
    }
    for kind, (directory, metadata, names) in appendices.items():
        expected["appendices"][kind] = {
            "manifest_sha256": file_hash(directory / (kind + "_manifest.json")),
            "input_hashes": {name: metadata["input_hashes"][name] for name in (*STATA_INPUTS, "manifest.json")},
            "table_hashes": {name: file_hash(directory / name) for name in names},
        }
    if receipt != expected:
        raise ValueError("The report source receipt does not match this run's settings, tables or appendices.")
    return receipt


def source_manifest_hash(metadata):
    value = metadata.get("source_manifest_sha256", metadata["input_hashes"]["manifest.json"])
    if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("The original source manifest fingerprint is invalid.")
    return value


def public_exposure_metadata(directory, run_directory, manifest):
    metadata = json.loads((directory / "exposure_manifest.json").read_text(encoding="utf-8"))
    for name in (*STATA_INPUTS, "manifest.json"):
        if hashlib.sha256((run_directory / name).read_bytes()).hexdigest() != metadata.get("input_hashes", {}).get(name):
            raise ValueError(f"Exposure input fingerprint does not match: {name}")
    for name in ("input_kind", "currency", "initial_capital", "fee_bp", "tickers", "price_sha256"):
        if metadata.get(name) != manifest.get(name):
            raise ValueError(f"Exposure settings do not match: {name}")
    if metadata.get("reconciliation", {}).get("status") != "passed" or metadata.get("engine") != "native-R-exposure":
        raise ValueError("Exposure replay and contribution checks must have passed.")
    status = metadata.get("macro", {}).get("status")
    if status not in ("available", "not_requested"):
        raise ValueError("Unknown economic environment source status.")
    names = [name + ".csv" for name in EXPOSURE_TABLES]
    if status == "available":
        names += ["macro_monthly.csv", "economic_regimes.csv"]
    if set(metadata.get("table_files", [])) != set(names):
        raise ValueError("Exposure public file list does not match the approved schema.")
    for name in names:
        path = directory / name
        if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != metadata.get("output_hashes", {}).get(name):
            raise ValueError(f"Exposure output fingerprint does not match: {name}")
    fields = ("schema_version", "software_version", "engine", "input_kind", "currency", "initial_capital", "fee_bp", "tickers",
              "first_month", "last_month", "price_sha256", "proxy_status", "proxy_tickers", "excluded_initial_month", "min_model_months", "lag_settings")
    public = {key: metadata[key] for key in fields}
    public["input_hashes"] = {key: metadata["input_hashes"][key] for key in (*STATA_INPUTS, "manifest.json")}
    public["output_hashes"] = {key: metadata["output_hashes"][key] for key in names}
    public["table_files"] = names
    public["source_manifest_sha256"] = source_manifest_hash(metadata)
    reconciliation = metadata["reconciliation"]
    for key, expected in (("daily_money_tolerance", 1e-7), ("daily_money_relative_tolerance", 1e-10),
                          ("daily_money_scale", "reference_nav"), ("monthly_rate_tolerance", 1e-10)):
        if key in reconciliation and reconciliation[key] != expected:
            raise ValueError(f"Exposure reconciliation tolerance does not match: {key}")
    if ("daily_money_relative_tolerance" in reconciliation) != ("daily_money_scale" in reconciliation):
        raise ValueError("Exposure reconciliation requires a relative tolerance and its reference scale.")
    public["reconciliation"] = {key: reconciliation[key] for key in (
        "status", "daily_money_tolerance", "daily_money_relative_tolerance", "daily_money_scale", "monthly_rate_tolerance"
    ) if key in reconciliation}
    macro = metadata["macro"]
    macro_fields = ("status", "provider", "requested_start", "requested_end", "warmup_start", "retrieved_at", "frequency",
                    "series", "actual_download_urls", "normalized_hashes", "raw_hashes", "retrospective_only", "revised_history",
                    "point_in_time", "release_lag_modelled", "thresholds", "recession_convention", "cash_interest_remains_zero",
                    "analysis_start", "analysis_end", "observations", "allow_known_cpi_gap", "missing_policy", "missing_observations", "coverage")
    public["macro"] = {key: macro[key] for key in macro_fields if key in macro}
    return public


def public_stata_metadata(directory, run_directory, manifest):
    metadata = json.loads((directory / "stata_manifest.json").read_text(encoding="utf-8"))
    for name in (*STATA_INPUTS, "manifest.json"):
        if hashlib.sha256((run_directory / name).read_bytes()).hexdigest() != metadata.get("input_hashes", {}).get(name):
            raise ValueError(f"Stata input fingerprint does not match: {name}")
    for name in STATA_FILES:
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != metadata.get("output_hashes", {}).get(name):
            raise ValueError(f"Stata output fingerprint does not match: {name}")
    for name in ("input_kind", "currency", "initial_capital", "fee_bp"):
        if metadata.get(name) != manifest.get(name):
            raise ValueError(f"Stata settings do not match: {name}")
    if metadata.get("verification", {}).get("status") != "passed" or metadata.get("lag_settings") != {"primary": 6, "sensitivity": [3, 12], "minimum_months": 24}:
        raise ValueError("Stata metadata does not contain the verified research rules.")
    keys = ("schema_version", "software_version", "engine", "stata_version", "paired_months", "input_kind", "currency", "initial_capital", "fee_bp", "lag_settings")
    public = {key: metadata[key] for key in keys}
    public["input_hashes"] = {key: metadata["input_hashes"][key] for key in (*STATA_INPUTS, "manifest.json")}
    public["output_hashes"] = {key: metadata["output_hashes"][key] for key in STATA_FILES}
    public["verification"] = {"status": "passed", "recovery": "matched"}
    public["source_manifest_sha256"] = source_manifest_hash(metadata)
    return public


def export_public(run_directory, report, output, *, stata_directory=None, exposure_directory=None):
    if output.exists():
        raise FileExistsError(f"Public output already exists: {output}")
    manifest = json.loads((run_directory / "manifest.json").read_text(encoding="utf-8"))
    stata_public = public_stata_metadata(Path(stata_directory), run_directory, manifest) if stata_directory is not None else None
    exposure_public = public_exposure_metadata(Path(exposure_directory), run_directory, manifest) if exposure_directory is not None else None
    source = manifest.get("source", {})
    public = {key: value for key, value in manifest.items() if key in PUBLIC_MANIFEST_FIELDS}
    public["source"] = {key: source[key] for key in ("provider", "download_client", "price_field", "currency", "verification") if key in source}
    filenames = [name + ".csv" for name in sorted(PUBLIC_TABLES) if (run_directory / (name + ".csv")).is_file()]
    public["table_files"] = filenames
    public["data_base_url"] = "data/"
    appendices = {}
    for kind, directory, metadata, names in (
        ("stata", stata_directory, stata_public, STATA_FILES),
        ("exposure", exposure_directory, exposure_public, exposure_public["table_files"] if exposure_public else ()),
    ):
        if metadata is not None:
            appendices[kind] = (Path(directory), metadata, names)
            public[kind + "_table_files"] = list(names)
            public[kind + "_manifest_file"] = kind + "_manifest.json"
    report_bytes = report.read_bytes()
    receipt = validate_report_receipt(report_bytes, run_directory, manifest, filenames, appendices)
    # Bind sanitized appendix metadata to the exact downloadable manifest, so a
    # report can be rerendered and exported from public derived data alone.
    public_json = (json.dumps(public, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    public_hash = hashlib.sha256(public_json).hexdigest()
    for _, metadata, _ in appendices.values():
        metadata["input_hashes"]["manifest.json"] = public_hash
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".etf-public-", dir=output.parent) as temporary:
        stage = Path(temporary) / "report"
        (stage / "data").mkdir(parents=True)
        (stage / "index.html").write_bytes(report_bytes)
        for filename in filenames:
            shutil.copyfile(run_directory / filename, stage / "data" / filename)
        if stata_public is not None:
            for filename in STATA_FILES:
                shutil.copyfile(Path(stata_directory) / filename, stage / "data" / filename)
            (stage / "data/stata_manifest.json").write_text(json.dumps(stata_public, indent=2) + "\n", encoding="utf-8")
        if exposure_public is not None:
            for filename in exposure_public["table_files"]:
                shutil.copyfile(Path(exposure_directory) / filename, stage / "data" / filename)
            (stage / "data/exposure_manifest.json").write_text(json.dumps(exposure_public, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (stage / "data/manifest.json").write_bytes(public_json)
        (stage / ".nojekyll").touch()
        staged_hashes = dict(receipt["table_hashes"])
        for appendix in receipt["appendices"].values():
            staged_hashes.update(appendix["table_hashes"])
        for filename, expected in staged_hashes.items():
            if file_hash(stage / "data" / filename) != expected:
                raise ValueError(f"Staged public table fingerprint does not match the report receipt: {filename}")
        stage.rename(output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--stata-dir", type=Path, help="Optional verified Stata research directory")
    parser.add_argument("--exposure-dir", type=Path, help="Optional verified exposure and economic environment research")
    arguments = parser.parse_args()
    print(export_public(arguments.run_dir, arguments.report, arguments.output_dir, stata_directory=arguments.stata_dir, exposure_directory=arguments.exposure_dir))


if __name__ == "__main__":
    main()
