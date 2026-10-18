"""Cautious Python->R migration.

Some registry tests keep their test id, dialog spec and (summary-input) role in
the app, but delegate their statistical computation to R's canonical
implementation.  `apply()` swaps the registry ``run`` for an R-backed one,
wrapping it so that if R is unavailable the original Python runner is used
instead — a migration can never make a test worse than before.

Migration spec (see e.g. ``classical_methods.MIGRATIONS``):
    action    R action id (engine/r_scripts/*.R)
    roles     single-role params
    multi     multi-column role params
    options   option params forwarded verbatim
    builder   assemble(action, r, params) -> Result (same contract as before)
"""

from __future__ import annotations

from typing import Any, Callable

import r_bridge

_AVAILABLE: bool | None = None


def _r_ok() -> bool:
    """Cache R availability so the per-run fallback check is free."""
    global _AVAILABLE
    if _AVAILABLE is None:
        _AVAILABLE = r_bridge.r_available()
    return _AVAILABLE


def _wrap(py_run: Callable[..., dict], r_run: Callable[..., dict]) -> Callable[..., dict]:
    def run(df, dataset_id=None, **params):
        if _r_ok():
            return r_run(df, dataset_id, **params)
        return py_run(df, dataset_id, **params)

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
        )
        entry["run"] = _wrap(entry["run"], r_run)
        entry["r_migrated"] = True
        migrated.append(test_id)
    return migrated
