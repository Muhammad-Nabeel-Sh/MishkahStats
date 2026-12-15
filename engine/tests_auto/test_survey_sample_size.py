"""Survey sample size calculator (Task 4, spec 2b).

References:
- Cochran (1977) Sampling Techniques, 3rd ed., section 4.4 (n0 = z^2 p q / e^2) and
  section 4.5 (finite population correction n = n0 / (1 + (n0 - 1)/N)): the worked
  case p = 0.5, e = 0.05, 95% gives n0 = 384.16 with z = 1.96 (384.15 with the exact
  z), rounded up to 385. The FPC value follows from Cochran's formula by hand.
- Neyman allocation n_h = n N_h S_h / sum(N_h S_h) (Cochran 1977 section 5.5; Lohr
  2019 ch. 3), computed by hand from the formula on a small table below; samplingbook
  is not in the bundled R library so no R run is available for it.
- The no-extras case equals the existing Precision calculator.
"""

from __future__ import annotations

import math

import pytest

from calculators import power_core as core
from calculators.power import SPEC, _TYPES, power_calculate


def test_cochran_proportion_example():
    r = core.survey_n(param_type="Proportion", half_width=0.05, conf_level=95, prop=0.5)
    assert round(r["n0"], 2) == 384.15
    assert r["n"] == 385
    assert r["n_contact"] == 385


def test_fpc_example():
    r = core.survey_n(param_type="Proportion", half_width=0.05, conf_level=95,
                      prop=0.5, population_size=1000)
    # 384.146 / (1 + 383.146/1000) = 277.7 -> 278 (Cochran 1977 sec. 4.5 formula)
    assert r["n"] == 278


def test_deff_and_response_rate():
    r = core.survey_n(param_type="Proportion", half_width=0.05, conf_level=95,
                      prop=0.5, design_effect=2.0, response_rate=70)
    assert r["n"] == 769          # ceil(2 * 384.146)
    assert r["n_contact"] == 1099  # ceil(769 / 0.7) = ceil(1098.57)


@pytest.mark.parametrize("kind,kw", [
    ("Proportion", dict(prop=0.5, half_width=0.05, conf_level=95)),
    ("Proportion", dict(prop=0.2, half_width=0.03, conf_level=90)),
    ("Proportion", dict(prop=0.35, half_width=0.02, conf_level=99)),
    ("Mean", dict(sd=10.0, half_width=1.5, conf_level=95)),
    ("Mean", dict(sd=2.5, half_width=0.4, conf_level=99)),
])
def test_matches_precision_calculator_without_extras(kind, kw):
    r = core.survey_n(param_type=kind, **kw)
    if kind == "Mean":
        exp = core.precision_n_mean(kw["sd"], kw["half_width"], kw["conf_level"])
    else:
        exp = core.precision_n_prop(kw["prop"], kw["half_width"], kw["conf_level"])
    assert r["n"] == exp


def test_neyman_allocation_by_hand():
    # n_h = n N_h S_h / sum(N_h S_h); N_h S_h = 2000, 3000, 1500 -> sum 6500
    strata = [("A", 400.0, 5.0), ("B", 300.0, 10.0), ("C", 300.0, 5.0)]
    got = core.allocate(65, strata, "neyman")
    assert got == [("A", 20), ("B", 30), ("C", 15)]
    assert sum(n for _, n in got) == 65


def test_allocation_sums_to_n_by_largest_remainder():
    strata = [("a", 1.0, None), ("b", 1.0, None), ("c", 1.0, None)]
    got = core.allocate(10, strata, "proportional")
    assert sum(n for _, n in got) == 10
    assert sorted(n for _, n in got) == [3, 3, 4]
    strata = [("a", 500.0, 3.0), ("b", 300.0, 7.0), ("c", 200.0, 9.0)]
    for method in ("proportional", "neyman"):
        for n in (7, 50, 101):
            assert sum(k for _, k in core.allocate(n, strata, method)) == n
    # proportional: 500/300/200 of 100 is exactly 50/30/20
    assert core.allocate(100, strata, "proportional") == [("a", 50), ("b", 30), ("c", 20)]


def test_neyman_needs_sd():
    with pytest.raises(ValueError):
        core.allocate(10, [("a", 10.0, None), ("b", 20.0, 2.0)], "neyman")


def test_parse_strata():
    got = core.parse_strata("North, 1200, 4.5\nSouth,800\n\n East side , 500 , 2")
    assert got == [("North", 1200.0, 4.5), ("South", 800.0, None), ("East side", 500.0, 2.0)]


@pytest.mark.parametrize("text,frag", [
    ("a, 10\nb, x", "line 2"),
    ("a, 10\nb", "line 2"),
    ("a, 10, 1, 4", "line 1"),
    ("a, -5", "line 1"),
    ("a, 10, 0", "line 1"),
    ("a, 10\na, 20", "line 2"),
    ("", "stratum"),
])
def test_parse_strata_bad_line_named(text, frag):
    with pytest.raises(ValueError) as e:
        core.parse_strata(text)
    assert frag in str(e.value)


def test_calculator_spec_lists_survey_a_priori_only():
    t = SPEC["types"]["survey"]
    assert t["modes"] == ["A Priori"]
    assert t["validation"] == "validated"
    names = [p["name"] for p in t["params"]]
    for n in ("param_type", "half_width", "conf_level", "prop", "sd", "design_effect",
              "population_size", "response_rate", "allocation", "strata"):
        assert n in names
    strata = next(p for p in t["params"] if p["name"] == "strata")
    assert strata["kind"] == "text" and strata["when"] == {"allocation": ["proportional", "neyman"]}
    # Precision is unchanged
    assert SPEC["types"]["precision"]["modes"] == ["A Priori", "Post Hoc", "Sensitivity"]
    assert SPEC["types"]["precision"]["validation"] == "heuristic"


def _params(**kw):
    p = {d["name"]: d["default"] for d in _TYPES["survey"]["params"] if "default" in d}
    p.update(type="survey", mode="A Priori")
    p.update(kw)
    return p


def _tables(res):
    return {b.get("title"): b for b in res["blocks"] if b.get("type") == "table"}


def test_run_without_strata_has_no_power_sections():
    res = power_calculate(_params(param_type="Proportion", half_width=0.05,
                                  design_effect=2.0, response_rate=70))
    kinds = [b.get("type") for b in res["blocks"]]
    assert "figure" not in kinds
    summ = {r[0]: r[1] for r in _tables(res)["Summary"]["data"]}
    assert summ["Sample size (n)"] == "769"
    assert summ["To contact"] == "1099"
    assert res["meta"]["sample"]["n_total"] == 769


def test_run_with_strata_table_and_population_note():
    res = power_calculate(_params(
        param_type="Proportion", half_width=0.05, population_size=999999,
        allocation="proportional", response_rate=80,
        strata="North, 600\nSouth, 400"))
    tabs = _tables(res)
    alloc = tabs["Allocation"]
    assert [c["name"] for c in alloc["columns"]] == [
        "Stratum", "N_h", "S_h", "n_h", "To contact"]
    rows = alloc["data"]
    # total N = 1000 -> n = 278; 600/400 -> 167 / 111 (166.8 / 111.2)
    assert [r[3] for r in rows[:2]] == ["167", "111"]
    assert [r[4] for r in rows[:2]] == [str(math.ceil(167 / 0.8)), str(math.ceil(111 / 0.8))]
    text = " ".join(str(b.get("content", "")) for b in res["blocks"])
    assert "population size" in text.lower() and "ignored" in text.lower()


def test_run_bad_strata_is_a_warning():
    res = power_calculate(_params(allocation="neyman", strata="a, 10\nb, 20"))
    kinds = [b.get("type") for b in res["blocks"]]
    assert "warning" in kinds
