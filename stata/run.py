#!/usr/bin/env python3
"""Run optional, licensed native Stata research on frozen portfolio tables.

This boundary checks data identity and references. All statistical estimates are
computed by native Stata do-files; no Stata license or raw log is exported.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory, mkdtemp

import numpy as np
import pandas as pd

INPUTS = ("portfolio_daily.csv", "monthly_returns.csv", "summary.csv", "recovery.csv", "manifest.json")
OUTPUTS = ("stata_audit.csv", "stata_recovery.csv", "stata_monthly_pairs.csv", "stata_inference.csv", "stata_subperiods.csv", "stata_runtime.csv")
ARCHIVE = "six-etf-em-2008-2025-v1"
CONTROL_INPUTS = ("control_targets.csv", "control_daily.csv", "decomposition_monthly.csv",
                  "decomposition_performance.csv")
CONTROL_OUTPUTS = ("stata_control_audit.csv", "stata_decomposition_monthly.csv", "stata_decomposition.csv")
LAGS = {"primary": 6, "sensitivity": [3, 12], "minimum_months": 24}


def _exposure_module():
    # The frozen-data runner can be used without installing the backtest package.
    path = Path(__file__).resolve().with_name("exposure_check.py")
    spec = importlib.util.spec_from_file_location("etf_exposure_check", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def hashes(directory, names):
    return {name: hashlib.sha256((directory / name).read_bytes()).hexdigest() for name in names}


def safe_path(path):
    # Stata expands macros in quoted text too. Reject syntax rather than interpolate it.
    if any(char in str(path) for char in ('"', '`', '$', '\n', '\r')):
        raise ValueError("Stata paths cannot contain quotes, macro characters or line breaks.")
    return path


def settings(directory):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise ValueError("Expected an input manifest object.")
    if manifest.get("currency") != "USD" or manifest.get("input_kind") not in ("historical", "synthetic"):
        raise ValueError("Expected USD research explicitly labelled historical or synthetic.")
    for key, lower, upper in (("initial_capital", 0, math.inf), ("fee_bp", 0, 10000)):
        value = manifest.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < lower or value > upper or (key == "initial_capital" and value == 0):
            raise ValueError(f"Invalid research setting: {key}")
    if "decomposition" in manifest:
        if (manifest["decomposition"] != "cash-matched-v1" or manifest.get("schema") != "etf-stata-v1"
                or manifest.get("protocol") not in ("price-only-em-v1", ARCHIVE)):
            raise ValueError("Unknown decomposition or portfolio input schema.")
        check_files(directory, CONTROL_INPUTS)
    if "exposure" in manifest and "decomposition" not in manifest:
        raise ValueError("Market exposure needs a verified C portfolio.")
    if manifest.get("schema") == "etf-stata-v1":
        tables = INPUTS[:-1] + (CONTROL_INPUTS if "decomposition" in manifest else ())
        if "exposure" in manifest:
            checker = _exposure_module()
            check_files(directory, checker.INPUTS)
            tables += checker.INPUTS
        if manifest.get("table_hashes") != hashes(directory, tables):
            raise ValueError("Stata input table changed or came from a different export.")
        if "decomposition" in manifest:
            _control_inputs(directory, manifest)
        if "exposure" in manifest:
            checker.validate_inputs(directory, manifest)
        summary = pd.read_csv(directory / "summary.csv", float_precision="round_trip")
        if len(summary) != 2 or not summary["FeeBP"].eq(manifest["fee_bp"]).all():
            raise ValueError("Export fee does not match the summary.")
        # At inception E invests the whole post-fee capital in ETFs.
        # Independently check the fee against NAV even if both labels were edited.
        daily = pd.read_csv(directory / "portfolio_daily.csv", float_precision="round_trip")
        equal = daily.loc[daily["Strategy"].eq("E")]
        if len(equal) != manifest["daily_rows"] or equal.empty:
            raise ValueError("Unexpected E path length in Stata inputs.")
        first = equal.iloc[0]
        if (first.Date != manifest["first_close"] or equal.Date.iloc[-1] != manifest["last_close"]
                or not math.isclose(first.Cost, first.NAV * manifest["fee_bp"] / 10000, abs_tol=1e-8)
                or not math.isclose(first.Cost + first.NAV, manifest["initial_capital"], abs_tol=1e-8)):
            raise ValueError("Export dates, initial capital or entry fee do not match the E path.")
    return manifest


def verify_references(inputs, outputs, manifest):
    audit = pd.read_csv(outputs / "stata_audit.csv").set_index("Strategy")
    reference = pd.read_csv(inputs / "summary.csv").set_index("Strategy")
    daily = pd.read_csv(inputs / "portfolio_daily.csv")
    for frame in (audit, reference):
        if frame.index.has_duplicates or set(frame.index) != {"E", "M"}:
            raise ValueError("Audit and reference must each contain E and M exactly once.")
    for strategy in ("E", "M"):
        observed = daily.loc[daily.Strategy.eq(strategy)]
        if not len(observed) or audit.at[strategy, "N"] != len(observed):
            raise ValueError(f"Stata observation count mismatch for {strategy}.")
        for name in ("InitialCapital", "TotalReturn", "CAGR", "Volatility", "MaxDrawdown", "FinalValue"):
            actual, expected = float(audit.at[strategy, name]), float(reference.at[strategy, name])
            tolerance = 1e-7 if name in ("InitialCapital", "FinalValue") else 1e-10
            if not math.isfinite(actual) or not math.isclose(actual, expected, abs_tol=tolerance, rel_tol=1e-10):
                raise ValueError(f"Stata reference mismatch: {strategy} {name}.")
        if not math.isclose(float(audit.at[strategy, "InitialCapital"]), manifest["initial_capital"], abs_tol=1e-8):
            raise ValueError("Manifest and audit initial capital differ.")
        if not math.isclose(float(reference.at[strategy, "FeeBP"]), manifest["fee_bp"], abs_tol=1e-10):
            raise ValueError("Manifest and summary fee differ.")
        if not math.isclose(float(audit.at[strategy, "TotalCost"]), observed.Cost.sum(), abs_tol=1e-7, rel_tol=1e-10):
            raise ValueError(f"Stata cost mismatch: {strategy}.")
    recovery = pd.read_csv(outputs / "stata_recovery.csv", keep_default_na=False).set_index("Strategy").sort_index()
    expected = pd.read_csv(inputs / "recovery.csv", keep_default_na=False).set_index("Strategy").sort_index()
    if recovery.index.has_duplicates or list(recovery.index) != ["E", "M"]:
        raise ValueError("Recovery must contain E and M exactly once.")
    for name in ("Peak", "Trough", "Recovery", "RecoveryStatus"):
        if list(recovery[name]) != list(expected[name]):
            raise ValueError(f"Stata recovery mismatch: {name}.")
    for name in ("MaxDrawdown", "TroughToRecoveryDays", "PeakToRecoveryDays", "OngoingDays"):
        a = pd.to_numeric(recovery[name].replace("", np.nan))
        b = pd.to_numeric(expected[name].replace("", np.nan))
        if not np.allclose(a, b, atol=1e-10, rtol=1e-10, equal_nan=True):
            raise ValueError(f"Stata recovery mismatch: {name}.")
    normalize_bool = lambda series: series.astype(str).str.lower().map({"true": True, "1": True, "false": False, "0": False})
    a, b = normalize_bool(recovery.PeakIsInitialCapital), normalize_bool(expected.PeakIsInitialCapital)
    if a.isna().any() or b.isna().any() or not a.equals(b):
        raise ValueError("Stata recovery mismatch: initial capital peak.")


def verify_monthly_pairs(inputs, outputs):
    monthly = pd.read_csv(inputs / "monthly_returns.csv")
    expected = monthly.pivot(index="Period", columns="Strategy", values="Return")
    actual = pd.read_csv(outputs / "stata_monthly_pairs.csv").set_index("Period")
    if not actual.index.equals(expected.index):
        raise ValueError("Native monthly dates do not match the export.")
    for name, values in (("EReturn", expected["E"]), ("MReturn", expected["M"]),
                         ("Difference", expected["M"] - expected["E"])):
        if not np.allclose(actual[name], values, atol=1e-12, rtol=1e-10):
            raise ValueError(f"Stata monthly mismatch: {name}.")


def find_stata(explicit=None):
    if explicit:
        return str(explicit)
    executable = os.environ.get("ETF_STATA") or next((shutil.which(name) for name in ("stata-mp", "stata-se", "stata") if shutil.which(name)), None)
    if executable:
        return executable
    for app in ("StataNow", "Stata"):
        for edition in ("MP", "SE", ""):
            candidate = Path(f"/Applications/{app}/Stata{edition}.app/Contents/MacOS/stata{'-' + edition.lower() if edition else ''}")
            if candidate.is_file():
                return str(candidate)
    raise FileNotFoundError("A licensed Stata 19+ runtime is required for this optional step. Use --stata PATH or ETF_STATA.")


def batch_command(executable, launch, *, platform=None):
    """Windows /e exits automatically; Unix/macOS console editions use -b."""
    return [executable, "/e" if (platform or os.name) == "nt" else "-b", "do", str(launch)]


def _control_inputs(directory, meta):
    assets = meta["tickers"]
    targets = pd.read_csv(directory/"control_targets.csv", dtype={"Ticker":str}, keep_default_na=False)
    months = pd.read_csv(directory/"decomposition_monthly.csv")
    if not isinstance(assets,list) or not assets or months.empty or len(set(assets)) != len(assets):
        raise ValueError("Cash control requires distinct assets and observed months.")
    if (targets.Ticker.tolist() != assets * len(months)
            or targets.ExecutionDate.tolist() != months.ExecutionDate.repeat(len(assets)).tolist()):
        raise ValueError("Control assets or dates do not match the execution calendar.")
    if not np.allclose(targets.CCash, targets.MCash, rtol=0, atol=1e-12):
        raise ValueError("M and C cash targets differ.")
    if not np.allclose(targets.CWeight, (1-targets.MCash)/len(assets), rtol=0, atol=1e-12):
        raise ValueError("C does not distribute invested capital equally.")
    entry = pd.read_csv(directory/"control_daily.csv", nrows=1).iloc[0]
    cost = entry.NAV * (1-months.CCash.iloc[0]) * meta["fee_bp"] / 10000
    if not math.isclose(entry.Cost, cost, abs_tol=1e-8):
        raise ValueError("C entry cost does not match the cash target and fee.")


def _verify_decomposition(inputs, outputs, meta):
    """Cross-check Stata's three pairs, period membership and Bartlett standard errors."""
    source = pd.read_csv(inputs/"decomposition_monthly.csv")
    observed = pd.read_csv(outputs/"stata_decomposition_monthly.csv")
    for key in ("Period", "ExecutionDate", "EndDate"):
        if not observed[key].equals(source[key]):
            raise ValueError(f"Control date mismatch: {key}")
    for name in ("E","M","C","MCash","CCash"):
        if not np.allclose(observed[name], source[name], rtol=1e-10, atol=1e-12):
            raise ValueError(f"Control monthly data mismatch: {name}")
    values = {}
    for pair in ("ME", "CE", "MC"):
        a, b = (100*source[s].to_numpy() for s in pair)
        values[pair, "Net"] = a-b
        values[pair, "LossSaved"] = np.maximum(-b,0)-np.maximum(-a,0)
        values[pair, "GainForgone"] = np.maximum(b,0)-np.maximum(a,0)
    for (pair, term), expected in values.items():
        if not np.allclose(observed[term+pair], expected, rtol=1e-10, atol=1e-10):
            raise ValueError(f"Monthly decomposition mismatch: {term} {pair}")
    groups = {"full_sample": np.ones(len(source), dtype=bool)}
    if meta["protocol"] == ARCHIVE:
        for label, start, end in (("development","2008-01","2015-12"),
                                  ("validation","2016-01","2020-12"), ("holdout","2021-01","2025-12")):
            groups[label] = source.Period.between(start,end).to_numpy()
    metrics = pd.read_csv(inputs/"decomposition_performance.csv")
    audit = pd.read_csv(outputs/"stata_control_audit.csv").set_index("PeriodGroup")
    if (not audit.index.is_unique or set(audit.index) != set(groups) or len(metrics) != 3*len(groups)
            or not np.allclose(metrics.FeeBP, meta["fee_bp"], atol=1e-12, rtol=1e-12)
            or set(zip(metrics.PeriodGroup,metrics.Strategy)) != {(g,s) for g in groups for s in "EMC"}):
        raise ValueError("Invalid performance groups or fee.")
    control = metrics[metrics.Strategy.eq("C")].set_index("PeriodGroup").loc[audit.index]
    for name in ("TotalReturn","CAGR","Volatility","MaxDrawdown","TotalCost"):
        if not np.allclose(control[name], audit[name], rtol=1e-10, atol=1e-10):
            raise ValueError(f"C performance mismatch: {name}")
    rows = pd.read_csv(outputs/"stata_decomposition.csv")
    keys = ["PeriodGroup","Pair","Measure","Lag"]
    required = {(g,p,m,lag) for g in groups for p,m in values for lag in (3,6,12)}
    if set(rows[keys].itertuples(index=False, name=None)) != required or len(rows)!=len(required):
        raise ValueError("Incomplete or duplicate decomposition results.")
    for row in rows.itertuples():
        mask = groups[row.PeriodGroup]
        series = values[row.Pair, row.Measure][mask]
        months = source.Period[mask]
        n = len(series)
        mean = series.mean()
        if (row.N!=n or row.StartMonth!=months.iloc[0] or row.EndMonth!=months.iloc[-1]
                or row.Primary != int(row.Lag==6)
                or not math.isclose(row.FeeBP, meta["fee_bp"], abs_tol=1e-12)
                or not math.isclose(mean,row.MeanPP,abs_tol=1e-10)):
            raise ValueError("Stata sample or mean does not reconcile.")
        if n < 24 or np.ptp(series) <= 1e-10:
            status = "insufficient_history" if n<24 else "constant_difference"
            if row.Status != status or not pd.isna(row.PValue):
                raise ValueError("Unexpected inference on short or constant samples.")
            continue
        z = series - mean
        variance = z@z + 2*sum((1-j/(row.Lag+1))*(z[:-j]@z[j:]) for j in range(1,row.Lag+1))
        se = math.sqrt(max(0,variance)/(n*(n-1)))
        if (row.Status != "ok" or not math.isclose(se,row.SEPP,abs_tol=1e-10,rel_tol=1e-9)
                or not (row.LowerPP <= row.MeanPP <= row.UpperPP and 0<=row.PValue<=1)):
            raise ValueError("Stata paired inference does not reconcile.")


def check_files(requested_input, names=INPUTS):
    for name in names:
        path = requested_input / name
        if path.is_symlink() or requested_input.is_symlink():
            raise ValueError("Stata inputs must be regular files, not symbolic links.")
        if not path.is_file():
            raise FileNotFoundError(f"Missing portfolio research input: {name}")


def run_stata(input_directory, output_directory, *, stata=None):
    requested_input, requested_output = Path(input_directory).absolute(), Path(output_directory).absolute()
    if requested_output.exists() or requested_output.is_symlink():
        raise FileExistsError(f"Output already exists: {requested_output}")
    check_files(requested_input)
    source, output = requested_input.resolve(), requested_output.resolve()
    if source == output or source.is_relative_to(output):
        raise ValueError("Output must not contain or replace the input directory.")
    safe_path(output)
    manifest = settings(source)
    decompose = "decomposition" in manifest
    inputs = INPUTS + (CONTROL_INPUTS if decompose else ())
    outputs = OUTPUTS + (CONTROL_OUTPUTS if decompose else ())
    exposure = "exposure" in manifest
    if exposure:
        checker = _exposure_module()
        inputs += checker.INPUTS
        outputs += checker.OUTPUTS
    original_hashes = hashes(source, inputs)
    executable = find_stata(stata)
    native = safe_path(Path(__file__).resolve().with_name("research.do"))
    if not native.is_file():
        raise FileNotFoundError("Missing native Stata research.do.")
    output.parent.mkdir(parents=True, exist_ok=True)
    # Raw batch headers can contain license information. Keep them outside all outputs.
    private_logs = Path(mkdtemp(prefix="etf-stata-private-"))
    with TemporaryDirectory(prefix=".etf-stata-", dir=output.parent) as temporary:
        stage = Path(temporary)
        frozen = stage / "_inputs"
        frozen.mkdir()
        for name in inputs:
            shutil.copyfile(source / name, frozen / name)
        if hashes(frozen, inputs) != original_hashes or settings(frozen) != manifest:
            raise ValueError("Research inputs changed while taking the snapshot.")
        native_output = stage / "results"
        native_output.mkdir()
        launch = private_logs / "launch.do"
        common = f'"{safe_path(frozen).as_posix()}" "{safe_path(native_output).as_posix()}" {manifest["initial_capital"]:.17g}'
        commands = ["version 19.0", f'do "{native.as_posix()}" {common}']
        if decompose:
            dofile = safe_path(native.with_name("decomposition.do"))
            if not dofile.is_file():
                raise FileNotFoundError("Missing native Stata decomposition.do.")
            params = f'{manifest["fee_bp"]:.17g} {len(manifest["tickers"])} {int(manifest["protocol"]==ARCHIVE)}'
            commands.append(f'do "{dofile.as_posix()}" {common} {params}')
        if exposure:
            dofile = safe_path(native.with_name("exposure.do"))
            if not dofile.is_file():
                raise FileNotFoundError("Missing native Stata exposure.do.")
            mode = int(manifest["protocol"] == ARCHIVE)
            missing = int(bool(manifest["exposure"]["missing"]))
            params = f'{manifest["fee_bp"]:.17g} {mode} {missing}'
            commands.append(f'do "{dofile.as_posix()}" "{frozen.as_posix()}" "{native_output.as_posix()}" {params}')
        launch.write_text("\n".join([*commands,"exit, clear",""]),encoding="utf-8")
        try:
            result = subprocess.run(batch_command(executable, launch), cwd=private_logs, capture_output=True, text=True, timeout=180)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise RuntimeError(f"Could not run licensed Stata. Private diagnostic folder: {private_logs}") from error
        completion = native_output / "completion.csv"
        if result.returncode or not completion.is_file() or pd.read_csv(completion).to_dict("list") != {"Status": ["ok"]}:
            raise RuntimeError(f"Stata did not finish the checks. Private diagnostic folder: {private_logs}")
        if decompose:
            marker = native_output / "decomposition_complete.csv"
            if not marker.is_file() or pd.read_csv(marker).to_dict("list") != {"Status":["ok"]}:
                raise RuntimeError(f"Stata did not complete the control checks. Private diagnostic folder: {private_logs}")
            _verify_decomposition(frozen, native_output, manifest)
        if exposure:
            marker = native_output / "exposure_complete.csv"
            if not marker.is_file() or pd.read_csv(marker).to_dict("list") != {"Status": ["ok"]}:
                raise RuntimeError(f"Incomplete Stata exposure estimates. Private diagnostics: {private_logs}")
            exposure_summary = checker.verify(frozen, native_output, manifest, manifest["protocol"] == ARCHIVE)
        for name in outputs:
            if not (native_output / name).is_file():
                raise ValueError(f"Missing Stata result: {name}")
        if hashes(source, inputs) != original_hashes or hashes(frozen, inputs) != original_hashes:
            raise ValueError("Research inputs changed during the Stata run.")
        verify_references(frozen, native_output, manifest)
        if manifest.get("schema") == "etf-stata-v1":
            verify_monthly_pairs(frozen, native_output)
        runtime = pd.read_csv(native_output / "stata_runtime.csv", dtype=str)
        if list(runtime.columns) != ["StataVersion", "OS"] or len(runtime) != 1:
            raise ValueError("Unexpected Stata runtime metadata.")
        public = {key: manifest[key] for key in ("initial_capital", "currency", "fee_bp", "input_kind")}
        public.update(schema_version=1, software_version="0.8.0", engine="native-Stata", stata_version=runtime.StataVersion.iloc[0], lag_settings=LAGS,
                      paired_months=int(len(pd.read_csv(frozen / "monthly_returns.csv")) // 2),
                      input_hashes=original_hashes, output_hashes=hashes(native_output, outputs),
                      verification={"status": "passed", "audit_tolerance": 1e-8, "recovery": "matched"})
        if decompose:
            public["decomposition"] = manifest["decomposition"]
            public["verification"]["control"] = "matched"
        if exposure:
            public["exposure"] = {**manifest["exposure"], **exposure_summary}
            public["verification"]["exposure"] = "checked"
        for name in outputs:
            shutil.move(native_output / name, stage / name)
        shutil.rmtree(native_output)
        (stage / "stata_manifest.json").write_text(json.dumps(public, indent=2) + "\n", encoding="utf-8")
        # Rename is atomic within the same filesystem; never overwrite an existing result.
        if output.exists() or output.is_symlink():
            raise FileExistsError(f"Output already exists: {output}")
        stage.rename(output)
    return output


def _check_export(root):
    """Validate every scenario before starting any licensed process."""
    parent = root / "run_manifest.json"
    folder = root / "stata_inputs"
    if root.is_symlink() or parent.is_symlink() or folder.is_symlink():
        raise ValueError("The run directory and Stata inputs cannot be symbolic links.")
    raw = parent.read_bytes()
    run = json.loads(raw)
    entries = run.get("stata_inputs") if isinstance(run, dict) else None
    if not isinstance(entries, dict) or not entries:
        raise ValueError("No Stata export found. Rerun the Python comparison with --export-stata.")
    rates = run["costs_bp"]
    if not isinstance(rates, list) or not all(
        type(bp) in (int, float) and 0 <= bp < 10000 for bp in rates
    ):
        raise ValueError("Invalid fee list in run_manifest.json.")
    expected = {f"fee_{int(bp) if float(bp).is_integer() else bp}bp": bp for bp in rates}
    if (set(entries) != set(expected) or len(expected) != len(rates)
            or set(rates) != {0, 5, 10, 20, run.get("requested_cost_bp", 10)}):
        raise ValueError("Stata export folders do not match the run fee list.")
    source_hashes = {k: ref["sha256"] for k, ref in run["inputs"].items()}
    if "price_provenance" in run:
        source_hashes["provenance"] = run["price_provenance"]["file"]["sha256"]
    for name, bp in expected.items():
        source = folder / name
        check_files(source)
        meta = settings(source)
        entry = entries[name]
        if (not isinstance(entry, dict) or meta.get("schema") != "etf-stata-v1"
                or entry.get("fee_bp") != bp or meta["fee_bp"] != bp
                or entry.get("manifest_sha256") != hashes(source, ["manifest.json"])["manifest.json"]
                or meta.get("decomposition") != run.get("decomposition")
                or meta.get("exposure") != run.get("exposure")
                or meta.get("source_hashes") != source_hashes
                or any(meta[k] != run[k] for k in ("protocol", "input_kind", "initial_capital",
                                                    "first_close", "last_close", "daily_rows", "tickers"))):
            raise ValueError(f"Stata inputs for {name} do not match run_manifest.json.")
    return hashlib.sha256(raw).hexdigest(), entries


def run_all(run_directory, output_directory, *, stata=None):
    """Publish the verified batch only after all fee scenarios have passed."""
    root = Path(run_directory).absolute()
    output = Path(output_directory).absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Output already exists: {output}")
    if output.resolve().is_relative_to((root / "stata_inputs").resolve()):
        raise ValueError("Choose an output directory outside stata_inputs.")
    digest, entries = _check_export(root)
    output.parent.mkdir(parents=True, exist_ok=True)
    summary = {"run_manifest_sha256": digest, "scenarios": {}}
    with TemporaryDirectory(prefix=".etf-stata-all-", dir=output.parent) as work:
        stage = Path(work)
        for name, entry in entries.items():
            result = run_stata(root / "stata_inputs" / name, stage / name, stata=stata)
            report = result / "stata_manifest.json"
            audit = json.loads(report.read_text(encoding="utf-8"))
            if (audit["input_hashes"]["manifest.json"] != entry["manifest_sha256"]
                    or audit["verification"]["status"] != "passed" or audit["fee_bp"] != entry["fee_bp"]):
                raise ValueError(f"Stata input changed during verification of {name}.")
            summary["scenarios"][name] = {
                "fee_bp": audit["fee_bp"], "paired_months": audit["paired_months"],
                "stata_manifest_sha256": hashlib.sha256(report.read_bytes()).hexdigest(),
            }
            if "exposure" in audit:
                summary["scenarios"][name]["model_status_counts"] = audit["exposure"]["model_status_counts"]
                summary["scenarios"][name]["sample_months"] = audit["exposure"]["sample_months"]
        if _check_export(root)[0] != digest:
            raise ValueError("The source run changed during verification.")
        if audit.get("decomposition"):
            summary["decomposition"] = audit["decomposition"]
        if "exposure" in audit:
            summary["exposure"] = audit["exposure"]["schema"]
        summary["status"] = "passed"
        (stage / "stata_batch.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        if output.exists() or output.is_symlink():
            raise FileExistsError(f"Output already exists: {output}")
        stage.rename(output)
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input-dir", type=Path, help="One compatible E/M input folder.")
    source.add_argument("--run-dir", type=Path, help="Verify all fees from a Python --export-stata run.")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--stata", help="Path to your licensed Stata 19+ executable")
    args = parser.parse_args(argv)
    try:
        if args.run_dir is not None:
            result = run_all(args.run_dir, args.output_dir, stata=args.stata)
        else:
            result = run_stata(args.input_dir, args.output_dir, stata=args.stata)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, AttributeError) as error:
        parser.exit(1, f"Stata research failed: {error}\n")
    print(f"Verified Stata research saved to {result}")
    if args.run_dir:
        report = json.loads((result / "stata_batch.json").read_text(encoding="utf-8"))
        entries = report["scenarios"].items()
    else:
        report = json.loads((result / "stata_manifest.json").read_text(encoding="utf-8"))
        entries = [(result.name, report.get("exposure", {}))]
    for name, entry in entries:
        if "model_status_counts" in entry:
            print(f"{name} regression statuses: {entry['model_status_counts']}")


if __name__ == "__main__":
    main()
