"""Cautious Python->R migration.

Some registry tests keep their test id, dialog spec and (summary-input) role in
the app, but delegate their statistical computation to R's canonical
implementation.  `apply()` swaps the registry ``run`` for an R-backed one,
wrapping it so that if R is unavailable the original Python runner is used
instead — a migration can never make a test worse than before.

Migration specs live in per-tier modules, each exposing a ``MIGRATIONS`` dict
(see e.g. ``classical_methods.MIGRATIONS``):

    action    R action id (engine/r_scripts/*.R)
    roles     single-role params
    multi     multi-column role params
    options   option params forwarded verbatim
    builder   assemble(action, r, params) -> Result (same contract as before)
"""

from __future__ import annotations

import importlib
from typing import Any, Callable

import r_bridge

# Per-tier modules exposing ``MIGRATIONS``. Missing modules are skipped so a
# partial rollout never breaks the app.
MIGRATION_MODULES = [
    "classical_methods",
    "regression_methods",
    "glm_methods",
    "extreg_methods",
    "diag_norm_methods",
    "diag_indep_methods",
    "diag_outlier_methods",
]

_AVAILABLE: bool | None = None


def _r_ok() -> bool:
    """Cache R availability so the per-run fallback check is free."""
    global _AVAILABLE
    if _AVAILABLE is None:
        _AVAILABLE = r_bridge.r_available()
    return _AVAILABLE


def _wrap(py_run: Callable[..., dict], r_run: Callable[..., dict]) -> Callable[..., dict]:
    """R first, Python fallback; the result records which side actually ran.

    The ``_engine`` / ``_fallback_reason`` / ``_fallback_failed`` keys are
    folded into the result's ``provenance`` by ``provenance.finalize``. An R
    *failure* is never silent: the result gets a visible warning naming the
    R error.
    """
    def run(df, dataset_id=None, **params):
        if not _r_ok():
            res = py_run(df, dataset_id, **params)
            res["_engine"] = "Python"
            res["_fallback_reason"] = "R runtime not available"
            return res
        try:
            res = r_run(df, dataset_id, **params)
            res["_engine"] = "R"
            return res
        except Exception as exc:
            res = py_run(df, dataset_id, **params)
            res["_engine"] = "Python"
            res["_fallback_reason"] = str(exc).strip()[:500] or type(exc).__name__
            res["_fallback_failed"] = True
            return res

    run.__name__ = getattr(py_run, "__name__", "migrated_run")
    return run


def apply(registry: dict, make_r_test: Callable[..., Any], migrations: dict) -> list[str]:
    """Replace each migrated test's ``run`` with an R-backed runner + fallback."""
    migrated: list[str] = []
    for test_id, spec in migrations.items():
        entry = registry.get(test_id)
        if entry is None:
            continue
        r_run = make_r_test(
            spec["action"],
            roles=spec.get("roles", ()),
            multi_roles=spec.get("multi", ()),
            options=spec.get("options", ()),
            builder=spec["builder"],
            raise_on_error=True,
        )
        entry["run"] = _wrap(entry["run"], r_run)
        entry["r_migrated"] = True
        migrated.append(test_id)
    return migrated


def apply_all(registry: dict, make_r_test: Callable[..., Any]) -> list[str]:
    """Apply every tier module's migrations."""
    migrated: list[str] = []
    for modname in MIGRATION_MODULES:
        try:
            mod = importlib.import_module(modname)
        except ModuleNotFoundError:
            continue
        migrated += apply(registry, make_r_test, getattr(mod, "MIGRATIONS", {}))
    return migrated
