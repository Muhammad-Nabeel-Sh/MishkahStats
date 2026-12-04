"""Exported code for analyses outside the model builder (syntax_export.py).

The R script for an R-backed analysis, and the Python script for a Python one,
are run as a user would run them, on the dataset saved as data.csv; they must
give the app's numbers.
"""

import json
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

import r_bridge
import syntax_export
from analyzer import TEST_REGISTRY
from case_state import CaseState

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _data():
    rng = np.random.default_rng(4)
    return pd.DataFrame({"score": rng.normal(10, 2, 45).round(3), "arm": np.repeat(["a", "b", "c"], 15)})


def test_r_script_runs_the_apps_r_code(tmp_path):
    df = _data()
    params = {"dv": "score", "group": "arm"}
    out = syntax_export.export("r_brown_forsythe_anova", params, TEST_REGISTRY)
    assert out["language"] == "r" and out["filename"].endswith(".R")
    df.to_csv(tmp_path / "data.csv", index=False)
    dump = '\ncat("RESULT", jsonlite::toJSON(result$result, digits = NA, auto_unbox = TRUE, null = "null"), "\\n")\n'
    (tmp_path / "a.R").write_text(out["code"] + dump, encoding="utf-8")
    run = subprocess.run([r_bridge.find_rscript(), "--vanilla", "a.R"], cwd=tmp_path, capture_output=True, text=True,
                         timeout=300)
    assert run.returncode == 0, run.stderr[-3000:]
    got = json.loads(next(x for x in run.stdout.splitlines() if x.startswith("RESULT"))[len("RESULT"):])
    app = r_bridge.run_r("brown_forsythe_anova", {"data": {"dv": df.score.tolist(), "group": df.arm.tolist()},
                                                  "roles": {"dv": ["score"], "group": ["arm"]}})
    assert got["statistic"] == pytest.approx(app["statistic"], rel=1e-12)
    assert got["p_value"] == pytest.approx(app["p_value"], rel=1e-10)


def test_python_script_runs_the_apps_engine(tmp_path):
    df = _data()
    out = syntax_export.export("one_sample_ttest", {"dv": "score", "mu": 9.5}, TEST_REGISTRY)
    assert out["language"] == "python"
    df.to_csv(tmp_path / "data.csv", index=False)
    (tmp_path / "a.py").write_text(out["code"], encoding="utf-8")
    run = subprocess.run([sys.executable, "a.py"], cwd=tmp_path, capture_output=True, text=True, timeout=300,
                         encoding="utf-8", env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
    assert run.returncode == 0, run.stderr[-3000:]
    res = TEST_REGISTRY["one_sample_ttest"]["run"](df=df, dataset_id=None, dv="score", mu=9.5)
    t = next(r for b in res["blocks"] if b.get("title") == "One-Sample t-Test" for r in b["data"] if r[0] == "t")[1]
    assert f"'t', {float(t)!r}" in run.stdout or f"['t', {t!r}]" in run.stdout


def test_case_settings_are_named_in_the_code():
    out = syntax_export.export("r_brown_forsythe_anova", {"dv": "score", "group": "arm"}, TEST_REGISTRY,
                               state=CaseState(select="score > 9", split=["arm"]))
    assert "Select Cases (score > 9)" in out["code"] and "Split File by arm" in out["code"]


def test_prep_steps_are_not_exported():
    with pytest.raises(ValueError):
        syntax_export.export("prep_filter", {"expr": "x > 1"}, TEST_REGISTRY)
