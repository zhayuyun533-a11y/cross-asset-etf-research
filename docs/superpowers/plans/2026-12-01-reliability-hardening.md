# Research reliability hardening implementation plan

> **For agentic workers:** Use focused parallel implementation tasks and review their combined changes before release. Each task follows a failing regression, minimal correction, and passing verification.

**Goal:** Resolve the eight reproduced issues in the 2026-12-01 project review without changing strategy rules or the existing six-ETF historical findings.

**Architecture:** Validate declared input scope before creating results; bind HTML and optional appendices to the frozen source run. Separate market-proxy coverage from momentum warmup and keep numerical failures local to regression results. Select optional language tests explicitly.

**Tech stack:** Python, pytest, base R plus existing packages, Quarto, GitHub Actions.

**Spec:** The eight reproduced findings in the 2026-12-01 project review, enumerated in Tasks 1–4 below. Private reproduction inputs stay outside the repository.

## Global constraints

- US-listed USD ETFs, positive twelve-month momentum, next common-session close and zero-interest cash remain unchanged.
- No new runtime dependencies, no raw prices, private paths or Stata logs in public artifacts.
- Source and standalone Skill layouts must both work from unrelated directories.
- Python-only checks must not require R; Native R checks must fail on missing dependencies.

## Review focus

- Explicit conflicting per-ticker market metadata must fail before output publication; absent metadata must remain unverified.
- Stale HTML, changed manifest and stale appendix files must fail atomically; correctly paired public rerenders must work.
- Proxy CSVs need the preceding month-end and complete study dates, not strategy momentum warmup.
- Collinear and near-collinear proxies must return reliable results or a model status without discarding valid contributions.
- Large initial capital must use scale-aware reconciliation; dependency hints must reference installed paths.

## Task 1: R input scope and installed paths

Files: `r/run.R`, `r/setup.R`, new dedicated input regression tests, `docs/r-guide.md`.

- [x] Add failing cases for conflicting currency, market and instrument type and for installed path hints.
- [x] Reject declared conflicts, preserve unverified source status, and resolve hint paths from the script directory.
- [x] Verify valid historical and synthetic inputs, plus the standalone Skill layout.

## Task 2: Public report identity

Files: `tools/export_public_report.py`, `r/report.qmd`, `tests/test_public_report.py`, report identity support if needed.

- [x] Add failing old-HTML/new-data and changed-source-manifest cases for exposure and Stata.
- [x] Embed and validate a public-safe report source receipt, including settings and table fingerprints.
- [x] Verify correct original export, sanitized public rerender, wrong appendices, and atomic rejection.

## Task 3: Proxy and numerical boundaries

Files: `r/exposure_run.R`, `r/exposure.R`, `r/market_models.R`, dedicated regression tests.

- [x] Reproduce sufficient-but-short proxy CSV rejection, near-singular proxy abort, and large-capital reconciliation failure.
- [x] Validate proxy coverage independently, use consistent stable model calculations or explicit model status, and scale monetary tolerances.
- [x] Verify ordinary model values remain within existing tolerances and synchronize reconciliation metadata.

## Task 4: Test boundaries and release verification

Files: pytest configuration and optional runtime tests, `.github/workflows/tests.yml`, release notes and version fields, distribution ZIPs.

- [x] Add a collection regression proving Python-only selection never launches optional R tests even when Rscript exists.
- [x] Mark R-dependent tests and use explicit selection in the Python job; preserve full Native R checks.
- [x] Run Python-only, full runtime, native R, parity, HTML and frozen six-ETF comparisons.
- [x] Build fresh Skill/report ZIPs, independently review changes, and record delivered files and remaining limitations.
