"""Analysis dispatch: test registry + /api/analyze spec handling."""

from __future__ import annotations

from results import error_result
from tests.parametric import independent_ttest

TEST_REGISTRY = {
    "independent_ttest": {
        "name": "Student's t-test (Independent)",
        "category": "Compare Means",
        "group": "Parametric",
        "kind": "dataset",
        "params": {
            "dv": "numeric column",
            "group": "grouping column (2 levels)",
            "group1": "optional level 1 label",
            "group2": "optional level 2 label",
            "alpha": "significance level (default 0.05)",
            "tails": "two | greater | less",
        },
        "run": independent_ttest,
    },
}


def list_tests() -> list[dict]:
    return [
        {
            "id": test_id,
            "name": entry["name"],
            "category": entry["category"],
            "group": entry["group"],
            "kind": entry["kind"],
            "params": entry["params"],
        }
        for test_id, entry in TEST_REGISTRY.items()
    ]


def analyze(test_id: str, dataset_id: str, params: dict, datasets) -> dict:
    entry = TEST_REGISTRY.get(test_id)
    if entry is None:
        return error_result(test_id, f"Unknown test id: {test_id}")
    try:
        df = datasets.get_df(dataset_id)
        return entry["run"](df=df, dataset_id=dataset_id, **params)
    except KeyError as exc:
        return error_result(test_id, str(exc))
    except ValueError as exc:
        return error_result(test_id, str(exc))
    except Exception as exc:  # keep the UI alive; surface the traceback in the block
        import traceback

        return error_result(
            test_id, f"Unexpected error: {exc}\n\n{traceback.format_exc(limit=8)}"
        )
