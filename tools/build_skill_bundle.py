#!/usr/bin/env python3
"""Export this project's ETF Skill and its local runtime source."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import zipfile


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SKILL_NAME = "cross-asset-etf-research"
SKILL_FILES = (
    "SKILL.md",
    "agents/openai.yaml",
    "scripts/setup_runtime.py",
    "references/methodology.md",
    "references/price-only.md",
    "references/runtime.md",
    "references/market-data.md",
    "references/stata-workflow.md",
    "references/tail-risk.md",
)
ENGINE_MODULES = (
    "__init__.py",
    "__main__.py",
    "cli.py",
    "compare.py",
    "core.py",
    "coverage.py",
    "demo.py",
    "market_data.py",
    "stata_export.py",
    "decomposition.py",
    "exposure.py",
    "phase5.py",
    "phase6.py",
    "phase7.py",
    "phase8.py",
    "tail_risk.py",
    "stage9.py",
)
CASE_STUDY_FILES = ("case-study.md", "holdout-drawdown.png")
STATA_FILES = (
    "run.py", "research.do", "example.do", "factors.do", "factor_run.py",
    "decomposition.do", "exposure.do", "exposure_check.py", "report.do",
    "report.py", "phase8.do", "tail_risk.do",
)
TOOL_FILES = ("verify_tail_independent.py",)


def _write_manifest(skill):
    """List exported content without recording private source paths or timestamps."""
    files = {}
    for path in sorted(skill.rglob("*")):
        if path.is_file():
            content = path.read_bytes()
            files[path.relative_to(skill).as_posix()] = {
                "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content),
            }
    manifest = {
        "schema_version": 1,
        "skill": SKILL_NAME,
        "version": "1.0.0",
        "title": "Dynamic Portfolio Risk Management and Momentum Strategies across Market Regimes",
        "scope": "Python/Stata instructions and code; no private study inputs or results",
        "files": files,
    }
    (skill / "MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )

def _validate_source_path(root, source):
    for path in (source, *source.parents):
        if path == root:
            break
        if path.is_symlink():
            raise ValueError(f"Symlinks cannot be exported: {path}")
    if not source.resolve().is_relative_to(root):
        raise ValueError(f"Source path must remain inside the project: {source}")


def _copy_file(root, source, destination):
    _validate_source_path(root, source)
    if not source.is_file():
        raise FileNotFoundError(f"Source file is missing: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def build_skill_bundle(destination, *, project_root=None):
    """Create a fresh parent containing ``cross-asset-etf-research/`` and its ZIP.

    All copying and archiving finishes in temporary storage before publication.
    Existing destination files, directories, and symlinks are never overwritten.
    The caller must supply an existing parent directory for the destination.
    """
    root = Path(project_root).resolve() if project_root is not None else PROJECT_ROOT
    requested_destination = Path(destination).absolute()
    if requested_destination.exists() or requested_destination.is_symlink():
        raise FileExistsError(f"Destination already exists: {requested_destination}")
    destination = requested_destination.resolve()
    source_skill = root / ".agents" / "skills" / SKILL_NAME
    source_package = root / "src" / "etf_backtest"
    source_docs = root / "docs"
    for source in (source_skill, source_package, source_docs, root / "stata", root / "tools"):
        _validate_source_path(root, source)
        resolved_source = source.resolve()
        if destination.is_relative_to(resolved_source) or resolved_source.is_relative_to(destination):
            raise ValueError(f"Destination must not overlap a source directory: {source}")
        if not source.is_dir():
            raise FileNotFoundError(f"Source directory is missing: {source}")
    if not destination.parent.is_dir():
        raise FileNotFoundError(f"Destination parent must already exist: {destination.parent}")

    with TemporaryDirectory(prefix=".etf-skill-bundle-", dir=destination.parent) as temporary:
        staging = Path(temporary)
        skill = staging / SKILL_NAME
        for filename in SKILL_FILES:
            _copy_file(root, source_skill / filename, skill / filename)
        engine = skill / "assets" / "engine"
        for module in ENGINE_MODULES:
            _copy_file(root, source_package / module, engine / "src" / "etf_backtest" / module)
        _copy_file(root, root / "pyproject.toml", engine / "pyproject.toml")
        _copy_file(root, root / "LICENSE", engine / "LICENSE")
        _copy_file(root, root / "LICENSE", skill / "LICENSE")
        for filename in CASE_STUDY_FILES:
            _copy_file(root, source_docs / filename, skill / "references" / filename)
        for filename in STATA_FILES:
            _copy_file(root, root / "stata" / filename, skill / "assets" / "stata" / filename)
        for filename in TOOL_FILES:
            _copy_file(root, root / "tools" / filename, skill / "assets" / "tools" / filename)
        _write_manifest(skill)

        archive = staging / f"{SKILL_NAME}.zip"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as output:
            for path in sorted(skill.rglob("*")):
                if path.is_file():
                    entry = zipfile.ZipInfo(path.relative_to(staging).as_posix())
                    entry.date_time = (1980, 1, 1, 0, 0, 0)
                    entry.create_system = 3
                    entry.external_attr = 0o100644 << 16
                    entry.compress_type = zipfile.ZIP_DEFLATED
                    output.writestr(entry, path.read_bytes())

        # mkdir is exclusive, including when an empty directory appears while staging.
        destination.mkdir()
        try:
            skill.rename(destination / SKILL_NAME)
            archive.rename(destination / archive.name)
        except BaseException:
            shutil.rmtree(destination)
            raise
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "destination", type=Path,
        help="fresh destination parent to create; its own parent must already exist",
    )
    arguments = parser.parse_args(argv)
    try:
        destination = build_skill_bundle(arguments.destination)
    except (OSError, ValueError, shutil.Error) as error:
        parser.exit(1, f"Cannot build Skill bundle: {error}\n")
    print(destination / SKILL_NAME)
    print(destination / f"{SKILL_NAME}.zip")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
