"""Latent-correlation analyses — polychoric / tetrachoric / polyserial.

R-backed via ``polycor`` (see ``engine/r_scripts/corr_poly.R``). Registered
declaratively through ``r_registry_extra``.

* **Polychoric** — the correlation between two *ordinal* variables through
  their latent continuous thresholds.
* **Tetrachoric** — the special case of two *binary* variables.
* **Polyserial** — the correlation between a *continuous* and an *ordinal*
  variable.

Each estimator reports ρ, its standard error, and a Wald confidence interval
(ρ ± 1.96·SE).
"""

from __future__ import annotations

from typing import Any

from results import info, result, step, table


# ── field helpers (mirror analyzer._role/_sel shapes) ───────────────────────

def _role(name: str, label: str, required: bool = True) -> dict:
    return {"name": name, "label": label, "kind": "variable", "required": required}


def _sel(name: str, label: str, options, default: str) -> dict:
    return {
        "name": name, "label": label, "kind": "select", "default": default,
        "options": [{"value": v, "label": l} for v, l in options],
    }


_TITLES = {
    "polychoric": "Polychoric Correlation",
    "tetrachoric": "Tetrachoric Correlation",
    "polyserial": "Polyserial Correlation",
}

_CITATIONS = [
    "Olsson U. Maximum likelihood estimation of the polychoric correlation "
    "coefficient. Psychometrika. 1979;44(4):443-460.",
    "Fox J. polycor: Polychoric and Polyserial Correlations. R package.",
]

_METHODS = {
    "polychoric": "Polychoric (two ordinal variables)",
    "tetrachoric": "Tetrachoric (two binary variables)",
    "polyserial": "Polyserial (continuous × ordinal)",
}

_STEPS = {
    "polychoric": (
        r"x^*,\, y^* \sim \mathcal{N}(0, 1), \quad \mathrm{corr}(x^*, y^*) = \rho",
        r"x = j \iff \tau^{x}_{j-1} < x^* \le \tau^{x}_{j}",
    ),
    "tetrachoric": (
        r"x^*,\, y^* \sim \mathcal{N}(0, 1), \quad \mathrm{corr}(x^*, y^*) = \rho",
        r"x = 1 \iff x^* > \tau^{x}, \quad y = 1 \iff y^* > \tau^{y}",
    ),
    "polyserial": (
        r"y^* \sim \mathcal{N}(0, 1), \quad x \text{ continuous}, \quad \mathrm{corr}(x, y^*) = \rho",
        r"y = j \iff \tau^{y}_{j-1} < y^* \le \tau^{y}_{j}",
    ),
}


def _fx(x, digits: int = 4) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    if v != v:  # NaN
        return "—"
    return f"{v:.{digits}f}"


def _strength(rho) -> str:
    try:
        a = abs(float(rho))
    except (TypeError, ValueError):
        return "unknown"
    if a < 0.10:
        return "negligible"
    if a < 0.30:
        return "weak"
    if a < 0.50:
        return "moderate"
    if a < 0.70:
        return "strong"
    return "very strong"


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
    title = _TITLES.get(action, f"Latent correlation: {action}")
    rho = r.get("rho")
    se = r.get("se")
    ci_low = r.get("ci_low")
    ci_high = r.get("ci_high")
    ml = bool(r.get("ml"))

    method = _METHODS.get(action, action)
    if not ml:
        method += " — two-step estimator"

    rows = [
        ["ρ (latent correlation)", _fx(rho, 4)],
        ["Standard error", _fx(se, 4)],
        ["95% CI", f"[{_fx(ci_low, 4)}, {_fx(ci_high, 4)}]"],
    ]
    if r.get("n") is not None:
        rows.append(["n", str(r.get("n"))])
    rows.append(["Estimator", method])

    blocks: list[dict[str, Any]] = [
        table(
            "Latent correlation",
            [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
            rows,
            footnote="95% CI computed as ρ ± 1.96·SE (Wald interval).",
        ),
    ]

    # polycor also returns a χ² test of the underlying bivariate normality
    # (0 df — hence undefined — in the 2×2 / tetrachoric case).
    df = r.get("df")
    chisq = r.get("chisq")
    if df is not None and float(df) > 0 and chisq is not None:
        p_txt = ""
        try:
            from scipy import stats as _st

            p = float(_st.chi2.sf(float(chisq), int(df)))
            p_txt = f", p = {p:.4f}"
        except Exception:
            pass
        blocks.append(info(
            f"Test of bivariate normality of the latent variables: "
            f"χ² = {_fx(chisq, 3)}, df = {int(df)}{p_txt}."
        ))

    blocks.append(info(
        f"ρ = {_fx(rho, 3)} — a **{_strength(rho)}** latent association "
        f"between the two variables (n = {r.get('n')})."
    ))

    f1, f2 = _STEPS.get(action, (None, None))
    steps = [
        step(1, "Latent continuous variables", f1),
        step(2, "Threshold model for the observed categories", f2),
        step(3, "Estimate ρ",
             subresult=f"ρ = {_fx(rho, 4)}, SE = {_fx(se, 4)}, "
                       f"95% CI [{_fx(ci_low, 4)}, {_fx(ci_high, 4)}]"),
    ]
    return result(f"r_{action}", title, blocks, citations=_CITATIONS, steps=steps)


SPECS: list[dict[str, Any]] = [
    {
        "action": "polychoric", "name": "Polychoric Correlation",
        "group": "Association & Regression", "category": "Correlation",
        "sub": "Correlation",
        "roles": [_role("x", "Ordinal variable 1"), _role("y", "Ordinal variable 2")],
        "options": [_sel("ml", "Estimator",
                         [("yes", "Maximum likelihood"), ("no", "Two-step")], "yes")],
        "builder": assemble,
    },
    {
        "action": "tetrachoric", "name": "Tetrachoric Correlation",
        "group": "Association & Regression", "category": "Correlation",
        "sub": "Correlation",
        "roles": [_role("x", "Binary variable 1"), _role("y", "Binary variable 2")],
        "options": [_sel("ml", "Estimator",
                         [("yes", "Maximum likelihood"), ("no", "Two-step")], "yes")],
        "builder": assemble,
    },
    {
        "action": "polyserial", "name": "Polyserial Correlation",
        "group": "Association & Regression", "category": "Correlation",
        "sub": "Correlation",
        "roles": [_role("x", "Continuous variable"), _role("y", "Ordinal variable")],
        "options": [_sel("ml", "Estimator",
                         [("yes", "Maximum likelihood"), ("no", "Two-step")], "yes")],
        "builder": assemble,
    },
]
