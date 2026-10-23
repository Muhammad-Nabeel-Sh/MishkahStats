"""User SQL (console, filter, compute) may only SELECT from datasets (sql_guard.py)."""

import pandas as pd
import pytest

from datasets import DatasetManager


@pytest.fixture()
def dm(tmp_path):
    m = DatasetManager(data_dir=str(tmp_path))
    m._register_df(pd.DataFrame({"x": [1, 2, 3, 4], "g": ["a", "a", "b", "b"]}), "t")
    m._register_df(pd.DataFrame({"y": [10, 20]}), "other")
    secret = tmp_path / "secret.csv"
    secret.write_text("k\nhunter2\n")
    yield m, str(secret).replace("\\", "/")
    m.conn.close()


def sql(m, text):
    return m.transform("t", [{"op": "sql", "sql": text}])


def test_valid_select_and_cte_and_join_allowed(dm):
    m, _ = dm
    sql(m, "WITH s AS (SELECT * FROM {src} WHERE x > 1) SELECT s.*, (SELECT max(y) FROM other) AS m FROM s")
    assert m.count("t")["total"] == 3
    m.transform("t", [{"op": "filter", "expr": "g = 'b'"}])
    m.transform("t", [{"op": "compute", "column": "x2", "expr": "x * 2"}])
    assert m.count("t")["total"] == 2


@pytest.mark.parametrize(
    "query",
    [
        "SELECT * FROM read_csv('{secret}')",
        "SELECT * FROM '{secret}'",
        "SELECT * FROM {src} WHERE x IN (SELECT 1 FROM read_text('{secret}'))",
        "SELECT * FROM glob('*')",
        "SELECT * FROM run_history",
        "SELECT 1; DROP TABLE t",
    ],
)
def test_console_blocks_file_access_and_multiple_statements(dm, query):
    m, secret = dm
    with pytest.raises(ValueError):
        sql(m, query.replace("{secret}", secret))
    assert m.count("t")["total"] == 4


def test_filter_and_compute_injection_blocked(dm):
    m, secret = dm
    with pytest.raises(ValueError):
        m.transform("t", [{"op": "filter", "expr": f"x IN (SELECT 1 FROM read_csv('{secret}'))"}])
    with pytest.raises(ValueError):
        m.transform("t", [{"op": "filter", "expr": "1=1; DROP TABLE other"}])
    with pytest.raises(ValueError):
        m.transform("t", [{"op": "compute", "column": "z",
                           "expr": f"1) AS z FROM read_csv('{secret}') --"}])
    assert m.count("t")["total"] == 4 and m.count("other")["total"] == 2
