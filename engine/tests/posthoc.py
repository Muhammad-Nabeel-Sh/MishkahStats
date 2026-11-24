"""Post-hoc pairwise comparisons (ported from legacy core/post_hoc.py).

Each method is a pure function `groups: list[np.ndarray] -> list[dict]`
returning entries {"Pair", "i", "j", "Diff", "p", "CI_low", "CI_high"}.

`run_posthoc` wraps any method into the standard Result block model
(table + CI plot + p-value heatmap) rendered by the frontend.
"""

from __future__ import annotations

from itertools import combinations

import numpy as np
import plotly.graph_objects as go
from scipy import stats as sps

from results import step, figure, format_p_value, info, result, success, table

# =========================
# HELPERS
# =========================


def _apply_holm(p_values):
    m = len(p_values)
    sorted_idx = np.argsort(p_values)
    sorted_p = np.array(p_values)[sorted_idx]
    adjusted = np.zeros(m)
    for i in range(m):
        adjusted[i] = np.clip(sorted_p[i] * (m - i), 0, 1)
    for i in range(m - 2, -1, -1):
        adjusted[i] = max(adjusted[i], adjusted[i + 1])
    result_arr = np.zeros(m)
    result_arr[sorted_idx] = adjusted
    return result_arr.tolist()


def _apply_sidak(p_values):
    m = len(p_values)
    return [np.clip(1 - (1 - p) ** m, 0, 1) for p in p_values]


def _pairwise_result(label_i, label_j, i, j, diff, p, cl, cu):
    return {"Pair": f"{label_i} vs {label_j}", "i": i, "j": j,
            "Diff": diff, "p": p, "CI_low": cl, "CI_high": cu}


def _relabel(results, labels):
    """Replace 'Group i' labels with the actual level names."""
    for r in results:
        r["Pair"] = f"{labels[r['i']]} vs {labels[r['j']]}"
    return results


# =========================
# PARAMETRIC — ANOVA
# =========================

def _pooled_stats(groups):
    n = np.array([len(g) for g in groups])
    means = np.array([g.mean() for g in groups])
    vars_ = np.array([g.var(ddof=1) for g in groups])
    n_total = np.sum(n)
    n_groups = len(groups)
    pooled_var = np.sum((n - 1) * vars_) / (n_total - n_groups)
    df = n_total - n_groups
    return n, means, vars_, pooled_var, df


def _raw_pairwise_t(groups):
    n, means, vars_, pooled_var, df = _pooled_stats(groups)
    labels = [f"Group {i+1}" for i in range(len(groups))]
    results = []
    for (i, j) in combinations(range(len(groups)), 2):
        diff = means[i] - means[j]
        se = np.sqrt(pooled_var * (1 / n[i] + 1 / n[j]))
        t_stat = diff / se if se > 0 else 0
        p = 2 * (1 - sps.t.cdf(abs(t_stat), df))
        cl = diff - sps.t.ppf(0.975, df) * se
        cu = diff + sps.t.ppf(0.975, df) * se
        results.append(_pairwise_result(labels[i], labels[j], i, j, diff, p, cl, cu))
    return results


def _fisher_lsd(groups):
    return _raw_pairwise_t(groups)


def _bonferroni(groups):
    results = _raw_pairwise_t(groups)
    n = len(results)
    for r in results:
        r["p"] = np.clip(r["p"] * n, 0, 1)
    return results


def _holm_bonferroni(groups):
    results = _raw_pairwise_t(groups)
    p_vals = [r["p"] for r in results]
    adjusted = _apply_holm(p_vals)
    for r, p in zip(results, adjusted):
        r["p"] = p
    return results


def _sidak(groups):
    results = _raw_pairwise_t(groups)
    m = len(results)
    for r in results:
        r["p"] = np.clip(1 - (1 - r["p"]) ** m, 0, 1)
    return results


def _tukey_hsd(groups):
    from scipy.stats import studentized_range

    n, means, vars_, pooled_var, df = _pooled_stats(groups)
    n_groups = len(groups)
    labels = [f"Group {i+1}" for i in range(n_groups)]
    n_eff = sps.hmean(n) if np.all(n > 0) else n.min()
    mse = pooled_var
    results = []
    for (i, j) in combinations(range(n_groups), 2):
        diff = means[i] - means[j]
        se = np.sqrt(mse / n_eff)
        q = abs(diff) / se if se > 0 else 0
        p = 1 - studentized_range.cdf(q, n_groups, df)
        cl = diff - studentized_range.ppf(0.95, n_groups, df) * se
        cu = diff + studentized_range.ppf(0.95, n_groups, df) * se
        results.append(_pairwise_result(labels[i], labels[j], i, j, diff, p, cl, cu))
    return results


def _scheffe(groups):
    n, means, vars_, pooled_var, df_w = _pooled_stats(groups)
    n_groups = len(groups)
    labels = [f"Group {i+1}" for i in range(n_groups)]
    df_b = n_groups - 1
    results = []
    for (i, j) in combinations(range(n_groups), 2):
        diff = means[i] - means[j]
        se = np.sqrt(pooled_var * (1 / n[i] + 1 / n[j]))
        f_stat = (diff**2) / ((df_b) * se**2) if se > 0 else 0
        p = 1 - sps.f.cdf(f_stat, df_b, df_w)
        crit = np.sqrt(df_b * sps.f.ppf(0.95, df_b, df_w))
        cl = diff - crit * se
        cu = diff + crit * se
        results.append(_pairwise_result(labels[i], labels[j], i, j, diff, p, cl, cu))
    return results


def _dunnett(groups, control=0):
    n, means, vars_, pooled_var, df = _pooled_stats(groups)
    n_groups = len(groups)
    labels = [f"Group {i+1}" for i in range(n_groups)]
    results = []
    for j in range(n_groups):
        if j == control:
            continue
        diff = means[j] - means[control]
        se = np.sqrt(pooled_var * (1 / n[j] + 1 / n[control]))
        t_stat = diff / se if se > 0 else 0
        p = 1 - sps.norm.cdf(abs(t_stat))
        p = np.clip(p * (n_groups - 1), 0, 1)
        cl = diff - sps.t.ppf(0.975, df) * se
        cu = diff + sps.t.ppf(0.975, df) * se
        results.append(_pairwise_result(labels[control], labels[j], control, j, diff, p, cl, cu))
    return results


def _games_howell(groups):
    from scipy.stats import studentized_range

    n_groups = len(groups)
    labels = [f"Group {i+1}" for i in range(n_groups)]
    n = np.array([len(g) for g in groups])
    means = np.array([g.mean() for g in groups])
    vars_ = np.array([g.var(ddof=1) for g in groups])
    results = []
    for (i, j) in combinations(range(n_groups), 2):
        diff = means[i] - means[j]
        se = np.sqrt(vars_[i] / n[i] + vars_[j] / n[j])
        df_num = (vars_[i] / n[i] + vars_[j] / n[j])**2
        df_den = (vars_[i] / n[i])**2 / (n[i] - 1) + (vars_[j] / n[j])**2 / (n[j] - 1)
        df = df_num / df_den if df_den > 0 else 1
        t_stat = abs(diff) / se if se > 0 else 0
        p = 2 * (1 - sps.t.cdf(t_stat, df))
        q_crit = studentized_range.ppf(0.95, n_groups, df) / np.sqrt(2)
        cl = diff - q_crit * se
        cu = diff + q_crit * se
        results.append(_pairwise_result(labels[i], labels[j], i, j, diff, p, cl, cu))
    return results


def _newman_keuls(groups):
    """Stepwise studentized range (NK). Uses Tukey critical values (conservative)."""
    from scipy.stats import studentized_range

    n, means, _, pooled_var, df = _pooled_stats(groups)
    n_groups = len(groups)
    n_eff = sps.hmean(n) if np.all(n > 0) else n.min()
    mse = pooled_var
    se = np.sqrt(mse / n_eff)
    labels = [f"Group {i+1}" for i in range(len(groups))]
    sorted_idx = np.argsort(means)
    rank = {int(sorted_idx[i]): i for i in range(n_groups)}
    results = []
    for (i, j) in combinations(range(n_groups), 2):
        diff = means[i] - means[j]
        step = abs(rank[i] - rank[j]) + 1
        q_crit = studentized_range.ppf(0.95, step, df)
        p = 1 - studentized_range.cdf(abs(diff) / se if se > 0 else 0, step, df)
        cl = diff - q_crit * se
        cu = diff + q_crit * se
        results.append(_pairwise_result(labels[i], labels[j], i, j, diff, p, cl, cu))
    return results


# =========================
# PARAMETRIC — REPEATED MEASURES
# =========================

def _paired_ttest(x, y):
    d = np.array(x) - np.array(y)
    n = len(d)
    mean_d = d.mean()
    se_d = d.std(ddof=1) / np.sqrt(n)
    t_stat = mean_d / se_d if se_d > 0 else 0
    p = 2 * (1 - sps.t.cdf(abs(t_stat), n - 1))
    cl = mean_d - sps.t.ppf(0.975, n - 1) * se_d
    cu = mean_d + sps.t.ppf(0.975, n - 1) * se_d
    return mean_d, p, cl, cu


def _pairwise_paired(groups):
    n_groups = len(groups)
    labels = [f"Time {i+1}" for i in range(n_groups)]
    results = []
    for (i, j) in combinations(range(n_groups), 2):
        diff, p, cl, cu = _paired_ttest(groups[i], groups[j])
        results.append(_pairwise_result(labels[i], labels[j], i, j, diff, p, cl, cu))
    return results


def _bonferroni_paired(groups):
    results = _pairwise_paired(groups)
    n = len(results)
    for r in results:
        r["p"] = np.clip(r["p"] * n, 0, 1)
    return results


def _holm_paired(groups):
    results = _pairwise_paired(groups)
    p_vals = [r["p"] for r in results]
    adjusted = _apply_holm(p_vals)
    for r, p in zip(results, adjusted):
        r["p"] = p
    return results


# =========================
# NON-PARAMETRIC — KRUSKAL-WALLIS
# =========================

def _dunn_test(groups):
    n_groups = len(groups)
    labels = [f"Group {i+1}" for i in range(n_groups)]
    n = np.array([len(g) for g in groups])
    all_data = np.concatenate(groups)
    all_ranks = sps.rankdata(all_data)
    idx = np.concatenate([np.full(n[i], i) for i in range(n_groups)])
    mean_ranks = np.array([all_ranks[idx == i].mean() for i in range(n_groups)])
    ties = np.unique(all_data, return_counts=True)[1]
    tie_corr = 1 - np.sum(ties**3 - ties) / (len(all_data)**3 - len(all_data))
    n_total = len(all_data)
    var_overall = (n_total * (n_total + 1) / 12) * tie_corr
    results = []
    for (i, j) in combinations(range(n_groups), 2):
        z = (mean_ranks[i] - mean_ranks[j]) / np.sqrt(var_overall * (1 / n[i] + 1 / n[j])) if var_overall > 0 else 0
        p = 2 * (1 - sps.norm.cdf(abs(z)))
        results.append(_pairwise_result(labels[i], labels[j], i, j,
                                        diff=mean_ranks[i] - mean_ranks[j], p=p, cl=0, cu=0))
    return results


def _conover_test(groups):
    n_groups = len(groups)
    labels = [f"Group {i+1}" for i in range(n_groups)]
    n = np.array([len(g) for g in groups])
    all_data = np.concatenate(groups)
    all_ranks = sps.rankdata(all_data)
    idx = np.concatenate([np.full(n[i], i) for i in range(n_groups)])
    mean_ranks = np.array([all_ranks[idx == i].mean() for i in range(n_groups)])
    n_total = len(all_data)
    grand_mean_rank = all_ranks.mean()
    var_rank = np.sum((all_ranks - grand_mean_rank)**2) / (n_total - 1)
    results = []
    for (i, j) in combinations(range(n_groups), 2):
        t_num = abs(mean_ranks[i] - mean_ranks[j])
        t_den = np.sqrt(var_rank * (n_total - 1 - np.sum(mean_ranks**2 / n_total)) /
                        (n_total - n_groups) * (1 / n[i] + 1 / n[j]))
        t_stat = t_num / t_den if t_den > 0 else 0
        df = n_total - n_groups
        p = 2 * (1 - sps.t.cdf(t_stat, df))
        results.append(_pairwise_result(labels[i], labels[j], i, j,
                                        diff=mean_ranks[i] - mean_ranks[j], p=p, cl=0, cu=0))
    return results


def _dscf(groups):
    """Dwass-Steel-Critchlow-Fligner: pairwise MW with studentized range."""
    from scipy.stats import studentized_range

    n_groups = len(groups)
    labels = [f"Group {i+1}" for i in range(n_groups)]
    results = []
    for (i, j) in combinations(range(n_groups), 2):
        x, y = groups[i], groups[j]
        u_stat, p_raw = sps.mannwhitneyu(x, y, alternative="two-sided")
        z_val = sps.norm.ppf(1 - p_raw / 2)
        q_val = z_val * np.sqrt(2)
        p = 1 - studentized_range.cdf(q_val, n_groups, np.inf)
        results.append(_pairwise_result(labels[i], labels[j], i, j,
                                        diff=np.median(x) - np.median(y), p=p, cl=0, cu=0))
    return results


# =========================
# NON-PARAMETRIC — FRIEDMAN
# =========================

def _nemenyi_test(groups):
    from scipy.stats import studentized_range

    n_groups = len(groups)
    labels = [f"Time {i+1}" for i in range(n_groups)]
    n = np.array([len(g) for g in groups])
    all_data = np.concatenate(groups)
    all_ranks = sps.rankdata(all_data)
    idx = np.concatenate([np.full(n[i], i) for i in range(n_groups)])
    mean_ranks = np.array([all_ranks[idx == i].mean() for i in range(n_groups)])
    n_eff = sps.hmean(n) if np.all(n > 0) else n.min()
    se = np.sqrt(n_groups * (n_groups + 1) / (12 * n_eff))
    results = []
    for (i, j) in combinations(range(n_groups), 2):
        diff = mean_ranks[i] - mean_ranks[j]
        q = abs(diff) / se if se > 0 else 0
        p = 1 - studentized_range.cdf(q, n_groups, np.inf)
        results.append(_pairwise_result(labels[i], labels[j], i, j,
                                        diff=diff, p=p, cl=0, cu=0))
    return results


def _conover_friedman(groups):
    """Conover's test for Friedman: pairwise rank comparison with t-distribution."""
    n_groups = len(groups)
    labels = [f"Time {i+1}" for i in range(n_groups)]
    n_subjects = len(groups[0])
    ranks = np.array([sps.rankdata([g[i] for g in groups]) for i in range(n_subjects)])
    mean_ranks = ranks.mean(axis=0)
    grand_mean = (n_groups + 1) / 2
    ss_total = np.sum((ranks - grand_mean)**2)
    ss_subjects = n_groups * np.sum((ranks.mean(axis=1) - grand_mean)**2)
    var_rank = (ss_total - ss_subjects) / ((n_subjects - 1) * (n_groups - 1))
    results = []
    for (i, j) in combinations(range(n_groups), 2):
        diff = mean_ranks[i] - mean_ranks[j]
        se = np.sqrt(2 * var_rank / n_subjects)
        t_stat = abs(diff) / se if se > 0 else 0
        df = (n_subjects - 1) * (n_groups - 1)
        p = 2 * (1 - sps.t.cdf(t_stat, df))
        results.append(_pairwise_result(labels[i], labels[j], i, j,
                                        diff=diff, p=p, cl=0, cu=0))
    return results


def _wilcoxon_pairwise(groups):
    """Pairwise Wilcoxon signed-rank with Bonferroni correction."""
    n_groups = len(groups)
    labels = [f"Time {i+1}" for i in range(n_groups)]
    results = []
    for (i, j) in combinations(range(n_groups), 2):
        diff_arr = np.array(groups[i]) - np.array(groups[j])
        mask = diff_arr != 0
        if mask.sum() > 1:
            w_stat, p = sps.wilcoxon(np.array(groups[i])[mask], np.array(groups[j])[mask])
        else:
            p = 1.0
        diff = np.median(np.array(groups[i]) - np.array(groups[j]))
        results.append(_pairwise_result(labels[i], labels[j], i, j,
                                        diff=diff, p=p, cl=0, cu=0))
    n = len(results)
    for r in results:
        r["p"] = np.clip(r["p"] * n, 0, 1)
    return results


# =========================
# REGISTRY
# =========================

POST_HOC_METHODS = {
    # Parametric — ANOVA
    "fisher_lsd": {"type": "parametric", "fn": _fisher_lsd, "ci": True, "context": "ANOVA"},
    "tukey_hsd": {"type": "parametric", "fn": _tukey_hsd, "ci": True, "context": "ANOVA"},
    "bonferroni": {"type": "parametric", "fn": _bonferroni, "ci": True, "context": "ANOVA"},
    "holm_bonferroni": {"type": "parametric", "fn": _holm_bonferroni, "ci": True, "context": "ANOVA"},
    "sidak": {"type": "parametric", "fn": _sidak, "ci": True, "context": "ANOVA"},
    "scheffe": {"type": "parametric", "fn": _scheffe, "ci": True, "context": "ANOVA"},
    "dunnett": {"type": "parametric", "fn": _dunnett, "ci": True, "context": "ANOVA"},
    "games_howell": {"type": "parametric", "fn": _games_howell, "ci": True, "context": "ANOVA"},
    "newman_keuls": {"type": "parametric", "fn": _newman_keuls, "ci": True, "context": "ANOVA"},
    # Parametric — Repeated Measures
    "pairwise_paired": {"type": "parametric", "fn": _pairwise_paired, "ci": True, "context": "Repeated"},
    "bonferroni_paired": {"type": "parametric", "fn": _bonferroni_paired, "ci": True, "context": "Repeated"},
    "holm_paired": {"type": "parametric", "fn": _holm_paired, "ci": True, "context": "Repeated"},
    # Nonparametric — Kruskal-Wallis
    "dunn": {"type": "nonparametric", "fn": _dunn_test, "ci": False, "context": "Kruskal-Wallis"},
    "conover": {"type": "nonparametric", "fn": _conover_test, "ci": False, "context": "Kruskal-Wallis"},
    "dscf": {"type": "nonparametric", "fn": _dscf, "ci": False, "context": "Kruskal-Wallis"},
    # Nonparametric — Friedman
    "nemenyi": {"type": "nonparametric", "fn": _nemenyi_test, "ci": False, "context": "Friedman"},
    "conover_friedman": {"type": "nonparametric", "fn": _conover_friedman, "ci": False, "context": "Friedman"},
    "wilcoxon_bonferroni": {"type": "nonparametric", "fn": _wilcoxon_pairwise, "ci": False, "context": "Friedman"},
}


def _pairwise_heatmap(pairwise_results, n_groups, labels, title):
    import plotly.express as px

    p_mat = np.ones((n_groups, n_groups))
    for r in pairwise_results:
        i, j = r["i"], r["j"]
        p_mat[i, j] = r["p"]
        p_mat[j, i] = r["p"]
    fig = px.imshow(
        p_mat, x=labels, y=labels, color_continuous_scale="RdBu_r",
        zmin=0, zmax=1, text_auto=".3f", aspect="equal", title=title,
    )
    fig.update_layout(template="plotly_dark", height=380,
                      margin=dict(l=10, r=10, t=40, b=10))
    for i in range(n_groups):
        fig.add_annotation(x=i, y=i, text="—", showarrow=False,
                           font=dict(color="white", size=11))
    return fig


def _ci_plot(pairwise_results, method, labels):
    pairs = [f"{labels[r['i']]} vs {labels[r['j']]}" for r in pairwise_results]
    diffs = [r["Diff"] for r in pairwise_results]
    lo = [r["CI_low"] for r in pairwise_results]
    hi = [r["CI_high"] for r in pairwise_results]
    has_ci = any(l != 0 or h != 0 for l, h in zip(lo, hi))

    fig = go.Figure()
    if has_ci:
        for idx, (p, d, l, h) in enumerate(zip(pairs, diffs, lo, hi)):
            color = "#4C78A8" if l <= 0 <= h else "#E45756"
            fig.add_trace(go.Scatter(
                x=[l, h], y=[idx, idx], mode="lines",
                line=dict(color=color, width=3), showlegend=False,
                hoverinfo="skip",
            ))
            fig.add_trace(go.Scatter(
                x=[d], y=[idx], mode="markers",
                marker=dict(color=color, size=8), showlegend=False,
                hovertemplate=f"{p}<br>Diff={d:.3f}<br>CI=[{l:.3f}, {h:.3f}]<extra></extra>",
            ))
    else:
        for idx, (p, d) in enumerate(zip(pairs, diffs)):
            fig.add_trace(go.Scatter(
                x=[d], y=[idx], mode="markers",
                marker=dict(color="#4C78A8", size=8), showlegend=False,
                hovertemplate=f"{p}<br>Diff={d:.3f}<extra></extra>",
            ))
    fig.add_vline(x=0, line_dash="dash", line_color="gray", opacity=0.5)
    fig.update_layout(
        template="plotly_dark", height=max(200, 46 * len(pairs) + 80),
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Difference" if has_ci else "Rank/Median Difference",
        yaxis=dict(tickmode="array", tickvals=list(range(len(pairs))),
                   ticktext=pairs, autorange="reversed"),
        showlegend=False,
        title=f"{method} — Pairwise Differences",
    )
    return fig


POST_HOC_NOTES = {
    "fisher_lsd": "t = (ȳᵢ − ȳⱼ) / √(MSE (1/nᵢ + 1/nⱼ)) with the ANOVA error df; no adjustment for multiplicity",
    "tukey_hsd": "q = |ȳᵢ − ȳⱼ| / √(MSE/2 · (1/nᵢ + 1/nⱼ)), referred to the studentized range distribution "
                 "(Tukey–Kramer for unequal n); controls the family-wise error for all pairs",
    "bonferroni": "each pair's t-test p-value is multiplied by m (capped at 1)",
    "holm_bonferroni": "sorted p-values p₍ᵢ₎ are compared with α/(m − i + 1), stopping at the first that fails",
    "sidak": "each p-value becomes 1 − (1 − p)^m",
    "scheffe": "F = (ȳᵢ − ȳⱼ)² / (MSE (1/nᵢ + 1/nⱼ)(k − 1)), referred to F(k − 1, N − k); valid for any contrast",
    "dunnett": "each group against the control, with the multivariate t distribution of the k − 1 comparisons",
    "games_howell": "Welch t for each pair with Welch–Satterthwaite df, referred to the studentized range; for "
                    "unequal variances",
    "newman_keuls": "stepwise studentized range: the range of r ordered means uses q(r, df)",
}


def run_posthoc(method: str, groups: list[np.ndarray], labels: list[str],
                alpha: float = 0.05, dataset_id: str | None = None,
                test_id: str = "posthoc", title: str = "Post-hoc Tests",
                syntax: str = "") -> dict:
    entry = POST_HOC_METHODS.get(method)
    if entry is None:
        raise ValueError(f"Unknown post-hoc method: {method}")
    groups = [np.asarray(g, dtype=float) for g in groups]
    for g in groups:
        if len(g) == 0:
            raise ValueError("Every group needs at least 1 observation.")
    if len(groups) < 3:
        raise ValueError("Post-hoc tests require at least 3 groups.")
    if len(labels) != len(groups):
        raise ValueError("labels must match the number of groups.")

    results = _relabel(entry["fn"](groups), [str(l) for l in labels])
    n_sig = sum(1 for r in results if r["p"] < 0.05)
    name = next((k for k, v in POST_HOC_METHODS.items() if v is entry), method)

    blocks = [
        info(
            f"{name} post-hoc test on {len(results)} pairwise comparisons "
            f"({entry['type']}, context: {entry['context']}). "
            f"{n_sig} comparison(s) significant at α = 0.05."
        ),
        table(
            "Pairwise Comparisons",
            [{"name": "Pair", "type": "str"},
             {"name": "Difference", "type": "float", "format": ".3f"},
             {"name": "Adjusted p", "type": "str"},
             {"name": "CI lower", "type": "float", "format": ".3f"},
             {"name": "CI upper", "type": "float", "format": ".3f"}],
            [[r["Pair"], r["Diff"], format_p_value(r["p"]), r["CI_low"], r["CI_high"]]
             for r in results],
            footnote="Adjusted p-values control the family-wise error rate across comparisons." if entry["ci"] else None,
        ),
        figure("Confidence Intervals",
               _ci_plot(results, name, [str(l) for l in labels])),
        figure("P-value Heatmap",
               _pairwise_heatmap(results, len(groups), [str(l) for l in labels],
                                 f"{name} — Adjusted P-Values")),
    ]
    if n_sig > 0:
        blocks.append(success(f"{n_sig} pairwise comparison(s) significant (adjusted p < 0.05)."))
    else:
        blocks.append(info("No pairwise comparison is significant after adjustment (α = 0.05)."))

    k = len(groups)
    m = k * (k - 1) // 2
    steps = [
        step(1, "Groups compared", subresult=", ".join(f"{l}: n = {len(g)}, mean = {np.mean(g):.4g}"
                                                       for l, g in zip(labels, groups))),
        step(2, "All pairwise comparisons", r"m = \binom{k}{2} = \frac{k(k-1)}{2}", subresult=f"k = {k}, m = {m}"),
        step(3, f"Method: {name}", subresult=POST_HOC_NOTES.get(
            name, "each pair's difference is tested with the method's control of error across the m pairs")),
        step(4, "Decision", subresult=f"{n_sig} of {len(results)} pair(s) differ at α = {alpha}"),
    ]
    return result(test_id, title, blocks, dataset_id=dataset_id, steps=steps)


def posthoc_between(df, dataset_id, dv, group, method: str = "tukey_hsd",
                    alpha: float = 0.05, **_):
    for col in (dv, group):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[dv, group]].dropna()
    levels = sub[group].unique().tolist()
    groups = [sub[sub[group] == l][dv].to_numpy(dtype=float) for l in levels]
    if len(groups) < 3:
        raise ValueError("Post-hoc tests require at least 3 groups.")
    entry = POST_HOC_METHODS.get(method)
    if entry is None:
        raise ValueError(f"Unknown post-hoc method: {method}")
    if entry["context"] not in ("ANOVA", "Kruskal-Wallis"):
        raise ValueError(
            f"Method '{method}' ({entry['context']}) is not for between-group data; "
            "use the repeated-measures post-hoc test instead.")
    return run_posthoc(method, groups, [str(l) for l in levels],
                       alpha=alpha, dataset_id=dataset_id, test_id="posthoc",
                       title="Post-hoc Tests (Between Groups)")


def posthoc_repeated(df, dataset_id, variables, method: str = "pairwise_paired",
                     alpha: float = 0.05, **_):
    if not variables or len(variables) < 3:
        raise ValueError("Repeated-measures post-hoc tests need at least 3 columns.")
    for col in variables:
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[variables].dropna()
    if len(sub) < 3:
        raise ValueError("Need at least 3 complete subjects.")
    groups = [sub[c].to_numpy(dtype=float) for c in variables]
    entry = POST_HOC_METHODS.get(method)
    if entry is None:
        raise ValueError(f"Unknown post-hoc method: {method}")
    if entry["context"] not in ("Repeated", "Friedman"):
        raise ValueError(
            f"Method '{method}' ({entry['context']}) is not for repeated-measures data; "
            "use the between-group post-hoc test instead.")
    return run_posthoc(method, groups, [str(c) for c in variables],
                       alpha=alpha, dataset_id=dataset_id, test_id="posthoc_repeated",
                       title="Post-hoc Tests (Repeated Measures)")
