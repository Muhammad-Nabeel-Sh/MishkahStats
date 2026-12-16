"""Output log and project-file endpoints.

The Output page's results are persisted across restarts.

The frontend keeps its ``runs`` store as the working copy and syncs changes
here (upsert / delete / reorder). Each launch starts fresh: the frontend moves
the previous log to the archive, and the user can restore it from there.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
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


# Registered before the /api/output/{entry_id} routes so "archive" is not read as an id.
@router.post("/api/output/archive")
def output_archive(datasets=Depends(get_datasets)):
    """Start a fresh session: set the current log aside (no autosave: nothing new to save)."""
    return datasets.archive_output()


@router.get("/api/output/archive")
def output_archive_info(datasets=Depends(get_datasets)):
    return {"count": datasets.output_archive_count()}


@router.post("/api/output/archive/restore")
def output_archive_restore(datasets=Depends(get_datasets)):
    entries = datasets.restore_output_archive()
    project.autosave(datasets)
    return {"entries": entries}


@router.delete("/api/output/archive")
def output_archive_clear(datasets=Depends(get_datasets)):
    return {"deleted": datasets.clear_output_archive()}


@router.put("/api/output/{entry_id}")
def output_upsert(entry_id: str, req: OutputEntryRequest, datasets=Depends(get_datasets)):
    out = datasets.upsert_output({**req.entry, "id": entry_id}, req.position)
    project.autosave(datasets)
    return out


@router.delete("/api/output/{entry_id}")
def output_delete(entry_id: str, datasets=Depends(get_datasets)):
    out = {"deleted": datasets.delete_output(entry_id)}
    project.autosave(datasets)
    return out


@router.post("/api/output/order")
def output_order(req: OutputOrderRequest, datasets=Depends(get_datasets)):
    out = {"ordered": datasets.order_output(req.ids)}
    project.autosave(datasets)
    return out


@router.post("/api/output/clear")
def output_clear(datasets=Depends(get_datasets)):
    out = {"cleared": datasets.clear_output()}
    project.autosave(datasets)
    return out


# ── project files (.mishkah) ─────────────────────────────────────────────────

@router.get("/api/project/contents")
def project_contents(datasets=Depends(get_datasets)):
    """What saving would write, and the user's datasets it would leave out."""
    return project.project_contents(datasets)


@router.get("/api/project/export")
def project_export(dataset_ids: str | None = None, include: list[str] = Query(default=[]),
                   datasets=Depends(get_datasets)):
    """Download the project: datasets used by the Output log (or ``dataset_ids``), the data tables and
    the reports, and the ones named in ``include``."""
    ids = [d for d in dataset_ids.split(",") if d] if dataset_ids else None
    payload = project.export_project(datasets, ids, include)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    return Response(
        content=payload,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="analysis-{stamp}.mishkah"'},
    )


@router.post("/api/project/import")
async def project_import(file: UploadFile, datasets=Depends(get_datasets)):
    """Open a project: registers its datasets and replaces the Output log."""
    raw = await file.read()
    try:
        return project.import_project(datasets, raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


class NotesRequest(BaseModel):
    notes: str


class AutosaveRequest(BaseModel):
    path: str | None = None


@router.get("/api/project/notes")
def project_notes(datasets=Depends(get_datasets)):
    return {"notes": datasets.get_project_meta("notes")}


@router.put("/api/project/notes")
def project_set_notes(req: NotesRequest, datasets=Depends(get_datasets)):
    datasets.set_project_meta("notes", req.notes)
    project.autosave(datasets)
    return {"notes": req.notes}


@router.post("/api/project/verify")
def project_verify(datasets=Depends(get_datasets)):
    """Re-run every saved result and compare its numbers (reproducibility check)."""
    from analyzer import analyze

    return project.verify_project(datasets, analyze)


@router.get("/api/project/autosave")
def project_autosave_get(datasets=Depends(get_datasets)):
    return {"path": datasets.get_project_meta("autosave_path") or None}


@router.put("/api/project/autosave")
def project_autosave_set(req: AutosaveRequest, datasets=Depends(get_datasets)):
    """Keep a project file up to date at ``path`` (``.mishkah``); null turns it off."""
    try:
        path = project.set_autosave(datasets, req.path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"path": path}


class SignRequest(BaseModel):
    ref: str
    signer: str
    meaning: str
    comment: str = ""


@router.get("/api/audit")
def audit_list(limit: int = 500, datasets=Depends(get_datasets)):
    """The audit trail, newest first, and whether its hash chain is intact."""
    import audit_trail

    return {"entries": audit_trail.entries(datasets.conn, limit), "verification": audit_trail.verify(datasets.conn)}


@router.post("/api/audit/sign")
def audit_sign(req: SignRequest, datasets=Depends(get_datasets)):
    import audit_trail

    try:
        return audit_trail.sign(datasets.conn, req.ref, req.signer, req.meaning, req.comment)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/api/qualification")
def qualification_run():
    """Installation and operational qualification report (qualification.py)."""
    import qualification

    return qualification.report()
