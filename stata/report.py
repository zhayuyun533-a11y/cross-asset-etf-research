"""Build an offline report from a Python export and an optional verified Stata batch.

Without --verified-dir only Python performance is published. Never infer a
successful Stata run from CSVs, or silently downgrade a failed verification.
"""

import argparse
import hashlib
from html import escape
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import pandas as pd
import run

HERE = Path(__file__).resolve().parent
METRICS = ["TotalReturn", "CAGR", "Volatility", "MaxDrawdown"]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def data(path):
    return json.loads(path.read_text(encoding="utf-8"))


def require(value, reason):
    if not value:
        raise ValueError(reason)


def validate(source, batch):
    fingerprint, entries = run._check_export(source)
    meta = data(source / "run_manifest.json")
    require(
        meta.get("decomposition") == "cash-matched-v1", "Use --decompose or --exposure."
    )
    if batch is None:
        return meta, fingerprint
    header = data(batch / "stata_batch.json")
    require(
        header["status"] == "passed"
        and header["run_manifest_sha256"] == fingerprint
        and set(header["scenarios"]) == set(entries)
        and {d.name for d in batch.glob("fee_*bp")} == set(entries),
        "Wrong, incomplete or unverified Stata batch.",
    )
    files = run.OUTPUTS + run.CONTROL_OUTPUTS
    if "exposure" in meta:
        files += run._exposure_module().OUTPUTS
    for name, record in entries.items():
        folder = batch / name
        audit = folder / "stata_manifest.json"
        require(
            not folder.is_symlink()
            and digest(audit) == header["scenarios"][name]["stata_manifest_sha256"],
            "Invalid audit fingerprint.",
        )
        info = data(audit)
        checks = info["verification"]
        require(
            checks["status"] == "passed"
            and checks["control"] == "matched"
            and info["fee_bp"] == record["fee_bp"]
            and ("exposure" not in meta or checks.get("exposure") == "checked"),
            "Unverified model or mismatched fee.",
        )
        inputs = source / "stata_inputs" / name
        expected = {
            "manifest.json": record["manifest_sha256"],
            **data(inputs / "manifest.json")["table_hashes"],
        }
        require(
            info["input_hashes"] == expected == run.hashes(folder / "_inputs", expected)
            and info["output_hashes"] == run.hashes(folder, files),
            "Frozen input or Stata output changed.",
        )
    return meta, fingerprint


def export_stata(batch, out, bp, executable, meta):
    native = run.find_stata(executable)
    fee = str(int(bp)) if int(bp) == bp else str(bp)
    script = run.safe_path(HERE / "report.do")
    with TemporaryDirectory(prefix="etf-report-log-") as scratch:
        launch = Path(scratch) / "tables.do"
        launch.write_text(
            f'do "{script.as_posix()}" "{run.safe_path(batch).as_posix()}" '
            f'"{run.safe_path(out).as_posix()}" {fee}\nexit, clear\n',
            encoding="utf-8",
        )
        subprocess.run(
            run.batch_command(native, launch),
            cwd=scratch,
            capture_output=True,
            timeout=180,
            check=True,
        )
        require(
            all(
                (out / f).is_file()
                for f in [
                    "performance.csv",
                    "paired.csv",
                    "paired.png",
                    "sensitivity.csv",
                ]
            ),
            "Stata report generation did not finish.",
        )
    if "exposure" in meta:
        for part in ["coefficients", "diagnostics"]:
            name = "exposure_" + part + ".csv"
            frames = [
                pd.read_csv(
                    batch / entry / ("stata_" + name), float_precision="round_trip"
                )
                for entry in meta["stata_inputs"]
            ]
            pd.concat(frames, ignore_index=True).to_csv(out / name, index=False)


def export_python(source, out, meta):
    out.mkdir()
    records = [
        pd.read_csv(source / "stata_inputs" / key / "decomposition_performance.csv")
        for key in meta["stata_inputs"]
    ]
    table = pd.concat(records, ignore_index=True)
    table[METRICS] *= 100
    table.rename(columns={x: x + "Pct" for x in METRICS}).to_csv(
        out / "performance.csv", index=False
    )


def html(out, meta, bp, verified):
    def table(frame, cols, labels):
        view = frame[cols].copy()
        view.columns = labels.split()
        return (
            "<div>"
            + view.to_html(
                index=False,
                border=0,
                na_rep="—",
                float_format=lambda x: f"{x:.4f}".replace("-", "−"),
            )
            + "</div>"
        )

    def full(name):
        frame = pd.read_csv(out / name)
        return frame[(frame.FeeBP == bp) & (frame.PeriodGroup == "full_sample")]

    origin = "历史回测" if meta["input_kind"] == "historical" else "虚构行情示例"
    base = (
        full("performance.csv").set_index("Strategy").loc[["E", "M", "C"]].reset_index()
    )
    code = """<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>跨资产 ETF 研究数据表</title><style>
    body{margin:4% auto;padding:0 4%;max-width:920px;font:16px/1.65 system-ui;color:#163348}
    h1{border-top:5px solid #067568;padding-top:16px;font-size:27px}h2{font-size:20px;margin-top:30px}
    div{overflow-x:auto}table{border-collapse:collapse;min-width:100%;font-variant-numeric:tabular-nums}
    th,td{padding:6px 10px;text-align:right;white-space:nowrap;border-bottom:1px solid #cee0e2}
    th{background:#173e56;color:#fff;font-weight:500}td:first-child,th:first-child{text-align:left}
    img{max-width:100%}b,a{color:#006c61}p{margin:8px 0}a{margin-right:18px}small{color:#51677a}
    </style><body>"""
    code += f"<h1>{origin} · 每边 {int(bp) if int(bp) == bp else bp} bp</h1>"
    code += f"<p>{escape(', '.join(meta['tickers']))}　|　{escape(meta['first_close'])} 至 {escape(meta['last_close'])}</p>"
    code += f"<p>起始资金 {meta['initial_capital']:,.2f} 美元，现金利息为零。月末生成信号，下一交易日收盘调仓。</p>"
    code += "<p>E 等权持有全部 ETF。M 按过去 12 个月正收益筛选，未入选份额留作现金。C 在调仓时匹配 M 的目标现金比例，其余资金等权分配。各组分别计费。</p>"
    code += "<h2>全期扣费后绩效</h2>" + table(
        base,
        ["Strategy", *[c + "Pct" for c in METRICS], "TotalCost"],
        "组合 累计收益率（%） 复合年化（%） 年化波动率（%） 最大回撤（%） 费用（美元）",
    )
    if not verified:
        code += "<h2>统计模块未运行</h2><p>本页仅展示 Python 计算的路径指标。未提供已核验的 Stata 批次，未估计置信区间或市场回归。</p>"
    else:
        paired = full("paired.csv")
        code += "<h2>配对收益差与 95% 置信区间</h2><p>单位为每月百分点。ME 是主比较 M − E，CE 为 C − E，MC 为 M − C。逐月少亏减去少赚等于净差，所有月份均计入平均。</p>"
        paired["Measure"] = paired.Measure.map(
            dict(Net="净差", LossSaved="少亏", GainForgone="少赚")
        )
        code += table(
            paired,
            ["Pair", "Measure", "N", "MeanPP", "SEPP", "LowerPP", "UpperPP", "Status"],
            "配对 指标 月数 均值 标准误 下限 上限 状态",
        )
        code += '<img src="paired.png" alt="全期配对净差及区间"><p>Newey–West 主设定为 6 阶，另报 3、12 阶。配对推断至少需 24 个月。区间逐项计算，未校正多重检验。</p>'
        if "exposure" in meta:
            coef = full("exposure_coefficients.csv")
            coef = coef.loc[coef.Primary.eq(1)].copy()
            cols = ["Estimate", "Lower95", "Upper95"]
            coef.loc[coef.Term.eq("Intercept"), cols] *= 100
            code += "<h2>当月市场收益回归</h2><p>建仓首月不进入回归，至少需要 36 个有效月。截距单位为每月百分点，未扣无风险利率，不能作为风险调整后超额收益的证据。三个斜率衡量敏感度。</p>"
            coef["Term"] = coef.Term.replace(
                dict(
                    Intercept="截距",
                    StockReturn="SPY",
                    BondReturn="IEF",
                    GoldReturn="GLD",
                )
            )
            code += table(
                coef,
                ["Model", "Term", "N", *cols, "Status"],
                "组合 变量 月数 估计值 95%下限 95%上限 状态",
            )
        code += "<p>仅对 ok 行作推断。空白估计标为 —。历史分段与全期重叠，不能当作独立样本。</p>"
    code += "<h2>完整数据</h2>"
    code += " ".join(
        f'<a href="{p.name}">{p.name}</a>' for p in sorted(out.glob("*.csv"))
    )
    (out / "tables.html").write_text(code + "</body></html>", encoding="utf-8")


def build(source, target, batch=None, bp=10, stata=None):
    source, target = Path(source).absolute(), Path(target).absolute()
    batch = Path(batch).absolute() if batch is not None else None
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    for folder in (source, batch):
        if folder is not None and target.resolve().is_relative_to(folder.resolve()):
            raise ValueError(
                "Choose a destination outside the input and verified folders."
            )
    meta, fingerprint = validate(source, batch)
    require(bp in meta["costs_bp"], "Fee not in export.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent, prefix=".report-") as scratch:
        out = Path(scratch) / "report"
        if batch is None:
            export_python(source, out, meta)
        else:
            export_stata(batch, out, bp, stata, meta)
        html(out, meta, bp, batch is not None)
        require(
            validate(source, batch)[1] == fingerprint,
            "Source changed during reporting.",
        )
        receipt = dict(
            statistics="not_run" if batch is None else "verified",
            run_manifest_sha256=fingerprint,
            fee_bp=bp,
            input_kind=meta["input_kind"],
            files={p.name: digest(p) for p in sorted(out.iterdir())},
        )
        if batch is not None:
            receipt["batch_sha256"] = digest(batch / "stata_batch.json")
        (out / "report_manifest.json").write_text(
            json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
        )
        if target.exists() or target.is_symlink():
            raise FileExistsError(target)
        out.rename(target)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--verified-dir", type=Path)
    parser.add_argument("--fee-bp", type=float, default=10)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--stata")
    args = parser.parse_args()
    try:
        saved = build(
            args.run_dir, args.output_dir, args.verified_dir, args.fee_bp, args.stata
        )
    except (
        OSError,
        ValueError,
        RuntimeError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
    ) as exc:
        parser.exit(1, f"Report failed: {exc}\n")
    print(
        "Stata batch verified."
        if args.verified_dir
        else "Python only. Stata statistics not run."
    )
    print(saved / "tables.html")
