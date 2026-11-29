"""Export an HTML report and approved derived CSVs for GitHub Pages."""

import argparse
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


def export_public(run_directory, report, output):
    if output.exists():
        raise FileExistsError(f"Public output already exists: {output}")
    manifest = json.loads((run_directory / "manifest.json").read_text())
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
        (stage / "data/manifest.json").write_text(json.dumps(public, ensure_ascii=False, indent=2) + "\n")
        (stage / ".nojekyll").touch()
        stage.rename(output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    arguments = parser.parse_args()
    print(export_public(arguments.run_dir, arguments.report, arguments.output_dir))


if __name__ == "__main__":
    main()
