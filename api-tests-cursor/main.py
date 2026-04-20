#!/usr/bin/env python3
"""CLI entry for this project (e.g. generate sample CSV for quarterly reporting)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

try:
    from quarterly_core import load_csv, quarterly_summary
except ImportError:
    load_csv = None  # type: ignore[misc, assignment]
    quarterly_summary = None  # type: ignore[misc, assignment]

SAMPLE_METRICS_CSV = """date,revenue,units
2024-01-05,1200,24
2024-02-14,980,19
2024-03-22,1450,29
2024-04-10,1100,22
2024-05-18,1320,26
2024-06-30,1600,32
2024-07-08,990,20
2024-08-25,1180,24
2024-09-12,1400,28
2024-10-01,1050,21
2024-11-20,1520,30
2024-12-15,1680,34
2025-01-10,1250,25
2025-02-28,1010,20
2025-03-15,1390,28
"""


def create_sample(out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(SAMPLE_METRICS_CSV, encoding="utf-8")
    print(f"Wrote {out}")


def run_quick_summary(csv_path: Path, date_column: str) -> None:
    if load_csv is None or quarterly_summary is None:
        print(
            "Quick summary needs pandas. Install deps: pip install -r requirements.txt",
            file=sys.stderr,
        )
        raise SystemExit(1)
    if not csv_path.is_file():
        raise SystemExit(f"File not found: {csv_path}")

    df = load_csv(csv_path, date_column)
    summary = quarterly_summary(df, date_column)
    sum_cols = ["period", "year", "quarter"] + sorted(
        c for c in summary.columns if c.endswith("_sum")
    )
    sum_cols = [c for c in sum_cols if c in summary.columns]
    print("Quick summary (sums by calendar quarter)")
    print(summary[sum_cols].to_string(index=False))
    print(f"\nSource rows: {len(df)}")


def run_full_report(
    csv_path: Path,
    date_column: str,
    out_dir: Path,
    metric: str | None,
) -> None:
    if load_csv is None or quarterly_summary is None:
        print(
            "Full report needs pandas. Install deps: pip install -r requirements.txt",
            file=sys.stderr,
        )
        raise SystemExit(1)
    try:
        from quarterly_report import write_dashboard_png, write_excel_report
    except ImportError as exc:
        raise SystemExit(
            "Full report needs matplotlib, pandas, and openpyxl. "
            "Install: pip install -r requirements.txt"
        ) from exc

    path = csv_path.resolve()
    if not path.is_file():
        raise SystemExit(f"File not found: {path}")

    df = load_csv(path, date_column)
    numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
    primary = metric or (numeric_cols[0] if numeric_cols else None)
    if not primary:
        raise SystemExit("No numeric column for chart/metrics.")
    if primary not in df.columns:
        raise SystemExit(f"Unknown metric {primary!r}. Numeric columns: {numeric_cols}")

    summary = quarterly_summary(df, date_column)
    out_dir.mkdir(parents=True, exist_ok=True)
    xlsx_path = out_dir / "report.xlsx"
    dashboard_path = out_dir / "dashboard.png"
    write_excel_report(xlsx_path, df, summary, date_column, primary)
    write_dashboard_png(dashboard_path, df, summary, date_column, primary)
    print(f"Wrote {xlsx_path}")
    print(f"Wrote {dashboard_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="api-tests-cursor utilities")
    parser.add_argument(
        "csv_path",
        nargs="?",
        type=Path,
        default=None,
        help="CSV with a date column: writes Excel + PNG dashboard unless --quick-summary",
    )
    parser.add_argument(
        "--quick-summary",
        action="store_true",
        help="Print quarterly sums only (no files; needs pandas)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("reports"),
        help="Output directory for report.xlsx and dashboard.png (default: reports)",
    )
    parser.add_argument(
        "--metric",
        default=None,
        help="Primary numeric column for trend/dashboard (default: first numeric column)",
    )
    parser.add_argument(
        "--date-column",
        default="date",
        help="Date column name for CSV summaries (default: date)",
    )
    parser.add_argument(
        "--create-sample",
        action="store_true",
        help="Write sample metrics CSV under data/",
    )
    parser.add_argument(
        "--sample-path",
        type=Path,
        default=ROOT / "data" / "sample_metrics.csv",
        help="Output path for --create-sample",
    )
    args = parser.parse_args()

    if args.create_sample:
        create_sample(args.sample_path)
        return

    if args.quick_summary:
        path = args.csv_path
        if path is None:
            path = ROOT / "data" / "sample_metrics.csv"
        run_quick_summary(path.resolve(), args.date_column)
        return

    if args.csv_path is not None:
        run_full_report(
            args.csv_path,
            args.date_column,
            args.out_dir,
            args.metric,
        )
        return

    parser.print_help()


if __name__ == "__main__":
    main()
