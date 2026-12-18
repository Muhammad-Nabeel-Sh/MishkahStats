"""Every example statement in the Analyze page's SQL panel runs in DuckDB.

The examples live in frontend/src/lib/sqlExamples.ts. They used to name the
column ``group`` unquoted, which DuckDB rejects because GROUP is reserved.
"""

import json
import re
from pathlib import Path

import duckdb
import pytest

TS = Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "sqlExamples.ts"


def _examples():
    text = TS.read_text(encoding="utf-8")
    out = []
    for m in re.finditer(r'sql:\s*("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')', text):
        lit = m.group(1)
        if lit[0] == "'":
            lit = '"' + lit[1:-1].replace('\\\'', "'").replace('"', '\\"') + '"'
        out.append(json.loads(lit))
    return out


def test_examples_found():
    assert len(_examples()) >= 8


@pytest.mark.parametrize("sql", _examples())
def test_example_runs(sql):
    con = duckdb.connect()
    con.execute("""CREATE TABLE d AS SELECT * FROM (VALUES
        (1, 'A', 20, 1.5, 2.0, 10.0, 'ann', DATE '2024-01-02'),
        (2, 'B', 15, 12.0, 3.5, 12.0, 'bob', DATE '2023-05-06'),
        (3, 'A', 40, 7.0, 1.0, 9.0, 'cy', DATE '2022-07-08'))
        AS t(id, "group", age, x, y, score, name, date)""")
    con.execute(sql.replace("{src}", "d")).fetchall()
