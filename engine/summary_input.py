"""Summary-statistics input executed by the *same* engine test functions as a
dataset run.

Given summary statistics (mean/SD/n), we synthesize a small dataset whose sample
moments match the requested values exactly, then call the ordinary test function
through `TEST_REGISTRY`. That keeps a single source of truth for the numbers and
the step-by-step derivation (no duplicated summary math).

Moment construction: for `n >= 2`, standardize `1..n` so its sample mean is 0 and
sample SD is 1, then scale by the requested SD and shift by the requested mean.
The synthesized column therefore has the exact requested mean and sample SD, so
the test statistic equals the summary-statistics formula.
"""

from __future__ import annotations

import copy
import json
import re
import threading
from pathlib import Path

import numpy as np
import pandas as pd

import provenance

# Single source of truth for which tests accept summary input, shared with the
# frontend (`shared/summary_tests.json`). An installed engine has no repository
# around it, so the bundle carries a copy at engine/shared/ (build_engine_bundle.ps1).
_HERE = Path(__file__).resolve().parent
_MANIFEST = next(
    (p for p in (_HERE / "shared" / "summary_tests.json", _HERE.parent / "shared" / "summary_tests.json")
     if p.is_file()),
    _HERE.parent / "shared" / "summary_tests.json",
)
SUPPORTED = set(json.loads(_MANIFEST.read_text(encoding="utf-8")))

# Summary runs are deterministic in (test_id, params); cache them so repeated
# runs are cheap (parity with the /api/analyze result cache).
_CACHE: dict[str, dict] = {}
_CACHE_LOCK = threading.Lock()
_CACHE_MAX = 256

# Contingency-table tests, grouped by the engine parameter names they expect.
_TABLE_COL12 = {
    "chi_square_2x2",
    "chi_square_independence",
    "fisher_exact_test",
    "barnard_exact_test",
    "boschloo_exact_test",
    "likelihood_ratio",
    "mcnemar_test",
    "cohens_kappa",
    "weighted_kappa",
    "gwets_ac1",
    "sensitivity_specificity",
    "stuart_maxwell",
}
_TABLE_ROWCOL = {"tab_crosstab_2x2", "tab_crosstab_rxc"}


def _parse_counts(raw) -> list[int]:
    if isinstance(raw, str):
        parts = [x for x in re.split(r"[,\s]+", raw.strip()) if x]
        counts = [int(round(float(x))) for x in parts]
    else:
        counts = [int(c) for c in raw]
    if not counts or any(c < 0 for c in counts):
        raise ValueError("Observed counts must be non-negative integers.")
    return counts


def _parse_table(raw) -> list[list[int]]:
    """Parse `"a, b; c, d"` (rows split by ';', cells by comma/space)."""
    if not isinstance(raw, str):
        return [[int(c) for c in row] for row in raw]
    rows: list[list[int]] = []
    for line in raw.split(";"):
        line = line.strip()
        if not line:
            continue
        rows.append([int(round(float(x))) for x in re.split(r"[,\s]+", line) if x])
    if not rows or any(not r for r in rows):
        raise ValueError("Contingency table needs at least one row.")
    width = len(rows[0])
    if any(len(r) != width for r in rows):
        raise ValueError("All table rows must have the same number of cells.")
    if any(c < 0 for r in rows for c in r):
        raise ValueError("Table counts must be non-negative integers.")
    return rows


def _table_df(table: list[list[int]]) -> pd.DataFrame:
    rows_labels: list[str] = []
    cols_labels: list[str] = []
    for i, row in enumerate(table):
        for j, count in enumerate(row):
            rows_labels += [f"r{i + 1}"] * count
            cols_labels += [f"c{j + 1}"] * count
    return pd.DataFrame({"row": rows_labels, "col": cols_labels})


def _numeric_table_df(table: list[list[int]]) -> pd.DataFrame:
    """For diagnostic accuracy: rows = test value (0/1), cols = reference value."""
    test: list[float] = []
    reference: list[float] = []
    for i, row in enumerate(table):
        for j, count in enumerate(row):
            test += [float(i)] * count
            reference += [float(j)] * count
    return pd.DataFrame({"test": test, "reference": reference})


def _parse_strata(raw: str) -> list[list[list[int]]]:
    """Parse `"a,b;c,d | e,f;g,h"` into a list of 2×2 (or k×k) tables."""
    return [_parse_table(chunk) for chunk in raw.split("|") if chunk.strip()]


def _strata_df(tables: list[list[list[int]]]) -> pd.DataFrame:
    rows_labels: list[str] = []
    cols_labels: list[str] = []
    strata_labels: list[str] = []
    for s, table in enumerate(tables):
        for i, row in enumerate(table):
            for j, count in enumerate(row):
                rows_labels += [f"r{i + 1}"] * count
                cols_labels += [f"c{j + 1}"] * count
                strata_labels += [f"s{s + 1}"] * count
    return pd.DataFrame({"row": rows_labels, "col": cols_labels, "stratum": strata_labels})


def _parse_matrix(raw: str) -> list[list[float]]:
    """Parse `"0,1,0; 1,1,0; …"` (rows = subjects, cells = 0/1) for Cochran's Q."""
    rows: list[list[float]] = []
    for line in raw.split(";"):
        line = line.strip()
        if not line:
            continue
        rows.append([float(x) for x in re.split(r"[,\s]+", line) if x])
    if not rows:
        raise ValueError("Matrix needs at least one row.")
    return rows




def _parse_groups(raw) -> list[tuple[int, float, float]]:
    """Parse `"n, mean, SD; n, mean, SD; …"` (or a list of triples) into groups."""
    if isinstance(raw, str):
        chunks = [c for c in raw.split(";") if c.strip()]
        out: list[tuple[int, float, float]] = []
        for c in chunks:
            parts = [x for x in re.split(r"[,\s]+", c.strip()) if x]
            if len(parts) != 3:
                raise ValueError("Each group needs 'n, mean, SD'.")
            out.append((int(float(parts[0])), float(parts[1]), float(parts[2])))
        return out
    return [(int(a), float(b), float(c)) for a, b, c in raw]


def _moments(mean: float, sd: float, n: int) -> np.ndarray:
    n = int(n)
    if n < 2:
        raise ValueError("Summary input needs n >= 2.")
    z = np.arange(1, n + 1, dtype=float)
    z -= z.mean()
    z /= np.sqrt(np.sum(z * z) / (n - 1))
    return float(mean) + float(sd) * z


def _two_groups(p: dict) -> tuple[np.ndarray, np.ndarray]:
    a = _moments(p["mean1"], p["s1"], p["n1"])
    b = _moments(p["mean2"], p["s2"], p["n2"])
    return a, b


def _standard_pair(n: int) -> tuple[np.ndarray, np.ndarray]:
    """Two columns with sample mean 0, sample SD 1, and sample correlation 0."""
    n = int(n)
    if n < 3:
        raise ValueError("Need at least 3 observations.")
    t = np.arange(1, n + 1, dtype=float)
    z1 = t - t.mean()
    z1 /= np.sqrt(np.sum(z1 * z1) / (n - 1))
    w = (t - t.mean()) ** 2
    w -= w.mean()
    w = w - (np.sum(w * z1) / np.sum(z1 * z1)) * z1
    w -= w.mean()
    z2 = w / np.sqrt(np.sum(w * w) / (n - 1))
    return z1, z2


def _parse_cells(raw: str) -> list[tuple[str, str, int, float, float]]:
    """Parse `"A, B, n, mean, SD; …"` cell summaries for two-way ANOVA."""
    cells: list[tuple[str, str, int, float, float]] = []
    for chunk in raw.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        parts = [x for x in re.split(r"[,\s]+", chunk) if x]
        if len(parts) != 5:
            raise ValueError("Each cell needs 'A, B, n, mean, SD'.")
        cells.append((parts[0], parts[1], int(float(parts[2])), float(parts[3]), float(parts[4])))
    if len(cells) < 2:
        raise ValueError("Two-way ANOVA needs at least 2 cells.")
    return cells


def build(test_id: str, params: dict) -> tuple[pd.DataFrame, dict]:
    """Return `(df, run_params)` for the given summary request."""
    p = params
    if test_id == "one_sample_ttest":
        df = pd.DataFrame({"x": _moments(p["xbar"], p["s"], p["n"])})
        return df, {"dv": "x", "mu": float(p["mu0"])}
    if test_id == "one_sample_z_test":
        # The engine reports the sample SD; prefer the supplied one, else σ.
        s = float(p.get("s", p["sigma"]))
        df = pd.DataFrame({"x": _moments(p["xbar"], s, p["n"])})
        return df, {"dv": "x", "mu": float(p["mu0"]), "sigma": float(p["sigma"])}
    if test_id in ("independent_ttest", "welch_ttest", "point_biserial"):
        a, b = _two_groups(p)
        df = pd.DataFrame({
            "dv": np.concatenate([a, b]),
            "group": ["g1"] * len(a) + ["g2"] * len(b),
        })
        return df, {"dv": "dv", "group": "group", "group1": "g1", "group2": "g2"}
    if test_id == "paired_ttest":
        # after - before reproduces the requested differences exactly; the pairing
        # structure itself is synthetic (summary input has no raw pairs).
        diffs = _moments(p["mean_diff"], p["sd_diff"], p["n"])
        before = _moments(0.0, 1.0, len(diffs))
        df = pd.DataFrame({"before": before, "after": before + diffs})
        return df, {"dv1": "before", "dv2": "after"}
    if test_id in ("one_sample_proportion", "binomial_test"):
        n = int(p["n"])
        k = int(p["k"])
        if not 0 <= k <= n:
            raise ValueError("Successes k must be between 0 and n.")
        # "1" is the success category; the engine resolves it explicitly.
        labels = ["1"] * k + ["0"] * (n - k)
        df = pd.DataFrame({"x": labels})
        return df, {"dv": "x", "success": "1", "p0": float(p["p0"])}
    if test_id in ("chi_square_gof", "multinomial_test", "g_test_gof"):
        counts = _parse_counts(p["counts"])
        labels: list[str] = []
        for i, c in enumerate(counts):
            labels += [f"c{i + 1}"] * c
        if not labels:
            raise ValueError("Observed counts must sum to at least 1.")
        df = pd.DataFrame({"x": labels})
        return df, {"dv": "x"}
    if test_id == "f_test_variances":
        a = _moments(0.0, float(p["s1"]), p["n1"])
        b = _moments(0.0, float(p["s2"]), p["n2"])
        df = pd.DataFrame({
            "dv": np.concatenate([a, b]),
            "group": ["g1"] * len(a) + ["g2"] * len(b),
        })
        return df, {"dv": "dv", "group": "group", "group1": "g1", "group2": "g2"}
    if test_id in ("tost_equivalence", "non_inferiority"):
        a, b = _two_groups(p)
        df = pd.DataFrame({
            "dv": np.concatenate([a, b]),
            "group": ["g1"] * len(a) + ["g2"] * len(b),
        })
        run = {"dv": "dv", "group": "group", "group1": "g1", "group2": "g2"}
        if test_id == "tost_equivalence":
            run["delta"] = float(p.get("delta", 1.0))
        else:
            run["margin"] = float(p.get("margin", 1.0))
        return df, run
    if test_id in ("one_way_anova", "welch_anova", "bartlett_test", "cochran_c"):
        groups = _parse_groups(p["groups"])
        if len(groups) < 2:
            raise ValueError("This test needs at least 2 groups.")
        cols: list[np.ndarray] = []
        labels: list[str] = []
        for i, (ni, mi, si) in enumerate(groups):
            col = _moments(mi, si, ni)
            cols.append(col)
            labels += [f"g{i + 1}"] * len(col)
        df = pd.DataFrame({"dv": np.concatenate(cols), "group": labels})
        return df, {"dv": "dv", "group": "group"}
    if test_id == "pearson_correlation":
        r = float(p["r"])
        n = int(p["n"])
        if not -1.0 < r < 1.0:
            raise ValueError("Correlation r must be strictly between -1 and 1.")
        if n < 3:
            raise ValueError("Need at least 3 observations.")
        t = np.arange(1, n + 1, dtype=float)
        z1 = t - t.mean()
        z1 /= np.sqrt(np.sum(z1 * z1))
        w = (t - t.mean()) ** 2
        w -= w.mean()
        w = w - (np.sum(w * z1) / np.sum(z1 * z1)) * z1  # orthogonalize to z1
        z2 = w / np.sqrt(np.sum(w * w))
        x = z1
        y = r * z1 + np.sqrt(1.0 - r * r) * z2
        df = pd.DataFrame({"x": x, "y": y})
        return df, {"x_col": "x", "y_col": "y"}
    if test_id == "two_sample_proportion":
        n1, k1 = int(p["n1"]), int(p["k1"])
        n2, k2 = int(p["n2"]), int(p["k2"])
        for n_i, k_i in ((n1, k1), (n2, k2)):
            if not 0 <= k_i <= n_i:
                raise ValueError("Successes must be between 0 and n in each group.")
        df = pd.DataFrame({
            "dv": ["1"] * k1 + ["0"] * (n1 - k1) + ["1"] * k2 + ["0"] * (n2 - k2),
            "group": ["g1"] * n1 + ["g2"] * n2,
        })
        return df, {"dv": "dv", "group": "group", "success": "1",
                    "group1": "g1", "group2": "g2"}
    if test_id == "sign_test_one_sample":
        n_pos, n_neg = int(p["n_pos"]), int(p["n_neg"])
        if n_pos < 0 or n_neg < 0 or n_pos + n_neg < 1:
            raise ValueError("Provide a non-negative number of positive/negative signs.")
        # θ = 0; the test depends only on the sign counts.
        vals = [1.0] * n_pos + [-1.0] * n_neg
        return pd.DataFrame({"x": vals}), {"dv": "x", "theta": 0.0}
    if test_id == "sign_test_paired":
        n_pos, n_neg = int(p["n_pos"]), int(p["n_neg"])
        if n_pos < 0 or n_neg < 0 or n_pos + n_neg < 1:
            raise ValueError("Provide a non-negative number of positive/negative signs.")
        n = n_pos + n_neg
        return (
            pd.DataFrame({"before": [0.0] * n, "after": [1.0] * n_pos + [-1.0] * n_neg}),
            {"dv1": "before", "dv2": "after"},
        )
    if test_id == "chi2_variance":
        df = pd.DataFrame({"x": _moments(0.0, float(p["s"]), p["n"])})
        return df, {"dv": "x", "sigma0": float(p["sigma0"])}
    if test_id in _TABLE_COL12:
        return _table_df(_parse_table(p["table"])), {"col1": "row", "col2": "col"}
    if test_id in _TABLE_ROWCOL:
        return _table_df(_parse_table(p["table"])), {"row": "row", "column": "col"}
    if test_id == "tab_odds_ratio":
        return _table_df(_parse_table(p["table"])), {"exposure": "row", "outcome": "col"}
    if test_id == "tab_agreement":
        return _table_df(_parse_table(p["table"])), {"rater1": "row", "rater2": "col"}
    if test_id == "bland_altman":
        diffs = _moments(float(p["mean_diff"]), float(p["sd_diff"]), p["n"])
        before = _moments(0.0, 1.0, len(diffs))
        return pd.DataFrame({"before": before, "after": before + diffs}), {
            "col1": "before", "col2": "after",
        }
    if test_id == "tab_diagnostic_accuracy":
        return _numeric_table_df(_parse_table(p["table"])), {
            "test": "test", "reference": "reference",
        }
    if test_id == "cmh_test":
        return _strata_df(_parse_strata(p["strata"])), {
            "outcome": "col", "exposure": "row", "strata": "stratum",
        }
    if test_id == "cochrans_q":
        matrix = _parse_matrix(p["matrix"])
        n_cond = len(matrix[0])
        if n_cond < 2:
            raise ValueError("Cochran's Q needs at least 2 conditions.")
        if any(len(row) != n_cond for row in matrix):
            raise ValueError("All matrix rows must have the same number of columns.")
        names = [f"q{j + 1}" for j in range(n_cond)]
        df = pd.DataFrame({names[j]: [row[j] for row in matrix] for j in range(n_cond)})
        return df, {"variables": names}
    if test_id == "poisson_gof":
        counts = _parse_counts(p["counts"])
        labels: list[str] = []
        for value, freq in enumerate(counts):
            labels += [str(value)] * freq
        if not labels:
            raise ValueError("Frequency counts must sum to at least 1.")
        return pd.DataFrame({"x": labels}), {"dv": "x"}
    if test_id == "tab_anova":
        groups = _parse_groups(p["groups"])
        if len(groups) < 2:
            raise ValueError("ANOVA needs at least 2 groups.")
        cols: list[np.ndarray] = []
        labels: list[str] = []
        for i, (ni, mi, si) in enumerate(groups):
            col = _moments(mi, si, ni)
            cols.append(col)
            labels += [f"g{i + 1}"] * len(col)
        df = pd.DataFrame({"dv": np.concatenate(cols), "group": labels})
        return df, {"dependent": "dv", "factor": "group"}
    if test_id == "tab_effect_sizes":
        a, b = _two_groups(p)
        df = pd.DataFrame({
            "dv": np.concatenate([a, b]),
            "group": ["g1"] * len(a) + ["g2"] * len(b),
        })
        return df, {"group": "group", "variables": ["dv"]}
    if test_id == "simple_linear_regression":
        r = float(p["r"])
        if not -1.0 < r < 1.0:
            raise ValueError("Correlation r must be strictly between -1 and 1.")
        z1, z2 = _standard_pair(int(p["n"]))
        x = float(p["mx"]) + float(p["sx"]) * z1
        y = float(p["my"]) + float(p["sy"]) * (r * z1 + np.sqrt(1.0 - r * r) * z2)
        return pd.DataFrame({"x": x, "y": y}), {"dv": "y", "predictor": "x"}
    if test_id == "two_way_anova":
        cells = _parse_cells(p["cells"])
        cols: list[np.ndarray] = []
        fa: list[str] = []
        fb: list[str] = []
        for a_label, b_label, ni, mi, si in cells:
            col = _moments(mi, si, ni)
            cols.append(col)
            fa += [a_label] * len(col)
            fb += [b_label] * len(col)
        df = pd.DataFrame({"dv": np.concatenate(cols), "fa": fa, "fb": fb})
        return df, {"dv": "dv", "factor_a": "fa", "factor_b": "fb"}
    raise ValueError(f"No summary-input route for '{test_id}'.")


def compute_summary(test_id: str, params: dict) -> dict:
    """Run the ordinary engine test on a synthesized dataset and return its Result
    (which already carries `steps`)."""
    from analyzer import TEST_REGISTRY

    if test_id not in SUPPORTED:
        raise ValueError(f"No summary-input route for '{test_id}'.")

    try:
        key = test_id + "|" + json.dumps(params, sort_keys=True, default=str)
    except TypeError:
        key = test_id + "|" + str(params)
    with _CACHE_LOCK:
        cached = _CACHE.get(key)
        if cached is not None:
            return copy.deepcopy(cached)

    df, run_params = build(test_id, params)
    entry = TEST_REGISTRY[test_id]
    res = entry["run"](df=df, dataset_id=None, **run_params)
    provenance.finalize(res, entry, test_id=test_id, dataset_id=None, params=run_params)
    with _CACHE_LOCK:
        if len(_CACHE) >= _CACHE_MAX:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = copy.deepcopy(res)
    return res
