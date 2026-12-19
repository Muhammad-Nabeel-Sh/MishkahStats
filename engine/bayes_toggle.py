"""A "Bayesian" option on the core tests (JASP parity).

Ticking it adds the Bayes factor and posterior summaries to the classical
result, from the app's Bayesian analyses (BayesFactor: JZS priors, default
Cauchy scale 0.707 for t tests, as JASP), on the same data.
"""

from __future__ import annotations

from typing import Any, Callable

import numpy as np
import pandas as pd

from results import info

OPTION = {"name": "bayesian", "label": "Bayesian: add Bayes factors (JZS default priors)", "kind": "checkbox",
          "default": False}


def _two_groups(df: pd.DataFrame, p: dict) -> tuple[pd.DataFrame, dict] | None:
    g = df[p["group"]].dropna()
    order = p.get("_group_order")
    if order and len(order) == 2:
        # The classical test's Group 1 and Group 2, so x - y has its sign.
        levels = [next((v for v in g.unique() if str(v) == str(o)), None) for o in order]
        if any(v is None for v in levels):
            return None
    else:
        levels = sorted(g.unique(), key=str)
        if len(levels) != 2:
            return None
    a = pd.to_numeric(df.loc[df[p["group"]] == levels[0], p["dv"]], errors="coerce").dropna().to_numpy()
    b = pd.to_numeric(df.loc[df[p["group"]] == levels[1], p["dv"]], errors="coerce").dropna().to_numpy()
    n = max(len(a), len(b))
    wide = pd.DataFrame({"x": np.r_[a, [np.nan] * (n - len(a))], "y": np.r_[b, [np.nan] * (n - len(b))]})
    return wide, {"x": "x", "y": "y"}


MAP: dict[str, tuple[str, Callable[[pd.DataFrame, dict], Any]]] = {
    "independent_ttest": ("r_bayes_ttest", _two_groups),
    "paired_ttest": ("r_bayes_ttest", lambda df, p: (df, {"x": p["dv1"], "y": p["dv2"], "paired": True})),
    "one_sample_ttest": ("r_bayes_ttest", lambda df, p: (df, {"x": p["dv"], "mu": p.get("mu", 0)})),
    "pearson_correlation": ("r_bayes_correlation", lambda df, p: (df, {"x": p["x_col"], "y": p["y_col"]})),
    "one_way_anova": ("r_bayes_anova", lambda df, p: (df, {"dv": p["dv"], "group": p["group"]})),
    "chi_square_independence": ("r_bayes_contingency", lambda df, p: (df, {"row": p["col1"], "col": p["col2"]})),
    "chi_square_2x2": ("r_bayes_contingency", lambda df, p: (df, {"row": p["col1"], "col": p["col2"]})),
}


def add_options(registry: dict) -> None:
    for test_id in MAP:
        entry = registry.get(test_id)
        if entry and not any(o.get("name") == "bayesian" for o in entry["spec"]["options"]):
            entry["spec"]["options"].append(dict(OPTION))


def attach(test_id: str, result: dict, df: pd.DataFrame, params: dict, registry: dict) -> None:
    if not params.get("bayesian") or test_id not in MAP or result.get("title") == "Error":
        return
    target, build = MAP[test_id]
    params = dict(params)
    stats_tbl = next((b for b in result.get("blocks") or []
                      if b.get("type") == "table" and b.get("title") == "Group Statistics"), None)
    if stats_tbl and len(stats_tbl.get("data") or []) >= 2:
        params["_group_order"] = [stats_tbl["data"][0][0], stats_tbl["data"][1][0]]
    try:
        built = build(df, params)
        if built is None:
            result["blocks"].append(info("The Bayesian version needs exactly two groups."))
            return
        data, p = built
        bayes = registry[target]["run"](df=data, dataset_id=None, **p)
    except Exception as exc:  # the classical result stands on its own
        result["blocks"].append(info(f"The Bayes factor could not be computed: {exc}"))
        return
    if bayes.get("title") == "Error":
        result["blocks"].append(info("The Bayes factor could not be computed: "
                                     + str((bayes.get("blocks") or [{}])[0].get("content"))))
        return
    result["blocks"].append(info("**Bayesian analysis** (BayesFactor; JZS default priors, as JASP). BF₁₀ above 1 "
                                 "favours an effect, below 1 its absence; 3 and 10 are the usual moderate and strong "
                                 "thresholds (Jeffreys)."))
    result["blocks"].extend(b for b in bayes.get("blocks") or [] if b.get("type") in ("table", "figure"))
    result.setdefault("citations", []).extend(bayes.get("citations") or [])
