"""Reset to original works for the generated example datasets.

clinical_example, mmrm_trial, competing_risks and dif_items are generated at
start-up rather than read from a CSV, so Reset failed with "Original CSV not
found for builtin". Reset now restores the generated data and its labels.
"""

import pytest

from datasets import DatasetManager

SYNTHETIC = ["clinical_example", "mmrm_trial", "competing_risks", "dif_items"]


@pytest.fixture()
def dm(tmp_path):
    return DatasetManager(data_dir=str(tmp_path / "data"))


@pytest.mark.parametrize("ds", SYNTHETIC)
def test_reset_restores_generated_dataset(dm, ds):
    before = dm.get_df(ds)
    labels = {v["name"]: v.get("label") for v in dm.meta(ds)["variables"]}
    first = before.columns[0]
    dm.transform(ds, [{"op": "compute", "column": "extra_col", "expr": "1"}])
    dm.transform(ds, [{"op": "filter", "expr": "1 = 0"}])
    dm.update_variables(ds, [{"name": first, "label": "Changed label"}])
    assert len(dm.get_df(ds)) == 0

    dm.reset(ds)
    after = dm.get_df(ds)
    assert list(after.columns) == list(before.columns)
    assert after.equals(before)
    assert {v["name"]: v.get("label") for v in dm.meta(ds)["variables"]} == labels
