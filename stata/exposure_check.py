"""Independent checks for the direct monthly three-proxy estimation mode.

Native Stata estimates the models. NumPy checks the design, the fits and
the Bartlett covariance without using any Stata result as a target input.
"""

import math

import numpy as np
import pandas as pd

INPUTS = ("market_panel.csv",)
OUTPUTS = ("stata_exposure_coefficients.csv", "stata_exposure_diagnostics.csv")
PROXIES = {"StockReturn": "SPY", "BondReturn": "IEF", "GoldReturn": "GLD"}
MODELS = ("E", "M", "C", "ME", "CE", "MC")
TERMS = ("Intercept", *PROXIES)
LAGS = (6, 3, 12)
GROUPS = {
    "development": ("2008-01", "2015-12"),
    "validation": ("2016-01", "2020-12"),
    "holdout": ("2021-01", "2025-12"),
}


def _check(actual, expected, name):
    if not np.allclose(
        np.asarray(actual, dtype=float), expected, rtol=1e-8, atol=1e-10, equal_nan=True
    ):
        raise ValueError(f"Exposure mismatch: {name}")


def validate_inputs(directory, meta):
    cfg = meta["exposure"]
    if not isinstance(cfg, dict):
        raise ValueError("Invalid exposure configuration.")
    missing = cfg.get("missing")
    if not isinstance(missing, list) or missing != [
        s for s in PROXIES.values() if s in missing
    ]:
        raise ValueError("Invalid proxy list.")
    if cfg != {
        "schema": "three-proxy-v1",
        "proxies": PROXIES,
        "missing": missing,
        "first_month_excluded": True,
        "minimum_months": 36,
        "primary_lag": 6,
        "sensitivity_lags": [3, 12],
    }:
        raise ValueError("Unknown market exposure settings.")
    panel = pd.read_csv(directory / "market_panel.csv", float_precision="round_trip")
    monthly = pd.read_csv(
        directory / "decomposition_monthly.csv", float_precision="round_trip"
    )
    if panel.empty or list(panel) != [
        "Period",
        "EndDate",
        "E",
        "M",
        "C",
        *PROXIES,
        "IncludeInRegression",
    ]:
        raise ValueError("Invalid market panel schema.")
    periods = pd.period_range(
        meta["first_close"][:7], meta["last_close"][:7], freq="M"
    ).astype(str)
    if panel.Period.tolist() != list(periods) or not panel.EndDate.equals(
        monthly.EndDate
    ):
        raise ValueError("Proxy dates do not match the portfolio months.")
    if not panel.Period.equals(monthly.Period):
        raise ValueError("Mismatched portfolio periods.")
    _check(panel[list("EMC")], monthly[list("EMC")].to_numpy(), "portfolio returns")
    use = [0] + [int(not missing)] * (len(panel) - 1)
    if panel.IncludeInRegression.tolist() != use:
        raise ValueError("Regression months cannot be omitted or added.")
    for col, ticker in PROXIES.items():
        x = pd.to_numeric(panel[col]).to_numpy(float)
        if ticker in missing:
            if not np.isnan(x).all() or ticker in meta["tickers"]:
                raise ValueError(f"Conflicting missing proxy: {ticker}")
        elif not np.isnan(x[0]) or not np.isfinite(x[1:]).all() or (x[1:] <= -1).any():
            raise ValueError(f"Invalid market return: {ticker}")
    return panel


def _verify_fit(part, model, missing, fit, rows):
    n = len(part)
    bounds = (part.Period.iloc[0], part.Period.iloc[-1]) if n else ("", "")
    if (
        (fit.StartMonth, fit.EndMonth) != bounds
        or fit.N != n
        or fit.K != 4
        or not rows.N.eq(n).all()
    ):
        raise ValueError("Wrong regression sample.")
    y = part[model[0]].to_numpy(dtype=float)
    if len(model) == 2:
        y = y - part[model[1]].to_numpy(dtype=float)
    x = np.column_stack((np.ones(n), part[list(PROXIES)].to_numpy(dtype=float)))
    status = "ok"
    if missing:
        status = "missing_proxies"
    elif n < 36:
        status = "insufficient_history"
    elif np.linalg.matrix_rank(x) < 4:
        status = "rank_deficient"
    elif np.ptp(y) <= 1e-12:
        status = "constant_outcome"
    else:
        beta = np.linalg.lstsq(x, y, rcond=None)[0]
        resid = y - x @ beta
        rss = resid @ resid
        sd = math.sqrt(rss / (n - 4))
        r2 = 1 - rss / np.sum((y - y.mean()) ** 2)
        if sd <= 1e-12:
            status = "perfect_fit"
    if fit.Status != status or not rows.Status.eq(status).all():
        raise ValueError(f"Unexpected {model} model status (expected {status}).")
    _check(fit.MeanReturn, y.mean() if n else np.nan, "monthly mean")
    fitted = [
        "R2",
        "AdjustedR2",
        "ResidualSD",
        "Intercept",
        "StockPart",
        "BondPart",
        "GoldPart",
    ]
    inference = ["SE", "Lower95", "Upper95", "PValue"]
    if status != "ok" and not rows[inference].isna().all().all():
        raise ValueError("Unsupported model cannot carry inference.")
    if status not in ("ok", "perfect_fit"):
        if not fit[fitted].isna().all() or not rows.Estimate.isna().all():
            raise ValueError("Unavailable model cannot carry estimates.")
        return
    _check(
        fit[fitted],
        [r2, 1 - (1 - r2) * (n - 1) / (n - 4), sd, *(beta * x.mean(axis=0))],
        "fit and mean contributions",
    )
    # The pseudoinverse maps y to the OLS coefficients. Contributions are scaled
    # row-by-row before applying the finite-sample Bartlett correction.
    influence = np.linalg.pinv(x).T * resid[:, None]
    for lag in LAGS:
        co = rows.loc[rows.Lag.eq(lag)].set_index("Term").loc[list(TERMS)]
        _check(co.Estimate, beta, "coefficient")
        if status != "ok":
            continue
        variance = np.sum(influence**2, axis=0)
        for offset in range(1, lag + 1):
            cross = (influence[offset:] * influence[:-offset]).sum(axis=0)
            variance += 2 * (1 - offset / (lag + 1)) * cross
        se = np.sqrt(variance * n / (n - 4))
        _check(co.SE, se, "Newey-West standard error")
        if (
            not np.isfinite(co[inference]).all().all()
            or not co.PValue.between(0, 1).all()
            or not (co.SE > 0).all()
            or not (co.Lower95 < co.Estimate).all()
            or not (co.Upper95 > co.Estimate).all()
        ):
            raise ValueError("Invalid interval or p-value.")
        _check((co.Lower95 + co.Upper95) / 2, beta, "interval centre")
        critical = (co.Upper95 - co.Lower95) / (2 * co.SE)
        if not critical.between(1.959, 2.038).all():
            raise ValueError("Invalid two-sided 95% interval.")


def verify(inputs, outputs, meta, archived):
    panel = validate_inputs(inputs, meta)
    sample = panel[panel.IncludeInRegression.eq(1)]
    groups = {"full_sample": sample}
    if archived:
        groups.update(
            {
                name: sample[sample.Period.between(start, end)]
                for name, (start, end) in GROUPS.items()
            }
        )
    co = pd.read_csv(outputs / OUTPUTS[0], float_precision="round_trip")
    diag = pd.read_csv(outputs / OUTPUTS[1], float_precision="round_trip").fillna(
        {"StartMonth": "", "EndMonth": ""}
    )
    keys = ["PeriodGroup", "Model"]
    expected = {(g, m) for g in groups for m in MODELS}
    for frame, cols, required in (
        (diag, keys, expected),
        (
            co,
            keys + ["Lag", "Term"],
            {(g, m, lag, t) for g, m in expected for lag in LAGS for t in TERMS},
        ),
    ):
        if (
            len(frame) != len(required)
            or set(frame[cols].itertuples(index=False, name=None)) != required
        ):
            raise ValueError("Incomplete or duplicate market model output.")
        _check(frame.FeeBP, meta["fee_bp"], "fee")
    if not co.Primary.eq(co.Lag.eq(6).astype(int)).all():
        raise ValueError("Incorrect primary exposure lag.")
    diag = diag.set_index(keys)
    for (group, model), rows in co.groupby(keys):
        _verify_fit(
            groups[group],
            model,
            meta["exposure"]["missing"],
            diag.loc[(group, model)],
            rows,
        )
    return {
        "engine": "Stata OLS and Newey-West",
        "checks": "numpy_ols_bartlett",
        "sample_months": {k: len(v) for k, v in groups.items()},
        "model_status_counts": {
            k: int(v) for k, v in diag.Status.value_counts().items()
        },
    }
