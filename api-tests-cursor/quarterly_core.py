"""Pandas-only helpers for quarterly CSV aggregation (no matplotlib)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def load_csv(path: Path, date_column: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    if date_column not in df.columns:
        raise SystemExit(
            f"Column {date_column!r} not found. Available: {list(df.columns)}"
        )
    df[date_column] = pd.to_datetime(df[date_column], errors="coerce")
    bad = df[date_column].isna().sum()
    if bad:
        raise SystemExit(f"{bad} row(s) have invalid dates in {date_column!r}")
    return df


def quarterly_summary(df: pd.DataFrame, date_column: str) -> pd.DataFrame:
    numeric = df.select_dtypes(include=["number"]).columns.tolist()
    if not numeric:
        raise SystemExit("No numeric columns to summarize (besides dates).")

    work = df.copy()
    work["year"] = work[date_column].dt.year
    work["quarter"] = work[date_column].dt.quarter

    agg = {c: ["sum", "mean", "count"] for c in numeric}
    summary = work.groupby(["year", "quarter"], sort=True)[numeric].agg(agg)
    summary.columns = [f"{col}_{stat}" for col, stat in summary.columns]
    summary = summary.reset_index()
    summary["period"] = (
        summary["year"].astype(str) + "-Q" + summary["quarter"].astype(str)
    )
    return summary


def numeric_descriptive(df: pd.DataFrame) -> pd.DataFrame:
    num = df.select_dtypes(include=["number"])
    if num.empty:
        return pd.DataFrame()
    return num.describe().T
