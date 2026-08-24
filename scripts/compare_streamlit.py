"""Golden parity check: engine Independent Samples t-test vs the ACTUAL
Streamlit widget (features/widgets/parametric.py), with streamlit stubbed.

Runs the legacy widget render function headlessly, captures the tables it
would display, and compares formatted values against the engine port.

Usage (run with the LEGACY repo's python, which has streamlit installed):
  python scripts\\compare_streamlit.py
"""

from __future__ import annotations

import sys
from pathlib import Path

LEGACY = Path(r"D:\Projects\Statistics WebApp")
ENGINE = Path(__file__).resolve().parents[1] / "engine"

sys.path.insert(0, str(LEGACY))
sys.path.insert(0, str(ENGINE))

import numpy as np  # noqa: E402

# ----------------------------------------------------------------------
# Stub streamlit BEFORE importing features.widgets
# ----------------------------------------------------------------------
import streamlit as st  # noqa: E402

captured: dict = {"tables": [], "infos": [], "success": [], "warnings": []}


def _stub_table(df, *a, **k):
    captured["tables"].append(df)


st.table = _stub_table
st.info = lambda msg, *a, **k: captured["infos"].append(msg)
st.success = lambda msg, *a, **k: captured["success"].append(msg)
st.warning = lambda msg, *a, **k: captured["warnings"].append(msg)
st.error = lambda msg, *a, **k: None
st.write = lambda *a, **k: None
st.subheader = lambda *a, **k: None
st.divider = lambda *a, **k: None
st.plotly_chart = lambda *a, **k: None
st.caption = lambda *a, **k: None
st.markdown = lambda *a, **k: None
st.latex = lambda *a, **k: None
st.slider = lambda *a, **k: k.get("value", 50)

from features.widgets import render_test_widget  # noqa: E402
from tests.parametric import _ttest_stats  # noqa: E402
from results import format_p_value as engine_fmt_p  # noqa: E402

# ----------------------------------------------------------------------
# Run the legacy widget with dataset data (sliders bypassed via external_data)
# ----------------------------------------------------------------------
iris = np.genfromtxt(
    LEGACY / "datasets" / "iris.csv", delimiter=",", skip_header=1, dtype=None, encoding="utf-8"
)
names = np.genfromtxt(
    LEGACY / "datasets" / "iris.csv", delimiter=",", dtype=str, max_rows=1, encoding="utf-8"
)
sepal_idx = list(names).index("sepal_length")
species_idx = list(names).index("species")

iris_df = __import__("pandas").read_csv(LEGACY / "datasets" / "iris.csv")
species = iris_df["species"].astype(str).to_numpy()
sepal = iris_df["sepal_length"].to_numpy(dtype=float)
setosa = sepal[species == "setosa"]
versi = sepal[species == "versicolor"]

external = {
    "using_uploaded": True,
    "data": {
        "group1": setosa,
        "group2": versi,
        "group_names": ["setosa", "versicolor"],
    },
}

render_test_widget("Student's t-test (Independent)", external_data=external)

assert len(captured["tables"]) >= 2, f"expected 2 tables, got {len(captured['tables'])}"
summary, results = captured["tables"][0], captured["tables"][1]

# ----------------------------------------------------------------------
# Compare against engine
# ----------------------------------------------------------------------
s = _ttest_stats(setosa, versi, 0.05, "two")
failures = []

def check(label, engine_str, widget_str):
    ok = engine_str == widget_str
    if not ok:
        failures.append(f"{label}: engine={engine_str!r} widget={widget_str!r}")
    return ok

# Group Statistics table: columns Group, n, Mean, SD, SE Mean
summary_rows = summary.to_dict("records")
for row in summary_rows:
    gname = row["Group"]
    if gname == "setosa":
        check(f"{gname} n", f"{s['n1']:.0f}", str(row["n"]))
        check(f"{gname} Mean", f"{s['m1']:.3f}", row["Mean"])
        check(f"{gname} SD", f"{s['sd1']:.3f}", row["SD"])
        check(f"{gname} SE", f"{s['se1']:.3f}", row["SE Mean"])
    elif gname == "versicolor":
        check(f"{gname} n", f"{s['n2']:.0f}", str(row["n"]))
        check(f"{gname} Mean", f"{s['m2']:.3f}", row["Mean"])
        check(f"{gname} SD", f"{s['sd2']:.3f}", row["SD"])
        check(f"{gname} SE", f"{s['se2']:.3f}", row["SE Mean"])

# Test Results table: Metric + Student's + Welch's (formatted strings)
result_rows = results.to_dict("records")

expected = {
    "Difference (G1 - G2)": f"{s['m1'] - s['m2']:.4f}",
    "SE of Difference": f"{s['se_student']:.4f}",
    "t-statistic": f"{s['t_student']:.4f}",
    "df": f"{s['df_student']:.0f}",
    "p-value": engine_fmt_p(s["p_student"]),
    "95% CI Lower": f"{s['ci_low_student']:.4f}",
    "95% CI Upper": f"{s['ci_high_student']:.4f}",
}
expected_welch = {
    "SE of Difference": f"{s['se_welch']:.4f}",
    "t-statistic": f"{s['t_welch']:.4f}",
    "df": f"{s['df_welch']:.2f}",
    "p-value": engine_fmt_p(s["p_welch"]),
    "95% CI Lower": f"{s['ci_low_welch']:.4f}",
    "95% CI Upper": f"{s['ci_high_welch']:.4f}",
}

student_col = [c for c in results.columns if "Student" in c][0]
welch_col = [c for c in results.columns if "Welch" in c][0]
for row in result_rows:
    metric = row["Metric"]
    if metric in expected:
        check(f"{metric} (Student)", expected[metric], row[student_col])
    if metric in expected_welch:
        check(f"{metric} (Welch)", expected_welch[metric], row[welch_col])

print("Compared Group Statistics + Test Results tables (Student's and Welch's).")
if failures:
    print(f"\nFAIL: {len(failures)} mismatches")
    for f in failures:
        print("  ", f)
    sys.exit(1)
print("PASS: engine output matches the actual Streamlit widget for all values.")
