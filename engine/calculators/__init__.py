"""Calculator registry — pure-function calculators that don't need a dataset.

Each calculator exposes:
  SPEC       – dict describing the UI (types, params, modes)
  calculate  – dict -> dict (result blocks)

Endpoint wiring lives in main.py; this package only holds compute + spec.
"""

from __future__ import annotations

from typing import Any

# Registry: calculator_id -> {spec, calculate}
_REGISTRY: dict[str, dict[str, Any]] = {}


def register(calculator_id: str, spec: dict, calculate_fn):
    """Register a calculator.  Called by each calculator module at import time."""
    _REGISTRY[calculator_id] = {"spec": spec, "calculate": calculate_fn}


def list_calculators() -> list[dict]:
    """Return summary list: [{id, label, description}]."""
    return [
        {"id": cid, **entry["spec"].get("meta", {})}
        for cid, entry in _REGISTRY.items()
    ]


def get_spec(calculator_id: str) -> dict:
    if calculator_id not in _REGISTRY:
        raise KeyError(f"Unknown calculator: {calculator_id!r}")
    return _REGISTRY[calculator_id]["spec"]


def calculate(calculator_id: str, params: dict) -> dict:
    if calculator_id not in _REGISTRY:
        raise KeyError(f"Unknown calculator: {calculator_id!r}")
    return _REGISTRY[calculator_id]["calculate"](params)


# Import built-in calculators so they self-register.
from calculators import power  # noqa: E402, F401
from calculators import trial_design  # noqa: E402, F401
from calculators import doe  # noqa: E402, F401
