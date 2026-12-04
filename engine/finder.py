"""Statistical Test Finder.

Single source of truth for the finder wizard: it matches the user's answers
against the canonical ``FINDABLE_DETAILS`` produced by ``finder_knowledge``
and returns registry ``test_id`` tokens.  Pure data + logic, exposed through
FastAPI endpoints:

  GET  /api/finder/catalog     -> registry taxonomy + detail pages
  POST /api/finder/match       -> matching test ids + conditional refinement

Data file: data/recommended_checks.json (keyed by display name, re-keyed to
test ids at load time).  ``data/test_definitions.json`` is retained only as the
archival seed for ``scripts/migrate_legacy_definitions.py``.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import grouping

from catalog import categorize_registry  # noqa: E402,F401  (re-exported)

from finder_schema import (
    CRITERIA_FIELDS,
    FIELD_LABELS,
    FIELD_OPTIONS,
    OBJECTIVE_ORDER,
    OBJECTIVE_SCHEMA,
    refinement_applies,
)
from finder_knowledge import (
    EFFECTIVE_DETAILS,
    FINDABLE_DETAILS,
    SPECS,
    TEST_PRIORITY,
)

_DATA_DIR = Path(__file__).resolve().parent / "data"

# Canonical enum values, derived from the wizard schema so there is only one
# list of allowed values.  Any rule criterion that is not one of these (or a
# list thereof) is treated as a wildcard.  The knowledge layer validates the
# data at import time; this runtime guard keeps legacy tolerance for `any`.
_ENUM_VALUES = {
    # Objectives are validated by exact comparison against the user's choice.
    "objective": None,
    **{field: set(values) for field, values in FIELD_OPTIONS.items()},
}

_LEGACY_ALIASES = {
    "Welch's t-test (Independent, Unequal Variances)": "welch_ttest",
    "Wilcoxon Signed-Rank Test": "wilcoxon_paired",
    "Equivalence Test (TOST) - Two Independent Samples": "tost_equivalence",
    "Permutation MANOVA or Non-Parametric MANOVA": "permutation_manova",
    "One-sample Proportion Test (Binomial Test)": "one_sample_proportion",
    "Chi-Square Test": "chi_square_2x2",
    "PCA": "pca",
    "Factor Analysis": "factor_analysis",
    "Cluster Analysis": "cluster_analysis",
    "General Permutation Test": "permutation_test",
}

# Map the diagnostic display names used in recommended_checks.json to the
# analysis registry test ids, so the finder page can offer "Run" buttons for
# each recommended assumption check.
_CHECK_TO_TEST_ID = {
    "Breusch-Pagan Test": "breusch_pagan",
    "Condition Index": "condition_index",
    "Cook's Distance": "cooks_distance",
    "DFFITS": "dffits",
    "Durbin-Watson Test": "durbin_watson",
    "Grubbs' Test": "grubbs",
    "IQR-Based Outlier Detection": "iqr_outliers",
    "Kolmogorov-Smirnov Test": "ks_normality",
    "Levene's Test": "levene_test",
    "Leverage / Hat Values": "leverage",
    "Mahalanobis Distance": "mahalanobis",
    "Rosner's Test": "rosner",
    "Shapiro-Wilk Test": "shapiro_wilk",
    "Variance Inflation Factor (VIF)": "vif",
    "White's Test": "white_test",
    # New diagnostic tests (Tiers 1–3)
    "Tolerance (Multicollinearity)": "tolerance",
    "DFBETAs (Influential Points)": "dfbetas",
    "Mauchly's Test of Sphericity": "mauchly_sphericity",
    "Robust Outlier Detection (MCD)": "robust_outliers_mcd",
    "SEM & MDC (Measurement Error)": "sem_mdc",
    # Additional ported diagnostics referenced by recommended checks
    "Anderson-Darling Test": "anderson_darling",
    "ADF Test": "adf",
    "Bartlett's Test": "bartlett_test",
    "Bartlett's Test of Sphericity": "bartlett_sphericity",
    "Breusch-Godfrey Test": "breusch_godfrey",
    "Brown-Forsythe Test": "brown_forsythe",
    "Chow Test": "chow_test",
    "D'Agostino-Pearson Test": "dagostino",
    "Fligner-Killeen Test": "fligner_killeen",
    "Hosmer-Lemeshow Test": "hosmer_lemeshow",
    "Jarque-Bera Test": "jarque_bera",
    "KPSS Test": "kpss",
    "Ljung-Box Test": "ljung_box",
    "Mardia's Test": "mardia",
    "Paired t-test": "paired_ttest",
    "Pettitt Test": "pettitt",
    "Rainbow Test": "rainbow_test",
    "Ramsey RESET Test": "reset_test",
    "Two-Sample Kolmogorov-Smirnov Test": "two_sample_ks",
    "von Neumann Ratio Test": "von_neumann",
}

_cache: dict = {}


def _name_to_id() -> dict[str, str]:
    """casefolded display name -> registry test id.

    Built from the effective detail pages (including knowledge-layer
    overrides) plus the handful of legacy aliases whose names differ from the
    registry.
    """
    if "name_to_id" not in _cache:
        mapping: dict[str, str] = {}
        for test_id, detail in EFFECTIVE_DETAILS.items():
            name = detail.get("name")
            if name:
                mapping.setdefault(name.casefold(), test_id)
        for name, test_id in _LEGACY_ALIASES.items():
            mapping.setdefault(name.casefold(), test_id)
        _cache["name_to_id"] = mapping
    return _cache["name_to_id"]


def _load_checks() -> dict[str, list]:
    if "checks" not in _cache:
        _cache["checks"] = json.loads(
            (_DATA_DIR / "recommended_checks.json").read_text(encoding="utf-8"))
    return _cache["checks"]


def _normalize_rule_value(key: str, value):
    """Restrict a rule criterion to canonical enum values, else wildcard.

    The legacy data carries descriptive values such as "Not applicable",
    "any (distribution-free)" or "None" that the wizard can never produce.
    Those are collapsed to a wildcard so the affected tests stay reachable.
    """
    if value is None:
        return None
    allowed = _ENUM_VALUES.get(key)
    if isinstance(value, (list, tuple, set)):
        kept = [v for v in value if (not allowed or v in allowed)]
        return kept or None
    if allowed and value not in allowed:
        return None
    return value


def _is_wildcard(value) -> bool:
    # "Unsure" is the wizard's explicit uncertainty answer and behaves like a
    # wildcard for matching; it never silently selects only one branch.
    return value is None or value in ("any", "Unsure")


def matches_rule(user_input: dict, rule: dict, active_fields=None) -> bool:
    """Match ``user_input`` against a rule.

    ``active_fields`` limits evaluation to the criteria relevant for the
    chosen objective (``objective`` itself is always evaluated).  Fields
    outside the set are ignored, so only curated criteria drive matching.
    """
    if active_fields is None:
        active_fields = CRITERIA_FIELDS
    keys = ["objective", *[f for f in active_fields if f != "objective"]]

    for key in keys:
        rule_val = _normalize_rule_value(key, rule.get(key))
        if rule_val is None:
            continue
        user_val = user_input.get(key)
        if _is_wildcard(user_val):
            continue
        if isinstance(rule_val, list):
            if user_val not in rule_val:
                return False
        elif user_val != rule_val:
            return False
    return True


def _schema_for(user_input: dict) -> dict | None:
    """The authored schema for the requested objective, if any.

    A missing or unknown objective is not a wildcard: returning every test in
    the registry is never a useful finder answer (and used to make an empty
    request look like a successful 195-test match).
    """
    return OBJECTIVE_SCHEMA.get(user_input.get("objective") or "")


def _with_fixed(user_input: dict, schema: dict) -> dict:
    """Return a copy with the objective's fixed criteria applied."""
    merged = dict(user_input)
    merged.update(schema.get("fixed") or {})
    return merged


def find_matching_tests(user_input: dict) -> list[str]:
    """Return the registry test ids matching the wizard answers.

    Matching runs against the canonical findable-test metadata, so the finder,
    catalog, and Analyze page all speak the same ``test_id`` vocabulary.  Only
    the criteria relevant to the selected objective are evaluated.
    """
    schema = _schema_for(user_input)
    if schema is None:
        return []
    user_input = _with_fixed(user_input, schema)
    active = schema["fields"]

    matches: list[str] = []
    for test_id, detail in FINDABLE_DETAILS.items():
        if matches_rule(user_input, detail, active):
            matches.append(test_id)

    seen: set[str] = set()
    unique: list[str] = []
    for match in matches:
        if match not in seen:
            seen.add(match)
            unique.append(match)
    return unique


def _exact_criteria(user_input: dict, detail: dict, active: list[str]) -> int:
    """How many non-wildcard criteria this test matches exactly."""
    exact = 0
    for field in active:
        if field == "objective":
            continue
        rule = _normalize_rule_value(field, detail.get(field))
        if rule is None:
            continue
        user_val = user_input.get(field)
        if _is_wildcard(user_val):
            continue
        if isinstance(rule, list):
            exact += int(user_val in rule)
        else:
            exact += int(user_val == rule)
    return exact


_ESTIMATION_GUIDANCE = {
    "Comparison": (
        "Report the effect size (e.g. Cohen's d, Hedges' g, or rank-biserial r) "
        "with a 95% confidence interval, not only the p-value."
    ),
    "Association/Correlation": (
        "Report the correlation/association estimate (r, r², or the appropriate "
        "rank measure) with a 95% confidence interval."
    ),
    "Prediction": (
        "Report the model's key coefficients and an R² or pseudo-R² measure with "
        "confidence intervals; do not rely on significance alone."
    ),
    "Diagnostic Accuracy": (
        "Report sensitivity, specificity, predictive values, and their confidence "
        "intervals alongside the discrimination statistic."
    ),
    "Survival Analysis": (
        "Report the hazard ratio or survival difference with a 95% confidence "
        "interval and the number at risk."
    ),
    "Structure Discovery": (
        "Report the factor/component solution, explained variance, and loading "
        "uncertainty rather than only fit p-values."
    ),
    "Agreement / Reliability": (
        "Report the agreement/reliability coefficient with a 95% confidence "
        "interval and a Bland–Altman or disagreement summary where relevant."
    ),
    "Trend / Time Series": (
        "Report the trend estimate (slope or Sen's slope) with a confidence "
        "interval and the autocorrelation diagnostics."
    ),
    "Equivalence / Non-inferiority": (
        "Report the effect estimate and its confidence interval against the "
        "pre-specified equivalence or non-inferiority margin."
    ),
    "Causal Inference": (
        "Report the causal effect with a 95% confidence interval and the "
        "identification assumptions (exchangeability, positivity, consistency)."
    ),
    "Multilevel / Longitudinal": (
        "Report fixed effects with confidence intervals, random-effect variance "
        "components, and the ICC where relevant."
    ),
    "Missing Data": (
        "Report the missing-data pattern, the imputation model, and pooled "
        "estimates with confidence intervals."
    ),
    "Quality / SPC": (
        "Report the process statistic or capability index with its confidence "
        "interval and the chart's control limits."
    ),
    "Bayesian Inference": (
        "Report the posterior estimate with a credible interval and the Bayes "
        "factor or prior sensitivity where relevant."
    ),
}


def rank_matches(user_input: dict, matches: list[str]) -> list[dict]:
    """Rank matched tests and explain why each was surfaced.

    The score is intentionally small and deterministic: exact criteria
    dominate, with a curated preference bonus for the everyday default method
    in each family.  Eligibility is always decided before ranking, so a
    priority score can never introduce an ineligible test.
    """
    schema = _schema_for(user_input)
    if schema is None:
        return []
    normalized = _with_fixed(user_input, schema)
    active = schema["fields"]
    results: list[dict] = []
    for test_id in matches:
        detail = FINDABLE_DETAILS.get(test_id)
        if detail is None:
            continue
        exact = _exact_criteria(normalized, detail, active)
        score = 100 + exact * 10 + TEST_PRIORITY.get(test_id, 0)
        reasons = [f"Objective: {normalized.get('objective')}"]
        caveats: list[str] = []
        for field in active:
            if field == "objective":
                continue
            label = FIELD_LABELS.get(field, field)
            rule = _normalize_rule_value(field, detail.get(field))
            if rule is None:
                caveats.append(f"{label} is not constrained by this test")
                continue
            user_val = normalized.get(field)
            if not _is_wildcard(user_val):
                reasons.append(f"{label}: {user_val}")
        requires_r = test_id.startswith("r_")
        if requires_r:
            caveats.append("Requires the R runtime")
        caveats.append("Verify the test's assumptions before running")
        results.append({
            "test_id": test_id,
            "name": detail.get("name", test_id),
            "score": score,
            "rank": 0,
            "reasons": reasons,
            "caveats": caveats,
            "guidance": _ESTIMATION_GUIDANCE.get(
                normalized.get("objective"),
                "Report the estimate with a 95% confidence interval."),
            "requires_r": requires_r,
        })
    results.sort(key=lambda item: (-item["score"], item["test_id"]))
    for rank, item in enumerate(results, start=1):
        item["rank"] = rank
    return results


def _resolve_token(token: str) -> str | None:
    """Resolve a refinement token (registry id or legacy display name)."""
    if token in FINDABLE_DETAILS:
        return token
    return test_id_for_name(token)


def get_conditional(user_input: dict, matches: list[str] | None = None):
    """Return (question, {option_label: [test_ids]}) for the first applicable
    refinement, or ``None``.

    Each option's tests are intersected with the rule-matched set, so the
    refinement only narrows the result and never introduces unrelated tests.
    """
    schema = _schema_for(user_input)
    if not schema:
        return None
    user_input = _with_fixed(user_input, schema)
    if matches is None:
        matches = find_matching_tests(user_input)
    available = set(matches)
    if not available:
        return None

    for refinement in schema["refinements"]:
        if not refinement_applies(user_input, refinement):
            continue
        options: dict[str, list[str]] = {}
        for label, tests in refinement["options"].items():
            kept: list[str] = []
            for token in tests:
                test_id = _resolve_token(token)
                if test_id and test_id in available and test_id not in kept:
                    kept.append(test_id)
            if kept:
                options[label] = kept
        if options:
            return (refinement["question"], options)
    return None


def get_objective_schema() -> list[dict]:
    """Serializable per-objective wizard config for the frontend."""
    out: list[dict] = []
    for name in OBJECTIVE_ORDER:
        schema = OBJECTIVE_SCHEMA[name]
        out.append({
            "objective": name,
            "fields": schema["fields"],
            "fixed": schema["fixed"],
            "defaults": schema.get("defaults") or {},
            "options": schema["options"],
            "refinements": [
                {
                    "when": refinement.get("when") or {},
                    "question": refinement["question"],
                    "options": [
                        {"label": label, "tests": list(tests)}
                        for label, tests in refinement["options"].items()
                    ],
                }
                for refinement in schema["refinements"]
            ],
            "hints": [
                {"when": hint.get("when") or {}, "message": hint["message"]}
                for hint in schema.get("hints", [])
            ],
        })
    return out

def test_id_for_name(name: str, registry_titles: dict[str, str] | None = None) -> str | None:
    """Map a display name (legacy or registry title) to a registry test id."""
    test_id = _name_to_id().get(name.casefold())
    if test_id:
        return test_id
    if registry_titles:
        folded = name.casefold()
        for tid, title in registry_titles.items():
            if title.casefold() == folded:
                return tid
    return None


def get_definition(test_id: str) -> dict | None:
    """One effective detail page, for lazy loading from the catalog."""
    return EFFECTIVE_DETAILS.get(test_id)


def get_catalog(
    registry_titles: dict[str, str],
    registry: dict | None = None,
    *,
    include_details: bool = True,
) -> dict:
    """Everything the finder / catalog pages need in one payload.

    The catalog is built purely from the registry taxonomy — the legacy
    name-keyed "All Tests" tree is gone.  Recommended assumption checks are
    re-keyed by ``test_id`` so the finder can resolve them by id.
    """
    checks: dict[str, list] = {}
    for name, entries in _load_checks().items():
        test_id = test_id_for_name(name, registry_titles)
        if test_id is None:
            continue
        checks[test_id] = [
            [diag, cat, desc, _CHECK_TO_TEST_ID.get(diag)]
            for diag, cat, desc in entries
        ]
    payload = {
        "registry_categories": categorize_registry(registry) if registry else [],
        "registry_titles": registry_titles,
        "field_labels": FIELD_LABELS,
        "checks": checks,
        "finder_status": {tid: spec.status for tid, spec in SPECS.items()},
        "finder_catalog_only": {
            tid: spec.reason
            for tid, spec in SPECS.items() if not spec.findable
        },
        "objectives": get_objective_schema(),
    }
    if include_details:
        payload["registry_details"] = EFFECTIVE_DETAILS
    return payload
