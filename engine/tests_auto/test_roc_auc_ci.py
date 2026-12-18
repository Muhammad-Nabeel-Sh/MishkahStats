"""ROC Curve Analysis reports the AUC with a DeLong confidence interval.

ROC Criterion Analysis sent users to ROC Curve Analysis "for the AUC with its
CI", which it did not give. Reference: pROC 1.18 ci.auc(method = "delong") on
pima_diabetes (glucose predicting outcome): AUC 0.78813060, SE 0.01710701,
95% CI 0.75460148 to 0.82165972, 90% CI 0.75999207 to 0.81626912.
"""

from pathlib import Path

import pandas as pd
import pytest

from tests.misc import roc_curve

PIMA = Path(__file__).resolve().parents[1] / "data" / "datasets" / "pima_diabetes.csv"


def _rows(res):
    t = next(b for b in res["blocks"] if b.get("type") == "table")
    return {r[0]: r[1] for r in t["data"]}


@pytest.mark.parametrize("alpha, lo, hi, label", [
    (0.05, 0.75460148, 0.82165972, "95% CI (DeLong)"),
    (0.10, 0.75999207, 0.81626912, "90% CI (DeLong)"),
])
def test_auc_delong_ci_matches_proc(alpha, lo, hi, label):
    df = pd.read_csv(PIMA)
    rows = _rows(roc_curve(df, "pima", dv="outcome", score="glucose", alpha=alpha))
    assert float(rows["AUC"]) == pytest.approx(0.78813060, abs=1e-7)
    assert float(rows["SE (DeLong)"]) == pytest.approx(0.01710701, abs=1e-7)
    got = [float(x) for x in rows[label].strip("[]").split(",")]
    assert got == pytest.approx([lo, hi], abs=1e-4)

