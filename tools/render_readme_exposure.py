"""Render the README exposure figure from approved public monthly research tables.

Run from any directory after installing the project's optional ``plot`` extra::

    python tools/render_readme_exposure.py

Only public derived tables are used; no original ETF prices are required.
Chinese labels are selected when a suitable installed font is available.
Use ``--language en`` to force English labels, or ``--language zh`` to require
a Chinese font. The default output is docs/assets/exposure-overview.png.
"""

import argparse
import csv
from datetime import date
import json
from math import isclose, isfinite
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
from matplotlib import font_manager
from matplotlib.ft2font import FT2Font
from matplotlib.ticker import PercentFormatter
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[1]
TERMS = ("StockReturn", "BondReturn", "GoldReturn")
CASE_TICKERS = {"DBC", "EFA", "GLD", "IEF", "SPY", "VNQ", "Cash"}
COLORS = {"E": "#2765B6", "M": "#DB792E"}
INK, MUTED, GRID = "#173243", "#607485", "#E2E9EF"


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def month_number(period):
    if len(period) != 7 or period[4] != "-":
        raise ValueError(f"Invalid YYYY-MM period: {period}")
    year, month = map(int, period.split("-"))
    date(year, month, 1)
    return year * 12 + month - 1


def load_inputs(data_dir):
    manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
    for key, expected in (("currency", "USD"), ("fee_bp", 10), ("input_kind", "historical"),
                          ("cash_interest", 0)):
        if manifest.get(key) != expected:
            raise ValueError(f"This published-case figure requires manifest {key}={expected!r}.")
    tickers = manifest.get("tickers", [])
    if not isinstance(tickers, list) or len(tickers) != 6 or set(tickers) != CASE_TICKERS - {"Cash"}:
        raise ValueError("Manifest tickers must match the published six-ETF case.")
    if manifest.get("source", {}).get("provider") != "Yahoo Finance":
        raise ValueError("This published-case figure requires the frozen Yahoo Finance source.")
    coverage = []
    for field in ("first_close", "last_close"):
        value = manifest.get(field, "")
        try:
            parsed = date.fromisoformat(value)
        except (TypeError, ValueError) as error:
            raise ValueError(f"Manifest {field} must be a valid YYYY-MM-DD date.") from error
        if parsed.isoformat() != value:
            raise ValueError(f"Manifest {field} must use YYYY-MM-DD format.")
        coverage.append(value[:7])
    exposure = read_csv(data_dir / "exposure_monthly.csv")
    if not exposure or set(row["Strategy"] for row in exposure) != {"E", "M"}:
        raise ValueError("Exposure table must contain both E and M.")
    if {row["Ticker"] for row in exposure} != CASE_TICKERS:
        raise ValueError("This README figure requires the published six-ETF case and Cash.")
    groups, unique = {}, set()
    for row in exposure:
        key = row["Strategy"], row["Period"], row["Ticker"]
        if key in unique:
            raise ValueError(f"Duplicate asset-month: {key}")
        unique.add(key)
        month_number(row["Period"])
        value = float(row["MeanIntervalBeginWeight"])
        days = int(row["TradingDays"])
        if not isfinite(value) or not -1e-10 <= value <= 1 + 1e-10 or days < 1:
            raise ValueError(f"Invalid interval-begin weight or trading days: {key}")
        groups.setdefault(key[:2], []).append((row["Ticker"], value, days))
    periods = sorted({row["Period"] for row in exposure})
    if coverage != [periods[0], periods[-1]]:
        raise ValueError("Manifest first_close / last_close months do not match exposure coverage.")
    if [month_number(x) for x in periods] != list(
        range(month_number(periods[0]), month_number(periods[-1]) + 1)
    ):
        raise ValueError("Exposure months must be complete and contiguous.")
    cash, averages = {}, {}
    for strategy in ("E", "M"):
        values, counts = [], []
        for period in periods:
            rows = groups.get((strategy, period), [])
            if {row[0] for row in rows} != CASE_TICKERS:
                raise ValueError(f"Incomplete asset list: {strategy}, {period}")
            if not rows or not isclose(sum(x[1] for x in rows), 1, abs_tol=1e-8):
                raise ValueError(f"Asset weights must sum to one: {strategy}, {period}")
            if len({x[2] for x in rows}) != 1:
                raise ValueError(f"Trading day counts disagree: {strategy}, {period}")
            cash_rows = [x for x in rows if x[0] == "Cash"]
            if len(cash_rows) != 1:
                raise ValueError(f"Exactly one Cash row is required: {strategy}, {period}")
            values.append(cash_rows[0][1])
            counts.append(cash_rows[0][2])
        cash[strategy] = values
        averages[strategy] = sum(v * n for v, n in zip(values, counts)) / sum(counts)
        if strategy == "E":
            common_counts = counts
        elif counts != common_counts:
            raise ValueError("E and M must use the same monthly trading day counts.")

    coefficients = read_csv(data_dir / "factor_coefficients.csv")
    selected = [
        row for row in coefficients
        if row["Model"] in ("E", "M") and row["Term"] in TERMS
        and row["Primary"] == "1"
    ]
    expected = {(strategy, term) for strategy in ("E", "M") for term in TERMS}
    if len(selected) != 6 or {(r["Model"], r["Term"]) for r in selected} != expected:
        raise ValueError("Six unique E/M primary proxy coefficients are required.")
    results = {}
    for row in selected:
        if row["Lag"] != "6" or row["Status"] != "ok":
            raise ValueError("Figure requires successful fixed six-lag HAC results.")
        if int(row["N"]) != len(periods) - 1 or int(row["N"]) < 36:
            raise ValueError("Regression must exclude exactly the initial build month.")
        estimate, low, high = [float(row[key]) for key in ("Estimate", "Lower95", "Upper95")]
        if not all(isfinite(x) for x in (estimate, low, high)) or not low <= estimate <= high:
            raise ValueError("Invalid coefficient or confidence interval.")
        results[(row["Model"], row["Term"])] = estimate, low, high
    return periods, cash, averages, results


def choose_font(language):
    if language == "en":
        return "DejaVu Sans", False
    candidates = (
        "Noto Sans CJK SC", "Source Han Sans SC", "Microsoft YaHei",
        "PingFang SC", "Heiti SC", "Arial Unicode MS",
    )
    for family in candidates:
        try:
            filename = font_manager.findfont(family, fallback_to_default=False)
            font = FT2Font(filename)
            if all(font.get_char_index(ord(char)) for char in "现金配置权重股票国债黄金收益"):
                return family, True
        except ValueError:
            continue
    if language == "zh":
        raise ValueError("Install a Chinese font such as Noto Sans CJK SC or use --language en.")
    return "DejaVu Sans", False


def render(data_dir, output, language):
    periods, cash, averages, coefficients = load_inputs(data_dir)
    family, chinese = choose_font(language)
    plt.rcParams.update({
        "font.family": family, "font.size": 13.5, "axes.unicode_minus": False,
        "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED,
        "ytick.color": MUTED, "savefig.facecolor": "white",
    })
    fig = plt.figure(figsize=(11, 8.5), facecolor="white")
    # Several otherwise complete CJK fonts have only a regular weight.
    heading_weight = "normal" if chinese else "bold"
    title = "动量筛选，怎样改变了现金配置与市场关系？" if chinese else "What changed with momentum filtering?"
    subtitle = (
        f"六只 ETF · {periods[0][:4]}–{periods[-1][:4]} · 美元 · 买卖每边 0.10%"
        if chinese else f"Six ETFs · {periods[0][:4]}–{periods[-1][:4]} · USD · 0.10% per-side fee"
    )
    fig.text(.085, .952, title, fontsize=23, weight=heading_weight, va="top")
    fig.text(.085, .903, subtitle, fontsize=13, color=MUTED, va="top")
    fig.text(.085, .854, "E · 等权" if chinese else "E · Equal weight", color=COLORS["E"], weight=heading_weight)
    fig.text(.27, .854, "M · 十二个月动量" if chinese else "M · 12-month momentum", color=COLORS["M"], weight=heading_weight)

    top = fig.add_axes([.105, .52, .81, .245])
    dates = [date(int(p[:4]), int(p[-2:]), 1) for p in periods]
    for strategy in ("E", "M"):
        top.plot(dates, cash[strategy], color=COLORS[strategy], linewidth=2,
                 linestyle="-" if strategy == "M" else "--", zorder=3)
    top.fill_between(dates, cash["M"], color=COLORS["M"], alpha=.07, linewidth=0)
    top.set_title("实际现金配置：先发生收益，再在收盘调仓" if chinese else
                  "Actual cash allocation: holdings before each return interval", loc="left", fontsize=15, pad=20)
    top.set_ylim(-.015, 1.02)
    top.set_yticks([0, .25, .5, .75, 1])
    top.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    top.xaxis.set_major_locator(mdates.YearLocator(3))
    top.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    top.set_xlim(dates[0], dates[-1])
    top.set_ylabel("月内日均权重" if chinese else "Monthly mean weight", labelpad=8, fontsize=12)
    note = (
        f"全期交易日加权均值   E {averages['E']:.2%}  ·  M {averages['M']:.2%}"
        if chinese else f"Full-period trading-day weighted mean   E {averages['E']:.2%}  ·  M {averages['M']:.2%}"
    )
    top.text(0, -.30, note, transform=top.transAxes, color=MUTED, fontsize=12)

    bottom = fig.add_axes([.185, .16, .73, .21])
    labels = ["美国股票 · SPY", "美国国债 · IEF", "黄金 · GLD"] if chinese else ["US stocks · SPY", "US Treasuries · IEF", "Gold · GLD"]
    for strategy, offset, marker in (("E", -.14, "o"), ("M", .14, "s")):
        for index, term in enumerate(TERMS):
            estimate, low, high = coefficients[strategy, term]
            y = index + offset
            bottom.errorbar(estimate, y, xerr=[[estimate-low], [high-estimate]],
                            color=COLORS[strategy], marker=marker, markersize=6,
                            capsize=4, capthick=1.5, linewidth=2, zorder=3)
            bottom.text(high + .018, y, f"{estimate:.3f}", color=COLORS[strategy],
                        fontsize=11.5, va="center")
    bottom.set_yticks(range(3), labels)
    bottom.set_ylim(2.5, -.5)
    bottom.set_xlim(-.22, .83)
    bottom.set_xticks([-.2, 0, .2, .4, .6, .8])
    bottom.axvline(0, color="#91A3B1", linewidth=1.2, linestyle="--")
    bottom.set_title("市场代理敏感度 β：点估计与 95% 区间" if chinese else
                     "Market-proxy sensitivity β: estimates and 95% intervals", loc="left", fontsize=15, pad=19)
    bottom.set_xlabel("β 系数（不是持仓百分比）" if chinese else "β coefficient (not portfolio weight)", fontsize=12)
    for ax in (top, bottom):
        for name, spine in ax.spines.items():
            spine.set_visible(name == "bottom")
            spine.set_color(GRID)
        ax.grid(axis="y" if ax is top else "x", color=GRID, linewidth=.8)
        ax.tick_params(axis="both", length=0, pad=8)

    if chinese:
        foot = "现金为实际日收益区间起点权重，按月内交易日平均；现金利息为 0。"
        source = "来源：公开 exposure_monthly.csv / factor_coefficients.csv；同一冻结 Yahoo Finance 复权行情。"
        caution = f"配置 {len(periods)} 月；回归 {len(periods)-1} 月（排除建仓首月），固定 HAC 6 阶。历史统计关系，不代表因果。"
    else:
        foot = "Cash = mean actual interval-begin weights within each month; cash earns 0%."
        source = "Source: public exposure_monthly.csv / factor_coefficients.csv; same frozen Yahoo Finance adjusted-price inputs."
        caution = f"Allocation: {len(periods)} months; regression: {len(periods)-1}, excluding the initial build month. Fixed HAC lag 6. Association, not causation."
    fig.text(.085, .065, foot, fontsize=10.5, color=MUTED)
    fig.text(.085, .042, source, fontsize=9.5, color=MUTED)
    fig.text(.085, .019, caution, fontsize=9.5, color=MUTED)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=150)
    plt.close(fig)
    return {"months": len(periods), "model_months": len(periods)-1,
            "cash_daily_weighted_mean": averages, "language": "zh" if chinese else "en"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "docs/reports/data")
    parser.add_argument("--output", type=Path, default=ROOT / "docs/assets/exposure-overview.png")
    parser.add_argument("--language", choices=("auto", "zh", "en"), default="auto")
    args = parser.parse_args()
    try:
        result = render(args.data_dir, args.output, args.language)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(result)


if __name__ == "__main__":
    main()
