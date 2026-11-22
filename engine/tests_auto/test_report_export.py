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
