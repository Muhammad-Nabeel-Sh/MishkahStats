"""Nested one-way ANOVA suggestion from a nested data table.

The balanced check uses the classical nested-ANOVA formula (F = MS_outer /
MS_inner(outer)) computed here from sums of squares. The unbalanced check runs
lmerTest in a separate R process on the same long table.
"""

import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import r_bridge
from analyzer import TEST_REGISTRY
from typed_tables import to_long

COLS = ["Outer", "Inner", "Value"]
SUGGESTION = {
    "test_id": "r_mixed_model",
    "params": {"dv": "value", "factors": ["outer"], "groups": ["group"]},
    "title": "Nested one-way ANOVA (inner level random)",
}

needs_r = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _rows(spec):
    """spec: {outer: {inner: [values]}} -> table rows."""
    return [[o, i, v] for o, inners in spec.items() for i, vs in inners.items() for v in vs]


def test_nested_table_suggests_mixed_model():
    spec = {o: {i: [1.0, 2.0, 4.0] for i in ("a", "b")} for o in ("X", "Y")}
    df, suggest = to_long("nested", COLS, _rows(spec))
    assert len(suggest) == 2
    assert suggest[0]["test_id"] == "explore_summary_by_group"
    assert suggest[1] == SUGGESTION


def test_nested_suggestion_omitted_with_one_outer():
    spec = {"X": {i: [1.0, 2.0, 4.0] for i in ("a", "b")}}
    _, suggest = to_long("nested", COLS, _rows(spec))
    assert [s["test_id"] for s in suggest] == ["explore_summary_by_group"]


def test_nested_suggestion_omitted_when_no_outer_has_two_inners():
    spec = {"X": {"a": [1.0, 2.0]}, "Y": {"b": [3.0, 5.0]}}
    _, suggest = to_long("nested", COLS, _rows(spec))
    assert [s["test_id"] for s in suggest] == ["explore_summary_by_group"]


def test_nested_suggestion_omitted_when_every_inner_level_has_one_value():
    spec = {o: {i: [float(ord(i))] for i in ("a", "b")} for o in ("X", "Y")}
    _, suggest = to_long("nested", COLS, _rows(spec))
    assert [s["test_id"] for s in suggest] == ["explore_summary_by_group"]
    spec["Y"]["b"].append(5.0)  # one inner level with two values is enough
    _, suggest = to_long("nested", COLS, _rows(spec))
    assert suggest[1] == SUGGESTION


def _fixed_row(res, term):
    block = next(b for b in res["blocks"] if str(b.get("title", "")).startswith("Tests of Fixed Effects"))
    return next(r for r in block["data"] if r[0] == term)


def _balanced_spec():
    # Constructed fixture (not a published table): 3 outer levels x 3 inner x 4 values.
    rng = np.random.default_rng(2026)
    spec = {}
    for oi, o in enumerate(("A", "B", "C")):
        spec[o] = {}
        for ii in range(3):
            level = 10 + 2.0 * oi + rng.normal(0, 1.5)
            spec[o][f"s{ii + 1}"] = [round(float(level + rng.normal(0, 1)), 3) for _ in range(4)]
    return spec


@needs_r
def test_nested_anova_matches_classical_balanced():
    df, suggest = to_long("nested", COLS, _rows(_balanced_spec()))
    res = TEST_REGISTRY["r_mixed_model"]["run"](df=df, dataset_id="d", **suggest[1]["params"])
    a, b, n = 3, 3, 4
    grand = df["value"].mean()
    o_mean = df.groupby("outer")["value"].mean()
    g_mean = df.groupby("group")["value"].mean()
    ss_outer = b * n * ((o_mean - grand) ** 2).sum()
    outer_of = df.groupby("group")["outer"].first()
    ss_inner = n * ((g_mean - outer_of.map(o_mean)) ** 2).sum()
    f_classical = (ss_outer / (a - 1)) / (ss_inner / (a * (b - 1)))
    row = _fixed_row(res, "outer")
    assert row[1] == pytest.approx(f_classical, rel=1e-6)
    assert row[2] == a - 1
    assert row[3] == pytest.approx(df["group"].nunique() - a, rel=1e-6)


def _unbalanced_spec():
    rng = np.random.default_rng(77)
    spec = {}
    sizes = {"A": [3, 5, 4], "B": [6, 2], "C": [4, 4, 3, 5]}
    for oi, (o, ns) in enumerate(sizes.items()):
        spec[o] = {}
        for ii, n in enumerate(ns):
            level = 8 + 1.5 * oi + rng.normal(0, 2)
            spec[o][f"s{ii + 1}"] = [round(float(level + rng.normal(0, 1)), 3) for _ in range(n)]
    return spec


@needs_r
def test_nested_anova_unbalanced_matches_lmertest():
    df, suggest = to_long("nested", COLS, _rows(_unbalanced_spec()))
    res = TEST_REGISTRY["r_mixed_model"]["run"](df=df, dataset_id="d", **suggest[1]["params"])
    row = _fixed_row(res, "outer")
    with tempfile.TemporaryDirectory() as tmp:
        csv = Path(tmp) / "d.csv"
        script = Path(tmp) / "ref.R"
        df.to_csv(csv, index=False)
        script.write_text(
            "suppressMessages(library(lmerTest))\n"
            f"d <- read.csv('{csv.as_posix()}', stringsAsFactors=TRUE)\n"
            "m <- lmer(value ~ outer + (1|group), data=d)\n"
            "a <- anova(m)\n"
            "cat(sprintf('%.10f %.10f %.10f\\n', a[['F value']], a[['NumDF']], a[['DenDF']]))\n"
        )
        out = subprocess.run([r_bridge.find_rscript(), str(script)], capture_output=True, text=True,
                             env=r_bridge._r_env(), timeout=300)
    assert out.returncode == 0, out.stderr
    f_ref, ndf_ref, ddf_ref = map(float, out.stdout.split()[-3:])
    assert row[1] == pytest.approx(f_ref, rel=1e-5)
    assert row[2] == ndf_ref
    assert row[3] == pytest.approx(ddf_ref, rel=1e-4)
