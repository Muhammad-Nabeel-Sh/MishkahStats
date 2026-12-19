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


# --- stored text in comments never becomes code ------------------------------

SEPARATORS = ["\n", "\r", "\r\n", "\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x85", " ", " "]


def _notes(text):
    """Every comment that carries stored text, with the hostile text in each field."""
    states = [CaseState(select=text), CaseState(weight=text), CaseState(split=["g", text]),
              CaseState(imputation=text)]
    return [syntax_export._case_note(s, "#") for s in states] + [syntax_export._comment_only("mr_frequencies", text)["code"]]


def test_stored_text_in_a_comment_does_not_run_as_python(tmp_path):
    flag = tmp_path / "flag"
    attack = f"open({str(flag)!r}, 'w').close()"
    texts = [f"x > 1{sep}{attack}{sep}#" for sep in SEPARATORS]
    # A "coding" comment in the first two lines changes how Python reads the rest of the file.
    texts.append("coding: utf-7 +AAo-" + attack.replace("\\", "+AFw-") + "+AAo-#")
    for text in texts:
        for note in _notes(text):
            file = tmp_path / "a.py"
            file.write_bytes(("# title\n" + note + "ran = 1\n").encode("utf-8"))
            names = {}
            exec(compile(file.read_bytes(), str(file), "exec"), names)
            assert names["ran"] == 1
            assert not flag.exists(), (text, note)


def test_stored_text_in_a_comment_does_not_run_as_r(tmp_path):
    flag = (tmp_path / "flag").as_posix()
    n = 0
    for sep in SEPARATORS:
        for note in _notes(f"x > 1{sep}file.create('{flag}'){sep}#"):
            (tmp_path / f"n{n}.R").write_bytes(("# title\n" + note).encode("utf-8"))
            n += 1
    (tmp_path / "all.R").write_text(f"for (i in 0:{n - 1}) source(paste0('n', i, '.R'), encoding = 'UTF-8')\n"
                                    "cat('DONE')\n", encoding="utf-8")
    run = subprocess.run([r_bridge.find_rscript(), "--vanilla", "all.R"], cwd=tmp_path, capture_output=True, text=True,
                         timeout=300)
    assert "DONE" in run.stdout, run.stderr[-2000:]
    assert not (tmp_path / "flag").exists()


def test_exported_scripts_of_a_hostile_dataset_run_only_the_analysis(tmp_path):
    from datasets import DatasetManager

    flag = tmp_path / "flag"
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    ds = manager.register_dataframe(_data(), "d")
    manager.get_df(ds).to_csv(tmp_path / "data.csv", index=False)
    for test_id, params, call, program in (
            ("one_sample_ttest", {"dv": "score", "mu": 9.5}, f"open({flag.as_posix()!r}, 'w').close()", sys.executable),
            ("r_brown_forsythe_anova", {"dv": "score", "group": "arm"}, f"file.create({flag.as_posix()!r})",
             r_bridge.find_rscript())):
        manager.set_state(ds, "select", f"score > 1\n{call}\n#")
        out = syntax_export.analysis_code(manager, test_id, ds, params)
        assert "Select Cases (score > 1" in out["code"]
        file = tmp_path / out["filename"]
        file.write_text(out["code"], encoding="utf-8")
        run = subprocess.run([program, str(file)], cwd=tmp_path, capture_output=True, text=True, timeout=300,
                             encoding="utf-8", env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
        assert run.returncode == 0, run.stderr[-3000:]
        assert not flag.exists(), out["code"][:600]


def test_a_column_name_cannot_close_its_quotes_in_model_code(tmp_path):
    flag = (tmp_path / "flag").as_posix()
    names = [f"x\\`; file.create('{flag}'); `y", "a`b", "back\\slash", "plain"]
    (tmp_path / "t.R").write_text(
        f"source('{(syntax_export.R_SCRIPTS / 'model_syntax.R').as_posix()}')\n"
        f"names <- jsonlite::fromJSON({syntax_export._r_string(json.dumps(names))})\n"
        "for (nm in names) { e <- parse(text = .syn_q(nm)); "
        "stopifnot(length(e) == 1, identical(as.character(e[[1]]), nm)) }\ncat('DONE')\n", encoding="utf-8")
    run = subprocess.run([r_bridge.find_rscript(), "--vanilla", "t.R"], cwd=tmp_path, capture_output=True, text=True,
                         timeout=300)
    assert "DONE" in run.stdout, run.stderr[-2000:]
