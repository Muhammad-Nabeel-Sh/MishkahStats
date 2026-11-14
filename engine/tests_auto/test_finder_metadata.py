"""Contract tests for the finder knowledge layer.

These are deliberately data-level, not UI-level: every catalog detail must be
classified exactly once, every findable criterion must be canonical, and every
catalog-only entry must explain why it is absent from the wizard.
"""

from finder import get_catalog, get_definition
from finder_knowledge import (
    CATALOG_ONLY_SPECS,
    EFFECTIVE_DETAILS,
    FINDABLE_DETAILS,
    FINDABLE_SPECS,
    FINDER_COUNTS,
    SPECS,
    validate,
)
from finder_schema import FIELD_LABELS, FIELD_OPTIONS, OBJECTIVE_ORDER
from registry_details import REGISTRY_DETAILS


def test_every_catalog_detail_is_classified_exactly_once():
    assert set(SPECS) == set(REGISTRY_DETAILS)
    assert not (set(FINDABLE_SPECS) & set(CATALOG_ONLY_SPECS))
    assert len(FINDABLE_SPECS) + len(CATALOG_ONLY_SPECS) == len(REGISTRY_DETAILS)
    assert FINDER_COUNTS == {
        "details": len(REGISTRY_DETAILS),
        "findable": len(FINDABLE_SPECS),
        "catalog_only": len(CATALOG_ONLY_SPECS),
    }


def test_knowledge_validation_passes():
    validate()  # raises with a readable list of content drift


def test_findable_entries_have_known_objectives_and_canonical_criteria():
    for test_id, spec in FINDABLE_SPECS.items():
        assert spec.objective in OBJECTIVE_ORDER, test_id
        assert test_id in FINDABLE_DETAILS
        for field, value in spec.criteria.items():
            assert field in FIELD_OPTIONS, (test_id, field)
            values = value if isinstance(value, list) else [value]
            for item in values:
                assert item in FIELD_OPTIONS[field], (test_id, field, item)


def test_catalog_only_entries_have_reasons():
    for test_id, spec in CATALOG_ONLY_SPECS.items():
        assert not spec.findable
        assert spec.reason.strip(), test_id
        assert spec.objective is None, test_id


def test_effective_details_are_canonical():
    """No prose criteria may survive into the runtime-facing details."""
    for test_id, detail in EFFECTIVE_DETAILS.items():
        for field, allowed in FIELD_OPTIONS.items():
            value = detail.get(field)
            if value is None:
                continue
            values = value if isinstance(value, (list, tuple)) else [value]
            assert values, (test_id, field)
            for item in values:
                assert item in allowed, (test_id, field, item)


def test_effective_detail_text_fields_are_strings():
    """The catalog API must not return tuple-valued prose fields."""
    text_fields = (
        "explanation", "formula", "decision_rules", "core_assumptions",
        "interpretation", "example", "realworld_apps", "post_hoc",
    )
    bad = []
    for test_id, detail in EFFECTIVE_DETAILS.items():
        for field in text_fields:
            value = detail.get(field)
            if value is not None and not isinstance(value, str):
                bad.append((test_id, field, type(value).__name__))
    assert not bad, bad


def test_model_builder_overrides_are_findable():
    """The seven prose/metadata entries now have canonical wizard homes."""
    expected = {
        "r_nonlinear_regression": "Prediction",
        "r_linear_model": "Prediction",
        "r_generalized_linear_model": "Prediction",
        "r_mixed_model": "Multilevel / Longitudinal",
        "r_generalized_mixed_model": "Multilevel / Longitudinal",
        "r_gee_model": "Multilevel / Longitudinal",
        "r_survival_model": "Survival Analysis",
    }
    for test_id, objective in expected.items():
        spec = SPECS[test_id]
        assert spec.findable, test_id
        assert spec.objective == objective, (test_id, spec.objective)


def test_finder_catalog_exposes_effective_details_and_field_labels():
    titles = {tid: entry["name"] for tid, entry in EFFECTIVE_DETAILS.items()}
    catalog = get_catalog(titles)
    assert catalog["registry_details"] is EFFECTIVE_DETAILS
    assert catalog["field_labels"] == FIELD_LABELS
    assert catalog["registry_details"]["r_linear_model"]["objective"] == "Prediction"
    assert catalog["registry_details"]["q_values"]["objective"] is None
    assert catalog["finder_status"]["r_linear_model"] == "findable"
    assert catalog["finder_status"]["q_values"] == "catalog_only"
    assert catalog["finder_catalog_only"]["q_values"]


def test_catalog_can_omit_details_for_lazy_loading():
    titles = {tid: entry["name"] for tid, entry in EFFECTIVE_DETAILS.items()}
    catalog = get_catalog(titles, include_details=False)
    assert "registry_details" not in catalog
    assert catalog["objectives"]
    assert catalog["finder_status"]
    assert get_definition("r_linear_model")["objective"] == "Prediction"
    assert get_definition("does_not_exist") is None
