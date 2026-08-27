"""Golden comparisons: Phase 5 - Factor Analysis.

Validates the ported factor-analysis compute (engine/tests/factor.py) against
independent numpy/scipy references and against the normalized result contract.

Usage:
  engine\\.venv\\Scripts\\python.exe scripts\\compare_factor.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from tests.factor import (  # noqa: E402
    _bartlett_sphericity,
    _kmo,
    _parallel_analysis,
    _promax,
    _varimax,
    factor_analysis,
    _cronbach,
)

PASS = 0
FAIL = 0


def check(name: str, cond: bool):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  [PASS] {name}")
    else:
        FAIL += 1
        print(f"  [FAIL] {name}")


rng = np.random.default_rng(7)
n = 120
p = 6
# true 2-factor structure with clean clustering
L = np.zeros((p, 2))
L[:3, 0] = [0.8, 0.7, 0.75]
L[3:, 1] = [0.8, 0.7, 0.75]
F = rng.normal(0, 1, (n, 2))
X = F @ L.T + rng.normal(0, 0.4, (n, p))
cols = [f"Var_{i+1}" for i in range(p)]
df = pd.DataFrame(X, columns=cols)

corr = np.corrcoef(df.T)

print("== KMO / Bartlett ==")
kmo_total, kmo_per = _kmo(corr)
check("KMO in (0, 1]", 0 < kmo_total <= 1)
check("KMO per-variable same length", len(kmo_per) == p)

chi2, df_bt, pval = _bartlett_sphericity(corr, n)
det = np.linalg.det(corr)
chi_ref = -((n - 1) - (2 * p + 5) / 6) * np.log(det)
check(f"Bartlett chi2 matches reference ({chi2:.4f} vs {chi_ref:.4f})",
      np.isclose(chi2, chi_ref))
check("Bartlett df = p(p-1)/2", df_bt == p * (p - 1) // 2)
check("Bartlett pval from chi2 cdf",
      np.isclose(pval, 1 - sps.chi2.cdf(chi_ref, df_bt)))

print("== Parallel analysis ==")
obs, sm, s95 = _parallel_analysis(corr, n, n_sim=50, seed=42)
eig_ref = np.linalg.eigh(corr)[0][::-1]
check("Observed eigenvalues match", np.allclose(obs, eig_ref))
check("Sim length == n_sim rows, p cols", sm.shape == (p,) and s95.shape == (p,))

print("== PCA loadings ==")
res_pca = factor_analysis(df=df, dataset_id="t", variables=cols, method="Principal Component Analysis (PCA)",
                          criterion="Eigenvalue > 1 (Kaiser)", n_factors=2,
                          rotation="None", suppress=False, group=None,
                          show_biplot=False, alpha=0.05)
block_types = [b["type"] for b in res_pca["blocks"]]
for need in ["figure", "table", "text"]:
    check(f"PCA result has {need} blocks", need in block_types)
check("PCA result has syntax", "FACTOR" in res_pca["syntax"])

print("== PAF path (fallback-free on well-conditioned matrix) ==")
res_paf = factor_analysis(df=df, dataset_id="t", variables=cols, method="Principal Axis Factoring (PAF)",
                          criterion="Scree Plot + Parallel Analysis", n_factors=2,
                          rotation="Promax (Oblique)", suppress=True, group=None,
                          show_biplot=True, alpha=0.05)
check("PAF completes without error",
      not any(b["type"] == "error" for b in res_paf["blocks"]))

print("== Fixed number criterion honored ==")
res_fixed = factor_analysis(df=df, dataset_id="t", variables=cols, method="Principal Component Analysis (PCA)",
                            criterion="Fixed Number", n_factors=2, rotation="Varimax (Orthogonal)",
                            suppress=True, group=None, show_biplot=True, alpha=0.05)
load_table = next(b for b in res_fixed["blocks"]
                  if b["type"] == "table" and "Loading Matrix" in b["title"])
check("Fixed number uses 2 factor columns", len(load_table["columns"]) - 1 == 2)

print("== Cronbach ==")
alpha, ir, ad = _cronbach(X)
# all-positive correlations under the clean structure
check("alpha in [-1,1]", -1 <= alpha <= 1)
check("item-rest length == p", len(ir) == p and len(ad) == p)

print("== Error handling ==")
try:
    factor_analysis(df=df, dataset_id="t", variables=cols[:2],
                    method="Principal Component Analysis (PCA)", criterion="Eigenvalue > 1 (Kaiser)",
                    n_factors=2, rotation="None", suppress=True, group=None, show_biplot=True, alpha=0.05)
    check("rejects <3 variables", False)
except ValueError:
    check("rejects <3 variables", True)

zvar = df.copy()
zvar["const"] = 5.0
try:
    factor_analysis(df=zvar, dataset_id="t", variables=cols + ["const"],
                    method="Principal Component Analysis (PCA)", criterion="Eigenvalue > 1 (Kaiser)",
                    n_factors=2, rotation="None", suppress=True, group=None, show_biplot=True, alpha=0.05)
    check("rejects zero-variance column", False)
except ValueError:
    check("rejects zero-variance column", True)

print(f"\n=== {PASS} passed, {FAIL} failed ===")
sys.exit(1 if FAIL else 0)
