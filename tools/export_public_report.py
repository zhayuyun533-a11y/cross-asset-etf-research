"""Export an HTML report and approved derived CSVs for GitHub Pages."""

import argparse
import hashlib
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


def public_exposure_metadata(directory, run_directory, manifest):
    metadata = json.loads((directory / "exposure_manifest.json").read_text(encoding="utf-8"))
    for name in STATA_INPUTS:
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
    public["reconciliation"] = {"status": "passed", "daily_money_tolerance": 1e-7, "monthly_rate_tolerance": 1e-10}
    macro = metadata["macro"]
    macro_fields = ("status", "provider", "requested_start", "requested_end", "warmup_start", "retrieved_at", "frequency",
                    "series", "actual_download_urls", "normalized_hashes", "raw_hashes", "retrospective_only", "revised_history",
                    "point_in_time", "release_lag_modelled", "thresholds", "recession_convention", "cash_interest_remains_zero",
                    "analysis_start", "analysis_end", "observations", "allow_known_cpi_gap", "missing_policy", "missing_observations", "coverage")
    public["macro"] = {key: macro[key] for key in macro_fields if key in macro}
    return public


def public_stata_metadata(directory, run_directory, manifest):
    metadata = json.loads((directory / "stata_manifest.json").read_text(encoding="utf-8"))
    for name in STATA_INPUTS:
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
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".etf-public-", dir=output.parent) as temporary:
        stage = Path(temporary) / "report"
        (stage / "data").mkdir(parents=True)
        shutil.copyfile(report, stage / "index.html")
        for filename in filenames:
            shutil.copyfile(run_directory / filename, stage / "data" / filename)
        if stata_public is not None:
            for filename in STATA_FILES:
                shutil.copyfile(Path(stata_directory) / filename, stage / "data" / filename)
            (stage / "data/stata_manifest.json").write_text(json.dumps(stata_public, indent=2) + "\n", encoding="utf-8")
            public["stata_table_files"] = list(STATA_FILES)
            public["stata_manifest_file"] = "stata_manifest.json"
        if exposure_public is not None:
            for filename in exposure_public["table_files"]:
                shutil.copyfile(Path(exposure_directory) / filename, stage / "data" / filename)
            (stage / "data/exposure_manifest.json").write_text(json.dumps(exposure_public, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            public["exposure_table_files"] = exposure_public["table_files"]
            public["exposure_manifest_file"] = "exposure_manifest.json"
        (stage / "data/manifest.json").write_text(json.dumps(public, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (stage / ".nojekyll").touch()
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
