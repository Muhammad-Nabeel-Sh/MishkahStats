"""Recipes and batch execution (automation).

A *recipe* is a small JSON description of a reproducible run:

* ``{"kind": "analysis", "test_id": ..., "dataset_id": ..., "params": {...}}``
* ``{"kind": "script", "language": "python"|"r", "source": ..., "dataset_id": ...,
   "params": {...}, "seed": ...}``

Recipes are produced from run-history records (``recipe_from_run``), executed
individually (``run_recipe``) or as a batch (``run_batch``), and are the unit the
headless CLI consumes. Results use the same envelope the UI already renders.
"""

from __future__ import annotations

from typing import Any

import script_runner


def recipe_from_run(rec: dict) -> dict:
    """Turn a run-history record into an executable recipe."""
    if rec.get("kind") == "script" or rec.get("source"):
        return {
            "kind": "script",
            "title": rec.get("title") or "Script",
            "language": rec.get("language") or "python",
            "source": rec.get("source") or "",
            "dataset_id": rec.get("dataset_id"),
            "params": rec.get("params") or {},
            "seed": rec.get("seed"),
        }
    return {
        "kind": "analysis",
        "title": rec.get("title") or rec.get("ref") or "Analysis",
        "test_id": rec.get("ref"),
        "dataset_id": rec.get("dataset_id"),
        "params": rec.get("params") or {},
    }


def _analysis_envelope(result: dict) -> dict:
    blocks = result.get("blocks") or []
    is_error = bool(blocks) and blocks[0].get("type") == "error"
    return {
        "ok": not is_error,
        "blocks": blocks,
        "steps": result.get("steps") or [],
        "saved_datasets": [],
        "stdout": "",
        "stderr": "",
        "error": (blocks[0].get("content") if is_error else None),
        "traceback": None,
        "session": {},
        "duration_ms": 0,
        "title": result.get("title"),
    }


def _resolve_param_columns(params: dict, dataset_id: str | None, manager: Any, keep: tuple = ()) -> dict:
    """Map param values that are variable *labels* to their column names.

    Pipeline/recipe JSON is hand-written and the UI shows friendly labels, so a
    user naturally types ``"Sex"`` instead of the column name ``sex``. Resolve
    unambiguous labels (a label is skipped if it is shared by several columns).
    The parameters named in ``keep`` are left alone (they hold something other than a column).
    """
    if not params or not dataset_id or manager is None:
        return params
    try:
        variables = (manager.meta(dataset_id) or {}).get("variables") or []
    except Exception:
        return params

    names = {v.get("name") for v in variables if v.get("name")}
    label_counts: dict[str, int] = {}
    label_to_name: dict[str, str] = {}
    for v in variables:
        name, label = v.get("name"), v.get("label")
        if not name or not label or label == name:
            continue
        label_counts[label] = label_counts.get(label, 0) + 1
        label_to_name[label] = name
    ambiguous = {lbl for lbl, n in label_counts.items() if n > 1}

    def fix(value: Any) -> Any:
        if isinstance(value, str):
            if value not in names and value in label_to_name and value not in ambiguous:
                return label_to_name[value]
            return value
        if isinstance(value, list):
            return [fix(v) for v in value]
        return value

    return {k: (v if k in keep else fix(v)) for k, v in params.items()}


def run_recipe(
    recipe: dict,
    datasets_manager: Any,
    *,
    timeout: float | None = None,
    record: bool = True,
) -> dict:
    """Execute one recipe and return a result envelope."""
    kind = (recipe or {}).get("kind")
    if kind == "script":
        language = recipe.get("language") or "python"
        try:
            env = script_runner.run(
                recipe.get("source") or "",
                datasets_manager=datasets_manager,
                dataset_id=recipe.get("dataset_id"),
                extra_datasets=recipe.get("datasets") or [],
                params=recipe.get("params") or {},
                language=language,
                timeout=timeout or recipe.get("timeout"),
                seed=recipe.get("seed"),
            )
        except script_runner.ScriptError as exc:
            env = {
                "ok": False,
                "blocks": [{"type": "error", "content": str(exc)}],
                "steps": [],
                "saved_datasets": [],
                "stdout": "",
                "stderr": "",
                "error": str(exc),
                "traceback": None,
                "session": {},
                "duration_ms": 0,
            }
        if record:
            try:
                datasets_manager.log_run(
                    kind="script",
                    ref=language,
                    title=recipe.get("title") or "Script",
                    dataset_id=recipe.get("dataset_id"),
                    language=language,
                    params=recipe.get("params") or {},
                    source=recipe.get("source"),
                    status="done" if env.get("ok") else "error",
                    duration_ms=env.get("duration_ms"),
                    seed=recipe.get("seed"),
                )
            except Exception:  # pragma: no cover — logging must never fail a run
                pass
        return env

    # Default: analysis (analyzer logs the run itself).
    from analyzer import analyze

    from analyzer import TEST_REGISTRY

    roles = ((TEST_REGISTRY.get(recipe.get("test_id") or "") or {}).get("spec") or {}).get("roles") or []
    # A multiple-response set is named, not a column: a set named like a variable's label stays a set.
    resolved = _resolve_param_columns(
        recipe.get("params") or {}, recipe.get("dataset_id"), datasets_manager,
        keep=tuple(r["name"] for r in roles if r.get("kind") == "mr_set"),
    )
    result = analyze(
        recipe.get("test_id") or "",
        recipe.get("dataset_id") or "",
        resolved,
        datasets_manager,
    )
    env = _analysis_envelope(result)
    if recipe.get("title"):
        env["title"] = recipe["title"]
    return env


def run_batch(
    recipes: list[dict],
    datasets_manager: Any,
    *,
    stop_on_error: bool = False,
    timeout: float | None = None,
    record: bool = True,
) -> dict:
    """Run recipes sequentially and return per-recipe results + a summary."""
    results: list[dict] = []
    for recipe in recipes or []:
        env = run_recipe(recipe, datasets_manager, timeout=timeout, record=record)
        env["recipe"] = {
            "kind": recipe.get("kind"),
            "title": recipe.get("title") or recipe.get("test_id") or recipe.get("language"),
            "test_id": recipe.get("test_id"),
            "dataset_id": recipe.get("dataset_id"),
        }
        results.append(env)
        if stop_on_error and not env.get("ok"):
            break

    total = len(recipes or [])
    ran = len(results)
    ok = sum(1 for r in results if r.get("ok"))
    return {
        "results": results,
        "summary": {
            "total": total,
            "ran": ran,
            "ok": ok,
            "failed": ran - ok,
            "skipped": total - ran,
        },
    }
