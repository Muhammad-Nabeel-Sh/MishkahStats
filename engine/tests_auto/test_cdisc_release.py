"""CDISC awareness and the locked release defaults."""

import pandas as pd

import cdisc
import release_lock


def test_sdtm_dm_is_recognised_and_checked():
    dm = pd.DataFrame({"STUDYID": ["S1"] * 3, "DOMAIN": ["DM"] * 3, "USUBJID": ["S1-1", "S1-2", "S1-2"],
                       "SUBJID": ["1", "2", "2"], "SITEID": ["01"] * 3, "SEX": ["F", "M", "M"],
                       "ARMCD": ["A", "B", "B"], "ARM": ["Drug", "Placebo", "Placebo"],
                       "RFSTDTC": ["2024-01-05", "05/01/2024", ""], "longvariable": [1, 2, 3]})
    assert cdisc.detect(dm) == {"standard": "SDTM", "structure": "DM"}
    rules = {r[1] for r in cdisc.findings(dm, {"STUDYID": "Study Identifier"})}
    assert "required variable" in rules  # COUNTRY
    assert "ISO 8601 dates" in rules
    assert "XPT v5 name length" in rules
    assert "one record per subject" in rules


def test_adam_structures():
    bds = pd.DataFrame({"STUDYID": ["S"], "USUBJID": ["S-1"], "PARAM": ["ALT"], "PARAMCD": ["ALT"], "AVAL": [30.0]})
    assert cdisc.detect(bds)["structure"] == "BDS"
    tte = bds.assign(CNSR=[0], STARTDT=[1])
    assert cdisc.detect(tte)["structure"] == "ADTTE"
    adsl = pd.DataFrame({"STUDYID": ["S"], "USUBJID": ["S-1"], "TRT01P": ["Drug"], "SAFFL": ["Y"]})
    assert cdisc.detect(adsl)["structure"] == "ADSL"
    assert cdisc.detect(pd.DataFrame({"x": [1]}))["standard"] is None


def test_release_defaults_are_locked():
    # A changed default must be deliberate: regenerate with `python -m release_lock --write`.
    r = release_lock.check()
    assert r["pass"], "\n".join(r["differences"])


def test_a_changed_default_is_reported():
    a = {"analyses": {"t": {"name": "T", "options": {"alpha": 0.05}}}}
    b = {"analyses": {"t": {"name": "T", "options": {"alpha": 0.01}}, "u": {"name": "U", "options": {}}}}
    assert release_lock.diff(a, b) == ["t.alpha: 0.05 -> 0.01", "u: added"]
