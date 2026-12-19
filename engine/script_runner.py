"""Runs user scripts in an isolated child process.

User code is **never** executed inside the FastAPI process: a crash, an
infinite loop, or an OOM would take the whole engine down. Instead the runner:

* materializes the active dataset (and any extras) to temp Parquet,
* spawns the language runtime in its own process group,
* enforces a timeout and supports cancellation (kills the whole tree),
* reads a JSON result envelope from a file (not stdout, which libraries pollute),
* imports any datasets the script produced back into the app.

Python scripts run through ``scripting/bootstrap.py`` using the engine's own
interpreter, so they can import the engine (and thus ``analyze()``/``r_call()``).
An R runner will reuse the same protocol on top of ``r_bridge``.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any

ENGINE_DIR = Path(__file__).resolve().parent
BOOTSTRAP = ENGINE_DIR / "scripting" / "bootstrap.py"

DEFAULT_TIMEOUT = 60.0
MAX_TIMEOUT = 900.0
MAX_SOURCE_CHARS = 400_000
MAX_OUTPUT_CHARS = 400_000

_LANGUAGES = {"python", "r"}


class ScriptError(RuntimeError):
    """Raised for runner-level failures (bad language, unavailable runtime)."""


# ── process registry (for cancellation) ─────────────────────────────────────

_RUNS: dict[str, dict] = {}
_RUNS_LOCK = threading.Lock()


def _safe_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", str(name)).strip("_")
    return cleaned or "dataset"


def _popen_kwargs() -> dict:
    if os.name == "nt":
        return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True}


def _kill_tree(proc: subprocess.Popen) -> None:
    """Terminate a child and everything it spawned."""
    if proc.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                capture_output=True,
                check=False,
            )
        else:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except Exception:  # pragma: no cover — best effort
        try:
            proc.kill()
        except Exception:
            pass


def _error_envelope(message: str, *, error: str | None = None, stdout: str = "",
                    stderr: str = "", duration_ms: int = 0) -> dict:
    return {
        "ok": False,
        "blocks": [{"type": "error", "content": message}],
        "steps": [],
        "saved_datasets": [],
        "stdout": stdout,
        "stderr": stderr,
        "error": error or message,
        "traceback": None,
        "session": {},
        "duration_ms": duration_ms,
    }


def _truncate(text: str, limit: int = MAX_OUTPUT_CHARS) -> str:
    if text and len(text) > limit:
        return text[:limit] + f"\n… [output truncated at {limit:,} characters]"
    return text or ""


# ── data materialization ────────────────────────────────────────────────────

def _materialize(
    manager: Any,
    dataset_id: str | None,
    extra_ids: list[str] | None,
    tmpdir: Path,
) -> tuple[str | None, dict[str, str], str | None]:
    """Write datasets to Parquet; return (active_path, {name: path}, name)."""
    active_path: str | None = None
    active_name: str | None = None
    if dataset_id and manager is not None:
        df = manager.get_df(dataset_id)
        active_path = str(tmpdir / "data.parquet")
        df.to_parquet(active_path, index=False)
        active_name = dataset_id

    frames: dict[str, str] = {}
    for did in extra_ids or []:
        if not did or did == dataset_id:
            continue
        try:
            df = manager.get_df(did)
        except Exception:
            continue
        path = str(tmpdir / f"ds_{_safe_name(did)}.parquet")
        df.to_parquet(path, index=False)
        frames[did] = path
    return active_path, frames, active_name


def _case_settings(manager: Any, dataset_id: str | None) -> dict:
    """The active dataset's Select Cases, Weight Cases, Split File and imputation settings.

    ``selected`` holds Select Cases' row mask (computed here, where the condition can be
    evaluated), so ``analyze()`` in the script can apply the settings as the app does.
    """
    out: dict[str, Any] = {"select": "", "weight": "", "split": [], "imputation": "", "selected": None}
    if not dataset_id or manager is None:
        return out
    import case_state

    state = case_state.read(manager, dataset_id)
    out.update(select=state.select, weight=state.weight, split=list(state.split), imputation=state.imputation)
    if state.select:
        try:
            out["selected"] = [bool(v) for v in manager.case_mask(dataset_id, state.select)]
        except ValueError as exc:
            out["select_error"] = str(exc)
    return out


def _import_saved(saved: list[dict], manager: Any) -> list[dict]:
    """Register datasets the script produced; return client-facing metadata."""
    import pandas as pd

    imported: list[dict] = []
    for entry in saved or []:
        path = entry.get("path")
        name = entry.get("name") or "script_output"
        if not path or not os.path.exists(path) or manager is None:
            continue
        try:
            if path.lower().endswith(".csv"):
                df = pd.read_csv(path)
            else:
                df = pd.read_parquet(path)
            dataset_id = manager.register_dataframe(df, name)
            imported.append(
                {
                    "name": name,
                    "dataset_id": dataset_id,
                    "rows": int(len(df)),
                    "cols": int(df.shape[1]),
                }
            )
        except Exception:  # pragma: no cover — never fail the run over an import
            continue
    return imported


# ── R runner (reuses the r_bridge dispatcher) ───────────────────────────────

def _materialize_csv(
    manager: Any,
    dataset_id: str | None,
    extra_ids: list[str] | None,
    tmpdir: Path,
) -> tuple[str | None, dict[str, str], str | None]:
    """Write datasets to CSV for R (no Parquet reader in the bundle)."""
    active_path: str | None = None
    active_name: str | None = None
    if dataset_id and manager is not None:
        df = manager.get_df(dataset_id)
        active_path = str(tmpdir / "data.csv")
        df.to_csv(active_path, index=False)
        active_name = dataset_id

    frames: dict[str, str] = {}
    for did in extra_ids or []:
        if not did or did == dataset_id:
            continue
        try:
            df = manager.get_df(did)
        except Exception:
            continue
        path = str(tmpdir / f"ds_{_safe_name(did)}.csv")
        df.to_csv(path, index=False)
        frames[did] = path
    return active_path, frames, active_name


def _run_r(
    source: str,
    *,
    datasets_manager: Any,
    dataset_id: str | None,
    extra_datasets: list[str] | None,
    seed: int | None,
    timeout: float,
    run_id: str,
    started: float,
) -> dict:
    import r_bridge

    tmpdir = Path(tempfile.mkdtemp(prefix="statsdesk_rscript_"))
    try:
        data_path, frames, ds_name = _materialize_csv(
            datasets_manager, dataset_id, extra_datasets, tmpdir
        )
        save_dir = tmpdir / "saved"
        save_dir.mkdir(exist_ok=True)
        r_params = {
            "source": source or "",
            "data_path": data_path,
            "datasets": frames,
            "dataset_name": ds_name,
            "case_settings": _case_settings(datasets_manager, dataset_id),
            "save_dir": str(save_dir),
            "tmp_dir": str(tmpdir),
            "seed": seed,
        }
        try:
            proc, payload = r_bridge.spawn_r("run_script", r_params)
        except r_bridge.RNotAvailable as exc:
            return _error_envelope(f"R runtime unavailable: {exc}")

        with _RUNS_LOCK:
            _RUNS[run_id] = {
                "proc": proc, "tmpdir": str(tmpdir),
                "started": started, "language": "r",
            }
        try:
            out, err = proc.communicate(input=payload, timeout=timeout)
        except subprocess.TimeoutExpired:
            r_bridge._kill(proc)
            try:
                out, err = proc.communicate(timeout=5)
            except Exception:  # pragma: no cover
                out, err = "", ""
            return _error_envelope(
                f"Script timed out after {timeout:g}s and was stopped.",
                stdout=_truncate(out or ""),
                stderr=_truncate(err or ""),
                duration_ms=int((time.time() - started) * 1000),
            )

        try:
            envelope = r_bridge.parse_envelope(out, err, "run_script", proc.returncode)
        except r_bridge.RComputationError as exc:
            return _error_envelope(
                "; ".join(exc.errors),
                stderr=_truncate(err or ""),
                duration_ms=int((time.time() - started) * 1000),
            )

        result = envelope.get("result") or {}
        blocks = list(result.get("blocks") or [])
        error_msg = result.get("error")
        if error_msg and not any(b.get("type") == "error" for b in blocks):
            blocks.append({"type": "error", "content": str(error_msg)})
        saved = _import_saved(result.get("saved") or [], datasets_manager)
        return {
            "ok": not error_msg,
            "blocks": blocks,
            "steps": [],
            "saved_datasets": saved,
            "stdout": _truncate(result.get("stdout") or ""),
            "stderr": _truncate(err or ""),
            "error": error_msg,
            "traceback": result.get("traceback"),
            "session": result.get("session") or {},
            "duration_ms": int((time.time() - started) * 1000),
            "run_id": run_id,
        }
    finally:
        with _RUNS_LOCK:
            _RUNS.pop(run_id, None)
        shutil.rmtree(tmpdir, ignore_errors=True)


# ── public API ──────────────────────────────────────────────────────────────

def run(
    source: str,
    *,
    datasets_manager: Any = None,
    dataset_id: str | None = None,
    extra_datasets: list[str] | None = None,
    params: dict[str, Any] | None = None,
    language: str = "python",
    timeout: float | None = DEFAULT_TIMEOUT,
    seed: int | None = None,
    run_id: str | None = None,
) -> dict:
    """Execute ``source`` and return a result envelope.

    The envelope mirrors the app's result contract: ``blocks``/``steps`` render
    directly, ``stdout``/``stderr`` are shown in the console, and
    ``saved_datasets`` lists datasets registered back into the app.
    """
    language = (language or "python").lower()
    if language not in _LANGUAGES:
        raise ScriptError(f"Unsupported language: {language}")
    if len(source or "") > MAX_SOURCE_CHARS:
        raise ScriptError(f"Script exceeds the {MAX_SOURCE_CHARS:,}-character limit.")

    run_id = run_id or str(uuid.uuid4())
    timeout = max(1.0, min(float(timeout or DEFAULT_TIMEOUT), MAX_TIMEOUT))
    started = time.time()

    if language == "r":
        return _run_r(
            source,
            datasets_manager=datasets_manager,
            dataset_id=dataset_id,
            extra_datasets=extra_datasets,
            seed=seed,
            timeout=timeout,
            run_id=run_id,
            started=started,
        )

    tmpdir = Path(tempfile.mkdtemp(prefix="statsdesk_script_"))
    try:
        data_path, frames, ds_name = _materialize(
            datasets_manager, dataset_id, extra_datasets, tmpdir
        )
        save_dir = tmpdir / "saved"
        save_dir.mkdir(exist_ok=True)
        src_path = tmpdir / "user_script.py"
        src_path.write_text(source or "", encoding="utf-8")

        spec = {
            "engine_dir": str(ENGINE_DIR),
            "result_path": str(tmpdir / "result.json"),
            "source_path": str(src_path),
            "filename": "user_script.py",
            "data_path": data_path,
            "datasets": frames,
            "dataset_name": ds_name,
            "case_settings": _case_settings(datasets_manager, dataset_id),
            "params": params or {},
            "save_dir": str(save_dir),
            "seed": seed,
        }
        spec_path = tmpdir / "spec.json"
        spec_path.write_text(json.dumps(spec), encoding="utf-8")

        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join(
            [str(ENGINE_DIR), env.get("PYTHONPATH", "")]
        ).strip(os.pathsep)
        env["MPLBACKEND"] = "Agg"
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONDONTWRITEBYTECODE"] = "1"

        cmd = [sys.executable, str(BOOTSTRAP), "--spec", str(spec_path)]
        proc = subprocess.Popen(
            cmd,
            cwd=str(tmpdir),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            **_popen_kwargs(),
        )
        with _RUNS_LOCK:
            _RUNS[run_id] = {
                "proc": proc,
                "tmpdir": str(tmpdir),
                "started": started,
                "language": language,
            }

        try:
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            try:
                out, err = proc.communicate(timeout=5)
            except Exception:  # pragma: no cover
                out, err = "", ""
            return _error_envelope(
                f"Script timed out after {timeout:g}s and was stopped.",
                stdout=_truncate(out or ""),
                stderr=_truncate(err or ""),
                duration_ms=int((time.time() - started) * 1000),
            )

        result_file = tmpdir / "result.json"
        if result_file.exists():
            try:
                envelope = json.loads(result_file.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                envelope = _error_envelope(
                    "Script produced an unreadable result.",
                    stderr=_truncate(err or ""),
                )
        else:
            detail = (err or out or "").strip()
            envelope = _error_envelope(
                "Script produced no result"
                + (f": {detail[:500]}" if detail else "."),
                stderr=_truncate(err or ""),
                stdout=_truncate(out or ""),
            )

        # Fold the process's own stdout/stderr into the captured streams.
        if out:
            envelope["stdout"] = _truncate((envelope.get("stdout") or "") + out)
        if err:
            envelope["stderr"] = _truncate((envelope.get("stderr") or "") + err)
        envelope.setdefault("blocks", [])
        envelope.setdefault("steps", [])
        envelope.setdefault("saved_datasets", [])
        envelope["saved_datasets"] = _import_saved(
            envelope.get("saved_datasets") or [], datasets_manager
        )
        envelope["run_id"] = run_id
        envelope.setdefault("duration_ms", int((time.time() - started) * 1000))
        return envelope
    finally:
        with _RUNS_LOCK:
            _RUNS.pop(run_id, None)
        shutil.rmtree(tmpdir, ignore_errors=True)


def cancel(run_id: str) -> bool:
    """Stop a running script (kills its whole process tree)."""
    with _RUNS_LOCK:
        handle = _RUNS.get(run_id)
    if not handle:
        return False
    _kill_tree(handle["proc"])
    return True


def active_runs() -> list[str]:
    with _RUNS_LOCK:
        return list(_RUNS.keys())


# ── code export ─────────────────────────────────────────────────────────────

_PREAMBLE = '''"""Runnable script exported by Mishkah Stats.

Run it standalone with the app's engine environment, or paste it into the
in-app Script editor. The statsdesk SDK (engine/scripting/statsdesk.py)
provides `data`, `table`, `figure`, `analyze`, `sql`, `r_call`, and
`save_dataset`.
"""

# When run outside the app, load the dataset yourself, e.g.:
#   import pandas as pd; data = pd.read_csv("your_data.csv")
'''


_R_PREAMBLE = """# Runnable R script exported by Mishkah Stats.
#
# Paste it into the in-app Script editor (language R), where `data` holds the
# active dataset and sd_table(), sd_figure(), sd_plot(), sd_text() and
# sd_save() send results to the app.
#
# When run outside the app, load the dataset yourself, e.g.:
#   data <- read.csv("your_data.csv")
"""


def export_source(source: str, language: str = "python") -> str:
    """Wrap a script body with a standalone preamble for download."""
    pre = _R_PREAMBLE if str(language).lower() == "r" else _PREAMBLE
    return pre + "\n\n" + (source or "").rstrip() + "\n"
