#!/usr/bin/env python3
"""Run optional, licensed native Stata research on frozen R portfolio outputs.

This boundary checks data identity and references. All statistical estimates are
computed by research.do in Stata; no Stata license or raw log is exported.
"""
import argparse
import hashlib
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
LAGS = {"primary": 6, "sensitivity": [3, 12], "minimum_months": 24}


def hashes(directory, names):
    return {name: hashlib.sha256((directory / name).read_bytes()).hexdigest() for name in names}


def safe_path(path):
    # Stata expands macros in quoted text too. Reject syntax rather than interpolate it.
    if any(char in str(path) for char in ('"', '`', '$', '\n', '\r')):
        raise ValueError("Stata paths cannot contain quotes, macro characters or line breaks.")
    return path


def settings(directory):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("engine") != "native-R":
        raise ValueError("This Stata module requires the native R research outputs.")
    if manifest.get("currency") != "USD" or manifest.get("input_kind") not in ("historical", "synthetic"):
        raise ValueError("Expected USD research explicitly labelled historical or synthetic.")
    for key, lower, upper in (("initial_capital", 0, math.inf), ("fee_bp", 0, 10000)):
        value = manifest.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < lower or value > upper or (key == "initial_capital" and value == 0):
            raise ValueError(f"Invalid research setting: {key}")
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


def run_stata(input_directory, output_directory, *, stata=None):
    requested_input, requested_output = Path(input_directory).absolute(), Path(output_directory).absolute()
    if requested_output.exists() or requested_output.is_symlink():
        raise FileExistsError(f"Output already exists: {requested_output}")
    for name in INPUTS:
        path = requested_input / name
        if path.is_symlink() or requested_input.is_symlink():
            raise ValueError("Stata inputs must be regular files, not symbolic links.")
        if not path.is_file():
            raise FileNotFoundError(f"Missing R research input: {name}")
    source, output = requested_input.resolve(), requested_output.resolve()
    if source == output or source.is_relative_to(output):
        raise ValueError("Output must not contain or replace the input directory.")
    safe_path(output)
    manifest = settings(source)
    original_hashes = hashes(source, INPUTS)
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
        for name in INPUTS:
            shutil.copyfile(source / name, frozen / name)
        if hashes(frozen, INPUTS) != original_hashes:
            raise ValueError("Research inputs changed while taking the snapshot.")
        native_output = stage / "results"
        native_output.mkdir()
        launch = private_logs / "launch.do"
        launch.write_text(f'version 19.0\ndo "{native.as_posix()}" "{safe_path(frozen).as_posix()}" "{safe_path(native_output).as_posix()}" {manifest["initial_capital"]:.17g}\nexit, clear\n', encoding="utf-8")
        try:
            result = subprocess.run(batch_command(executable, launch), cwd=private_logs, capture_output=True, text=True, timeout=180)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise RuntimeError(f"Could not run licensed Stata. Private diagnostic folder: {private_logs}") from error
        completion = native_output / "completion.csv"
        if result.returncode or not completion.is_file() or pd.read_csv(completion).to_dict("list") != {"Status": ["ok"]}:
            raise RuntimeError(f"Stata did not finish the checks. Private diagnostic folder: {private_logs}")
        for name in OUTPUTS:
            if not (native_output / name).is_file():
                raise ValueError(f"Missing Stata result: {name}")
        if hashes(source, INPUTS) != original_hashes or hashes(frozen, INPUTS) != original_hashes:
            raise ValueError("Research inputs changed during the Stata run.")
        verify_references(frozen, native_output, manifest)
        runtime = pd.read_csv(native_output / "stata_runtime.csv", dtype=str)
        if list(runtime.columns) != ["StataVersion", "OS"] or len(runtime) != 1:
            raise ValueError("Unexpected Stata runtime metadata.")
        public = {key: manifest[key] for key in ("initial_capital", "currency", "fee_bp", "input_kind")}
        public.update(schema_version=1, software_version="0.4.0", engine="native-Stata", stata_version=runtime.StataVersion.iloc[0], lag_settings=LAGS,
                      paired_months=int(len(pd.read_csv(frozen / "monthly_returns.csv")) // 2),
                      input_hashes=original_hashes, output_hashes=hashes(native_output, OUTPUTS),
                      verification={"status": "passed", "audit_tolerance": 1e-8, "recovery": "matched"})
        for name in OUTPUTS:
            shutil.move(native_output / name, stage / name)
        shutil.rmtree(native_output)
        (stage / "stata_manifest.json").write_text(json.dumps(public, indent=2) + "\n", encoding="utf-8")
        # Rename is atomic within the same filesystem; never overwrite an existing result.
        if output.exists() or output.is_symlink():
            raise FileExistsError(f"Output already exists: {output}")
        stage.rename(output)
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--stata", help="Path to your licensed Stata 19+ executable")
    args = parser.parse_args(argv)
    try:
        result = run_stata(args.input_dir, args.output_dir, stata=args.stata)
    except (OSError, ValueError, RuntimeError, KeyError) as error:
        parser.exit(1, f"Stata research failed: {error}\n")
    print(f"Verified Stata research saved to {result}")


if __name__ == "__main__":
    main()
