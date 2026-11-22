"""Other programs' data formats (data_io.py), through the dataset manager.

Files are written by the formats' own writers (pyreadstat, R's haven and
saveRDS, openpyxl, a hand-built OpenDocument file) and read back; exports are
read back by pyreadstat and pandas. Labels, value labels and measurement
levels must survive.
"""

import io
import subprocess
import zipfile

import numpy as np
import pandas as pd
import pyreadstat
import pytest

import data_io
import r_bridge
from datasets import DatasetManager


@pytest.fixture()
def manager(tmp_path):
    return DatasetManager(data_dir=str(tmp_path / "data"))


def _frame():
    return pd.DataFrame({"id": [1.0, 2.0, 3.0, 4.0], "sex": [1.0, 2.0, 2.0, 1.0], "score": [10.5, 12.25, np.nan, 9.0],
                         "site": ["north", "south", "north", "east"]})


def test_stata_file_with_labels(tmp_path, manager):
    path = tmp_path / "s.dta"
    pyreadstat.write_dta(_frame(), str(path), column_labels={"score": "Test score"},
                         variable_value_labels={"sex": {1: "male", 2: "female"}})
    meta = manager.import_file(path.read_bytes(), "s.dta")
    df = manager.get_df(meta["id"])
    assert df.score.tolist()[:2] == [10.5, 12.25] and np.isnan(df.score[2])
    v = {x["name"]: x for x in meta["variables"]}
    assert v["score"]["label"] == "Test score"
    assert v["sex"]["value_labels"] == {"1": "male", "2": "female"}


def test_sas_transport_file(tmp_path, manager):
    path = tmp_path / "s.xpt"
    pyreadstat.write_xport(_frame().drop(columns="site"), str(path), column_labels={"score": "Score"})
    meta = manager.import_file(path.read_bytes(), "s.xpt")
    assert manager.get_df(meta["id"]).shape == (4, 3)
    assert {x["name"]: x for x in meta["variables"]}["score"]["label"] == "Score"


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")
def test_r_data_file_keeps_factor_levels_as_value_labels(tmp_path, manager):
    path = tmp_path / "d.rds"
    code = ("saveRDS(data.frame(y = c(1.5, 2, 3), arm = factor(c('drug', 'placebo', 'drug'))), "
            f"'{str(path).replace(chr(92), '/')}')")
    subprocess.run([r_bridge.find_rscript(), "--vanilla", "-e", code], check=True, capture_output=True, timeout=120)
    meta = manager.import_file(path.read_bytes(), "d.rds")
    df = manager.get_df(meta["id"])
    assert df.y.tolist() == [1.5, 2.0, 3.0]
    labels = {x["name"]: x for x in meta["variables"]}["arm"]["value_labels"]
    assert sorted(labels.values()) == ["drug", "placebo"]


def test_parquet_round_trip_keeps_labels(tmp_path, manager):
    raw, _ = data_io.write(_frame(), {"score": {"label": "Test score", "measure": "scale"}}, "parquet")
    meta = manager.import_file(raw, "p.parquet")
    assert manager.get_df(meta["id"]).shape == (4, 4)
    assert {x["name"]: x for x in meta["variables"]}["score"]["label"] == "Test score"


def _ods_bytes():
    ns = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
          'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
          'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"')
    def cell(v):
        if isinstance(v, str):
            return f'<table:table-cell office:value-type="string"><text:p>{v}</text:p></table:table-cell>'
        return f'<table:table-cell office:value-type="float" office:value="{v}"><text:p>{v}</text:p></table:table-cell>'
    rows = [["x", "y", "g"], [1, 2.5, "a"], [2, 3.5, "b"]]
    body = "".join("<table:table-row>" + "".join(cell(v) for v in r)
                   + '<table:table-cell table:number-columns-repeated="1000"/></table:table-row>' for r in rows)
    body += '<table:table-row table:number-rows-repeated="5000"><table:table-cell/></table:table-row>'
    content = (f'<?xml version="1.0" encoding="UTF-8"?><office:document-content {ns}><office:body><office:spreadsheet>'
               f'<table:table table:name="Other"><table:table-row><table:table-cell/></table:table-row></table:table>'
               f'<table:table table:name="Data">{body}</table:table></office:spreadsheet></office:body>'
               '</office:document-content>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("mimetype", "application/vnd.oasis.opendocument.spreadsheet")
        zf.writestr("content.xml", content)
    return buf.getvalue()


def test_opendocument_sheet(manager):
    raw = _ods_bytes()
    assert data_io.sheets(raw, "f.ods") == ["Other", "Data"]
    meta = manager.import_file(raw, "f.ods", {"sheet": "Data"})
    df = manager.get_df(meta["id"])
    assert list(df.columns) == ["x", "y", "g"] and df.y.tolist() == [2.5, 3.5] and len(df) == 2


def test_excel_sheet_and_cell_range(tmp_path, manager):
    import openpyxl

    wb = openpyxl.Workbook()
    wb.active.title = "Notes"
    ws = wb.create_sheet("Results")
    ws["A1"] = "a title the range skips"
    for r, row in enumerate([["dose", "response"], [1, 0.2], [2, 0.5], [4, 0.9]], start=3):
        for c, v in enumerate(row, start=3):
            ws.cell(row=r, column=c, value=v)
    path = tmp_path / "w.xlsx"
    wb.save(path)
    assert data_io.sheets(path.read_bytes(), "w.xlsx") == ["Notes", "Results"]
    meta = manager.import_file(path.read_bytes(), "w.xlsx", {"sheet": "Results", "range": "C3:D6"})
    df = manager.get_df(meta["id"])
    assert list(df.columns) == ["dose", "response"] and df.response.tolist() == [0.2, 0.5, 0.9]


def test_csv_with_a_european_locale(manager):
    raw = "nom;taille;poids\nAndré;1,75;70,5\nBéa;1,62;-99\n".encode("latin-1")
    meta = manager.import_file(raw, "f.csv", {"delimiter": "semicolon", "decimal": ",", "encoding": "latin-1",
                                              "missing": "-99"})
    df = manager.get_df(meta["id"])
    assert df.nom.tolist() == ["André", "Béa"] and df.taille.tolist() == [1.75, 1.62]
    assert df.poids[0] == 70.5 and pd.isna(df.poids[1])


@pytest.mark.parametrize("fmt", ["sav", "dta"])
def test_export_keeps_labels_and_fixes_names(fmt, manager):
    df = _frame().rename(columns={"score": "test score"})
    did = manager.register_dataframe(df, "e", {"test score": {"label": "Test score", "measure": "scale"},
                                               "sex": {"value_labels": {"1": "male", "2": "female"}, "measure": "nominal"}})
    raw, notes = manager.export_dataset(did, fmt)
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"x.{fmt}"
        path.write_bytes(raw)
        back, meta = (pyreadstat.read_sav if fmt == "sav" else pyreadstat.read_dta)(str(path))
    assert "test_score" in back.columns and "test score → test_score" in notes[0]
    assert meta.column_names_to_labels["test_score"] == "Test score"
    assert meta.variable_value_labels["sex"] == {1: "male", 2: "female"}
    if fmt == "sav":
        assert meta.variable_measure["sex"] == "nominal"
    assert back.site.tolist() == ["north", "south", "north", "east"]


def test_excel_export_has_a_variables_sheet(manager):
    did = manager.register_dataframe(_frame(), "x", {"score": {"label": "Test score"}})
    raw, _ = manager.export_dataset(did, "xlsx")
    sheets = pd.read_excel(io.BytesIO(raw), sheet_name=None)
    assert list(sheets) == ["Data", "Variables"] and len(sheets["Data"]) == 4
    assert sheets["Variables"].set_index("Variable").loc["score", "Label"] == "Test score"


def test_unknown_formats_are_refused(manager):
    with pytest.raises(ValueError):
        manager.import_file(b"x", "f.xyz")


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")
def test_sas_dataset_file(tmp_path, manager):
    path = tmp_path / "t.sas7bdat"
    code = ("d <- data.frame(x = c(1.5, 2, 3), g = c('a', 'b', 'c')); attr(d$x, 'label') <- 'Exposure'; "
            f"suppressWarnings(haven::write_sas(d, '{str(path).replace(chr(92), '/')}'))")
    subprocess.run([r_bridge.find_rscript(), "--vanilla", "-e", code], check=True, capture_output=True, timeout=120)
    meta = manager.import_file(path.read_bytes(), "t.sas7bdat")
    assert manager.get_df(meta["id"]).g.tolist() == ["a", "b", "c"]
    assert {x["name"]: x for x in meta["variables"]}["x"]["label"] == "Exposure"
