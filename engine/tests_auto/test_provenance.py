"""Every result records which engine produced it; R→Python fallback is visible."""

import pandas as pd

import provenance
import r_migration


def _py_run(df, dataset_id=None, **params):
    return {"test_id": "t", "title": "T", "blocks": [{"type": "text", "content": "py"}]}


def _r_fail(df, dataset_id=None, **params):
    raise RuntimeError("R action 'x' failed: not enough observations")


def _r_ok(df, dataset_id=None, **params):
    return {"test_id": "t", "title": "T", "blocks": [{"type": "text", "content": "r"}]}


def _finalize(res, entry=None, **params):
    return provenance.finalize(res, entry or {"kind": "dataset"}, test_id="t",
                               dataset_id="d", dataset_version=3, params=params)


def test_r_failure_falls_back_with_visible_warning(monkeypatch):
    monkeypatch.setattr(r_migration, "_AVAILABLE", True)
    res = _finalize(r_migration._wrap(_py_run, _r_fail)(pd.DataFrame()))
    prov = res["provenance"]
    assert prov["engine"] == "Python"
    assert "not enough observations" in prov["fallback_reason"]
    assert res["blocks"][0]["type"] == "warning"
    assert "R error" in res["blocks"][0]["content"]
    assert not any(k.startswith("_") for k in res)


def test_r_success_records_r(monkeypatch):
    monkeypatch.setattr(r_migration, "_AVAILABLE", True)
    monkeypatch.setattr(provenance, "r_version", lambda: "4.4.2")
    res = _finalize(r_migration._wrap(_py_run, _r_ok)(pd.DataFrame()), seed="7")
    prov = res["provenance"]
    assert prov["engine"] == "R" and prov["r_version"] == "4.4.2"
    assert prov["seed"] == 7 and prov["dataset_version"] == 3
    assert "fallback_reason" not in prov
    assert res["blocks"][0]["content"] == "r"


def test_r_unavailable_is_recorded_without_warning(monkeypatch):
    monkeypatch.setattr(r_migration, "_AVAILABLE", False)
    res = _finalize(r_migration._wrap(_py_run, _r_ok)(pd.DataFrame()))
    assert res["provenance"]["engine"] == "Python"
    assert res["provenance"]["fallback_reason"] == "R runtime not available"
    assert [b["type"] for b in res["blocks"]] == ["text"]


def test_analyze_attaches_provenance_and_logs_it(tmp_path):
    from analyzer import analyze
    from datasets import DatasetManager

    m = DatasetManager(data_dir=str(tmp_path))
    try:
        m._register_df(pd.DataFrame({"x": [1.0, 2.5, 3.1, 4.7, 5.2, 6.9]}), "p")
        res = analyze("explore_summary", "p", {"variables": ["x"]}, m)
        prov = res["provenance"]
        assert prov["test_id"] == "explore_summary" and prov["engine"] in ("R", "Python")
        assert prov["python_packages"]["scipy"]
        run = m.list_runs(limit=1)[0]
        assert run["provenance"]["test_id"] == "explore_summary"
        assert run["engine"] == prov["engine"]
    finally:
        m.conn.close()
