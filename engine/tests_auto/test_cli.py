"""Tests for the headless CLI (scripts / recipes / batches without the server)."""

import json
from types import SimpleNamespace

import pytest

from cli import render_html, run_headless


def _args(tmp_path, **overrides):
    base = dict(
        data_dir=str(tmp_path / "data"),
        legacy_dir=None,
        run_script=None,
        run_recipe=None,
        run_batch=None,
        dataset=None,
        language="python",
        out=None,
        timeout=None,
        stop_on_error=False,
        no_record=True,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def test_cli_run_script_to_html(tmp_path):
    script = tmp_path / "s.py"
    script.write_text("table(data.head(), title='T')\n", encoding="utf-8")
    out = tmp_path / "report.html"
    code = run_headless(
        _args(tmp_path, run_script=str(script), dataset="iris", out=str(out))
    )
    assert code == 0
    html = out.read_text(encoding="utf-8")
    assert "<table" in html and "Sepal.Length" in html


def test_cli_run_batch_to_json(tmp_path):
    batch = tmp_path / "b.json"
    batch.write_text(
        json.dumps({
            "recipes": [
                {"kind": "analysis", "test_id": "one_way_anova", "dataset_id": "iris",
                 "params": {"dv": "Sepal.Length", "group": "Species"}},
                {"kind": "script", "language": "python", "dataset_id": "iris",
                 "source": "table(data.head(), title='H')"},
            ]
        }),
        encoding="utf-8",
    )
    out = tmp_path / "batch.json"
    code = run_headless(_args(tmp_path, run_batch=str(batch), out=str(out)))
    assert code == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["summary"] == {"total": 2, "ran": 2, "ok": 2, "failed": 0, "skipped": 0}


def test_cli_stop_on_error_exit_code(tmp_path):
    batch = tmp_path / "b.json"
    batch.write_text(
        json.dumps([
            {"kind": "script", "language": "python", "source": "1 / 0"},
            {"kind": "script", "language": "python", "source": "table(data.head())"},
        ]),
        encoding="utf-8",
    )
    out = tmp_path / "out.json"
    code = run_headless(
        _args(tmp_path, run_batch=str(batch), out=str(out), stop_on_error=True,
              dataset="iris")
    )
    assert code == 1
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["summary"]["ran"] == 1  # halted after the first failure


def test_render_html_summary():
    payload = {
        "results": [
            {"ok": True, "blocks": [{"type": "text", "content": "hi"}], "title": "A",
             "recipe": {"title": "A"}},
        ],
        "summary": {"total": 1, "ran": 1, "ok": 1, "failed": 0, "skipped": 0},
    }
    html = render_html(payload)
    assert "1 ok" in html and "hi" in html
