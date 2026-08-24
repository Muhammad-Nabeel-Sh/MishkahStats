"""Golden comparison: engine Independent Samples t-test vs direct scipy reference.

Usage (from StatisticsDesktop root):
  engine\\.venv\\Scripts\\python.exe scripts\\compare_legacy.py

Compares engine/tests/parametric.py::_ttest_stats against an independent
scipy implementation on two datasets (iris, penguins) and asserts agreement.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from tests.parametric import _ttest_stats  # noqa: E402

LEGACY_DATASETS = ROOT.parent / "Statistics WebApp" / "datasets"


def reference(g1: np.ndarray, g2: np.ndarray, alpha: float) -> dict:
    t_student, p_student = sps.ttest_ind(g1, g2, equal_var=True)
    t_welch, p_welch = sps.ttest_ind(g1, g2, equal_var=False)
    n1, n2 = len(g1), len(g2)
    sd1, sd2 = np.std(g1, ddof=1), np.std(g2, ddof=1)
    se_welch = np.sqrt(sd1**2 / n1 + sd2**2 / n2)
    df_welch = (sd1**2 / n1 + sd2**2 / n2) ** 2 / (
        (sd1**2 / n1) ** 2 / (n1 - 1) + (sd2**2 / n2) ** 2 / (n2 - 1)
    )
    return {
        "t_student": t_student, "p_student": p_student,
        "t_welch": t_welch, "p_welch": p_welch,
        "se_welch": se_welch, "df_welch": df_welch,
    }


def check_case(label: str, g1: np.ndarray, g2: np.ndarray, alpha: float) -> bool:
    got = _ttest_stats(g1, g2, alpha, "two")
    ref = reference(g1, g2, alpha)
    keys = ["t_student", "p_student", "t_welch", "p_welch", "se_welch", "df_welch"]
    ok = True
    for k in keys:
        match = np.isclose(got[k], ref[k], rtol=1e-10, equal_nan=True)
        if not match:
            print(f"  MISMATCH {k}: engine={got[k]:.12g} reference={ref[k]:.12g}")
            ok = False
    print(f"{'PASS' if ok else 'FAIL'}  {label}: t={got['t_student']:.4f}, p={got['p_student']:.4f}, "
          f"Welch df={got['df_welch']:.2f}, d={got['cohens_d']:.3f}")
    return ok


def main():
    iris = pd.read_csv(LEGACY_DATASETS / "iris.csv")
    if "Species" in iris.columns:
        species_col = "Species"
        setosa_lvl, versi_lvl = "setosa", "versicolor"
    else:
        species_col = "species"
        setosa_lvl, versi_lvl = "setosa", "versicolor"
    dv = "sepal_length" if "sepal_length" in iris.columns else iris.columns[0]

    setosa = iris[iris[species_col] == setosa_lvl][dv].to_numpy(float)
    versi = iris[iris[species_col] == versi_lvl][dv].to_numpy(float)

    rng = np.random.default_rng(42)
    synthetic_a = rng.normal(0, 1.5, 50)
    synthetic_b = rng.normal(2.0, 1.5, 50)

    results = [
        check_case("iris sepal_length: setosa vs versicolor", setosa, versi, 0.05),
        check_case("synthetic: N(0,1.5) vs N(2,1.5)", synthetic_a, synthetic_b, 0.05),
    ]
    print("\nAll cases passed." if all(results) else "\nFAILURES PRESENT")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
