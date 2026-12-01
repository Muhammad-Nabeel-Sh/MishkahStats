"""Exact / trend categorical tests (P1 quick wins).

Cochran–Armitage trend, Breslow–Day homogeneity, Bowker symmetry, exact
McNemar, and Fisher–Freeman–Halton for R×C tables. Pure ``(df, spec) -> Result``.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats as sps
import plotly.graph_objects as go

from results import figure, format_p_value, info, result, step, table, warning, num
from results import success as success_block


def _require(df, *cols):
    for c in cols:
        if c not in df.columns:
            raise ValueError(f"Column not found: {c}")


# ── Cochran–Armitage trend ──────────────────────────────────────────────────

def cochran_armitage(df, dataset_id, exposure, outcome, success=None,
                     alpha: float = 0.05, **_):
    _require(df, exposure, outcome)
    sub = df[[exposure, outcome]].dropna()
    out_levels = list(dict.fromkeys(sub[outcome].tolist()))
    if len(out_levels) != 2:
        raise ValueError("The outcome must be binary (two categories).")
    success = success if success in out_levels else out_levels[-1]

    exp_levels = list(dict.fromkeys(sub[exposure].tolist()))
    if pd.api.types.is_numeric_dtype(sub[exposure]):
        exp_levels = sorted(exp_levels)
    if len(exp_levels) < 2:
        raise ValueError("The exposure needs at least two ordered levels.")

    scores = np.arange(len(exp_levels), dtype=float)
    n = np.array([int((sub[exposure] == lv).sum()) for lv in exp_levels], dtype=float)
    x = np.array([int(((sub[exposure] == lv) & (sub[outcome] == success)).sum())
                  for lv in exp_levels], dtype=float)
    props = x / n

    N = float(n.sum())
    X = float(x.sum())
    p = X / N if N else np.nan
    T = float((scores * (x - n * p)).sum())
    var = p * (1 - p) * (float((n * scores**2).sum()) - (float((n * scores).sum())**2) / N)
    if var > 0:
        z = T / math.sqrt(var)
        pval = 2 * (1 - sps.norm.cdf(abs(z)))
    else:
        z, pval = np.nan, np.nan

    blocks = [
        table(
            "Proportions by exposure level",
            [{"name": "Exposure", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Successes", "type": "int"},
             {"name": "Proportion", "type": "float", "format": ".3f"}],
            [[str(lv), int(n[i]), int(x[i]), float(props[i])] for i, lv in enumerate(exp_levels)],
            footnote=f"Success = “{success}”. Exposure levels are ordered as shown.",
        ),
        table(
            "Cochran–Armitage trend test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Trend statistic (z)", f"{z:.4f}" if np.isfinite(z) else "—"],
                ["z² (1 df χ²)", f"{z**2:.4f}" if np.isfinite(z) else "—"],
                ["p-value", format_p_value(pval) if np.isfinite(pval) else "—"],
                ["Overall proportion", num(p, ".3f")],
            ],
            footnote="Tests a linear trend in the success proportion across ordered exposure.",
        ),
    ]
    if np.isfinite(pval) and pval < alpha:
        dirn = "increasing" if z > 0 else "decreasing"
        blocks.append(success_block(f"Significant {dirn} trend in the success proportion (p < {alpha})."))
    else:
        blocks.append(info(f"No significant linear trend (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[str(lv) for lv in exp_levels], y=props, mode="lines+markers",
                             line=dict(color="#4da3ff", width=3), marker=dict(size=8)))
    fig.update_layout(template="plotly_dark", height=380,
                      xaxis_title=exposure, yaxis_title=f"P({success})",
                      title="Proportion by level (trend)")
    blocks.append(figure("Trend", fig))

    steps = [
        step(1, "Set ordered exposure scores",
             subresult=", ".join(f"{lv}→{int(s)}" for lv, s in zip(exp_levels, scores))),
        step(2, "Trend statistic",
             r"T = \sum_i t_i (x_i - n_i \hat{p}) = " + f"{T:.4f}"),
        step(3, "Variance under H₀",
             r"\mathrm{Var}(T) = \hat{p}(1-\hat{p})\left(\sum n_i t_i^2 - "
             r"\frac{(\sum n_i t_i)^2}{N}\right) = " + f"{var:.4f}"),
        step(4, "Test statistic",
             r"z = \frac{T}{\sqrt{\mathrm{Var}(T)}} = " + (f"{z:.4f}" if np.isfinite(z) else "—")),
    ]
    return result("cochran_armitage", f"Cochran–Armitage Trend — {outcome} by {exposure}",
                  blocks, dataset_id, steps=steps)


# ── Breslow–Day homogeneity of odds ratios ──────────────────────────────────

def breslow_day(df, dataset_id, exposure, outcome, strata,
                alpha: float = 0.05, **_):
    _require(df, exposure, outcome, strata)
    sub = df[[exposure, outcome, strata]].dropna()
    # One orientation for every stratum: the higher (sorted) level is "exposed" /
    # "case". Taking levels in order of appearance flipped some strata's tables.
    lv_e = sorted(sub[exposure].unique().tolist(), key=lambda v: (str(type(v)), v))
    lv_o = sorted(sub[outcome].unique().tolist(), key=lambda v: (str(type(v)), v))
    if len(lv_e) != 2 or len(lv_o) != 2:
        raise ValueError("Breslow–Day needs a binary exposure and a binary outcome.")
    e2, e1 = lv_e
    o2, o1 = lv_o
    rows = []
    cells = []
    for s, g in sub.groupby(strata):
        a = int(((g[exposure] == e1) & (g[outcome] == o1)).sum())
        b = int(((g[exposure] == e1) & (g[outcome] == o2)).sum())
        c = int(((g[exposure] == e2) & (g[outcome] == o1)).sum())
        d = int(((g[exposure] == e2) & (g[outcome] == o2)).sum())
        if (a + b) == 0 or (c + d) == 0 or (a + c) == 0 or (b + d) == 0:
            continue
        cells.append((a, b, c, d))
        or_i = (a * d) / (b * c) if b * c > 0 else float("inf")
        rows.append([str(s), a, b, c, d, or_i])
    if len(cells) < 2:
        raise ValueError("Need at least two strata with both exposure groups and both outcomes.")

    numer = sum(a * d / (a + b + c + d) for a, b, c, d in cells)
    den = sum(b * c / (a + b + c + d) for a, b, c, d in cells)
    mh = numer / den if den else np.nan

    # Breslow & Day (1980): each stratum's expected exposed-case count under the
    # common MH odds ratio (a root of a quadratic), compared with the observed one.
    from statsmodels.stats.contingency_tables import StratifiedTable

    st_tab = StratifiedTable([np.array([[a, b], [c, d]], dtype=float) for a, b, c, d in cells])
    bdt = st_tab.test_equal_odds(adjust=False)
    bd, pval = float(bdt.statistic), float(bdt.pvalue)
    dof = len(cells) - 1

    blocks = [
        table(
            f"Per-stratum 2×2 tables (by {strata})",
            [{"name": "Stratum", "type": "str"}, {"name": "a", "type": "int"},
             {"name": "b", "type": "int"}, {"name": "c", "type": "int"},
             {"name": "d", "type": "int"}, {"name": "OR", "type": "float", "format": ".3f"}],
            rows,
            footnote=(f"a = exposed & case, b = exposed & non-case, c = unexposed & case, d = unexposed & non-case; "
                      f"exposed = {exposure} {e1}, case = {outcome} {o1}."),
        ),
        table(
            "Breslow–Day test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Mantel–Haenszel common OR", num(mh, ".4f")],
                ["Breslow–Day χ²", num(bd, ".4f")],
                ["df", str(dof)],
                ["p-value", format_p_value(pval)],
            ],
            footnote="H₀: a single common odds ratio across strata. p < α ⇒ the ORs are heterogeneous.",
        ),
    ]
    if pval < alpha:
        blocks.append(warning(f"Odds ratios differ across strata (p = {pval:.4f}); "
                              "consider effect modification / stratified analysis."))
    else:
        blocks.append(success_block("No evidence of heterogeneity — a common odds ratio is reasonable."))

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[r[5] for r in rows], y=[r[0] for r in rows],
                             mode="markers", marker=dict(size=10, color="#8a7bff")))
    fig.add_vline(x=mh, line_dash="dash", line_color="#ff6b6b")
    fig.update_layout(template="plotly_dark", height=360,
                      xaxis_title="Odds ratio", yaxis_title=strata,
                      title=f"Stratum odds ratios (MH common OR = {mh:.2f})")
    blocks.append(figure("Stratum odds ratios", fig))

    steps = [
        step(1, "Mantel–Haenszel common odds ratio",
             r"OR_{MH} = \frac{\sum a_i d_i / n_i}{\sum b_i c_i / n_i} = " + f"{mh:.4f}"),
        step(2, "Expected exposed cases under the common odds ratio",
             r"\frac{\tilde a_i(\tilde a_i - m_{1i} - n_{1i} + n_i)}{(n_{1i} - \tilde a_i)(m_{1i} - \tilde a_i)} = OR_{MH}"),
        step(3, "Breslow–Day statistic",
             r"BD = \sum_i \frac{(a_i - \tilde a_i)^2}{\operatorname{Var}(\tilde a_i)} = " + f"{bd:.4f}",
             subresult=f"χ²({dof}), p = {pval:.4g}"),
    ]
    return result("breslow_day", f"Breslow–Day — {outcome} by {exposure} across {strata}",
                  blocks, dataset_id, steps=steps)


# ── Bowker symmetry ─────────────────────────────────────────────────────────

def bowker_test(df, dataset_id, col1, col2, alpha: float = 0.05, **_):
    _require(df, col1, col2)
    sub = df[[col1, col2]].dropna()
    labels = sorted(set(sub[col1].unique()) | set(sub[col2].unique()))
    if len(labels) < 2:
        raise ValueError("Need at least two categories.")
    M = pd.crosstab(sub[col1], sub[col2]).reindex(index=labels, columns=labels, fill_value=0)
    arr = M.to_numpy()
    r = len(labels)
    stat = 0.0
    for i in range(r):
        for j in range(i + 1, r):
            nij, nji = arr[i, j], arr[j, i]
            if nij + nji > 0:
                stat += (nij - nji) ** 2 / (nij + nji)
    dof = r * (r - 1) // 2
    pval = sps.chi2.sf(stat, dof)

    blocks = [
        table(
            f"{col1} × {col2}",
            [{"name": col1, "type": "str"}] + [{"name": str(c), "type": "int"} for c in labels],
            [[str(lbl)] + [int(v) for v in arr[i]] for i, lbl in enumerate(labels)],
        ),
        table(
            "Bowker symmetry test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["χ²", num(stat, ".4f")], ["df", str(dof)], ["p-value", format_p_value(pval)]],
            footnote="H₀: the table is symmetric (nᵢⱼ = nⱼᵢ). p < α ⇒ asymmetric off-diagonal.",
        ),
    ]
    blocks.append(success_block("Symmetric table (no evidence against symmetry).") if pval >= alpha
                  else warning(f"Asymmetric table (p = {pval:.4f})."))

    steps = [
        step(1, "Build the square table",
             subresult=f"{r}×{r} table over categories {', '.join(str(x) for x in labels)}"),
        step(2, "Sum the off-diagonal asymmetries",
             r"\chi^2 = \sum_{i<j} \frac{(n_{ij}-n_{ji})^2}{n_{ij}+n_{ji}} = " + f"{stat:.4f}"),
        step(3, "Degrees of freedom",
             r"df = \frac{r(r-1)}{2} = " + str(dof)),
    ]
    return result("bowker_test", f"Bowker Symmetry — {col1} vs {col2}", blocks, dataset_id,
                  steps=steps)


# ── Exact McNemar ───────────────────────────────────────────────────────────

def mcnemar_exact_test(df, dataset_id, col1, col2, alpha: float = 0.05, **_):
    _require(df, col1, col2)
    sub = df[[col1, col2]].dropna()
    labels = sorted(set(sub[col1].unique()) | set(sub[col2].unique()))
    if len(labels) != 2:
        raise ValueError("McNemar needs paired binary variables.")
    l0, l1 = labels
    b = int(((sub[col1] == l0) & (sub[col2] == l1)).sum())
    c = int(((sub[col1] == l1) & (sub[col2] == l0)).sum())
    a = int(((sub[col1] == l0) & (sub[col2] == l0)).sum())
    d = int(((sub[col1] == l1) & (sub[col2] == l1)).sum())
    disc = b + c

    exact_p = sps.binomtest(b, disc, 0.5).pvalue if disc > 0 else 1.0
    # asymptotic (continuity-corrected) for comparison
    if disc > 0:
        chi2 = (abs(b - c) - 1) ** 2 / disc
        asym_p = sps.chi2.sf(chi2, 1)
    else:
        chi2, asym_p = np.nan, np.nan

    blocks = [
        table(
            "Paired table",
            [{"name": "", "type": "str"}, {"name": f"{col2}={l0}", "type": "int"},
             {"name": f"{col2}={l1}", "type": "int"}],
            [[f"{col1}={l0}", a, b], [f"{col1}={l1}", c, d]],
            footnote="Discordant cells b and c drive the test.",
        ),
        table(
            "Exact McNemar test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Discordant pairs (b + c)", str(disc)],
                ["Exact p-value (binomial)", format_p_value(exact_p)],
                ["Asymptotic χ² (continuity-corrected)", f"{chi2:.4f}" if np.isfinite(chi2) else "—"],
                ["Asymptotic p-value", format_p_value(asym_p) if np.isfinite(asym_p) else "—"],
            ],
            footnote="The exact test is preferred with few discordant pairs (< 25).",
        ),
    ]
    blocks.append(success_block(f"Change is significant (exact p = {exact_p:.4f}).") if exact_p < alpha
                  else info(f"No significant change (exact p = {exact_p:.4f})."))

    steps = [
        step(1, "Identify the discordant cells",
             subresult=f"b = {b} (change one way), c = {c} (change the other); b + c = {disc}"),
        step(2, "Exact distribution",
             r"b \sim \mathrm{Binomial}(b+c,\ 0.5)\ \text{under } H_0"),
        step(3, "Two-sided exact p-value",
             r"p = 2\sum_{k=0}^{\min(b,c)} \binom{b+c}{k}0.5^{b+c} = "
             + (format_p_value(exact_p) if disc > 0 else "—")),
    ]
    return result("mcnemar_exact_test", f"Exact McNemar — {col1} vs {col2}", blocks, dataset_id,
                  steps=steps)


# ── Fisher–Freeman–Halton (R×C exact) ───────────────────────────────────────

def _log_prob(tab, row_tot, col_tot, N):
    lp = sum(math.lgamma(t + 1) for t in row_tot) + sum(math.lgamma(t + 1) for t in col_tot)
    lp -= math.lgamma(N + 1)
    for row in tab:
        for x in row:
            lp -= math.lgamma(x + 1)
    return lp


def _enumerate_tables(row_tot, col_tot, cap=150000):
    """All non-negative integer tables with the given margins (capped)."""
    R, C = len(row_tot), len(col_tot)
    tables: list[list[list[int]]] = []
    cur = [[0] * C for _ in range(R)]

    def place(i, j, col_rem, row_left):
        if len(tables) > cap:
            return
        if i == R:
            if all(v == 0 for v in col_rem):
                tables.append([r[:] for r in cur])
            return
        if j == C - 1:
            if 0 <= row_left <= col_rem[j]:
                cur[i][j] = row_left
                new_rem = col_rem[:]
                new_rem[j] -= row_left
                place(i + 1, 0, new_rem, row_tot[i + 1] if i + 1 < R else 0)
                cur[i][j] = 0
            return
        for v in range(0, min(row_left, col_rem[j]) + 1):
            cur[i][j] = v
            new_rem = col_rem[:]
            new_rem[j] -= v
            place(i, j + 1, new_rem, row_left - v)
            cur[i][j] = 0

    place(0, 0, col_tot[:], row_tot[0])
    return tables


def _mc_table(row_tot, col_tot, rng):
    R, C = len(row_tot), len(col_tot)
    rem_row = list(row_tot)
    rem_col = list(col_tot)
    rem = sum(row_tot)
    out = [[0] * C for _ in range(R)]
    for i in range(R - 1):
        for j in range(C - 1):
            draws = rem_row[i]
            succ = rem_col[j]
            if draws <= 0 or succ <= 0 or rem <= 0:
                x = 0
            else:
                lo = max(0, draws - (rem - succ))
                hi = min(draws, succ)
                x = int(rng.integers(lo, hi + 1))  # uniform fallback
                # exact hypergeometric draw for correctness
                x = int(sps.hypergeom.rvs(rem, succ, draws))
            out[i][j] = x
            rem_row[i] -= x
            rem_col[j] -= x
            rem -= x
        out[i][C - 1] = rem_row[i]
        rem_col[C - 1] -= rem_row[i]
        rem -= rem_row[i]
    for j in range(C):
        out[R - 1][j] = rem_col[j]
    return out


def fisher_freeman_halton(df, dataset_id, row, column, sims: int = 2000,
                          seed: int = 42, alpha: float = 0.05, **_):
    _require(df, row, column)
    tab = pd.crosstab(df[row], df[column])
    if tab.shape[0] < 2 or tab.shape[1] < 2:
        raise ValueError("Need at least a 2×2 table.")
    row_tot = [int(v) for v in tab.sum(axis=1)]
    col_tot = [int(v) for v in tab.sum(axis=0)]
    N = int(tab.to_numpy().sum())
    obs = [[int(v) for v in r] for r in tab.to_numpy()]
    lp_obs = _log_prob(obs, row_tot, col_tot, N)

    tables = _enumerate_tables(row_tot, col_tot)
    n_tables = len(tables)
    if n_tables <= 150000 and n_tables > 0:
        total = 0.0
        for t in tables:
            lp = _log_prob(t, row_tot, col_tot, N)
            if lp <= lp_obs + 1e-9:
                total += math.exp(lp)
        pval = min(1.0, total)
        method = f"exact ({n_tables:,} tables)"
    else:
        rng = np.random.default_rng(seed)
        hits = 0
        for _ in range(int(sims)):
            t = _mc_table(row_tot, col_tot, rng)
            if _log_prob(t, row_tot, col_tot, N) <= lp_obs + 1e-9:
                hits += 1
        pval = (hits + 1) / (int(sims) + 1)
        method = f"Monte Carlo ({int(sims):,} tables)"

    dof = (len(row_tot) - 1) * (len(col_tot) - 1)
    chi2, chi2_p, _, expected = sps.chi2_contingency(tab.to_numpy())

    blocks = [
        table(
            f"{row} × {column}",
            [{"name": row, "type": "str"}] + [{"name": str(c), "type": "int"} for c in tab.columns],
            [[str(idx)] + [int(v) for v in r] for idx, r in zip(tab.index, tab.to_numpy())],
        ),
        table(
            "Exact test (Fisher–Freeman–Halton)",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Method", method],
                ["Exact p-value", format_p_value(pval)],
                ["χ² (for comparison)", num(chi2, ".4f")],
                ["χ² p-value", format_p_value(chi2_p)],
                ["Min expected count", num(expected.min(), ".2f")],
            ],
            footnote="Exact for any table; prefer it when expected counts are small.",
        ),
    ]
    blocks.append(success_block(f"Significant association (exact p = {pval:.4f}).") if pval < alpha
                  else info(f"No significant association (exact p = {pval:.4f})."))
    if expected.min() < 5:
        blocks.append(warning("Some expected counts are below 5 — the exact p-value is the reliable one here."))

    steps = [
        step(1, "Fix the observed margins",
             subresult=f"rows {row_tot}, cols {col_tot}, N = {N}"),
        step(2, "Probability of a table with these margins",
             r"P = \frac{\prod_i r_i!\prod_j c_j!}{N!\prod_{ij} n_{ij}!}"),
        step(3, f"Sum over tables no more likely than observed ({method})",
             subresult=f"exact p = {format_p_value(pval)}"),
    ]
    return result("fisher_freeman_halton", f"Fisher–Freeman–Halton — {row} × {column}",
                  blocks, dataset_id, steps=steps)
