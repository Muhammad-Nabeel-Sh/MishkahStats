"""The showcase website quotes counts from the app and the validation dossier.

These tests fail when a count on the website (or in the README) no longer
matches what the app ships, so the numbers cannot drift silently between
releases. What counts: built-in analyses ("dataset" and "r" entries) and
data-preparation steps, never add-on modules.
"""

import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = (ROOT / "website" / "index.html").read_text(encoding="utf-8")
SITE_JS = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
DOSSIER = (ROOT / "docs" / "VALIDATION.md").read_text(encoding="utf-8")


def _counts():
    from analyzer import TEST_REGISTRY, list_tests
    from finder import EFFECTIVE_DETAILS

    built_in = {t: e for t, e in TEST_REGISTRY.items() if not e.get("module")}
    analyses = {t for t, e in built_in.items() if e.get("kind") in ("dataset", "r")}
    prep = {t for t, e in built_in.items() if e.get("kind") == "prep"}
    groups = Counter(t["group"] for t in list_tests() if t["id"] in built_in)
    return {
        "analyses": len(analyses),
        "prep": len(prep),
        "groups": groups,
        "catalog": len(set(EFFECTIVE_DETAILS) & analyses),
    }


def _dossier():
    m = re.search(r"\*\*0 failures\*\* across (\d+) NIST StRD datasets \((\d+) certified values\) "
                  r"and (\d+) published examples \((\d+) published values\)", DOSSIER)
    assert m, "the dossier summary line has changed; update this test"
    passed = re.search(r"✅ pass \| (\d+)", DOSSIER)
    no_conv = re.search(r"no convergence \(reported\) \| (\d+)", DOSSIER)
    nist, nist_vals, pub, pub_vals = map(int, m.groups())
    return {"nist": nist, "nist_vals": nist_vals, "pub": pub, "pub_vals": pub_vals,
            "passed": int(passed.group(1)), "no_conv": int(no_conv.group(1)) if no_conv else 0}


def _missing(text, phrases):
    return [p for p in phrases if p not in text]


def test_website_registry_counts():
    c = _counts()
    n, p, g = c["analyses"], c["prep"], len(c["groups"])
    phrases = [
        f"{n + p} entries — {n} analyses and {p} data-preparation steps — into {g} categories",
        f"<h2>{g} categories of tests",
        f"pick from {n} analyses",
        f"run {n} analyses",                      # meta description
        f"Validation tiers across {n} analyses",
        (f"{n} reference pages, one for each of the {n} analyses" if c["catalog"] == n else
         f"{c['catalog']} reference pages, one for each of {c['catalog']} of the {n} analyses"),
    ]
    assert not _missing(SITE, phrases), _missing(SITE, phrases)


def test_website_category_bars_match_the_app():
    groups = _counts()["groups"]
    shown = {name: int(k) for name, k in re.findall(r'\["([^"]+)", "#[0-9a-f]{6}", (\d+),', SITE_JS)}
    assert shown == dict(groups)


def test_website_tiers_match_the_evidence():
    import validation_tiers

    t = validation_tiers.load()["counts"]
    v, x, e = t["validated"], t["cross-checked"], t["experimental"]
    phrases = [f"flex:{v}", f"flex:{x}", f"flex:{e}",
               f"</span> {v} analyses reproduce", f"</span> {x} are compared", f"</span> {e} are not yet checked"]
    assert not _missing(SITE, phrases), _missing(SITE, phrases)


def test_website_quotes_the_current_dossier():
    d = _dossier()
    phrases = [
        f"{d['nist']} NIST Statistical Reference",
        f"({d['nist_vals']} certified values",
        f"{d['pub']} published worked examples",
        f"({d['pub_vals']} published values)",
        f"{d['passed']} checks passed and no failures",
        f"those {d['no_conv']} cases",
        f"<dt>{d['nist']}</dt>",
        f"<dt>{d['passed']}</dt>",
    ]
    assert not _missing(SITE, phrases), _missing(SITE, phrases)


def test_readme_counts_match():
    c, d = _counts(), _dossier()
    phrases = [
        f"{c['analyses']} analyses",
        f"{c['catalog']} detail pages",
        f"{d['nist']} NIST Statistical Reference Datasets ({d['nist_vals']} values)",
        f"{d['pub']} published worked examples ({d['pub_vals']} values)",
    ]
    assert not _missing(README, phrases), _missing(README, phrases)


def test_readme_secondary_counts_match():
    """Native R, chart, teaching-graph and calculator counts (audit D-01 to D-04)."""
    from analyzer import TEST_REGISTRY
    from calculators.power import _TYPES
    from graph_builder import GRAPH_TYPES
    from graphs import GRAPHS_BY_ID

    c = _counts()
    native_r = sum(1 for e in TEST_REGISTRY.values() if e.get("kind") == "r" and not e.get("module"))
    charts = len(set(GRAPH_TYPES))
    phrases = [
        f"{native_r} more are native R-backed",
        f"TEST_REGISTRY ({c['analyses']} analyses + {c['prep']} prep steps)",
        f"Graph Builder** — {charts} chart types",
        f"| Teaching graphs / chart types | {len(GRAPHS_BY_ID)} / {charts} |",
        f"| Power calculators | {len(_TYPES)} (",
        f"{len(_TYPES)} calculators (",
    ]
    assert not _missing(README, phrases), _missing(README, phrases)
    d = _dossier()
    assert f"{d['passed']} checks pass, and the {d['no_conv']} cases" in README


def test_website_power_section_counts_the_tests_and_the_planners():
    from calculators.power import _TYPES

    planners = ("precision", "survey", "pilot")
    assert set(planners) <= set(_TYPES)
    words = {2: "Two", 3: "Three", 4: "Four"}
    phrases = [
        f"Power and sample size for {len(_TYPES) - len(planners)} tests",
        f"{words[len(planners)]} more planners cover precision-based, survey and",
        "pilot-study sample sizes.</p>",
    ]
    assert not _missing(SITE, phrases), _missing(SITE, phrases)
