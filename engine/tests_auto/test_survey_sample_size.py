"""Survey sample size calculator (Task 4, spec 2b).

What establishes the numbers:
- Cochran's textbook case p = 0.5, e = 0.05, 95% gives n0 = 384.15, n = 385 (also
  the figure printed in most sampling texts).
- The finite-population sizes are checked against R's survey package (svydesign
  with fpc, svymean) in test_fpc_against_r_survey.
- Neyman allocation is checked by brute force over every integer allocation in
  test_neyman_allocation_is_optimal_by_brute_force.
- The no-extras case equals the existing Precision calculator.
"""

from __future__ import annotations

import math
import os
import subprocess
import tempfile

import pytest

import r_bridge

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
    # 384.146 / (1 + 383.146/1000) = 277.7 -> 278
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
    assert "thousands separators" in strata["help"]
    pop = next(p for p in t["params"] if p["name"] == "population_size")
    assert pop["when"] == {"allocation": "none"}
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
        "Stratum", "Stratum size", "Sample size", "To contact"]
    rows = alloc["data"]
    # total N = 1000 -> n = 278; 600/400 -> 167 / 111 (166.8 / 111.2)
    assert [r[2] for r in rows[:2]] == ["167", "111"]
    assert [r[3] for r in rows[:2]] == [str(math.ceil(167 / 0.8)), str(math.ceil(111 / 0.8))]
    text = " ".join(str(b.get("content", "")) for b in res["blocks"])
    assert "sum of the stratum sizes" in text and "N = 1000" in text


def test_run_bad_strata_is_a_warning():
    res = power_calculate(_params(allocation="neyman", strata="a, 10\nb, 20"))
    kinds = [b.get("type") for b in res["blocks"]]
    assert "warning" in kinds


def _text(res):
    out = [str(b.get("content", "")) for b in res["blocks"]]
    for st in res.get("steps") or []:
        out += [str(v) for v in st.values()]
    return " ".join(out)


def test_contact_total_is_the_sum_of_per_stratum_contacts():
    # three equal strata, 90% response: unstratified ceil(341/0.9) = 379, but the
    # allocation is 114/114/113 and ceil(114/.9)+ceil(114/.9)+ceil(113/.9) = 380
    res = power_calculate(_params(
        param_type="Proportion", half_width=0.05, response_rate=90,
        allocation="proportional", strata="a, 1000\nb, 1000\nc, 1000"))
    alloc = _tables(res)["Allocation"]["data"]
    assert [r[2] for r in alloc[:3]] == ["114", "114", "113"]
    assert alloc[-1][3] == "380"
    summ = {r[0]: r[1] for r in _tables(res)["Summary"]["data"]}
    assert summ["To contact"] == "380"
    assert "contact 380" in _text(res)
    assert core.survey_n(param_type="Proportion", half_width=0.05, conf_level=95,
                         population_size=3000, response_rate=90)["n_contact"] == 379


def test_formula_matches_the_parameter_type():
    prop = power_calculate(_params(param_type="Proportion"))
    mean = power_calculate(_params(param_type="Mean", sd=10, half_width=1.5))
    ft = lambda r: next(str(b["content"]) for b in r["blocks"] if "Formula:" in str(b.get("content", "")))
    assert "p(1-p)" in ft(prop) and "sigma" not in ft(prop)
    assert r"\sigma" in ft(mean) and "p(1-p)" not in ft(mean) and "Precision calculator" in ft(mean)
    model = lambda r: next(st for st in r["steps"] if st.get("title") == "Model" or "Model" in str(st.get("description", "")))
    assert "p(1-p)" in str(model(prop)) and r"\sigma" in str(model(mean))
    assert "p(1-p)" not in str(model(mean))


@pytest.mark.parametrize("kw", [
    dict(param_type="Proportion"),
    dict(param_type="Mean", sd=10, half_width=1.5, response_rate=80),
    dict(allocation="proportional", strata="a, 10\nb, 20", population_size=0),
])
def test_survey_text_makes_no_power_statements(kw):
    res = power_calculate(_params(**kw))
    txt = _text(res)
    assert "power" not in txt.lower()
    assert "\u03b2" not in txt and "reject" not in txt.lower()
    assert res["steps"], "derivation steps are still given"


def test_population_size_hidden_and_proportional_rejects_sd_column():
    with pytest.raises(ValueError) as e:
        core.parse_strata("North, 1,200", allow_sd=False)
    assert "line 1" in str(e.value) and "thousands separators" in str(e.value)
    res = power_calculate(_params(allocation="proportional", strata="North, 1,200\nSouth, 800"))
    assert "warning" in [b.get("type") for b in res["blocks"]]
    assert "line 1" in _text(res) and "thousands" in _text(res)
    # Neyman still takes the third column
    assert core.parse_strata("a, 10, 2", allow_sd=True) == [("a", 10.0, 2.0)]


_R_FPC = """
suppressMessages(library(survey))
cases <- list(%s)
for (cs in cases) {
  n <- cs[1]; N <- cs[2]; p <- cs[3]
  k <- round(p * n)
  d <- svydesign(ids = ~1, fpc = rep(N, n),
                 data = data.frame(x = c(rep(1, k), rep(0, n - k))))
  cat(n, N, p, qnorm(0.975) * as.numeric(SE(svymean(~x, d))), "\\n")
}
"""


def _r_halfwidths(cases):
    fn = os.path.join(tempfile.mkdtemp(), "fpc.R")
    body = ", ".join(f"c({n}, {N}, {p})" for n, N, p in cases)
    with open(fn, "w") as fh:
        fh.write(_R_FPC % body)
    r = subprocess.run([r_bridge.find_rscript(), "--vanilla", fn], capture_output=True,
                       text=True, env=r_bridge._r_env(), timeout=120)
    assert r.returncode == 0, r.stderr[-500:]
    return {(int(float(a)), int(float(b))): float(d)
            for a, b, _, d in (ln.split() for ln in r.stdout.strip().splitlines())}


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_fpc_against_r_survey():
    # Rule: survey::svymean uses the unbiased variance s^2 = n/(n-1) p^ q^ with the
    # fpc (1 - n/N); the calculator uses p q for a known p. So compare
    # z*SE*sqrt((n-1)/n), which is the calculator's half-width at p^ = k/n (k =
    # round(p n), "as near as integers allow"), with e: it must be <= e at the
    # calculator's n and > e at n - 1.
    e = 0.05
    cases = [(0.5, 1000), (0.5, 300), (0.5, 5000), (0.3, 2000), (0.2, 800)]
    ns = {(p, N): core.survey_n(param_type="Proportion", half_width=e, conf_level=95,
                                prop=p, population_size=N)["n"] for p, N in cases}
    want = [(n, N, p) for (p, N), n in ns.items()] + [(n - 1, N, p) for (p, N), n in ns.items()]
    got = _r_halfwidths(want)
    for (p, N), n in ns.items():
        adj = lambda m: got[(m, N)] * math.sqrt((m - 1) / m)
        assert adj(n) <= e, (p, N, n, adj(n))
        assert adj(n - 1) > e, (p, N, n - 1, adj(n - 1))


def test_neyman_allocation_is_optimal_by_brute_force():
    # Rule: with the FPC term constant, the variance of the stratified mean is
    # minimised by minimising sum(N_h^2 S_h^2 / n_h) (Neyman). Enumerate every
    # integer allocation (n_h >= 1) summing to n; the calculator's allocation must
    # attain the minimum (to 1e-9 relative) in each case below.
    cases = [(20, [(500, 3), (300, 7), (200, 9)]), (25, [(400, 5), (300, 10), (300, 5)]),
             (31, [(1000, 2), (600, 8), (250, 15)]), (12, [(120, 4), (80, 6), (50, 12)]),
             (47, [(900, 1.5), (450, 4), (120, 11)])]

    def obj(st, ks):
        return sum(N * N * S * S / k for (N, S), k in zip(st, ks))

    for n, st in cases:
        best = min(obj(st, (a, b, n - a - b))
                   for a in range(1, n) for b in range(1, n - a) if n - a - b >= 1)
        got = core.allocate(n, [(str(i), N, S) for i, (N, S) in enumerate(st)], "neyman")
        ks = [k for _, k in got]
        assert sum(ks) == n
        assert obj(st, ks) <= best * (1 + 1e-9), (n, ks)


def test_large_sizes_print_in_full():
    res = power_calculate(_params(param_type="Proportion", population_size=1234567))
    summ = {r[0]: r[1] for r in _tables(res)["Summary"]["data"]}
    assert summ["Population N"] == "1234567"
    assert "e+" not in _text(res)
    res = power_calculate(_params(allocation="proportional",
                                  strata="a, 1000000\nb, 234567\nc, 5"))
    alloc = _tables(res)["Allocation"]["data"]
    assert [r[1] for r in alloc] == ["1000000", "234567", "5", "1234572"]
    assert "N = 1234572" in _text(res) and "e+" not in _text(res)


def test_strata_formula_is_per_stratum():
    res = power_calculate(_params(allocation="proportional", strata="a, 1000\nb, 2000"))
    f = next(str(b["content"]) for b in res["blocks"] if "Formula:" in str(b.get("content", "")))
    assert r"\sum_h" in f and "n_h" in f
    model = next(st for st in res["steps"] if r"\sum_h" in str(st))
    assert model
    plain = power_calculate(_params())
    assert r"\sum_h" not in _text(plain)


def test_neyman_label_says_optimal_before_rounding():
    t = SPEC["types"]["survey"]
    alloc = next(p for p in t["params"] if p["name"] == "allocation")
    label = next(o["label"] for o in alloc["options"] if o["value"] == "neyman")
    assert "before rounding" in label
    strata = next(p for p in t["params"] if p["name"] == "strata")
    assert "before rounding" in strata["help"]


def _any_params(tid, mode="A Priori", **kw):
    p = {d["name"]: d["default"] for d in _TYPES[tid]["params"] if "default" in d}
    p.update(type=tid, mode=mode, alpha=0.05, power=0.8, alternative="two-sided",
             dropout_rate=0.0, n_total=50)
    p.update(kw)
    return p


def test_meta_says_whether_there_is_power():
    for tid, cl in (("survey", 90), ("precision", 90)):
        meta = power_calculate(_any_params(tid, conf_level=cl))["meta"]
        assert meta["has_power"] is False
        assert meta["confidence"] == cl
    # a calculator with power is unchanged, even when its power is near 0
    meta = power_calculate(_any_params("two_means", "Post Hoc", effect_size=0.001,
                                       n_total=20))["meta"]
    assert meta["has_power"] is True and meta["confidence"] is None
    assert meta["achieved_power"] < 0.06
    # Precision's numbers are as before
    res = power_calculate(_any_params("precision"))
    assert res["meta"]["sample"]["n_total"] == 18


def test_neyman_table_has_an_sd_column_and_proportional_does_not():
    ney = power_calculate(_params(allocation="neyman", strata="a, 100, 2\nb, 300, 5"))
    cols = [c["name"] for c in _tables(ney)["Allocation"]["columns"]]
    assert cols == ["Stratum", "Stratum size", "SD", "Sample size", "To contact"]
    assert [r[2] for r in _tables(ney)["Allocation"]["data"][:2]] == ["2", "5"]
    prop = power_calculate(_params(allocation="proportional", strata="a, 100\nb, 300"))
    assert "SD" not in [c["name"] for c in _tables(prop)["Allocation"]["columns"]]


_R_TMEAN = """
cases <- list(%s)
for (k in cases) {
  sd <- k[1]; e <- k[2]; cl <- k[3]
  n <- 3
  while (qt(1 - (1 - cl / 100) / 2, n - 1) * sd / sqrt(n) > e) n <- n + 1
  cat(sd, e, cl, n, "\\n")
}
"""


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_mean_sample_size_against_an_r_t_search():
    # Rule: the smallest n (at least 3) whose t-based half-width
    # qt(1 - alpha/2, n - 1) * sd / sqrt(n) is <= e, found in R by counting up
    # from 3; no DEFF, no population, 100% response.
    cases = [(10, 1.5, 95), (15, 2, 99), (1, 0.5, 90), (2, 1.6, 95), (7.5, 0.8, 80), (40, 3, 99.9)]
    fn = os.path.join(tempfile.mkdtemp(), "tmean.R")
    with open(fn, "w") as fh:
        fh.write(_R_TMEAN % ", ".join(f"c({a}, {b}, {c})" for a, b, c in cases))
    r = subprocess.run([r_bridge.find_rscript(), "--vanilla", fn], capture_output=True,
                       text=True, env=r_bridge._r_env(), timeout=120)
    assert r.returncode == 0, r.stderr[-500:]
    want = [int(ln.split()[3]) for ln in r.stdout.strip().splitlines()]
    got = [core.survey_n(param_type="Mean", sd=a, half_width=b, conf_level=c)["n"] for a, b, c in cases]
    assert got == want


@pytest.mark.parametrize("ptype", ["Proportion", "Mean"])
def test_sample_size_is_never_above_the_population(ptype):
    for pop in (2, 3, 5):
        r = core.survey_n(param_type=ptype, half_width=0.01, conf_level=95, sd=50, population_size=pop)
        assert r["n"] <= pop, (pop, r)


def test_a_stratum_allocated_no_cases_is_named_in_a_warning():
    res = power_calculate(_params(param_type="Proportion", half_width=0.05,
                                  allocation="proportional", strata="Big, 100000\nTiny, 10"))
    alloc = _tables(res)["Allocation"]["data"]
    assert alloc[1][2] == "0"
    warn = " ".join(b["content"] for b in res["blocks"] if b.get("type") == "warning")
    assert "Tiny" in warn and "no cases" in warn
    ok = power_calculate(_params(param_type="Proportion", half_width=0.05,
                                 allocation="proportional", strata="a, 600\nb, 400"))
    assert not any(b.get("type") == "warning" for b in ok["blocks"])
