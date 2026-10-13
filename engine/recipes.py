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

    result = analyze(
        recipe.get("test_id") or "",
        recipe.get("dataset_id") or "",
        recipe.get("params") or {},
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
