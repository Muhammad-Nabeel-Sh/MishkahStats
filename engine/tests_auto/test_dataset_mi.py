"""Multiple imputation as a dataset state: impute once, then every analysis runs on
each imputation and is pooled (``prep_multiple_imputation``, ``case_state``, ``mi_pool``)."""

import numpy as np
import pandas as pd
import pytest
from scipy import stats

import mi_pool
import r_bridge
from analyzer import analyze
from datasets import DatasetManager

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


@pytest.fixture()
def imputed(tmp_path):
    rng = np.random.default_rng(8)
    n = 120
    x = rng.normal(0, 1, n)
    df = pd.DataFrame({"x": x, "y": 2 + x + rng.normal(0, 1, n), "post": 0.0,
                       "g": np.where(rng.random(n) < 0.5, "a", "b")})
    df["post"] = df.y + 0.5 + rng.normal(0, 0.5, n)
    df.loc[rng.choice(n, 30, replace=False), "x"] = np.nan
    df.loc[rng.choice(n, 15, replace=False), "post"] = np.nan
    csv = tmp_path / "d.csv"
    df.to_csv(csv, index=False)
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    ds = manager.import_file(csv.read_bytes(), "d.csv")["id"]
    res = analyze("prep_multiple_imputation", ds, {"variables": ["x", "y", "post", "g"], "m": 5, "seed": 3}, manager)
    assert res.get("title") != "Error", res
    target = next(d["id"] for d in manager.list_datasets() if str(d["id"]).endswith("_imputed"))
    return manager, ds, target


def test_the_new_dataset_stacks_m_completed_copies(imputed):
    manager, ds, target = imputed
    orig, stacked = manager.get_df(ds), manager.get_df(target)
    assert len(stacked) == 5 * len(orig)
    assert sorted(stacked["Imputation_"].unique()) == [1, 2, 3, 4, 5]
    assert not stacked[["x", "post"]].isna().any().any()
    # Observed values are kept.
    first = stacked[stacked.Imputation_ == 1].reset_index(drop=True)
    obs = orig.x.notna()
    np.testing.assert_allclose(first.x[obs], orig.x[obs])
    assert manager.get_state(target, "imputation") == "Imputation_"


def test_paired_t_is_pooled_by_rubins_rules(imputed):
    manager, _, target = imputed
    stacked = manager.get_df(target)
    out = analyze("paired_ttest", target, {"dv1": "post", "dv2": "y"}, manager)
    assert out.get("mi_pooled", {}).get("m") == 5
    q, u = [], []
    for i in range(1, 6):
        d = stacked[stacked.Imputation_ == i]
        diff = (d.post - d.y).to_numpy()
        q.append(diff.mean())
        u.append(diff.var(ddof=1) / len(diff))
    r = mi_pool.rubin(np.array(q), np.array(u), len(stacked) / 5 - 1)
    table = next(b for b in out["blocks"] if str(b.get("title", "")).startswith("Paired Samples Test"))
    rows = {row[0]: row[1] for row in table["data"]}
    assert float(rows["Mean difference"]) == pytest.approx(r["est"], rel=1e-5)
    assert float(rows["SE of differences"]) == pytest.approx(r["se"], rel=1e-5)
    assert float(rows["t"]) == pytest.approx(r["est"] / r["se"], rel=1e-5)
    assert float(rows["p-value"]) == pytest.approx(2 * stats.t.sf(abs(r["est"] / r["se"]), r["df"]), rel=1e-3)


def test_rubin_matches_the_textbook_formulas():
    q = np.array([1.0, 1.2, 0.9, 1.1])
    u = np.array([0.04, 0.05, 0.045, 0.05])
    r = mi_pool.rubin(q, u)
    b = q.var(ddof=1)
    t = u.mean() + (1 + 1 / 4) * b
    lam = (1 + 1 / 4) * b / t
    assert r["est"] == pytest.approx(q.mean())
    assert r["se"] == pytest.approx(np.sqrt(t))
    assert r["df"] == pytest.approx(3 / lam ** 2)


def test_tables_without_a_standard_error_show_median_and_range(imputed):
    manager, _, target = imputed
    out = analyze("pearson_correlation", target, {"x_col": "x", "y_col": "y"}, manager)
    titles = [str(b.get("title")) for b in out["blocks"] if b.get("type") == "table"]
    assert any("median and range over 5 imputations" in t for t in titles)
    text = " ".join(str(b.get("footnote", "")) for b in out["blocks"] if b.get("type") == "table")
    assert "Eekhout" in text


def test_the_imputation_number_cannot_be_analysed(imputed):
    manager, _, target = imputed
    out = analyze("one_sample_ttest", target, {"dv": "Imputation_"}, manager)
    assert out.get("title") == "Error" or "numbers the imputations" in str(out)
