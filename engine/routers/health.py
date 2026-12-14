"""Health + root diagnostics endpoint (audit S4)."""

import json
import platform
import threading
from concurrent.futures import Future
from concurrent.futures import TimeoutError as FutureTimeout

from fastapi import APIRouter, Request

import provenance

router = APIRouter()


@router.get("/health")
def health(request: Request):
    return {"status": "ok", "datasets": len(request.app.state.datasets.list_datasets())}


# One lookup of R's version for the engine's lifetime: R does not change
# while it runs, and a hung R must not leave a stuck thread per About call.
# At most one lookup runs at a time, on its own daemon thread.
_r_lock = threading.Lock()
_r_future: Future | None = None


def _start_r_lookup() -> Future:
    fut: Future = Future()

    def run():
        try:
            fut.set_result(provenance.r_version())
        except Exception as e:  # reported to the caller through the future
            fut.set_exception(e)

    threading.Thread(target=run, name="r-version", daemon=True).start()
    return fut


def _r_version_limited(seconds: float = 2.0) -> str | None:
    """R's version, or None if R is missing, fails or takes too long.

    A lookup still running is waited on again by the next call; a failed one
    is tried again.
    """
    global _r_future
    with _r_lock:
        if _r_future is None:
            _r_future = _start_r_lookup()
        fut = _r_future
    try:
        return fut.result(timeout=seconds)
    except FutureTimeout:
        return None
    except Exception:
        with _r_lock:
            if _r_future is fut:
                _r_future = None
        return None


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
