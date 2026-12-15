"""Undo, redo and checkpoint history: every step survives a full stack, and a delete clears it."""

import pandas as pd
import pytest

from datasets import DatasetManager


@pytest.fixture
def manager(tmp_path):
    return DatasetManager(data_dir=str(tmp_path / "data"))


def _ds(manager, name="hist"):
    return manager.register_dataframe(pd.DataFrame({"id": [1, 2]}), name)


def _cols(manager, d):
    return [c for c in manager._columns(d)]


def _expect(n):
    return ["id"] + [f"c{i}" for i in range(1, n + 1)]


def test_fourteen_changes_then_ten_undos_and_all_redos(manager):
    d = _ds(manager)
    for i in range(1, 15):
        manager.mark(d)
        manager.add_column(d, f"c{i}")
    assert _cols(manager, d) == _expect(14)
    for k in range(1, 11):
        manager.undo(d)
        assert _cols(manager, d) == _expect(14 - k), f"undo {k}"
    with pytest.raises(ValueError, match="Nothing to undo"):
        manager.undo(d)
    for k in range(1, 11):
        manager.redo(d)
        assert _cols(manager, d) == _expect(4 + k), f"redo {k}"
    with pytest.raises(ValueError, match="Nothing to redo"):
        manager.redo(d)


def test_eight_checkpoints_then_five_rollbacks(manager):
    d = _ds(manager)
    for i in range(1, 9):
        manager.checkpoint(d)
        manager.add_column(d, f"c{i}")
    for k in range(1, 6):
        manager.rollback(d)
        assert _cols(manager, d) == _expect(8 - k), f"rollback {k}"
    with pytest.raises(ValueError, match="No checkpoint"):
        manager.rollback(d)


def test_a_failed_undo_or_rollback_does_not_lose_the_step(manager, monkeypatch):
    d = _ds(manager)
    manager.mark(d)
    manager.checkpoint(d)
    manager.add_column(d, "c1")
    real = manager._rebuild

    def boom(*a, **k):
        raise RuntimeError("disk full")

    monkeypatch.setattr(manager, "_rebuild", boom)
    with pytest.raises(RuntimeError):
        manager.undo(d)
    with pytest.raises(RuntimeError):
        manager.rollback(d)
    assert manager.history(d) == {"undo": 1, "redo": 0}
    monkeypatch.setattr(manager, "_rebuild", real)
    manager.undo(d)
    assert _cols(manager, d) == ["id"]
    manager.redo(d)
    assert _cols(manager, d) == ["id", "c1"]
    manager.rollback(d)
    assert _cols(manager, d) == ["id"]


def test_a_failed_redo_does_not_lose_the_step(manager, monkeypatch):
    d = _ds(manager)
    manager.mark(d)
    manager.add_column(d, "c1")
    manager.undo(d)
    real = manager._rebuild
    monkeypatch.setattr(manager, "_rebuild", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
    with pytest.raises(RuntimeError):
        manager.redo(d)
    assert manager.history(d) == {"undo": 0, "redo": 1}
    monkeypatch.setattr(manager, "_rebuild", real)
    manager.redo(d)
    assert _cols(manager, d) == ["id", "c1"]


def test_delete_clears_the_history_and_its_tables(manager):
    d = _ds(manager)
    manager.mark(d)
    manager.add_column(d, "c1")
    manager.mark(d)
    manager.undo(d)            # leaves one undo step and one redo step
    manager.checkpoint(d)
    manager.delete_dataset(d)
    left = [t for t in manager._table_names() if t.startswith(("__undo_hist", "__redo_hist", "__ckpt_hist"))]
    assert left == []
    d2 = manager.register_dataframe(pd.DataFrame({"zzz": [9]}), "hist")
    assert d2 == d
    assert manager.history(d2) == {"undo": 0, "redo": 0}
    with pytest.raises(ValueError, match="Nothing to undo"):
        manager.undo(d2)
    with pytest.raises(ValueError, match="No checkpoint"):
        manager.rollback(d2)


def _leftovers(manager):
    return [t for t in manager._table_names() if t.startswith(("__undo_", "__redo_", "__ckpt_"))]


def test_snapshot_tables_from_an_earlier_session_are_dropped_on_open(tmp_path):
    path = str(tmp_path / "data")
    m = DatasetManager(data_dir=path)
    d = _ds(m)
    notes = m.register_dataframe(pd.DataFrame({"k": [1, 2, 3]}), "undo_notes")
    other = m.register_dataframe(pd.DataFrame({"k": [4]}), "ckpt_data")
    for _ in range(3):
        m.mark(d)
        m.add_column(d, f"c{_}")
    m.mark(d)
    m.undo(d)
    m.checkpoint(d)
    m.conn.execute('CREATE TABLE "__orig_hist" AS SELECT * FROM "hist"')   # the reset snapshot
    assert len(_leftovers(m)) >= 4
    m.conn.close()

    again = DatasetManager(data_dir=path)
    assert _leftovers(again) == []
    assert again.meta(d)["n"] == 2 and again.meta(notes)["n"] == 3 and again.meta(other)["n"] == 1
    assert any(x["id"] == notes for x in again.list_datasets())
    assert "__orig_hist" in again._table_names()         # the reset snapshot is not a history table


def test_a_cleanup_failure_does_not_stop_the_store_opening(tmp_path, monkeypatch):
    m = DatasetManager(data_dir=str(tmp_path / "data"))
    d = _ds(m)
    m.mark(d)

    def boom(*a, **k):
        raise RuntimeError("catalog unavailable")

    monkeypatch.setattr(m, "_table_names", boom)
    m._drop_leftover_snapshots()          # must swallow the failure
    monkeypatch.undo()
    real = m.conn.execute
    calls = []

    def flaky(sql, *a, **k):
        if "__undo_" in str(sql) and str(sql).startswith("DROP"):
            calls.append(sql)
            raise RuntimeError("locked")
        return real(sql, *a, **k)

    monkeypatch.setattr(m.conn, "execute", flaky, raising=False)
    m._drop_leftover_snapshots()          # a failing drop is skipped too
    assert calls
