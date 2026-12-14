"""Reporting endpoints (Phase R3) and saved report-builder documents.

``/api/report/compute`` runs a reporting R action and returns result blocks.
File exports reuse the generic ``/api/r/file`` channel with the
``export_table`` / ``export_report`` actions.
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

import project
import r_bridge
from routers.deps import get_datasets
from schemas import ReportComputeRequest

router = APIRouter()


@router.post("/api/report/compute")
def report_compute(req: ReportComputeRequest):
    import reporting_methods

    if not req.action:
        raise HTTPException(status_code=400, detail="action is required")
    try:
        r = r_bridge.run_r(req.action, req.params or {})
    except r_bridge.RNotAvailable as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except r_bridge.RComputationError as exc:
        raise HTTPException(status_code=400, detail="; ".join(exc.errors))
    return {"result": reporting_methods.assemble(req.action, r, req.params or {}), "r_result": r}


# ── report builder documents (frontend/src/lib/report) ──────────────────────

class ReportDocRequest(BaseModel):
    doc: dict


@router.get("/api/reports")
def reports_list(datasets=Depends(get_datasets)):
    """The project's report documents, in order."""
    return {"reports": datasets.list_reports()}


@router.put("/api/reports/{report_id}")
def reports_upsert(report_id: str, req: ReportDocRequest, datasets=Depends(get_datasets)):
    doc = dict(req.doc)
    doc["id"] = report_id
    try:
        out = datasets.upsert_report(doc)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    project.autosave(datasets)
    return {"id": out["id"]}


@router.delete("/api/reports/{report_id}")
def reports_delete(report_id: str, datasets=Depends(get_datasets)):
    datasets.delete_report(report_id)
    project.autosave(datasets)
    return {"deleted": report_id}
