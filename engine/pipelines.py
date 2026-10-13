"""Pipelines: an ordered list of steps run over a dataset.

A pipeline is a saved automation: a starting dataset plus ordered steps
(``prep`` / ``analysis`` / ``script``). Steps reuse the recipe runner, so a
pipeline is just a sequence of recipes sharing one working dataset. If any step
is a destructive *prep* step, the pipeline runs on a **clone** of the source
dataset so the original is never mutated; the clone is returned as the output
dataset.
"""

from __future__ import annotations

from typing import Any

import recipes


def run_pipeline(
    pipeline: dict,
    datasets_manager: Any,
    *,
    record: bool = True,
    timeout: float | None = None,
) -> dict:
    source_id = pipeline.get("dataset_id")
    steps = pipeline.get("steps") or []
    has_prep = any((s or {}).get("kind") == "prep" for s in steps)

    working_id = source_id
    output_id: str | None = None
    if source_id and has_prep:
        working_id = datasets_manager.clone_dataset(source_id, f"{source_id}_pipeline")
        output_id = working_id

    results: list[dict] = []
    for step in steps:
        recipe = dict(step or {})
        if working_id:
            recipe["dataset_id"] = working_id
        env = recipes.run_recipe(recipe, datasets_manager, timeout=timeout, record=record)
        env["recipe"] = {
            "kind": recipe.get("kind"),
            "title": recipe.get("title") or recipe.get("test_id") or recipe.get("language"),
            "test_id": recipe.get("test_id"),
            "dataset_id": recipe.get("dataset_id"),
        }
        results.append(env)
        if not env.get("ok"):
            break

    total = len(steps)
    ran = len(results)
    ok = sum(1 for r in results if r.get("ok"))
    return {
        "results": results,
        "summary": {
            "total": total, "ran": ran, "ok": ok,
            "failed": ran - ok, "skipped": total - ran,
        },
        "source_dataset_id": source_id,
        "output_dataset_id": output_id,
        "working_dataset_id": working_id,
    }
