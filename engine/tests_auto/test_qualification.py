"""IQ/OQ report (qualification.py) and SAS transport export."""

import tempfile
from pathlib import Path

import pandas as pd
import pyreadstat

import data_io
import qualification


def test_iq_compares_the_installation_with_the_locks():
    i = qualification.iq()
    names = [c["check"] for c in i["checks"]]
    assert "R packages match r-lock.json" in names and "Python packages match requirements.lock" in names
    assert len(i["code_hash"]) == 64 and i["code_files"] > 50


def test_full_report_passes_here():
    r = qualification.report()
    assert r["oq"]["values"] > 90 and not r["oq"]["failed"]
    assert "# Installation and Operational Qualification" in r["markdown"] and "11.200" in r["markdown"]


def test_xpt_export_round_trips_with_sas_names():
    df = pd.DataFrame({"subject id": [1.0, 2.0], "systolic_bp": [120.0, 135.0], "arm": ["A", "B"]})
    raw, notes = data_io.write(df, {"systolic_bp": {"label": "Systolic blood pressure (mmHg)"}}, "xpt")
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "x.xpt"
        p.write_bytes(raw)
        back, meta = pyreadstat.read_xport(str(p))
    assert list(back.columns) == ["subject_", "systolic", "arm"] and "8 characters" in notes[0]
    assert meta.column_names_to_labels["systolic"] == "Systolic blood pressure (mmHg)"
