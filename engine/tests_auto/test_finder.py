"""Tests for the objective-driven statistical test finder.

Covers the audit fixes: objective-specific inputs, "any" as a wildcard,
sentinel data values staying reachable, refinement options being a subset of
the matched tests, and no wizard objective silently returning nothing.
"""

import itertools

from finder import (
    OBJECTIVE_ORDER,
    OBJECTIVE_SCHEMA,
    find_matching_tests,
    get_conditional,
    get_objective_schema,
)
from finder_schema import (
    CRITERIA_FIELDS,
    DIST_OPTIONS,
    DV_OPTIONS,
    GROUP_OPTIONS,
    IV_OPTIONS,
    RELATION_OPTIONS,
)
from registry_details import REGISTRY_DETAILS

_DOMAIN = {
    "objective": OBJECTIVE_ORDER,
    "dependent_var": DV_OPTIONS,
    "independent_var": IV_OPTIONS,
    "groups": GROUP_OPTIONS,
    "relation": RELATION_OPTIONS,
    "distribution": DIST_OPTIONS,
}


def _ui(objective="Comparison", **overrides):
    ui = {
        "objective": objective,
        "dependent_var": "Continuous",
        "independent_var": "None",
        "groups": "1",
        "relation": "Independent",
        "distribution": "Normal",
    }
    ui.update(overrides)
    return ui


def test_schema_is_well_formed():
    assert OBJECTIVE_ORDER == list(OBJECTIVE_SCHEMA)
    for name, schema in OBJECTIVE_SCHEMA.items():
        assert schema["fields"], f"{name} asks no fields"
        for field in schema["fields"]:
            assert field in CRITERIA_FIELDS and field != "objective"
            assert schema["options"][field], f"{name}.{field} has no options"
        for field, value in schema["fixed"].items():
            assert field in schema["options"]
            assert value in schema["options"][field]


def test_any_is_a_wildcard():
    strict = _ui(dependent_var="Continuous", independent_var="Categorical",
                 groups="2", relation="Independent", distribution="Normal")
    loose = _ui(dependent_var="Continuous", independent_var="Categorical",
                groups="any", relation="any", distribution="any")
    assert find_matching_tests(strict)
    assert find_matching_tests(loose)
    assert len(find_matching_tests(loose)) >= len(find_matching_tests(strict))


def test_missing_fields_act_as_wildcard():
    assert find_matching_tests({"objective": "Comparison"})
    assert find_matching_tests({"objective": "Missing Data"})


def test_every_objective_can_return_a_test():
    for objective in OBJECTIVE_ORDER:
        produced = False
        for dv, iv, g, r, d in itertools.product(
                DV_OPTIONS, IV_OPTIONS, GROUP_OPTIONS,
                RELATION_OPTIONS, DIST_OPTIONS):
            ui = {"objective": objective, "dependent_var": dv,
                  "independent_var": iv, "groups": g, "relation": r,
                  "distribution": d}
            if find_matching_tests(ui):
                produced = True
                break
        assert produced, f"objective never matched anything: {objective}"


def test_refinement_options_are_a_subset_of_matches():
    for objective in OBJECTIVE_ORDER:
        for dv, iv, g, r, d in itertools.product(
                DV_OPTIONS, IV_OPTIONS, GROUP_OPTIONS,
                RELATION_OPTIONS, DIST_OPTIONS):
            ui = {"objective": objective, "dependent_var": dv,
                  "independent_var": iv, "groups": g, "relation": r,
                  "distribution": d}
            matches = set(find_matching_tests(ui))
            conditional = get_conditional(ui, list(matches))
            if not conditional:
                continue
            for _label, tests in conditional[1].items():
                assert set(tests) <= matches, (objective, ui, tests)


def test_sentinel_definitions_are_reachable():
    cases = {
        "pca": _ui("Structure Discovery", dependent_var="Multiple Continuous"),
        "factor_analysis": _ui("Structure Discovery",
                               dependent_var="Multiple Continuous"),
        "cluster_analysis": _ui("Structure Discovery",
                                dependent_var="Multiple Continuous"),
        "hierarchical_clustering": _ui("Structure Discovery",
                                       dependent_var="Multiple Continuous"),
        "bootstrap_ci": _ui(
            "Prediction", dependent_var="Continuous", independent_var="None"),
        "permutation_test": _ui(
            "Comparison", dependent_var="Continuous",
            independent_var="Categorical", groups="2"),
    }
    for test_id, ui in cases.items():
        assert test_id in find_matching_tests(ui), (test_id, ui)


def test_diagnostics_do_not_leak_into_diagnostic_accuracy():
    ui = _ui("Diagnostic Accuracy", dependent_var="Continuous",
             independent_var="Multiple Continuous")
    matches = set(find_matching_tests(ui))
    for leaked in ("tolerance", "dfbetas", "mauchly_sphericity",
                   "robust_outliers_mcd"):
        assert leaked not in matches, (leaked, matches)


def test_no_orphan_wizard_tests():
    """Every registry detail with a wizard objective must be surfaced."""
    wizard = {
        test_id for test_id, detail in REGISTRY_DETAILS.items()
        if detail.get("objective") in OBJECTIVE_ORDER
    }
    surfaced: set[str] = set()
    for objective in OBJECTIVE_ORDER:
        for dv, iv, g, r, d in itertools.product(
                DV_OPTIONS, IV_OPTIONS, GROUP_OPTIONS,
                RELATION_OPTIONS, DIST_OPTIONS):
            ui = {"objective": objective, "dependent_var": dv,
                  "independent_var": iv, "groups": g, "relation": r,
                  "distribution": d}
            surfaced.update(find_matching_tests(ui))
            conditional = get_conditional(ui)
            if conditional:
                for tests in conditional[1].values():
                    surfaced.update(tests)
    orphan = sorted(wizard - surfaced)
    assert not orphan, "finder never surfaces: " + ", ".join(orphan)


def test_r_backed_tests_are_reachable_by_objective():
    cases = {
        "Causal Inference": "r_ps_match",
        "Multilevel / Longitudinal": "r_linear_mixed",
        "Missing Data": "r_missing_patterns",
        "Structure Discovery": "r_efa",
    }
    for objective, expected in cases.items():
        body_matches = find_matching_tests({"objective": objective})
        conditional = get_conditional({"objective": objective})
        found = set(body_matches)
        if conditional:
            for tests in conditional[1].values():
                found.update(tests)
        assert expected in found, (objective, expected)


def test_comparison_hints_continuous_predictor():
    hints = OBJECTIVE_SCHEMA["Comparison"]["hints"]
    assert hints, "Comparison should explain the continuous-predictor shift"
    guarded = set()
    for hint in hints:
        iv = (hint.get("when") or {}).get("independent_var")
        if isinstance(iv, str):
            guarded.add(iv)
        elif isinstance(iv, (list, tuple, set)):
            guarded.update(iv)
    assert {"Continuous", "Multiple Continuous"} <= guarded
    serialized = next(o for o in get_objective_schema()
                      if o["objective"] == "Comparison")
    assert serialized["hints"]
    assert all(h["message"].strip() for h in serialized["hints"])


def test_finder_tokens_resolve_to_analyze():
    """Every token the finder can emit must resolve to a runnable registry id.

    Legacy definitions are returned by name, so they must map via
    ``test_id_for_name``; R-backed analyses are returned by id directly. This
    guarantees the Finder -> Analyze handoff never dead-ends.
    """
    from analyzer import TEST_REGISTRY
    from finder import test_id_for_name

    titles = {tid: entry["name"] for tid, entry in TEST_REGISTRY.items()}
    tokens: set[str] = set()
    for objective in OBJECTIVE_ORDER:
        for dv, iv, g, r, d in itertools.product(
                DV_OPTIONS, IV_OPTIONS, GROUP_OPTIONS,
                RELATION_OPTIONS, DIST_OPTIONS):
            ui = {"objective": objective, "dependent_var": dv,
                  "independent_var": iv, "groups": g, "relation": r,
                  "distribution": d}
            tokens.update(find_matching_tests(ui))
            conditional = get_conditional(ui)
            if conditional:
                for tests in conditional[1].values():
                    tokens.update(tests)

    unresolved: list[str] = []
    for token in sorted(tokens):
        if token in TEST_REGISTRY:
            continue
        resolved = test_id_for_name(token, titles)
        if resolved is None or resolved not in TEST_REGISTRY:
            unresolved.append(token)
    assert not unresolved, (
        "finder tokens with no runnable analyze test: " + ", ".join(unresolved))


def test_catalog_endpoint_exposes_objectives():
    from fastapi.testclient import TestClient
    from main import create_app
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        app = create_app(data_dir=tmp)
        with TestClient(app, base_url="http://127.0.0.1") as client:
            r = client.get("/api/finder/catalog")
            assert r.status_code == 200
            body = r.json()
            assert [o["objective"] for o in body["objectives"]] == OBJECTIVE_ORDER
            for objective in body["objectives"]:
                assert "fields" in objective and "options" in objective


def test_match_endpoint_returns_refinement_subset():
    from fastapi.testclient import TestClient
    from main import create_app
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        app = create_app(data_dir=tmp)
        with TestClient(app, base_url="http://127.0.0.1") as client:
            r = client.post("/api/finder/match", json={
                "objective": "Comparison",
                "dependent_var": "Continuous",
                "independent_var": "Categorical",
                "groups": "2",
                "relation": "Independent",
                "distribution": "Normal",
            })
            assert r.status_code == 200
            body = r.json()
            assert body["matches"]
            if body["conditional"]:
                matches = set(body["matches"])
                for opt in body["conditional"]["options"]:
                    assert set(opt["tests"]) <= matches
