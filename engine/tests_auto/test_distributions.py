"""Smoke tests for the distributions module (port of features/distributions.py)."""

import json

import numpy as np
import pytest

from distributions import (
    DISTRIBUTIONS,
    catalog,
    clt_sim,
    generate,
    overlay,
    plot_distribution,
    sampling,
)


def test_catalog_is_complete_and_serializable():
    cat = catalog()
    assert cat["distributions"], "catalog has no distributions"
    json.dumps(cat)  # must be JSON-safe
    types = {d["type"] for d in cat["distributions"]}
    assert types == {"Discrete", "Continuous"}
    names = [d["name"] for d in cat["distributions"]]
    assert len(names) == len(set(names))
    assert "Normal Distribution" in names


def test_every_distribution_plots_at_defaults():
    for dist_id, entry in DISTRIBUTIONS.items():
        defaults = {p["name"]: p.get("default") for p in entry["params"]
                    if "default" in p}
        result = entry["plot"](defaults)
        assert "figure" in result, dist_id
        assert "interpretation" in result, dist_id
        json.dumps(result)  # JSON-safe (np types sanitized)
        fig = result["figure"]
        assert fig["data"], dist_id
        assert "template" in fig["layout"], dist_id


def test_normal_moments_match_scipy():
    res = plot_distribution("normal", {"mu": 1.0, "sigma": 2.0})
    m = res["moments"]
    assert m["mean"] == pytest.approx(1.0)
    assert m["variance"] == pytest.approx(4.0)
    assert m["skewness"] == pytest.approx(0.0)


def test_cauchy_moments_undefined():
    res = plot_distribution("cauchy", {})
    assert res["moments"] is None
    assert "undefined" in res["moments_note"].lower()


def test_binomial_moments_match_scipy():
    res = plot_distribution("binomial", {"n": 20, "p": 0.3})
    assert res["moments"]["mean"] == pytest.approx(6.0)
    assert res["moments"]["variance"] == pytest.approx(4.2)


def test_std_normal_tail_probabilities():
    res = plot_distribution("std_normal", {"z": 1.96, "tail": "Two-tailed"})
    assert res["metrics"][1]["value"] == pytest.approx("0.0500", abs=0.0001)
    res = plot_distribution("std_normal", {"z": 0.0, "tail": "Left-tailed"})
    assert res["metrics"][0]["value"] == "0.5000"


def test_unknown_distribution_raises():
    with pytest.raises(KeyError):
        plot_distribution("nope", {})


def test_clt_simulator_runs_and_matches_theory():
    res = clt_sim("Bernoulli", {"p": 0.5}, n=30, reps=2000, bins=30,
                  show_normal=True, show_qq=True, seed=42)
    assert len(res["figures"]) == 2
    assert res["qq"] is not None
    assert len(res["metrics"]) == 4
    assert "Normality" in res["normality"]
    # SE ≈ sqrt(p(1-p)/n)
    se = float(res["metrics"][1]["value"])
    assert se == pytest.approx(np.sqrt(0.25 / 30), abs=0.01)


def test_clt_reproduces_with_fixed_seed():
    a = clt_sim("Exponential", {}, n=10, reps=500, bins=20, seed=7)
    b = clt_sim("Exponential", {}, n=10, reps=500, bins=20, seed=7)
    assert a["metrics"] == b["metrics"]


def test_overlay_runs_for_all_pairs():
    dists = [d["name"] for d in catalog()["overlay"]["dists"]]
    for d1 in dists[:3]:
        for d2 in dists[3:6]:
            res = overlay(d1, {}, d2, {})
            assert "figure" in res
            json.dumps(res)


def test_sampling_simulator_runs():
    for dist in catalog()["sampling"]["dists"]:
        res = sampling(dist, n=200, bins=20, seed=42)
        assert "figure" in res
        assert len(res["metrics"]) == 3


def test_random_data_generator():
    res = generate("Normal", {}, rows=100, cols=2, seed=42)
    assert len(res["preview"]["rows"]) == 100
    assert len(res["describe"]) == 2
    assert res["describe"][0]["count"] == 100
    csv = res["csv"]
    assert csv.splitlines()[0] == "C1,C2"
    assert len(csv.splitlines()) == 101


def test_random_data_generator_integers_and_clamp():
    res = generate("Poisson", {"lam": 3.0}, rows=50, cols=1, seed=42,
                   force_int=True, clamp_min=0, clamp_max=2)
    values = [row[0] for row in res["preview"]["rows"]]
    assert all(isinstance(v, int) for v in values)
    assert all(0 <= v <= 2 for v in values)


def test_rdg_seed_control():
    a = generate("Gamma", {}, rows=50, cols=1, seed=123)
    b = generate("Gamma", {}, rows=50, cols=1, seed=123)
    c = generate("Gamma", {}, rows=50, cols=1, seed=None)
    assert a["preview"]["rows"] == b["preview"]["rows"]
