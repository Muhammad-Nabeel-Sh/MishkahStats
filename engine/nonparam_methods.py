"""Extended non-parametric analyses (R-backed).

Two-sample location/scale tests (Baumgartner–Weiss–Schindler, Siegel–Tukey,
Moses, Conover squared-ranks, exact Wilcoxon, Cox–Stuart, Pitman–Morgan) and
k-sample tests (Brown–Forsythe, Alexander–Govern, Van der Waerden,
k-sample Anderson–Darling, Quade, Durbin, Skillings–Mack).

R handlers live in ``engine/r_scripts/nonparam.R``; this module is registered
declaratively through ``r_registry_extra``.
"""

from __future__ import annotations

from typing import Any

from results import format_p_value, info, result, step, success, table, warning, num


# ── field helpers (mirror analyzer._role/_num/_sel shapes) ──────────────────

def _role(name: str, label: str, required: bool = True) -> dict:
    return {"name": name, "label": label, "kind": "variable", "required": required}


def _num(name: str, label: str, default, lo=None, hi=None, step_=None) -> dict:
    f = {"name": name, "label": label, "kind": "number", "default": default}
    if lo is not None:
        f["min"] = lo
    if hi is not None:
        f["max"] = hi
    if step_ is not None:
        f["step"] = step_
    return f


_ALPHA = _num("alpha", "Alpha", 0.05, 0.001, 0.2, 0.005)


# ── per-action metadata: title, hypotheses, statistic formula ───────────────

_META: dict[str, dict[str, str]] = {
    "bws_test": {
        "title": "Baumgartner–Weiss–Schindler Test",
        "hyp": r"H_0: F = G \quad\text{vs}\quad H_1: F \neq G",
        "formula": r"B = \sum_{i=1}^{n_1}\sum_{j=1}^{n_2} \phi_{ij},"
                   r"\quad \phi_{ij} = \frac{(R_i - j)^2 - \ldots}{\ldots}",
    },
    "siegel_tukey": {
        "title": "Siegel–Tukey Test for Scale",
        "hyp": r"H_0: \frac{\sigma_1}{\sigma_2} = 1 \quad\text{vs}\quad "
               r"H_1: \frac{\sigma_1}{\sigma_2} \neq 1",
        "formula": r"ST = \sum_{i \in \text{sample 1}} R^{ST}_i,\quad R^{ST}: 1 \text{ to the smallest, } 2,3 \text{ to the two largest, } 4,5 \text{ to the next smallest, } \ldots",
    },
    "moses_test": {
        "title": "Moses Test of Extreme Reactions",
        "hyp": r"H_0: \text{equal dispersion} \quad\text{vs}\quad "
               r"H_1: \text{greater spread in one group}",
        "formula": r"S = \sum_i R_i \;(\text{span ranks of the target group})",
    },
    "conover_squared_ranks": {
        "title": "Conover Squared-Ranks Test (Scale)",
        "hyp": r"H_0: \frac{V(Y_1)}{V(Y_2)} = 1 \quad\text{vs}\quad "
               r"H_1: \frac{V(Y_1)}{V(Y_2)} \neq 1",
        "formula": r"Z = \frac{\sum_i R_i^2 - E\!\left[\sum R_i^2\right]}"
                   r"{\sqrt{\operatorname{Var}\!\left[\sum R_i^2\right]}}",
    },
    "fligner_policello": {
        "title": "Fligner–Policello Test",
        "hyp": r"H_0: P(X > Y) = \tfrac{1}{2} \quad\text{vs}\quad "
               r"H_1: P(X > Y) \neq \tfrac{1}{2}",
        "formula": r"FP = \frac{\bar{P} - \bar{Q}}"
                   r"{\sqrt{V_P/m + V_Q/n}}",
    },
    "cvm_two_sample": {
        "title": "Two-Sample Cramér–von Mises Test",
        "hyp": r"H_0: F = G \quad\text{vs}\quad H_1: F \neq G",
        "formula": r"T = \frac{mn}{N^2}\sum_{i=1}^{N}\big(F_m(z_i) - F_n(z_i)\big)^2",
    },
    "epps_singleton": {
        "title": "Epps–Singleton Test",
        "hyp": r"H_0: F = G \quad\text{vs}\quad H_1: F \neq G",
        "formula": r"W = \mathbf{d}'\!\left[\left(\tfrac{1}{m}+\tfrac{1}{n}\right)V\right]^{-1}\!\mathbf{d}",
    },
    "zhang_two_sample": {
        "title": "Omnibus ECDF Two-Sample Tests (CvM, AD, KL)",
        "hyp": r"H_0: F = G \quad\text{vs}\quad H_1: F \neq G",
        "formula": r"Z = \frac{mn}{N^2}\sum_i w_i\,\big(F_m(z_i) - F_n(z_i)\big)^2",
    },
    "exact_wilcoxon": {
        "title": "Exact Wilcoxon–Mann–Whitney Test",
        "hyp": r"H_0: F = G \quad\text{vs}\quad H_1: F \neq G",
        "formula": r"Z = \frac{W - E[W]}{\sqrt{\operatorname{Var}[W]}}",
    },
    "cox_stuart": {
        "title": "Cox–Stuart Trend Test",
        "hyp": r"H_0: \text{no trend (randomness)} \quad\text{vs}\quad "
               r"H_1: \text{monotone trend}",
        "formula": r"S = \#\{(i, j): i < j,\; (x_i - m)(x_j - m) > 0\}",
    },
    "pitman_morgan": {
        "title": "Pitman–Morgan Test for Paired Variances",
        "hyp": r"H_0: \sigma_x^2 = \sigma_y^2 \quad\text{vs}\quad "
               r"H_1: \sigma_x^2 \neq \sigma_y^2",
        "formula": r"t = \frac{(s_x^2 - s_y^2)\sqrt{n-2}}"
                   r"{2\,s_x s_y \sqrt{1 - r^2}}, \quad df = n - 2",
    },
    "brown_forsythe_anova": {
        "title": "Brown–Forsythe (ANOVA) Test",
        "hyp": r"H_0: \mu_1 = \dots = \mu_k \quad\text{vs}\quad "
               r"H_1: \text{some } \mu_i \neq \mu_j",
        "formula": r"F = \frac{\sum_i n_i(\bar{z}_i - \bar{z})^2/(k-1)}"
                   r"{\sum_i \sum_j (z_{ij} - \bar{z}_i)^2/(N-k)},"
                   r"\quad z_{ij} = |y_{ij} - \tilde{y}_i|",
    },
    "alexander_govern": {
        "title": "Alexander–Govern Test",
        "hyp": r"H_0: \mu_1 = \dots = \mu_k \quad\text{vs}\quad "
               r"H_1: \text{some } \mu_i \neq \mu_j",
        "formula": r"A = \sum_{i=1}^{k} w_i\, \xi_i^2,"
                   r"\quad w_i = 1/\operatorname{Var}(\hat{\xi}_i)",
    },
    "van_der_waerden": {
        "title": "Van der Waerden Normal-Scores Test",
        "hyp": r"H_0: \text{equal locations} \quad\text{vs}\quad "
               r"H_1: \text{some groups differ}",
        "formula": r"T = \sum_{i=1}^{k} \frac{S_i^2}{n_i},"
                   r"\quad S_i = \sum_{j \in i} \Phi^{-1}\!\left(\frac{R_j}{N+1}\right)",
    },
    "k_sample_ad": {
        "title": "k-Sample Anderson–Darling Test",
        "hyp": r"H_0: F_1 = \dots = F_k \quad\text{vs}\quad H_1: \text{some } F_i \neq F_j",
        "formula": r"AD = \sum_{i=1}^{k} n_i \int \frac{(F_i(x) - F(x))^2}"
                   r"{F(x)(1 - F(x))}\, dF(x)",
    },
    "quade": {
        "title": "Quade Test (Blocked)",
        "hyp": r"H_0: \text{equal treatment effects} \quad\text{vs}\quad "
               r"H_1: \text{some treatments differ}",
        "formula": r"F = \frac{(b-1)B}{A - B},\quad A = \sum_{ij} S_{ij}^2,\ B = \frac{1}{b}\sum_j S_j^2,\ "
                   r"S_{ij} = Q_i\left(R_{ij} - \frac{k+1}{2}\right)",
    },
    "durbin": {
        "title": "Durbin Test (Balanced Incomplete Blocks)",
        "hyp": r"H_0: \text{equal treatment effects} \quad\text{vs}\quad "
               r"H_1: \text{some treatments differ}",
        "formula": r"D = \frac{12}{bk(k+1)}\sum_{i} R_i^2 - 3b(k+1)",
    },
    "skillings_mack": {
        "title": "Skillings–Mack Test",
        "hyp": r"H_0: \text{equal treatment effects} \quad\text{vs}\quad "
               r"H_1: \text{some treatments differ}",
        "formula": r"SM = \sum_{i} \frac{\left(\sum_j a_{ij} R_{ij}\right)^2}{v_i}",
    },
}

_DEFAULT_META = {"title": "Non-parametric Test", "hyp": "H_0", "formula": ""}


def _fmt(x, digits: int = 4) -> str:
    return num(x, f".{digits}g")


def _p(r: dict[str, Any]) -> Any:
    v = r.get("p_value")
    # Defensive: a matrix-valued R result may arrive as a nested list.
    while isinstance(v, (list, tuple)):
        if not v:
            return None
        v = v[0]
    return v


def _summary_rows(action: str, r: dict[str, Any]) -> list[list[str]]:
    """Rows of the [Quantity, Value] summary table, per action."""
    p = format_p_value(_p(r))
    rows: list[list[str]] = []

    if action == "bws_test":
        rows += [["B statistic", _fmt(r.get("statistic"))], ["p-value", p]]
    elif action == "siegel_tukey":
        rows += [
            ["ST statistic (rank sum, sample 1)", _fmt(r.get("statistic"))],
            ["Mean rank (sample 1)", _fmt(r.get("mean_rank_x"))],
            ["Mean rank (sample 2)", _fmt(r.get("mean_rank_y"))],
            ["p-value", p],
        ]
    elif action == "moses_test":
        rows += [["S statistic", _fmt(r.get("statistic"))], ["p-value", p]]
    elif action == "conover_squared_ranks":
        rows += [["Z statistic", _fmt(r.get("statistic"))], ["p-value", p]]
    elif action == "fligner_policello":
        rows += [
            ["Z statistic", _fmt(r.get("statistic"))],
            ["Mean placement (sample 1)", _fmt(r.get("Pbar"))],
            ["Mean placement (sample 2)", _fmt(r.get("Qbar"))],
            ["p-value", p],
        ]
    elif action == "cvm_two_sample":
        rows += [
            ["CvM statistic Σ(F₁ − F₂)² over the pooled sample", _fmt(r.get("statistic"))],
            ["p-value (permutation)", p],
        ]
    elif action == "epps_singleton":
        rows += [
            ["W statistic", _fmt(r.get("statistic"))],
            ["df", _fmt(r.get("df"), 6)],
            ["p-value (permutation)", p],
            ["p-value (χ² approx.)", format_p_value(r.get("p_chi"))],
            ["Evaluation points t", str(r.get("t_points", "—"))],
        ]
    elif action == "zhang_two_sample":
        rows += [
            ["CvM distance (mn/N² Σ (F₁ − F₂)²)", _fmt(r.get("zc"))],
            ["p (Z_C)", format_p_value(r.get("p_zc"))],
            ["AD-weighted distance", _fmt(r.get("za"))],
            ["p (Z_A)", format_p_value(r.get("p_za"))],
            ["Kullback–Leibler sum", _fmt(r.get("zk"))],
            ["p (Z_K)", format_p_value(r.get("p_zk"))],
        ]
    elif action == "exact_wilcoxon":
        rows += [
            ["Z statistic", _fmt(r.get("statistic"))],
            ["p-value", p],
            ["Permutation distribution", str(r.get("distribution", "exact"))],
        ]
    elif action == "cox_stuart":
        rows += [
            ["S statistic (pairs rising)", _fmt(r.get("statistic"))],
            ["Pairs compared (non-tied)", _fmt(r.get("n"), 6)],
            ["n (series length)", _fmt(r.get("n_obs"), 6)],
            ["p-value", p],
        ]
    elif action == "pitman_morgan":
        rows += [
            ["Correlation r", _fmt(r.get("r"))],
            ["t statistic", _fmt(r.get("statistic"))],
            ["df", _fmt(r.get("df"), 6)],
            ["p-value", p],
            ["Variance ratio (x / y)", _fmt(r.get("var_ratio"))],
            ["Variance x / y", f"{_fmt(r.get('var_x'))} / {_fmt(r.get('var_y'))}"],
            ["n (pairs)", _fmt(r.get("n"), 6)],
        ]
    elif action == "brown_forsythe_anova":
        rows += [
            ["F statistic", _fmt(r.get("statistic"))],
            ["df (numerator)", _fmt(r.get("df1"), 6)],
            ["df (denominator)", _fmt(r.get("df2"))],
            ["p-value", p],
        ]
    elif action == "alexander_govern":
        rows += [
            ["A statistic (χ²)", _fmt(r.get("statistic"))],
            ["df", _fmt(r.get("df"), 6)],
            ["p-value", p],
        ]
    elif action == "van_der_waerden":
        rows += [
            ["χ² statistic", _fmt(r.get("statistic"))],
            ["df", _fmt(r.get("df"), 6)],
            ["p-value", p],
        ]
    elif action == "k_sample_ad":
        rows += [
            ["AD criterion", _fmt(r.get("ad"))],
            ["T.AD statistic", _fmt(r.get("statistic"))],
            ["p-value", p],
            ["k (samples)", _fmt(r.get("k"), 6)],
        ]
    elif action == "quade":
        rows += [
            ["F statistic", _fmt(r.get("statistic"))],
            ["df", f"{_fmt(r.get('df'), 6)}, {_fmt(r.get('df2'), 6)}"],
            ["p-value", p],
        ]
    elif action in ("durbin", "skillings_mack"):
        rows += [
            ["χ² statistic", _fmt(r.get("statistic"))],
            ["df", _fmt(r.get("df"), 6)],
            ["p-value", p],
        ]
    else:  # pragma: no cover - defensive
        rows += [["Statistic", _fmt(r.get("statistic"))], ["p-value", p]]

    if r.get("n1") is not None:
        rows.append(["n (sample 1 / 2)", f"{_fmt(r.get('n1'), 6)} / {_fmt(r.get('n2'), 6)}"])
    if r.get("n_groups") is not None:
        rows.append(["Groups", _fmt(r.get("n_groups"), 6)])
    if r.get("n_blocks") is not None:
        rows.append(["Blocks", _fmt(r.get("n_blocks"), 6)])
    if r.get("n") is not None and action not in ("cox_stuart", "pitman_morgan", "exact_wilcoxon"):
        rows.append(["n", _fmt(r.get("n"), 6)])
    rows.append(["Method", str(r.get("method", "—"))])
    return rows


def _steps(action: str, r: dict[str, Any], alpha: float) -> list[dict]:
    meta = _META.get(action, _DEFAULT_META)
    p = _p(r)
    stat_name = str(r.get("statistic_name", "statistic"))
    sig = p is not None and p == p and p < alpha
    decision = (
        f"Reject H₀ at α = {alpha}" if sig
        else f"Fail to reject H₀ at α = {alpha}"
    )
    return [
        step(1, "Hypotheses", meta["hyp"]),
        step(2, "Test statistic", meta["formula"] or None,
             subresult=f"{stat_name} = {_fmt(r.get('statistic'))}"),
        step(3, "Decision", subresult=f"{format_p_value(p)} → {decision}"),
    ]


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    meta = _META.get(action, _DEFAULT_META)
    title = meta["title"]
    alpha = float(params.get("alpha") or 0.05)
    p = _p(r)
    rows = _summary_rows(action, r)

    blocks = [
        table(
            "Non-parametric test",
            [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
            rows,
            footnote=f"α = {alpha}. Non-parametric inference (distribution-free).",
        ),
    ]

    if p is not None and p == p:
        sig = p < alpha
        verdict = (
            f"**Significant** — {format_p_value(p)}; the null hypothesis of "
            f"no difference is rejected at α = {alpha}."
            if sig else
            f"**Not significant** — {format_p_value(p)}; there is not enough "
            f"evidence to reject the null hypothesis at α = {alpha}."
        )
        blocks.append(success(verdict) if sig else info(verdict))
    else:
        blocks.append(warning("The test did not return a usable p-value."))

    blocks.append(info(f"$${meta['hyp']}$$"))

    return result(f"r_{action}", title, blocks, steps=_steps(action, r, alpha))


SPECS: list[dict[str, Any]] = [
    # ── two-sample location / scale ────────────────────────────────────────
    {
        "action": "bws_test", "name": "Baumgartner–Weiss–Schindler Test",
        "group": "Compare Groups", "category": "Non-parametric",
        "sub": "Non-parametric",
        "roles": [_role("x", "Sample 1 (numeric)"), _role("y", "Sample 2 (numeric)")],
        "options": [_ALPHA],
        "builder": assemble,
    },
    {
        "action": "siegel_tukey", "name": "Siegel–Tukey Test for Scale",
        "group": "Compare Groups", "category": "Non-parametric",
        "sub": "Non-parametric",
        "roles": [_role("x", "Sample 1 (numeric)"), _role("y", "Sample 2 (numeric)")],
        "options": [_ALPHA],
        "builder": assemble,
    },
    {
        "action": "moses_test", "name": "Moses Test of Extreme Reactions",
        "group": "Compare Groups", "category": "Non-parametric",
        "sub": "Non-parametric",
        "roles": [_role("x", "Sample 1 (numeric)"), _role("y", "Sample 2 (numeric)")],
        "options": [_ALPHA],
        "builder": assemble,
    },
    {
        "action": "conover_squared_ranks", "name": "Conover Squared-Ranks Test (Scale)",
        "group": "Compare Groups", "category": "Non-parametric",
        "sub": "Non-parametric",
        "roles": [_role("x", "Sample 1 (numeric)"), _role("y", "Sample 2 (numeric)")],
        "options": [_ALPHA],
        "builder": assemble,
    },
    {
        "action": "fligner_policello", "name": "Fligner–Policello Test",
        "group": "Compare Groups", "category": "Non-parametric",
        "sub": "Non-parametric",
        "roles": [_role("x", "Sample 1 (numeric)"), _role("y", "Sample 2 (numeric)")],
        "options": [_ALPHA],
        "builder": assemble,
    },
    {
        "action": "exact_wilcoxon", "name": "Exact Wilcoxon–Mann–Whitney Test",
        "group": "Compare Groups", "category": "Non-parametric",
        "sub": "Non-parametric",
        "roles": [_role("x", "Outcome (numeric)"), _role("g", "Grouping variable")],
        "options": [_ALPHA],
        "builder": assemble,
    },
    {
        "action": "cox_stuart", "name": "Cox–Stuart Trend Test",
        "group": "Compare Groups", "category": "Non-parametric",
        "sub": "Non-parametric",
        "roles": [_role("x", "Series (ordered numeric)")],
        "options": [_ALPHA],
        "builder": assemble,
    },
    {
        "action": "pitman_morgan", "name": "Pitman–Morgan Test for Paired Variances",
        "group": "Compare Groups", "category": "Non-parametric",
        "sub": "Non-parametric",
        "roles": [_role("x", "Measurement 1"), _role("y", "Measurement 2")],
        "options": [_ALPHA],
        "builder": assemble,
    },
    # ── k-sample ───────────────────────────────────────────────────────────
    {
        "action": "brown_forsythe_anova", "name": "Brown–Forsythe (ANOVA) Test",
        "group": "Compare Groups", "category": "Non-parametric",
        "sub": "Non-parametric",
        "roles": [_role("dv", "Outcome (numeric)"), _role("group", "Grouping variable")],
        "options": [_ALPHA],
        "builder": assemble,
    },
    {
        "action": "alexander_govern", "name": "Alexander–Govern Test",
        "group": "Compare Groups", "category": "Non-parametric",
        "sub": "Non-parametric",
        "roles": [_role("dv", "Outcome (numeric)"), _role("group", "Grouping variable")],
        "options": [_ALPHA],
        "builder": assemble,
    },
    {
        "action": "van_der_waerden", "name": "Van der Waerden Normal-Scores Test",
        "group": "Compare Groups", "category": "Non-parametric",
        "sub": "Non-parametric",
        "roles": [_role("dv", "Outcome (numeric)"), _role("group", "Grouping variable")],
        "options": [_ALPHA],
        "builder": assemble,
    },
    {
        "action": "k_sample_ad", "name": "k-Sample Anderson–Darling Test",
        "group": "Compare Groups", "category": "Non-parametric",
        "sub": "Non-parametric",
        "roles": [_role("dv", "Outcome (numeric)"), _role("group", "Grouping variable")],
        "options": [_ALPHA],
        "builder": assemble,
    },
    {
        "action": "quade", "name": "Quade Test (Blocked)",
        "group": "Compare Groups", "category": "Non-parametric",
        "sub": "Non-parametric",
        "roles": [_role("dv", "Outcome (numeric)"), _role("group", "Grouping variable"),
                  _role("block", "Block / subject variable")],
        "options": [_ALPHA],
        "builder": assemble,
    },
    {
        "action": "durbin", "name": "Durbin Test (Balanced Incomplete Blocks)",
        "group": "Compare Groups", "category": "Non-parametric",
        "sub": "Non-parametric",
        "roles": [_role("dv", "Outcome (numeric)"), _role("group", "Grouping variable"),
                  _role("block", "Block / subject variable")],
        "options": [_ALPHA],
        "builder": assemble,
    },
    {
        "action": "skillings_mack", "name": "Skillings–Mack Test",
        "group": "Compare Groups", "category": "Non-parametric",
        "sub": "Non-parametric",
        "roles": [_role("dv", "Outcome (numeric)"), _role("group", "Grouping variable"),
                  _role("block", "Block / subject variable")],
        "options": [_ALPHA],
        "builder": assemble,
    },
    # ── omnibus two-sample distribution tests ──────────────────────────────
    {
        "action": "cvm_two_sample", "name": "Two-Sample Cramér–von Mises Test",
        "group": "Compare Groups", "category": "Non-parametric",
        "sub": "Non-parametric",
        "roles": [_role("x", "Sample 1 (numeric)"), _role("y", "Sample 2 (numeric)")],
        "options": [_num("nboot", "Permutation replicates", 1000, 100, 20000, 100),
                    _ALPHA],
        "builder": assemble,
    },
    {
        "action": "epps_singleton", "name": "Epps–Singleton Test",
        "group": "Compare Groups", "category": "Non-parametric",
        "sub": "Non-parametric",
        "roles": [_role("x", "Sample 1 (numeric)"), _role("y", "Sample 2 (numeric)")],
        "options": [_num("nboot", "Permutation replicates", 500, 100, 20000, 100),
                    _ALPHA],
        "builder": assemble,
    },
    {
        "action": "zhang_two_sample", "name": "Omnibus ECDF Two-Sample Tests (CvM, AD, KL)",
        "group": "Compare Groups", "category": "Non-parametric",
        "sub": "Non-parametric",
        "roles": [_role("x", "Sample 1 (numeric)"), _role("y", "Sample 2 (numeric)")],
        "options": [_num("nboot", "Permutation replicates", 1000, 100, 20000, 100),
                    _ALPHA],
        "builder": assemble,
    },
]
