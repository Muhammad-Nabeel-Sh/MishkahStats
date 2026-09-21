"""Generic R bridge endpoints (Phase R1).

These let domain pages and future R-backed tests call any registered R action
without a bespoke route per analysis. ``/api/r/file`` is the export channel:
an action returns ``{filename, mime, base64}`` and the frontend downloads it.
"""

from fastapi import APIRouter, HTTPException

import r_bridge
from schemas import RComputeRequest

router = APIRouter()


def _run(action: str, params: dict):
    try:
        return r_bridge.run_r(action, params or {})
    except r_bridge.RNotAvailable as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except r_bridge.RComputationError as exc:
        raise HTTPException(status_code=400, detail="; ".join(exc.errors))


@router.get("/api/r/actions")
def r_actions():
    """List the R actions registered by the bundled domain scripts."""
    try:
        return r_bridge.run_r("actions", {})
    except (r_bridge.RNotAvailable, r_bridge.RComputationError):
        return {"actions": []}


@router.post("/api/r/compute")
def r_compute(req: RComputeRequest):
    if not req.action:
        raise HTTPException(status_code=400, detail="action is required")
    return {"result": _run(req.action, req.params)}


@router.post("/api/r/file")
def r_file(req: RComputeRequest):
    """Run an action that returns a base64 file payload for download."""
    if not req.action:
        raise HTTPException(status_code=400, detail="action is required")
    result = _run(req.action, req.params)
    if not isinstance(result, dict) or not result.get("base64"):
        raise HTTPException(status_code=400, detail="action did not return a file payload")
    return {
        "filename": result.get("filename", "export"),
        "mime": result.get("mime", "application/octet-stream"),
        "base64": result["base64"],
    }
