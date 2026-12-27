#!/usr/bin/env python3
"""Independently verify 64 historical tail statistics from a private Phase 7 ZIP.

Only Python's standard library is used. No trading engine, pandas or NumPy is
imported. Output uses decimal return fractions and does not expose personal paths.
"""

import argparse
import csv
import gzip
import hashlib
import io
import math
from pathlib import Path, PurePosixPath
import sys
import zipfile


PREFIX = "ETF-Stata-Phase7/"
PERIODS = (
    ("Full", "2008-01-01", "2025-12-31"),
    ("2008-2015", "2008-01-01", "2015-12-31"),
    ("2016-2020", "2016-01-01", "2020-12-31"),
    ("2021-2025", "2021-01-01", "2025-12-31"),
)
FIELDS = ("Strategy", "Period", "Confidence", "N", "TailMass", "VaR", "ES")


def calculate(archive_path):
    """Read verified canonical NAV and return 32 rows containing 64 metrics."""
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or any(
            not name.startswith(PREFIX) or PurePosixPath(name).is_absolute()
            or ".." in PurePosixPath(name).parts for name in names
        ):
            raise ValueError("Archive contains unsafe or duplicate member names")
        checklist = archive.read(PREFIX + "checks/files.sha256").decode("utf-8")
        listed = set()
        for line in checklist.splitlines():
            digest, relative = line.split(maxsplit=1)
            relative = relative.lstrip("*")
            if relative in listed or PurePosixPath(relative).is_absolute() or ".." in PurePosixPath(relative).parts:
                raise ValueError("Invalid or repeated archive manifest path")
            listed.add(relative)
            if hashlib.sha256(archive.read(PREFIX + relative)).hexdigest() != digest:
                raise ValueError("Archive content does not match its manifest")
        actual = {name[len(PREFIX):] for name in names if name.startswith(PREFIX) and not name.endswith("/")}
        if actual != listed | {"checks/files.sha256"}:
            raise ValueError("Archive manifest does not cover all content")
        contents = gzip.decompress(archive.read(PREFIX + "results/daily600.csv.gz"))
    rows = list(csv.DictReader(io.StringIO(contents.decode("utf-8"))))
    result = []
    dates_reference = None
    for strategy in ("E", "F", "C", "M"):
        selected = [row for row in rows if row["Capital"] == "600"
                    and row["Cost"] == "Base" and row["Method"] == "Whole"
                    and row["Strategy"] == strategy]
        selected.sort(key=lambda row: row["Date"])
        dates = [row["Date"] for row in selected]
        if len(dates) != len(set(dates)) or len(dates) != 4529:
            raise ValueError("Expected 4,529 unique closing dates per primary account")
        if dates[0] != "2008-01-02" or dates[-1] != "2025-12-31":
            raise ValueError("Canonical sample endpoints do not match")
        if dates_reference is not None and dates_reference != dates:
            raise ValueError("Portfolio dates are not aligned")
        dates_reference = dates
        nav = [float(row["NAV"]) for row in selected]
        if any(not math.isfinite(value) or value <= 0 for value in nav):
            raise ValueError("NAV must be finite and positive")
        losses = [(date, 1.0 - value / previous)
                  for date, previous, value in zip(dates[1:], nav, nav[1:])]
        for period, first, last in PERIODS:
            values = sorted(loss for date, loss in losses if first <= date <= last)
            n = len(values)
            for percent in (95, 99):
                # Integer arithmetic makes the empirical rank and boundary exact.
                rank = (percent * n + 99) // 100
                hundredths = (100 - percent) * n
                whole, part = divmod(hundredths, 100)
                descending = values[::-1]
                numerator = math.fsum(descending[:whole]) * 100
                if part:
                    numerator += part * descending[whole]
                result.append({
                    "Strategy": strategy, "Period": period,
                    "Confidence": percent / 100, "N": n,
                    "TailMass": hundredths / 100,
                    "VaR": values[rank - 1], "ES": numerator / hundredths,
                })
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase7_archive", type=Path)
    parser.add_argument("--output", type=Path, help="new CSV file; defaults to stdout")
    arguments = parser.parse_args(argv)
    try:
        rows = calculate(arguments.phase7_archive)
        if arguments.output is None:
            writer = csv.DictWriter(sys.stdout, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        else:
            with arguments.output.open("x", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=FIELDS)
                writer.writeheader()
                writer.writerows(rows)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Independent check failed: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
