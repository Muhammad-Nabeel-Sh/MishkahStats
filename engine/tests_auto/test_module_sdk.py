"""Analysis modules (module_sdk.py): manifests, loading, install and uninstall."""

import io
import json
import zipfile

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

import module_sdk
from analyzer import TEST_REGISTRY, analyze
from main import create_app


def test_bundled_example_module_runs_and_is_correct():
    assert "mod_weighted_kappa" in TEST_REGISTRY
    df = pd.DataFrame({"a": [1, 2, 3, 1, 2, 3, 3, 2], "b": [1, 2, 3, 2, 2, 3, 1, 2]})
    res = TEST_REGISTRY["mod_weighted_kappa"]["run"](df=df, dataset_id="d", rater1="a", rater2="b", weights="linear")
    kappa = res["blocks"][0]["data"][0][1]
    # Linear weighted kappa by hand.
    obs = pd.crosstab(df.a, df.b).to_numpy() / len(df)
    exp = np.outer(obs.sum(1), obs.sum(0))
    i, j = np.indices(obs.shape)
    w = np.abs(i - j) / 2
    assert kappa == pytest.approx(1 - (w * obs).sum() / (w * exp).sum())
    assert res["module"]["id"] == "weighted_kappa" and res["citations"]


@pytest.mark.parametrize("bad, problem", [
    ({"id": "Bad-ID", "name": "x", "version": "1", "entry": "a.py:run", "roles": []}, "lower-case"),
    ({"id": "ok", "name": "x", "version": "1", "entry": "../a.py:run", "roles": []}, "file.py:function"),
    ({"id": "ok", "name": "x", "version": "1", "entry": "a.py:run", "roles": [{"name": "v", "kind": "nope"}]}, "kind"),
    ({"id": "ok", "name": "x", "version": "1", "entry": "a.py:run", "roles": []}, None),
])
def test_manifest_validation(bad, problem):
    errs = module_sdk.validate(bad)
    assert (problem is None and not errs) or any(problem in e for e in errs)


def _zip(module_id="mean_plus", code="from results import result, table\n\ndef run(df, dataset_id, v=None, **_):\n"
         "    return result('mod_mean_plus', 'Mean', [table('Mean', [{'name': 'Value', 'type': 'float'}], "
         "[[float(df[v].mean())]])], dataset_id=dataset_id, steps=[])\n", folder=True):
    buf = io.BytesIO()
    prefix = f"{module_id}/" if folder else ""
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(prefix + "module.json", json.dumps({
            "id": module_id, "name": "Mean (test)", "version": "0.1", "entry": "analysis.py:run",
            "roles": [{"name": "v", "label": "Variable", "kind": "variable", "required": True}]}))
        zf.writestr(prefix + "analysis.py", code)
    return buf.getvalue()


def test_install_run_and_uninstall_through_the_api(tmp_path):
    with TestClient(create_app(data_dir=str(tmp_path)), base_url="http://127.0.0.1") as c:
        r = c.post("/api/modules/install", files={"file": ("m.zip", _zip())})
        assert r.status_code == 200, r.text
        assert any(m["test_id"] == "mod_mean_plus" for m in c.get("/api/modules").json()["modules"])
        m = c.app.state.datasets
        ds = m.register_dataframe(pd.DataFrame({"x": [1.0, 2.0, 6.0]}), "d", {})
        res = analyze("mod_mean_plus", ds, {"v": "x"}, m)
        assert res["blocks"][0]["data"][0][0] == 3.0
        assert c.delete("/api/modules/mean_plus").status_code == 200
        assert "mod_mean_plus" not in TEST_REGISTRY


def test_a_broken_or_unsafe_zip_is_refused(tmp_path):
    with TestClient(create_app(data_dir=str(tmp_path)), base_url="http://127.0.0.1") as c:
        r = c.post("/api/modules/install", files={"file": ("m.zip", _zip(code="def run(:\n"))})
        assert r.status_code == 400 and "could not load" in r.json()["detail"]
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("module.json", json.dumps({"id": "evil", "name": "e", "version": "1",
                                                   "entry": "a.py:run", "roles": []}))
            zf.writestr("../escape.py", "x = 1")
        r = c.post("/api/modules/install", files={"file": ("m.zip", buf.getvalue())})
        assert r.status_code == 400 and "unsafe path" in r.json()["detail"]


def test_a_refused_reinstall_keeps_the_installed_copy(tmp_path):
    """A zip refused for an unsafe path, or one whose code does not load,
    must leave no partial files and keep the module that was installed."""
    user_dir = tmp_path / "modules"
    user_dir.mkdir()
    registry = {}
    module_sdk.install_zip(_zip(), user_dir, registry)
    good = (user_dir / "mean_plus" / "analysis.py").read_text()

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("module.json", json.dumps({"id": "mean_plus", "name": "e", "version": "2",
                                               "entry": "analysis.py:run", "roles": []}))
        zf.writestr("analysis.py", "x = 1")
        zf.writestr("../escape.py", "x = 1")
    with pytest.raises(ValueError, match="unsafe path"):
        module_sdk.install_zip(buf.getvalue(), user_dir, registry)
    assert (user_dir / "mean_plus" / "analysis.py").read_text() == good
    assert not (tmp_path / "escape.py").exists()

    with pytest.raises(ValueError):
        module_sdk.install_zip(_zip(code="def run(:\n"), user_dir, registry)
    assert (user_dir / "mean_plus" / "analysis.py").read_text() == good
    assert "mod_mean_plus" in module_sdk.LOADED
    assert sorted(p.name for p in user_dir.iterdir()) == ["mean_plus"]
    module_sdk.uninstall("mean_plus", user_dir, registry)


def test_a_refused_first_install_leaves_nothing(tmp_path):
    user_dir = tmp_path / "modules"
    user_dir.mkdir()
    with pytest.raises(ValueError):
        module_sdk.install_zip(_zip(code="def run(:\n"), user_dir, {})
    assert list(user_dir.iterdir()) == []
