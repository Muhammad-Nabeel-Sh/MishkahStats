"""Tests for user scripting: the SDK, the isolated runner, and run history."""

import json

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from main import create_app
from scripting import statsdesk


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    data_dir = tmp_path_factory.mktemp("script_data")
    app = create_app(data_dir=str(data_dir))
    with TestClient(app, base_url="http://127.0.0.1") as c:
        yield c


def _import(client, csv: str, name: str = "sample.csv") -> str:
    r = client.post("/api/datasets/import", files={"file": (name, csv, "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()["id"]


# ── SDK unit tests ──────────────────────────────────────────────────────────

def test_sdk_table_and_figure_blocks():
    statsdesk.reset()
    statsdesk.configure(dataset_name="d", data=pd.DataFrame({"a": [1, 2], "b": [1.5, 2.5]}))
    statsdesk.table(pd.DataFrame({"x": [1, 2], "p": [0.001, 0.5]}), title="T")
    blocks = statsdesk.blocks()
    assert blocks[-1]["type"] == "table"
    cols = {c["name"]: c for c in blocks[-1]["columns"]}
    assert cols["x"]["type"] == "int"
    assert cols["p"]["type"] == "float" and cols["p"]["format"] == ".4f"


def test_sdk_figure_plotly_dict():
    statsdesk.reset()
    statsdesk.configure(data=pd.DataFrame({"a": [1, 2]}))
    statsdesk.figure({"data": [], "layout": {"title": "x"}}, title="F")
    assert statsdesk.blocks()[-1]["type"] == "figure"


def test_sdk_analyze_reuses_registry():
    statsdesk.reset()
    df = pd.DataFrame({"g": ["a", "a", "b", "b"], "v": [1.0, 2.0, 5.0, 6.0]})
    statsdesk.configure(dataset_name="d", data=df)
    res = statsdesk.analyze("independent_ttest", data=df, dv="v", group="g")
    assert res["blocks"]
    assert any(b["type"] == "table" for b in statsdesk.blocks())


def test_sdk_sql():
    statsdesk.reset()
    df = pd.DataFrame({"g": ["a", "a", "b"], "v": [1.0, 2.0, 5.0]})
    statsdesk.configure(dataset_name="d", data=df)
    out = statsdesk.sql("SELECT g, AVG(v) AS m FROM data GROUP BY g ORDER BY g")
    assert list(out["g"]) == ["a", "b"]


def test_sdk_show_keeps_the_columns_aligned():
    """A text block is Markdown, which collapses runs of spaces, so show() fences its text."""
    df = pd.DataFrame({"mpg": [21.0, 22.8], "cyl": [6, 4]})
    for obj, printed in ((df, df.to_string()), (df["mpg"], df["mpg"].to_string()), ({"a": 1}, "{'a': 1}")):
        statsdesk.reset()
        statsdesk.show(obj)
        assert statsdesk.blocks() == [{"type": "text", "content": f"```\n{printed}\n```"}]


def test_html_report_prints_shown_data_as_preformatted_text():
    from cli import blocks_to_html

    out = blocks_to_html([{"type": "text", "content": "```\n   a  b\n0  1  <\n```"}])
    assert "<pre>   a  b\n0  1  &lt;</pre>" in out
    assert "```" not in out


# ── API: run ────────────────────────────────────────────────────────────────

def test_script_run_blocks_stdout_and_save(client):
    did = _import(client, "g,v\na,1\na,2\nb,5\nb,6\n", "sc_run.csv")
    source = (
        "show(data.head())\n"
        "table(data.describe().reset_index(), title='Summary')\n"
        "figure(px.histogram(data, x='v'), title='Hist')\n"
        "save_dataset('sc_derived', data.assign(w=data['v'] * 2))\n"
        "print('printed!')\n"
    )
    r = client.post(
        "/api/script/run",
        json={"language": "python", "source": source, "dataset_id": did},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ok"] is True, body.get("traceback")
    types = [b["type"] for b in body["blocks"]]
    assert "table" in types and "figure" in types
    assert "printed!" in body["stdout"]
    assert body["saved_datasets"], body
    saved_id = body["saved_datasets"][0]["dataset_id"]
    assert any(d["id"] == saved_id for d in client.get("/api/datasets").json())
    client.delete(f"/api/datasets/{did}")
    client.delete(f"/api/datasets/{saved_id}")


def test_script_run_error_is_contained(client):
    r = client.post(
        "/api/script/run",
        json={"language": "python", "source": "x = 1 / 0\n"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is False
    assert body["blocks"] and body["blocks"][0]["type"] == "error"
    assert body.get("traceback")


def test_script_run_timeout(client):
    r = client.post(
        "/api/script/run",
        json={"language": "python", "source": "import time\ntime.sleep(30)\n", "timeout": 2},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is False
    assert "timed out" in (body["error"] or "").lower()


def test_script_run_requires_source(client):
    assert client.post("/api/script/run", json={"source": "   "}).status_code == 400


def test_script_r_language_runs(client):
    import r_bridge

    if not r_bridge.r_available():
        pytest.skip("R runtime unavailable")
    r = client.post(
        "/api/script/run",
        json={"language": "r", "source": "sd_text('hi from R')"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True, body.get("error")
    assert any(b["type"] == "text" for b in body["blocks"])


# ── API: discovery + export ─────────────────────────────────────────────────

def test_script_examples_and_sdk(client):
    ex = client.get("/api/script/examples")
    assert ex.status_code == 200
    examples = ex.json()["examples"]
    ids = [e["id"] for e in examples]
    assert "hello" in ids and "inspect" in ids
    assert len(examples) >= 40
    for e in examples:
        assert e["source"].strip() and e["language"] in ("python", "r")
        assert e["category"]  # every example is grouped in the gallery

    sdk = client.get("/api/script/sdk").json()
    names = {s["name"] for s in sdk["symbols"]}
    assert {"table", "figure", "analyze", "sql", "save_dataset"} <= names
    assert sdk["languages"] == ["python", "r"]


def test_script_export(client):
    r = client.post("/api/script/export", json={"source": "text('hi')"})
    assert r.status_code == 200
    body = r.json()
    assert body["filename"].endswith(".py")
    assert "text('hi')" in body["code"]


def test_r_script_export_is_an_r_file(client):
    """R scripts were exported as .py files with a Python docstring header."""
    r = client.post("/api/script/export", json={"source": "sd_text('hi')", "language": "r"})
    body = r.json()
    assert body["filename"].endswith(".R")
    assert '"""' not in body["code"]
    assert all(line.startswith("#") or not line.strip() for line in body["code"].splitlines()[:-1])
    assert body["code"].rstrip().endswith("sd_text('hi')")


# ── run history: list / code / replay ───────────────────────────────────────

def test_run_history_script_record_and_replay(client):
    did = _import(client, "v\n1\n2\n3\n", "sc_hist.csv")
    run = client.post(
        "/api/script/run",
        json={
            "language": "python",
            "source": "table(data.describe().reset_index(), title='S')\n",
            "dataset_id": did,
            "title": "My script",
        },
    ).json()
    run_id = run["run_id"]

    listing = client.get("/api/runs", params={"kind": "script"}).json()["runs"]
    assert any(r["id"] == run_id for r in listing)
    rec = next(r for r in listing if r["id"] == run_id)
    assert rec["title"] == "My script"

    code = client.get(f"/api/runs/{run_id}/code").json()
    assert "data.describe" in code["code"]

    replay = client.post(f"/api/runs/{run_id}/replay")
    assert replay.status_code == 200
    assert replay.json()["ok"] is True

    assert client.delete(f"/api/runs/{run_id}").json()["deleted"] is True
    client.delete(f"/api/datasets/{did}")


def test_run_history_records_analyses(client):
    did = _import(client, "g,v\na,1\na,2\nb,5\nb,6\n", "sc_an.csv")
    client.post(
        "/api/analyze",
        json={"test_id": "independent_ttest", "dataset_id": did, "params": {"dv": "v", "group": "g"}},
    )
    runs = client.get("/api/runs", params={"kind": "analysis"}).json()["runs"]
    rec = next((r for r in runs if r["ref"] == "independent_ttest"), None)
    assert rec is not None
    code = client.get(f"/api/runs/{rec['id']}/code").json()
    assert 'analyze("independent_ttest"' in code["code"]
    client.delete(f"/api/datasets/{did}")


def test_run_history_clear(client):
    assert client.post("/api/runs/clear").status_code == 200


# ── batch automation ────────────────────────────────────────────────────────

def test_script_batch(client):
    did = _import(client, "g,v\na,1\na,2\nb,5\nb,6\n", "batch.csv")
    payload = client.post(
        "/api/script/batch",
        json={
            "recipes": [
                {"kind": "analysis", "test_id": "independent_ttest", "dataset_id": did,
                 "params": {"dv": "v", "group": "g"}},
                {"kind": "script", "language": "python", "dataset_id": did,
                 "source": "table(data.describe().reset_index(), title='S')"},
            ]
        },
    ).json()
    assert payload["summary"]["ok"] == 2, payload
    assert payload["summary"]["failed"] == 0
    assert all(r["ok"] for r in payload["results"])
    client.delete(f"/api/datasets/{did}")


def test_script_batch_requires_recipes(client):
    assert client.post("/api/script/batch", json={"recipes": []}).status_code == 400


def test_run_recipe_and_batch(client):
    did = _import(client, "v\n1\n2\n3\n4\n", "rb.csv")
    run = client.post(
        "/api/script/run",
        json={"language": "python", "source": "table(data.describe().reset_index())",
              "dataset_id": did, "title": "B1"},
    ).json()
    rid = run["run_id"]

    recipe = client.get(f"/api/runs/{rid}/recipe").json()
    assert recipe["kind"] == "script"
    assert "describe" in recipe["source"]

    batch = client.post("/api/runs/batch", json={"run_ids": [rid]}).json()
    assert batch["summary"]["ok"] == 1, batch
    assert batch["results"][0]["recipe"]["title"] == "B1"
    client.delete(f"/api/datasets/{did}")


def test_run_code_never_turns_a_parameter_key_into_code():
    """A parameter key from a shared project is data: the exported call must keep it in a string."""
    import ast

    from routers.scripts import _run_code

    evil = "alpha=0.05)\nimport os; os.system('x')\nanalyze('t', data=data, beta"
    rec = {"kind": "analysis", "ref": "explore_summary",
           "params": {"columns": ["x"], evil: 1, "class": 2, "ok_key": 0.5}}
    code = _run_code(rec)["code"]
    tree = ast.parse(code)
    calls = [n for n in tree.body if isinstance(n, ast.Expr)]
    assert len(tree.body) == 1 and len(calls) == 1, code
    call = calls[0].value
    assert isinstance(call, ast.Call) and call.func.id == "analyze"
    kw = {k.arg: ast.literal_eval(k.value) for k in call.keywords if k.arg and k.arg != "data"}
    extra = [k.value for k in call.keywords if k.arg is None]
    assert kw["columns"] == ["x"] and kw["ok_key"] == 0.5
    assert len(extra) == 1 and ast.literal_eval(extra[0]) == {evil: 1, "class": 2}


def test_tests_never_use_the_real_data_folder():
    import os
    import tempfile
    from pathlib import Path

    from datasets import DatasetManager, default_data_dir

    d = DatasetManager().data_dir.resolve()
    assert d != default_data_dir().resolve()
    assert str(d).startswith(str(Path(tempfile.gettempdir()).resolve()))
    assert os.environ["MISHKAH_DATA_DIR"]
