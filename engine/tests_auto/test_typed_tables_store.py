"""Server-side persistence of Prism-style data-table definitions."""

import pandas as pd
import pytest

import project
from analyzer import list_tests
from datasets import DatasetManager


@pytest.fixture()
def manager(tmp_path):
    return DatasetManager(data_dir=str(tmp_path))


def _table(name="Body weights"):
    return {
        "name": name,
        "kind": "column",
        "columns": ["Control", "Treated"],
        "rows": [["4.1", "5.6"], ["3.9", "6.0"]],
        "replicates": 1,
        "enabledAnalyses": ["independent_ttest"],
        "formats": ["auto", "auto"],
        "widths": [160, 160],
        "datasetId": None,
    }


def test_typed_table_crud(manager):
    did = manager.register_dataframe(pd.DataFrame({"value": [1.0, 2.0]}), "tt_data")
    saved = manager.upsert_typed_table({
        "id": "t_demo",
        "name": "Body weights",
        "table": {**_table(), "datasetId": did},
        "dataset_id": did,
    })
    assert saved["id"] == "t_demo"
    assert saved["dataset_id"] == did
    assert saved["table"]["kind"] == "column"

    assert [t["id"] for t in manager.list_typed_tables()] == ["t_demo"]
    updated = manager.upsert_typed_table({
        "id": "t_demo",
        "name": "Renamed",
        "table": {**_table("Renamed"), "datasetId": did},
        "dataset_id": did,
    })
    assert updated["name"] == "Renamed"
    assert updated["position"] == saved["position"]

    manager.delete_typed_table("t_demo")
    assert manager.list_typed_tables() == []


def test_typed_table_survives_project_roundtrip(tmp_path):
    source = DatasetManager(data_dir=str(tmp_path / "source"))
    did = source.register_dataframe(pd.DataFrame({"value": [1.0, 2.0, 3.0]}), "tt_data")
    source.upsert_typed_table({
        "id": "t_project",
        "name": "Project table",
        "table": {**_table("Project table"), "datasetId": did},
        "dataset_id": did,
    })
    raw = project.export_project(source, dataset_ids=[])
    assert b"typed_tables.json" in raw

    target = DatasetManager(data_dir=str(tmp_path / "target"))
    out = project.import_project(target, raw)
    tables = target.list_typed_tables()
    assert len(tables) == 1
    table = tables[0]
    assert table["name"] == "Project table"
    mapped = out["datasets"][did]
    assert table["dataset_id"] == mapped
    assert table["table"]["datasetId"] == mapped
    assert target.meta(mapped)["n"] == 3


def test_metadata_update_does_not_clear_working_dataset(manager):
    did = manager.register_dataframe(pd.DataFrame({"value": [1.0]}), "tt_keep")
    manager.upsert_typed_table({
        "id": "t_keep",
        "name": "Keep",
        "table": {**_table("Keep"), "datasetId": did},
        "dataset_id": did,
    })
    updated = manager.upsert_typed_table({
        "id": "t_keep",
        "name": "Renamed",
        "table": {**_table("Renamed"), "datasetId": None},
    })
    assert updated["dataset_id"] == did


def test_deleted_table_dataset_is_kept_as_null(manager):
    saved = manager.upsert_typed_table({
        "id": "t_missing",
        "name": "Missing",
        "table": _table("Missing"),
        "dataset_id": "not_a_dataset",
    })
    assert saved["dataset_id"] is None


EXTRA = [{"id": "a_1", "test_id": "one_sample_ttest", "title": "One-sample t test",
          "params": {"variable": "value", "mu": 5, "levels": ["A", "B"]}}]


def test_added_analyses_survive_save_and_project_roundtrip(tmp_path):
    source = DatasetManager(data_dir=str(tmp_path / "source"))
    did = source.register_dataframe(pd.DataFrame({"value": [1.0, 2.0, 3.0]}), "tt_data")
    saved = source.upsert_typed_table({
        "id": "t_extra",
        "name": "Extra",
        "table": {**_table("Extra"), "datasetId": did, "extraAnalyses": EXTRA},
        "dataset_id": did,
    })
    assert saved["table"]["extraAnalyses"] == EXTRA

    target = DatasetManager(data_dir=str(tmp_path / "target"))
    project.import_project(target, project.export_project(source, dataset_ids=[]))
    assert target.list_typed_tables()[0]["table"]["extraAnalyses"] == EXTRA


def test_options_that_save_columns_are_recognisable_by_name():
    """The Data Tables panel reruns analyses live and drops options named save_*
    (frontend/src/lib/extraAnalyses.ts). An option that saves columns under
    another name would add them to the table's dataset on every edit.
    """
    found = 0
    for test in list_tests():
        if test["kind"] == "prep":
            continue
        for field in test["spec"]["options"]:
            saves = field["label"].lower().startswith("save ")
            assert saves == field["name"].startswith("save_"), (test["id"], field["name"])
            if saves:
                assert field["kind"] == "checkbox" and field["default"] is False, (test["id"], field["name"])
                found += 1
    assert found > 0
