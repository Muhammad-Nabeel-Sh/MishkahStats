"""Tests for the Phase R7 Trial Design calculator (R: gsDesign/pmsampsize/WebPower).

Skipped when the bundled R runtime (or the R7 packages) is unavailable, so the
default CI job stays green.
"""

import pytest

import r_bridge


def _has(action: str) -> bool:
    if not r_bridge.r_available():
        return False
    try:
        actions = r_bridge.run_r("actions", {}, timeout=60).get("actions", [])
    except Exception:
        return False
    return action in actions


requires_r = pytest.mark.skipif(
    not _has("gs_design"),
    reason="bundled R runtime with trial-design actions is required",
)


@requires_r
def test_group_sequential_design():
    r = r_bridge.run_r("gs_design", {
        "k": 3, "alpha": 0.025, "beta": 0.1, "sided": 1,
        "effect": 0.2, "spending": "OF",
    }, timeout=120)
    assert r["k"] == 3
    bounds = [float(x) for x in r["bounds"]]
    # O'Brien-Fleming boundaries decrease across looks.
    assert bounds[0] > bounds[1] > bounds[2]
    # The cumulative alpha spent at the final look equals the level.
    assert abs(float(r["alpha_spent"][-1]) - 0.025) < 1e-6
    assert float(r["max_n"]) > float(r["fixed_n"]) > 0
    assert float(r["inflation"]) >= 1.0


@requires_r
def test_prediction_model_sample_size():
    r = r_bridge.run_r("pmsampsize", {
        "type": "b", "csrsquared": 0.288, "parameters": 24, "prevalence": 0.174,
    }, timeout=120)
    assert float(r["sample_size"]) > 0
    assert float(r["events"]) > 0
    assert int(r["parameters"]) == 24


@requires_r
def test_cluster_power():
    r = r_bridge.run_r("crt_power", {
        "solve_for": "power", "n_clusters": 20, "cluster_size": 10,
        "effect": 0.25, "icc": 0.05, "alpha": 0.05,
    }, timeout=120)
    assert 0 < float(r["power"]) < 1
    assert float(r["design_effect"]) == pytest.approx(1 + 9 * 0.05)


@requires_r
def test_trial_design_calculator_builds_blocks():
    import calculators

    assert "trial_design" in [c["id"] for c in calculators.list_calculators()]

    gs = calculators.calculate("trial_design", {
        "method": "group_sequential", "alpha": 0.025, "power": 0.9,
        "sided": "1", "effect": 0.2, "k": 3, "spending": "OF",
    })
    types = [b.get("type") for b in gs["blocks"]]
    assert "table" in types and "figure" in types

    crt = calculators.calculate("trial_design", {
        "method": "cluster_rct", "solve_for": "power", "n_clusters": 20,
        "cluster_size": 10, "effect": 0.25, "icc": 0.05, "alpha": 0.05,
    })
    assert crt["blocks"][0]["type"] == "table"


@requires_r
def test_stepped_wedge_power():
    r = r_bridge.run_r("stepped_wedge", {
        "K": 8, "family": "binomial", "type": "cross-sectional",
        "meanresponse_start": 0.3, "effect": 0.5, "typeIerror": 0.05,
    }, timeout=180)
    assert 0 <= float(r["power"]) <= 1
    assert int(r["periods"]) == 9


@requires_r
def test_sem_and_mediation_power():
    sem = r_bridge.run_r("sem_power", {
        "solve_for": "power", "n": 200, "df": 20, "rmsea0": 0.05,
        "rmsea1": 0.08, "type": "close", "alpha": 0.05,
    }, timeout=120)
    assert 0 <= float(sem["power"]) <= 1

    med = r_bridge.run_r("mediation_power", {
        "solve_for": "n", "power": 0.8, "a": 0.5, "b": 0.5, "alpha": 0.05,
    }, timeout=120)
    assert int(med["n"]) > 0
    assert float(med["indirect_effect"]) == pytest.approx(0.25)


@requires_r
def test_mixed_model_simulation_power():
    r = r_bridge.run_r("mixed_power", {
        "n_clusters": 25, "cluster_size": 8, "effect": 0.3, "icc": 0.2,
        "family": "gaussian", "nsim": 20, "alpha": 0.05, "seed": 1,
    }, timeout=300)
    assert 0 <= float(r["power"]) <= 1
    assert int(r["nsim"]) == 20


def test_trial_design_all_methods_present():
    from calculators.trial_design import SPEC

    expected = {
        "group_sequential", "prediction_model", "cluster_rct",
        "stepped_wedge", "mixed_power", "sem_power", "mediation_power",
    }
    assert expected <= set(SPEC["methods"])


def test_trial_design_spec_is_well_formed():
    from calculators.trial_design import SPEC

    assert "methods" in SPEC and SPEC["methods"]
    for method, m in SPEC["methods"].items():
        assert m.get("action"), method
        assert m.get("params"), method
        for p in m["params"]:
            assert p.get("name") and p.get("label")
            assert p.get("kind") in ("number", "select")
