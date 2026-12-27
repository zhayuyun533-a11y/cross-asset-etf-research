# Installation and reproducible examples

**Dynamic Portfolio Risk Management and Momentum Strategies across Market Regimes**

不同市场环境下的动态投资组合风险管理与动量策略研究

Read the [research report](research-report.md) or [one-page summary](executive-summary.md) without installing software. The [v1.0.0 release](https://github.com/zhayuyun533-a11y/cross-asset-etf-research/releases/tag/v1.0.0) also includes PDFs and an offline report ZIP.

Choose either the downloadable Skill route or the source route below. Both require Python 3.11 or newer for execution. Native Stata replication is optional and requires the user's licensed Stata 19+ installation. The [dated local acceptance record](acceptance-v1.0.0.md) preserves prepublication checks; it is not the current release status.

## Install the downloadable Codex Skill

1. [Download the complete v1.0.0 Skill ZIP](https://github.com/zhayuyun533-a11y/cross-asset-etf-research/releases/download/v1.0.0/cross-asset-etf-research-v1.0.0-skill.zip).
2. In the project where you want to use it, create `.agents/skills/` and extract the ZIP there. The result must be `.agents/skills/cross-asset-etf-research/SKILL.md`, with `assets`, `references`, `scripts` and `agents` beside it. Avoid an extra nested `cross-asset-etf-research/` folder; copying only `SKILL.md` is insufficient.
3. Open a terminal in that receiving project's root, use a fresh environment name, and run:

```bash
python3 .agents/skills/cross-asset-etf-research/scripts/setup_runtime.py .venv
.venv/bin/python -m etf_backtest.stage9 --synthetic --output-dir runs/installed-demo
```

The helper prints the exact interpreter path to use. On Windows, replace `.venv/bin/python` with `.venv/Scripts/python.exe`. The first installation needs a package index or compatible local wheels. The helper creates an isolated environment and installs the included engine; it does not require a clone of the source repository.

Open `runs/installed-demo/performance.csv` and `tail_summary.csv` to inspect the fictional results. `verification.json` reports `python_only` when Stata was not requested; that is an intentional Python-only run, not a failed Stata check. These synthetic accounts test the software and are not observed ETF performance.

Reopen the receiving project in Codex so it can discover the Skill. A useful request is:

> Use $cross-asset-etf-research to run the four-portfolio synthetic example, explain the return, drawdown and historical VaR/ES tradeoffs, and show the verification status and result files.

Stata scripts remain in the Skill's `assets/stata/`, separate from the installed Python package. Compatible offline wheels can be selected with `PIP_NO_INDEX=1` and `PIP_FIND_LINKS`; see the [runtime reference](../.agents/skills/cross-asset-etf-research/references/runtime.md).

## Reproduce from source

Clone the public repository, enter its root, and create a fresh environment:

```bash
git clone https://github.com/zhayuyun533-a11y/cross-asset-etf-research.git
cd cross-asset-etf-research
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[test]'
.venv/bin/python -m etf_backtest.stage9 --synthetic --output-dir runs/tail-demo
.venv/bin/python -m pytest -q
```

Alternatively, extract the source ZIP and open the folder containing `pyproject.toml`; start at the virtual-environment command. On Windows use `.venv/Scripts/python.exe`. The pinned core versions are in `pyproject.toml`. After dependencies are installed, synthetic runs need no market download. Every output directory must be new. Checks requiring licensed Stata are skipped when it is unavailable.

The separate adjusted-price E/M example is also public and synthetic:

```bash
.venv/bin/python -m etf_backtest.demo runs/price-demo --export-stata
```

Public visitors can reproduce these software examples and inspect the published aggregate results. Exact reproduction of the original historical daily account and its tail estimates requires the privately held source archives described below.

## Build a Skill from source (optional)

This is for maintainers who want to rebuild the ZIP. It is unnecessary when installing the published download.

```bash
python3 -c "from pathlib import Path; Path('dist').mkdir(exist_ok=True)"
python3 tools/build_skill_bundle.py dist/skill-v1
```

The destination `dist/skill-v1` must be new. The builder produces the complete Skill directory and matching ZIP. `MANIFEST.json` records each included file's SHA-256 and size; fixed ZIP metadata makes repeated builds of identical content reproducible. Its allowlist excludes raw prices and private ledgers.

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
