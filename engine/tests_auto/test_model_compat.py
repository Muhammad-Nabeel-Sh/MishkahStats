"""Compatibility mode (model_compat.py): another package's defaults in the model builder.

Each preset must give exactly the result of choosing its settings by hand, and
say which settings it changed.
"""

import numpy as np
import pandas as pd
import pytest

import model_compat
import r_bridge
from analyzer import TEST_REGISTRY

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _run(test_id, df, **params):
    return TEST_REGISTRY[test_id]["run"](df=df, dataset_id="d", **params)


def _data(seed=12):
    rng = np.random.default_rng(seed)
    n = 240
    a = rng.choice(["a1", "a2", "a3"], n)
    b = rng.choice(["b1", "b2"], n, p=[0.35, 0.65])
    x = rng.normal(0, 1, n)
    eta = 0.4 * (a == "a2") - 0.5 * (a == "a3") + 0.6 * (b == "b2") + 0.3 * x
    y = 5 + eta + rng.normal(0, 1, n)
    t = rng.exponential(1 / np.exp(eta))
    t = np.round(t, 1) + 0.1  # ties, so Breslow and Efron differ
    return pd.DataFrame({"A": a, "B": b, "x": x, "y": y, "time": t, "event": (rng.random(n) < 0.8).astype(int),
                         "hit": (y > 5.3).astype(int), "id": np.repeat(np.arange(60), 4)})


def _numbers(res):
    """Every numeric cell of every table, for comparing two results."""
    out = []
    for b in res["blocks"]:
        for row in b.get("data") or []:
            out.extend(float(v) for v in row if isinstance(v, (int, float)) and not isinstance(v, bool))
    return out


CASES = [
    ("r_linear_model", "linear", dict(dv="y", factors=["A", "B"], covariates=["x"])),
    ("r_generalized_linear_model", "glm", dict(dv="hit", factors=["A", "B"], covariates=["x"], family="binomial")),
    ("r_survival_model", "survival", dict(dv="time", status="event", factors=["A", "B"], covariates=["x"])),
    ("r_mixed_model", "mixed", dict(dv="y", factors=["A", "B"], covariates=["x"], groups=["id"])),
    ("r_gee_model", "gee", dict(dv="y", factors=["A", "B"], covariates=["x"], cluster="id")),
]


@pytest.mark.parametrize("test, dialog, params", CASES)
@pytest.mark.parametrize("system", ["spss", "sas", "stata", "r"])
def test_each_preset_equals_its_settings_chosen_by_hand(test, dialog, params, system):
    df = _data()
    preset = _run(test, df, compat=system, **params)
    assert preset["title"] != "Error", preset["blocks"][0].get("content")
    overrides, _ = model_compat.PRESETS[dialog][system]
    by_hand = _run(test, df, **params, **overrides)
    assert _numbers(preset) == pytest.approx(_numbers(by_hand), rel=1e-12, abs=1e-12)
    note = preset["blocks"][1]["content"]
    assert note.startswith(f"**Defaults of {model_compat.SYSTEMS[system]}.**")


def test_the_presets_really_differ_where_the_packages_do():
    df = _data()
    params = dict(dv="time", status="event", factors=["A", "B"], covariates=["x"], terms="A + B + x")
    spss = _run("r_survival_model", df, compat="spss", **params)
    r = _run("r_survival_model", df, compat="r", **params)
    assert "Tied event times: Breslow" in spss["blocks"][1]["content"]
    hr = lambda res: {row[0]: row[1] for row in next(b for b in res["blocks"] if b.get("title") == "Hazard Ratios")["data"]}
    assert set(hr(spss)) == {"A [a1]", "A [a2]", "B [b1]", "x"}  # last level is the reference, as in SPSS
    assert set(hr(r)) == {"A [a2]", "A [a3]", "B [b2]", "x"}
    assert hr(spss)["x"] != pytest.approx(hr(r)["x"], rel=1e-6)  # Breslow vs Efron


def test_sas_mixed_names_the_containment_df_it_cannot_give():
    res = _run("r_mixed_model", _data(), compat="sas", dv="y", factors=["A"], groups=["id"])
    assert "containment" in res["blocks"][1]["content"]


def test_glmm_presets_run():
    res = _run("r_generalized_mixed_model", _data(), compat="spss", dv="hit", factors=["A"], groups=["id"],
               family="binomial")
    assert "penalized quasi-likelihood" in res["blocks"][1]["content"]


def test_unknown_system_is_refused():
    res = _run("r_linear_model", _data(), compat="minitab", dv="y", factors=["A"])
    assert "unknown compatibility mode" in res["blocks"][0]["content"]


def test_app_defaults_add_no_note():
    res = _run("r_linear_model", _data(), dv="y", factors=["A"])
    assert not any("Defaults of" in str(b.get("content", "")) for b in res["blocks"])
