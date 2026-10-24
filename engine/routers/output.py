"""Output log and project-file endpoints.

The Output page's results are persisted across restarts.

The frontend keeps its ``runs`` store as the working copy and syncs changes
here (upsert / delete / reorder); on start-up it loads the saved log.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

import project
from routers.deps import get_datasets

router = APIRouter()


class OutputEntryRequest(BaseModel):
    entry: dict[str, Any]
    position: int | None = None


class OutputOrderRequest(BaseModel):
    ids: list[str]


@router.get("/api/output")
def output_list(datasets=Depends(get_datasets)):
    return {"entries": datasets.list_output()}


@router.put("/api/output/{entry_id}")
def output_upsert(entry_id: str, req: OutputEntryRequest, datasets=Depends(get_datasets)):
    return datasets.upsert_output({**req.entry, "id": entry_id}, req.position)


@router.delete("/api/output/{entry_id}")
def output_delete(entry_id: str, datasets=Depends(get_datasets)):
    return {"deleted": datasets.delete_output(entry_id)}


@router.post("/api/output/order")
def output_order(req: OutputOrderRequest, datasets=Depends(get_datasets)):
    return {"ordered": datasets.order_output(req.ids)}


@router.post("/api/output/clear")
def output_clear(datasets=Depends(get_datasets)):
    return {"cleared": datasets.clear_output()}


# ── project files (.sdproj) ─────────────────────────────────────────────────

@router.get("/api/project/export")
def project_export(dataset_ids: str | None = None, datasets=Depends(get_datasets)):
    """Download the project: datasets used by the Output log (or ``dataset_ids``)."""
    ids = [d for d in dataset_ids.split(",") if d] if dataset_ids else None
    payload = project.export_project(datasets, ids)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    return Response(
        content=payload,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="analysis-{stamp}.sdproj"'},
    )


@router.post("/api/project/import")
async def project_import(file: UploadFile, datasets=Depends(get_datasets)):
    """Open a project: registers its datasets and replaces the Output log."""
    raw = await file.read()
    try:
        return project.import_project(datasets, raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
