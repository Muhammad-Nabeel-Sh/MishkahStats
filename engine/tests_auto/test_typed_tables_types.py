"""Typed table layouts and the analyses they suggest."""

import pandas as pd
import pytest

import typed_tables


def test_column_and_contingency_layouts():
    df, analyses = typed_tables.to_long(
        "column", ["A", "B"], [["1", "2"], ["3", None]]
    )
    assert list(df.columns) == ["group", "value"]
    assert len(df) == 3
    assert sorted(df["group"].unique().tolist()) == ["A", "B"]
    assert [a["test_id"] for a in analyses] == [
        "explore_summary_by_group",
        "independent_ttest",
        "mann_whitney",
    ]

    df, analyses = typed_tables.to_long(
        "contingency", ["", "Yes", "No"], [["Drug", "3", "1"], ["Placebo", "1", "3"]]
    )
    assert len(df) == 8
    assert [a["test_id"] for a in analyses] == [
        "chi_square_2x2",
        "fisher_exact_test",
    ]


def test_xy_replicate_subcolumns_are_flattened():
    df, analyses = typed_tables.to_long(
        "xy", ["X", "Y1", "Y2"], [["1", "2.1; 2.0", "3.1"], ["2", "4.2", "5.0; 5.2"]]
    )
    assert list(df.columns) == ["X", "Y", "replicate"]
    assert len(df) == 6
    assert sorted(df["Y"].tolist()) == [2.0, 2.1, 3.1, 4.2, 5.0, 5.2]
    assert [a["test_id"] for a in analyses] == [
        "simple_linear_regression",
        "curve_fit_pro",
    ]


def test_parts_of_whole_expands_counts():
    df, analyses = typed_tables.to_long(
        "parts", ["Category", "Count"], [["A", "3"], ["B", "2"]]
    )
    assert df["category"].tolist() == ["A", "A", "A", "B", "B"]
    assert analyses == [
        {
            "test_id": "g_test_gof",
            "params": {"dv": "category"},
            "title": "Goodness-of-fit G-test",
        }
    ]


def test_parts_rejects_fractional_counts():
    with pytest.raises(ValueError, match="whole numbers"):
        typed_tables.to_long("parts", ["Category", "Count"], [["A", "1.5"]])


def test_multiple_variables_builds_a_wide_matrix_and_correlation_suggestion():
    df, analyses = typed_tables.to_long(
        "multiple",
        ["Variable", "S1", "S2", "S3"],
        [["Height", "170", "168", "181"], ["Weight", "70", "62", "84"]],
    )
    assert list(df.columns) == ["Height", "Weight"]
    assert df.shape == (3, 2)
    assert analyses[0]["test_id"] == "explore_corr_matrix"
    assert analyses[0]["params"]["variables"] == ["Height", "Weight"]


def test_nested_layout_builds_hierarchical_labels():
    df, analyses = typed_tables.to_long(
        "nested",
        ["Outer", "Inner", "Value"],
        [["School A", "Class 1", "72"], ["School A", "Class 2", "68"]],
    )
    assert list(df.columns) == ["outer", "inner", "group", "value"]
    assert df["group"].tolist() == ["School A / Class 1", "School A / Class 2"]
    assert analyses[0]["test_id"] == "explore_summary_by_group"
    assert analyses[0]["params"] == {"variables": ["value"], "group": "group"}


def test_multiple_variables_need_two_variables_for_correlation():
    _, analyses = typed_tables.to_long(
        "multiple", ["Variable", "S1", "S2"], [["Height", "170", "168"]]
    )
    assert analyses == []
