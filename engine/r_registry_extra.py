"""Declarative registration for the extended R-backed analyses.

Rather than editing ``analyzer._register_r_tests`` for every new test, each
domain lives in its own module and exposes:

``SPECS``
    ``list[dict]`` — one entry per analysis, with keys:

    * ``action``   R action id (see ``engine/r_scripts/*.R``)
    * ``name``     display name
    * ``group``    coarse workflow group (``analyzer`` vocabulary)
    * ``category`` optional sub-category (defaults to ``group``)
    * ``sub``      optional catalog sub-heading (used by non-refined groups)
    * ``roles``    list of role field dicts (single + multi)
    * ``multi``    role names that are multi-column selectors
    * ``options``  list of option field dicts
    * ``builder``  ``assemble(action, r_result, params) -> Result``

``assemble``
    the result builder (shared by all specs in the module).

``DETAILS``
    ``dict[test_id, dict]`` catalog detail pages (merged by
    ``registry_details``).

The modules are optional: a missing one is skipped, so partial rollouts never
break the app.
"""

from __future__ import annotations

import importlib
from typing import Any, Callable

DOMAIN_MODULES = [
    "nonparam_methods",
    "assoc_methods",
    "corr_poly_methods",
    "diag_methods",
    "trend_methods",
    "agreement_methods",
    "equivalence_methods",
    "onesample_methods",
    "multivar_methods",
    "nonlinear_methods",
    "linear_model_methods",
    "glm_model_methods",
    "mixed_model_methods",
    "glmm_model_methods",
    "gee_model_methods",
    "survival_model_methods",
    "complex_samples_methods",
    "extra_tests_methods",
]

# Catalog detail modules, merged in the same order.
DETAIL_MODULES = [
    "nonparam_details",
    "assoc_details",
    "corr_poly_details",
    "diag_details",
    "trend_details",
    "agreement_details",
    "equivalence_details",
    "onesample_details",
    "multivar_details",
    "nonlinear_details",
    "linear_model_details",
    "glm_model_details",
    "mixed_model_details",
    "glmm_model_details",
    "gee_model_details",
    "survival_model_details",
    "complex_samples_details",
    "extra_tests_details",
]


def build_entry(spec: dict[str, Any], make_r_test: Callable[..., Any]) -> dict[str, Any]:
    """Turn a domain ``SPECS``/``PY_SPECS`` entry into a ``TEST_REGISTRY`` entry."""
    roles = list(spec["roles"])
    options = list(spec.get("options", ()))
    entry: dict[str, Any] = {
        "name": spec["name"],
        "category": spec.get("category") or spec["group"],
        "group": spec["group"],
        "kind": spec.get("kind", "r"),
        "spec": {"roles": roles, "levels": [], "options": options},
    }
    if "run" in spec:  # Python-only analysis
        entry["run"] = spec["run"]
    else:  # R-backed analysis
        multi = list(spec.get("multi", ()))
        multi_set = set(multi)
        single = [r["name"] for r in roles if r["name"] not in multi_set]
        entry["kind"] = "r"
        # For exporting code that runs the same R action outside the app.
        entry["r_call"] = {"action": spec["action"], "roles": single, "multi": multi,
                           "options": [o["name"] for o in options]}
        entry["run"] = make_r_test(
            spec["action"],
            roles=single,
            multi_roles=multi,
            options=[o["name"] for o in options],
            builder=spec["builder"],
        )
    prepare = spec.get("prepare")
    if prepare is not None:
        entry["run"] = _with_prepare(entry["run"], prepare)
    if spec.get("sub"):
        entry["sub"] = spec["sub"]
    return entry


def _with_prepare(run: Callable[..., Any], prepare: Callable[[dict], dict]) -> Callable[..., Any]:
    """Adjust the params first (compatibility mode), then say so under the result's header."""
    from model_compat import note_block

    def wrapped(df: Any, dataset_id: Any = None, **params: Any) -> Any:
        try:
            params = prepare(params)
        except ValueError as exc:
            from results import error_result

            return error_result("model_builder", str(exc))
        out = run(df, dataset_id, **params)
        note = note_block(params)
        if note is not None and isinstance(out, dict) and out.get("title") != "Error" and out.get("blocks"):
            out["blocks"].insert(1, note)
        return out

    return wrapped


def register_all(registry: dict, make_r_test: Callable[..., Any]) -> list[str]:
    """Register every domain module's specs into ``registry``."""
    added: list[str] = []
    for modname in DOMAIN_MODULES:
        try:
            mod = importlib.import_module(modname)
        except ModuleNotFoundError:
            continue
        for spec in getattr(mod, "SPECS", ()):
            test_id = f"r_{spec['action']}"
            registry[test_id] = build_entry(spec, make_r_test)
            added.append(test_id)
        for spec in getattr(mod, "PY_SPECS", ()):
            test_id = spec["id"]
            registry[test_id] = build_entry(spec, make_r_test)
            added.append(test_id)
    return added


def merge_details(registry_details: dict) -> None:
    """Merge every domain detail module into ``registry_details``."""
    for modname in DETAIL_MODULES:
        try:
            mod = importlib.import_module(modname)
        except ModuleNotFoundError:
            continue
        registry_details.update(getattr(mod, "DETAILS", {}))
