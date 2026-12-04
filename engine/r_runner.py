"""Adapter that exposes R bridge actions as ordinary engine test functions.

An R-backed test is registered in ``TEST_REGISTRY`` with ``"kind": "r"`` and a
``run`` produced by :func:`make_r_test`. The returned callable has the same
signature as a Python test (``run(df, dataset_id, **params)``), so
``analyzer._analyze_locked`` and the whole result/caching pipeline work
unchanged.

Column roles named in the test spec are pulled from the dataset and sent to R
as ``params["data"]`` (keyed by the role name, or by ``data_map``); option
fields are passed through as top-level params. R failures become an
``error_result`` block so the UI stays alive and shows the R message.
"""

from __future__ import annotations

from typing import Any, Callable, Iterable, Mapping

import pandas as pd

import r_bridge
from r_bridge import RComputationError, RNotAvailable
from results import error_result

ResultBuilder = Callable[[str, dict, dict], dict]


_jsonable = r_bridge._jsonable


def _column_ref(df: pd.DataFrame, name: str) -> r_bridge.RColumn:
    """A column for R's payload; r_bridge sends large ones as binary blocks."""
    if name not in df.columns:
        raise ValueError(f"Column not found in dataset: {name}")
    return r_bridge.RColumn(name, df[name])


def _column(df: pd.DataFrame, name: str) -> list[Any]:
    return _column_ref(df, name).tolist()


def _collect_refs(
    df: pd.DataFrame,
    params: Mapping[str, Any],
    roles: Iterable[str],
    data_map: Mapping[str, str] | None = None,
) -> dict[str, r_bridge.RColumn]:
    mapping = data_map or {}
    data: dict[str, r_bridge.RColumn] = {}
    for role in roles:
        column = params.get(role)
        if column is None or column == "":
            continue
        data[mapping.get(role, role)] = _column_ref(df, str(column))
    return data


def collect_data(
    df: pd.DataFrame,
    params: Mapping[str, Any],
    roles: Iterable[str],
    data_map: Mapping[str, str] | None = None,
) -> dict[str, list[Any]]:
    """Extract role columns from the dataset into R's ``data`` payload (as lists)."""
    return {k: v.tolist() for k, v in _collect_refs(df, params, roles, data_map).items()}


def make_r_test(
    action: str,
    *,
    roles: Iterable[str],
    options: Iterable[str] = (),
    data_map: Mapping[str, str] | None = None,
    multi_roles: Iterable[str] = (),
    builder: ResultBuilder | None = None,
    timeout: float = r_bridge.DEFAULT_TIMEOUT,
    raise_on_error: bool = False,
) -> Callable[..., dict]:
    """Build a ``run(df, dataset_id, **params)`` callable for an R action.

    Parameters
    ----------
    action
        Registered R action id (see ``engine/r_scripts/*.R``).
    roles
        Param names whose values are single dataset columns to send as ``data``.
    options
        Param names to forward verbatim (model/method/level/...).
    data_map
        Optional ``role -> R column name`` rename (e.g. ``{"dv": "yi"}``).
    multi_roles
        Param names whose values are *lists* of columns (e.g. predictors). The
        selected columns are flattened into ``data`` under their real names and
        the role is recorded in ``payload["roles"][role] = [names]``.
    builder
        ``builder(action, r_result, params) -> Result``. Defaults to a minimal
        text block so an un-mapped action is still usable.
    """

    multi_list = list(multi_roles)
    role_list = [r for r in roles if r not in set(multi_list)]
    option_list = list(options)

    def run(df: pd.DataFrame, dataset_id: str | None = None, **params: Any) -> dict:
        # Column references: r_bridge sends large columns to R as binary blocks.
        data: dict[str, Any] = dict(_collect_refs(df, params, role_list, data_map))
        role_names: dict[str, list[str]] = {}
        # Record the selected column name(s) for every role so R can reference
        # variables by name (e.g. tbl_cross / mixed-model formulas), not just
        # values. Single-role columns are also aliased by their real name so
        # handlers can build a data.frame from actual column names.
        for role in role_list:
            column = params.get(role)
            if column:
                role_names[role] = [str(column)]
                data[str(column)] = _column_ref(df, str(column))
        for role in multi_list:
            selected = params.get(role)
            if selected is None or selected == "":
                continue
            if isinstance(selected, str):
                selected = [selected]
            names = [str(c) for c in selected]
            role_names[role] = names
            for name in names:
                data[name] = _column_ref(df, name)

        payload: dict[str, Any] = {"data": data, "roles": role_names}
        for extra in ("var_labels", "value_order"):
            if isinstance(params.get(extra), dict) and params[extra]:
                # Plain JSON: {name: label} and {name: [labels in code order]}.
                payload[extra] = {str(k): (list(map(str, v)) if isinstance(v, (list, tuple)) else str(v))
                                  for k, v in params[extra].items()}
        for opt in option_list:
            if opt in params and params[opt] is not None:
                payload[opt] = _jsonable(params[opt])

        try:
            r = r_bridge.run_r(action, payload, timeout=timeout)
        except RNotAvailable as exc:
            if raise_on_error:
                raise
            return error_result(f"r_{action}", f"R runtime unavailable: {exc}")
        except RComputationError as exc:
            if raise_on_error:
                raise
            return error_result(f"r_{action}", "; ".join(exc.errors))

        out = builder(action, r, dict(params)) if builder is not None else _default_builder(action, r, params)
        # Model-builder actions also write R code that refits their model outside the app.
        code = r.get("syntax") if isinstance(r, dict) else None
        if isinstance(code, list):
            code = "".join(map(str, code))
        if isinstance(code, str) and code and isinstance(out, dict) and out.get("title") != "Error":
            out["syntax"] = {"language": "r", "code": code}
        return out

    return run


def _default_builder(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    from results import result, text

    return result(
        f"r_{action}",
        f"R: {action}",
        [text(f"R action '{action}' completed. Raw keys: {sorted(r.keys())}")],
    )


__all__ = ["make_r_test", "collect_data"]
