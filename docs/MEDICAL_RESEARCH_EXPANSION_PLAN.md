# Medical/Scientific Research Expansion Plan

> **Status as of 2026-10-09: SUPERSEDED — retained as background.**
> Most of the "missing functions" catalogued here are now implemented through the
> R-integration phases, and the authoritative plans are
> `docs/R_INTEGRATION_ROADMAP.md` (R1–R6 done) and `docs/META_ANALYSIS_PLAN.md`.
> Specifically: **meta-analysis engine** ✅ (R1 + Meta tab), **survival full
> suite** ✅ (R2), **mixed-effects / GEE** ✅ (R4/R4.5), **psychometrics / SEM /
> IRT** ✅ (R5), **causal inference** ✅ (R6). Still open: **adaptive trial
> design** (R7), **bioinformatics**, and some **medical graphs**. Section 2 below
> is the historical gap inventory.

Scope assessment, missing-function inventory, and R integration strategy.

---

## 1. Current Coverage — What Exists

The app already covers a substantial statistical toolkit. Below is every implemented function organized by module.

### Parametric Tests (`engine/tests/parametric.py`)

| Function | Description |
|---|---|
| `independent_ttest` | Independent-samples t-test (Welch or pooled) with Cohen's d |
| `one_sample_ttest` | One-sample t-test |
| `paired_ttest` | Paired-samples t-test |
| `one_way_anova` | One-way ANOVA with eta-squared |
| `welch_ttest` | Welch's t-test (unequal variances) |
| `f_test_variances` | F-test for equality of two variances |
| `welch_anova` | Welch's ANOVA |
| `two_way_anova` | Two-way factorial ANOVA with interaction |
| `one_sample_z_test` | One-sample z-test |
| `ancova` | Analysis of covariance |
| `repeated_measures_anova` | One-way repeated measures ANOVA |
| `mixed_anova` | Mixed ANOVA (between + within) |
| `manova` | Multivariate analysis of variance |
| `tost_equivalence` | Two one-sided tests for equivalence |
| `yuen_ttest` | Yuen's robust t-test (trimmed means) |
| `hotelling_t2` | Hotelling's T-squared (two multivariate groups) |
| `prediction_interval` | Prediction interval for regression |

### Nonparametric Tests (`engine/tests/nonparametric.py`)

| Function | Description |
|---|---|
| `mann_whitney` | Mann-Whitney U test |
| `kruskal_wallis` | Kruskal-Wallis H test |
| `one_sample_wilcoxon` | One-sample Wilcoxon signed-rank |
| `sign_test_one_sample` | Sign test (one-sample) |
| `wilcoxon_paired` | Wilcoxon signed-rank (paired) |
| `sign_test_paired` | Sign test for paired samples |
| `friedman` | Friedman test |
| `moods_median` | Mood's median test |
| `permutation_manova` | Permutation-based MANOVA |
| `brunner_munzel` | Brunner-Munzel test |
| `two_sample_ks` | Two-sample Kolmogorov-Smirnov |
| `jonckheere_terpstra` | Jonckheere-Terpstra (ordered alternatives) |
| `page_test` | Page's test (ordered alternatives, related) |
| `mann_kendall` | Mann-Kendall trend test |
| `permutation_test` | General permutation test |

### Categorical / Proportion Tests (`engine/tests/categorical.py`)

| Function | Description |
|---|---|
| `one_sample_proportion` | One-sample proportion z-test |
| `binomial_test` | Exact binomial test |
| `multinomial_test` | Multinomial goodness-of-fit |
| `chi_square_gof` | Chi-square goodness-of-fit |
| `poisson_gof` | Poisson goodness-of-fit |
| `chi_square_2x2` | Chi-square for 2x2 table |
| `chi_square_independence` | Chi-square independence (r x c) |
| `mcnemar_test` | McNemar's test (paired binary) |
| `cochrans_q` | Cochran's Q test (k related binary) |
| `fisher_exact_test` | Fisher's exact test |
| `cmh_test` | Cochran-Mantel-Haenszel (stratified 2x2) |
| `two_sample_proportion` | Two-sample proportion z-test |
| `g_test_gof` | G-test (likelihood-ratio) |
| `barnard_exact_test` | Barnard's exact test |
| `boschloo_exact_test` | Boschloo's exact test |
| `stuart_maxwell` | Stuart-Maxwell (marginal homogeneity) |

### Regression (`engine/tests/regression.py`)

| Function | Description |
|---|---|
| `pearson_correlation` | Pearson correlation |
| `spearman_correlation` | Spearman correlation |
| `kendall_tau_b` | Kendall's tau-b |
| `point_biserial` | Point-biserial correlation |
| `logistic_regression` | Binary logistic regression |
| `simple_linear_regression` | Simple linear regression |
| `multiple_linear_regression` | Multiple linear regression |
| `multinomial_logistic` | Multinomial logistic regression |
| `ordinal_logistic` | Ordinal logistic (proportional odds) |
| `poisson_regression` | Poisson regression |
| `negative_binomial_regression` | Negative binomial regression |
| `cox_regression` | Cox proportional hazards |
| `hosmer_lemeshow` | Hosmer-Lemeshow goodness-of-fit |
| `polynomial_regression` | Polynomial regression |
| `calibration` | Calibration analysis for logistic regression |

### Agreement / Reliability (`engine/tests/agreement.py`)

| Function | Description |
|---|---|
| `gwets_ac1` | Gwet's AC1 inter-rater agreement |
| `krippendorff_alpha` | Krippendorff's alpha (multiple raters) |
| `icc` | Intraclass Correlation Coefficient (multiple types) |
| `cohens_kappa` | Cohen's kappa (two raters, nominal) |
| `fleiss_kappa` | Fleiss' kappa (multiple raters, nominal) |
| `weighted_kappa` | Weighted kappa (ordinal) |
| `bland_altman` | Bland-Altman analysis (method comparison) |
| `sem_mdc` | Standard Error of Measurement + Minimal Detectable Change |
| `intra_rater_reliability` | Intra-rater reliability (two measurements) |

### Survival Analysis (`engine/tests/misc.py`)

| Function | Description |
|---|---|
| `kaplan_meier` | Kaplan-Meier estimator with log-rank comparison |
| `log_rank` | Log-rank test |
| `parametric_survival` | Parametric survival (exponential, Weibull, log-normal, log-logistic) |

### Diagnostic Accuracy (`engine/tests/misc.py`)

| Function | Description |
|---|---|
| `sensitivity_specificity` | Sensitivity, specificity, PPV, NPV, prevalence, Youden's J |
| `roc_curve` | ROC curve with AUC |
| `likelihood_ratio` | Positive and negative likelihood ratios |

### Power / Sample Size (`engine/calculators/power.py`)

35+ study designs covered: one-sample mean, two-sample means, paired, proportions, ANOVA, correlation, regression, logistic, chi-square, Mann-Whitney, log-rank, Cox, equivalence/TOST, RM-ANOVA, two-way ANOVA, ROC AUC, kappa, cluster RCT, precision, pilot, Wilcoxon signed-rank, Kruskal-Wallis, Friedman, McNemar, Fisher, MANOVA, binomial, Monte Carlo simulation, non-inferiority, mixed ANOVA, polynomial regression, parametric survival, permutation test.

### Post-Hoc (`engine/tests/posthoc.py`)

Tukey HSD, Bonferroni, Sidak, Holm, Scheffe, Games-Howell, Dunn (independent); pairwise paired, Bonferroni, Sidak, Holm (repeated).

### Assumption Checking (`engine/tests/diagnostics.py`)

37 functions covering normality (Shapiro-Wilk, KS, Anderson-Darling, Jarque-Bera, D'Agostino), variance homogeneity (Levene, Bartlett, Fligner-Killeen, Brown-Forsythe, Cochran's C), regression diagnostics (Rainbow, Durbin-Watson, Breusch-Pagan, White, RESET, Breusch-Godfrey, Chow), outlier detection (Grubbs, Rosner, Mahalanobis, IQR, MCD), multicollinearity (VIF, condition index, tolerance), influence (Cook's distance, DFFITS, leverage, DFBETAS), time series (Ljung-Box, Von Neumann, KPSS, ADF, Pettitt), multivariate (Mardia, Bartlett sphericity, Mauchly sphericity).

### Graphs

- **Survival:** KM curve, Nelson-Aalen, hazard function, cumulative hazard, Cox PH, survival heatmap
- **Diagnostic:** ROC curve
- **Agreement:** Bland-Altman, kappa, ICC
- **Meta-analysis:** Forest plot, funnel plot, Galbraith plot, Baujat plot, leave-one-out
- **Post-hoc:** CI comparison, forest, CLD, significance heatmap, network, estimation, raincloud
- **Regression:** Linear, multiple, logistic, multinomial, ordinal, Poisson, residuals, polynomial, regularization path, growth curve
- **Correlation:** Scatter, heatmap, bubble, monotonic vs linear, scatterplot matrix, hexbin
- **Comparison:** Grouped bar, error bar, paired line, boxplot, violin, beeswarm, time series, pie, area, stacked bar, Sankey, Cleveland dot, Venn
- **Multivariate:** PCA biplot, MANOVA, cluster, 3D scatter, parallel coordinates, contour
- **Distribution:** Histogram, KDE, boxplot, violin, Q-Q, P-P, raincloud, stem-and-leaf, frequency polygon, polar density, PDF/CDF, Pareto, dot plot
- **Reporting:** CONSORT flow diagram, PRISMA flow diagram

---

## 2. Missing Functions for Medical/Scientific Research

### Tier 1 — Critical Gaps

#### 2.1 Meta-Analysis Engine

The graph shells exist (`engine/graphs/meta_analysis.py` — forest, funnel, Galbraith, Baujat, LOO) but there is **no computation engine**. This is the single most important gap. Medical researchers doing systematic reviews, Cochrane reviews, or evidence synthesis cannot use the app without this.

| Missing Function | What It Does | Medical Use Case |
|---|---|---|
| `meta_analysis_fixed_effect` | Fixed-effect pooling (inverse-variance, Mantel-Haenszel, Peto) | Homogeneous trial pools |
| `meta_analysis_random_effects` | Random-effects pooling (DerSimonian-Laird, REML, PM) | Most clinical meta-analyses |
| `meta_heterogeneity` | I², Q, tau², H², prediction interval | Quantifying between-study variability |
| `meta_subgroup` | Subgroup analysis + meta-regression | Which patient subgroups benefit |
| `meta_funnel_asymmetry` | Egger's test, Begg's test, trim-and-fill, p-curve | Publication bias detection |
| `meta_sensitivity` | Leave-one-out, influence, cumulative meta | Robustness of evidence |
| `meta_dose_response` | Nonlinear dose-response meta-analysis | Drug dose optimization |
| `meta_individual` | IPD meta-analysis | Gold standard synthesis |
| `meta_network` | Network meta-analysis (multiple treatments) | Comparing all treatments simultaneously |

**Current state:** `engine/study_designs.py` has `_compute_meta_forest` (data entry only). Graphs exist but have no computational backing.

**Recommendation:** Build in R using `metafor` (see Section 3).

#### 2.2 Survival Analysis — Full Suite

| Missing Function | What It Does | Medical Use Case |
|---|---|---|
| `cox_time_varying` | Cox with time-varying covariates | Drug effects changing over time |
| `competing_risks` | Fine-Gray, cause-specific hazards | Death vs relapse, multi-cause mortality |
| `accelerated_failure_time` | AFT models | Intuitive hazard ratios |
| `restricted_mean_survival` | RMST | Alternative when PH violated |
| `cox_residuals` | Schoenfeld, martingale, deviance | PH assumption checking |
| `time_dependent_roc` | Time-dependent AUC | Biomarker prediction at timepoints |
| `sample_size_survival` | Advanced trial design | Protocol writing |

**Current state:** `kaplan_meier`, `log_rank`, `parametric_survival`, `cox_regression` exist.

#### 2.3 Epidemiology Calculators

| Missing Function | What It Does | Medical Use Case |
|---|---|---|
| `relative_risk` | RR with CI | Cohort study effect measure |
| `attributable_risk` | AR and PAR | Public health burden |
| `number_needed_to_treat` | NNT with CI | Clinical decisions |
| `population_attributable_fraction` | PAF with CI | Modifiable risk factors |
| `screening_program_eval` | Full evaluation | Preventive medicine |
| `diagnostic_odds_ratio` | DOR with CI | Test accuracy summary |
| `froc_analysis` | Free-response ROC | Radiology, pathology |

**Current state:** Partial coverage in `sensitivity_specificity`, `tab_diagnostic_accuracy`, `explore_epidemiology`.

---

### Tier 2 — High Value

#### 2.4 Mixed Effects / GEE

| Missing Function | What It Does | Medical Use Case |
|---|---|---|
| `generalized_estimating_equations` | GEE | Multi-center trials, longitudinal |
| `linear_mixed_effects` | LMM with random slopes/intercepts | Growth curves, missing data |
| `generalized_linear_mixed` | GLMM | Multilevel binary/count outcomes |
| `frailty_model` | Cox with frailty | Clustered survival data |
| `marginal_structural_model` | MSM with IPTW | Time-varying confounding |

**Current state:** `mixed_anova` exists. No GEE, GLMM, or frailty.

#### 2.5 Psychometrics / Scale Development

| Missing Function | What It Does | Medical Use Case |
|---|---|---|
| `mcdonalds_omega` | Composite reliability | Better than Cronbach's alpha |
| `item_analysis` | Difficulty, discrimination, item-total | Questionnaire development |
| `test_retest_reliability` | Temporal stability | Scale validation |
| `differential_item_functioning` | DIF (MH, logistic regression) | Fairness across groups |
| `minimal_detectable_change` | MDC with CI | Clinical significance |
| `responsiveness` | SRM, RM, Cohen's d for change | Detecting meaningful change |

**Current state:** `factor_analysis` has alpha, omega, KMO, parallel analysis. `icc`, `sem_mdc` exist.

#### 2.6 Causal Inference / Observational Studies

| Missing Function | What It Does | Medical Use Case |
|---|---|---|
| `propensity_score_matching` | PSM with caliper | Confounding control |
| `propensity_score_weighting` | IPTW, SMR | Alternative to matching |
| `instrumental_variable` | IV / 2SLS | Unmeasured confounding |
| `mediation_analysis` | Causal mediation | Mechanism understanding |
| `difference_in_differences` | DiD | Policy/intervention evaluation |

**Current state:** None implemented.

---

### Tier 3 — Niche but Differentiating

#### 2.7 Adaptive Trial Design

| Missing Function | What It Does | Medical Use Case |
|---|---|---|
| `interim_analysis_group_sequential` | OBF, Pocock, Lan-DeMets | Early efficacy/futility monitoring |
| `sample_size_reestimate` | Internal pilot, promising zone | Adaptive sample size |
| `bayesian_adaptive` | Posterior predictive probability | Bayesian monitoring |
| `response_adaptive_randomization` | RAR | Ethical allocation |

**Current state:** `non_inferiority` and power calculator exist.

#### 2.8 Bioinformatics / Genomics

| Missing Function | What It Does | Medical Use Case |
|---|---|---|
| `differential_expression` | DESeq2-equivalent | RNA-seq |
| `gene_set_enrichment` | GSEA, ORA | Pathway interpretation |
| `survival_genomics` | High-dimensional Cox (LASSO, EN) | Biomarker discovery |

#### 2.9 Medical Graphs

| Missing Graph | Use Case |
|---|---|
| Calibration curve | Model validation |
| Decision curve analysis | Clinical utility |
| Waterfall plot | Oncology response |
| Swimmer plot | Duration of response |
| KM with risk table | Publication-quality survival |
| Subgroup forest plot | Meta-analysis subgroups |

---

## 3. R Integration Strategy

### 3.1 Why R Is Necessary

Meta-analysis is the cornerstone of evidence-based medicine. The tools researchers trust are:

- **`metafor`** — used in Cochrane reviews, FDA submissions, and virtually every published meta-analysis
- **`lavaan`** — standard for structural equation modeling in psychology and health sciences
- **`mirt`** — standard for item response theory in medical education and patient-reported outcomes

Building these in Python would produce an inferior tool that researchers would not trust. A systematic review author comparing this app's meta-analysis output to `metafor` output would find discrepancies, and that destroys credibility.

**The goal is not to avoid R. The goal is to make researchers rely on this app. That requires `metafor`.**

### 3.2 Which R Packages to Integrate

| Priority | R Package | Why | Python Gap |
|---|---|---|---|
| **Must-have** | `metafor` | Meta-analysis gold standard | No equivalent |
| **Must-have** | `meta` | Additional meta-analysis methods (netmeta, forest plots) | No equivalent |
| **High** | `lavaan` | SEM gold standard | `semopy` is buggy |
| **Medium** | `mirt` | IRT gold standard | No mature Python IRT |
| **Low** | `survival` | Some survival extensions | `lifelines` covers most |
| **Low** | `lme4` | Mixed effects | `statsmodels` covers most |

### 3.3 Integration Architecture

```
┌─────────────────────────────────────────────────────┐
│  Frontend (Svelte 5)                                │
│  - Calls POST /api/analyze or POST /api/r/compute   │
│  - Renders Plotly figures + result blocks            │
└──────────────────────┬──────────────────────────────┘
                       │ HTTP
┌──────────────────────▼──────────────────────────────┐
│  Engine (FastAPI)                                    │
│  - /api/analyze (Python tests, unchanged)           │
│  - /api/r/compute (R-backed tests, new)             │
│  - /api/r/health (R runtime check)                  │
│  - /api/r/packages (installed R packages)           │
└──────────────────────┬──────────────────────────────┘
                       │ subprocess
┌──────────────────────▼──────────────────────────────┐
│  R Bridge (engine/r_bridge.py)                      │
│  - Manages Rscript subprocess pool (2-4 processes)  │
│  - Serializes inputs → JSON                         │
│  - Deserializes outputs ← JSON                      │
│  - Timeout handling (30s default)                   │
│  - Error capture (stderr → user message)            │
└──────────────────────┬──────────────────────────────┘
                       │ Rscript subprocess
┌──────────────────────▼──────────────────────────────┐
│  R Runtime (bundled or system)                       │
│  - metafor, meta, lavaan, mirt                      │
│  - jsonlite for JSON I/O                            │
│  - Each R script is a self-contained JSON-in/JSON-out│
└─────────────────────────────────────────────────────┘
```

### 3.4 R Bridge Implementation

```python
# engine/r_bridge.py
"""R subprocess bridge for metafor, lavaan, mirt integration."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from pathlib import Path
from typing import Any

# Pool of Rscript processes to avoid startup overhead
_R_POOL_SIZE = 2
_r_executor = ThreadPoolExecutor(max_workers=_R_POOL_SIZE)


def _find_rscript() -> str:
    """Locate Rscript binary."""
    # Check bundled path first, then system PATH
    bundled = Path(__file__).parent.parent / "r" / "bin" / "Rscript"
    if bundled.exists():
        return str(bundled)
    # System PATH
    import shutil
    found = shutil.which("Rscript")
    if found:
        return found
    raise FileNotFoundError(
        "Rscript not found. Install R or place portable R in engine/r/"
    )


def compute_r(
    package: str,
    function: str,
    args: dict[str, Any],
    timeout: float = 30.0,
) -> dict[str, Any]:
    """
    Call an R function via subprocess, passing args as JSON, returning JSON.

    Parameters
    ----------
    package : str
        R package name (e.g., "metafor")
    function : str
        R function name (e.g., "rma")
    args : dict
        Arguments to pass as JSON
    timeout : float
        Seconds before killing the R process

    Returns
    -------
    dict
        Parsed JSON result from R

    Raises
    ------
    RuntimeError
        If R script fails or times out
    """
    r_script = f"""
library(jsonlite)
library({package})

args <- fromJSON('{json.dumps(json.dumps(args))}')

result <- tryCatch({{
    do.call({function}, args)
}}, error = function(e) {{
    list(error = conditionMessage(e))
}})

cat(toJSON(result, auto_unbox=TRUE, na="null"))
"""

    rscript = _find_rscript()

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".R", delete=False, dir=tempfile.gettempdir()
    ) as f:
        f.write(r_script)
        f.flush()
        tmp_path = f.name

    try:
        proc = subprocess.run(
            [rscript, tmp_path],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"R error: {proc.stderr[:2000]}")
        return json.loads(proc.stdout)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"R computation timed out after {timeout}s")
    finally:
        os.unlink(tmp_path)


def r_available() -> bool:
    """Check if R is available."""
    try:
        rscript = _find_rscript()
        proc = subprocess.run(
            [rscript, "-e", "cat('ok')"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        return proc.returncode == 0
    except Exception:
        return False


def r_packages_installed() -> dict[str, str]:
    """Return dict of installed R packages with versions."""
    try:
        rscript = _find_rscript()
        proc = subprocess.run(
            [rscript, "-e",
             "pkgs <- installed.packages(); "
             "cat(toJSON(setNames(pkgs[,'Version'], pkgs[,'Package'])))"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        return json.loads(proc.stdout) if proc.returncode == 0 else {}
    except Exception:
        return {}
```

### 3.5 R-Backed Meta-Analysis Module

```python
# engine/r_modules/meta_analysis.py
"""Meta-analysis via R's metafor package."""

from __future__ import annotations
from typing import Any
from engine.r_bridge import compute_r


def metafor_rma(
    yi: list[float],
    vi: list[float],
    method: str = "REML",
    model: str = "random",
    level: float = 95,
    **kwargs,
) -> dict[str, Any]:
    """
    Run metafor::rma() — the workhorse of meta-analysis.

    Parameters
    ----------
    yi : list[float]
        Effect sizes (log odds ratios, SMD, etc.)
    vi : list[float]
        Variances of effect sizes
    method : str
        Estimation method: "DL", "REML", "ML", "PM", "EB"
    model : str
        "fixed" or "random"
    level : float
        Confidence level (default 95)

    Returns
    -------
    dict with keys: beta, se, ci_lb, ci_ub, zval, pval,
                    QE, QEp, I2, tau2, sigma2, model, k
    """
    args = {
        "yi": yi,
        "vi": vi,
        "method": method,
        "level": level,
    }
    if model == "fixed":
        args["method"] = "FE"

    result = compute_r("metafor", "rma", args, timeout=30)

    if "error" in result:
        raise RuntimeError(f"metafor::rma failed: {result['error']}")

    return {
        "beta": result["beta"],
        "se": result["se"],
        "ci_lb": result["ci.lb"],
        "ci_ub": result["ci.ub"],
        "zval": result["zval"],
        "pval": result["pval"],
        "QE": result["QE"],
        "QEp": result["QEp"],
        "I2": result["I2"],
        "tau2": result["tau2"],
        "sigma2": result.get("sigma2", None),
        "k": result["k"],
        "method": method,
        "model": model,
    }


def metafor_funnel(yi: list[float], vi: list[float], **kwargs) -> dict[str, Any]:
    """Funnel plot data via metafor::funnel()."""
    return compute_r("metafor", "funnel",
                     {"yi": yi, "vi": vi, **kwargs}, timeout=15)


def metafor_egger(yi: list[float], vi: list[float], **kwargs) -> dict[str, Any]:
    """Egger's publication bias test via metafor::regtest()."""
    return compute_r("metafor", "regtest",
                     {"yi": yi, "vi": vi, "model": "lm", **kwargs}, timeout=15)


def metafor_trimfill(yi: list[float], vi: list[float], **kwargs) -> dict[str, Any]:
    """Trim-and-fill via metafor::trimfill()."""
    return compute_r("metafor", "trimfill",
                     {"yi": yi, "vi": vi, **kwargs}, timeout=15)


def metafor_leave1out(yi: list[float], vi: list[float], **kwargs) -> dict[str, Any]:
    """Leave-one-out sensitivity via metafor::leave1out()."""
    return compute_r("metafor", "leave1out",
                     {"yi": yi, "vi": vi, **kwargs}, timeout=15)


def metafor_subgroup(
    yi: list[float],
    vi: list[float],
    group: list[str],
    **kwargs,
) -> dict[str, Any]:
    """Subgroup meta-analysis via metafor::rma() with mods."""
    return compute_r("metafor", "rma",
                     {"yi": yi, "vi": vi, "mods": "~ factor(group)",
                      "group": group, **kwargs}, timeout=30)


def metafor_heterogeneity(yi: list[float], vi: list[float], **kwargs) -> dict[str, Any]:
    """Heterogeneity statistics via metafor::rma()."""
    result = compute_r("metafor", "rma",
                       {"yi": yi, "vi": vi, **kwargs}, timeout=15)
    return {
        "I2": result.get("I2"),
        "tau2": result.get("tau2"),
        "H2": result.get("H2"),
        "Q": result.get("QE"),
        "Q_pval": result.get("QEp"),
        "prediction_interval": result.get("pi", None),
    }
```

### 3.6 R-Backed SEM Module

```python
# engine/r_modules/sem.py
"""Structural equation modeling via R's lavaan package."""

from __future__ import annotations
from typing import Any
from engine.r_bridge import compute_r


def lavaan_sem(
    model_syntax: str,
    data: dict[str, list],
    estimator: str = "ML",
    **kwargs,
) -> dict[str, Any]:
    """
    Run lavaan::sem() for structural equation modeling.

    Parameters
    ----------
    model_syntax : str
        lavaan model syntax (e.g., "F1 =~ x1 + x2 + x3")
    data : dict[str, list]
        Column-oriented data
    estimator : str
        "ML", "WLSMV", "MLM", "MLR", etc.

    Returns
    -------
    dict with fit measures, parameter estimates, modification indices
    """
    args = {
        "model": model_syntax,
        "data": data,
        "estimator": estimator,
        "missing": "listwise",
    }
    result = compute_r("lavaan", "sem", args, timeout=60)

    if "error" in result:
        raise RuntimeError(f"lavaan::sem failed: {result['error']}")

    return {
        "fit": result.get("fit", {}),
        "parameters": result.get("parameters", {}),
        "modification_indices": result.get("modindices", {}),
    }


def lavaan_cfa(
    model_syntax: str,
    data: dict[str, list],
    estimator: str = "ML",
    **kwargs,
) -> dict[str, Any]:
    """Confirmatory factor analysis via lavaan::cfa()."""
    args = {
        "model": model_syntax,
        "data": data,
        "estimator": estimator,
    }
    return compute_r("lavaan", "cfa", args, timeout=60)


def lavaan_fitmeasures(fit: dict) -> dict[str, Any]:
    """Extract fit measures from a lavaan fit object."""
    return compute_r("lavaan", "fitMeasures", {"object": fit}, timeout=10)
```

### 3.7 R-Backed IRT Module

```python
# engine/r_modules/irt.py
"""Item response theory via R's mirt package."""

from __future__ import annotations
from typing import Any
from engine.r_bridge import compute_r


def mirt_2pl(
    data: dict[str, list],
    model: int = 1,
    **kwargs,
) -> dict[str, Any]:
    """
    Run mirt::mirt() for IRT analysis.

    Parameters
    ----------
    data : dict[str, list]
        Item response data (columns = items, rows = persons)
    model : int
        Number of factors (1 for unidimensional)

    Returns
    -------
    dict with item parameters, fit statistics, person scores
    """
    args = {"data": data, "model": model, **kwargs}
    result = compute_r("mirt", "mirt", args, timeout=60)

    if "error" in result:
        raise RuntimeError(f"mirt::mirt failed: {result['error']}")

    return {
        "parameters": result.get("parameters", {}),
        "fit": result.get("fit", {}),
        "scores": result.get("scores", {}),
    }


def mirt_dif(
    data: dict[str, list],
    group: list[str],
    **kwargs,
) -> dict[str, Any]:
    """Differential item functioning via mirt::DIF()."""
    args = {"data": data, "group": group, **kwargs}
    return compute_r("mirt", "DIF", args, timeout=60)
```

### 3.8 API Router for R-Backed Tests

```python
# engine/routers/r_compute.py
"""FastAPI router for R-backed computations."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Any

router = APIRouter(prefix="/api/r", tags=["r-compute"])


class MetaAnalysisRequest(BaseModel):
    yi: list[float]
    vi: list[float]
    method: str = "REML"
    model: str = "random"
    level: float = 95
    function: str = "rma"  # rma, funnel, egger, trimfill, leave1out, subgroup


class SEMRequest(BaseModel):
    model_syntax: str
    data: dict[str, list]
    estimator: str = "ML"
    analysis: str = "sem"  # sem, cfa, fitmeasures


class IRTRequest(BaseModel):
    data: dict[str, list]
    model: int = 1
    analysis: str = "mirt"  # mirt, dif
    group: list[str] | None = None


@router.get("/health")
def r_health():
    """Check if R is available and required packages are installed."""
    from engine.r_bridge import r_available, r_packages_installed
    return {
        "r_available": r_available(),
        "packages": r_packages_installed(),
    }


@router.post("/meta-analysis")
def compute_meta_analysis(req: MetaAnalysisRequest):
    """Run metafor meta-analysis."""
    from engine.r_modules.meta_analysis import (
        metafor_rma, metafor_funnel, metafor_egger,
        metafor_trimfill, metafor_leave1out, metafor_subgroup,
        metafor_heterogeneity,
    )

    dispatch = {
        "rma": lambda: metafor_rma(req.yi, req.vi, req.method, req.model, req.level),
        "funnel": lambda: metafor_funnel(req.yi, req.vi),
        "egger": lambda: metafor_egger(req.yi, req.vi),
        "trimfill": lambda: metafor_trimfill(req.yi, req.vi),
        "leave1out": lambda: metafor_leave1out(req.yi, req.vi),
        "heterogeneity": lambda: metafor_heterogeneity(req.yi, req.vi),
    }

    try:
        return dispatch[req.function]()
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/sem")
def compute_sem(req: SEMRequest):
    """Run lavaan SEM/CFA."""
    from engine.r_modules.sem import lavaan_sem, lavaan_cfa, lavaan_fitmeasures

    dispatch = {
        "sem": lambda: lavaan_sem(req.model_syntax, req.data, req.estimator),
        "cfa": lambda: lavaan_cfa(req.model_syntax, req.data, req.estimator),
    }

    try:
        return dispatch[req.analysis]()
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/irt")
def compute_irt(req: IRTRequest):
    """Run mirt IRT analysis."""
    from engine.r_modules.irt import mirt_2pl, mirt_dif

    dispatch = {
        "mirt": lambda: mirt_2pl(req.data, req.model),
        "dif": lambda: mirt_dif(req.data, req.group),
    }

    try:
        return dispatch[req.analysis]()
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))
```

---

## 4. Implementation Burden

### 4.1 What Adding R Costs

| Dimension | Impact | Mitigation |
|---|---|---|
| **Bundle size** | +100-150MB (R runtime + packages) | Use `rig` to create minimal R install; strip docs/examples |
| **Build complexity** | Moderate — R headers needed only for `rpy2`; subprocess approach needs no headers | Use subprocess approach (no build-time R dependency) |
| **Maintenance** | R packages update independently; `metafor` is stable (Viechtbauer maintains carefully) | Pin R version in the bundle; update quarterly |
| **Latency** | Subprocess: 200-500ms per R call | Pool Rscript processes; reuse for batch calls |
| **Thread safety** | R is single-threaded | One Rscript per call; pool of 2-4 processes |
| **macOS signing** | R binaries must be signed | Sign R.framework in the notarization step |
| **Testing** | Must verify R output matches expected | Golden comparison tests: run same data through R directly, save expected JSON |
| **Developer experience** | Two runtimes to manage | Wrap all R calls behind `r_bridge.py`; engine modules never call R directly |

### 4.2 What NOT to Do

| Approach | Why Not |
|---|---|
| `rpy2` (Python-R C extension) | Fragile across R versions; requires R headers at build time; crashes on macOS arm64 with some R versions |
| Install R on user's machine | Unreliable; users may not have R; version conflicts |
| Docker container with R | Too heavy for a desktop app; startup time unacceptable |

**Recommended: subprocess with `Rscript` + JSON I/O.** This is the simplest, most portable approach. Each R call is a standalone `Rscript` invocation that reads JSON from stdin or a temp file and writes JSON to stdout. No shared state, no process lifecycle management, no C bindings.

### 4.3 Bundle Integration

```
engine/
├── r/                          # Bundled R (portable or standard)
│   ├── bin/
│   │   ├── Rscript            # ~5MB
│   │   └── R                  # ~5MB
│   ├── library/               # Installed packages
│   │   ├── metafor/           # ~3MB
│   │   ├── meta/              # ~2MB
│   │   ├── lavaan/            # ~5MB
│   │   ├── mirt/              # ~4MB
│   │   └── (dependencies)    # ~50MB
│   └── etc/
├── r_bridge.py                # Subprocess management
├── r_modules/                 # R-backed compute functions
│   ├── __init__.py
│   ├── meta_analysis.py       # metafor wrappers
│   ├── sem.py                 # lavaan wrappers
│   └── irt.py                 # mirt wrappers
├── routers/
│   └── r_compute.py           # API endpoints
```

For Windows: bundle `R-4.3.3-win.exe` portable or use `Rtools` portable.
For macOS: bundle `R.framework` from the CRAN .pkg installer.
For Linux: bundle `R-base` from the distro package.

### 4.4 Fallback Strategy

If R is not available (e.g., user installed without R bundle):

1. `GET /api/r/health` returns `{"r_available": false}`
2. Frontend shows "Meta-analysis requires R. Install R or enable the R bundle in Settings."
3. For the few functions that have Python alternatives (basic fixed-effect pooling), offer them as "approximate" results
4. SEM/IRT: no Python fallback — R is required

---

## 5. Implementation Roadmap

### Phase A: R Bridge + Meta-Analysis (4 weeks)

| Week | Task |
|---|---|
| 1 | R bridge (`r_bridge.py`), subprocess pool, JSON serialization, error handling |
| 1 | Bundle R portable for Windows; test on clean machine |
| 2 | `metafor` wrappers: `rma`, `funnel`, `regtest` (Egger), `trimfill`, `leave1out` |
| 2 | API router `/api/r/meta-analysis` |
| 3 | `metafor` wrappers: subgroup, moderator, dose-response, network (via `netmeta`) |
| 3 | Frontend: meta-analysis page — data entry (study-level + effect sizes), method selection, forest/funnel plots |
| 4 | macOS + Linux R bundles; golden comparison tests; CONSORT/PRISMA diagrams |

**Deliverable:** Full meta-analysis workflow powered by `metafor`. Forest plots, funnel plots, Egger's test, trim-and-fill, subgroup analysis, sensitivity analysis.

### Phase B: SEM via lavaan (2 weeks)

| Week | Task |
|---|---|
| 5 | `lavaan` wrappers: `sem`, `cfa`, `fitMeasures`, `modindices` |
| 5 | API router `/api/r/sem` |
| 6 | Frontend: SEM page — model syntax editor, fit measures, path diagram (Plotly), modification indices |

**Deliverable:** SEM/CFA with lavaan. Model syntax editor, fit indices (CFI, TLI, RMSEA, SRMR), standardized solutions, modification indices.

### Phase C: IRT via mirt (1-2 weeks)

| Week | Task |
|---|---|
| 7 | `mirt` wrappers: `mirt`, `DIF`, `itemInfo`, `traceLine` |
| 7 | API router `/api/r/irt` |
| 8 | Frontend: IRT page — item analysis, ICC curves, DIF analysis, person scores |

**Deliverable:** IRT analysis with mirt. Rasch, 2PL, 3PL models. DIF detection. Item information curves.

### Phase D: Python-Only Expansions (3-4 weeks, parallel with A-C)

| Component | Library | Effort |
|---|---|---|
| Survival analysis expansion | `lifelines` | 2 weeks |
| Epidemiology calculators | `statsmodels` + custom | 1 week |
| Mixed effects / GEE | `statsmodels` | 1-2 weeks |
| Psychometrics (omega, DIF, test-retest) | `pingouin` + custom | 1 week |

### Phase E: Medical Graphs (1-2 weeks)

| Graph | Source |
|---|---|
| Calibration curve | `sklearn` calibration_curve + Plotly |
| Decision curve analysis | Custom Python |
| Waterfall / swimmer / spider | Plotly |
| KM with risk table | `plotly` + risk table as table trace |
| Subgroup forest plot | R `metafor::forest()` via bridge |

---

## 6. R vs Python — Final Decision

**Add R.** It is not optional if the goal is researcher adoption.

| Question | Answer |
|---|---|
| Can meta-analysis be built in Python? | Mathematically yes, practically no — researchers won't trust it |
| Can SEM be built in Python? | `semopy` exists but is immature and buggy |
| Can IRT be built in Python? | No mature library exists |
| Is R worth the bundling burden? | Yes — it is the difference between a tool researchers use and a tool they ignore |
| Which approach for R integration? | Subprocess (`Rscript` + JSON), not `rpy2` |
| Which R packages? | `metafor` (must), `meta` (must), `lavaan` (high), `mirt` (medium) |
| When to start? | Phase A (R bridge + metafor) should begin immediately |

The 100-150MB bundle increase is negligible compared to the credibility R adds. Medical researchers will see `metafor`-powered forest plots and know this app is serious.
