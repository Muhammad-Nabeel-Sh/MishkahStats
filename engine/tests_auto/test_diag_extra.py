"""Tests for the diagnostic-accuracy extras domain.

Covers the R-backed partial AUC + Youden index (``pROC``) and the Python-only
NRI/IDI and Fagan nomogram analyses.
"""

import numpy as np
import pandas as pd
import pytest

import r_bridge


def _proc_available() -> bool:
    try:
        return "pROC" in r_bridge.r_packages_installed()
    except Exception:
        return False


def _diag_df(seed: int = 7, n: int = 240) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    y = rng.binomial(1, 0.45, n)
    marker = rng.normal(y * 1.1, 1.0, n)
    return pd.DataFrame({"outcome": y, "marker": marker})


def _risk_df(seed: int = 11, n: int = 300) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    y = rng.binomial(1, 0.4, n)
    pred_old = np.clip(rng.normal(0.4, 0.15, n), 0.01, 0.99)
    pred_new = np.clip(pred_old + 0.25 * y + rng.normal(0.0, 0.05, n), 0.01, 0.99)
    return pd.DataFrame({"outcome": y, "pred_old": pred_old, "pred_new": pred_new})


def _cells(res, title_fragment):
    t = next(b for b in res["blocks"]
             if b.get("type") == "table" and title_fragment in b["title"])
    return {row[0]: row[1] for row in t["data"]}


def test_registered():
    from analyzer import TEST_REGISTRY

    for tid in ("r_partial_auc", "r_youden_index", "nri_idi", "fagan"):
        assert tid in TEST_REGISTRY, tid
        assert TEST_REGISTRY[tid]["group"] == "Prediction & Accuracy"
    assert TEST_REGISTRY["r_partial_auc"]["category"] == "ROC Analysis"
    assert TEST_REGISTRY["nri_idi"]["category"] == "Classification Metrics"


def test_detail_pages_present():
    from registry_details import REGISTRY_DETAILS

    for tid in ("r_partial_auc", "r_youden_index", "nri_idi", "fagan"):
        assert tid in REGISTRY_DETAILS, tid


def test_nri_idi_runs():
    from diag_methods import _nri_idi_run

    res = _nri_idi_run(_risk_df(), "x", outcome="outcome",
                       pred_old="pred_old", pred_new="pred_new")
    assert res["test_id"] == "nri_idi"
    assert res["blocks"] and res["steps"]
    cells = _cells(res, "Reclassification")
    # The new model is built to separate better, so NRI and IDI should be positive.
    assert float(cells["NRI (overall)"]) > 0
    assert float(cells["IDI"]) > 0


def test_fagan_runs():
    from diag_methods import _fagan_run

    res = _fagan_run(pd.DataFrame({"dummy": [1]}), "x", pretest=0.2,
                     lr_positive=5.0, lr_negative=0.2)
    assert res["test_id"] == "fagan"
    assert res["blocks"] and res["steps"]
    cells = _cells(res, "Fagan")
    pre = float(cells["Pre-test probability"])
    pos = float(cells["Post-test probability (positive)"])
    neg = float(cells["Post-test probability (negative)"])
    assert pos > pre > neg
    # Bayes in odds form: post odds = pre odds * LR.
    pre_odds = float(cells["Pre-test odds"])
    assert abs(float(cells["Post-test odds (positive)"]) - pre_odds * 5.0) < 1e-3


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _proc_available(), reason="pROC not installed")
def test_partial_auc():
    from analyzer import TEST_REGISTRY

    run = TEST_REGISTRY["r_partial_auc"]["run"]
    res = run(df=_diag_df(), dataset_id="ds", outcome="outcome", marker="marker",
              fpr_high=0.2, fpr_low=0.0)
    assert res["test_id"] == "r_partial_auc"
    assert res["blocks"] and res["steps"]
    cells = _cells(res, "Partial AUC")
    assert 0.0 <= float(cells["Partial AUC (corrected)"]) <= 1.0
    assert 0.0 <= float(cells["Full AUC"]) <= 1.0


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _proc_available(), reason="pROC not installed")
def test_youden_index():
    from analyzer import TEST_REGISTRY

    run = TEST_REGISTRY["r_youden_index"]["run"]
    res = run(df=_diag_df(), dataset_id="ds", outcome="outcome", marker="marker")
    assert res["test_id"] == "r_youden_index"
    assert res["blocks"] and res["steps"]
    cells = _cells(res, "Operating characteristics")
    j = float(cells["Youden's J (sens + spec − 1)"])
    sens = float(cells["Sensitivity"])
    spec = float(cells["Specificity"])
    assert abs(j - (sens + spec - 1.0)) < 1e-3
