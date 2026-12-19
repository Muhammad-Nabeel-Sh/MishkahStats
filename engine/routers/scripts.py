"""User-scripting endpoints (Python console; R lands next).

Scripts run in an isolated child process via ``script_runner``. Endpoints cover
the editor (run/job/cancel), discovery (SDK symbols, examples, session), code
export, and the reproducibility run log (list/get/delete/replay/code).
"""

from __future__ import annotations

import threading
import time
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

import script_runner
import recipes
from analyzer import analyze
from concurrency import SLOTS as _slots
from routers.deps import get_datasets
from schemas import (
    BatchRequest,
    RunsBatchRequest,
    ScriptExportRequest,
    ScriptRunRequest,
)
from script_examples import EXAMPLES

router = APIRouter()

_MAX_JOBS = 100
_JOB_TTL_SECONDS = 900

_lock = threading.Lock()
_JOBS: dict[str, dict] = {}


def _purge(now: float | None = None) -> None:
    now = now or time.time()
    for jid in [
        j for j, r in _JOBS.items()
        if r["status"] != "running" and now - r["created_at"] > _JOB_TTL_SECONDS
    ]:
        _JOBS.pop(jid, None)
    if len(_JOBS) > _MAX_JOBS:
        finished = sorted(
            (j for j, r in _JOBS.items() if r["status"] != "running"),
            key=lambda j: _JOBS[j]["created_at"],
        )
        for jid in finished[: len(_JOBS) - _MAX_JOBS]:
            _JOBS.pop(jid, None)


def _execute(req: ScriptRunRequest, datasets, run_id: str | None = None) -> dict:
    """Run a script and record it in the run history."""
    run_id = run_id or uuid.uuid4().hex
    try:
        envelope = script_runner.run(
            req.source,
            datasets_manager=datasets,
            dataset_id=req.dataset_id,
            extra_datasets=req.datasets,
            params=req.params,
            language=req.language,
            timeout=req.timeout,
            seed=req.seed,
            run_id=run_id,
        )
    except script_runner.ScriptError as exc:
        envelope = {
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

    if req.record:
        try:
            datasets.log_run(
                kind="script",
                ref=req.language,
                title=req.title or "Script",
                dataset_id=req.dataset_id,
                language=req.language,
                params=req.params,
                source=req.source,
                status="done" if envelope.get("ok") else "error",
                duration_ms=envelope.get("duration_ms"),
                seed=req.seed,
                engine=(envelope.get("session") or {}).get("version"),
                run_id=run_id,
            )
        except Exception:  # pragma: no cover — logging must never fail a run
            pass
    envelope["run_id"] = run_id
    return envelope


# ── run (sync + background) ─────────────────────────────────────────────────

@router.post("/api/script/run")
def script_run(req: ScriptRunRequest, datasets=Depends(get_datasets)):
    if not (req.source or "").strip():
        raise HTTPException(status_code=400, detail="source is required")
    if not _slots.acquire(timeout=1):
        raise HTTPException(status_code=429, detail="server busy — too many scripts running")
    try:
        return _execute(req, datasets)
    finally:
        _slots.release()


def _job_worker(run_id: str, req: ScriptRunRequest, datasets) -> None:
    if not _slots.acquire(timeout=1):
        with _lock:
            _JOBS[run_id] = {
                "status": "error", "result": None,
                "error": "server busy — too many scripts running",
                "created_at": _JOBS.get(run_id, {}).get("created_at", time.time()),
            }
        return
    try:
        envelope = _execute(req, datasets, run_id=run_id)
        with _lock:
            _JOBS[run_id] = {
                "status": "done",
                "result": envelope,
                "error": None if envelope.get("ok") else envelope.get("error"),
                "created_at": _JOBS[run_id]["created_at"],
            }
    except Exception as exc:  # noqa: BLE001 — surface failures to the client
        with _lock:
            _JOBS[run_id] = {
                "status": "error", "result": None, "error": str(exc),
                "created_at": _JOBS[run_id]["created_at"],
            }
    finally:
        _slots.release()


@router.post("/api/script/jobs")
def script_jobs(
    req: ScriptRunRequest,
    background_tasks: BackgroundTasks,
    datasets=Depends(get_datasets),
):
    if not (req.source or "").strip():
        raise HTTPException(status_code=400, detail="source is required")
    run_id = uuid.uuid4().hex
    with _lock:
        _JOBS[run_id] = {
            "status": "running", "result": None, "error": None,
            "created_at": time.time(), "language": req.language,
        }
    background_tasks.add_task(_job_worker, run_id, req, datasets)
    return {"run_id": run_id}


@router.get("/api/script/jobs/{run_id}")
def script_job_get(run_id: str):
    _purge()
    job = _JOBS.get(run_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Unknown script job")
    return job


@router.post("/api/script/jobs/{run_id}/cancel")
def script_job_cancel(run_id: str):
    cancelled = script_runner.cancel(run_id)
    with _lock:
        job = _JOBS.get(run_id)
        if job and cancelled:
            job["status"] = "error"
            job["error"] = "cancelled"
    return {"cancelled": cancelled}


# ── discovery ───────────────────────────────────────────────────────────────

@router.get("/api/script/sdk")
def script_sdk():
    from scripting import statsdesk

    symbols = []
    for name in statsdesk.__all__:
        obj = getattr(statsdesk, name, None)
        doc = (getattr(obj, "__doc__", None) or "").strip().split("\n")[0]
        symbols.append({
            "name": name,
            "kind": "function" if callable(obj) else "value",
            "doc": doc,
        })
    r_symbols = [
        {"name": "data", "kind": "value", "doc": "active dataset as an R data.frame"},
        {"name": "datasets", "kind": "value", "doc": "named list of other datasets"},
        {"name": "params", "kind": "value", "doc": "run options"},
        {"name": "dataset_name", "kind": "value", "doc": "active dataset id"},
        {"name": "sd_text", "kind": "function", "doc": "append a text block"},
        {"name": "sd_info", "kind": "function", "doc": "append an info block"},
        {"name": "sd_success", "kind": "function", "doc": "append a success block"},
        {"name": "sd_warning", "kind": "function", "doc": "append a warning block"},
        {"name": "sd_error", "kind": "function", "doc": "append an error block"},
        {"name": "sd_table", "kind": "function", "doc": "append a table block from a data.frame"},
        {"name": "sd_figure", "kind": "function", "doc": "append a ggplot figure block"},
        {"name": "sd_plot", "kind": "function", "doc": "append a base-graphics figure: sd_plot({ ... })"},
        {"name": "sd_show", "kind": "function", "doc": "print an object as a text block"},
        {"name": "sd_save", "kind": "function", "doc": "save a data.frame back to the app"},
    ]
    return {
        "symbols": symbols,
        "r_symbols": r_symbols,
        "languages": ["python", "r"],
    }


@router.get("/api/script/examples")
def script_examples():
    return {"examples": EXAMPLES}


@router.get("/api/script/session")
def script_session():
    from scripting import statsdesk

    info = statsdesk.session()
    try:
        import r_bridge

        info["r"] = r_bridge.r_session()
    except Exception as exc:  # pragma: no cover
        info["r"] = {"r_available": False, "error": str(exc)}
    return info


@router.post("/api/script/export")
def script_export(req: ScriptExportRequest):
    is_r = str(req.language).lower() == "r"
    code = script_runner.export_source(req.source, "r" if is_r else "python")
    ext = ".R" if is_r else ".py"
    filename = req.filename or "statistics_script"
    if not filename.lower().endswith(ext.lower()):
        filename += ext
    return {"filename": filename, "code": code, "language": req.language}


# ── run history (replay + code export) ──────────────────────────────────────

@router.get("/api/runs")
def runs_list(limit: int = 100, kind: str | None = None, datasets=Depends(get_datasets)):
    return {"runs": datasets.list_runs(limit=limit, kind=kind)}


@router.get("/api/runs/{run_id}")
def runs_get(run_id: str, datasets=Depends(get_datasets)):
    rec = datasets.get_run(run_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Unknown run")
    return rec


@router.delete("/api/runs/{run_id}")
def runs_delete(run_id: str, datasets=Depends(get_datasets)):
    return {"deleted": datasets.delete_run(run_id)}


@router.post("/api/runs/clear")
def runs_clear(datasets=Depends(get_datasets)):
    return {"cleared": datasets.clear_runs()}


def _run_code(rec: dict, datasets=None) -> dict:
    """Generate runnable Python for a run record."""
    if rec.get("kind") == "script" or rec.get("source"):
        return {
            "language": rec.get("language") or "python",
            "code": script_runner.export_source(rec.get("source") or "", rec.get("language") or "python"),
        }
    params = rec.get("params") or {}
    import analyzer

    if (analyzer.TEST_REGISTRY.get(rec.get("ref") or "") or {}).get("mr_sets"):
        # The SDK needs the set's definition, not its name (see syntax_export.analysis_code).
        import syntax_export

        try:
            return syntax_export.analysis_code(datasets, rec["ref"], rec.get("dataset_id"), params, run=rec)
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    # A key from a stored run (perhaps from a shared project) is data, never code: only a plain
    # name becomes a keyword; any other key goes into a ** dictionary, as a quoted string.
    import keyword

    plain = {k: v for k, v in params.items()
             if isinstance(k, str) and k.isidentifier() and not keyword.iskeyword(k) and k != "data"}
    other = {str(k): v for k, v in params.items() if k not in plain}
    parts = [f"{k}={v!r}" for k, v in plain.items()]
    if other:
        parts.append(f"**{other!r}")
    args = ", ".join(parts)
    ref = rec.get("ref") or ""
    call = f'analyze("{ref}", data=data' + (f", {args}" if args else "") + ")"
    code = (
        "# Reproduces this analysis with the statsdesk SDK.\n"
        "# Load the dataset first, e.g. `data = pd.read_csv(...)`, then:\n"
        f"{call}\n"
    )
    return {"language": "python", "code": code}


@router.get("/api/runs/{run_id}/code")
def runs_code(run_id: str, datasets=Depends(get_datasets)):
    rec = datasets.get_run(run_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Unknown run")
    return _run_code(rec, datasets)


@router.post("/api/runs/{run_id}/replay")
def runs_replay(run_id: str, datasets=Depends(get_datasets)):
    rec = datasets.get_run(run_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Unknown run")

    if rec.get("kind") == "script" or rec.get("source"):
        req = ScriptRunRequest(
            language=rec.get("language") or "python",
            source=rec.get("source") or "",
            dataset_id=rec.get("dataset_id"),
            params=rec.get("params") or {},
            seed=rec.get("seed"),
            title=rec.get("title"),
        )
        return _execute(req, datasets)

    if not _slots.acquire(timeout=1):
        raise HTTPException(status_code=429, detail="server busy — try again shortly")
    try:
        result = analyze(
            rec.get("ref") or "",
            rec.get("dataset_id") or "",
            rec.get("params") or {},
            datasets,
        )
    finally:
        _slots.release()
    return {
        "ok": True,
        "blocks": result.get("blocks", []),
        "steps": result.get("steps", []),
        "stdout": "",
        "stderr": "",
        "error": None,
        "saved_datasets": [],
        "session": {},
        "duration_ms": 0,
        "title": result.get("title"),
    }


@router.get("/api/runs/{run_id}/recipe")
def runs_recipe(run_id: str, datasets=Depends(get_datasets)):
    """Export a run as an executable recipe (usable by the batch runner/CLI)."""
    rec = datasets.get_run(run_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Unknown run")
    return recipes.recipe_from_run(rec)


# ── batch automation ────────────────────────────────────────────────────────

@router.post("/api/script/batch")
def script_batch(req: BatchRequest, datasets=Depends(get_datasets)):
    """Run a list of recipes sequentially; returns per-recipe results + summary."""
    if not req.recipes:
        raise HTTPException(status_code=400, detail="recipes is required")
    if not _slots.acquire(timeout=1):
        raise HTTPException(status_code=429, detail="server busy — try again shortly")
    try:
        return recipes.run_batch(
            req.recipes,
            datasets,
            stop_on_error=req.stop_on_error,
            timeout=req.timeout,
            record=req.record,
        )
    finally:
        _slots.release()


@router.post("/api/runs/batch")
def runs_batch(req: RunsBatchRequest, datasets=Depends(get_datasets)):
    """Re-run selected run-history records as a batch."""
    if not req.run_ids:
        raise HTTPException(status_code=400, detail="run_ids is required")
    batch = [
        recipes.recipe_from_run(rec)
        for rec in (datasets.get_run(rid) for rid in req.run_ids)
        if rec is not None
    ]
    if not batch:
        raise HTTPException(status_code=404, detail="No known runs in run_ids")
    if not _slots.acquire(timeout=1):
        raise HTTPException(status_code=429, detail="server busy — try again shortly")
    try:
        return recipes.run_batch(
            batch,
            datasets,
            stop_on_error=req.stop_on_error,
            timeout=req.timeout,
        )
    finally:
        _slots.release()
