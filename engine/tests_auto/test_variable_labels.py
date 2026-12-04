"""Editable value labels in Variable View."""

import pandas as pd

from datasets import DatasetManager


def test_update_variables_writes_value_labels(tmp_path):
    manager = DatasetManager(data_dir=str(tmp_path))
    did = manager.register_dataframe(
        pd.DataFrame({"sex": [1, 2, 1]}), "labels_probe"
    )
    meta = manager.update_variables(
        did,
        [
            {
                "name": "sex",
                "label": "Sex",
                "measure": "nominal",
                "value_labels": {"1": "Male", "2": "Female"},
            }
        ],
    )
    sex = next(v for v in meta["variables"] if v["name"] == "sex")
    assert sex["label"] == "Sex"
    assert sex["value_labels"] == {"1": "Male", "2": "Female"}
    assert any("VALUE LABELS" in row["syntax"] for row in manager.syntax_log(did))

    # Clearing the labels removes the mapping but keeps the variable.
    meta = manager.update_variables(did, [{"name": "sex", "value_labels": None}])
    sex = next(v for v in meta["variables"] if v["name"] == "sex")
    assert sex["value_labels"] is None


def test_user_missing_codes_mask_analysis_view_only(tmp_path):
    manager = DatasetManager(data_dir=str(tmp_path))
    did = manager.register_dataframe(
        pd.DataFrame({"score": [1.0, 2.0, 9.0, 9.0]}), "missing_probe"
    )
    manager.update_variables(
        did,
        [{"name": "score", "user_missing": [{"lo": 9, "hi": 9}]}],
    )
    meta = manager.meta(did)
    score = next(v for v in meta["variables"] if v["name"] == "score")
    assert score["user_missing"] == [{"lo": 9, "hi": 9}]
    # Stored data remains intact; the analysis view masks the declared codes.
    assert manager.get_df(did)["score"].tolist() == [1.0, 2.0, 9.0, 9.0]
    assert manager.get_analysis_df(did)["score"].isna().sum() == 2
    # Removing the declaration restores the analysis view without a data edit.
    manager.update_variables(did, [{"name": "score", "user_missing": None}])
    assert manager.get_analysis_df(did)["score"].isna().sum() == 0
