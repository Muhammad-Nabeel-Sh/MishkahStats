"""Variables to cases with several variable groups (SPSS VARSTOCASES).

The two-group case is checked against R: tidyr::pivot_longer with
names_to = c(".value", "index") is the independent reference.
"""

from __future__ import annotations

import os
import subprocess
import tempfile

import numpy as np
import pandas as pd
import pytest

import r_bridge
from datasets import DatasetManager
from reshape_groups import cases_from_groups
from tests.preparation import prep_pivot_longer

R_OK = r_bridge.r_available()
try:
    TIDYR = R_OK and "tidyr" in r_bridge.r_packages_installed()
except Exception:
    TIDYR = False

WIDE = pd.DataFrame({
    "id": [1, 2, 3],
    "a1": [1.0, 4.0, 7.0], "a2": [2.0, 5.0, 8.0], "a3": [3.0, 6.0, 9.0],
    "b1": [10.0, 40.0, 70.0], "b2": [20.0, 50.0, 80.0], "b3": [30.0, 60.0, 90.0],
})
GROUPS = [{"name": "a", "columns": ["a1", "a2", "a3"]},
          {"name": "b", "columns": ["b1", "b2", "b3"]}]


@pytest.fixture()
def manager(tmp_path):
    return DatasetManager(data_dir=str(tmp_path))


def _r_tidyr(df: pd.DataFrame) -> pd.DataFrame:
    d = tempfile.mkdtemp()
    csv = os.path.join(d, "wide.csv")
    out = os.path.join(d, "long.csv")
    df.to_csv(csv, index=False)
    script = os.path.join(d, "ref.R")
    with open(script, "w") as fh:
        fh.write(f"""
suppressMessages(library(tidyr))
w <- read.csv("{csv.replace(os.sep, '/')}")
l <- pivot_longer(w, cols = -id, names_to = c(".value", "index"),
                  names_pattern = "(.)(.)")
l$index <- as.integer(l$index)
l <- l[order(l$id, l$index), ]
write.csv(l, "{out.replace(os.sep, '/')}", row.names = FALSE)
""")
    r = subprocess.run([r_bridge.find_rscript(), "--vanilla", script], capture_output=True,
                       text=True, env=r_bridge._r_env(), timeout=120)
    assert r.returncode == 0, r.stderr[-500:]
    return pd.read_csv(out)


@pytest.mark.skipif(not TIDYR, reason="R/tidyr unavailable")
def test_two_groups_match_tidyr():
    ours = cases_from_groups(WIDE, GROUPS, index_name="index")
    ref = _r_tidyr(WIDE)
    assert list(ours.columns) == ["id", "index", "a", "b"]
    assert list(ref.columns) == ["id", "index", "a", "b"]
    ours = ours.sort_values(["id", "index"]).reset_index(drop=True)
    pd.testing.assert_frame_equal(ours.astype(float), ref.astype(float), check_dtype=False)


def test_row_order_is_case_by_case():
    out = cases_from_groups(WIDE, GROUPS)
    assert list(out["id"]) == [1, 1, 1, 2, 2, 2, 3, 3, 3]
    assert list(out["index"]) == [1, 2, 3] * 3
    assert list(out["a"][:4]) == [1.0, 2.0, 3.0, 4.0]


def test_unequal_group_sizes_error_names_group():
    groups = [{"name": "a", "columns": ["a1", "a2", "a3"]},
              {"name": "b", "columns": ["b1", "b2"]}]
    with pytest.raises(ValueError) as exc:
        cases_from_groups(WIDE, groups)
    assert "'b'" in str(exc.value)


def test_column_in_two_groups_error():
    groups = [{"name": "a", "columns": ["a1", "a2", "a3"]},
              {"name": "b", "columns": ["b1", "b2", "a3"]}]
    with pytest.raises(ValueError) as exc:
        cases_from_groups(WIDE, groups)
    msg = str(exc.value)
    assert "a3" in msg and "'a'" in msg and "'b'" in msg


def test_drop_empty_off_keeps_rows():
    df = WIDE.copy()
    df.loc[0, ["a3", "b3"]] = np.nan
    out = cases_from_groups(df, GROUPS, drop_empty=False)
    assert len(out) == 9


def test_drop_empty_on_drops_all_missing_rows():
    df = WIDE.copy()
    df.loc[0, ["a3", "b3"]] = np.nan      # case 1, index 3: both groups empty
    df.loc[1, ["a2"]] = np.nan            # case 2, index 2: only a empty, kept
    out = cases_from_groups(df, GROUPS, drop_empty=True)
    assert len(out) == 8
    assert not ((out["id"] == 1) & (out["index"] == 3)).any()
    assert ((out["id"] == 2) & (out["index"] == 2)).any()


def test_custom_index_name_and_no_fixed_columns():
    out = cases_from_groups(WIDE[["a1", "a2", "b1", "b2"]],
                            [{"name": "a", "columns": ["a1", "a2"]},
                             {"name": "b", "columns": ["b1", "b2"]}], index_name="wave")
    assert list(out.columns) == ["wave", "a", "b"]
    assert list(out["wave"]) == [1, 2] * 3


def test_name_clash_with_fixed_column_error():
    with pytest.raises(ValueError, match="id"):
        cases_from_groups(WIDE, GROUPS, index_name="id")


def _text(res):
    return " ".join(str(b.get("content", "")) for b in res["blocks"])


def test_step_replace_reports_counts_and_syntax(manager):
    df = WIDE.copy()
    df.loc[0, ["a3", "b3"]] = np.nan
    did = manager.register_dataframe(df, "wide")
    res = prep_pivot_longer(manager, did, groups=GROUPS, index_name="wave",
                            drop_empty=True, output="replace")
    text = _text(res)
    assert "3 case(s)" in text and "8 row(s)" in text and "1 row(s) dropped" in text
    assert "1..3" in text and "listed" in text
    out = manager.get_df(did)
    assert list(out.columns) == ["id", "wave", "a", "b"]
    log = manager.syntax_log(did)[-1]["syntax"]
    assert "a = a1 a2 a3" in log and "b = b1 b2 b3" in log
    assert "INDEX wave" in log and "DROP EMPTY" in log


def test_step_new_dataset_leaves_original(manager):
    did = manager.register_dataframe(WIDE.copy(), "wide")
    prep_pivot_longer(manager, did, groups=GROUPS, output="new", new_dataset_name="cases")
    assert list(manager.get_df(did).columns) == list(WIDE.columns)
    assert len(manager.get_df("cases")) == 9


def test_step_group_error_is_reported(manager):
    did = manager.register_dataframe(WIDE.copy(), "wide")
    res = prep_pivot_longer(manager, did, groups=[
        {"name": "a", "columns": ["a1", "a2", "a3"]},
        {"name": "b", "columns": ["b1"]}])
    assert "'b'" in _text(res)
    assert list(manager.get_df(did).columns) == list(WIDE.columns)


@pytest.mark.skipif(not TIDYR, reason="R/tidyr unavailable")
def test_single_group_path_unchanged(manager):
    wide = pd.DataFrame({"C1": [1.0, 2.0, 3.0], "C2": [10.0, 20.0, 30.0]})
    long = pd.DataFrame({"Values": [1.0, 2.0, 3.0, 10.0, 20.0, 30.0],
                         "Groups": ["C1", "C1", "C1", "C2", "C2", "C2"]})
    did = manager.register_dataframe(wide, "wide")
    res = prep_pivot_longer(manager, did, cols=["C1", "C2"], names_to="Groups",
                            values_to="Values", output="replace", groups=[])
    assert res["test_id"] == "prep_pivot_longer"
    pd.testing.assert_frame_equal(manager.get_df(did).reset_index(drop=True), long,
                                  check_dtype=False)


def test_neither_cols_nor_groups_keeps_today_error(manager):
    did = manager.register_dataframe(WIDE.copy(), "wide")
    res = prep_pivot_longer(manager, did, cols=[], groups=[])
    assert "Select at least one column to stack." in _text(res)


def test_registry_groups_option_and_cols_not_required():
    from analyzer import TEST_REGISTRY

    spec = TEST_REGISTRY["prep_pivot_longer"]["spec"]
    opt = {o["name"]: o for o in spec["options"]}
    assert opt["groups"]["kind"] == "variable_groups" and opt["groups"]["default"] == []
    assert opt["index_name"]["default"] == "index"
    assert opt["drop_empty"]["default"] is False
    cols = next(r for r in spec["roles"] if r["name"] == "cols")
    assert not cols.get("required")


# ---- fix round 1 ---------------------------------------------------------

def _mixed_date_df():
    return pd.DataFrame({
        "id": [1, 2],
        "d1": pd.to_datetime(["2024-01-01", "2024-02-01"]), "d2": [5.0, 6.0],
        "e1": [1.0, 2.0], "e2": [3.0, 4.0],
    })


def test_date_mixed_with_number_is_error_and_dataset_survives(manager):
    df = _mixed_date_df()
    did = manager.register_dataframe(df.copy(), "mixed")
    res = prep_pivot_longer(manager, did, output="replace", groups=[
        {"name": "x", "columns": ["d1", "d2"]}, {"name": "y", "columns": ["e1", "e2"]}])
    text = _text(res)
    assert "'x'" in text and "'d1'" in text and "'d2'" in text
    out = manager.get_df(did)
    assert list(out.columns) == list(df.columns) and len(out) == 2
    with pytest.raises(ValueError, match="d1"):
        cases_from_groups(df, [{"name": "x", "columns": ["d1", "d2"]},
                               {"name": "y", "columns": ["e1", "e2"]}])


def test_all_missing_column_fits_any_family():
    df = _mixed_date_df()
    df["d2"] = np.nan
    out = cases_from_groups(df, [{"name": "x", "columns": ["d1", "d2"]},
                                 {"name": "y", "columns": ["e1", "e2"]}])
    assert len(out) == 4


def test_number_and_text_stack_as_text_with_note(manager):
    df = pd.DataFrame({"id": [1, 2], "n1": [1.0, 2.5], "t2": ["x", "y"],
                       "m1": [1.0, 2.0], "m2": [3.0, 4.0]})
    did = manager.register_dataframe(df, "nt")
    res = prep_pivot_longer(manager, did, output="replace", groups=[
        {"name": "v", "columns": ["n1", "t2"]}, {"name": "m", "columns": ["m1", "m2"]}])
    text = _text(res)
    assert "'v'" in text and "stacked as text" in text and "n1" in text
    out = manager.get_df(did)
    assert list(out["v"]) == ["1", "x", "2.5", "y"]


def test_failed_replace_leaves_dataset_untouched(manager):
    did = manager.register_dataframe(WIDE.copy(), "wide")
    before = manager.meta(did)
    bad = pd.DataFrame({"x": pd.Series([1.0, pd.Timestamp("2024-01-01")], dtype=object)})
    with pytest.raises(Exception):
        manager.replace_dataframe(did, bad, log="boom")
    after = manager.meta(did)
    assert after == before
    assert len(manager.get_df(did)) == 3
    assert not [t for t in manager._table_names() if t.startswith("__replace")]


def _labelled(manager):
    likert = {"1": "No", "2": "Maybe", "3": "Yes"}
    other = {"1": "Low", "2": "High"}
    did = manager.register_dataframe(WIDE.copy(), "lab", extra={
        "id": {"label": "Subject id", "measure": "nominal"},
        "a1": {"value_labels": likert, "measure": "ordinal"},
        "a2": {"value_labels": likert, "measure": "ordinal"},
        "a3": {"value_labels": likert, "measure": "ordinal"},
        "b1": {"value_labels": likert}, "b2": {"value_labels": other},
        "b3": {"value_labels": likert},
    })
    return did, likert


def test_labels_carry_for_shared_and_drop_for_differing(manager):
    did, likert = _labelled(manager)
    res = prep_pivot_longer(manager, did, groups=GROUPS, output="replace")
    meta = {v["name"]: v for v in manager.meta(did)["variables"]}
    assert meta["id"]["label"] == "Subject id"
    assert meta["a"]["value_labels"] == likert and meta["a"]["measure"] == "ordinal"
    assert not meta["b"]["value_labels"]
    text = _text(res)
    assert "differed" in text and "'b'" in text


def test_labels_carry_to_new_dataset(manager):
    did, likert = _labelled(manager)
    prep_pivot_longer(manager, did, groups=GROUPS, output="new", new_dataset_name="lw")
    meta = {v["name"]: v for v in manager.meta("lw")["variables"]}
    assert meta["id"]["label"] == "Subject id" and meta["a"]["value_labels"] == likert


def test_user_missing_of_fixed_columns_kept(manager):
    did = manager.register_dataframe(WIDE.copy(), "um")
    manager._write_user_missing(did, {"id": [{"value": 99}], "a1": [{"value": 98}]})
    prep_pivot_longer(manager, did, groups=GROUPS, output="replace")
    assert manager.user_missing(did) == {"id": [{"value": 99}]}


def test_syntax_uses_stripped_group_name(manager):
    did = manager.register_dataframe(WIDE.copy(), "sp")
    prep_pivot_longer(manager, did, output="replace", groups=[
        {"name": " a ", "columns": ["a1", "a2", "a3"]},
        {"name": "b", "columns": ["b1", "b2", "b3"]}])
    assert "GROUP a = a1" in manager.syntax_log(did)[-1]["syntax"]


# ---- fix round 2 ---------------------------------------------------------

def _empty_date_df(other):
    return pd.DataFrame({"id": [1, 2],
                         "d1": pd.Series([pd.NaT, pd.NaT], dtype="datetime64[ns]"),
                         "x2": other})


def test_empty_date_with_number_stacks_as_number():
    df = _empty_date_df([1.0, 2.0])
    out = cases_from_groups(df, [{"name": "v", "columns": ["d1", "x2"]}])
    assert list(out["v"].dropna()) == [1.0, 2.0] and len(out) == 4


def test_empty_date_with_empty_text_stacks():
    df = _empty_date_df([None, None])
    out = cases_from_groups(df, [{"name": "v", "columns": ["d1", "x2"]}])
    assert len(out) == 4 and out["v"].isna().all()


def test_all_empty_dates_stay_a_date_column():
    df = pd.DataFrame({"id": [1, 2],
                       "d1": pd.Series([pd.NaT, pd.NaT], dtype="datetime64[ns]"),
                       "d2": pd.Series([pd.NaT, pd.NaT], dtype="datetime64[ns]")})
    out = cases_from_groups(df, [{"name": "v", "columns": ["d1", "d2"]}])
    assert str(out["v"].dtype).startswith("datetime64")


def test_empty_date_with_number_through_step(manager):
    did = manager.register_dataframe(_empty_date_df([1.0, 2.0]), "ed")
    res = prep_pivot_longer(manager, did, output="replace",
                            groups=[{"name": "v", "columns": ["d1", "x2"]}])
    assert "Unexpected" not in _text(res) and len(manager.get_df(did)) == 4


def _measure_labelled(manager, vl_b, measure_b):
    likert = {"1": "No", "2": "Yes"}
    return manager.register_dataframe(WIDE.copy(), "ml", extra={
        "a1": {"value_labels": likert, "measure": "ordinal"},
        "a2": {"value_labels": likert, "measure": "ordinal"},
        "a3": {"value_labels": likert, "measure": "ordinal"},
        "b1": {"value_labels": likert, "measure": "ordinal"},
        "b2": {"value_labels": vl_b, "measure": measure_b},
        "b3": {"value_labels": likert, "measure": "ordinal"}})


def test_labels_differ_but_measure_shared_keeps_measure(manager):
    did = _measure_labelled(manager, {"1": "Low", "2": "High"}, "ordinal")
    res = prep_pivot_longer(manager, did, groups=GROUPS, output="replace")
    b = {v["name"]: v for v in manager.meta(did)["variables"]}["b"]
    assert b["measure"] == "ordinal" and not b["value_labels"]
    assert "value label" in _text(res) and "measure" not in _text(res)


def test_measure_differs_but_labels_shared_keeps_labels(manager):
    did = _measure_labelled(manager, {"1": "No", "2": "Yes"}, "nominal")
    res = prep_pivot_longer(manager, did, groups=GROUPS, output="replace")
    b = {v["name"]: v for v in manager.meta(did)["variables"]}["b"]
    assert b["value_labels"] == {"1": "No", "2": "Yes"}
    assert "measure" in _text(res) and "differed" in _text(res)


def test_boolean_number_note_wording(manager):
    df = pd.DataFrame({"id": [1, 2], "p1": [True, False], "p2": [1.0, 2.0]})
    did = manager.register_dataframe(df, "bn")
    res = prep_pivot_longer(manager, did, output="replace",
                            groups=[{"name": "v", "columns": ["p1", "p2"]}])
    assert "number and yes/no" in _text(res) and "numbers and text" not in _text(res)


@pytest.mark.parametrize("groups,index_name", [
    ([{"name": "Score", "columns": ["a1", "a2"]}], "visit"),            # a column that stays
    ([{"name": "x", "columns": ["a1", "a2"]}], "SCORE"),                # the index
    ([{"name": "v", "columns": ["a1", "a2"]}, {"name": "V", "columns": ["b1", "b2"]}], "visit"),  # two groups
])
def test_names_that_differ_only_in_case_clash(groups, index_name):
    from reshape_groups import validate_groups

    with pytest.raises(ValueError, match="clashes|used twice"):
        validate_groups(["score", "a1", "a2", "b1", "b2"], groups, index_name)


def _tables(m):
    return {r[0] for r in m.conn.execute("SELECT table_name FROM information_schema.tables").fetchall()}


def test_replace_dataset_uses_a_free_temporary_name_and_cleans_up(tmp_path):
    m = DatasetManager(data_dir=str(tmp_path / "data"))
    d = m.register_dataframe(pd.DataFrame({"x": [1, 2]}), "rep")
    m.conn.execute(f'CREATE TABLE "__replace_{d}" AS SELECT 42 AS keep')  # left by something else
    m.replace_dataset(d, ["x", "y"], [[1, "a"], [2, "b"]])
    assert m.conn.execute(f'SELECT * FROM "{d}"').fetchall() == [(1, "a"), (2, "b")]
    assert m.conn.execute(f'SELECT keep FROM "__replace_{d}"').fetchall() == [(42,)]
    before = _tables(m)
    with pytest.raises(Exception):
        m.replace_dataset(d, ["x"], [[1.5], [pd.Timestamp("2020-01-01")]])  # DuckDB cannot cast these
    assert _tables(m) == before
    assert m.conn.execute(f'SELECT * FROM "{d}"').fetchall() == [(1, "a"), (2, "b")]
