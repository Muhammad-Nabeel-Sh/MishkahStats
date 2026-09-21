"""Typed wrappers over the survival/prediction R actions.

The Analyze-workflow integration goes through ``r_runner.make_r_test``; these
wrappers are for dedicated pages and ad-hoc calls.
"""

from __future__ import annotations

from typing import Any

from r_bridge import run_r

_ACTIONS = (
    "cox_assumptions", "cox_time_varying", "cox_frailty", "finegray",
    "cause_specific", "rmst", "aft", "tdroc", "survival_curves",
    "prediction_validate", "prediction_calibration", "decision_curve",
    "penalized_cox", "roc_compare",
)


def _clean(params: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in params.items() if v is not None}


def run(action: str, params: dict[str, Any]) -> dict[str, Any]:
    if action not in _ACTIONS:
        raise ValueError(f"Unknown survival action: {action!r}")
    return run_r(action, _clean(params))


DISPATCH = {action: (lambda p, _a=action: run(_a, p)) for action in _ACTIONS}

__all__ = ["run", "DISPATCH"]
