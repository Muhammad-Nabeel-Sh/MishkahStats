"""One set of variable types across the app: the 8 kinds of Define variables
are stored per variable, shown and edited in Variable View, and set the
3-level measure the analyses read."""

import pytest

from datasets import DatasetManager, MEASURE_FOR_KIND, VAR_KINDS, infer_kind
from tests_auto.test_create_dataset import STUDY


@pytest.fixture
def manager(tmp_path):
    return DatasetManager(data_dir=str(tmp_path / "data"))


def _vars(manager, ds):
    return {v["name"]: v for v in manager.meta(ds)["variables"]}


def test_created_types_are_kept(manager):
    ds = manager.create_dataset("Kinds", STUDY)["id"]
    v = _vars(manager, ds)
    assert {n: v[n]["kind"] for n in v} == {s["name"]: s["type"] for s in STUDY}
    # binary and ID are no longer lost behind "nominal"
    assert v["smoker"]["kind"] == "binary" and v["smoker"]["measure"] == "nominal"
    assert v["patient_id"]["kind"] == "id"


def test_changing_the_type_sets_the_measure(manager):
    ds = manager.create_dataset("Kinds", STUDY)["id"]
    for kind in VAR_KINDS:
        before = _vars(manager, ds)["visits"]["measure"]
        manager.update_variables(ds, [{"name": "visits", "kind": kind}])
        v = _vars(manager, ds)["visits"]
        assert v["kind"] == kind
        assert v["measure"] == (MEASURE_FOR_KIND[kind] or before)


def test_a_measure_alone_re_infers_the_type(manager):
    ds = manager.create_dataset("Kinds", STUDY)["id"]
    manager.update_variables(ds, [{"name": "smoker", "measure": "ordinal"}])
    v = _vars(manager, ds)["smoker"]
    assert (v["measure"], v["kind"]) == ("ordinal", "ordinal")


def test_bad_type_is_refused(manager):
    ds = manager.create_dataset("Kinds", STUDY)["id"]
    with pytest.raises(ValueError, match="Bad variable type"):
        manager.update_variables(ds, [{"name": "age", "kind": "scale"}])


def test_types_survive_a_clone(manager):
    ds = manager.create_dataset("Kinds", STUDY)["id"]
    copy = manager.clone_dataset(ds, "Kinds copy")
    assert _vars(manager, copy)["smoker"]["kind"] == "binary"


def test_imported_data_gets_an_inferred_type(manager):
    v = _vars(manager, "clinical_example")
    assert all(x["kind"] in VAR_KINDS for x in v.values())
    assert infer_kind("DOUBLE", "scale") == "continuous"
    assert infer_kind("DATE", "ordinal") == "date"
    assert infer_kind("TIMESTAMP WITH TIME ZONE", "ordinal") == "date"
    assert infer_kind("BIGINT", "ordinal") == "ordinal"
    assert infer_kind("VARCHAR", "nominal") == "nominal"
