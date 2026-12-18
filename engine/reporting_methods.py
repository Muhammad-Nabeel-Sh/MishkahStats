"""Reporting / publication table result assembly.

Turns the R reporting actions (`engine/r_scripts/reporting.R`, built on
gtsummary) into result blocks and provides the export channel used by the
Reporting page.
"""

from __future__ import annotations

from typing import Any

from results import format_p_value, info, result, table

ACTION_TITLES = {
    "summary_table": "Table 1 — Baseline Characteristics",
    "cross_table": "Cross-tabulation",
    "continuous_table": "Continuous Outcome by Group",
    "univariate_regression": "Univariate Regression (screening)",
    "regression_table": "Regression Table",
    "survival_table": "Survival Summary",
}

GRID_ACTIONS = set(ACTION_TITLES)

CITATIONS = {
    "gtsummary": "Sjoberg DD, Whiting K, Curry M, Lavery JA, Larmarange J. Reproducible summary tables with the gtsummary package. R J. 2021;13(1):570-580.",
    "officer": "Gohel D. officer: Manipulation of Microsoft Word and PowerPoint documents. R package.",
    "survival": "Therneau TM, Grambsch PM. Modeling Survival Data. Springer; 2000.",
}


def _cell(v: Any) -> str:
    if v is None:
        return "—"
    return str(v)


def _row_values(row: Any, cols: list[str]) -> list[Any]:
    """Normalize a serialized row to a positional list (jsonlite may emit an
    object when every cell is a length-1 scalar)."""
    if isinstance(row, dict):
        if all(c in row for c in cols):
            return [row.get(c) for c in cols]
        return list(row.values())
    if isinstance(row, list):
        return row
    return [row]


def _p_cell(v: Any) -> Any:
    try:
        return format_p_value(float(v))
    except (TypeError, ValueError):
        return _cell(v) if v not in (None, "") else ""


_TEST_NAMES = {
    "t.test": "Welch's t-test",
    "oneway.test": "Welch's one-way ANOVA",
    "aov": "one-way ANOVA",
    "wilcox.test": "Wilcoxon rank-sum test",
    "kruskal.test": "Kruskal-Wallis test",
    "chisq.test": "Pearson's chi-squared test",
    "chisq.test.no.correct": "Pearson's chi-squared test",
    "fisher.test": "Fisher's exact test",
}


def _tests_note(tests_used: Any) -> str:
    """'p: Age, Score: Kruskal-Wallis test; Sex: Pearson's chi-squared test.'"""
    if isinstance(tests_used, dict):
        tests_used = [tests_used]
    by_test: dict[str, list[str]] = {}
    for item in tests_used or []:
        if not isinstance(item, dict) or not item.get("test"):
            continue
        name = item["test"]
        name = name[0] if isinstance(name, list) else name
        label = item.get("label")
        label = label[0] if isinstance(label, list) else label
        by_test.setdefault(_TEST_NAMES.get(str(name), str(name)), []).append(str(label))
    if not by_test:
        return ""
    return " p-values: " + "; ".join(f"{', '.join(v)}: {k}" for k, v in by_test.items()) + "."


def _grid_block(action: str, r: dict[str, Any]) -> dict[str, Any]:
    cols = [str(c) for c in r.get("columns", [])]
    is_p = [c.strip().lower() in ("p-value", "p", "q-value", "q") for c in cols]
    rows = [[(_p_cell(v) if is_p[i] else _cell(v)) for i, v in enumerate(_row_values(raw, cols))]
            for raw in r.get("rows", [])]
    columns = [{"name": c, "type": "str"} for c in cols]

    footnote = None
    if action == "summary_table":
        footnote = f"n = {r.get('n')}."
        if r.get("stratified"):
            footnote += " Stratified comparison with p-values." + _tests_note(r.get("tests_used"))
    elif action == "regression_table":
        footnote = f"{r.get('model_type')} model · n = {r.get('n')}."
    elif action == "continuous_table":
        footnote = "Mean (SD) by group." + (f" p from the {r.get('test_used')}." if r.get("test_used") else "")
    elif action == "survival_table":
        footnote = "Kaplan-Meier survival probability at the reported time(s)."

    return table(ACTION_TITLES.get(action, "Table"), columns, rows, footnote=footnote)


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
    title = params.get("title") or ACTION_TITLES.get(action, f"R: {action}")
    citations = [CITATIONS["gtsummary"], CITATIONS["officer"]]
    if action in GRID_ACTIONS:
        blocks = [_grid_block(action, r)]
        if action in ("regression_table", "univariate_regression"):
            citations.append(CITATIONS["survival"])
    else:
        blocks = [info(f"R action '{action}' completed.")]
    return result(f"r_{action}", title, blocks, citations=citations)


__all__ = ["assemble", "ACTION_TITLES"]
