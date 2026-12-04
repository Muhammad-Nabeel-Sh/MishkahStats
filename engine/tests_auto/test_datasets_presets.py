"""Preset dataset registry tests (D1–D4).

Validates that every registry entry loads, provenance is exposed, the
recommended-dataset mapping resolves to real test ids, and reset works for
embedded presets.
"""

import json
from pathlib import Path

import pandas as pd
import pytest

from analyzer import TEST_REGISTRY
from datasets import DATASETS_REGISTRY, EMBEDDED_DATASETS_DIR, DatasetManager

REGISTRY = json.loads(DATASETS_REGISTRY.read_text(encoding="utf-8"))["datasets"]


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("presets")))


def test_every_registry_file_exists():
    for entry in REGISTRY:
        if entry.get("synthetic") or not entry.get("file"):
            continue
        path = EMBEDDED_DATASETS_DIR / entry["file"]
        assert path.exists(), f"missing CSV for {entry['id']}: {entry['file']}"


def test_every_registry_dataset_loads(manager):
    ids = {d["id"] for d in manager.list_datasets()}
    for entry in REGISTRY:
        if entry.get("synthetic") or not entry.get("file"):
            continue
        assert entry["id"] in ids, f"{entry['id']} not registered"
        meta = manager.meta(entry["id"])
        assert meta["n"] > 0, f"{entry['id']} is empty"
        assert meta["variables"], f"{entry['id']} has no variables"


def test_every_registry_entry_has_details():
    """Every registry entry must carry a description, domain, tags and license."""
    for entry in REGISTRY:
        assert entry.get("description"), f"{entry['id']} missing description"
        assert entry.get("domain"), f"{entry['id']} missing domain"
        assert entry.get("tags"), f"{entry['id']} missing tags"
        assert entry.get("license"), f"{entry['id']} missing license"


def test_synthetic_domain_datasets(manager):
    for ds in ("mmrm_trial", "competing_risks", "dif_items"):
        meta = manager.meta(ds)
        assert meta["n"] > 0
        assert meta["variables"]


def test_list_datasets_exposes_provenance(manager):
    by_id = {d["id"]: d for d in manager.list_datasets()}
    bcg = by_id["bcg_meta"]
    assert bcg["description"]
    assert bcg["license"]
    assert bcg["domain"] == "Meta-analysis"
    assert bcg["source_url"]


def test_meta_exposes_provenance(manager):
    meta = manager.meta("holzinger_swineford")
    assert meta["license"]
    assert "recommended_for" in meta


def test_list_datasets_exposes_default(manager):
    defaults = [d["id"] for d in manager.list_datasets() if d.get("default")]
    assert defaults == ["clinical_example"]


def test_register_dataframe_avoids_case_insensitive_name_collisions(manager):
    df = pd.DataFrame({"x": [1, 2]})
    first = manager.register_dataframe(df, "CaseCollision")
    second = manager.register_dataframe(df, "casecollision")
    assert first != second
    assert first.casefold() != second.casefold()


def test_recommended_dataset_mapping(manager):
    expected = {
        "r_linear_mixed": "sleepstudy",
        "r_gee": "dietox",
        "r_mmrm": "mmrm_trial",
        "r_finegray": "pbc",
        "r_dif": "dif_items",
        "r_irt": "lsat6",
        "r_efa": "holzinger_swineford",
        "r_decision_curve": "gbsg",
        "r_missing_patterns": "nhanes",
        "r_ps_match": "lalonde",
        "r_aipw": "lalonde",
    }
    for test_id, ds_id in expected.items():
        rec = manager.recommended_dataset(test_id)
        assert rec is not None, test_id
        assert rec["dataset_id"] == ds_id, (test_id, rec)


def test_recommended_falls_back_to_default(manager):
    rec = manager.recommended_dataset("independent_ttest")
    assert rec is not None
    assert rec["dataset_id"] == "clinical_example"


def test_recommended_for_ids_exist():
    for entry in REGISTRY:
        for test_id in entry.get("recommended_for", []):
            assert test_id in TEST_REGISTRY, f"{entry['id']} recommends unknown test {test_id}"


def test_reset_embedded_preset(manager):
    manager.conn.execute('DELETE FROM "lung" WHERE 1=0')  # no-op to ensure table exists
    before = manager.meta("lung")["n"]
    result = manager.reset("lung")
    assert result["n"] == before > 0
