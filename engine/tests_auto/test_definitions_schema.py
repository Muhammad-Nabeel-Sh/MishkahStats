"""Schema/sync tests for the finder content data files.

Guards audit report round-2 findings T2 (test_definitions.json quality) and
T3 (single p-value formatter): every content entry must be complete and
typographically clean, every definition must resolve to a live engine test,
and the shared p-value formatter must behave consistently.
"""

import json
from pathlib import Path

import pytest

from results import format_p_value

ENGINE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ENGINE_DIR / "data"

REQUIRED_DEFINITION_FIELDS = [
    "name", "Objective", "Dependent_Variable", "Independent_Variable",
    "Groups", "Relation", "Distribution", "Explanation", "Example",
    "Formula", "Decision Rules", "Core_Assumptions", "Interpretation",
    "Realworld_Applications",
]

RICH_DETAIL_FIELDS = ["name", "test_id", "explanation", "formula",
                      "decision_rules", "core_assumptions", "interpretation",
                      "example"]


def _load_definitions() -> list[dict]:
    raw = (DATA_DIR / "test_definitions.json").read_text(encoding="utf-8")
    return json.loads(raw)


def _registry_titles() -> dict[str, str]:
    from analyzer import TEST_REGISTRY

    return {tid: entry["name"] for tid, entry in TEST_REGISTRY.items()}


def test_every_definition_has_complete_field_set():
    for entry in _load_definitions():
        for field in REQUIRED_DEFINITION_FIELDS:
            value = entry.get(field)
            assert value not in (None, ""), (
                f"'{entry['name']}' is missing '{field}'")
            assert str(value).strip(), (
                f"'{entry['name']}' has a blank '{field}'")


def test_definitions_have_no_known_typos_or_repeated_test_names():
    for entry in _load_definitions():
        text = " ".join(str(entry.get(f) or "") for f in
                        ("Explanation", "Decision Rules", "Core_Assumptions",
                         "Interpretation"))
        assert "hyposthesis" not in text and "hyosthesis" not in text, (
            f"typo in '{entry['name']}'")
        # "One-Sample t-test This test is used to…" style duplication
        name = str(entry["name"])
        first_token = name.split()[0].lower()
        assert f"{first_token}this test" not in text.lower().replace(" ", ""), (
            f"test name repeated inline in '{entry['name']}'")


def test_every_definition_resolves_to_a_live_test():
    from finder import test_id_for_name

    titles = _registry_titles()
    unresolved = [
        d["name"] for d in _load_definitions()
        if test_id_for_name(d["name"], titles) is None
    ]
    assert not unresolved, (
        "definitions with no registry test: " + ", ".join(unresolved))


def test_registry_details_entries_are_complete():
    from registry_details import REGISTRY_DETAILS

    assert REGISTRY_DETAILS, "registry_details is empty"
    for test_id, detail in REGISTRY_DETAILS.items():
        for field in RICH_DETAIL_FIELDS:
            assert (detail.get(field) not in (None, "")), (
                f"registry_details['{test_id}'] is missing '{field}'")
        assert detail["test_id"] == test_id, (
            f"registry_details['{test_id}'] test_id mismatch")


def test_registry_details_ids_exist_in_registry():
    from registry_details import REGISTRY_DETAILS

    titles = _registry_titles()
    assert set(REGISTRY_DETAILS).issubset(titles), (
        "registry_details ids not in TEST_REGISTRY: "
        + ", ".join(sorted(set(REGISTRY_DETAILS) - set(titles))))


def test_every_definition_has_recommended_checks():
    checks = json.loads(
        (DATA_DIR / "recommended_checks.json").read_text(encoding="utf-8"))
    missing = [
        d["name"] for d in _load_definitions()
        if not checks.get(d["name"])
    ]
    assert not missing, (
        "definitions without recommended assumption checks: "
        + ", ".join(missing))


def test_recommended_checks_have_valid_shape():
    checks = json.loads(
        (DATA_DIR / "recommended_checks.json").read_text(encoding="utf-8"))
    assert checks, "recommended_checks.json is empty"
    for name, entries in checks.items():
        assert isinstance(entries, list) and entries, f"'{name}' has no checks"
        for entry in entries:
            assert isinstance(entry, list) and len(entry) == 3, (
                f"'{name}' check entry must be [diag, cat, desc]: {entry!r}")
            assert all(str(x).strip() for x in entry), (
                f"'{name}' has a blank check field: {entry!r}")


def test_check_display_names_resolve_to_live_tests():
    from analyzer import TEST_REGISTRY
    from finder import _CHECK_TO_TEST_ID

    checks = json.loads(
        (DATA_DIR / "recommended_checks.json").read_text(encoding="utf-8"))
    unknown = {
        _CHECK_TO_TEST_ID[diag]
        for entries in checks.values()
        for diag, _cat, _desc in entries
        if diag in _CHECK_TO_TEST_ID and _CHECK_TO_TEST_ID[diag] not in TEST_REGISTRY
    }
    assert not unknown, (
        "check ids not in TEST_REGISTRY: " + ", ".join(sorted(unknown)))


def test_registry_entries_are_structurally_valid():
    from analyzer import TEST_REGISTRY

    assert TEST_REGISTRY
    for tid, entry in TEST_REGISTRY.items():
        assert entry.get("name"), f"'{tid}' has no name"
        assert entry.get("category") and entry.get("group"), (
            f"'{tid}' missing category/group")
        assert entry.get("kind") in ("prep", "dataset", "r"), (
            f"'{tid}' unknown kind {entry.get('kind')!r}")
        spec = entry.get("spec") or {}
        for key in ("roles", "options", "levels"):
            if key in spec:
                assert isinstance(spec[key], list), (
                    f"'{tid}' spec.{key} is not a list")

def test_registry_does_not_export_engine_internals():
    from analyzer import TEST_REGISTRY

    for tid, entry in TEST_REGISTRY.items():
        assert "run" not in entry.get("spec", {}), f"'{tid}' leaks run in spec"


# ── shared p-value formatter (T3) ──────────────────────────────────────────


def test_format_p_value_thresholds():
    assert format_p_value(0.5) == "p = 0.500"
    assert format_p_value(0.001) == "p = 0.001"
    assert format_p_value(0.0005) == "p = 0.0005"
    assert format_p_value(0.00005) == "p < .0001"
    assert format_p_value(1e-9) == "p < .0001"
    assert format_p_value(float("nan")) == "—"


def test_format_p_value_never_zero_or_threshold_gap():
    # No formatted output may render a misleading "p = 0.000"; the 0.0001–0.001
    # band must print at 4 dp instead of rounding to a fake "0.000"/"0.001".
    for p in (0.00009, 0.0001, 0.0005, 0.0009, 0.001, 0.01, 0.1):
        out = format_p_value(p)
        assert out != "p = 0.000", out
    assert format_p_value(0.0009) == "p = 0.0009"  # never silently "p = 0.001"
    assert format_p_value(0.001) == "p = 0.001"