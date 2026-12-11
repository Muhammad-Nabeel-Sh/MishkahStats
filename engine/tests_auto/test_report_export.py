"""Word and PowerPoint reports from the report builder (r_scripts/reporting.R).

The Word file must carry exactly the text the app's preview shows: the app
writes its payloads and their text sequence to fixtures/report_parity.json
(frontend/src/lib/report/render.test.ts) and these tests hold R to it.
"""

import base64
import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pytest

import r_bridge

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")

FIXTURE = Path(__file__).parent / "fixtures" / "report_parity.json"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _cases():
    """The app's report payloads and their text, written by frontend/src/lib/report/render.test.ts."""
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _unpack(r):
    raw = base64.b64decode(r["base64"])
    return zipfile.ZipFile(io.BytesIO(raw))


def _docx_sequence(z):
    """Every paragraph of the body (table cells included), in order, as the app's textSequence states it."""
    root = ET.fromstring(z.read("word/document.xml"))
    out = []
    for p in root.iter(f"{W}p"):
        text = re.sub(r"\s+", " ", "".join(t.text or "" for t in p.iter(f"{W}t"))).strip()
        if text:
            out.append(text)
    return out


@pytest.mark.parametrize("case", _cases(), ids=lambda c: c["template"])
def test_word_report_has_exactly_the_previews_text(case):
    r = r_bridge.run_r("export_report", {"format": "docx", "filename": "r.docx", **case["payload"]})
    z = _unpack(r)
    assert _docx_sequence(z) == case["sequence"]
    assert any(n.startswith("word/media/") and n.endswith(".png") for n in z.namelist())


def test_word_report_page_setup_landscape_table_and_page_numbers():
    payload = _cases()[0]["payload"]
    z = _unpack(r_bridge.run_r("export_report", {"format": "docx", "filename": "r.docx", **payload}))
    body = z.read("word/document.xml").decode("utf-8")
    sizes = re.findall(r'<w:pgSz[^>]*/>', body)
    # Before the wide table, the wide table itself, and the rest of the report.
    assert len(sizes) == 3
    assert 'w:orient="landscape"' in sizes[1] and 'w:orient="landscape"' not in sizes[2]
    w, h = (int(re.search(rf'w:{k}="(\d+)"', sizes[1]).group(1)) for k in ("w", "h"))
    assert w > h  # the wide table's page really is turned
    assert 'w:w="11906"' in sizes[2] and 'w:h="16838"' in sizes[2]  # A4 portrait, in twips
    footers = [n for n in z.namelist() if n.startswith("word/footer")]
    assert any("PAGE" in z.read(n).decode("utf-8") for n in footers)
    assert "Times New Roman" in body


def test_powerpoint_report_has_a_slide_per_table_and_figure():
    payload = _cases()[0]["payload"]
    r = r_bridge.run_r("export_report", {"format": "pptx", "filename": "r.pptx", **payload})
    z = _unpack(r)
    assert any(n.startswith("ppt/media/") for n in z.namelist())
    slides = sum(n.startswith("ppt/slides/slide") and n.endswith(".xml") for n in z.namelist())
    # Title, the Results text, two tables, the figure and the references text.
    assert slides == 6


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
