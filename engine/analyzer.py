"""Analysis dispatch: test registry (with dialog specs) + /api/analyze handling.

Results are cached keyed by (test_id, dataset_id, dataset version, params),
so identical re-runs are instant.
"""

from __future__ import annotations

import json
import threading
from collections import OrderedDict

from results import error_result
from tests.nonparametric import (
    friedman,
    kruskal_wallis,
    mann_whitney,
    one_sample_wilcoxon,
    sign_test_one_sample,
    sign_test_paired,
    wilcoxon_paired,
)
from tests.parametric import (
    f_test_variances,
    independent_ttest,
    one_sample_ttest,
    one_way_anova,
    paired_ttest,
    two_way_anova,
    welch_anova,
    welch_ttest,
)
from tests.posthoc import posthoc_between, posthoc_repeated

_ANALYZE_LOCK = threading.Lock()

ALPHA_OPT = {
    "name": "alpha", "label": "Alpha", "kind": "number",
    "default": 0.05, "min": 0.001, "max": 0.5, "step": 0.01,
}
TAILS_OPT = {
    "name": "tails", "label": "Alternative", "kind": "select", "default": "two",
    "options": [
        {"value": "two", "label": "Two-tailed"},
        {"value": "greater", "label": "Greater"},
        {"value": "less", "label": "Less"},
    ],
}
GROUP_LEVELS = [
    {"name": "group1", "label": "Group 1 level", "from": "group"},
    {"name": "group2", "label": "Group 2 level", "from": "group"},
]
DV_ROLE = {"name": "dv", "label": "Test variable", "kind": "variable",
           "numeric": True, "required": True}
GROUP_ROLE = {"name": "group", "label": "Grouping variable", "kind": "variable",
              "required": True}
VARIABLES_ROLE = {
    "name": "variables",
    "label": "Repeated-measure columns (3+)",
    "kind": "variables",
    "numeric": True,
    "required": True,
    "min": 3,
}
PH_METHODS_BETWEEN = {
    "name": "method", "label": "Post-hoc method", "kind": "select",
    "default": "tukey_hsd",
    "options": [
        {"value": "tukey_hsd", "label": "ANOVA · Tukey HSD"},
        {"value": "fisher_lsd", "label": "ANOVA · Fisher LSD"},
        {"value": "bonferroni", "label": "ANOVA · Bonferroni"},
        {"value": "holm_bonferroni", "label": "ANOVA · Holm-Bonferroni"},
        {"value": "sidak", "label": "ANOVA · Šidák"},
        {"value": "scheffe", "label": "ANOVA · Scheffé"},
        {"value": "dunnett", "label": "ANOVA · Dunnett"},
        {"value": "games_howell", "label": "ANOVA · Games-Howell"},
        {"value": "newman_keuls", "label": "ANOVA · Newman-Keuls"},
        {"value": "dunn", "label": "Kruskal-Wallis · Dunn"},
        {"value": "conover", "label": "Kruskal-Wallis · Conover"},
        {"value": "dscf", "label": "Kruskal-Wallis · DSCF"},
    ],
}
PH_METHODS_REPEATED = {
    "name": "method", "label": "Post-hoc method", "kind": "select",
    "default": "pairwise_paired",
    "options": [
        {"value": "pairwise_paired", "label": "Repeated · Pairwise Paired t"},
        {"value": "bonferroni_paired", "label": "Repeated · Paired t + Bonferroni"},
        {"value": "holm_paired", "label": "Repeated · Paired t + Holm"},
        {"value": "nemenyi", "label": "Friedman · Nemenyi"},
        {"value": "conover_friedman", "label": "Friedman · Conover"},
        {"value": "wilcoxon_bonferroni", "label": "Friedman · Wilcoxon + Bonferroni"},
    ],
}

TEST_REGISTRY = {
    "independent_ttest": {
        "name": "Student's t-test (Independent)",
        "category": "Compare Means",
        "group": "Parametric",
        "kind": "dataset",
        "spec": {
            "roles": [
                {
                    "name": "dv",
                    "label": "Test variable",
                    "kind": "variable",
                    "numeric": True,
                    "required": True,
                },
                {
                    "name": "group",
                    "label": "Grouping variable",
                    "kind": "variable",
                    "required": True,
                },
            ],
            "levels": [
                {"name": "group1", "label": "Group 1 level", "from": "group"},
                {"name": "group2", "label": "Group 2 level", "from": "group"},
            ],
            "options": [
                {
                    "name": "alpha",
                    "label": "Alpha",
                    "kind": "number",
                    "default": 0.05,
                    "min": 0.001,
                    "max": 0.5,
                    "step": 0.01,
                },
                {
                    "name": "tails",
                    "label": "Alternative",
                    "kind": "select",
                    "default": "two",
                    "options": [
                        {"value": "two", "label": "Two-tailed"},
                        {"value": "greater", "label": "Greater"},
                        {"value": "less", "label": "Less"},
                    ],
                },
            ],
        },
        "run": independent_ttest,
    },
    "one_sample_ttest": {
        "name": "One-sample t-test",
        "category": "Compare Means",
        "group": "Parametric",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE],
            "levels": [],
            "options": [
                {"name": "mu", "label": "Test value (μ₀)", "kind": "number",
                 "default": 0.0, "step": "any"},
                dict(ALPHA_OPT), dict(TAILS_OPT),
            ],
        },
        "run": one_sample_ttest,
    },
    "paired_ttest": {
        "name": "Paired t-test",
        "category": "Compare Means",
        "group": "Parametric",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv1", "label": "Variable 1", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "dv2", "label": "Variable 2", "kind": "variable",
                 "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT), dict(TAILS_OPT)],
        },
        "run": paired_ttest,
    },
    "one_way_anova": {
        "name": "One-way ANOVA",
        "category": "Compare Means",
        "group": "Parametric",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": one_way_anova,
    },
    "mann_whitney": {
        "name": "Mann-Whitney U Test",
        "category": "Compare Groups",
        "group": "Nonparametric",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [dict(f) for f in GROUP_LEVELS],
            "options": [dict(ALPHA_OPT), dict(TAILS_OPT)],
        },
        "run": mann_whitney,
    },
    "kruskal_wallis": {
        "name": "Kruskal-Wallis Test",
        "category": "Compare Groups",
        "group": "Nonparametric",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": kruskal_wallis,
    },
    "one_sample_wilcoxon": {
        "name": "One-sample Wilcoxon Signed-Rank Test",
        "category": "Compare Groups",
        "group": "Nonparametric",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE],
            "levels": [],
            "options": [
                {"name": "mu", "label": "Test value (μ₀)", "kind": "number",
                 "default": 0.0, "step": "any"},
                dict(ALPHA_OPT), dict(TAILS_OPT),
            ],
        },
        "run": one_sample_wilcoxon,
    },
    "welch_ttest": {
        "name": "Welch's t-test (Unequal Variances)",
        "category": "Compare Means",
        "group": "Parametric",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [dict(f) for f in GROUP_LEVELS],
            "options": [dict(ALPHA_OPT), dict(TAILS_OPT)],
        },
        "run": welch_ttest,
    },
    "f_test_variances": {
        "name": "F-Test for Two Variances",
        "category": "Compare Means",
        "group": "Parametric",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [dict(f) for f in GROUP_LEVELS],
            "options": [dict(ALPHA_OPT)],
        },
        "run": f_test_variances,
    },
    "welch_anova": {
        "name": "One-way Welch ANOVA",
        "category": "Compare Means",
        "group": "Parametric",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": welch_anova,
    },
    "two_way_anova": {
        "name": "Two-way ANOVA",
        "category": "Compare Means",
        "group": "Parametric",
        "kind": "dataset",
        "spec": {
            "roles": [
                DV_ROLE,
                {"name": "factor_a", "label": "Factor A", "kind": "variable",
                 "required": True},
                {"name": "factor_b", "label": "Factor B", "kind": "variable",
                 "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": two_way_anova,
    },
    "sign_test_one_sample": {
        "name": "Sign Test (One-sample)",
        "category": "Compare Groups",
        "group": "Nonparametric",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE],
            "levels": [],
            "options": [
                {"name": "theta", "label": "Hypothesized median (θ₀)",
                 "kind": "number", "default": 0.0, "step": "any"},
                dict(ALPHA_OPT),
            ],
        },
        "run": sign_test_one_sample,
    },
    "wilcoxon_paired": {
        "name": "Wilcoxon Signed-Rank Test (paired)",
        "category": "Compare Groups",
        "group": "Nonparametric",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv1", "label": "Variable 1", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "dv2", "label": "Variable 2", "kind": "variable",
                 "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT), dict(TAILS_OPT)],
        },
        "run": wilcoxon_paired,
    },
    "sign_test_paired": {
        "name": "Sign Test (Paired)",
        "category": "Compare Groups",
        "group": "Nonparametric",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv1", "label": "Variable 1", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "dv2", "label": "Variable 2", "kind": "variable",
                 "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": sign_test_paired,
    },
    "friedman": {
        "name": "Friedman Test",
        "category": "Compare Groups",
        "group": "Nonparametric",
        "kind": "dataset",
        "spec": {
            "roles": [dict(VARIABLES_ROLE)],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": friedman,
    },
    "posthoc": {
        "name": "Post-hoc Tests (Between Groups)",
        "category": "Compare Groups",
        "group": "Post-hoc",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [],
            "options": [dict(PH_METHODS_BETWEEN), dict(ALPHA_OPT)],
        },
        "run": posthoc_between,
    },
    "posthoc_repeated": {
        "name": "Post-hoc Tests (Repeated Measures)",
        "category": "Compare Groups",
        "group": "Post-hoc",
        "kind": "dataset",
        "spec": {
            "roles": [dict(VARIABLES_ROLE)],
            "levels": [],
            "options": [dict(PH_METHODS_REPEATED), dict(ALPHA_OPT)],
        },
        "run": posthoc_repeated,
    },
}

_RESULT_CACHE: OrderedDict[str, dict] = OrderedDict()
_CACHE_MAX = 200


def list_tests() -> list[dict]:
    return [
        {
            "id": test_id,
            "name": entry["name"],
            "category": entry["category"],
            "group": entry["group"],
            "kind": entry["kind"],
            "spec": entry.get("spec"),
        }
        for test_id, entry in TEST_REGISTRY.items()
    ]


def _cache_key(test_id: str, dataset_id: str, version: int, params: dict) -> str:
    try:
        params_json = json.dumps(params, sort_keys=True, default=str)
    except TypeError:
        params_json = str(params)
    return f"{test_id}|{dataset_id}|{version}|{params_json}"


def analyze(test_id: str, dataset_id: str, params: dict, datasets) -> dict:
    entry = TEST_REGISTRY.get(test_id)
    if entry is None:
        return error_result(test_id, f"Unknown test id: {test_id}")

    # Serialize all analyze calls: jobs run on worker threads while the UI
    # thread may issue sync analyses against the same DuckDB connection.
    with _ANALYZE_LOCK:
        return _analyze_locked(test_id, dataset_id, params, datasets, entry)


def _analyze_locked(test_id: str, dataset_id: str, params: dict, datasets, entry) -> dict:

    try:
        version = datasets.version(dataset_id)
    except KeyError as exc:
        return error_result(test_id, str(exc))

    key = _cache_key(test_id, dataset_id, version, params)
    if key in _RESULT_CACHE:
        _RESULT_CACHE.move_to_end(key)
        cached = dict(_RESULT_CACHE[key])
        cached["cached"] = True
        return cached

    try:
        df = datasets.get_df(dataset_id)
        result = entry["run"](df=df, dataset_id=dataset_id, **params)
    except KeyError as exc:
        return error_result(test_id, str(exc))
    except ValueError as exc:
        return error_result(test_id, str(exc))
    except Exception as exc:  # keep the UI alive; surface the traceback in the block
        import traceback

        return error_result(
            test_id, f"Unexpected error: {exc}\n\n{traceback.format_exc(limit=8)}"
        )

    result["cached"] = False
    _RESULT_CACHE[key] = result
    if len(_RESULT_CACHE) > _CACHE_MAX:
        _RESULT_CACHE.popitem(last=False)
    return result
