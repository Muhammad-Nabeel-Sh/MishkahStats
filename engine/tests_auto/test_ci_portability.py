"""Results that used to differ between Windows, Linux and macOS (first CI run on all three)."""

import numpy as np
import pandas as pd
import pytest

import r_bridge
from analyzer import TEST_REGISTRY
from datasets import DatasetManager


def test_sorting_keeps_tied_rows_in_their_order(tmp_path):
    manager = DatasetManager(data_dir=str(tmp_path))
    n = 5000
    did = manager.register_dataframe(pd.DataFrame({"id": range(n), "y": [i % 3 for i in range(n)]}), "d")
    res = TEST_REGISTRY["prep_sort"]["run"](manager, did, columns=["y"], direction="desc")
    assert res.get("title") != "Error", res
    out = manager.get_df(did)
    assert out.y.tolist() == sorted(out.y.tolist(), reverse=True)
    for value in (2, 1, 0):
        ids = out.loc[out.y == value, "id"].tolist()
        assert ids == sorted(ids)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")
def test_negative_binomial_without_overdispersion_is_the_poisson_fit():
    # Underdispersed counts: theta's estimate is infinite, which glm.nb used to fail on.
    rng = np.random.default_rng(1)
    x = rng.normal(0, 1, 90)
    df = pd.DataFrame({"x": x, "cnt": rng.binomial(4, 1 / (1 + np.exp(-0.3 * x)))})
    nb = TEST_REGISTRY["negative_binomial_regression"]["run"](df=df, dataset_id="d", dv="cnt", predictor="x")
    assert nb["title"] != "Error", nb["blocks"][0].get("content")
    rows = dict((r[0], r[1]) for r in nb["blocks"][0]["data"])
    pois = TEST_REGISTRY["poisson_regression"]["run"](df=df, dataset_id="d", dv="cnt", predictor="x")
    beta = next(r[1] for r in pois["blocks"][0]["data"] if str(r[0]).startswith("β₁"))
    assert float(rows["β₁ (x)"]) == pytest.approx(float(beta), rel=1e-9)
    assert float(rows["α (dispersion)"]) == 0.0
