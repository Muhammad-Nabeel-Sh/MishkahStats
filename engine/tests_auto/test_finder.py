"""Tests for the objective-driven statistical test finder.

P0 contract:
* every objective has usable defaults and returns at least one test;
* an unknown/missing objective is never treated as a wildcard;
* every wizard test is reachable from its own declared criteria;
* every refinement token resolves to a runnable test on the same objective;
* canonical recommendation scenarios are pinned explicitly;
* the HTTP endpoint validates its inputs and applies fixed criteria.

The old exhaustive 1,764-combination sweeps were removed: they were slow and
mostly asserted non-emptiness.  Golden scenarios and direct criterion
reachability catch the failures that matter without hiding them in a green
matrix.
"""

import pytest
from fastapi.testclient import TestClient

import finder
from finder import (
    OBJECTIVE_ORDER,
    OBJECTIVE_SCHEMA,
    find_matching_tests,
    get_conditional,
    get_objective_schema,
    rank_matches,
)
from finder_knowledge import FINDABLE_DETAILS
from finder_schema import CRITERIA_FIELDS, FIELD_OPTIONS


def _ui(objective="Comparison", **overrides):
    """Start from the objective's real UI defaults, then apply overrides."""
    schema = OBJECTIVE_SCHEMA[objective]
    ui = dict(schema.get("defaults") or {})
    ui.update(schema.get("fixed") or {})
    ui["objective"] = objective
    ui.update(overrides)
    return ui


# Canonical user journeys and a test that should be among the recommendations.
# These are the regression net for "the finder recommends the right family",
# not just "something came back".
_GOLDEN = [
    ("one-sample normal", "Comparison",
     {"dependent_var": "Continuous", "independent_var": "None", "groups": "1",
      "relation": "Independent", "distribution": "Normal"},
     {"one_sample_ttest"}),
    ("two independent groups, normal", "Comparison",
     {"dependent_var": "Continuous", "independent_var": "Categorical",
      "groups": "2", "relation": "Independent", "distribution": "Normal"},
     {"independent_ttest", "welch_ttest"}),
    ("two independent groups, non-normal", "Comparison",
     {"dependent_var": "Continuous", "independent_var": "Categorical",
      "groups": "2", "relation": "Independent", "distribution": "Non-normal"},
     {"mann_whitney"}),
    ("paired normal", "Comparison",
     {"dependent_var": "Continuous", "independent_var": "Categorical",
      "groups": "2", "relation": "Dependent", "distribution": "Normal"},
     {"paired_ttest"}),
    ("three-plus groups, normal", "Comparison",
     {"dependent_var": "Continuous", "independent_var": "Categorical",
      "groups": "More than 2", "relation": "Independent",
      "distribution": "Normal"},
     {"one_way_anova"}),
    ("continuous association", "Association/Correlation",
     {"dependent_var": "Continuous", "independent_var": "Continuous",
      "distribution": "Normal"},
     {"pearson_correlation"}),
    ("simple regression", "Prediction",
     {"dependent_var": "Continuous", "independent_var": "Continuous"},
     {"simple_linear_regression"}),
    ("diagnostic accuracy", "Diagnostic Accuracy",
     {"dependent_var": "Binary/Dichotomous", "independent_var": "Continuous"},
     {"roc_curve"}),
    ("two-group survival", "Survival Analysis",
     {"independent_var": "Categorical", "groups": "2"},
     {"kaplan_meier", "log_rank"}),
    ("repeated measures", "Multilevel / Longitudinal",
     {"dependent_var": "Continuous", "independent_var": "Categorical",
      "groups": "2", "relation": "Dependent", "distribution": "Normal"},
     {"r_mmrm", "r_linear_mixed"}),
    ("structure discovery", "Structure Discovery",
     {"dependent_var": "Multiple Continuous"},
     {"r_efa"}),
    ("missing data", "Missing Data", {"relation": "Independent"},
     {"r_missing_patterns"}),
    ("quality control", "Quality / SPC", {"dependent_var": "Continuous"},
     {"quality_xbar_r", "quality_imr"}),
    ("bayesian one-sample", "Bayesian Inference",
     {"dependent_var": "Continuous", "independent_var": "None"},
     {"r_bayes_ttest"}),
    ("specialist robust regression", "Prediction",
     {"dependent_var": "Continuous", "independent_var": "Multiple Continuous"},
     {"multiple_linear_regression"}),
]


def _surfaced(ui):
    matches = find_matching_tests(ui)
    surfaced = set(matches)
    conditional = get_conditional(ui, matches)
    if conditional:
        for tests in conditional[1].values():
            surfaced.update(tests)
    return matches, surfaced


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
            # A field the UI shows as fixed must not also be an editable field.
            assert field not in schema["fields"], (
                f"{name}.{field} is both fixed and asked")
        for field, value in schema.get("defaults", {}).items():
            assert field in schema["fields"], (
                f"{name}.{field} has a default but is not asked")
            assert value in schema["options"][field], (
                f"{name}.{field} default {value!r} is not an option")


def test_every_objective_has_usable_defaults():
    for objective in OBJECTIVE_ORDER:
        ui = _ui(objective)
        matches = find_matching_tests(ui)
        assert matches, f"{objective} has no match from its UI defaults: {ui}"


def test_golden_scenarios_surface_the_expected_test():
    for label, objective, answers, expected in _GOLDEN:
        ui = _ui(objective, **answers)
        matches, surfaced = _surfaced(ui)
        missing = expected - surfaced
        assert not missing, (
            f"{label}: expected {sorted(expected)} but finder surfaced "
            f"{sorted(surfaced)} (matches={sorted(matches)})")


def test_golden_scenarios_rank_the_expected_test_in_the_top_three():
    for label, objective, answers, expected in _GOLDEN:
        ui = _ui(objective, **answers)
        ranked = rank_matches(ui, find_matching_tests(ui))
        top_three = {item["test_id"] for item in ranked[:3]}
        assert expected & top_three, (
            f"{label}: expected one of {sorted(expected)} in top three, "
            f"got {[item['test_id'] for item in ranked[:3]]}")


def test_ranking_is_deterministic_and_explained():
    ui = _ui(
        "Comparison", dependent_var="Continuous",
        independent_var="Categorical", groups="2",
        relation="Independent", distribution="Normal")
    ranked = rank_matches(ui, find_matching_tests(ui))
    assert ranked
    assert ranked[0]["test_id"] == "welch_ttest"
    assert [item["rank"] for item in ranked] == list(range(1, len(ranked) + 1))
    assert ranked[0]["reasons"]
    assert ranked[0]["caveats"]
    assert ranked[0]["requires_r"] is False


def test_unsure_distribution_is_a_wildcard():
    normal = _ui(
        "Comparison", dependent_var="Continuous",
        independent_var="Categorical", groups="2",
        relation="Independent", distribution="Normal")
    unsure = _ui(
        "Comparison", dependent_var="Continuous",
        independent_var="Categorical", groups="2",
        relation="Independent", distribution="Unsure")
    assert find_matching_tests(unsure)
    assert len(find_matching_tests(unsure)) >= len(find_matching_tests(normal))
    assert len(find_matching_tests(unsure)) == len(
        find_matching_tests({k: v for k, v in unsure.items()
                             if k != "distribution"}))


def test_missing_fields_act_as_wildcard():
    assert find_matching_tests({"objective": "Comparison"})
    assert find_matching_tests({"objective": "Missing Data"})


def test_unknown_or_missing_objective_is_not_a_wildcard():
    assert find_matching_tests({}) == []
    assert find_matching_tests({"objective": None}) == []
    assert find_matching_tests({"objective": "Bogus"}) == []


def test_any_is_a_wildcard():
    strict = _ui(
        "Comparison", dependent_var="Continuous",
        independent_var="Categorical", groups="2", relation="Independent",
        distribution="Normal")
    loose = _ui(
        "Comparison", dependent_var="Continuous",
        independent_var="Categorical", groups="2", relation="any",
        distribution="any")
    assert find_matching_tests(strict)
    assert find_matching_tests(loose)
    assert len(find_matching_tests(loose)) >= len(find_matching_tests(strict))


def _canonical_value(field, detail):
    """Pick a wizard value that satisfies this detail's criterion, if any."""
    raw = detail.get(field)
    normalized = finder._normalize_rule_value(field, raw)
    if normalized is None:
        return None
    candidates = normalized if isinstance(normalized, (list, tuple, set)) else [normalized]
    for candidate in candidates:
        if candidate in FIELD_OPTIONS[field]:
            return candidate
    return None


def _input_for_detail(detail):
    objective = detail.get("objective")
    schema = OBJECTIVE_SCHEMA[objective]
    ui = dict(schema.get("defaults") or {})
    ui.update(schema.get("fixed") or {})
    ui["objective"] = objective
    for field in schema["fields"]:
        value = _canonical_value(field, detail)
        if value is not None:
            ui[field] = value
    return ui


def test_every_wizard_test_is_reachable_from_its_own_criteria():
    """No catalog detail with a wizard objective may be orphaned."""
    orphans = []
    for test_id, detail in FINDABLE_DETAILS.items():
        ui = _input_for_detail(detail)
        if test_id not in find_matching_tests(ui):
            orphans.append((test_id, ui))
    assert not orphans, "finder never surfaces: " + ", ".join(
        f"{test_id} ({ui})" for test_id, ui in orphans)


def test_refinement_tokens_are_runnable_and_on_objective():
    """Every configured token must resolve to a live test of the same objective.

    This catches the class of dead option where a refinement under one
    objective points at a test that belongs to another objective (TOST under
    Comparison, calibration under Diagnostic Accuracy, ...).
    """
    problems = []
    for objective, schema in OBJECTIVE_SCHEMA.items():
        for refinement in schema["refinements"]:
            assert refinement["options"], refinement["question"]
            for label, tokens in refinement["options"].items():
                assert tokens, (objective, refinement["question"], label)
                for token in tokens:
                    test_id = finder._resolve_token(token)
                    if test_id is None or test_id not in FINDABLE_DETAILS:
                        problems.append((objective, label, token, "unresolved"))
                        continue
                    actual = FINDABLE_DETAILS[test_id].get("objective")
                    if actual != objective:
                        problems.append(
                            (objective, label, token, f"belongs to {actual!r}"))
    assert not problems, "bad refinement tokens: " + repr(problems)


def test_refinement_options_are_a_subset_of_matches():
    for label, objective, answers, _expected in _GOLDEN:
        ui = _ui(objective, **answers)
        matches = set(find_matching_tests(ui))
        conditional = get_conditional(ui, list(matches))
        if not conditional:
            continue
        for option, tests in conditional[1].items():
            assert set(tests) <= matches, (label, option, tests)


def _guard_allows(detail, guard):
    """True when this test's criteria can satisfy the refinement guard."""
    for field, allowed in (guard or {}).items():
        normalized = finder._normalize_rule_value(field, detail.get(field))
        if normalized is None:
            continue  # wildcard criterion
        criteria = set(normalized) if isinstance(normalized, (list, tuple, set)) else {normalized}
        wanted = set(allowed) if isinstance(allowed, (list, tuple, set)) else {allowed}
        if not criteria & wanted:
            return False
    return True


def test_refinement_options_are_compatible_with_their_guard():
    """A question must not offer a test whose own criteria contradict it.

    This is the cheap version of the exhaustive reachability sweep: it caught
    the TOST-under-Comparison and Calibration-under-Diagnostic class of dead
    options without running 1,764 combinations.
    """
    problems = []
    for objective, schema in OBJECTIVE_SCHEMA.items():
        for refinement in schema["refinements"]:
            guard = refinement.get("when") or {}
            for label, tokens in refinement["options"].items():
                compatible = False
                for token in tokens:
                    test_id = finder._resolve_token(token)
                    if test_id is None:
                        continue
                    if _guard_allows(FINDABLE_DETAILS[test_id], guard):
                        compatible = True
                        break
                if not compatible:
                    problems.append((objective, refinement["question"], label))
    assert not problems, "refinement options contradict their guard: " + repr(problems)


def test_refinement_options_do_not_cross_objectives():
    for objective, schema in OBJECTIVE_SCHEMA.items():
        for refinement in schema["refinements"]:
            for label, tokens in refinement["options"].items():
                for token in tokens:
                    test_id = finder._resolve_token(token)
                    assert test_id is not None, (objective, label, token)
                    assert FINDABLE_DETAILS[test_id].get("objective") == objective, (
                        objective, label, token)


def test_diagnostics_do_not_leak_into_diagnostic_accuracy():
    ui = _ui(
        "Diagnostic Accuracy", dependent_var="Continuous",
        independent_var="Multiple Continuous")
    matches = set(find_matching_tests(ui))
    for leaked in ("tolerance", "dfbetas", "mauchly_sphericity",
                   "robust_outliers_mcd"):
        assert leaked not in matches, (leaked, matches)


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


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    from main import create_app

    # The finder routes do not touch the dataset store, R, or the scheduler.
    # Use TestClient without lifespan so this module does not pay the ~7 s
    # engine warm-up cost just to exercise two pure endpoints.
    data_dir = tmp_path_factory.mktemp("finder_api")
    app = create_app(data_dir=str(data_dir))
    yield TestClient(app, base_url="http://127.0.0.1")


def test_catalog_endpoint_exposes_objectives(client):
    r = client.get("/api/finder/catalog")
    assert r.status_code == 200
    body = r.json()
    assert [o["objective"] for o in body["objectives"]] == OBJECTIVE_ORDER
    for objective in body["objectives"]:
        assert "fields" in objective and "options" in objective
        assert "defaults" in objective and "fixed" in objective

    slim = client.get("/api/finder/catalog?include_details=false")
    assert slim.status_code == 200
    assert "registry_details" not in slim.json()


def test_definition_endpoint_lazy_loads_a_detail(client):
    ok = client.get("/api/finder/definition/r_linear_model")
    assert ok.status_code == 200
    assert ok.json()["objective"] == "Prediction"
    assert client.get("/api/finder/definition/does_not_exist").status_code == 404


def test_match_endpoint_returns_refinement_subset(client):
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


def test_match_endpoint_returns_ranked_explained_results(client):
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
    assert body["all_matches"] == body["matches"]
    assert body["results"] and body["results"][0]["test_id"] == "welch_ttest"
    first = body["results"][0]
    assert first["rank"] == 1
    assert first["reasons"]
    assert first["caveats"]
    assert first["guidance"]
    assert first["requires_r"] is False
    assert body["refinement"] is None


def test_match_endpoint_applies_refinement_server_side(client):
    base = {
        "objective": "Comparison",
        "dependent_var": "Continuous",
        "independent_var": "Categorical",
        "groups": "2",
        "relation": "Independent",
        "distribution": "Non-normal",
    }
    r = client.post("/api/finder/match", json=base)
    assert r.status_code == 200
    body = r.json()
    assert body["conditional"]
    option = body["conditional"]["options"][0]

    refined = client.post("/api/finder/match", json={**base, "refinement": option["label"]})
    assert refined.status_code == 200, refined.text
    narrowed = refined.json()
    assert narrowed["refinement"] == option["label"]
    assert set(narrowed["matches"]) == set(option["tests"])
    assert narrowed["all_matches"] == body["matches"]
    assert {item["test_id"] for item in narrowed["results"]} == set(option["tests"])
    assert len(narrowed["matches"]) <= len(narrowed["all_matches"])

    bad = client.post("/api/finder/match", json={**base, "refinement": "no such option"})
    assert bad.status_code == 422


def test_match_endpoint_requires_a_known_objective(client):
    assert client.post("/api/finder/match", json={}).status_code == 422
    assert client.post(
        "/api/finder/match", json={"objective": "Bogus"}).status_code == 422
    assert client.post(
        "/api/finder/match",
        json={"objective": "Comparison", "distribution": "Bogus"},
    ).status_code == 422


def test_match_endpoint_enforces_fixed_fields(client):
    conflict = client.post("/api/finder/match", json={
        "objective": "Survival Analysis",
        "dependent_var": "Continuous",
        "independent_var": "Categorical",
        "groups": "2",
    })
    assert conflict.status_code == 422, conflict.text

    ok = client.post("/api/finder/match", json={
        "objective": "Survival Analysis",
        "independent_var": "Categorical",
        "groups": "2",
    })
    assert ok.status_code == 200, ok.text
    assert ok.json()["matches"]


_NEW_PAGES = ["posthoc", "method_comparison", "lab_qc", "reference_intervals", "roc_criteria",
              "tolerance_interval", "spectral_analysis", "taguchi_analysis", "quality_zone_chart",
              "process", "explore_boxplot", "tab_crosstab_2x2"]


@pytest.mark.parametrize("test_id", _NEW_PAGES)
def test_definition_endpoint_serves_the_new_catalog_pages(client, test_id):
    """The Test Catalog's detail view loads /api/finder/definition/<id>."""
    r = client.get(f"/api/finder/definition/{test_id}")
    assert r.status_code == 200, test_id
    page = r.json()
    assert page["test_id"] == test_id
    for field in ("explanation", "formula", "decision_rules", "core_assumptions",
                  "interpretation", "example", "realworld_apps"):
        assert isinstance(page[field], str) and page[field].strip(), (test_id, field)


@pytest.mark.parametrize("answers,refinement,expected", [
    ({"objective": "Comparison", "dependent_var": "Continuous", "independent_var": "Categorical",
      "groups": "More than 2", "relation": "Independent", "distribution": "Normal"},
     "Which groups differ, after a significant ANOVA — Post-hoc Tests", "posthoc"),
    ({"objective": "Comparison", "dependent_var": "Continuous", "independent_var": "Categorical",
      "groups": "More than 2", "relation": "Dependent", "distribution": "Non-normal"},
     "Which conditions differ, after Friedman — Post-hoc Tests (Nemenyi, Conover)", "posthoc_repeated"),
    ({"objective": "Agreement / Reliability", "dependent_var": "Continuous"},
     "Method comparison report (CLSI EP09: Bland–Altman, Passing–Bablok, Deming)", "method_comparison"),
    ({"objective": "Quality / SPC", "dependent_var": "Continuous"},
     "Laboratory QC (Levey–Jennings, Westgard rules, sigma metric)", "lab_qc"),
    ({"objective": "Quality / SPC", "dependent_var": "Continuous"},
     "Tolerance interval (limits for a proportion of the population)", "tolerance_interval"),
    ({"objective": "Quality / SPC", "dependent_var": "Multiple Continuous"},
     "Optimise several responses at once — Desirability", "doe_desirability"),
    ({"objective": "Trend / Time Series", "dependent_var": "Continuous"},
     "Hidden periodic cycle — Spectral Analysis (periodogram)", "spectral_analysis"),
    ({"objective": "Prediction", "dependent_var": "Continuous", "independent_var": "Continuous"},
     "Nonlinear equation (dose-response, decay, kinetics) — Curve Fitting", "curve_fit_pro"),
    ({"objective": "Causal Inference", "dependent_var": "Continuous", "independent_var": "Continuous",
      "groups": "2", "relation": "Independent"},
     "Mediation / moderation with OLS paths — PROCESS models 1, 4, 6, 7, 14", "process"),
])
def test_finder_recommends_the_new_analyses(client, answers, refinement, expected):
    r = client.post("/api/finder/match", json={**answers, "refinement": refinement})
    assert r.status_code == 200, r.text
    ids = [m["test_id"] if isinstance(m, dict) else m for m in r.json()["matches"]]
    assert expected in ids, (expected, ids)


@pytest.mark.parametrize("answers,expected", [
    ({"objective": "Diagnostic Accuracy", "dependent_var": "Binary/Dichotomous",
      "independent_var": "Continuous"}, "roc_criteria"),
    ({"objective": "Survival Analysis", "independent_var": "None", "groups": "1"}, "life_data"),
])
def test_finder_matches_the_new_analyses_without_a_refinement(answers, expected):
    assert expected in find_matching_tests(answers)
