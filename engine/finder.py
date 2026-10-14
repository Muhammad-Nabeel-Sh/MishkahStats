"""Statistical Test Finder.

Single source of truth for the finder wizard: it matches the user's answers
against ``REGISTRY_DETAILS`` criteria (which carry the migrated legacy
definition metadata) and returns canonical registry ``test_id`` tokens.  Pure
data + logic, exposed through FastAPI endpoints:

  GET  /api/finder/catalog     -> registry taxonomy + detail pages
  POST /api/finder/match       -> matching test ids + conditional refinement
  GET  /api/finder/definition  -> single definition detail (via ?name=)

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
    OBJECTIVE_ORDER,
    OBJECTIVE_SCHEMA,
    refinement_applies,
)
from registry_details import REGISTRY_DETAILS

_DATA_DIR = Path(__file__).resolve().parent / "data"

# Canonical enum values.  Any rule criterion that is not one of these (or a
# list thereof) is treated as a wildcard.  This neutralises the descriptive
# sentinels used in the legacy data ("Not applicable", "any (distribution-free)",
# "Any (distance-based, descriptive)", "None", ...).
_ENUM_VALUES = {
    # Objectives are validated by exact comparison against the user's choice,
    # and a few data-only objectives (e.g. "Assumptions & Diagnostics") exist
    # that the wizard never offers; do not restrict this field.
    "objective": None,
    "dependent_var": {
        "Binary/Dichotomous", "Categorical", "Ordinal", "Discrete",
        "Continuous", "Multiple Continuous", "Time-to-event",
    },
    "independent_var": {
        "None", "Binary/Dichotomous", "Categorical", "Ordinal", "Discrete",
        "Continuous", "Multiple Continuous",
    },
    "groups": {"1", "2", "More than 2"},
    "relation": {"Independent", "Dependent"},
    "distribution": {"Normal", "Non-normal"},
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

    Built from ``REGISTRY_DETAILS`` (which now carries every legacy definition's
    text and criteria, migrated by ``scripts/migrate_legacy_definitions.py``)
    plus the handful of legacy aliases whose names differ from the registry.
    """
    if "name_to_id" not in _cache:
        mapping: dict[str, str] = {}
        for test_id, detail in REGISTRY_DETAILS.items():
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
    return value is None or value == "any"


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


def _active_fields(objective: str | None) -> list[str]:
    schema = OBJECTIVE_SCHEMA.get(objective or "")
    return schema["fields"] if schema else CRITERIA_FIELDS


def find_matching_tests(user_input: dict) -> list[str]:
    """Return the registry test ids matching the wizard answers.

    Matching runs against ``REGISTRY_DETAILS`` criteria (which now include the
    migrated legacy definitions), so the finder, catalog, and Analyze page all
    speak the same ``test_id`` vocabulary.  Only the criteria relevant to the
    selected objective are evaluated.
    """
    active = _active_fields(user_input.get("objective"))

    matches: list[str] = []
    for test_id, detail in REGISTRY_DETAILS.items():
        if "objective" not in detail:
            continue
        if matches_rule(user_input, detail, active):
            matches.append(test_id)

    seen: set[str] = set()
    unique: list[str] = []
    for match in matches:
        if match not in seen:
            seen.add(match)
            unique.append(match)
    return unique


def _resolve_token(token: str) -> str | None:
    """Resolve a refinement token (registry id or legacy display name)."""
    if token in REGISTRY_DETAILS:
        return token
    return test_id_for_name(token)


def get_conditional(user_input: dict, matches: list[str] | None = None):
    """Return (question, {option_label: [test_ids]}) for the first applicable
    refinement, or ``None``.

    Each option's tests are intersected with the rule-matched set, so the
    refinement only narrows the result and never introduces unrelated tests.
    """
    schema = OBJECTIVE_SCHEMA.get(user_input.get("objective") or "")
    if not schema:
        return None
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


def get_catalog(registry_titles: dict[str, str], registry: dict | None = None) -> dict:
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
    return {
        "registry_categories": categorize_registry(registry) if registry else [],
        "registry_titles": registry_titles,
        "checks": checks,
        "registry_details": REGISTRY_DETAILS,
        "objectives": get_objective_schema(),
    }
