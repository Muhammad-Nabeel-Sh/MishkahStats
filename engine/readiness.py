"""Dataset analysis-readiness scan.

Surfaces issues that commonly break analyses *before* a test is run —
missingness, constant columns, collinearity, tiny groups, extreme skew — with a
short hint. Read-only and cheap.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def _issue(level: str, code: str, message: str, *, column: str | None = None,
           columns: list[str] | None = None, hint: str | None = None) -> dict:
    out: dict[str, Any] = {"level": level, "code": code, "message": message}
    if column:
        out["column"] = column
    if columns:
        out["columns"] = columns
    if hint:
        out["hint"] = hint
    return out


def scan(manager: Any, dataset_id: str, max_rows: int = 200_000) -> dict:
    df = manager.get_df(dataset_id, max_rows=max_rows)
    n, k = df.shape
    issues: list[dict] = []

    for col in df.columns:
        series = df[col]
        miss = float(series.isna().mean())
        if miss > 0.05:
            issues.append(_issue(
                "warning", "missing", f"{miss * 100:.0f}% of “{col}” is missing",
                column=col, hint="Impute, or confirm missingness is unrelated to the outcome."))
        if series.dropna().nunique() <= 1:
            issues.append(_issue(
                "info", "constant", f"“{col}” takes a single value",
                column=col, hint="Drop it — it carries no information."))

    numeric = df.select_dtypes(include=[np.number])
    if numeric.shape[1] >= 2:
        corr = numeric.corr().abs()
        cols = list(corr.columns)
        for i in range(len(cols)):
            for j in range(i + 1, len(cols)):
                value = corr.iloc[i, j]
                if pd.notna(value) and value >= 0.9:
                    issues.append(_issue(
                        "warning", "collinear",
                        f"“{cols[i]}” and “{cols[j]}” are highly correlated (|r| = {value:.2f})",
                        columns=[cols[i], cols[j]],
                        hint="Collinearity inflates standard errors — drop or combine one."))
        for col in cols:
            s = numeric[col].dropna()
            if len(s) >= 8 and abs(float(s.skew())) > 2:
                issues.append(_issue(
                    "info", "skew", f"“{col}” is highly skewed (skewness {float(s.skew()):.1f})",
                    column=col, hint="Consider a transformation or a non-parametric method."))

    for col in df.columns:
        try:
            vc = df[col].value_counts(dropna=True)
        except Exception:
            continue
        if 2 <= len(vc) <= 10:
            tiny = vc[vc < 5]
            if len(tiny):
                issues.append(_issue(
                    "info", "small_groups",
                    f"“{col}” has {len(tiny)} category(ies) with fewer than 5 rows",
                    column=col, hint="Small cells weaken tests and CIs."))

    return {
        "dataset_id": dataset_id,
        "rows": int(n),
        "cols": int(k),
        "issues": issues,
        "n_issues": len(issues),
    }
