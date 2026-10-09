"""Typed wrappers over the R meta-analysis actions (engine/r_scripts).

Each function calls :func:`r_bridge.run_r` with a JSON params dict and returns
plain Python structures. Numeric values may be ``None`` (R ``NA``).
"""

from __future__ import annotations

from typing import Any

from r_bridge import run_r

_META_ACTIONS = {
    "pool",
    "heterogeneity",
    "subgroup",
    "metareg",
    "bias",
    "sensitivity",
    "tsa",
    "baujat",
    "rve",
    "nma",
    "dta",
    "dose_response",
    "convert_es",
}


def _clean(params: dict[str, Any]) -> dict[str, Any]:
    """Drop ``None`` values so R's defaults apply."""
    return {k: v for k, v in params.items() if v is not None}


def convert_es(params: dict[str, Any]) -> dict[str, Any]:
    return run_r("convert_es", _clean(params))


def pool(params: dict[str, Any]) -> dict[str, Any]:
    return run_r("pool", _clean(params))


def heterogeneity(params: dict[str, Any]) -> dict[str, Any]:
    return run_r("heterogeneity", _clean(params))


def subgroup(params: dict[str, Any]) -> dict[str, Any]:
    return run_r("subgroup", _clean(params))


def metareg(params: dict[str, Any]) -> dict[str, Any]:
    return run_r("metareg", _clean(params))


def bias(params: dict[str, Any]) -> dict[str, Any]:
    return run_r("bias", _clean(params))


def sensitivity(params: dict[str, Any]) -> dict[str, Any]:
    return run_r("sensitivity", _clean(params))


def tsa(params: dict[str, Any]) -> dict[str, Any]:
    return run_r("tsa", _clean(params))


def baujat(params: dict[str, Any]) -> dict[str, Any]:
    return run_r("baujat", _clean(params))


def rve(params: dict[str, Any]) -> dict[str, Any]:
    return run_r("rve", _clean(params))


def nma(params: dict[str, Any]) -> dict[str, Any]:
    return run_r("nma", _clean(params))


def dta(params: dict[str, Any]) -> dict[str, Any]:
    return run_r("dta", _clean(params))


def dose_response(params: dict[str, Any]) -> dict[str, Any]:
    return run_r("dose_response", _clean(params))


DISPATCH = {
    "convert_es": convert_es,
    "pool": pool,
    "heterogeneity": heterogeneity,
    "subgroup": subgroup,
    "metareg": metareg,
    "bias": bias,
    "sensitivity": sensitivity,
    "tsa": tsa,
    "baujat": baujat,
    "rve": rve,
    "nma": nma,
    "dta": dta,
    "dose_response": dose_response,
}


def run(analysis: str, params: dict[str, Any]) -> dict[str, Any]:
    """Run a meta-analysis action by id."""
    fn = DISPATCH.get(analysis)
    if fn is None:
        raise ValueError(f"Unknown meta-analysis: {analysis!r}")
    return fn(params)


__all__ = ["DISPATCH", "run", "convert_es", "pool", "heterogeneity", "subgroup",
           "metareg", "bias", "sensitivity", "tsa", "baujat", "rve", "nma", "dta",
           "dose_response"]
