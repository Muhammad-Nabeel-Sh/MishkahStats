"""Ordinal association + stratified categorical analyses (R-backed).

Ordinal association coefficients (Goodman-Kruskal gamma, Somers' D, Kendall's
tau-c, Yule's Q / Y) and paired / stratified categorical tests (Bhapkar,
Lehmacher, Woolf, exact 2x2) are computed by ``DescTools`` / ``Exact`` (see
``engine/r_scripts/assoc.R``) and registered declaratively through
``r_registry_extra``.
"""

from __future__ import annotations

from typing import Any

from results import (
    format_p_value,
    info,
    result,
    step,
    success,
    table,
    text,
    warning,
    num,
)


# ── field helpers (mirror analyzer._role/_num/_sel shapes) ──────────────────

def _role(name: str, label: str, required: bool = True) -> dict:
    return {"name": name, "label": label, "kind": "variable", "required": required}


def _sel(name: str, label: str, default: str, options: list[tuple[str, str]]) -> dict:
    return {
        "name": name,
        "label": label,
        "kind": "select",
        "default": default,
        "options": [{"value": v, "label": l} for v, l in options],
    }


def _f(x, nd: int = 4) -> str:
    """Fixed-precision float for display (— for missing)."""
    return num(x, f".{nd}f")


def _ci(low, high) -> str:
    return f"[{_f(low)}, {_f(high)}]"


# ── ordinal association coefficients ────────────────────────────────────────

_PAIR_META: dict[str, dict[str, str]] = {
    "goodman_kruskal_gamma": {
        "title": "Goodman–Kruskal Gamma",
        "symbol": r"\gamma",
        "formula": r"\gamma = \frac{C - D}{C + D}",
        "method": "Goodman–Kruskal gamma",
        "null": r"H_0: \gamma = 0",
        "explain": (
            "Gamma contrasts **concordant** (C) with **discordant** (D) pairs and "
            "ignores ties, so it is a pure ordinal (monotone) association measure."
        ),
    },
    "somers_d": {
        "title": "Somers' D",
        "symbol": "D",
        "formula": r"D = \frac{C - D}{C + D + T}",
        "method": "Somers' D",
        "null": r"H_0: D = 0",
        "explain": (
            "Somers' D is an **asymmetric** ordinal measure: the denominator removes "
            "ties on the predictor, so it answers 'how well does X predict Y?'."
        ),
    },
    "kendall_tau_c": {
        "title": "Kendall's τ-c (Stuart's τ-c)",
        "symbol": r"\tau_c",
        "formula": r"\tau_c = \frac{2\,m\,(C - D)}{n^2\,(m - 1)}",
        "method": "Kendall's τ-c (Stuart)",
        "null": r"H_0: \tau_c = 0",
        "explain": (
            "Kendall's τ-c rescales the concordant-minus-discordant count for "
            "**rectangular** ordinal tables (m = min(rows, columns))."
        ),
    },
}


def _assemble_pair(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    meta = _PAIR_META[action]
    est = r.get("estimate")
    lo = r.get("ci_low")
    hi = r.get("ci_high")

    rows = [
        ["Estimate", _f(est)],
        ["95% CI", _ci(lo, hi)],
        ["n (complete pairs)", str(r.get("n", "—"))],
        ["Method", str(r.get("method", meta["method"]))],
    ]
    if action == "somers_d":
        direction = str(r.get("direction", "row"))
        rows.insert(
            3,
            ["Direction", "Rows dependent (D_row)" if direction == "row"
             else "Columns dependent (D_column)"],
        )

    blocks = [
        table(
            f"{meta['title']} — ordinal association",
            [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
            rows,
            footnote="95% confidence interval from the normal approximation (DescTools).",
        ),
        info(meta["explain"]),
    ]

    significant = None
    try:
        significant = not (float(lo) <= 0.0 <= float(hi))
    except (TypeError, ValueError):
        significant = None
    if significant is not None:
        verdict = (
            "**Significant association** — the 95% CI excludes 0."
            if significant else
            "**No significant association** — the 95% CI includes 0."
        )
        blocks.append(success(verdict) if significant else warning(verdict))

    steps = [
        step(1, "Hypotheses", meta["null"] + r" \quad\text{vs}\quad H_1: \theta \neq 0"),
        step(2, f"{meta['title']} statistic", meta["formula"],
             subresult=f"{meta['symbol']} = {_f(est)}"),
        step(3, "Confidence interval vs 0",
             subresult=f"95% CI {_ci(lo, hi)} "
                       + ("excludes 0 → significant" if significant
                          else "includes 0 → not significant")),
    ]
    return result(f"r_{action}", meta["title"], blocks, steps=steps)


# ── 2x2 association coefficients (Yule) ─────────────────────────────────────

_YULE_META: dict[str, dict[str, str]] = {
    "yule_q": {
        "title": "Yule's Q",
        "formula": r"Q = \frac{ad - bc}{ad + bc}",
        "explain": "Yule's Q is the odds-ratio analogue for a 2×2 table, ranging from −1 to 1.",
    },
    "yule_y": {
        "title": "Yule's Y",
        "formula": r"Y = \frac{\sqrt{ad} - \sqrt{bc}}{\sqrt{ad} + \sqrt{bc}}",
        "explain": "Yule's Y is a 'coefficient of colligation' — a square-root-stabilised 2×2 association.",
    },
}


def _assemble_yule(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    meta = _YULE_META[action]
    rl = list(r.get("row_labels") or ["Row 1", "Row 2"])
    cl = list(r.get("col_labels") or ["Col 1", "Col 2"])
    a, b = r.get("a"), r.get("b")
    c, d = r.get("c"), r.get("d")
    est = r.get("estimate")

    def _s(x):
        return str(x) if x is not None else "—"

    contingency = table(
        "2×2 contingency table",
        [
            {"name": "", "type": "str"},
            {"name": cl[0], "type": "str"},
            {"name": cl[1], "type": "str"},
            {"name": "Total", "type": "str"},
        ],
        [
            [rl[0], _s(a), _s(b), _s((a or 0) + (b or 0))],
            [rl[1], _s(c), _s(d), _s((c or 0) + (d or 0))],
            ["Total", _s((a or 0) + (c or 0)), _s((b or 0) + (d or 0)),
             _s(r.get("n"))],
        ],
    )
    coef = table(
        f"{meta['title']} — 2×2 association",
        [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
        [
            ["Estimate", _f(est)],
            ["|Estimate|", _f(abs(float(est)) if est is not None else None)],
            ["n", _s(r.get("n"))],
            ["Method", str(r.get("method", meta["title"]))],
        ],
        footnote="|Q| or |Y| near 1 indicates a strong 2×2 association; near 0, little association.",
    )
    blocks = [contingency, coef, info(meta["explain"])]

    steps = [
        step(1, "Hypotheses", r"H_0: Q = 0 \quad\text{(no association in the 2×2 table)}"),
        step(2, f"{meta['title']} statistic", meta["formula"],
             subresult=f"a={_s(a)}, b={_s(b)}, c={_s(c)}, d={_s(d)}"),
        step(3, "Coefficient", subresult=f"{meta['title']} = {_f(est)}"),
    ]
    return result(f"r_{action}", meta["title"], blocks, steps=steps)


# ── paired / stratified categorical tests ───────────────────────────────────

def _contingency_block(r: dict[str, Any], title: str) -> dict[str, Any]:
    rl = list(r.get("row_labels") or [])
    cl = list(r.get("col_labels") or [])
    rows = list(r.get("rows") or [])
    columns = [{"name": "", "type": "str"}] + [
        {"name": str(c), "type": "str"} for c in cl
    ]
    data = []
    for i, row in enumerate(rows):
        label = rl[i] if i < len(rl) else str(i + 1)
        data.append([str(label)] + [str(int(v)) if v is not None else "—" for v in row])
    return table(title, columns, data, footnote=f"n = {r.get('n', '—')}.")


def _assemble_bhapkar(r: dict[str, Any], params: dict[str, Any]) -> dict:
    p = r.get("p_value")
    blocks = [
        _contingency_block(r, "Paired ratings (square table)"),
        table(
            "Bhapkar test for marginal homogeneity",
            [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["χ²", _f(r.get("statistic"), 3)],
                ["df", str(r.get("df", "—"))],
                ["p-value", format_p_value(p)],
                ["N", str(r.get("N", "—"))],
                ["Method", str(r.get("method", "Bhapkar test"))],
            ],
        ),
    ]
    try:
        sig = float(p) < 0.05
    except (TypeError, ValueError):
        sig = False
    verdict = (
        "**Marginal homogeneity rejected** — the two paired ratings have "
        "different marginal distributions." if sig else
        "**No evidence against marginal homogeneity** — the paired ratings "
        "have similar marginal distributions."
    )
    blocks.append(success(verdict) if sig else warning(verdict))
    steps = [
        step(1, "Hypotheses",
             r"H_0: \text{marginal distributions are homogeneous}"),
        step(2, "Bhapkar statistic",
             r"\chi^2_B = \frac{\chi^2_{SM}}{1 - \chi^2_{SM}/N}",
             subresult=f"χ² = {_f(r.get('statistic'), 3)}, df = {r.get('df')}"),
        step(3, "Decision", subresult=format_p_value(p)),
    ]
    return result("r_bhapkar", "Bhapkar Test", blocks, steps=steps)


def _assemble_lehmacher(r: dict[str, Any], params: dict[str, Any]) -> dict:
    cats = list(r.get("categories") or [])
    stats = list(r.get("statistic") or [])
    pvals = list(r.get("p_value") or [])
    padj = list(r.get("p_adj") or [])
    rows = []
    for i, cat in enumerate(cats):
        rows.append([
            str(cat),
            _f(stats[i], 3) if i < len(stats) else "—",
            format_p_value(pvals[i]) if i < len(pvals) else "—",
            format_p_value(padj[i]) if i < len(padj) else "—",
        ])
    blocks = [
        table(
            "Lehmacher test per category (marginal homogeneity)",
            [
                {"name": "Category", "type": "str"},
                {"name": "χ²", "type": "str"},
                {"name": "p", "type": "str"},
                {"name": "p (Hochberg)", "type": "str"},
            ],
            rows,
            footnote=f"df = {r.get('df', 1)} per category · n = {r.get('n', '—')}.",
        ),
    ]
    n_sig = sum(1 for p in padj if isinstance(p, (int, float)) and p < 0.05)
    blocks.append(info(
        f"**{n_sig}** of {len(cats)} categories show a significant marginal shift "
        "at Hochberg-adjusted p < 0.05."
    ))
    steps = [
        step(1, "Hypotheses",
             r"H_0: \text{the two ratings have equal margins in each category}"),
        step(2, "Lehmacher statistic (per category)",
             r"z_k = \frac{(n_{k\cdot} - n_{\cdot k})^2}"
             r"{n_{k\cdot} + n_{\cdot k} - 2 n_{kk}}",
             subresult=f"{len(cats)} categories tested, df = {r.get('df', 1)}"),
        step(3, "Decision", subresult=f"{n_sig} category(ies) significant (Hochberg)"),
    ]
    return result("r_lehmacher", "Lehmacher Test", blocks, steps=steps)


def _assemble_woolf(r: dict[str, Any], params: dict[str, Any]) -> dict:
    p = r.get("p_value")
    strata = list(r.get("strata") or [])
    ors = list(r.get("odds_ratios") or [])
    rows = [[str(s), _f(ors[i], 3) if i < len(ors) else "—"]
            for i, s in enumerate(strata)]
    blocks = [
        table(
            "Odds ratio by stratum",
            [{"name": "Stratum", "type": "str"}, {"name": "Odds ratio", "type": "str"}],
            rows,
            footnote=f"Pooled (Mantel–Haenszel-type) odds ratio = {_f(r.get('pooled_odds'), 3)}.",
        ),
        table(
            "Woolf test for homogeneity of odds ratios",
            [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["χ²", _f(r.get("statistic"), 3)],
                ["df", str(r.get("df", "—"))],
                ["p-value", format_p_value(p)],
                ["Strata", str(len(strata))],
                ["Method", str(r.get("method", "Woolf test"))],
            ],
        ),
    ]
    try:
        homogeneous = float(p) >= 0.05
    except (TypeError, ValueError):
        homogeneous = False
    verdict = (
        "**Homogeneous odds ratios** — no evidence that the association "
        "differs across strata (no effect modification)." if homogeneous else
        "**Heterogeneous odds ratios** — the association differs across "
        "strata (possible effect modification)."
    )
    blocks.append(success(verdict) if homogeneous else warning(verdict))
    steps = [
        step(1, "Hypotheses",
             r"H_0: \text{the odds ratio is constant across strata}"),
        step(2, "Woolf statistic",
             r"X^2 = \sum_k w_k (\ln \hat{OR}_k - \overline{\ln OR})^2",
             subresult=f"χ² = {_f(r.get('statistic'), 3)}, df = {r.get('df')}"),
        step(3, "Decision", subresult=format_p_value(p)),
    ]
    return result("r_woolf", "Woolf Test", blocks, steps=steps)


def _assemble_exact(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    p = r.get("p_value")
    rl = list(r.get("row_labels") or ["Row 1", "Row 2"])
    cl = list(r.get("col_labels") or ["Col 1", "Col 2"])

    def _s(x):
        return str(x) if x is not None else "—"

    if r.get("rows") is not None:  # r x c: Fisher's exact test
        tab = r.get("table") or []
        rlv = [str(v) for v in (r.get("row_levels") or [])]
        clv = [str(v) for v in (r.get("col_levels") or [])]
        try:
            sig = float(p) < 0.05
        except (TypeError, ValueError):
            sig = False
        blocks = [
            table(f"{r.get('rows')}×{r.get('cols')} contingency table",
                  [{"name": "", "type": "str"}] + [{"name": c_, "type": "str"} for c_ in clv],
                  [[rlv[i] if i < len(rlv) else str(i + 1)] + [_s(v) for v in row] for i, row in enumerate(tab)]),
            table("Exact test for the contingency table",
                  [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
                  [["p-value (exact)", format_p_value(p)], ["Method", str(r.get("method"))],
                   ["n", _s(r.get("n"))]],
                  footnote="The p-value sums the probabilities of all tables with these margins that are "
                           "no more probable than the observed one (Freeman–Halton extension of Fisher's test)."),
        ]
        verdict = ("**Significant association** — the two variables are not independent." if sig else
                   "**No significant association** — no evidence against independence.")
        blocks.append(success(verdict) if sig else warning(verdict))
        steps = [
            step(1, "Hypotheses", r"H_0: \text{the row and column variables are independent}"),
            step(2, "Exact p-value",
                 r"p = \sum_{T:\,P(T) \le P(T_{obs})} P(T),\quad P(T) = \frac{\prod_i r_i!\,\prod_j c_j!}{n!\,\prod_{ij} n_{ij}!}",
                 subresult=format_p_value(p)),
            step(3, "Decision",
                 subresult=f"{format_p_value(p)} — {'reject' if sig else 'retain'} H_0 at α = 0.05"),
        ]
        return result("r_exact_rxc", "Exact Test for Contingency Tables", blocks, steps=steps)

    a, b, c, d = r.get("a"), r.get("b"), r.get("c"), r.get("d")
    blocks = [
        table(
            "2×2 contingency table",
            [{"name": "", "type": "str"}, {"name": cl[0], "type": "str"},
             {"name": cl[1], "type": "str"}, {"name": "Total", "type": "str"}],
            [
                [rl[0], _s(a), _s(b), _s((a or 0) + (b or 0))],
                [rl[1], _s(c), _s(d), _s((c or 0) + (d or 0))],
                ["Total", _s((a or 0) + (c or 0)), _s((b or 0) + (d or 0)), _s(r.get("n"))],
            ],
        ),
        table(
            "Exact test for the 2×2 table",
            [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Test statistic", _f(r.get("statistic"), 3)],
                ["p-value (exact)", format_p_value(p)],
                ["Difference in proportions", _f(r.get("estimate"), 4)],
                ["Alternative", str(r.get("alternative", "two.sided"))],
                ["Method", str(r.get("method", "Exact test"))],
                ["n", _s(r.get("n"))],
            ],
            footnote="Exact (non-asymptotic) unconditional test for the 2×2 table (Exact package).",
        ),
    ]
    try:
        sig = float(p) < 0.05
    except (TypeError, ValueError):
        sig = False
    verdict = (
        "**Significant association** — the two binary variables are not independent."
        if sig else
        "**No significant association** — no evidence against independence."
    )
    blocks.append(success(verdict) if sig else warning(verdict))
    steps = [
        step(1, "Hypotheses",
             r"H_0: \text{the two binary variables are independent}"),
        step(2, "Exact p-value",
             r"p = \sum_{\text{tables as extreme}} P(T) \quad\text{(hypergeometric/Boschloo)}",
             subresult=format_p_value(p)),
        step(3, "Decision",
             subresult=f"{format_p_value(p)} — {'reject' if sig else 'retain'} H_0 at α = 0.05"),
    ]
    return result("r_exact_rxc", "Exact Test for Contingency Tables", blocks, steps=steps)


# ── shared dispatcher ───────────────────────────────────────────────────────

_TITLES = {
    "goodman_kruskal_gamma": "Goodman–Kruskal Gamma",
    "somers_d": "Somers' D",
    "kendall_tau_c": "Kendall's τ-c (Stuart's τ-c)",
    "yule_q": "Yule's Q",
    "yule_y": "Yule's Y",
    "bhapkar": "Bhapkar Test",
    "lehmacher": "Lehmacher Test",
    "woolf": "Woolf Test",
    "exact_rxc": "Exact Test for Contingency Tables",
}


def _assemble_strata(action: str, r: dict[str, Any], params: dict[str, Any],
                     title: str, stat_label: str, hyp: str) -> dict:
    """Shared renderer for the stratified odds-ratio homogeneity tests."""
    p = r.get("p_value")
    stat = r.get("statistic")
    rows: list[list[str]] = []
    if stat is not None:
        rows.append([stat_label, _f(stat, 3)])
    if r.get("df") is not None:
        rows.append(["df", str(r.get("df"))])
    rows += [
        ["p-value", format_p_value(p)],
        ["Strata", str(r.get("k", "—"))],
        ["n", str(r.get("n", "—"))],
        ["Method", str(r.get("method", title))],
    ]
    blocks = [
        table(title,
              [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
              rows),
    ]
    try:
        homogeneous = float(p) >= 0.05
    except (TypeError, ValueError):
        homogeneous = False
    verdict = (
        "**Homogeneous odds ratios** — no evidence that the association differs "
        "across strata (no effect modification)." if homogeneous else
        "**Heterogeneous odds ratios** — the association differs across strata "
        "(possible effect modification)."
    )
    blocks.append(success(verdict) if homogeneous else warning(verdict))
    steps = [
        step(1, "Hypotheses", hyp),
        step(2, "Statistic", None,
             subresult=(f"{stat_label} = {_f(stat, 3)}" if stat is not None
                        else "exact enumeration")),
        step(3, "Decision", subresult=format_p_value(p)),
    ]
    return result(f"r_{action}", title, blocks, steps=steps)


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    if action in _PAIR_META:
        return _assemble_pair(action, r, params)
    if action in _YULE_META:
        return _assemble_yule(action, r, params)
    if action == "bhapkar":
        return _assemble_bhapkar(r, params)
    if action == "lehmacher":
        return _assemble_lehmacher(r, params)
    if action == "woolf":
        return _assemble_woolf(r, params)
    if action == "exact_rxc":
        return _assemble_exact(action, r, params)
    if action == "zelen_test":
        return _assemble_strata(action, r, params,
            "Zelen's Exact Test (Homogeneity of Odds Ratios)", "exact p",
            r"H_0: \text{a common odds ratio underlies all strata (exact)}")
    if action == "tarone_breslow_day":
        return _assemble_strata(action, r, params,
            "Breslow–Day Test with Tarone Correction", "χ²",
            r"X^2 = \sum_k \frac{(O_k - E_k)^2}{V_k}\ (\text{Tarone-corrected})")
    return result(
        f"r_{action}",
        _TITLES.get(action, f"Association: {action}"),
        [text(f"R action '{action}' completed. Raw keys: {sorted(r.keys())}")],
        steps=[step(1, "R action", subresult=action)],
    )


SPECS: list[dict[str, Any]] = [
    {
        "action": "goodman_kruskal_gamma",
        "name": "Goodman–Kruskal Gamma",
        "group": "Association & Regression", "category": "Correlation", "sub": "Correlation",
        "roles": [_role("x", "Variable 1 (ordinal)"), _role("y", "Variable 2 (ordinal)")],
        "options": [],
        "builder": assemble,
    },
    {
        "action": "somers_d",
        "name": "Somers' D",
        "group": "Association & Regression", "category": "Correlation", "sub": "Correlation",
        "roles": [_role("x", "Variable 1 (ordinal)"), _role("y", "Variable 2 (ordinal)")],
        "options": [
            _sel("direction", "Direction", "row", [
                ("row", "Rows dependent (D_row)"),
                ("column", "Columns dependent (D_column)"),
            ]),
        ],
        "builder": assemble,
    },
    {
        "action": "kendall_tau_c",
        "name": "Kendall's τ-c (Stuart's τ-c)",
        "group": "Association & Regression", "category": "Correlation", "sub": "Correlation",
        "roles": [_role("x", "Variable 1 (ordinal)"), _role("y", "Variable 2 (ordinal)")],
        "options": [],
        "builder": assemble,
    },
    {
        "action": "yule_q",
        "name": "Yule's Q",
        "group": "Association & Regression", "category": "Association", "sub": "Association",
        "roles": [_role("row", "Row variable (binary)"), _role("col", "Column variable (binary)")],
        "options": [],
        "builder": assemble,
    },
    {
        "action": "yule_y",
        "name": "Yule's Y",
        "group": "Association & Regression", "category": "Association", "sub": "Association",
        "roles": [_role("row", "Row variable (binary)"), _role("col", "Column variable (binary)")],
        "options": [],
        "builder": assemble,
    },
    {
        "action": "bhapkar",
        "name": "Bhapkar Test (Marginal Homogeneity)",
        "group": "Compare Groups", "category": "Categorical", "sub": "Categorical",
        "roles": [_role("row", "Rating 1 (rows)"), _role("col", "Rating 2 (columns)")],
        "options": [],
        "builder": assemble,
    },
    {
        "action": "lehmacher",
        "name": "Lehmacher Test (Marginal Homogeneity)",
        "group": "Compare Groups", "category": "Categorical", "sub": "Categorical",
        "roles": [_role("row", "Rating 1 (rows)"), _role("col", "Rating 2 (columns)")],
        "options": [],
        "builder": assemble,
    },
    {
        "action": "woolf",
        "name": "Woolf Test (Homogeneity of Odds Ratios)",
        "group": "Association & Regression", "category": "Association", "sub": "Association",
        "roles": [_role("row", "Row variable (binary)"),
                  _role("col", "Column variable (binary)"),
                  _role("strata", "Stratification variable")],
        "options": [],
        "builder": assemble,
    },
    {
        "action": "exact_rxc",
        "name": "Exact Test for Contingency Tables",
        "group": "Association & Regression", "category": "Association", "sub": "Association",
        "roles": [_role("row", "Row variable"), _role("col", "Column variable")],
        "options": [],
        "builder": assemble,
    },
    {
        "action": "zelen_test",
        "name": "Zelen's Exact Test (Homogeneity of Odds Ratios)",
        "group": "Association & Regression", "category": "Association", "sub": "Association",
        "roles": [_role("row", "Row variable (binary)"),
                  _role("col", "Column variable (binary)"),
                  _role("strata", "Stratification variable")],
        "options": [],
        "builder": assemble,
    },
    {
        "action": "tarone_breslow_day",
        "name": "Breslow–Day Test with Tarone Correction",
        "group": "Association & Regression", "category": "Association", "sub": "Association",
        "roles": [_role("row", "Row variable (binary)"),
                  _role("col", "Column variable (binary)"),
                  _role("strata", "Stratification variable")],
        "options": [],
        "builder": assemble,
    },
]
