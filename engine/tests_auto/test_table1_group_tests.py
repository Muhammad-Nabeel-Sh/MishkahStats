"""Table 1 (r_summary_table) group tests with more than two groups.

Parametric used t.test and Non-parametric wilcox.test even with 4 groups, so
gtsummary left the continuous p-values blank, and Parametric still showed
median (Q1, Q3). Now Parametric shows mean (SD) with Welch's t-test (2 groups)
or Welch's one-way ANOVA (3+), Non-parametric uses Wilcoxon or Kruskal-Wallis,
and the footnote names the test for each row. References: pandas for the
summaries, statsmodels anova_oneway(use_var="unequal") for Welch's ANOVA and
scipy for Kruskal-Wallis, Welch's t and chi-squared.
"""

import pandas as pd
import pytest
from scipy import stats
from statsmodels.stats.oneway import anova_oneway

import r_bridge
from analyzer import analyze
from datasets import DatasetManager

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


@pytest.fixture(scope="module")
def dm(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("t1") / "data"))


def _table(res):
    t = next(b for b in res["blocks"] if b.get("type") == "table")
    return t, {r[0]: r[1:] for r in t["data"]}


def _groups(df, col):
    return [g[col].dropna().to_numpy() for _, g in df.groupby("group")]


def test_parametric_four_groups(dm):
    df = dm.get_df("clinical_example")
    res = analyze("r_summary_table", "clinical_example",
                  {"variables": ["age", "score", "sex"], "strata": "group",
                   "test": "parametric", "add_p": True}, dm)
    t, rows = _table(res)
    # Mean (SD) for continuous rows.
    a = df[df["group"] == "A"]["score"]
    assert rows["Outcome Score"][0] == f"{a.mean():.0f} ({a.std():.0f})"
    w = anova_oneway(_groups(df, "age"), use_var="unequal")
    assert float(rows["Age (years)"][-1]) == pytest.approx(w.pvalue, rel=1e-4)
    chi = stats.chi2_contingency(pd.crosstab(df["sex"], df["group"]), correction=False)
    assert float(rows["Sex"][-1]) == pytest.approx(chi.pvalue, rel=1e-4)
    assert "Welch" in t["footnote"] and "ANOVA" in t["footnote"]


def test_nonparametric_four_groups(dm):
    df = dm.get_df("clinical_example")
    res = analyze("r_summary_table", "clinical_example",
                  {"variables": ["age", "score"], "strata": "group",
                   "test": "nonparametric", "add_p": True}, dm)
    t, rows = _table(res)
    kw = stats.kruskal(*_groups(df, "age"))
    assert float(rows["Age (years)"][-1]) == pytest.approx(kw.pvalue, rel=1e-4)
    assert "Kruskal" in t["footnote"]


def test_parametric_two_groups_is_welch_t(dm):
    df = dm.get_df("clinical_example")
    res = analyze("r_summary_table", "clinical_example",
                  {"variables": ["age"], "strata": "sex",
                   "test": "parametric", "add_p": True}, dm)
    t, rows = _table(res)
    f, m = (df[df.sex == s]["age"].dropna() for s in ("F", "M"))
    ref = stats.ttest_ind(f, m, equal_var=False)
    assert float(rows["Age (years)"][-1]) == pytest.approx(ref.pvalue, rel=1e-4)
    assert rows["Age (years)"][0] == f"{f.mean():.0f} ({f.std():.0f})"


def test_continuous_table_row_is_named_after_the_variable(dm):
    df = dm.get_df("clinical_example")
    res = analyze("r_continuous_table", "clinical_example", {"outcome": "score", "by": "group"}, dm)
    t, rows = _table(res)
    assert "Outcome Score" in rows and "y" not in rows
    w = anova_oneway(_groups(df, "score"), use_var="unequal")
    assert float(rows["Outcome Score"][-1]) == pytest.approx(w.pvalue, rel=1e-4)
