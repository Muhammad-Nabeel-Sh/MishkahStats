"""The dataset store survives the engine being killed (no clean shutdown).

DuckDB 1.5 cannot replay an ALTER TABLE ... ADD COLUMN on a table with a
`DEFAULT current_timestamp` column from the WAL when the file is opened as the
default database. Start-up therefore checkpoints after its schema migrations,
and _connect_store recovers such a WAL by replaying it through ATTACH.
"""

import os
import subprocess
import sys
from pathlib import Path

import datasets

ENGINE = Path(datasets.__file__).resolve().parent

_KILL_AFTER_START = """
import os, sys
sys.path.insert(0, sys.argv[2])
from datasets import DatasetManager
m = DatasetManager(data_dir=sys.argv[1])
m.conn.execute("INSERT INTO run_history (id, kind) VALUES ('after-start', 'x')")
os._exit(0)  # simulate a force-kill: no close, no final checkpoint
"""

_BROKEN_WAL = """
import os, sys, duckdb
c = duckdb.connect(sys.argv[1])
c.execute("CREATE TABLE t (id VARCHAR, ts TIMESTAMP DEFAULT current_timestamp)")
c.execute("ALTER TABLE t ADD COLUMN extra VARCHAR")
c.execute("INSERT INTO t (id) VALUES ('kept')")
os._exit(0)
"""


def _run(code, *args):
    subprocess.run([sys.executable, "-c", code, *map(str, args)], check=True, cwd=ENGINE)


def test_store_reopens_after_kill_following_startup(tmp_path):
    _run(_KILL_AFTER_START, tmp_path, ENGINE)
    m = datasets.DatasetManager(data_dir=str(tmp_path))
    try:
        rows = m.conn.execute("SELECT id FROM run_history WHERE id = 'after-start'").fetchall()
        assert rows == [("after-start",)]
    finally:
        m.conn.close()


def test_unreplayable_wal_is_recovered_with_backup(tmp_path):
    db = tmp_path / "datasets.duckdb"
    _run(_BROKEN_WAL, db)
    con = datasets._connect_store(db)
    try:
        assert con.execute("SELECT id FROM t").fetchall() == [("kept",)]
    finally:
        con.close()
    # If this DuckDB still has the replay bug, recovery ran and kept a backup.
    backups = [p for p in tmp_path.iterdir() if p.name.startswith("wal-recovery-")]
    for backup in backups:
        assert (backup / "datasets.duckdb.wal").exists()
    assert not Path(f"{db}.wal").exists() or os.path.getsize(f"{db}.wal") == 0
