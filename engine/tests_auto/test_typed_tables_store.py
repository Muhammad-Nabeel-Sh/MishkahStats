"""Server-side persistence of Prism-style data-table definitions."""

import pandas as pd
import pytest

import project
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
