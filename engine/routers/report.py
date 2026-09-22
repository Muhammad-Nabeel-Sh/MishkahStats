"""Reporting endpoints (Phase R3).

``/api/report/compute`` runs a reporting R action and returns result blocks.
File exports reuse the generic ``/api/r/file`` channel with the
``export_table`` / ``export_report`` actions.
"""

from fastapi import APIRouter, HTTPException

import r_bridge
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
