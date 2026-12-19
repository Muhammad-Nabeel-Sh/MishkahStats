"""Validity guardrails: data/result-driven cautions with a recommended fix.

Unlike the Test Catalog's general guidance, these checks read the **actual
numbers** of a run — the data and the fit — and surface specific, actionable
cautions (e.g. "Unequal variances: variance ratio ≈ 7.1, Levene p = .003 →
Welch's t-test"), each carrying an optional ``action`` the UI can run in one
click.

The public entry point is :func:`check`. Every check is wrapped so a guardrail
failure can never break an analysis.
"""

from __future__ import annotations

from typing import Any, Callable

import numpy as np
import pandas as pd
from scipy import stats

HIGH, MEDIUM, INFO = "high", "medium", "info"


def _caution(sev: str, code: str, title: str, detail: str,
             recommend: str | None = None, action: dict | None = None) -> dict:
    out: dict[str, Any] = {"severity": sev, "code": code, "title": title, "detail": detail}
    if recommend:
        out["recommend"] = recommend
    if action:
        out["action"] = action
    return out


def _rerun(test_id: str, params: dict) -> dict:
    return {"kind": "rerun", "test_id": test_id, "params": params}


# ── helpers ─────────────────────────────────────────────────────────────────

def _num(df: pd.DataFrame, name: Any) -> pd.Series | None:
    if not name or name not in df.columns:
        return None
    return pd.to_numeric(df[name], errors="coerce")


def _groups(df: pd.DataFrame, dv: str, group: str) -> dict[str, np.ndarray]:
    d = _num(df, dv)
    if d is None or group not in df.columns:
        return {}
    out: dict[str, np.ndarray] = {}
    for level, idx in df.groupby(group, dropna=True).groups.items():
        arr = d.loc[idx].dropna().to_numpy()
        if len(arr) >= 2:
            out[str(level)] = arr
    return out


def _levene_p(arrays: list[np.ndarray]) -> float | None:
    try:
        return float(stats.levene(*arrays, center="median").pvalue)
    except Exception:
        return None


def _shapiro_violates(arr: np.ndarray) -> bool:
    try:
        return len(arr) >= 8 and float(stats.shapiro(arr).pvalue) < 0.05
    except Exception:
        return False


def _iqr_outliers(arr: np.ndarray) -> int:
    q1, q3 = np.percentile(arr, [25, 75])
    iqr = q3 - q1
    if iqr <= 0:
        return 0
    return int(((arr < q1 - 1.5 * iqr) | (arr > q3 + 1.5 * iqr)).sum())


def _used_columns(params: dict, df: pd.DataFrame) -> list[str]:
    used: list[str] = []
    for value in (params or {}).values():
        if isinstance(value, str) and value in df.columns:
            used.append(value)
        elif isinstance(value, list):
            used.extend(v for v in value if isinstance(v, str) and v in df.columns)
    return list(dict.fromkeys(used))


# ── generic data checks (all tests) ─────────────────────────────────────────

def _generic(df: pd.DataFrame, params: dict, cautions: list[dict], test_id: str) -> None:
    cols = _used_columns(params, df)
    if len(df) and len(df) < 10:
        cautions.append(_caution(INFO, "data.small_n", "Very small sample",
                                 f"Only {len(df)} rows — estimates will be imprecise."))
    for col in cols:
        series = df[col]
        miss = float(series.isna().mean())
        if miss > 0.05:
            cautions.append(_caution(
                MEDIUM, "data.missing", f"Missing values in “{col}”",
                f"{miss * 100:.0f}% of “{col}” is missing; most methods drop those rows (complete-case).",
                "Consider imputation or check whether missingness is related to the outcome."))
        nunique = series.dropna().nunique()
        # A sample-size column of a p or u chart may be constant on purpose.
        if nunique <= 1 and not (col == params.get("size_col") and test_id.startswith("quality_")):
            cautions.append(_caution(HIGH, "data.constant", f"“{col}” is constant",
                                     "A variable with a single value carries no information."))


# ── family checkers ─────────────────────────────────────────────────────────

def _ttest(df: pd.DataFrame, params: dict, cautions: list[dict], test_id: str) -> None:
    dv, group = params.get("dv"), params.get("group")
    groups = _groups(df, dv, group) if dv and group else {}
    if len(groups) < 2:
        return
    arrays = list(groups.values())
    sds = np.array([a.std(ddof=1) for a in arrays])
    ns = np.array([len(a) for a in arrays])
    var_ratio = float((sds.max() ** 2) / (sds.min() ** 2)) if sds.min() > 0 else float("inf")
    n_ratio = float(ns.max() / max(ns.min(), 1))
    lev = _levene_p(arrays)

    if test_id == "independent_ttest" and (
        (lev is not None and lev < 0.05) or (var_ratio > 4 and n_ratio > 1.5)
    ):
        lev_txt = (f", Brown–Forsythe (median-centred Levene) p = {lev:.3f}" if lev is not None else "")
        cautions.append(_caution(
            HIGH, "ttest.unequal_variance", "Unequal variances",
            f"Variance ratio ≈ {var_ratio:.1f}, n ratio ≈ {n_ratio:.1f}{lev_txt}.",
            "Consider Welch's t-test, which does not assume equal variances (it is shown alongside). Choosing the "
            "test from a variance pre-test distorts the Type I error, so many recommend Welch's by default "
            "(Zimmerman 2004; Delacre et al. 2017).",
            _rerun("welch_ttest", {"dv": dv, "group": group})))

    min_n = int(ns.min())
    if min_n < 15 and any(_shapiro_violates(a) for a in arrays):
        cautions.append(_caution(
            MEDIUM, "ttest.non_normal", "Non-normal with small groups",
            "At least one group departs from normality (Shapiro–Wilk p < .05) and the smallest group has n < 15.",
            "Consider a rank-based test, which avoids the normality assumption. Decide on the test before seeing "
            "the data where you can: switching after a normality pre-test inflates the Type I error "
            "(Rochon, Gondan & Kieser 2012).",
            _rerun("mann_whitney", {"dv": dv, "group": group})))

    outliers = sum(_iqr_outliers(a) for a in arrays)
    if outliers > 0 and min_n < 50 and test_id != "yuen_ttest":
        cautions.append(_caution(
            INFO, "ttest.outliers", f"{outliers} potential outlier(s)",
            "Values beyond 1.5×IQR can distort the mean and variance.",
            "Yuen's trimmed t-test or Mann–Whitney is more robust.",
            _rerun("yuen_ttest", {"dv": dv, "group": group})))


def _anova(df: pd.DataFrame, params: dict, cautions: list[dict], test_id: str) -> None:
    dv, group = params.get("dv"), params.get("group")
    groups = _groups(df, dv, group) if dv and group else {}
    if len(groups) < 3:
        return
    arrays = list(groups.values())
    ns = np.array([len(a) for a in arrays])
    lev = _levene_p(arrays)
    if lev is not None and lev < 0.05 and test_id == "one_way_anova":
        cautions.append(_caution(
            HIGH, "anova.unequal_variance", "Unequal variances",
            f"Brown–Forsythe (median-centred Levene) test p = {lev:.3f} across {len(arrays)} groups.",
            "Welch's ANOVA is more robust to unequal variances.",
            _rerun("welch_anova", {"dv": dv, "group": group})))
    if int(ns.min()) < 15 and any(_shapiro_violates(a) for a in arrays):
        cautions.append(_caution(
            MEDIUM, "anova.non_normal", "Non-normal with small groups",
            "At least one group is non-normal (Shapiro–Wilk p < .05) with the smallest group n < 15.",
            "Kruskal–Wallis is the non-parametric alternative.",
            _rerun("kruskal_wallis", {"dv": dv, "group": group})))
    if ns.max() / max(ns.min(), 1) > 2:
        cautions.append(_caution(
            INFO, "anova.unbalanced", "Unbalanced groups",
            f"Group sizes range {ns.min()}–{ns.max()}; severely unbalanced designs reduce robustness."))


def _chisq(df: pd.DataFrame, params: dict, cautions: list[dict], test_id: str) -> None:
    c1, c2 = params.get("col1"), params.get("col2")
    if not c1 or not c2 or c1 not in df.columns or c2 not in df.columns:
        return
    table = pd.crosstab(df[c1], df[c2])
    if table.size == 0 or min(table.shape) < 2:
        return
    try:
        _, _, _, expected = stats.chi2_contingency(table)
    except Exception:
        return
    small = float((expected < 5).mean())
    if float(expected.min()) < 1 or small > 0.2:
        is2x2 = table.shape == (2, 2)
        cautions.append(_caution(
            HIGH, "chisq.small_expected", "Small expected counts",
            f"{(expected < 5).sum()} of {expected.size} cells have expected counts < 5 "
            f"(min {expected.min():.1f}); the χ² approximation is unreliable.",
            "Fisher's exact test is exact for small counts." if is2x2
            else "Use an exact/Fisher–Freeman–Halton R×C test.",
            _rerun("fisher_exact_test", {"col1": c1, "col2": c2}) if is2x2
            else {"kind": "open_test", "test_id": "fisher_exact_test"}))


def _corr(df: pd.DataFrame, params: dict, cautions: list[dict], test_id: str) -> None:
    x, y = params.get("x_col"), params.get("y_col")
    dx, dy = _num(df, x), _num(df, y)
    if dx is None or dy is None:
        return
    pair = pd.concat([dx, dy], axis=1).dropna()
    if len(pair) < 5:
        return
    a, b = pair.iloc[:, 0].to_numpy(), pair.iloc[:, 1].to_numpy()
    if test_id == "pearson_correlation":
        try:
            r = float(stats.pearsonr(a, b).statistic)
            rho = float(stats.spearmanr(a, b).statistic)
        except Exception:
            r = rho = 0.0
        if abs(r - rho) > 0.15:
            cautions.append(_caution(
                MEDIUM, "corr.non_linear", "Non-linear or outlier-driven association",
                f"Pearson r = {r:.2f} but Spearman ρ = {rho:.2f} — the linear summary may mislead.",
                "Spearman's rank correlation is more robust here.",
                _rerun("spearman_correlation", {"x_col": x, "y_col": y})))
    outliers = _iqr_outliers(a) + _iqr_outliers(b)
    if outliers > 0 and test_id == "pearson_correlation":
        cautions.append(_caution(
            INFO, "corr.outliers", f"{outliers} potential outlier(s)",
            "Outliers can inflate or deflate a correlation.",
            "Check a scatter plot; Spearman/Kendall are robust alternatives."))


def _linreg(df: pd.DataFrame, params: dict, cautions: list[dict], test_id: str) -> None:
    import statsmodels.api as sm
    from statsmodels.stats.diagnostic import het_breuschpagan
    from statsmodels.stats.outliers_influence import variance_inflation_factor

    dv = params.get("dv")
    if test_id == "multiple_linear_regression":
        preds = list(params.get("predictors") or [])
    else:
        preds = [params.get("predictor")] if params.get("predictor") else []
    preds = [p for p in preds if p in df.columns]
    y = _num(df, dv)
    if y is None or not preds:
        return
    X = df[preds].apply(pd.to_numeric, errors="coerce")
    data = pd.concat([y.rename("__y__"), X], axis=1).dropna()
    if len(data) < max(5, len(preds) + 2):
        return
    yv = data["__y__"].to_numpy()
    Xv = sm.add_constant(data[preds].to_numpy(), has_constant="add")
    try:
        fit = sm.OLS(yv, Xv).fit()
    except Exception:
        return
    resid = fit.resid
    n, k = len(data), len(preds)

    if n / max(k, 1) < 10:
        cautions.append(_caution(
            MEDIUM, "reg.few_obs", "Few observations per predictor",
            f"n = {n} for {k} predictor(s) — roughly {n / max(k,1):.0f} per predictor; overfitting risk.",
            "Trim predictors or use penalised/regularised regression."))
    try:
        bp_p = float(het_breuschpagan(resid, Xv)[1])
        if bp_p < 0.05:
            cautions.append(_caution(
                MEDIUM, "reg.heteroscedastic", "Heteroscedasticity",
                f"Breusch–Pagan p = {bp_p:.3f} — the residual variance is not constant.",
                "Use heteroscedasticity-robust (HC) standard errors."))
    except Exception:
        pass
    try:
        if _shapiro_violates(resid):
            cautions.append(_caution(
                INFO, "reg.non_normal_resid", "Non-normal residuals",
                "Residuals depart from normality (Shapiro–Wilk p < .05); CIs/p-values rely on this."))
    except Exception:
        pass
    try:
        influence = fit.get_influence()
        cooks = influence.cooks_distance[0]
        if float(np.max(cooks)) > 1:
            cautions.append(_caution(
                MEDIUM, "reg.influential", "Influential observation(s)",
                f"Cook's D max = {float(np.max(cooks)):.2f} (> 1) — an observation strongly influences the fit.",
                "Inspect it and consider a sensitivity analysis."))
    except Exception:
        pass
    if len(preds) > 1:
        try:
            vifs = [variance_inflation_factor(Xv, i + 1) for i in range(len(preds))]
            if max(vifs) > 10:
                worst = preds[int(np.argmax(vifs))]
                cautions.append(_caution(
                    MEDIUM, "reg.collinearity", "Multicollinearity",
                    f"VIF up to {max(vifs):.1f} (for “{worst}”) — coefficients are unstable.",
                    "Drop or combine collinear predictors."))
        except Exception:
            pass


def _logistic(df: pd.DataFrame, params: dict, cautions: list[dict], test_id: str) -> None:
    dv = params.get("dv")
    y = _num(df, dv)
    if y is None:
        return
    y = y.dropna()
    events = int((y == 1).sum()) if set(y.unique()) <= {0, 1} else int(y.nunique())
    min_class = min(events, int(len(y) - events)) if set(y.unique()) <= {0, 1} else events
    k = 1
    if min_class / max(k, 1) < 10:
        cautions.append(_caution(
            MEDIUM, "logistic.epv", "Few events per predictor",
            f"Only {min_class} events in the minority class (~{min_class / max(k,1):.0f} per predictor). "
            "Rules of thumb want ≥ 10.",
            "Use penalised (Firth/lasso) logistic regression or fewer predictors."))
    # Separation heuristic: a predictor that perfectly splits the outcome.
    pred = params.get("predictor") or (params.get("predictors") or [None])[0]
    x = _num(df, pred)
    if x is not None:
        pair = pd.concat([x, _num(df, dv)], axis=1).dropna()
        if len(pair) and pair.iloc[:, 1].nunique() == 2:
            g0 = pair[pair.iloc[:, 1] == pair.iloc[:, 1].unique()[0]].iloc[:, 0]
            g1 = pair[pair.iloc[:, 1] == pair.iloc[:, 1].unique()[1]].iloc[:, 0]
            if len(g0) and len(g1) and (g0.max() < g1.min() or g1.max() < g0.min()):
                cautions.append(_caution(
                    HIGH, "logistic.separation", "Possible separation",
                    "A predictor perfectly separates the outcome groups — the standard MLE is unreliable.",
                    "Use Firth-penalised or exact logistic regression."))


def _poisson(df: pd.DataFrame, params: dict, cautions: list[dict], test_id: str) -> None:
    import statsmodels.api as sm

    dv = params.get("dv")
    pred = params.get("predictor")
    y = _num(df, dv)
    x = _num(df, pred)
    if y is None or x is None:
        return
    data = pd.concat([y.rename("y"), x.rename("x")], axis=1).dropna()
    if len(data) < 5:
        return
    try:
        model = sm.GLM(data["y"], sm.add_constant(data["x"]), family=sm.families.Poisson()).fit()
        disp = float(model.deviance / max(model.df_resid, 1))
    except Exception:
        return
    if disp > 1.5:
        cautions.append(_caution(
            MEDIUM, "poisson.overdispersion", "Overdispersion",
            f"Deviance/df = {disp:.2f} (> 1.5) — the Poisson variance assumption is violated.",
            "Negative-binomial regression or robust standard errors fit better.",
            _rerun("negative_binomial_regression", {"dv": dv, "predictor": pred})))


def _prop1(df: pd.DataFrame, params: dict, cautions: list[dict], test_id: str) -> None:
    dv, success = params.get("dv"), params.get("success")
    if not dv or dv not in df.columns:
        return
    n = int(df[dv].notna().sum())
    k = int((df[dv] == success).sum()) if success else 0
    if n and min(k, n - k) < 5:
        cautions.append(_caution(
            INFO, "prop.small_counts", "Small counts",
            f"Only {min(k, n - k)} in the smaller category — the normal approximation is weak.",
            "An exact binomial test is more accurate.",
            _rerun("binomial_test", {k: v for k, v in params.items()})))


def _prop2(df: pd.DataFrame, params: dict, cautions: list[dict], test_id: str) -> None:
    dv, group, success = params.get("dv"), params.get("group"), params.get("success")
    if not dv or not group or dv not in df.columns or group not in df.columns:
        return
    try:
        table = pd.crosstab(df[group], df[dv] == success)
        _, _, _, expected = stats.chi2_contingency(table)
    except Exception:
        return
    if float(expected.min()) < 5:
        cautions.append(_caution(
            MEDIUM, "prop2.small_expected", "Small expected counts",
            f"Smallest expected count = {expected.min():.1f} (< 5).",
            "Fisher's exact test is exact for 2×2 proportions."))


def _cox(df: pd.DataFrame, params: dict, cautions: list[dict], test_id: str) -> None:
    event = params.get("event_col")
    if not event or event not in df.columns:
        return
    ev = _num(df, event)
    if ev is None:
        return
    events = int((ev == 1).sum())
    if events < 10:
        cautions.append(_caution(
            MEDIUM, "cox.few_events", "Few events",
            f"Only {events} events — the Cox model needs roughly ≥ 10 events per predictor.",
            "Reduce predictors or use penalised Cox."))
    cautions.append(_caution(
        INFO, "cox.check_ph", "Check proportional hazards",
        "The Cox model assumes hazards are proportional over time.",
        "Run the proportional-hazards (Schoenfeld) diagnostic; if it fails, use time-varying effects or RMST.",
        {"kind": "open_test", "test_id": "r_cox_assumptions"}))


CHECKERS: dict[str, Callable[[pd.DataFrame, dict, list[dict], str], None]] = {
    "independent_ttest": _ttest, "welch_ttest": _ttest, "yuen_ttest": _ttest,
    "one_way_anova": _anova, "welch_anova": _anova, "brown_forsythe": _anova,
    "chi_square_independence": _chisq, "chi_square_2x2": _chisq,
    "pearson_correlation": _corr, "spearman_correlation": _corr, "kendall_tau_b": _corr,
    "simple_linear_regression": _linreg, "multiple_linear_regression": _linreg,
    "logistic_regression": _logistic, "poisson_regression": _poisson,
    "one_sample_proportion": _prop1, "binomial_test": _prop1,
    "two_sample_proportion": _prop2,
    "cox_regression": _cox,
}


def check(test_id: str, df: pd.DataFrame, params: dict | None = None) -> list[dict]:
    """Return validity cautions for a completed analysis (never raises)."""
    cautions: list[dict] = []
    try:
        _generic(df, params or {}, cautions, test_id)
    except Exception:  # pragma: no cover — a guardrail must never break a run
        pass
    fn = CHECKERS.get(test_id)
    if fn is not None:
        try:
            fn(df, params or {}, cautions, test_id)
        except Exception:  # pragma: no cover
            pass
    return cautions
