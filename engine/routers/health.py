"""Health + root diagnostics endpoint (audit S4)."""

from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/health")
def health(request: Request):
    return {"status": "ok", "datasets": len(request.app.state.datasets.list_datasets())}