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
        result = plot_distribution(dist_id, defaults)
        assert "figure" in result, dist_id
        assert "interpretation" in result, dist_id
        assert "table" in result, dist_id
        assert "figure_cdf" in result, dist_id
        json.dumps(result)  # JSON-safe
        fig = result["figure"]
        assert fig["data"], dist_id
        assert "template" in fig["layout"], dist_id


def _metric(res, label):
    return float(next(m["value"] for m in res["metrics"] if m["label"] == label))


def test_normal_moments_match_scipy():
    res = plot_distribution("normal", {"mu": 1.0, "sigma": 2.0})
    assert _metric(res, "Mean") == pytest.approx(1.0)
    assert _metric(res, "Variance") == pytest.approx(4.0)
    assert _metric(res, "Skewness") == pytest.approx(0.0)


def test_cauchy_moments_undefined():
    res = plot_distribution("cauchy", {})
    assert res["metrics"] == []
    assert "undefined" in res["moments_note"].lower()


def test_binomial_moments_match_scipy():
    res = plot_distribution("binomial", {"n": 20, "p": 0.3})
    assert _metric(res, "Mean") == pytest.approx(6.0)
    assert _metric(res, "Variance") == pytest.approx(4.2)


def test_std_normal_tail_probabilities():
    res = plot_distribution("std_normal", {"z": 1.96, "tail": "Two-tailed"})
    assert res["metrics"][1]["value"] == pytest.approx("0.0500", abs=0.0001)
    res = plot_distribution("std_normal", {"z": 0.0, "tail": "Left-tailed"})
    assert res["metrics"][0]["value"] == "0.5000"


def test_unknown_distribution_raises():
    with pytest.raises(KeyError):
        plot_distribution("nope", {})


def test_probability_and_quantile():
    from distributions import probability, quantile
    from math import comb

    assert probability("std_normal", {}, 0.0) == pytest.approx(0.5)
    expected = sum(comb(10, k) * 0.5 ** 10 for k in range(6))
    assert probability("binomial", {"n": 10, "p": 0.5}, 5) == pytest.approx(expected)
    assert quantile("std_normal", {}, 0.975) == pytest.approx(1.96, abs=0.001)
    assert quantile("discrete_uniform", {"a": 1, "b": 6}, 0.5) in (3.0, 4.0)
    with pytest.raises(ValueError):
        quantile("normal", {}, 1.5)
    with pytest.raises(ValueError):
        quantile("normal", {}, 0.0)


def test_new_distributions_plot():
    for dist_id in ["laplace", "loglogistic", "gumbel_min", "gumbel_max",
                    "pareto", "triang"]:
        res = plot_distribution(dist_id, {})
        json.dumps(res)
        assert res["figure"]["data"], dist_id
        assert "table" in res and "figure_cdf" in res, dist_id


def test_laplace_moments_match_scipy():
    res = plot_distribution("laplace", {"mu": 1.0, "b": 2.0})
    assert _metric(res, "Mean") == pytest.approx(1.0)
    assert _metric(res, "Variance") == pytest.approx(8.0)


def test_threshold_parameters():
    res = plot_distribution("exponential", {"lam": 2.0, "theta": 1.5})
    assert _metric(res, "Mean") == pytest.approx(2.0, abs=1e-3)
    res = plot_distribution("weibull", {"k": 1.0, "lam": 2.0, "theta": 1.0})
    # k=1 weibull ≈ exponential: mean = theta + lam
    assert _metric(res, "Mean") == pytest.approx(3.0, abs=1e-3)
    res = plot_distribution("lognormal", {"mu": 0.0, "sigma": 0.5, "theta": 2.0})
    assert _metric(res, "Mean") == pytest.approx(2.0 + np.exp(0.25 / 2), abs=1e-3)
    res = plot_distribution("gamma", {"k": 2.0, "scale": 2.0, "theta": 1.0})
    assert _metric(res, "Mean") == pytest.approx(5.0, abs=1e-3)


def test_rdg_new_generators():
    for dist in ["Cauchy", "Logistic", "Discrete Uniform", "Laplace",
                 "Loglogistic", "Smallest Extreme Value", "Largest Extreme Value",
                 "Pareto", "Triangular"]:
        res = generate(dist, {}, rows=30, cols=1, seed=42)
        assert res["preview"]["rows"], dist


def test_rdg_discrete_arbitrary():
    res = generate("Discrete", {"values": "1, 2, 3", "probs": "0.2, 0.3, 0.5"},
                   rows=50, cols=1, seed=42)
    vals = [row[0] for row in res["preview"]["rows"]]
    assert set(vals) <= {1.0, 2.0, 3.0}
    with pytest.raises(ValueError):
        generate("Discrete", {"values": "1, 2, 3", "probs": "0.2, 0.3"},
                 rows=10, cols=1, seed=42)


def test_rdg_threshold_generators():
    res = generate("Exponential", {"lam": 10.0, "theta": 5.0},
                   rows=200, cols=1, seed=42)
    vals = [row[0] for row in res["preview"]["rows"]]
    assert all(v >= 5.0 for v in vals)


def test_patterned_generator():
    from distributions import patterned

    res = patterned("simple", start=1, end=5, step=1, repeat_each=2,
                    repeat_sequence=2)
    assert res["summary"]["length"] == 20
    lines = res["csv"].splitlines()
    assert lines[0] == "C1"
    assert len(lines) == 21

    res = patterned("arbitrary", values="10, 20, 30", repeat_sequence=2)
    assert res["summary"]["length"] == 6

    res = patterned("text", values="a, b", repeat_sequence=3)
    assert res["summary"]["numeric"] is False
    assert res["summary"]["length"] == 6

    with pytest.raises(ValueError):
        patterned("simple", start=5, end=1, step=1)
    with pytest.raises(ValueError):
        patterned("arbitrary", values="a, b")


def test_patterned_shuffle_and_groups():
    from distributions import patterned

    res = patterned("simple", start=1, end=10, step=1, shuffle=True, seed=42)
    assert res["summary"]["shuffled"] is True
    vals = [r[0] for r in res["preview"]["rows"]]
    assert vals != [str(v) for v in range(1, 11)]
    assert sorted(map(float, vals)) == [float(v) for v in range(1, 11)]
    # same seed → same order
    res2 = patterned("simple", start=1, end=10, step=1, shuffle=True, seed=42)
    assert res2["preview"]["rows"] == res["preview"]["rows"]

    res = patterned("arbitrary", values="1, 2, 3", groups=3, repeat_sequence=2)
    assert res["summary"]["groups"] == 3
    assert res["summary"]["length"] == 18
    assert res["preview"]["columns"] == ["C1", "Group"]
    lines = res["csv"].splitlines()
    assert lines[0] == "C1,Group"
    groups_col = [line.split(",")[1] for line in lines[1:]]
    assert set(groups_col) == {"1", "2", "3"}
    assert groups_col == sorted(groups_col)  # contiguous blocks


def test_patterned_random_text():
    from distributions import patterned

    res = patterned("random_text", alphabet="ATCG", length_min=50, length_max=50,
                    count=10, seed=42)
    assert res["summary"]["kind"] == "random_text"
    assert res["summary"]["numeric"] is False
    assert res["summary"]["length"] == 10
    seqs = [r[0] for r in res["preview"]["rows"]]
    assert all(len(s) == 50 for s in seqs)
    assert all(set(s) <= {"A", "T", "C", "G"} for s in seqs)
    # reproducibility with fixed seed
    res2 = patterned("random_text", alphabet="ATCG", length_min=50, length_max=50,
                     count=10, seed=42)
    assert res2["preview"]["rows"] == res["preview"]["rows"]
    # comma-separated multi-char tokens work too
    res3 = patterned("random_text", alphabet="AA, BB, CC", length_min=3,
                     length_max=3, count=5, seed=1)
    for s in (r[0] for r in res3["preview"]["rows"]):
        assert all(tok in {"AA", "BB", "CC"} for tok in [s[i:i+2] for i in range(0, len(s), 2)])
    # groups work on top of random text
    res4 = patterned("random_text", alphabet="ATCG", length_min=5, length_max=5,
                     count=3, groups=2, seed=7)
    assert res4["summary"]["groups"] == 2
    assert res4["summary"]["length"] == 6


def test_random_text_token_probabilities():
    from distributions import patterned

    res = patterned("random_text", alphabet="A, C", probs="1, 0",
                    length_min=20, length_max=20, count=5, seed=42)
    for s in (r[0] for r in res["preview"]["rows"]):
        assert set(s) == {"A"}
    with pytest.raises(ValueError):
        patterned("random_text", alphabet="A, C", probs="0.5",
                  length_min=5, length_max=5, count=2)


def test_random_text_variable_length_and_no_repeat():
    from distributions import patterned

    res = patterned("random_text", alphabet="A, C", length_min=5, length_max=9,
                    count=50, seed=42)
    lengths = {len(r[0]) for r in res["preview"]["rows"]}
    assert 5 <= min(lengths) and max(lengths) <= 9

    res = patterned("random_text", alphabet="A, C", length_min=40, length_max=40,
                    count=10, no_repeat=True, seed=42)
    for s in (r[0] for r in res["preview"]["rows"]):
        assert "AA" not in s and "CC" not in s


def test_random_text_columns_and_unique():
    from distributions import patterned

    res = patterned("random_text", alphabet="A, C", length_min=8, length_max=8,
                    count=6, cols=2, seed=42)
    assert res["summary"]["cols"] == 2
    assert res["preview"]["columns"] == ["C1", "C2"]
    assert res["csv"].splitlines()[0] == "C1,C2"

    res = patterned("random_text", alphabet="A, C", length_min=3, length_max=3,
                    count=6, unique=True, seed=42)
    seqs = [r[0] for r in res["preview"]["rows"]]
    assert len(set(seqs)) == 6


def test_random_text_gc_and_formatting():
    from distributions import patterned

    res = patterned("random_text", alphabet="ATCG", length_min=60, length_max=60,
                    count=5, gc_target=1.0, seed=42)
    for s in (r[0] for r in res["preview"]["rows"]):
        assert set(s) <= {"G", "C"}

    res = patterned("random_text", alphabet="atcg", length_min=4, length_max=4,
                    count=2, case="upper", separator=2, prefix="ID-",
                    suffix="-X", seed=42)
    s = res["preview"]["rows"][0][0]
    assert s.startswith("ID-") and s.endswith("-X")
    core = s[3:-2]
    assert core == core.upper()
    assert " " in core and len(core.replace(" ", "")) == 4

    res = patterned("random_text", alphabet="ATCG", length_min=8, length_max=8,
                    count=4, seed=42)
    comp = res["composition"]
    assert comp["tokens"] == ["A", "T", "C", "G"]
    assert sum(comp["observed"]) == 32
    assert sum(comp["expected"]) == pytest.approx(32, abs=0.01)
    assert res["composition_figure"]["data"]


def test_fit_distributions():
    from distributions import fit_distributions

    rng = np.random.default_rng(42)
    data = rng.normal(10.0, 2.0, 500).tolist()
    res = fit_distributions(data)
    assert res["n"] == 500
    ranked = res["results"]
    assert ranked[0]["id"] in ("normal", "laplace", "logistic")
    assert "ad" in ranked[0] and "ks" in ranked[0] and "ks_p" in ranked[0]
    assert "figure" in ranked[0]
    assert "params" in ranked[0]
    # exponential data should rank exponential highly
    exp_data = rng.exponential(1.0, 500).tolist()
    res2 = fit_distributions(exp_data, candidates=["exponential", "normal"])
    assert res2["results"][0]["id"] == "exponential"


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
    c = clt_sim("Exponential", {}, n=10, reps=500, bins=20, seed=None)
    assert a["metrics"] == b["metrics"]
    assert c["metrics"]
    assert a["metrics"] != c["metrics"]  # None seed resamples


def test_overlay_runs_for_all_pairs():
    dists = [d["name"] for d in catalog()["overlay"]["dists"]]
    for d1 in dists[:3]:
        for d2 in dists[3:6]:
            res = overlay(d1, {}, d2, {})
            assert "figure" in res
            json.dumps(res)


def test_sampling_simulator_runs():
    for entry in catalog()["sampling"]["dists"]:
        res = sampling(
            entry["name"], n=200, bins=20, seed=42,
            params={p["name"]: p["default"] for p in entry["params"]},
        )
        assert "figure" in res
        assert len(res["metrics"]) == 3


def test_random_data_generator():
    res = generate("Normal", {}, rows=100, cols=2, seed=42)
    assert len(res["preview"]["rows"]) == 100
    assert len(res["describe"]) == 2
    assert res["describe"][0]["count"] == 100
    assert "p25" in res["describe"][0] and "p75" in res["describe"][0]
    assert "figure" in res
    assert "csv" not in res, "CSV must not be part of the plot payload"
    assert res["syntax"].startswith("RV.NORMAL")


def test_random_data_generator_integers_and_clamp():
    res = generate("Normal", {"mu": 3.0, "sigma": 0.3}, rows=50, cols=1, seed=42,
                   force_int=True, clamp_min=0, clamp_max=2)
    values = [row[0] for row in res["preview"]["rows"]]
    assert all(isinstance(v, int) for v in values)
    assert all(0 <= v <= 2 for v in values)


def test_rdg_seed_control():
    a = generate("Gamma", {}, rows=50, cols=1, seed=123)
    b = generate("Gamma", {}, rows=50, cols=1, seed=123)
    c = generate("Gamma", {}, rows=50, cols=1, seed=None)
    assert a["preview"]["rows"] == b["preview"]["rows"]
    assert c["preview"]["rows"]


def test_generate_csv_matches_preview_shape():
    from distributions import generate_csv

    csv_text = generate_csv("Binomial", {"n": 10, "p": 0.5}, rows=25, cols=2, seed=42)
    lines = csv_text.splitlines()
    assert lines[0] == "C1,C2"
    assert len(lines) == 26


def test_generate_validation():
    with pytest.raises(ValueError):
        generate("Normal", {}, rows=10, cols=10, clamp_min=5, clamp_max=0)
    with pytest.raises(ValueError):
        generate("Normal", {}, rows=10, cols=10, round_decimals=2, force_int=True)
    with pytest.raises(ValueError):
        generate("Poisson", {}, rows=10, cols=1, force_int=True)
    with pytest.raises(ValueError):
        generate("Normal", {}, rows=1000, cols=1000)


def test_param_edge_cases_do_not_crash():
    """Sliders allow invalid (a, b) pairs — the engine must clamp, not 500."""
    import json

    res = plot_distribution("discrete_uniform", {"a": 20, "b": 1})
    json.dumps(res)
    assert res["figure"]["data"]

    res = plot_distribution("uniform_cont", {"a": 10.0, "b": -9.5})
    json.dumps(res)

    res = overlay("Uniform", {"a": 5.0, "b": -4.0}, "Normal", {})
    json.dumps(res)

    res = clt_sim("Uniform", {"a": 10.0, "b": -9.0}, n=5, reps=100, bins=10)
    json.dumps(res)

    res = generate("Hypergeometric", {"N": 10, "K": 5000, "n": 1000},
                   rows=20, cols=1, seed=42)
    assert res["preview"]["rows"]
