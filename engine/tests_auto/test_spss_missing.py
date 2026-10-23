"""SPSS user-missing values: blanked in the data, definitions kept in metadata."""

import pandas as pd
import pyreadstat

from datasets import DatasetManager


def test_sav_user_missing_blanked_and_recorded(tmp_path):
    src = tmp_path / "survey.sav"
    df = pd.DataFrame({"score": [1.0, 2.0, 99.0, -9.0, 5.0, 150.0], "grp": list("aabbcz")})
    pyreadstat.write_sav(
        df, str(src),
        missing_ranges={"score": [-9, {"lo": 99, "hi": 200}], "grp": ["z"]},
    )

    m = DatasetManager(data_dir=str(tmp_path / "store"))
    try:
        meta = m.import_file(src.read_bytes(), "survey.sav")
        data = m.get_df(meta["id"])
        assert data["score"].tolist()[:2] == [1.0, 2.0]
        assert data["score"].isna().tolist() == [False, False, True, True, False, True]
        assert data["score"].mean() == (1 + 2 + 5) / 3
        assert pd.isna(data["grp"].iloc[5])

        by_name = {v["name"]: v for v in meta["variables"]}
        assert {"lo": -9.0, "hi": -9.0} in by_name["score"]["user_missing"]
        assert {"lo": 99.0, "hi": 200.0} in by_name["score"]["user_missing"]
        assert by_name["grp"]["user_missing"] == [{"lo": "z", "hi": "z"}]

        syntax = " ".join(e["syntax"] for e in m.syntax_log(meta["id"]))
        assert "MISSING VALUES score (" in syntax and "99 THRU 200" in syntax
    finally:
        m.conn.close()
