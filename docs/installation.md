# Installation and reproducible examples

**Dynamic Portfolio Risk Management and Momentum Strategies across Market Regimes**

不同市场环境下的动态投资组合风险管理与动量策略研究

Version 1.0.0 provides the Python research workflow and an installable Codex Skill. Native Stata replication uses the user's licensed Stata 19+ installation; it is optional for generating and reading Python results. The [dated local acceptance record](acceptance-v1.0.0.md) preserves the checks performed before publication and does not describe the repository's current publication status.

## Source checkout

Use Python 3.11 or newer and a fresh virtual environment in the repository root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[test]'
.venv/bin/python -m etf_backtest.stage9 --synthetic --output-dir runs/tail-demo
```

On Windows replace `.venv/bin/python` with `.venv/Scripts/python.exe`. The first installation needs a package index or a prepared wheel directory compatible with the interpreter and platform. The pinned dependencies are in `pyproject.toml`. After installation the examples run offline. Each output directory must be new.

The synthetic four-portfolio example verifies the data-to-risk workflow. Its numbers are fictional and are not research findings. The earlier adjusted-price E/M example remains available:

```bash
.venv/bin/python -m etf_backtest.demo runs/price-demo --export-stata
.venv/bin/python -m pytest -q
```

## Portable Codex Skill

Build the code-and-instructions bundle from the reviewed source:

```bash
python3 tools/build_skill_bundle.py dist/skill-v1
```

The destination's parent (`dist/` here) must already exist, and the destination itself must be new. The builder produces a complete `cross-asset-etf-research/` directory plus a ZIP of the same name. Its explicit allowlist includes the Python engine, current Stata scripts and research references. `MANIFEST.json` records every included file's SHA-256 and size. Fixed ZIP metadata and file ordering make repeated builds of identical content byte-for-byte reproducible.

Extract the complete directory into the receiving project's `.agents/skills/`. Preserve `assets`, `references`, `scripts` and `agents`; copying only `SKILL.md` is insufficient. Reopen the project so Codex can discover it. To install its included Python engine into a fresh environment:

```bash
python3 .agents/skills/cross-asset-etf-research/scripts/setup_runtime.py .venv
.venv/bin/python -m etf_backtest.stage9 --synthetic --output-dir runs/installed-demo
```

The helper prints the exact interpreter path to use. Compatible local wheels can be selected through `PIP_NO_INDEX=1` and `PIP_FIND_LINKS`; see the bundled [runtime reference](../.agents/skills/cross-asset-etf-research/references/runtime.md). Stata scripts remain under the installed Skill's `assets/stata/`, separate from the pip-installed Python package.

A useful Codex request is:

> Use $cross-asset-etf-research to run the four-portfolio synthetic example, explain the return, drawdown and historical VaR/ES tradeoffs, and show the verification status and result files.

## Private historical replay

The public source and Skill contain no raw prices or private Phase 7/8 archives. With the original archives available locally, run:

```bash
.venv/bin/python -m etf_backtest.stage9 \
  --phase7-archive /path/to/private-phase7.zip \
  --phase8-archive /path/to/private-phase8.zip \
  --output-dir runs/historical-tail
```

Add `--stata /path/to/licensed-stata-binary` to run independent native Stata calculations. In a pip-installed Skill also specify `--stata-do .agents/skills/cross-asset-etf-research/assets/stata/tail_risk.do`. See the [Stata guide](stata-guide.md) and [tail-risk reference](../.agents/skills/cross-asset-etf-research/references/tail-risk.md) for interpretation and exact conventions.

The original frozen four-account run uses USD 600, whole shares, delayed dividend availability and per-side trading costs. Its result cannot be recreated from public monthly differences alone. Do not substitute the adjusted-price demonstration, fetch a new snapshot and claim it is the old one, or label a Python-only run as Stata verified. Saved reports can be read without installing either application.

Raw market material, daily per-asset holdings, logs, licence information and personal paths remain local. Building a bundle is not authorization to push, publish, trade or change the future observation protocol.

[Return to README](../README.md)
