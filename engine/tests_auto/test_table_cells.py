"""Raw table cells and render-time number styles (results.py).

Builders write display text with format_p_value()/num()/ci(); table() keeps the
numbers, and format_cell() (twin of the frontend's formatCell) turns them into
text per style. shared/format_vectors.json pins both implementations.
"""

import copy
import json
import pickle
from pathlib import Path

import numpy as np
import pytest

from results import Formatted, ci, format_cell, format_number, format_p, format_p_value, num, table, table_text

VECTORS = json.loads((Path(__file__).resolve().parents[2] / "shared" / "format_vectors.json")
                     .read_text(encoding="utf-8"))


@pytest.mark.parametrize("v", VECTORS["pvalue"], ids=lambda v: f"{v['style']}-{v['p']}")
def test_p_value_vectors(v):
    assert format_p(v["p"], v["style"]) == v["text"]


@pytest.mark.parametrize("v", VECTORS["number"], ids=lambda v: f"{v['format']}-{v['style']}-{v['value']}")
def test_number_vectors(v):
    assert format_number(v["value"], v["format"], v["style"]) == v["text"]


@pytest.mark.parametrize("v", VECTORS["cell"], ids=lambda v: f"{v['style']}-{v['value']}")
def test_cell_vectors(v):
    assert format_cell(v["value"], v["column"], v["meta"], v["style"]) == v["text"]


def test_formatted_text_reads_as_before_and_remembers_the_number():
    p = format_p_value(0.0312)
    assert p == "p = 0.031" and isinstance(p, str) and p.value == 0.0312 and p.kind == "pvalue"
    assert f"({p})" == "(p = 0.031)"
    x = num(np.float64(2.5), ".2f")
    assert x == "2.50" and x.value == 2.5 and x.fmt == ".2f"
    assert num(None) == "—" and num(float("nan")) == "—" and num(float("inf")) == "∞"
    assert num(7.0, "d") == "7" and num(7.0, "d").kind == "int"
    assert ci(0.1, 0.25, ".2f") == "[0.10, 0.25]" and ci(0.1, 0.25, ".2f").value == [0.1, 0.25]
    assert ci(0.1, None) == "[0.1000, —]" and not isinstance(ci(0.1, None), Formatted)
    assert format_p_value(None) == "—" and format_p_value(float("nan")) == "—"


def test_formatted_survives_pickle_deepcopy_and_json():
    p = format_p_value(0.0312)
    for clone in (pickle.loads(pickle.dumps(p)), copy.deepcopy(p)):
        assert clone == p and clone.value == 0.0312 and clone.kind == "pvalue"
    assert json.dumps({"a": p}) == '{"a": "p = 0.031"}'


def test_table_keeps_numbers_and_types_uniform_columns():
    t = table("T", [{"name": "Term", "type": "str"}, {"name": "Est", "type": "str"},
                    {"name": "p-value", "type": "str"}],
              [["a", num(1.23456, ".3f"), format_p_value(0.0412)],
               ["b", num(-0.5, ".3f"), format_p_value(0.0004)],
               ["c", "—", ""]])
    assert t["data"] == [["a", 1.23456, 0.0412], ["b", -0.5, 0.0004], ["c", "—", None]]
    assert t["columns"][1] == {"name": "Est", "type": "float", "format": ".3f"}
    assert t["columns"][2] == {"name": "p-value", "type": "pvalue"}
    assert "cells" not in t
    assert table_text(t, "apa")[1:] == [["a", "1.235", ".041"], ["b", "-0.500", "< .001"], ["c", "—", ""]]
    assert table_text(t, "nejm")[1] == ["a", "1.235", "0.04"]


def test_mixed_metric_value_tables_get_per_cell_formats():
    t = table("Fit", [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["n", 30], ["R²", num(0.81234, ".4f")], ["p-value", format_p_value(0.012)],
               ["95% CI", ci(0.5, 1.25, ".2f")], ["Method", "Welch"]])
    assert [r[1] for r in t["data"]] == [30, 0.81234, 0.012, [0.5, 1.25], "Welch"]
    assert t["cells"] == {"0,1": {"type": "int"}, "1,1": {"type": "float", "format": ".4f"},
                          "2,1": {"type": "pvalue"}, "3,1": {"type": "ci", "format": ".2f"}}
    assert [r[1] for r in table_text(t, "ama")[1:]] == ["30", "0.8123", ".01", "[0.50, 1.25]", "Welch"]


def test_raw_numbers_are_never_reinterpreted():
    # A column of raw floats with one formatted cell keeps the column format
    # for the raw ones and gives the formatted cell its own.
    t = table("T", [{"name": "x", "type": "float", "format": ".2f"}], [[1.234], [num(5.6789, ".1f")]])
    assert t["columns"][0]["format"] == ".2f" and t["cells"] == {"1,0": {"type": "float", "format": ".1f"}}
    # Raw p-values in a float column named p become a p-value column.
    t = table("T", [{"name": "p", "type": "float", "format": ".4f"}], [[0.03], [0.5]])
    assert t["columns"][0] == {"name": "p", "type": "pvalue"}


def test_result_contract_schema_accepts_the_new_cells():
    import jsonschema

    schema = json.loads((Path(__file__).resolve().parents[2] / "shared" / "result.schema.json")
                        .read_text(encoding="utf-8"))
    block = table("Fit", [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
                  [["p", format_p_value(0.2)], ["CI", ci(1, 2)]])
    jsonschema.validate({"test_id": "x", "title": "x", "blocks": [json.loads(json.dumps(block))],
                         "citations": []}, schema)
