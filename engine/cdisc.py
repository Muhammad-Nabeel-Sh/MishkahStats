"""CDISC awareness: recognise SDTM and ADaM datasets and check them for the rules
a submission reviewer (or Pinnacle 21) would flag first.

This is not a conformance validator. It knows the identifiers and required
variables of the common SDTM domains (SDTMIG 3.4) and ADaM structures (ADaMIG
1.3), and the SAS transport (XPT v5) limits the FDA requires: names of at most 8
characters in upper case, labels of at most 40 characters and character values of
at most 200 bytes, and ISO 8601 dates in --DTC variables.
"""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from results import info, result, success, table, warning

SDTM_REQUIRED = {
    "DM": ["STUDYID", "DOMAIN", "USUBJID", "SUBJID", "SITEID", "SEX", "ARMCD", "ARM", "COUNTRY"],
    "AE": ["STUDYID", "DOMAIN", "USUBJID", "AESEQ", "AETERM", "AEDECOD"],
    "CM": ["STUDYID", "DOMAIN", "USUBJID", "CMSEQ", "CMTRT"],
    "EX": ["STUDYID", "DOMAIN", "USUBJID", "EXSEQ", "EXTRT"],
    "LB": ["STUDYID", "DOMAIN", "USUBJID", "LBSEQ", "LBTESTCD", "LBTEST"],
    "VS": ["STUDYID", "DOMAIN", "USUBJID", "VSSEQ", "VSTESTCD", "VSTEST"],
    "MH": ["STUDYID", "DOMAIN", "USUBJID", "MHSEQ", "MHTERM"],
    "DS": ["STUDYID", "DOMAIN", "USUBJID", "DSSEQ", "DSTERM", "DSDECOD"],
}
ADAM_REQUIRED = {
    "ADSL": ["STUDYID", "USUBJID", "SUBJID", "SITEID", "TRT01P"],
    "BDS": ["STUDYID", "USUBJID", "PARAM", "PARAMCD", "AVAL"],
    "OCCDS": ["STUDYID", "USUBJID", "AETERM", "AEDECOD", "TRTA"],
    "ADTTE": ["STUDYID", "USUBJID", "PARAM", "PARAMCD", "AVAL", "CNSR", "STARTDT"],
}
_ISO = re.compile(r"^\d{4}(-\d{2}(-\d{2}(T\d{2}(:\d{2}(:\d{2}(\.\d+)?)?)?)?)?)?$|^-{1,2}\d")


def detect(df: pd.DataFrame) -> dict[str, Any]:
    """{'standard': 'SDTM'|'ADaM'|None, 'structure': domain or class}."""
    cols = {str(c).upper() for c in df.columns}
    if {"STUDYID", "USUBJID"} - cols:
        return {"standard": None, "structure": None}
    if "DOMAIN" in cols:
        vals = df[[c for c in df.columns if str(c).upper() == "DOMAIN"][0]].dropna().astype(str).str.upper().unique()
        dom = vals[0] if len(vals) == 1 else None
        return {"standard": "SDTM", "structure": dom}
    if "CNSR" in cols and "PARAMCD" in cols:
        return {"standard": "ADaM", "structure": "ADTTE"}
    if "PARAMCD" in cols and "AVAL" in cols:
        return {"standard": "ADaM", "structure": "BDS"}
    if "AEDECOD" in cols and "TRTA" in cols:
        return {"standard": "ADaM", "structure": "OCCDS"}
    if any(c.startswith("TRT01") for c in cols) or "SAFFL" in cols or "ITTFL" in cols:
        return {"standard": "ADaM", "structure": "ADSL"}
    return {"standard": "ADaM", "structure": None}


def findings(df: pd.DataFrame, labels: dict[str, str] | None = None) -> list[list[str]]:
    """[[severity, rule, detail]] for the dataset."""
    labels = labels or {}
    kind = detect(df)
    out: list[list[str]] = []
    cols = [str(c) for c in df.columns]
    upper = {c.upper(): c for c in cols}
    if kind["standard"] == "SDTM" and kind["structure"] in SDTM_REQUIRED:
        need = SDTM_REQUIRED[kind["structure"]]
    elif kind["standard"] == "ADaM" and kind["structure"] in ADAM_REQUIRED:
        need = ADAM_REQUIRED[kind["structure"]]
    else:
        need = ["STUDYID", "USUBJID"]
    for v in need:
        if v not in upper:
            out.append(["error", "required variable", f"{v} is missing"])
    for c in cols:
        if len(c) > 8:
            out.append(["error", "XPT v5 name length", f"{c} has {len(c)} characters (at most 8)"])
        if c != c.upper():
            out.append(["warning", "upper-case names", f"{c} is not in upper case"])
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", c):
            out.append(["error", "name characters", f"{c}: letters, digits and underscores only, starting with a letter"])
        lab = labels.get(c, "")
        if len(lab) > 40:
            out.append(["error", "XPT v5 label length", f"{c}: label has {len(lab)} characters (at most 40)"])
        if not lab:
            out.append(["warning", "variable label", f"{c} has no label"])
        s = df[c]
        if s.dtype == object:
            lens = s.dropna().astype(str).map(lambda t: len(t.encode("utf-8")))
            if len(lens) and int(lens.max()) > 200:
                out.append(["error", "XPT v5 value length", f"{c}: values up to {int(lens.max())} bytes (at most 200)"])
        if c.upper().endswith("DTC"):
            bad = s.dropna().astype(str)
            bad = bad[(bad != "") & ~bad.str.match(_ISO)]
            if len(bad):
                out.append(["error", "ISO 8601 dates", f"{c}: {len(bad)} values are not ISO 8601 (e.g. {bad.iloc[0]!r})"])
    if "USUBJID" in upper and kind["structure"] in ("DM", "ADSL"):
        dup = df[upper["USUBJID"]].duplicated().sum()
        if dup:
            out.append(["error", "one record per subject", f"USUBJID repeats {int(dup)} times"])
    seq = [c for c in cols if c.upper().endswith("SEQ") and kind["standard"] == "SDTM"]
    if seq and "USUBJID" in upper:
        d = df.duplicated(subset=[upper["USUBJID"], seq[0]]).sum()
        if d:
            out.append(["error", "unique --SEQ within subject", f"{seq[0]} repeats within USUBJID {int(d)} times"])
    return out


def cdisc_check(df, dataset_id, _labels=None, **_):
    kind = detect(df)
    if kind["standard"] is None:
        return result("cdisc_check", "CDISC Check", [info(
            "This dataset does not look like CDISC SDTM or ADaM (it has no STUDYID and USUBJID).")], dataset_id)
    rows = findings(df, _labels)
    errors = sum(1 for r in rows if r[0] == "error")
    what = f"{kind['standard']} {kind['structure'] or '(structure not recognised)'}"
    blocks = [(warning if errors else success)(
        f"Looks like {what}: {errors} error(s), {len(rows) - errors} warning(s).")]
    if rows:
        blocks.append(table("Findings", [{"name": "Severity", "type": "str"}, {"name": "Rule", "type": "str"},
                                         {"name": "Detail", "type": "str"}], rows,
                            footnote=("Checks the required variables of the recognised domain or structure "
                                      "(SDTMIG 3.4, ADaMIG 1.3) and the SAS transport v5 limits the FDA requires. "
                                      "Not a substitute for a full conformance validator such as Pinnacle 21.")))
    blocks.append(info("Export as SAS transport (.xpt) from the Data page once the errors are fixed."))
    return result("cdisc_check", "CDISC Check", blocks, dataset_id)


def prep_cdisc_check(manager, dataset_id, **_):
    """Data page entry: reads the dataset and its variable labels (changes nothing)."""
    df = manager.get_df(dataset_id)
    try:
        labels = {v["name"]: str(v.get("label") or "") for v in manager.meta(dataset_id).get("variables", [])}
    except Exception:  # pragma: no cover
        labels = {}
    out = cdisc_check(df, dataset_id, _labels=labels)
    out["test_id"] = "prep_cdisc_check"
    return out
