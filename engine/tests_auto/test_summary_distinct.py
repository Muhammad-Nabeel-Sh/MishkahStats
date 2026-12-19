"""Data summary counts distinct values exactly.

DuckDB SUMMARIZE's approx_unique is a HyperLogLog estimate: it gave 33
distinct car names for mtcars, which has 32 rows. Reference: pandas nunique.
"""

from datasets import DatasetManager


def test_distinct_counts_are_exact(tmp_path):
    dm = DatasetManager(data_dir=str(tmp_path / "data"))
    df = dm.get_df("mtcars")
    got = {v["name"]: v["distinct"] for v in dm.summary("mtcars")["variables"]}
    assert got == {c: int(df[c].nunique()) for c in df.columns}
    assert got["model"] == 32
