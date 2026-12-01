"""Extra two-sample non-parametric tests (P1 quick wins).

Scale tests (Ansari–Bradley, Mood, Klotz) and location-scale tests (Lepage,
Cucconi). All are linear-rank or rank-combination tests for two independent
groups.

Implemented here are the tests whose statistics have clean, well-established
forms. The remaining plan items (Baumgartner–Weiss–Schindler, Epps–Singleton,
Fligner–Policello, Zhang) rely on special null distributions or implicit
weighting; they are intentionally deferred rather than shipped with approximate
formulas.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats as sps
import plotly.graph_objects as go

import cancellation
from results import figure, format_p_value, info, result, step, success, table, warning, num


def _two_samples(df, dv, group, group1=None, group2=None):
    for col in (dv, group):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[dv, group]].dropna()
    levels = sub[group].unique().tolist()
    if len(levels) < 2:
        raise ValueError("The grouping variable needs at least two levels.")
    g1 = group1 if group1 in levels else levels[0]
    g2 = group2 if (group2 in levels and group2 != g1) else next(l for l in levels if l != g1)
    a = sub[sub[group] == g1][dv].to_numpy(dtype=float)
    b = sub[sub[group] == g2][dv].to_numpy(dtype=float)
    if len(a) < 3 or len(b) < 3:
        raise ValueError("Each group needs at least three observations.")
    return a, b, str(g1), str(g2)


def _rank_statistic(scores: np.ndarray, n: int) -> tuple[float, float, float, float]:
    """Linear rank statistic W, its null mean/var, and z (group 1 = first n)."""
    N = len(scores)
    W = float(scores[:n].sum())
    mean = float(scores.mean())
    E = n * mean
    var = n * (N - n) / (N * (N - 1)) * float(((scores - mean) ** 2).sum())
    z = (W - E) / math.sqrt(var) if var > 0 else float("nan")
    return W, E, z, var


def _folded_ranks(r, N):
    return np.minimum(r, N + 1 - r)


def _mood_scores(r, N):
    return (r - (N + 1) / 2) ** 2


def _klotz_scores(r, N):
    # Klotz (1962): squared van der Waerden scores.
    return sps.norm.ppf(r / (N + 1)) ** 2


def _scale_blocks(dv, g1, g2, a, b, scores, z, pval, W, E, var):
    return [
        table(
            "Group statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Median", "type": "float", "format": ".3f"},
             {"name": "IQR", "type": "float", "format": ".3f"}],
            [[g1, len(a), float(np.median(a)), float(np.percentile(a, 75) - np.percentile(a, 25))],
             [g2, len(b), float(np.median(b)), float(np.percentile(b, 75) - np.percentile(b, 25))]],
        ),
        table(
            "Test statistic",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Rank-sum statistic", num(W, ".2f")],
                ["Expected under H₀", num(E, ".2f")],
                ["Variance under H₀", num(var, ".3f")],
                ["z", f"{z:.4f}" if np.isfinite(z) else "—"],
                ["p-value", format_p_value(pval) if np.isfinite(pval) else "—"],
            ],
        ),
    ]


def _scale_figure(dv, g1, g2, a, b, z):
    fig = go.Figure()
    fig.add_trace(go.Box(y=a, name=g1, boxmean="sd", marker_color="#4da3ff"))
    fig.add_trace(go.Box(y=b, name=g2, boxmean="sd", marker_color="#f58518"))
    fig.update_layout(template="plotly_dark", height=380, yaxis_title=dv,
                      title=f"{dv} by {group_label(g1, g2)} (scale z = {z:.2f})")
    return fig


def group_label(g1, g2):
    return f"{g1} vs {g2}"


# ── Ansari–Bradley (scale) ──────────────────────────────────────────────────

def ansari_bradley_test(df, dataset_id, dv, group, group1=None, group2=None,
                        alpha: float = 0.05, **_):
    a, b, g1, g2 = _two_samples(df, dv, group, group1, group2)
    pooled = np.concatenate([a, b])
    N = len(pooled)
    r = sps.rankdata(pooled, method="average")
    scores = _folded_ranks(r, N)
    W, E, z, var = _rank_statistic(scores, len(a))
    pval = 2 * sps.norm.sf(abs(z)) if np.isfinite(z) else np.nan

    blocks = _scale_blocks(dv, g1, g2, a, b, scores, z, pval, W, E, var)
    blocks.append(success(f"Significant difference in **spread** (p = {pval:.4f}).") if pval < alpha
                  else info(f"No significant difference in spread (p = {pval:.4f})."))
    blocks.append(figure("Boxplots", _scale_figure(dv, g1, g2, a, b, z)))
    steps = [
        step(1, "Pool and rank the observations", subresult=f"N = {N}"),
        step(2, "Ansari–Bradley scores",
             r"a_i = \min(r_i,\ N+1-r_i) \quad (\text{folded ranks, large near the centre})"),
        step(3, "Sum the scores in group 1",
             rf"W = \sum_{{i=1}}^{{{len(a)}}} a_i = {W:.2f}"),
        step(4, "Standardise",
             r"z = \frac{W - E(W)}{\sqrt{\mathrm{Var}(W)}} = " + (f"{z:.4f}" if np.isfinite(z) else "—")),
    ]
    return result("ansari_bradley_test", f"Ansari–Bradley Scale Test — {dv} by {group}",
                  blocks, dataset_id, steps=steps)


# ── Mood scale test ─────────────────────────────────────────────────────────

def mood_scale_test(df, dataset_id, dv, group, group1=None, group2=None,
                    alpha: float = 0.05, **_):
    a, b, g1, g2 = _two_samples(df, dv, group, group1, group2)
    pooled = np.concatenate([a, b])
    N = len(pooled)
    r = sps.rankdata(pooled, method="average")
    scores = _mood_scores(r, N)
    W, E, z, var = _rank_statistic(scores, len(a))
    pval = 2 * sps.norm.sf(abs(z)) if np.isfinite(z) else np.nan

    blocks = _scale_blocks(dv, g1, g2, a, b, scores, z, pval, W, E, var)
    blocks.append(success(f"Significant difference in **spread** (p = {pval:.4f}).") if pval < alpha
                  else info(f"No significant difference in spread (p = {pval:.4f})."))
    blocks.append(figure("Boxplots", _scale_figure(dv, g1, g2, a, b, z)))
    steps = [
        step(1, "Pool and rank the observations", subresult=f"N = {N}"),
        step(2, "Mood scores",
             r"m_i = \left(r_i - \frac{N+1}{2}\right)^2 \quad (\text{large in the tails})"),
        step(3, "Sum the scores in group 1", rf"M = {W:.2f}"),
        step(4, "Standardise",
             r"z = \frac{M - E(M)}{\sqrt{\mathrm{Var}(M)}} = " + (f"{z:.4f}" if np.isfinite(z) else "—")),
    ]
    return result("mood_scale_test", f"Mood Scale Test — {dv} by {group}",
                  blocks, dataset_id, steps=steps)


# ── Klotz (normal-scores scale) ─────────────────────────────────────────────

def klotz_test(df, dataset_id, dv, group, group1=None, group2=None,
               alpha: float = 0.05, **_):
    a, b, g1, g2 = _two_samples(df, dv, group, group1, group2)
    pooled = np.concatenate([a, b])
    N = len(pooled)
    r = sps.rankdata(pooled, method="average")
    scores = _klotz_scores(r, N)
    W, E, z, var = _rank_statistic(scores, len(a))
    pval = 2 * sps.norm.sf(abs(z)) if np.isfinite(z) else np.nan

    blocks = _scale_blocks(dv, g1, g2, a, b, scores, z, pval, W, E, var)
    blocks.append(success(f"Significant difference in **spread** (p = {pval:.4f}).") if pval < alpha
                  else info(f"No significant difference in spread (p = {pval:.4f})."))
    blocks.append(figure("Boxplots", _scale_figure(dv, g1, g2, a, b, z)))
    steps = [
        step(1, "Pool and rank the observations", subresult=f"N = {N}"),
        step(2, "Squared normal scores (Klotz 1962)",
             r"k_i = \left(\Phi^{-1}\!\left(\frac{r_i}{N+1}\right)\right)^2"),
        step(3, "Sum the scores in group 1", rf"K = {W:.2f}"),
        step(4, "Standardise",
             r"z = \frac{K - E(K)}{\sqrt{\mathrm{Var}(K)}} = " + (f"{z:.4f}" if np.isfinite(z) else "—")),
    ]
    return result("klotz_test", f"Klotz Scale Test — {dv} by {group}",
                  blocks, dataset_id, steps=steps)


# ── Lepage (location + scale) ───────────────────────────────────────────────

def lepage_test(df, dataset_id, dv, group, group1=None, group2=None,
                alpha: float = 0.05, **_):
    a, b, g1, g2 = _two_samples(df, dv, group, group1, group2)
    pooled = np.concatenate([a, b])
    N = len(pooled)
    n = len(a)
    r = sps.rankdata(pooled, method="average")

    # location: Wilcoxon rank-sum z
    _, _, z_loc, _ = _rank_statistic(r, n)
    # scale: Ansari–Bradley z
    _, _, z_scale, _ = _rank_statistic(_folded_ranks(r, N), n)

    L = z_loc**2 + z_scale**2
    pval = sps.chi2.sf(L, 2)

    blocks = [
        table(
            "Lepage decomposition",
            [{"name": "Component", "type": "str"}, {"name": "z", "type": "float", "format": ".4f"},
             {"name": "z²", "type": "float", "format": ".4f"}],
            [["Location (Wilcoxon)", z_loc, z_loc**2],
             ["Scale (Ansari–Bradley)", z_scale, z_scale**2]],
        ),
        table(
            "Lepage test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["Lepage L (χ²)", num(L, ".4f")], ["df", "2"], ["p-value", format_p_value(pval)]],
            footnote="H₀: same location **and** scale. Rejects if either differs.",
        ),
    ]
    blocks.append(success(f"Groups differ in location and/or scale (p = {pval:.4f}).") if pval < alpha
                  else info(f"No significant location/scale difference (p = {pval:.4f})."))
    blocks.append(figure("Density comparison", _scale_figure(dv, g1, g2, a, b, z_loc)))
    steps = [
        step(1, "Location component (Wilcoxon z)", subresult=f"z_L = {z_loc:.4f}"),
        step(2, "Scale component (Ansari–Bradley z)", subresult=f"z_S = {z_scale:.4f}"),
        step(3, "Lepage statistic", rf"L = z_L^2 + z_S^2 = {L:.4f} \sim \chi^2_2"),
    ]
    return result("lepage_test", f"Lepage Location–Scale Test — {dv} by {group}",
                  blocks, dataset_id, steps=steps)


def _rank_statistic_idx(scores: np.ndarray, sel_idx: np.ndarray, N: int):
    W = float(scores[sel_idx].sum())
    mean = float(scores.mean())
    n = len(sel_idx)
    E = n * mean
    var = n * (N - n) / (N * (N - 1)) * float(((scores - mean) ** 2).sum())
    z = (W - E) / math.sqrt(var) if var > 0 else float("nan")
    return W, E, z, var


# ── Cucconi (location–scale, permutation) ───────────────────────────────────

def cucconi_test(df, dataset_id, dv, group, group1=None, group2=None,
                 permutations: int = 1000, seed: int = 42, alpha: float = 0.05, **_):
    a, b, g1, g2 = _two_samples(df, dv, group, group1, group2)
    pooled = np.concatenate([a, b])
    N = len(pooled)
    n = len(a)
    ranks = sps.rankdata(pooled, method="average")
    # Cucconi (1968), in Marozzi's (2009) notation: U from the squared ranks of
    # group 1, V from its squared contrary ranks (N + 1 − R), and their correlation ρ.
    den = math.sqrt(n * (N - n) * (N + 1) * (2 * N + 1) * (8 * N + 11) / 5)
    rho = 2 * (N * N - 4) / ((2 * N + 1) * (8 * N + 11)) - 1
    base = n * (N + 1) * (2 * N + 1)

    def c_statistic(sel_idx):
        r1 = ranks[sel_idx]
        u = (6 * np.sum(r1 ** 2) - base) / den
        v = (6 * np.sum((N + 1 - r1) ** 2) - base) / den
        return (u * u + v * v - 2 * rho * u * v) / (2 * (1 - rho * rho))

    c_obs = c_statistic(np.arange(n))
    rng = np.random.default_rng(seed)
    B = int(max(200, permutations))
    null = np.empty(B)
    perm = np.arange(N)
    for i in cancellation.checked(range(B)):
        rng.shuffle(perm)
        null[i] = c_statistic(perm[:n])
    pval = (np.sum(null >= c_obs) + 1) / (B + 1)

    blocks = [
        table(
            "Cucconi location–scale test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Cucconi statistic C", num(c_obs, ".4f")],
                ["Permutation p-value", format_p_value(pval)],
                ["Permutations", f"{B:,}"],
            ],
            footnote="H₀: same location and scale. Robust to non-normality; p by permutation.",
        ),
        figure("Permutation null", go.Figure(go.Histogram(x=null, nbinsx=30,
               marker_color="#8a7bff")).update_layout(
               template="plotly_dark", height=340, xaxis_title="C under permutation",
               yaxis_title="count", title=f"Observed C = {c_obs:.2f}")),
    ]
    blocks.append(success(f"Groups differ in location/scale (p = {pval:.4f}).") if pval < alpha
                  else info(f"No significant location/scale difference (p = {pval:.4f})."))
    steps = [
        step(1, "Squared ranks and squared contrary ranks of group 1",
             r"U = \frac{6\sum R_i^2 - n_1(N+1)(2N+1)}{\sqrt{n_1 n_2 (N+1)(2N+1)(8N+11)/5}},\ "
             r"V = \frac{6\sum (N+1-R_i)^2 - n_1(N+1)(2N+1)}{\sqrt{n_1 n_2 (N+1)(2N+1)(8N+11)/5}}"),
        step(2, "Correlation of U and V", r"\rho = \frac{2(N^2-4)}{(2N+1)(8N+11)} - 1 = " + f"{rho:.4f}"),
        step(3, "Cucconi statistic", r"C = \frac{U^2 + V^2 - 2\rho UV}{2(1-\rho^2)} = " + f"{c_obs:.4f}"),
        step(4, "Permutation p-value", subresult=f"{format_p_value(pval)} ({B:,} permutations)"),
    ]
    return result("cucconi_test", f"Cucconi Location–Scale Test — {dv} by {group}",
                  blocks, dataset_id, steps=steps)

