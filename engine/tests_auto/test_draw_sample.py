"""Draw a Sample: simple, stratified, systematic and cluster designs (sampling.draw_sample).

Probabilities and weights are the textbook ones (Cochran 1977, ch. 2, 5, 8, 9); the
stratified estimator is also checked against Complex Samples (R survey) on the output.
"""

import json

import numpy as np
import pandas as pd
import pytest

import r_bridge
import sampling
from analyzer import TEST_REGISTRY, analyze
from datasets import DatasetManager


def _frame(n=50):
    rng = np.random.default_rng(1)
    return pd.DataFrame({"id": np.arange(n), "y": rng.normal(10, 3, n)})


def _strata_frame(sizes=(20, 30, 50)):
    rng = np.random.default_rng(2)
    rows = []
    for h, size in enumerate(sizes):
        for i in range(size):
            rows.append((f"s{h}", float(rng.normal(10 + 5 * h, 2))))
    return pd.DataFrame(rows, columns=["g", "y"])


def test_srs_size_weights_and_seed():
    df = _frame(50)
    out, summary = sampling.draw_sample(df, method="simple", n=10, seed=7)
    assert len(out) == 10 and summary["sample_n"] == 10 and summary["frame_n"] == 50
    assert (out["sample_prob"] == 0.2).all()
    assert out["sample_weight"].sum() == pytest.approx(50)
    assert (out["sample_population"] == 50).all()
    assert out["id"].is_unique
    again, _ = sampling.draw_sample(df, method="simple", n=10, seed=7)
    assert list(again["id"]) == list(out["id"])
    other, _ = sampling.draw_sample(df, method="simple", n=10, seed=8)
    assert list(other["id"]) != list(out["id"])


def test_fraction_gives_the_rounded_size():
    out, _ = sampling.draw_sample(_frame(50), method="simple", fraction=0.3, seed=1)
    assert len(out) == 15


def test_stratified_proportional_allocation():
    df = _strata_frame((20, 30, 50))
    out, summary = sampling.draw_sample(df, method="stratified", strata="g", n=10, seed=3)
    assert out.groupby("sample_stratum").size().to_dict() == {"s0": 2, "s1": 3, "s2": 5}
    assert np.allclose(out["sample_prob"], 0.1)
    for h, size in zip(("s0", "s1", "s2"), (20, 30, 50)):
        sub = out[out.sample_stratum == h]
        assert sub["sample_weight"].sum() == pytest.approx(size)
        assert (sub["sample_population"] == size).all()
    assert summary["per_group"] == [("s0", 20, 2), ("s1", 30, 3), ("s2", 50, 5)]


def test_proportional_allocation_uses_largest_remainders_to_total_n():
    df = _strata_frame((33, 33, 34))
    out, _ = sampling.draw_sample(df, method="stratified", strata="g", n=10, seed=3)
    sizes = out.groupby("sample_stratum").size()
    assert sizes.sum() == 10 and sorted(sizes) == [3, 3, 4]
    assert sizes["s2"] == 4  # the largest remainder (3.4) takes the extra case


def test_stratified_equal_too_large_names_stratum():
    df = _strata_frame((10, 30, 50))
    with pytest.raises(ValueError, match="s0"):
        sampling.draw_sample(df, method="stratified", strata="g", allocation="equal",
                             n_per_stratum=15, seed=1)


def test_stratified_equal_and_fixed_take_n_per_stratum():
    df = _strata_frame((20, 30, 50))
    for allocation in ("equal", "fixed"):
        out, _ = sampling.draw_sample(df, method="stratified", strata="g", allocation=allocation,
                                      n_per_stratum=6, seed=1)
        assert set(out.groupby("sample_stratum").size()) == {6}
    probs = out.groupby("sample_stratum")["sample_prob"].first()
    assert probs["s0"] == pytest.approx(6 / 20) and probs["s2"] == pytest.approx(6 / 50)


def test_stratum_rounded_to_zero_cases_is_an_error_naming_it():
    df = _strata_frame((2, 98))
    with pytest.raises(ValueError, match="s0"):
        sampling.draw_sample(df, method="stratified", strata="g", n=10, seed=1)


def test_systematic_interval():
    df = pd.DataFrame({"id": np.arange(103), "y": np.arange(103.0)})
    out, summary = sampling.draw_sample(df, method="systematic", interval=10, seed=5)
    assert len(out) in (10, 11)
    assert (out["sample_prob"] == 0.1).all()
    assert abs(out["sample_weight"].sum() - 103) <= 10
    assert set(np.diff(out["id"].to_numpy())) == {10}
    assert out["id"].iloc[0] < 10
    assert summary["sample_n"] == len(out)


def test_cluster_takes_whole_clusters():
    rng = np.random.default_rng(4)
    df = pd.DataFrame({"school": np.repeat([f"c{i}" for i in range(8)], rng.integers(3, 9, 8))})
    df["y"] = rng.normal(size=len(df))
    out, summary = sampling.draw_sample(df, method="cluster", cluster="school", n_clusters=3, seed=9)
    chosen = set(out["sample_cluster"])
    assert len(chosen) == 3
    for c in chosen:
        assert (out["school"] == c).sum() == (df["school"] == c).sum()
    assert len(out) == sum((df["school"] == c).sum() for c in chosen)
    assert (out["sample_prob"] == 3 / 8).all() and (out["sample_population"] == 8).all()
    assert np.allclose(out["sample_weight"], 8 / 3)
    assert len(summary["per_group"]) == 3


def test_with_replacement_weights_sum_to_N():
    out, summary = sampling.draw_sample(_frame(50), method="simple", n=80, replace=True, seed=2)
    assert len(out) == 80
    assert out["sample_weight"].sum() == pytest.approx(50)
    assert np.allclose(out["sample_prob"], 80 / 50)
    assert out["id"].duplicated().any()


def test_without_replacement_cannot_exceed_the_frame():
    with pytest.raises(ValueError, match="50"):
        sampling.draw_sample(_frame(50), method="simple", n=60, seed=1)


def test_missing_strata_rows_excluded_and_counted():
    df = _strata_frame((20, 30, 50))
    df.loc[[0, 25], "g"] = None
    out, summary = sampling.draw_sample(df, method="stratified", strata="g", n=10, seed=1)
    assert summary["excluded_missing"] == 2 and summary["frame_n"] == 98
    assert out["sample_stratum"].notna().all()


def test_existing_output_column_is_an_error():
    df = _frame(20)
    df["sample_weight"] = 1.0
    with pytest.raises(ValueError, match="sample_weight"):
        sampling.draw_sample(df, method="simple", n=5, seed=1)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")
def test_estimator_reference_cochran():
    """Sum(w*y) is the stratified estimator Sum_h N_h * ybar_h (Cochran 1977, eq. 5.1);
    Complex Samples (R survey) on the same rows must give the same total."""
    df = _strata_frame((20, 30, 50))
    out, _ = sampling.draw_sample(df, method="stratified", strata="g", n=20, seed=11)
    by_hand = sum(int(g.sample_population.iloc[0]) * g.y.mean() for _, g in out.groupby("sample_stratum"))
    assert (out["sample_weight"] * out["y"]).sum() == pytest.approx(by_hand, rel=1e-9)

    res = TEST_REGISTRY["r_complex_samples"]["run"](
        df=out, dataset_id="d", weight="sample_weight", strata="sample_stratum",
        fpc="sample_population", variables=["y"])
    block = next(b for b in res["blocks"] if str(b.get("title", "")).startswith("Weighted Means and Totals"))
    assert block["data"][0][5] == pytest.approx(by_hand, rel=1e-9)


def test_prep_draw_sample_registers_new_dataset(tmp_path):
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    df = _strata_frame((20, 30, 50))
    ds = manager.register_dataframe(df, "pop")
    before = manager.get_df(ds).copy()
    res = analyze("prep_draw_sample", ds, {"method": "stratified", "n": 10, "strata": "g", "seed": 4}, manager)
    assert res.get("title") != "Error", res
    assert "sample" in json.dumps(res["blocks"]) and "seed 4" in json.dumps(res["blocks"][0])
    new = next(d["id"] for d in manager.list_datasets() if str(d["id"]).endswith("_sample"))
    assert new != ds
    sample = manager.get_df(new)
    assert len(sample) == 10
    assert {"sample_prob", "sample_weight", "sample_population", "sample_stratum"} <= set(sample.columns)
    pd.testing.assert_frame_equal(manager.get_df(ds), before)
    assert "Complex Samples" in json.dumps(res["blocks"])


def test_prep_draw_sample_records_a_drawn_seed(tmp_path):
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    ds = manager.register_dataframe(_frame(40), "pop")
    res = analyze("prep_draw_sample", ds, {"method": "simple", "n": 5, "seed": ""}, manager)
    seed = res["provenance"]["seed"]
    assert isinstance(seed, int) and 0 <= seed < 2**31
    assert str(seed) in json.dumps(res["blocks"])
    # the recorded seed reproduces the draw
    first = manager.get_df(next(d["id"] for d in manager.list_datasets() if str(d["id"]).endswith("_sample")))
    again, _ = sampling.draw_sample(manager.get_df(ds), method="simple", n=5, seed=seed)
    assert list(first["id"]) == list(again["id"])


def test_prep_missing_stratum_variable_is_a_clear_error(tmp_path):
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    ds = manager.register_dataframe(_frame(40), "pop")
    res = analyze("prep_draw_sample", ds, {"method": "stratified", "n": 5, "seed": 1}, manager)
    assert res["title"] == "Error" and "strat" in res["blocks"][0]["content"].lower()


def test_systematic_with_a_sample_size_validates_it():
    df = pd.DataFrame({"id": np.arange(100)})
    out, _ = sampling.draw_sample(df, method="systematic", n=10, seed=1)
    assert len(out) == 10 and (out["sample_prob"] == 0.1).all()
    for bad in (0, -5, 101):
        with pytest.raises(ValueError, match="sample size"):
            sampling.draw_sample(df, method="systematic", n=bad, seed=1)


def test_replaying_the_logged_params_redraws_the_same_sample(tmp_path):
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    ds = manager.register_dataframe(_frame(60), "pop")
    analyze("prep_draw_sample", ds, {"method": "simple", "n": 8, "seed": "", "new_dataset_name": "first"}, manager)
    logged = json.loads(manager.conn.execute(
        "SELECT params_json FROM run_history WHERE ref = 'prep_draw_sample'").fetchone()[0])
    assert isinstance(logged["seed"], int)
    logged["new_dataset_name"] = "second"
    analyze("prep_draw_sample", ds, logged, manager)
    assert list(manager.get_df("first")["id"]) == list(manager.get_df("second")["id"])


def test_note_gives_no_population_for_a_with_replacement_sample(tmp_path):
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    ds = manager.register_dataframe(_frame(40), "pop")
    with_r = analyze("prep_draw_sample", ds, {"method": "simple", "n": 60, "replace": True, "seed": 1}, manager)
    note = with_r["blocks"][-1]["content"]
    assert "sample_weight" in note and "sample_population`" not in note and "no population" in note
    plain = analyze("prep_draw_sample", ds, {"method": "simple", "n": 5, "seed": 1}, manager)
    text = plain["blocks"][-1]["content"]
    assert "sample_population" in text and "sample_stratum" not in text and "sample_cluster" not in text


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")
def test_complex_samples_on_a_with_replacement_sample_with_the_recommended_roles():
    df = _frame(50)
    out, _ = sampling.draw_sample(df, method="simple", n=80, replace=True, seed=2)
    res = TEST_REGISTRY["r_complex_samples"]["run"](df=out, dataset_id="d", weight="sample_weight", variables=["y"])
    assert res["title"] != "Error", res
    block = next(b for b in res["blocks"] if str(b.get("title", "")).startswith("Weighted Means and Totals"))
    assert block["data"][0][5] == pytest.approx((out["sample_weight"] * out["y"]).sum(), rel=1e-9)


@pytest.mark.parametrize("method", ["simple", "systematic", "cluster"])
def test_strata_with_another_method_is_an_error(method):
    df = pd.DataFrame({"g": list("ab") * 20, "c": list(range(10)) * 4})
    kw = dict(cluster="c", n_clusters=2) if method == "cluster" else dict(n=5)
    with pytest.raises(ValueError) as e:
        sampling.draw_sample(df, method=method, strata="g", seed=1, **kw)
    msg = str(e.value)
    assert "'g'" in msg and "Stratified" in msg and "clear Strata" in msg


@pytest.mark.parametrize("method", ["simple", "stratified", "systematic"])
def test_cluster_with_another_method_is_an_error(method):
    df = pd.DataFrame({"g": list("ab") * 20, "c": list(range(10)) * 4})
    kw = dict(strata="g", n=6) if method == "stratified" else dict(n=5)
    with pytest.raises(ValueError) as e:
        sampling.draw_sample(df, method=method, cluster="c", seed=1, **kw)
    msg = str(e.value)
    assert "'c'" in msg and "Cluster" in msg and "clear Cluster" in msg


def test_prep_strata_with_simple_method_creates_no_dataset(tmp_path):
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    ds = manager.register_dataframe(_strata_frame((20, 30, 50)), "pop")
    n_before = len(manager.list_datasets())
    res = analyze("prep_draw_sample", ds, {"method": "simple", "n": 10, "strata": "g", "seed": 1}, manager)
    assert res["title"] == "Error"
    assert "strata 'g'" in res["blocks"][0]["content"] and "Simple random" in res["blocks"][0]["content"]
    assert len(manager.list_datasets()) == n_before


# --- what the sample keeps, and the dataset's case settings ------------------

def _annotated(tmp_path):
    """A dataset with labels, types, user-missing codes and a multiple-response set."""
    import mr_sets

    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    n = 60
    df = pd.DataFrame({"id": np.arange(n), "sex": np.arange(n) % 2, "age": 20 + np.arange(n),
                       "w": np.arange(n) % 3 + 1, "q1": np.arange(n) % 2, "q2": (np.arange(n) // 2) % 2})
    ds = manager.register_dataframe(df, "pop")
    manager.update_variables(ds, [
        {"name": "sex", "label": "Sex at birth", "kind": "binary", "value_labels": {"0": "Male", "1": "Female"}},
        {"name": "age", "label": "Age in years", "kind": "discrete", "user_missing": [{"lo": 99, "hi": 99}]}])
    mr_sets.save(manager, ds, [{"name": "use", "label": "Use", "type": "dichotomy", "variables": ["q1", "q2"],
                                "counted_value": 1}])
    return manager, ds, df


def _drawn(manager, res):
    assert res["title"] != "Error", res["blocks"][0]
    return next(d["id"] for d in manager.list_datasets() if d["id"].endswith("_sample"))


def test_the_sample_keeps_the_variables_definitions_and_sets(tmp_path):
    import mr_sets

    manager, ds, _ = _annotated(tmp_path)
    new = _drawn(manager, analyze("prep_draw_sample", ds, {"method": "simple", "n": 20, "seed": 1}, manager))
    meta, source = manager.variable_metadata(new), manager.variable_metadata(ds)
    assert {c: meta[c] for c in source} == source
    assert meta["sex"]["value_labels"] == {"0": "Male", "1": "Female"} and meta["sex"]["kind"] == "binary"
    assert manager.user_missing(new) == manager.user_missing(ds) == {"age": [{"lo": 99, "hi": 99}]}
    assert mr_sets.load(manager, new) == mr_sets.load(manager, ds) != []


def test_select_cases_is_the_frame_and_is_not_applied_twice(tmp_path):
    manager, ds, df = _annotated(tmp_path)
    expr = "sex = 1 AND age < 60"
    manager.set_state(ds, "select", expr)
    chosen = df[(df.sex == 1) & (df.age < 60)]
    res = analyze("prep_draw_sample", ds, {"method": "simple", "n": 8, "seed": 3}, manager)
    new = _drawn(manager, res)
    sample = manager.get_df(new)
    assert set(sample["id"]) <= set(chosen["id"]) and len(sample) == 8
    assert (sample["sample_population"] == len(chosen)).all()
    assert sample["sample_weight"].sum() == pytest.approx(len(chosen))
    by_hand, _ = sampling.draw_sample(chosen, method="simple", n=8, seed=3)
    assert list(sample["id"]) == list(by_hand["id"])
    text = json.dumps(res["blocks"])
    assert expr in text and f"{len(chosen)} of the {len(df)}" in text
    table = next(b for b in res["blocks"] if b.get("title") == "Sample")
    assert dict(table["data"])["Cases in the frame"] == len(chosen)
    for key in ("select", "weight", "split", "imputation"):
        assert not manager.get_state(new, key)


def test_select_cases_that_keeps_nobody_or_is_broken_is_a_clear_error(tmp_path):
    manager, ds, _ = _annotated(tmp_path)
    for expr in ("age > 500", "nothere = 1"):
        manager.set_state(ds, "select", expr)
        res = analyze("prep_draw_sample", ds, {"method": "simple", "n": 8, "seed": 3}, manager)
        assert res["title"] == "Error" and "Select Cases" in res["blocks"][0]["content"]
    assert len([d for d in manager.list_datasets() if d["id"].endswith("_sample")]) == 0


def test_weight_and_split_file_are_reported_as_not_used(tmp_path):
    manager, ds, df = _annotated(tmp_path)
    manager.set_state(ds, "weight", "w")
    manager.set_state(ds, "split", "sex")
    res = analyze("prep_draw_sample", ds, {"method": "simple", "n": 8, "seed": 3}, manager)
    by_hand, _ = sampling.draw_sample(df, method="simple", n=8, seed=3)
    assert list(manager.get_df(_drawn(manager, res))["id"]) == list(by_hand["id"])
    said = " ".join(str(b.get("content")) for b in res["blocks"] if b["type"] == "warning")
    assert "Weight Cases by w" in said and "Split File by sex" in said and "not used" in said


@pytest.mark.parametrize("marked", [True, False])
def test_an_imputed_dataset_is_refused(tmp_path, marked):
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    df = pd.concat([_frame(20).assign(Imputation_=i) for i in (1, 2, 3)], ignore_index=True)
    ds = manager.register_dataframe(df, "imp")
    if marked:
        manager.set_state(ds, "imputation", "Imputation_")
    res = analyze("prep_draw_sample", ds, {"method": "simple", "n": 8, "seed": 3}, manager)
    assert res["title"] == "Error" and "imputed" in res["blocks"][0]["content"]
    assert len([d for d in manager.list_datasets() if d["id"].endswith("_sample")]) == 0
