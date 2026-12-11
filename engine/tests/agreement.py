"""Ported agreement / reliability tests (Phase 3 batch 5b).

Pure functions `df, spec -> Result`, mirroring the legacy widgets' compute
(features/widgets/agreement.py).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats as sps

from results import ci, figure, format_p_value, info, num, result, step, success, table, warning
from tests.categorical import _contingency_figure


def _kappa_interpretation(kappa):
    if kappa > 0.8:
        return "Almost Perfect Agreement"
    if kappa > 0.6:
        return "Substantial Agreement"
    if kappa > 0.4:
        return "Moderate Agreement"
    if kappa > 0.2:
        return "Fair Agreement"
    return "Slight/Poor Agreement"


def _square_table(df, c1, c2, test_name):
    sub = df[[c1, c2]].dropna()
    ct = pd.crosstab(sub[c1], sub[c2])
    t = ct.values.astype(float)
    if t.shape[0] != t.shape[1]:
        raise ValueError(f"{test_name} requires both variables to share the same categories.")
    labels = [str(l) for l in ct.index]
    return t, labels


def gwets_ac1(df, dataset_id, col1, col2, alpha: float = 0.05, **_):
    t, labels = _square_table(df, col1, col2, "Gwet's AC1")
    n = t.sum()
    k = len(labels)
    po = np.trace(t) / n
    pk = t.sum(axis=1) / n
    qk = t.sum(axis=0) / n
    pi_k = (pk + qk) / 2
    pe = np.sum(pi_k * (1 - pi_k)) / (k - 1) if k > 1 else 0.0
    ac1 = (po - pe) / (1 - pe) if pe < 1 else 0.0

    blocks = [
        table(
            "Gwet's AC1",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Observed agreement (pₒ)", num(po, ".4f")],
                ["Chance agreement (pₑ)", num(pe, ".4f")],
                ["AC1", num(ac1, ".4f")],
                ["Subjects", f"{int(n)}"],
                ["Categories", f"{k}"],
                ["Interpretation", _kappa_interpretation(ac1)],
            ],
            footnote="AC1 is less affected by prevalence than Cohen's κ.",
        ),
    ]
    if ac1 > 0.8:
        blocks.append(success("High agreement between raters."))
    elif ac1 > 0.4:
        blocks.append(info("Moderate agreement between raters."))
    else:
        blocks.append(info("Low agreement between raters."))

    blocks.append(figure("Agreement matrix",
                         _contingency_figure(t, labels, labels,
                                             title=f"{col1} × {col2}")))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: AC_1 = 0 \quad \text{vs} \quad H_1: AC_1 > 0"),
        step(2, "Observed agreement",
             rf"p_o = \frac{{\text{{diagonal sum}}}}{{n}} = "
             rf"\frac{{{po * n:.0f}}}{{{int(n)}}} = {po:.4f}"),
        step(3, "Chance agreement",
             rf"p_e = \frac{{1}}{{K - 1}} \sum_{{k=1}}^{{K}} \pi_k (1 - \pi_k) "
             rf"= {pe:.4f}, \quad K = {k}"),
        step(4, "Compute Gwet's AC1",
             rf"AC_1 = \frac{{p_o - p_e}}{{1 - p_e}} = "
             rf"\frac{{{po:.4f} - {pe:.4f}}}{{1 - {pe:.4f}}} = {ac1:.4f}"),
        step(5, "Interpretation",
             subresult=f"{_kappa_interpretation(ac1)} (Landis & Koch scale)."),
    ]
    return result("gwets_ac1", "Gwet's AC1", blocks,
                  dataset_id=dataset_id, steps=steps)


def _rater_matrix(df, variables):
    for col in variables:
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[variables].dropna()
    if len(sub) < 3:
        raise ValueError("Need at least 3 complete subjects.")
    codes, _ = pd.factorize(pd.concat([sub[c] for c in variables]).astype(str))
    # reshape codes back into columns, aligned to sub index
    split = np.split(codes, len(variables))
    return sub, np.column_stack(split), len(np.unique(codes))


def krippendorff_alpha(df, dataset_id, variables, level: str = "Nominal",
                       alpha: float = 0.05, **_):
    for col in variables:
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    # Missing ratings are allowed (Krippendorff's alpha is built for them): a unit
    # counts when at least two raters rated it.
    sub = df[list(variables)]
    sub = sub[sub.notna().sum(axis=1) >= 2]
    if len(sub) < 3:
        raise ValueError("Need at least 3 units rated by two or more raters.")
    n_subj, n_rat = sub.shape

    # Krippendorff (2011): the coincidence matrix o_ck counts, within each unit, every
    # ordered pair of values from different raters, weighted 1/(m_u - 1); then
    # D_o = sum o_ck d2(c,k) / n and D_e = sum n_c n_k d2(c,k) / (n (n - 1)).
    # Codes in value order (the shared rater matrix numbers categories by first
    # appearance, which is fine for nominal data but not for ordinal or interval).
    raw = sub[list(variables)]
    numeric = all(pd.api.types.is_numeric_dtype(raw[c]) for c in raw.columns)
    present = raw.notna().to_numpy()
    flat = raw.to_numpy(dtype=float) if numeric else raw.astype(str).to_numpy(dtype=object)
    value_of = np.sort(pd.unique(flat[present].ravel()))
    data = np.full(flat.shape, -1, dtype=int)                 # -1 marks a missing rating
    data[present] = np.searchsorted(value_of, flat[present])
    n_cat = len(value_of)
    if not numeric:
        if level == "Interval":
            raise ValueError("Interval Krippendorff's alpha needs numeric ratings.")
        value_of = np.arange(n_cat, dtype=float)
    value_of = value_of.astype(float)
    o = np.zeros((n_cat, n_cat))
    for s_ in range(n_subj):
        u = data[s_, :]
        u = u[u >= 0]
        m_u = len(u)
        if m_u < 2:
            continue
        for a_ in range(m_u):
            for b_ in range(m_u):
                if a_ != b_:
                    o[u[a_], u[b_]] += 1.0 / (m_u - 1)
    n_c = o.sum(axis=1)
    n_tot = n_c.sum()
    if level == "Nominal":
        d2 = 1.0 - np.eye(n_cat)
    elif level == "Ordinal":
        d2 = np.zeros((n_cat, n_cat))
        for c in range(n_cat):
            for k_ in range(n_cat):
                lo, hi = min(c, k_), max(c, k_)
                d2[c, k_] = (n_c[lo:hi + 1].sum() - (n_c[c] + n_c[k_]) / 2) ** 2
    else:
        d2 = (value_of[:, None] - value_of[None, :]) ** 2
    total_distance = float((o * d2).sum() / n_tot) if n_tot > 0 else 0.0           # D_o
    de = float((np.outer(n_c, n_c) * d2).sum() / (n_tot * (n_tot - 1))) if n_tot > 1 else 0.0  # D_e
    alpha_k = 1 - total_distance / de if de > 0 else 0.0
    interp = ("Poor" if alpha_k < 0.4 else "Fair" if alpha_k < 0.6
              else "Good" if alpha_k < 0.75 else "Excellent")

    blocks = [
        table(
            "Krippendorff's Alpha",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["α", num(alpha_k, ".4f")],
                ["Interpretation", interp],
                ["Observed disagreement (D_o)", num(total_distance, ".4f")],
                ["Expected disagreement (D_e)", num(de, ".4f")],
                ["Subjects", f"{n_subj}"],
                ["Raters", f"{n_rat}"],
                ["Missing ratings", f"{int((~present).sum())}"],
                ["Measurement level", level],
            ],
            footnote=("Units rated by fewer than two raters are left out; missing ratings are otherwise "
                      "allowed (Krippendorff 2011)."),
        ),
    ]
    blocks.append(success(f"Interpretation: {interp} reliability."))

    shown = np.where(data >= 0, data + 1, np.nan)
    fig = go.Figure(data=go.Heatmap(
        z=shown, colorscale="Blues",
        x=[f"R{r + 1}" for r in range(n_rat)],
        y=[f"S{s + 1}" for s in range(n_subj)],
        text=shown, texttemplate="%{text}", textfont={"size": 9}))
    fig.update_layout(template="plotly_dark", height=460,
                      xaxis_title="Rater", yaxis_title="Subject",
                      title="Agreement matrix (subject × rater; codes in value order)")
    blocks.append(figure("Agreement matrix", fig))

    steps = [
        step(1, "Coincidence matrix of pairable values",
             r"o_{ck} = \sum_u \frac{\#\{(c, k) \text{ pairs from different raters in unit } u\}}{m_u - 1},\quad "
             r"n_c = \sum_k o_{ck}",
             subresult=f"n = {n_tot:.0f} pairable values, {n_cat} categories, {level.lower()} metric"),
        step(2, "Observed disagreement", r"D_o = \frac{1}{n}\sum_{c,k} o_{ck}\,\delta^2_{ck}",
             subresult=f"D_o = {total_distance:.4f}"),
        step(3, "Expected disagreement", r"D_e = \frac{1}{n(n-1)}\sum_{c,k} n_c n_k\,\delta^2_{ck}",
             subresult=f"D_e = {de:.4f}"),
        step(4, "Compute Krippendorff's alpha",
             rf"\alpha = 1 - \frac{{D_o}}{{D_e}} = "
             rf"1 - \frac{{{total_distance:.4f}}}{{{de:.4f}}} = {alpha_k:.4f}"),
        step(5, "Design",
             subresult=f"{n_subj} subjects x {n_rat} raters; measurement level = {level}."),
        step(6, "Interpretation",
             subresult=f"{interp} reliability."),
    ]
    return result("krippendorff_alpha", "Krippendorff's Alpha", blocks,
                  dataset_id=dataset_id, steps=steps)


def icc(df, dataset_id, variables, icc_type: str = "ICC(1,1)",
        alpha: float = 0.05, **_):
    for col in variables:
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[variables].apply(pd.to_numeric, errors="coerce").dropna()
    data = sub.to_numpy()
    n_subj, n_rat = data.shape
    if n_subj < 3 or n_rat < 2:
        raise ValueError("Need at least 3 subjects and 2 raters.")

    grand = data.mean()
    ss_subj = n_rat * np.sum((data.mean(axis=1) - grand) ** 2)
    ss_rater = n_subj * np.sum((data.mean(axis=0) - grand) ** 2)
    ss_total = np.sum((data - grand) ** 2)
    ss_res = ss_total - ss_subj - ss_rater
    ss_within = ss_total - ss_subj

    ms_subj = ss_subj / (n_subj - 1)
    ms_rater = ss_rater / (n_rat - 1)
    ms_res = ss_res / ((n_subj - 1) * (n_rat - 1))
    ms_within = ss_within / (n_subj * (n_rat - 1))

    if icc_type == "ICC(1,1)":
        icc_val = (ms_subj - ms_within) / (ms_subj + (n_rat - 1) * ms_within)
        f_icc = ms_subj / ms_within
        df1, df2 = n_subj - 1, n_subj * (n_rat - 1)
    elif icc_type == "ICC(2,1)":
        icc_val = (ms_subj - ms_res) / (ms_subj + (n_rat - 1) * ms_res
                                        + n_rat * (ms_rater - ms_res) / n_subj)
        f_icc = ms_subj / ms_res
        df1, df2 = n_subj - 1, (n_subj - 1) * (n_rat - 1)
    else:
        icc_val = (ms_subj - ms_res) / (ms_subj + (n_rat - 1) * ms_res)
        f_icc = ms_subj / ms_res
        df1, df2 = n_subj - 1, (n_subj - 1) * (n_rat - 1)

    icc_val = float(np.clip(icc_val, -1, 1))
    p_icc = 1 - sps.f.cdf(f_icc, df1, df2) if np.isfinite(f_icc) else 1.0
    se_icc = np.sqrt((2 * (1 - icc_val)**2 * (1 + (n_rat - 1) * icc_val)**2)
                     / (n_rat * (n_rat - 1) * (n_subj - 1))) if n_subj > 1 else 0.0
    ci_low, ci_high = icc_val - 1.96 * se_icc, icc_val + 1.96 * se_icc

    blocks = [
        table(
            "Intraclass Correlation Coefficient",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                [icc_type, num(icc_val, ".4f")],
                ["F", num(f_icc, ".4f")],
                ["df", f"{df1}, {df2}"],
                ["p-value", format_p_value(p_icc)],
                ["95% CI", ci(ci_low, ci_high, ".4f")],
                ["Subjects", f"{n_subj}"],
                ["Raters", f"{n_rat}"],
            ],
        ),
    ]
    if icc_val > 0.75:
        blocks.append(success(f"{icc_type} indicates excellent reliability."))
    elif icc_val > 0.5:
        blocks.append(info(f"{icc_type} indicates moderate reliability."))
    else:
        blocks.append(info(f"{icc_type} indicates poor reliability."))

    subj_means = data.mean(axis=1)
    fig = go.Figure()
    for r in range(n_rat):
        fig.add_trace(go.Scatter(x=subj_means, y=data[:, r], mode="markers",
                                 name=f"Rater {r + 1}", marker=dict(size=6)))
    fig.add_trace(go.Scatter(x=[subj_means.min(), subj_means.max()],
                             y=[subj_means.min(), subj_means.max()],
                             mode="lines", name="Perfect agreement",
                             line=dict(color="#E45756", dash="dash")))
    fig.update_layout(template="plotly_dark", height=420,
                      xaxis_title="Subject mean across raters",
                      yaxis_title="Individual rater score",
                      title=f"{icc_type} = {icc_val:.3f}")
    blocks.append(figure("Rater agreement", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: ICC = 0 \quad \text{vs} \quad H_1: ICC > 0"),
        step(2, "ANOVA mean squares",
             rf"MS_B = {ms_subj:.4f}, \quad MS_R = {ms_rater:.4f}, \quad "
             rf"MS_E = {ms_res:.4f}"),
        step(3, f"Compute {icc_type}",
             rf"\text{{{icc_type}}} = {icc_val:.4f}"),
        step(4, "F-statistic and degrees of freedom",
             rf"F = {f_icc:.4f}, \quad df = ({df1},\, {df2})"),
        step(5, "Find the p-value",
             rf"p = {p_icc:.6f}"),
    ]
    if p_icc < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p_icc:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p_icc:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(7, "95% confidence interval",
                      rf"ICC \in [{ci_low:.4f},\, {ci_high:.4f}]"))
    return result("icc", "Intraclass Correlation Coefficient (ICC)", blocks,
                  dataset_id=dataset_id, steps=steps)


def cohens_kappa(df, dataset_id, col1, col2, alpha: float = 0.05, **_):
    sub = df[[col1, col2]].dropna()
    ct = pd.crosstab(sub[col1], sub[col2])
    t = ct.values.astype(float)
    n = t.sum()
    if n < 10:
        raise ValueError("Need at least 10 complete observations.")
    po = np.trace(t) / n
    pe = np.sum(t.sum(axis=1) * t.sum(axis=0)) / (n * n)
    kappa = (po - pe) / (1 - pe) if pe < 1 else 1.0
    labels = [str(l) for l in ct.index]

    # Square the table over the union of categories so the diagonal means agreement.
    cats = sorted(set(ct.index) | set(ct.columns), key=str)
    sq = ct.reindex(index=cats, columns=cats, fill_value=0).values.astype(float)
    from tests.tabulation import _kappa_se
    # CI from the large-sample SE (Fleiss, Cohen & Everitt 1969), as DescTools::CohenKappa;
    # the test of kappa = 0 uses the SE under H0.
    se = _kappa_se(sq, kappa, pe) if pe < 1 else 0.0
    zc = sps.norm.ppf(1 - alpha / 2)
    ci_lo, ci_hi = kappa - zc * se, kappa + zc * se
    r_m, c_m = sq.sum(axis=1) / n, sq.sum(axis=0) / n
    v0 = pe + pe ** 2 - float(np.sum(r_m * c_m * (r_m + c_m)))
    se0 = np.sqrt(max(v0, 0.0) / n) / (1 - pe) if pe < 1 else 0.0
    z = kappa / se0 if se0 > 0 else np.nan
    p = float(2 * sps.norm.sf(abs(z))) if se0 > 0 else np.nan
    # PABAK (Byrt, Bishop & Carlin 1993): kappa with uniform margins, (q·pₒ − 1)/(q − 1);
    # its CI is the Wilson interval for pₒ put through the same line.
    from statsmodels.stats.proportion import proportion_confint

    q_cat = len(cats)
    pabak = (q_cat * po - 1) / (q_cat - 1) if q_cat > 1 else np.nan
    po_lo, po_hi = proportion_confint(int(round(po * n)), int(n), alpha=alpha, method="wilson")
    pabak_lo, pabak_hi = ((q_cat * po_lo - 1) / (q_cat - 1), (q_cat * po_hi - 1) / (q_cat - 1)) \
        if q_cat > 1 else (np.nan, np.nan)

    blocks = [
        table(
            "Cohen's Kappa",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Observed agreement (pₒ)", num(po, ".4f")],
                ["Chance agreement (pₑ)", num(pe, ".4f")],
                ["κ", num(kappa, ".4f")],
                ["SE", num(se, ".4f")],
                [f"{1 - alpha:.0%} CI", ci(ci_lo, ci_hi, ".4f")],
                ["z (H₀: κ = 0)", num(z, ".3f")],
                ["p-value", format_p_value(p)],
                ["Interpretation", _kappa_interpretation(kappa)],
                ["PABAK (prevalence- and bias-adjusted κ)", num(pabak, ".4f")],
                [f"PABAK {1 - alpha:.0%} CI", ci(pabak_lo, pabak_hi, ".4f")],
                ["n", f"{int(n)}"],
            ],
            footnote="CI uses the large-sample SE of Fleiss, Cohen & Everitt (1969); "
                     "the z-test uses the SE under κ = 0. PABAK = (q·pₒ − 1)/(q − 1) for q "
                     "categories (2pₒ − 1 for two); a large gap between κ and PABAK points to "
                     "skewed prevalence or rater bias. Its CI maps the Wilson interval for pₒ.",
        ),
    ]
    blocks.append(success(f"Interpretation: {_kappa_interpretation(kappa)}."))
    blocks.append(figure("Agreement matrix",
                         _contingency_figure(t, labels, labels,
                                             title=f"{col1} × {col2}")))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{agreement is no better than chance} \quad \text{vs} \quad "
             r"H_1: \text{agreement exceeds chance}"),
        step(2, "Observed agreement",
             rf"p_o = \frac{{\text{{diagonal sum}}}}{{n}} = "
             rf"\frac{{{po * n:.0f}}}{{{int(n)}}} = {po:.4f}"),
        step(3, "Expected agreement by chance",
             rf"p_e = \frac{{\sum_i n_{{i\cdot}} n_{{\cdot i}}}}{{n^2}} = {pe:.4f}"),
        step(4, "Compute Cohen's kappa",
             rf"\kappa = \frac{{p_o - p_e}}{{1 - p_e}} = "
             rf"\frac{{{po:.4f} - {pe:.4f}}}{{1 - {pe:.4f}}} = {kappa:.4f}"),
        step(5, "Confidence interval and test",
             rf"\kappa \pm z_{{1-\alpha/2}} SE = {kappa:.4f} \pm {zc:.3f} \times {se:.4f} "
             rf"= [{ci_lo:.4f},\ {ci_hi:.4f}], \quad z = \kappa / SE_0 = {z:.3f}",
             subresult=f"p = {p:.6f}"),
        step(6, "Interpretation",
             subresult=f"{_kappa_interpretation(kappa)} (Landis & Koch scale)."),
    ]
    return result("cohens_kappa", "Cohen's Kappa (Agreement Analysis)", blocks,
                  dataset_id=dataset_id, steps=steps)


def fleiss_kappa(df, dataset_id, variables, alpha: float = 0.05, **_):
    sub, data, n_cat = _rater_matrix(df, variables)
    n_subj, n_rat = data.shape
    if n_rat < 3:
        raise ValueError("Fleiss' Kappa is for 3+ raters.")

    table_fk = np.zeros((n_subj, n_cat), dtype=float)
    for i in range(n_subj):
        for c in data[i]:
            table_fk[i, c] += 1

    N = n_rat * n_subj
    p_j = table_fk.sum(axis=0) / N
    P_i = ((table_fk**2).sum(axis=1) - n_rat) / (n_rat * (n_rat - 1))
    P_bar = P_i.mean()
    P_e = (p_j**2).sum()
    kappa = (P_bar - P_e) / (1 - P_e) if P_e < 1 else 0.0

    # Standard error under H0: kappa = 0 (Fleiss, Nee & Landis 1979), as irr::kappam.fleiss.
    q_j = 1 - p_j
    pq = float((p_j * q_j).sum())
    if pq > 0:
        se = (np.sqrt(2) / (pq * np.sqrt(n_subj * n_rat * (n_rat - 1)))
              * np.sqrt(max(pq ** 2 - float((p_j * q_j * (q_j - p_j)).sum()), 0.0)))
    else:
        se = 0.0
    z = kappa / se if se > 0 else 0.0
    p = 2 * (1 - sps.norm.cdf(abs(z)))

    blocks = [
        table(
            "Fleiss' Kappa",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["κ", num(kappa, ".4f")],
                ["SE", num(se, ".4f")],
                ["z", num(z, ".4f")],
                ["p-value", format_p_value(p)],
                ["Subjects", f"{n_subj}"],
                ["Raters", f"{n_rat}"],
                ["Categories", f"{n_cat}"],
                ["Interpretation", _kappa_interpretation(kappa)],
            ],
        ),
        table(
            "Category Marginals",
            [{"name": "Category", "type": "str"}, {"name": "p_j", "type": "float", "format": ".4f"}],
            [[f"Cat {j + 1}", p_j[j]] for j in range(n_cat)],
        ),
    ]
    blocks.append(success(f"Interpretation: {_kappa_interpretation(kappa)}."))

    fig = go.Figure(data=go.Heatmap(
        z=data, colorscale="Blues",
        x=[f"R{r + 1}" for r in range(n_rat)],
        y=[f"S{s + 1}" for s in range(n_subj)],
        text=data, texttemplate="%{text}", textfont={"size": 9}))
    fig.update_layout(template="plotly_dark", height=460,
                      xaxis_title="Rater", yaxis_title="Subject",
                      title="Ratings matrix (subject × rater)")
    blocks.append(figure("Ratings matrix", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \kappa = 0 \quad \text{vs} \quad H_1: \kappa \neq 0"),
        step(2, "Mean proportion of agreement",
             rf"\bar{{P}} = \frac{{1}}{{N}} \sum_i P_i = {P_bar:.4f}"),
        step(3, "Expected agreement by chance",
             rf"P_e = \sum_j p_j^2 = {P_e:.4f}"),
        step(4, "Compute Fleiss' kappa",
             rf"\kappa = \frac{{\bar{{P}} - P_e}}{{1 - P_e}} = "
             rf"\frac{{{P_bar:.4f} - {P_e:.4f}}}{{1 - {P_e:.4f}}} = {kappa:.4f}"),
        step(5, "Standard error and z-statistic",
             rf"SE(\kappa) = {se:.4f}, \quad z = \frac{{\kappa}}{{SE}} = {z:.4f}"),
        step(6, "Find the p-value",
             rf"p = 2\,(1 - \Phi(|{z:.4f}|)) = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("fleiss_kappa", "Fleiss' Kappa", blocks,
                  dataset_id=dataset_id, steps=steps)


def weighted_kappa(df, dataset_id, col1, col2, alpha: float = 0.05, **_):
    t, labels = _square_table(df, col1, col2, "Weighted Kappa")
    n_lev = t.shape[0]
    if n_lev < 2:
        raise ValueError("Weighted Kappa needs at least 2 categories.")
    weights = np.zeros((n_lev, n_lev))
    for i in range(n_lev):
        for j in range(n_lev):
            weights[i, j] = 1 - (i - j)**2 / (n_lev - 1)**2

    total = t.sum()
    prop = t / total if total > 0 else t
    po = (weights * prop).sum()
    row_m, col_m = prop.sum(axis=1), prop.sum(axis=0)
    pe = (weights * np.outer(row_m, col_m)).sum()
    wk = (po - pe) / (1 - pe) if pe < 1 else 0.0

    var_wk = (po * (1 - po)) / (total * (1 - pe)**2) if pe < 1 and total > 0 else 0.0
    se = np.sqrt(max(var_wk, 0.0))
    z = wk / se if se > 0 else 0.0
    p = 2 * (1 - sps.norm.cdf(abs(z)))

    po_unw = np.trace(prop)
    pe_unw = (row_m * col_m).sum()
    unw = (po_unw - pe_unw) / (1 - pe_unw) if pe_unw < 1 else 0.0

    blocks = [
        table(
            "Weighted Kappa (quadratic weights)",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Weighted κ", num(wk, ".4f")],
                ["Unweighted κ (comparison)", num(unw, ".4f")],
                ["p-value", format_p_value(p)],
                ["Interpretation", _kappa_interpretation(wk)],
                ["n", f"{int(total)}"],
            ],
        ),
    ]
    blocks.append(success(f"Interpretation: {_kappa_interpretation(wk)}."))
    blocks.append(figure("Agreement matrix",
                         _contingency_figure(t, labels, labels,
                                             title=f"{col1} × {col2}")))

    fig = go.Figure(data=go.Heatmap(
        z=weights, x=labels, y=labels, colorscale="Blues",
        text=[[f"{weights[i, j]:.2f}" for j in range(n_lev)] for i in range(n_lev)],
        texttemplate="%{text}"))
    fig.update_layout(template="plotly_dark", height=380,
                      title="Quadratic weight matrix")
    blocks.append(figure("Weight matrix", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \kappa_w = 0 \quad \text{vs} \quad H_1: \kappa_w \neq 0"),
        step(2, "Weighted observed agreement",
             rf"p_o = \sum_{{i,j}} w_{{ij}} p_{{ij}} = {po:.4f}"),
        step(3, "Weighted expected agreement",
             rf"p_e = \sum_{{i,j}} w_{{ij}} r_{{i}} c_{{j}} = {pe:.4f}"),
        step(4, "Compute the weighted kappa",
             rf"\kappa_w = \frac{{p_o - p_e}}{{1 - p_e}} = "
             rf"\frac{{{po:.4f} - {pe:.4f}}}{{1 - {pe:.4f}}} = {wk:.4f}"),
        step(5, "Standard error and z-statistic",
             rf"SE(\kappa_w) = {se:.4f}, \quad z = \frac{{\kappa_w}}{{SE}} = {z:.4f}"),
        step(6, "Find the p-value",
             rf"p = 2\,(1 - \Phi(|{z:.4f}|)) = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(8, "Unweighted comparison", rf"\kappa = {unw:.4f}"))
    return result("weighted_kappa", "Weighted Kappa", blocks,
                  dataset_id=dataset_id, steps=steps)


def bland_altman(df, dataset_id, col1, col2, alpha: float = 0.05, **_):
    for col in (col1, col2):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[col1, col2]].apply(pd.to_numeric, errors="coerce").dropna()
    if len(sub) < 5:
        raise ValueError("Need at least 5 paired observations.")
    m1 = sub[col1].to_numpy(dtype=float)
    m2 = sub[col2].to_numpy(dtype=float)
    mean_pair = (m1 + m2) / 2
    diff_pair = m1 - m2
    mean_diff = np.mean(diff_pair)
    sd_diff = np.std(diff_pair, ddof=1)
    upper_loa = mean_diff + 1.96 * sd_diff
    lower_loa = mean_diff - 1.96 * sd_diff
    n_outside = int(np.sum((diff_pair > upper_loa) | (diff_pair < lower_loa)))
    n_ba = len(diff_pair)
    t_ba = sps.t.ppf(0.975, n_ba - 1)
    bias_se = sd_diff / np.sqrt(n_ba)
    bias_lo, bias_hi = mean_diff - t_ba * bias_se, mean_diff + t_ba * bias_se
    # Approximate CI of each limit: SE = s_d * sqrt(3/n) (Bland & Altman 1986).
    loa_se = sd_diff * np.sqrt(3.0 / n_ba)

    blocks = [
        table(
            "Bland-Altman Analysis",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Mean difference (bias)", num(mean_diff, ".4f")],
                ["Bias 95% CI", ci(bias_lo, bias_hi, ".4f")],
                ["SD of differences", num(sd_diff, ".4f")],
                ["Upper LoA (+1.96 SD)", num(upper_loa, ".4f")],
                ["Upper LoA 95% CI", ci(upper_loa - t_ba * loa_se, upper_loa + t_ba * loa_se, ".4f")],
                ["Lower LoA (−1.96 SD)", num(lower_loa, ".4f")],
                ["Lower LoA 95% CI", ci(lower_loa - t_ba * loa_se, lower_loa + t_ba * loa_se, ".4f")],
                ["Points outside LoA", f"{n_outside} / {len(sub)}"],
            ],
            footnote=f"Limits of agreement: {mean_diff:.3f} ± 1.96 × {sd_diff:.3f}. By "
                     "construction about 5% of differences fall outside them.",
        ),
    ]
    blocks.append(info(
        f"Bias = {mean_diff:.3f} (95% CI {bias_lo:.3f} to {bias_hi:.3f}); 95% of differences "
        f"are expected between {lower_loa:.3f} and {upper_loa:.3f}. Whether the methods are "
        "interchangeable depends on whether differences this large are clinically acceptable, "
        "which you must judge against a limit set in advance."))

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=mean_pair, y=diff_pair, mode="markers",
                             name="Differences",
                             marker=dict(color="rgba(100,150,255,0.7)", size=8)))
    fig.add_hline(y=mean_diff, line_dash="solid", line_color="#21c354",
                  annotation_text=f"Bias = {mean_diff:.3f}")
    fig.add_hline(y=upper_loa, line_dash="dash", line_color="#E45756",
                  annotation_text=f"+1.96 SD = {upper_loa:.3f}")
    fig.add_hline(y=lower_loa, line_dash="dash", line_color="#E45756",
                  annotation_text=f"−1.96 SD = {lower_loa:.3f}")
    fig.update_layout(template="plotly_dark", height=440,
                      xaxis_title="Mean of two measurements",
                      yaxis_title=f"Difference ({col1} − {col2})")
    blocks.append(figure("Bland-Altman plot", fig))

    steps = [
        step(1, "Compute the paired differences",
             subresult=f"d_i = {col1} - {col2} for n = {len(sub)} subjects."),
        step(2, "Mean difference (bias)",
             rf"\bar{{d}} = \frac{{1}}{{n}} \sum_i d_i = {mean_diff:.4f}"),
        step(3, "Standard deviation of the differences",
             rf"s_d = {sd_diff:.4f}"),
        step(4, "Limits of agreement",
             rf"\bar{{d}} \pm 1.96\, s_d = {mean_diff:.4f} \pm {1.96 * sd_diff:.4f} "
             rf"= [{lower_loa:.4f},\, {upper_loa:.4f}]"),
        step(5, "Points outside the limits",
             subresult=f"{n_outside} of {len(sub)} points "
                       f"({n_outside / len(sub):.1%}) lie outside the LoA."),
        step(6, "Interpretation",
             subresult="Compare the limits of agreement (and their CIs) with the largest "
                       "difference that is clinically acceptable; the share of points outside "
                       "the limits is about 5% by construction and is not itself a verdict."),
    ]
    return result("bland_altman", "Bland-Altman Analysis", blocks,
                  dataset_id=dataset_id, steps=steps)


# =========================
# SEM & MDC
# =========================

def sem_mdc(df, dataset_id, variables, alpha: float = 0.05, **_):
    for col in variables:
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[variables].apply(pd.to_numeric, errors="coerce").dropna()
    data = sub.to_numpy()
    n_subj, n_obs = data.shape

    if n_obs < 2:
        raise ValueError("SEM/MDC requires at least 2 measurements (test-retest design).")

    grand = data.mean()
    ss_subj = n_obs * np.sum((data.mean(axis=1) - grand) ** 2)
    ss_total = np.sum((data - grand) ** 2)
    ss_within = ss_total - ss_subj
    ms_within = ss_within / (n_subj * (n_obs - 1)) if n_subj > 1 and n_obs > 1 else 0.0
    sd_pooled = np.sqrt(np.mean(np.var(data, axis=0, ddof=1)))

    icc_val = (ss_subj / (n_subj - 1) - ms_within) / (ss_subj / (n_subj - 1) + (n_obs - 1) * ms_within) if ms_within > 0 else 0.0
    icc_val = float(np.clip(icc_val, -1, 1))

    sem_abs = sd_pooled * np.sqrt(1 - icc_val) if icc_val < 1 else 0.0
    cv_pooled = sd_pooled / abs(grand) * 100 if abs(grand) > 1e-12 else float("inf")
    sem_rel = (sem_abs / abs(grand) * 100) if abs(grand) > 1e-12 else float("inf")

    z_crit = sps.norm.ppf(1 - alpha / 2)
    mdc_abs = z_crit * np.sqrt(2) * sem_abs
    mdc_rel = (mdc_abs / abs(grand) * 100) if abs(grand) > 1e-12 else float("inf")
    mdc_pct = (mdc_abs / sd_pooled * 100) if sd_pooled > 1e-12 else float("inf")

    blocks = [
        table("Measurement Error",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [
                  ["ICC", num(icc_val, ".4f")],
                  ["Pooled SD", num(sd_pooled, ".4f")],
                  ["SEM (absolute)", num(sem_abs, ".4f")],
                  ["SEM (relative %)", f"{sem_rel:.2f}%"],
                  ["MDC (absolute)", num(mdc_abs, ".4f")],
                  ["MDC (relative %)", f"{mdc_rel:.2f}%"],
                  ["MDC (% of SD)", f"{mdc_pct:.2f}%"],
                  ["Confidence level", num((1 - alpha), ".0%")],
              ],
              footnote="SEM = SD × √(1 − ICC). MDC = z × √2 × SEM. MDC represents the minimum change needed to be considered real (not measurement error)."),
    ]
    if mdc_abs > 0:
        blocks.append(info(
            f"A change exceeding {mdc_abs:.3f} ({mdc_rel:.1f}%) is needed to be confident it reflects true change, not measurement error."))

    steps = [
        step(1, "Variance components",
             rf"ICC = {icc_val:.4f}, \quad s_{{pooled}} = {sd_pooled:.4f}"),
        step(2, "Standard error of measurement",
             rf"SEM = s_{{pooled}} \sqrt{{1 - ICC}} = "
             rf"{sd_pooled:.4f} \times \sqrt{{1 - {icc_val:.4f}}} = {sem_abs:.4f}"),
        step(3, "Minimal detectable change",
             rf"MDC = z_{{1-\alpha/2}} \sqrt{{2}}\, SEM = "
             rf"{z_crit:.4f} \times \sqrt{{2}} \times {sem_abs:.4f} = {mdc_abs:.4f}"),
        step(4, "Relative measures",
             rf"SEM\% = {sem_rel:.2f}\%, \quad MDC\% = {mdc_rel:.2f}\%"),
        step(5, "Interpretation",
             subresult=f"A change exceeding {mdc_abs:.3f} ({mdc_rel:.1f}%) is likely real."),
    ]
    return result("sem_mdc", "SEM & MDC (Measurement Error)", blocks,
                  dataset_id=dataset_id, steps=steps)


# =========================
# INTRA-RATER RELIABILITY
# =========================

def intra_rater_reliability(df, dataset_id, col1, col2, alpha: float = 0.05, **_):
    for col in (col1, col2):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[col1, col2]].dropna()
    if len(sub) < 5:
        raise ValueError("Need at least 5 paired observations for test-retest reliability.")

    x = sub[col1].to_numpy(dtype=float)
    y = sub[col2].to_numpy(dtype=float)
    n = len(sub)

    diff = x - y
    mean_diff = np.mean(diff)
    sd_diff = np.std(diff, ddof=1)
    se_diff = sd_diff / np.sqrt(n)
    mean_abs = np.mean(np.abs(diff))

    pearson_r, p_r = sps.pearsonr(x, y)
    icc_val = pearson_r  # For two-way random, ICC(2,1) = Pearson r when no systematic bias

    loa_upper = mean_diff + 1.96 * sd_diff
    loa_lower = mean_diff - 1.96 * sd_diff
    n_outside = int(np.sum((diff > loa_upper) | (diff < loa_lower)))

    t_stat, p_t = sps.ttest_rel(x, y)

    blocks = [
        table("Test-Retest Reliability",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [
                  ["n", f"{n}"],
                  ["Pearson r", num(pearson_r, ".4f")],
                  ["p-value (r ≠ 0)", format_p_value(p_r)],
                  ["Mean difference (bias)", num(mean_diff, ".4f")],
                  ["SD of differences", num(sd_diff, ".4f")],
                  ["Mean absolute difference", num(mean_abs, ".4f")],
                  ["Paired t-test p-value", format_p_value(p_t)],
                  ["Upper LoA", num(loa_upper, ".4f")],
                  ["Lower LoA", num(loa_lower, ".4f")],
                  ["Points outside LoA", f"{n_outside} / {n}"],
              ]),
    ]
    if abs(mean_diff) > 0 and p_t < alpha:
        blocks.append(warning(
            f"Systematic bias detected ({format_p_value(p_t)}). "
            "The rater may show a consistent shift between test and retest."))
    elif pearson_r > 0.75:
        blocks.append(success(
            f"Good test-retest reliability (r = {pearson_r:.3f}, no significant bias)."))
    else:
        blocks.append(info(
            f"Moderate test-retest reliability (r = {pearson_r:.3f}). Consider investigation."))

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="markers", name="Observations",
                             marker=dict(color="rgba(100,150,255,0.7)", size=8)))
    lims = [min(x.min(), y.min()), max(x.max(), y.max())]
    fig.add_trace(go.Scatter(x=lims, y=lims, mode="lines", name="Identity",
                             line=dict(color="#E45756", dash="dash")))
    fig.update_layout(template="plotly_dark", height=400,
                      xaxis_title=f"{col1} (test)", yaxis_title=f"{col2} (retest)",
                      title="Test-Retest Scatter")
    blocks.append(figure("Test-retest scatter", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \rho = 0 \quad \text{vs} \quad H_1: \rho \neq 0"),
        step(2, "Paired differences",
             rf"\bar{{d}} = {mean_diff:.4f}, \quad s_d = {sd_diff:.4f}"),
        step(3, "Pearson correlation between test and retest",
             rf"r = {pearson_r:.4f}, \quad p = {p_r:.6f}"),
        step(4, "Paired t-test for systematic bias",
             rf"t = {t_stat:.4f}, \quad df = n - 1 = {n - 1}, \quad p = {p_t:.6f}"),
        step(5, "Limits of agreement",
             rf"\bar{{d}} \pm 1.96\, s_d = [{loa_lower:.4f},\, {loa_upper:.4f}]"),
    ]
    if p_t < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p_t:.6f} < \alpha = {alpha} \rightarrow "
                          rf"\text{{systematic bias present}}."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p_t:.6f} \geq \alpha = {alpha} \rightarrow "
                          rf"\text{{no evidence of systematic bias}}."))
    return result("intra_rater_reliability", "Intra-Rater Reliability (Test-Retest)", blocks,
                  dataset_id=dataset_id, steps=steps)
