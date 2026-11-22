"""The narrow regression and ANOVA analyses, as presets of the model builder.

Each narrow analysis (one-way ANOVA, simple regression, logistic regression...)
keeps its own output, but its result offers the same model in the matching
model-builder dialog, with its variables filled in, where factors, interactions,
contrasts, compatibility mode and save-back are available. The tests check that
the builder reproduces each narrow analysis's numbers, so the two cannot drift.
"""

from __future__ import annotations

from typing import Any, Callable

import pandas as pd

from results import info

Mapper = Callable[[dict, pd.DataFrame], "dict | None"]


def _role(df: pd.DataFrame, column: Any) -> str:
    """'covariates' for a numeric column with more than two values, else 'factors'."""
    if column not in df.columns:
        return "covariates"
    s = df[column]
    return "covariates" if pd.api.types.is_numeric_dtype(s) and s.nunique(dropna=True) > 2 else "factors"


def _predictors(df: pd.DataFrame, columns: list) -> dict:
    out: dict[str, list] = {"factors": [], "covariates": []}
    for c in columns:
        out[_role(df, c)].append(c)
    return out


def _alpha(p: dict) -> dict:
    return {"alpha": p["alpha"]} if p.get("alpha") is not None else {}


def _one(key: str) -> Mapper:
    return lambda p, df: ({"dv": p.get("dv"), **_predictors(df, [p.get(key)]), **_alpha(p)}
                          if p.get("dv") and p.get(key) else None)


def _glm(family: str) -> Mapper:
    def m(p: dict, df: pd.DataFrame) -> dict | None:
        if not (p.get("dv") and p.get("predictor")):
            return None
        return {"dv": p["dv"], "family": family, **_predictors(df, [p["predictor"]]), **_alpha(p)}
    return m


def _poly(p: dict, df: pd.DataFrame) -> dict | None:
    if not (p.get("dv") and p.get("predictor")):
        return None
    x, k = p["predictor"], int(p.get("degree") or 2)
    terms = " + ".join([f"`{x}`"] + [f"I(`{x}`^{j})" for j in range(2, k + 1)])
    return {"dv": p["dv"], "covariates": [x], "terms": terms, **_alpha(p)}


ALIASES: dict[str, tuple[str, Mapper]] = {
    "one_way_anova": ("r_linear_model", _one("group")),
    "two_way_anova": ("r_linear_model", lambda p, df: (
        {"dv": p["dv"], "factors": [p["factor_a"], p["factor_b"]], "ss_type": "2", **_alpha(p)}
        if p.get("dv") and p.get("factor_a") and p.get("factor_b") else None)),
    "ancova": ("r_linear_model", lambda p, df: (
        {"dv": p["dv"], "factors": [p["group"]], "covariates": [p["covariate"]],
         "terms": f"`{p['group']}` + `{p['covariate']}`", **_alpha(p)}
        if p.get("dv") and p.get("group") and p.get("covariate") else None)),
    "simple_linear_regression": ("r_linear_model", _one("predictor")),
    "multiple_linear_regression": ("r_linear_model", lambda p, df: (
        {"dv": p["dv"], **_predictors(df, list(p.get("predictors") or [])),
         "intercept": p.get("intercept", True), **_alpha(p)} if p.get("dv") and p.get("predictors") else None)),
    "polynomial_regression": ("r_linear_model", _poly),
    "logistic_regression": ("r_generalized_linear_model", _glm("binomial")),
    "poisson_regression": ("r_generalized_linear_model", _glm("poisson")),
    "negative_binomial_regression": ("r_generalized_linear_model", _glm("negbin")),
    "cox_regression": ("r_survival_model", lambda p, df: (
        {"dv": p["time_col"], "status": p["event_col"], **_predictors(df, [p["predictor"]]), **_alpha(p)}
        if p.get("time_col") and p.get("event_col") and p.get("predictor") else None)),
    "r_cox_time_varying": ("r_survival_model", lambda p, df: (
        {"dv": p["stop"], "entry": p["start"], "status": p["status"], **_predictors(df, list(p.get("predictors") or []))}
        if p.get("stop") and p.get("start") and p.get("status") and p.get("predictors") else None)),
    "r_gee": ("r_gee_model", lambda p, df: (
        {"dv": p["y"], "cluster": p["group"], **_predictors(df, list(p.get("fixed") or [])),
         "family": p.get("family") or "gaussian", "corstr": p.get("corstr") or "exchangeable"}
        if p.get("y") and p.get("group") and p.get("fixed") else None)),
}


def attach(test_id: str, result: dict, df: pd.DataFrame, params: dict, registry: dict) -> None:
    """Offer the same model in the model builder, under a narrow analysis's result."""
    alias = ALIASES.get(test_id)
    if alias is None or result.get("title") == "Error" or not result.get("blocks"):
        return
    target, mapper = alias
    try:
        mapped = mapper(params, df)
    except (KeyError, TypeError, ValueError):
        mapped = None
    if not mapped or target not in registry:
        return
    name = registry[target]["name"]
    result["open_in"] = {"test_id": target, "name": name, "params": mapped}
    result["blocks"].append(info(
        f"The same model is in **{name}**, which adds factors and interactions, contrasts, other packages' "
        "defaults, multiple imputation and saving results to the dataset. Use *Open in model builder* to "
        "continue there with these variables."))
