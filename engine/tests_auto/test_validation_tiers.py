"""Validation tiers: the committed list matches the evidence, the labels reach
every result, and a tier never claims more than its evidence."""

import pandas as pd

import validation_tiers
from analyzer import TEST_REGISTRY


def test_committed_tiers_match_the_evidence():
    # Regenerate with `python -m validation_tiers --write` after adding or removing evidence.
    committed = validation_tiers.load()
    derived = validation_tiers.derive()
    changed = [t for t in derived["analyses"]
               if committed["analyses"].get(t, {}).get("tier") != derived["analyses"][t]["tier"]]
    assert not changed, f"tiers changed for: {changed[:20]}"
    assert committed["counts"] == derived["counts"]


def test_every_tier_has_evidence_unless_experimental():
    for tid, v in validation_tiers.load()["analyses"].items():
        if v["tier"] == "experimental":
            assert v["evidence"] == [], tid
        else:
            assert v["evidence"], tid


def test_dossier_analyses_are_validated():
    from validation import reference, textbook

    tiers = validation_tiers.load()["analyses"]
    for case in [*reference.CASES, *textbook.CASES]:
        assert tiers[case.analysis]["tier"] == "validated", case.analysis


def test_a_registration_list_is_not_evidence():
    # test_quality.py lists every chart in a registration test; that alone must not count.
    ev = validation_tiers.load()["analyses"]["quality_u_chart"]
    assert all("test_quality_tests_registered" not in e for e in ev["evidence"])


def test_registry_entries_and_results_carry_the_tier():
    assert TEST_REGISTRY["one_way_anova"]["validation"]["tier"] == "validated"
    res = TEST_REGISTRY["one_sample_ttest"]["run"](pd.DataFrame({"y": [1.0, 2.0, 3.5, 4.0]}), "d", dv="y")
    from analyzer import analyze
    from datasets import DatasetManager
    import tempfile
    from pathlib import Path

    tmp = Path(tempfile.mkdtemp())
    (tmp / "d.csv").write_text("y\n1\n2\n3.5\n4\n", encoding="utf-8")
    m = DatasetManager(data_dir=str(tmp / "data"))
    ds = m.import_file((tmp / "d.csv").read_bytes(), "d.csv")["id"]
    out = analyze("one_sample_ttest", ds, {"dv": "y"}, m)
    assert out["validation"]["tier"] == "validated"
    assert out["validation"]["evidence"]
    assert res.get("blocks")
