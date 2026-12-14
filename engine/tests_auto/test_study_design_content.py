"""Content checks for the Study Designs store (engine/data/study_designs.json)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from analyzer import list_tests
from study_design_schema import load_records

BIAS_KEYS = {"selection_bias", "information_bias", "confounding", "performance_bias", "detection_bias",
             "attrition_bias", "reporting_bias", "lead_time_bias", "length_time_bias"}
STORES = Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "stores.ts"

RECORDS = load_records(use_cache=False)


def _pages() -> set[str]:
    union = re.search(r"export type Page =(.*?);", STORES.read_text(encoding="utf-8"), re.S).group(1)
    return set(re.findall(r'"([a-z_]+)"', union))


def test_ids_names_and_aliases_are_unique():
    ids = [r.id for r in RECORDS]
    names = [r.name.lower() for r in RECORDS]
    assert len(ids) == len(set(ids))
    assert len(names) == len(set(names))
    for r in RECORDS:
        for a in r.aliases:
            assert a.lower() not in set(names) - {r.name.lower()}, (r.id, a)


def test_app_links_open_real_analyses_and_pages():
    tests = {t["id"] for t in list_tests()}
    pages = _pages()
    for r in RECORDS:
        for link in r.sections.app_links:
            assert bool(link.test_id) != bool(link.page), (r.id, link)
            if link.test_id:
                assert link.test_id in tests, (r.id, link.test_id)
            else:
                assert link.page in pages, (r.id, link.page)


@pytest.mark.parametrize("record", RECORDS, ids=lambda r: r.id)
def test_every_design_page_is_complete(record):
    s = record.sections
    assert len(s.definition) > 150
    assert s.when_to_use and s.causal_inference and s.statistical_considerations
    assert len(s.assumptions) >= 3
    assert len(s.pitfalls) >= 3
    assert len(s.further_reading) >= 2
    assert len(s.worked_example) > 150
    assert set(s.bias_profile) == BIAS_KEYS, record.id
    for entry in s.bias_profile.values():
        assert entry.detail, record.id
    if s.reporting_guideline:
        url = s.reporting_guideline.url
        assert url == "" or url.startswith(("https://", "http://")), record.id


def test_store_has_no_unfinished_text():
    raw = (Path(__file__).resolve().parents[1] / "data" / "study_designs.json").read_text(encoding="utf-8")
    for marker in ("TODO", "TBD", "lorem", "XXX", "[citation"):
        assert marker not in raw, marker


def test_families_cover_every_design_exactly_once():
    from study_designs import get_design_families, get_designs
    fams = get_design_families()
    ids = [i for f in fams for g in f["groups"] for i in g["ids"]]
    assert len(ids) == len(set(ids))
    assert set(ids) == {d["id"] for d in get_designs()}
    for f in fams:
        assert f["key"] and f["name"] and f["lead"] and f["tier"] and f["groups"]


def test_every_design_states_its_wizard_goal_and_trials_their_features():
    from study_designs import get_design_families, get_designs
    trials = {i for f in get_design_families() if f["key"] == "trials"
              for g in f["groups"] for i in g["ids"]}
    for d in get_designs():
        a = d["attributes"]
        assert a.get("goals"), d["id"]
        if d["id"] in trials and d["id"] != "pilot-feasibility-study":
            assert a.get("trial_features"), d["id"]
        if d["id"] not in trials:
            assert not a.get("trial_features"), d["id"]
