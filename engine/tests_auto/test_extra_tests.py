"""ADDITIONS_BACKLOG §1 small items: each new number against R or an independent library.

R reference values were computed with the bundled R (nortest 1.0-4, irr, irrCAC,
DescTools) on the data written out below.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

import r_bridge
from analyzer import TEST_REGISTRY
from extra_tests_methods import (
    conger_kappa_stat,
    cramer_von_mises_stat,
    g_independence_stat,
    kendall_w_stat,
    shapiro_francia_stat,
)

X = [2.1, 3.4, 1.9, 5.6, 4.4, 3.3, 2.8, 7.9, 3.1, 4.0, 2.2, 6.5, 3.7, 2.9, 4.8, 3.0, 9.4, 2.5, 3.9, 4.1]
RANKS = np.array([[1, 2, 1, 3], [2, 1, 3, 3], [3, 3, 2, 1], [4, 5, 4, 4],
                  [5, 4, 6, 5], [6, 6, 5, 7], [7, 8, 7, 6], [8, 7, 8, 8]], dtype=float)
RATERS = np.array([list("aabcbaccbaab"), list("abbcbacbbacb"), list("aabccaccaaab")]).T


def _rows(res):
    return {row[0]: row[1] for b in res["blocks"] if b.get("type") == "table" for row in b["data"]}


def test_shapiro_francia_matches_nortest():
    w, p = shapiro_francia_stat(X)  # nortest::sf.test(x)
    assert w == pytest.approx(0.8550760088, abs=1e-9)
    assert p == pytest.approx(0.0082847189, abs=1e-9)
    rows = _rows(TEST_REGISTRY["shapiro_francia"]["run"](pd.DataFrame({"x": X}), "d", dv="x"))
    assert float(rows["W′"]) == pytest.approx(0.8550760088, abs=1e-9)


def test_cramer_von_mises_matches_nortest():
    w, p = cramer_von_mises_stat(X)  # nortest::cvm.test(x)
    assert w == pytest.approx(0.1689441404, abs=1e-9)
    assert p == pytest.approx(0.0118691126, abs=1e-9)
    rows = _rows(TEST_REGISTRY["cramer_von_mises"]["run"](pd.DataFrame({"x": X}), "d", dv="x"))
    assert float(rows["p-value"]) == pytest.approx(0.0118691126, abs=1e-9)


def test_kendall_w_matches_irr_with_ties():
    r = kendall_w_stat(RANKS)  # irr::kendall(r, correct = TRUE)
    assert r["w"] == pytest.approx(0.9156716418, abs=1e-9)
    assert r["chi2"] == pytest.approx(25.6388059701, abs=1e-8)
    assert r["p"] == pytest.approx(0.0005842412, abs=1e-9)
    frame = pd.DataFrame(RANKS, columns=list("abcd"))
    rows = _rows(TEST_REGISTRY["kendalls_w"]["run"](frame, "d", variables=list("abcd")))
    assert float(rows["W (tie-corrected)"]) == pytest.approx(0.9156716418, abs=1e-9)


def test_kendall_w_mean_spearman_identity():
    rng = np.random.default_rng(3)
    m = rng.normal(size=(15, 4)).argsort(axis=0).astype(float)  # no ties
    from scipy.stats import spearmanr

    rho = spearmanr(m).statistic
    mean_rho = rho[np.triu_indices(4, 1)].mean()
    assert (4 * kendall_w_stat(m)["w"] - 1) / 3 == pytest.approx(mean_rho, abs=1e-12)


def test_conger_kappa_matches_irrcac():
    r = conger_kappa_stat(RATERS)  # irrCAC::conger.kappa.raw(m)
    assert r["pa"] == pytest.approx(0.7222222, abs=1e-7)
    assert r["pe"] == pytest.approx(0.3240741, abs=1e-7)
    assert r["kappa"] == pytest.approx(0.58904, abs=5e-6)
    assert r["se"] == pytest.approx(0.13989, abs=5e-6)
    assert (r["lo"], r["hi"]) == pytest.approx((0.281, 0.897), abs=5e-4)
    frame = pd.DataFrame(RATERS, columns=["r1", "r2", "r3"])
    rows = _rows(TEST_REGISTRY["conger_kappa"]["run"](frame, "d", variables=["r1", "r2", "r3"]))
    assert float(rows["Conger's κ"]) == pytest.approx(0.58904, abs=5e-6)


def test_conger_equals_cohen_for_two_raters():
    from sklearn.metrics import cohen_kappa_score

    two = RATERS[:, :2]
    assert conger_kappa_stat(two)["kappa"] == pytest.approx(cohen_kappa_score(two[:, 0], two[:, 1]), abs=1e-12)


def test_g_test_independence_matches_desctools_and_scipy():
    from scipy.stats import chi2_contingency

    t = np.array([[12, 7, 14], [5, 9, 3]], dtype=float)
    r = g_independence_stat(t)
    assert r["g"] == pytest.approx(5.7324034399, abs=1e-9)        # DescTools::GTest(t)
    assert r["p"] == pytest.approx(0.0569146945, abs=1e-9)
    assert r["g_williams"] == pytest.approx(5.4796453192, abs=1e-9)  # correct = "williams"
    assert r["p_williams"] == pytest.approx(0.0645817988, abs=1e-9)
    g, p, *_ = chi2_contingency(t, correction=False, lambda_="log-likelihood")
    assert r["g"] == pytest.approx(g) and r["p"] == pytest.approx(p)
    frame = pd.DataFrame([(f"r{i}", f"c{j}") for i in range(2) for j in range(3) for _ in range(int(t[i, j]))],
                         columns=["row", "col"])
    rows = _rows(TEST_REGISTRY["g_test_independence"]["run"](frame, "d", col1="row", col2="col"))
    assert float(rows["G"]) == pytest.approx(5.7324034399, abs=1e-9)
    assert float(rows["p (Williams-corrected)"]) == pytest.approx(0.0645817988, abs=1e-9)


@pytest.mark.parametrize("tid,params", [
    ("shapiro_francia", {"dv": "x"}),
    ("cramer_von_mises", {"dv": "x"}),
    ("kendalls_w", {"variables": ["r1", "r2", "r3", "r4"]}),
    ("conger_kappa", {"variables": ["c1", "c2", "c3"]}),
    ("g_test_independence", {"col1": "c1", "col2": "grp"}),
])
def test_new_analyses_run_from_the_registry(tid, params):
    df = pd.DataFrame({"x": X[:12], "r1": RANKS[:, 0].tolist() + [9] * 4, "r2": RANKS[:, 1].tolist() + [9] * 4,
                       "r3": RANKS[:, 2].tolist() + [9] * 4, "r4": RANKS[:, 3].tolist() + [9] * 4,
                       "c1": RATERS[:, 0], "c2": RATERS[:, 1], "c3": RATERS[:, 2],
                       "grp": list("xyxyxyxyxyxy")})
    entry = TEST_REGISTRY[tid]
    assert entry["kind"] == "dataset"
    out = entry["run"](df, "d", **params)
    assert out["test_id"] == tid and out.get("steps") and out["title"] != "Error"


def test_new_analyses_report_errors_not_crashes():
    df = pd.DataFrame({"x": [1.0, 2.0, 3.0]})
    for tid, params in [("shapiro_francia", {"dv": "x"}), ("cramer_von_mises", {"dv": "nope"}),
                        ("kendalls_w", {"variables": ["x"]}), ("g_test_independence", {"col1": "x", "col2": "x"})]:
        out = TEST_REGISTRY[tid]["run"](df, "d", **params)
        assert out["title"] == "Error", tid


def test_cohens_kappa_reports_pabak():
    from tests.agreement import cohens_kappa

    a = ["y"] * 40 + ["n"] * 4 + ["y"] * 3 + ["n"] * 3
    b = ["y"] * 40 + ["y"] * 4 + ["n"] * 3 + ["n"] * 3
    rows = _rows(cohens_kappa(pd.DataFrame({"a": a, "b": b}), "d", "a", "b"))
    po = 43 / 50
    assert float(rows["PABAK (prevalence- and bias-adjusted κ)"]) == pytest.approx(2 * po - 1, abs=1e-4)


def _cochran_frame():
    rng = np.random.default_rng(9)
    n = 40
    return pd.DataFrame({"A": rng.binomial(1, 0.8, n), "B": rng.binomial(1, 0.5, n),
                         "C": rng.binomial(1, 0.3, n)})


def test_cochran_posthoc_pairs_match_mcnemar_exact():
    from statsmodels.stats.contingency_tables import mcnemar
    from tests.categorical import cochrans_q

    df = _cochran_frame()
    out = cochrans_q(df, "d", ["A", "B", "C"])
    post = next(b for b in out["blocks"] if b.get("title", "").startswith("Post-hoc"))
    assert [r[0] for r in post["data"]] == ["A vs B", "A vs C", "B vs C"]
    for row, (i, j) in zip(post["data"], [("A", "B"), ("A", "C"), ("B", "C")]):
        tab = pd.crosstab(df[i], df[j]).reindex(index=[0, 1], columns=[0, 1], fill_value=0).to_numpy()
        assert (row[1], row[2]) == (tab[1, 0], tab[0, 1])
        assert float(row[4]) == pytest.approx(mcnemar(tab, exact=True).pvalue, rel=1e-6)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_cochran_posthoc_in_the_r_path():
    df = _cochran_frame()
    out = TEST_REGISTRY["cochrans_q"]["run"](df, "d", variables=["A", "B", "C"])
    post = next(b for b in out["blocks"] if b.get("title", "").startswith("Post-hoc"))
    from tests.categorical import cochran_pairs

    want = cochran_pairs(df.to_numpy())
    assert [(r[1], r[2]) for r in post["data"]] == [(p["b"], p["c"]) for p in want]
