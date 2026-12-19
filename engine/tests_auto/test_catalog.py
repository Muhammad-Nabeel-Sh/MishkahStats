"""Catalog taxonomy convergence.

The Test Catalog / Finder used to carry two parallel taxonomies (legacy
name-keyed definitions + the registry).  These tests pin the converged
behaviour: the registry is the single source of truth, every test is placed in
exactly one collection, and the finder speaks ``test_id``.
"""

from analyzer import TEST_REGISTRY
from finder import categorize_registry, find_matching_tests, get_catalog
from registry_details import REGISTRY_DETAILS


def test_every_registry_test_is_categorized_exactly_once():
    cats = categorize_registry(TEST_REGISTRY)
    seen: list[str] = []
    for c in cats:
        seen.extend(c["tests"])
    assert sorted(seen) == sorted(TEST_REGISTRY), (
        "collections dropped or duplicated tests")


def test_prediction_interval_is_placed():
    placed = {t for c in categorize_registry(TEST_REGISTRY) for t in c["tests"]}
    assert "prediction_interval" in placed


def test_catalog_payload_is_registry_only():
    titles = {tid: entry["name"] for tid, entry in TEST_REGISTRY.items()}
    payload = get_catalog(titles, TEST_REGISTRY)
    assert "definitions" not in payload
    assert "categories" not in payload
    assert payload["registry_categories"]
    assert all(k in TEST_REGISTRY for k in payload["checks"])


def test_finder_returns_registry_test_ids():
    ids = find_matching_tests({
        "objective": "Comparison", "dependent_var": "Continuous",
        "independent_var": "Categorical", "groups": "2",
        "relation": "Independent", "distribution": "Normal",
    })
    assert ids
    assert all(t in TEST_REGISTRY for t in ids)


def test_all_detail_pages_are_keyed_by_registry_id():
    stray = sorted(k for k in REGISTRY_DETAILS if k not in TEST_REGISTRY)
    assert not stray, "detail pages with no registry test: " + ", ".join(stray)


def test_r_backed_tests_have_detail_pages():
    missing = sorted(
        t for t in TEST_REGISTRY if t.startswith("r_") and t not in REGISTRY_DETAILS
    )
    assert not missing, "R-backed tests missing a catalog page: " + ", ".join(missing)


def test_every_compare_groups_test_has_a_refined_section():
    """No test should fall into the bare 'Compare Groups' catch-all.

    An unrefined test used to surface as its own one-test category at the end
    of the Analyze page (Cox–Stuart was the last offender).
    """
    import grouping

    stray = sorted(
        tid for tid, entry in TEST_REGISTRY.items()
        if entry.get("group") == "Compare Groups" and not grouping.is_refined(tid)
    )
    assert not stray, "unrefined 'Compare Groups' tests: " + ", ".join(stray)


def test_cox_stuart_sits_with_the_nonparametrics():
    import grouping

    assert grouping.refined_group("r_cox_stuart", "Compare Groups") == "Non-parametric"
    cats = categorize_registry(TEST_REGISTRY)
    sections = {
        c["main"] if not c.get("sub") else f"{c['main']} / {c['sub']}": c["tests"]
        for c in cats
    }
    assert "r_cox_stuart" in sections.get("Non-parametric", [])
    assert "Compare Groups" not in sections


def _catalogued_analyses():
    return sorted(t for t, v in TEST_REGISTRY.items()
                  if v.get("kind") in ("dataset", "r") and not v.get("module"))


def test_every_registry_analysis_has_a_catalog_page():
    """Without a page the Test Catalog shows an error and the finder cannot
    recommend the analysis; keep the gap from coming back."""
    missing = [t for t in _catalogued_analyses() if t not in REGISTRY_DETAILS]
    assert not missing, "analyses without a Test Catalog page: " + ", ".join(missing)


def test_every_catalog_page_is_findable_or_says_why_not():
    from finder_knowledge import SPECS

    for test_id in _catalogued_analyses():
        spec = SPECS[test_id]
        assert spec.findable or spec.reason.strip(), test_id
