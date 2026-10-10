"""Tests for the DOE design generator (Phase Q3)."""

import itertools

import numpy as np

from calculators import calculate, get_spec, list_calculators
from calculators.doe import SPEC, _fractional, _full_factorial, _plackett_burman


def _runs(res):
    t = next(b for b in res["blocks"]
             if b.get("type") == "table" and b["title"] == "Run sheet")
    cols = [c["name"] for c in t["columns"]]
    return cols, t["data"]


def test_doe_calculator_registered():
    assert "doe" in [c["id"] for c in list_calculators()]
    spec = get_spec("doe")
    assert set(spec["methods"]) >= {"full_factorial", "fractional_factorial",
                                    "plackett_burman", "box_behnken", "ccd"}


def test_full_factorial_counts_and_orthogonality():
    res = calculate("doe", {"method": "full_factorial", "factors": "A, B, C",
                            "levels": "2", "randomize": False})
    cols, rows = _runs(res)
    assert cols == ["Run", "A", "B", "C"]
    assert len(rows) == 8
    m = np.array([[r[1], r[2], r[3]] for r in rows], dtype=float)
    assert np.allclose(m.sum(axis=0), 0)          # balanced
    assert np.allclose(m.T @ m, 8 * np.eye(3))    # orthogonal


def test_full_factorial_three_levels():
    res = calculate("doe", {"method": "full_factorial", "factors": "A, B",
                            "levels": "3", "randomize": False})
    _, rows = _runs(res)
    assert len(rows) == 9


def test_fractional_factorial_resolution():
    res = calculate("doe", {"method": "fractional_factorial",
                            "factors": "A, B, C, D", "fraction": 1,
                            "randomize": False})
    cols, rows = _runs(res)
    assert len(rows) == 8
    summary = res["blocks"][0]["data"]
    assert ["Resolution", "IV"] in summary


def test_plackett_burman_orthogonal():
    res = calculate("doe", {"method": "plackett_burman",
                            "factors": "A, B, C, D, E, F, G", "randomize": False})
    _, rows = _runs(res)
    assert len(rows) == 12
    m = np.array([r[1:] for r in rows], dtype=float)
    assert np.allclose(m.sum(axis=0), 0)


def test_box_behnken_and_ccd():
    bb = calculate("doe", {"method": "box_behnken", "factors": "A, B, C",
                           "center_points": 3, "randomize": False})
    _, rows = _runs(bb)
    assert len(rows) == 12 + 3

    ccd = calculate("doe", {"method": "ccd", "factors": "A, B",
                            "alpha_type": "rotatable", "center_points": 4,
                            "randomize": False})
    _, rows = _runs(ccd)
    assert len(rows) == 4 + 4 + 4  # factorial + axial + centers


def test_doe_spec_well_formed():
    for method, m in SPEC["methods"].items():
        assert m.get("params"), method
        for p in m["params"]:
            assert p.get("name") and p.get("label")
            assert p.get("kind") in ("number", "select", "text", "checkbox")
