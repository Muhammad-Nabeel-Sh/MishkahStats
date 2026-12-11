"""Regression tests for the statistical audit's catalog and text findings (T-01 to T-18, D-10)."""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ENGINE = Path(__file__).resolve().parents[1]


def _details():
    from finder import EFFECTIVE_DETAILS
    return EFFECTIVE_DETAILS


def _text(entry) -> str:
    return " ".join(v for v in entry.values() if isinstance(v, str))


def test_no_untranslated_cjk_in_shipped_content():
    cjk = re.compile(r"[㐀-鿿]")
    for rel in ("registry_details.py", "registry_details_legacy.py", "data/test_definitions.json",
                "data/study_designs.json", "data/outcome_measures.json"):
        assert not cjk.search((ENGINE / rel).read_text(encoding="utf-8")), rel


def test_repeated_measures_formula_removes_subject_variance():
    f = _details()["repeated_measures_anova"]["formula"]
    assert "SS_{subjects}" in f and "(n - 1)(k - 1)" in f
    assert "df_{error} = N - k" not in f


def test_formula_corrections():
    d = _details()
    assert "\\sum_{j=t+1}^{n}" in d["pettitt"]["formula"] and "\\min" in d["pettitt"]["formula"]
    assert "(1-\\alpha/2)" in d["bootstrap_ci"]["formula"]
    assert "Huynh-Feldt" in d["mauchly_sphericity"]["decision_rules"]
    assert "C_{crit}" in d["cochran_c"]["decision_rules"]
    assert "4J" in _text(d["jonckheere_terpstra"])
    assert "beta_{1j}" not in d["ordinal_logistic"]["formula"]
    assert "absolute deviations from the median" not in _text(d["f_test_variances"])
    assert "not the MCID" in d["sem_mdc"]["decision_rules"]
    assert "nested models" not in _text(d["likelihood_ratio"])
    assert "assumes that the hazard rates are proportional" not in _text(d["log_rank"])


def test_cohens_kappa_ci_and_test_match_desctools_and_irr():
    from tests.agreement import cohens_kappa

    rng = np.random.default_rng(3)
    a = rng.integers(0, 3, 60)
    b = np.where(rng.random(60) < 0.7, a, rng.integers(0, 3, 60))
    res = cohens_kappa(pd.DataFrame({"a": a, "b": b}), "d", "a", "b")
    rows = {r[0]: r[1] for r in res["blocks"][0]["data"]}
    # DescTools::CohenKappa(conf.level = .95): 0.6729559748 [0.5171029389, 0.8288090108]
    assert rows["κ"] == pytest.approx(0.6729559748, abs=1e-9)
    assert rows["95% CI"][0] == pytest.approx(0.5171029389, abs=1e-9)
    assert rows["95% CI"][1] == pytest.approx(0.8288090108, abs=1e-9)
    # irr::kappa2: z = 7.374206965, p = 1.654232307e-13
    assert rows["z (H₀: κ = 0)"] == pytest.approx(7.374206965, abs=1e-8)
    assert rows["p-value"] == pytest.approx(1.654232307e-13, rel=1e-3)


def test_factorial_widget_uses_marginal_means():
    from study_designs import _compute_factorial_2x2

    m = {x["label"]: float(x["value"]) for x in _compute_factorial_2x2({})["measures"]}
    assert m["Main Effect A"] == pytest.approx(12.5)
    assert m["A x B Interaction"] == pytest.approx(5.0)
    om = json.loads((ENGINE / "data/outcome_measures.json").read_text(encoding="utf-8"))
    assert not any("dfrac{1}{2}" in f for f in om["Factorial Design"]["formulas"])


def test_screening_population_false_positive_share_is_labelled():
    from study_designs import _compute_screening

    labels = [x["label"] for x in _compute_screening({})["measures"]]
    assert "False Positive Rate" not in labels
    assert "False positives (share screened)" in labels


def test_wilcoxon_banner_names_the_pseudo_median():
    from tests.nonparametric import one_sample_wilcoxon

    x = np.random.default_rng(0).exponential(1, 40) + 1
    res = one_sample_wilcoxon(pd.DataFrame({"x": x}), "d", "x", mu=0)
    text = " ".join(b.get("content", "") for b in res["blocks"] if b.get("type") == "success")
    assert "pseudo-median" in text
