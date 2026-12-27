"""Build the native Stata inputs from the same unrounded E/M paths as the report."""
from hashlib import sha256
import json

import numpy as np
import pandas as pd

from .core import FULL_SAMPLE, recovery_events, summarize_window


def _portfolio_tables(paths, capital, fee):
    if set(paths) != {"E", "M"} or not paths["E"].index.equals(paths["M"].index):
        raise ValueError("Stata export requires E and M on the same dates")
    daily, monthly, summary = [], [], []
    for strategy, path in paths.items():
        stats = summarize_window(path, FULL_SAMPLE, capital)
        if not np.isfinite(path["Cost"]).all() or (path["Cost"] < 0).any():
            raise ValueError("Stata export requires finite nonnegative trading costs")
        daily.append(pd.DataFrame({
            "Strategy": strategy, "Date": path.index, "NAV": path["Close Value"].to_numpy(),
            "DailyReturn": path["Daily Return"].to_numpy(), "Cost": path["Cost"].to_numpy(),
        }))
        months = path.index.to_period("M")
        first = ~months.duplicated()
        last = ~months.duplicated(keep="last")
        if not months[first].equals(pd.period_range(months[0], months[-1], freq="M")):
            raise ValueError("Stata export requires consecutive calendar months")
        # The initial fee belongs to month one. Later months use the prior closing NAV,
        # including at the archive's development/validation/holdout boundaries.
        end = path["Close Value"].to_numpy()[last]
        start = np.r_[capital, end[:-1]]
        monthly.append(pd.DataFrame({
            "Strategy": strategy, "Period": months[first].astype(str),
            "StartDate": path.index[first], "EndDate": path.index[last],
            "StartValue": start, "EndValue": end, "Return": end / start - 1,
        }))
        summary.append({
            "Strategy": strategy, "InitialCapital": capital, "TotalReturn": stats["Total Return"],
            "CAGR": stats["CAGR"], "Volatility": stats["Annualized Volatility"],
            "MaxDrawdown": stats["Max Drawdown"], "FinalValue": end[-1], "FeeBP": fee,
        })

    events = recovery_events(paths, FULL_SAMPLE).rename(columns={
        "Max Drawdown": "MaxDrawdown", "Recovery Status": "RecoveryStatus",
        "Trough to Recovery (days)": "TroughToRecoveryDays",
        "Peak to Recovery (days)": "PeakToRecoveryDays",
        "Peak Is Initial Capital": "PeakIsInitialCapital",
    })
    events["OngoingDays"] = [
        (paths[row.Strategy].index[-1] - pd.Timestamp(row.Peak)).days
        if row.RecoveryStatus == "unrecovered" else 0
        for row in events.itertuples()
    ]
    return {
        "portfolio_daily.csv": pd.concat(daily, ignore_index=True),
        "monthly_returns.csv": pd.concat(monthly, ignore_index=True),
        "summary.csv": pd.DataFrame(summary),
        "recovery.csv": events,
    }


def add_exports(tables, manifest, paths_by_fee):
    """Attach scenarios without rerunning the engine or changing primary reports."""
    entries = {}
    for fee, paths in sorted(paths_by_fee.items()):
        # Preserve fractional fees without rounding two scenarios to the same name.
        label = str(int(fee)) if float(fee).is_integer() else str(fee)
        folder = f"fee_{label}bp"
        entries[folder] = {"fee_bp": fee}
        for name, frame in _portfolio_tables(paths, manifest["initial_capital"], fee).items():
            tables[f"stata_inputs/{folder}/{name}"] = frame
    manifest["stata_inputs"] = entries


def write_manifests(staged, manifest):
    """Bind each fee's four CSVs to the original inputs and the parent run."""
    sources = {key: ref["sha256"] for key, ref in manifest["inputs"].items()}
    if "price_provenance" in manifest:
        sources["provenance"] = manifest["price_provenance"]["file"]["sha256"]
    common = {key: manifest[key] for key in (
        "protocol", "software_version", "input_kind", "initial_capital", "first_close",
        "last_close", "daily_rows", "tickers", "cash_interest",
    )}
    for folder, entry in manifest["stata_inputs"].items():
        directory = staged / "stata_inputs" / folder
        meta = {
            **common, "schema": "etf-stata-v1", "currency": "USD", "fee_bp": entry["fee_bp"],
            "source_hashes": sources, "table_hashes": {
                p.name: sha256(p.read_bytes()).hexdigest() for p in sorted(directory.glob("*.csv"))
            },
        }
        if "decomposition" in manifest:
            meta["decomposition"] = manifest["decomposition"]
        if "exposure" in manifest:
            meta["exposure"] = manifest["exposure"]
        if "trading_calendar" in manifest:
            meta["trading_calendar"] = manifest["trading_calendar"]
        target = directory / "manifest.json"
        target.write_text(json.dumps(meta, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        entry["manifest_sha256"] = sha256(target.read_bytes()).hexdigest()
