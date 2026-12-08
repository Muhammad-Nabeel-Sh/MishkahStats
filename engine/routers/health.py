"""Health + root diagnostics endpoint (audit S4)."""

import json
import platform
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, Request

import provenance

router = APIRouter()


@router.get("/health")
def health(request: Request):
    return {"status": "ok", "datasets": len(request.app.state.datasets.list_datasets())}


def _r_version_limited(seconds: float = 2.0) -> str | None:
    """R's version, or None if R is missing, fails or takes too long."""
    pool = ThreadPoolExecutor(max_workers=1)
    try:
        return pool.submit(provenance.r_version).result(timeout=seconds)
    except Exception:
        return None
    finally:
        pool.shutdown(wait=False)


def _r_snapshot() -> str | None:
    try:
        lock = json.loads((provenance.ENGINE_DIR / "r" / "r-lock.json").read_text(encoding="utf-8-sig"))
        return lock.get("snapshot")
    except Exception:
        return None


@router.get("/api/about")
def about():
    return {
        "app_version": provenance.APP_VERSION,
        "git_sha": provenance.git_sha(),
        "python_version": platform.python_version(),
        "r_version": _r_version_limited(),
        "r_snapshot": _r_snapshot(),
    }
