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
