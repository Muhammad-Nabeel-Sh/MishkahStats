"""Word and PowerPoint reports with figures and table footnotes (r_scripts/reporting.R).

The Phase 3 exit: a Table 1, a regression table and a Kaplan-Meier figure in one
journal-style Word document.
"""

import base64
import io
import zipfile

import pytest

import r_bridge

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")

# A 2 x 2 PNG (a stand-in for the app's 300-dpi figure).
PNG = base64.b64encode(bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000002000000020802000000fdd49a73"
    "0000001649444154789c63f8cfc0f01f0c18c0c0c0c0f01f0c1800004c0bf9c5d1aa1e8b0000000049454e44ae426082")).decode()


def _sections():
    return [
        {"title": "Table 1. Baseline characteristics", "text": "",
         "footnote": "Values are n (%) or mean (SD).",
         "table": {"columns": ["Characteristic", "Drug", "Placebo"],
                   "rows": [["Age, years", "61.2 (9.8)", "60.7 (10.1)"], ["Female", "42 (51%)", "39 (48%)"]]}},
        {"title": "Table 2. Cox regression", "text": "", "footnote": "Efron ties.",
         "table": {"columns": ["Term", "HR", "95% CI"], "rows": [["Drug", "0.71", "[0.52, 0.97]"]]}},
        {"title": "Figure 1. Kaplan–Meier curves", "text": "", "image": PNG, "width": 5.5, "height": 3.5},
    ]


def _unpack(r):
    raw = base64.b64decode(r["base64"])
    return zipfile.ZipFile(io.BytesIO(raw))


def test_word_report_has_tables_footnotes_and_the_figure():
    r = r_bridge.run_r("export_report", {"format": "docx", "title": "Trial report", "sections": _sections(),
                                         "filename": "r.docx"})
    z = _unpack(r)
    body = z.read("word/document.xml").decode("utf-8")
    assert "Baseline characteristics" in body and "Note. Values are n (%) or mean (SD)." in body
    assert "Note. Efron ties." in body and "Kaplan–Meier" in body
    assert any(n.startswith("word/media/") and n.endswith(".png") for n in z.namelist())


def test_powerpoint_report_has_the_figure_slide():
    r = r_bridge.run_r("export_report", {"format": "pptx", "title": "Trial report", "sections": _sections(),
                                         "filename": "r.pptx"})
    z = _unpack(r)
    assert any(n.startswith("ppt/media/") for n in z.namelist())
    assert sum(n.startswith("ppt/slides/slide") and n.endswith(".xml") for n in z.namelist()) == 4


def test_table_one_from_a_sav_file_uses_its_labels(tmp_path):
    import numpy as np
    import pandas as pd
    import pyreadstat

    from analyzer import analyze
    from datasets import DatasetManager

    rng = np.random.default_rng(7)
    df = pd.DataFrame({"arm": rng.choice([1.0, 2.0], 120), "sex": rng.choice([1.0, 2.0], 120),
                       "age": rng.normal(60, 9, 120).round(0)})
    path = tmp_path / "t.sav"
    pyreadstat.write_sav(df, str(path), column_labels={"age": "Age (years)"},
                         variable_value_labels={"arm": {1: "Placebo", 2: "Drug"}, "sex": {1: "Male", 2: "Female"}})
    m = DatasetManager(data_dir=str(tmp_path / "data"))
    ds = m.import_file(path.read_bytes(), "t.sav")["id"]
    res = analyze("r_summary_table", ds, {"variables": ["sex", "age"], "strata": "arm", "add_p": True}, m)
    block = res["blocks"][0]
    names = [c["name"] for c in block["columns"]]
    assert names[1].startswith("Placebo N = ") and names[2].startswith("Drug N = ")  # code order, not alphabetical
    labels = [row[0] for row in block["data"]]
    assert "Age (years)" in labels and "Male" in labels and "Female" in labels
    p = next(row[-1] for row in block["data"] if row[0] == "Age (years)")
    assert isinstance(p, float) and 0 < p < 1  # numeric, formatted by the app's number style


def test_regression_table_uses_code_order_and_variable_labels(tmp_path):
    import numpy as np
    import pandas as pd
    import pyreadstat

    from analyzer import analyze
    from datasets import DatasetManager

    rng = np.random.default_rng(8)
    n = 200
    df = pd.DataFrame({"arm": rng.choice([1.0, 2.0], n), "age": rng.normal(60, 9, n).round(0),
                       "months": rng.exponential(20, n).round(1) + 0.5, "died": rng.choice([0.0, 1.0], n)})
    path = tmp_path / "t.sav"
    pyreadstat.write_sav(df, str(path), column_labels={"arm": "Treatment arm", "age": "Age (years)"},
                         variable_value_labels={"arm": {1: "Placebo", 2: "Drug"}, "died": {0: "Censored", 1: "Died"}})
    m = DatasetManager(data_dir=str(tmp_path / "data"))
    ds = m.import_file(path.read_bytes(), "t.sav")["id"]
    res = analyze("r_regression_table", ds, {"model_type": "cox", "predictors": ["arm", "age"], "time": "months",
                                             "status": "died"}, m)
    rows = [r[0] for r in res["blocks"][0]["data"]]
    assert rows[:3] == ["Treatment arm", "Placebo", "Drug"]  # Placebo, the first code, is the reference
    assert "Age (years)" in rows
