"""Weighted kappa: an example analysis module (see engine/module_sdk.py)."""

import numpy as np
import pandas as pd

from results import result, step, table


def run(df, dataset_id, rater1=None, rater2=None, weights="linear", **_):
    d = df[[rater1, rater2]].dropna()
    cats = sorted(set(d[rater1]) | set(d[rater2]), key=lambda v: (str(type(v)), v))
    k = len(cats)
    idx = {c: i for i, c in enumerate(cats)}
    obs = np.zeros((k, k))
    for a, b in zip(d[rater1], d[rater2]):
        obs[idx[a], idx[b]] += 1
    obs /= obs.sum()
    exp = np.outer(obs.sum(axis=1), obs.sum(axis=0))
    i, j = np.indices((k, k))
    w = np.abs(i - j) / (k - 1) if weights == "linear" else ((i - j) / (k - 1)) ** 2
    kappa = 1 - (w * obs).sum() / (w * exp).sum()
    return result("mod_weighted_kappa", "Weighted Kappa",
                  [table("Weighted Kappa", [{"name": "Statistic", "type": "str"},
                                            {"name": "Value", "type": "float", "format": ".4f"}],
                         [["κw", kappa], ["Categories", float(k)], ["Pairs", float(len(d))]],
                         footnote=f"{weights.capitalize()} disagreement weights.")],
                  dataset_id=dataset_id,
                  steps=[step(1, "Weighted kappa", r"\kappa_w = 1 - \frac{\sum w_{ij} p_{ij}}{\sum w_{ij} e_{ij}}")])
