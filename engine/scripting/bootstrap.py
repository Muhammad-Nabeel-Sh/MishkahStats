"""Child-process entrypoint that runs a user Python script with the SDK.

Invoked by ``script_runner`` as::

    python -m scripting.bootstrap --spec <spec.json>

The spec (written by the parent) carries the script source path, the dataset
Parquet paths, run options, and where to write the JSON result envelope. The
bootstrap never raises: every failure is captured into the envelope so the
engine stays alive and the UI can show a traceback.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import time
import traceback
from pathlib import Path


def _load_spec(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _seed_random(seed) -> None:
    if seed is None:
        return
    try:
        import random

        random.seed(int(seed))
    except Exception:
        pass
    try:
        import numpy as np

        np.random.seed(int(seed) % (2**32))
    except Exception:
        pass


def main() -> None:
    parser = argparse.ArgumentParser(description="Mishkah Stats script runner")
    parser.add_argument("--spec", required=True)
    args = parser.parse_args()

    spec = _load_spec(args.spec)
    result_path = Path(spec["result_path"])
    engine_dir = spec.get("engine_dir")
    if engine_dir and engine_dir not in os.sys.path:
        os.sys.path.insert(0, engine_dir)
    # Matplotlib must never try to open a GUI window in the child.
    os.environ.setdefault("MPLBACKEND", "Agg")

    started = time.time()
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    envelope: dict = {
        "ok": True,
        "blocks": [],
        "steps": [],
        "saved_datasets": [],
        "stdout": "",
        "stderr": "",
        "error": None,
        "traceback": None,
        "session": {},
        "duration_ms": 0,
    }

    _seed_random(spec.get("seed"))

    statsdesk = None
    try:
        import pandas as pd

        import statsdesk as _statsdesk

        statsdesk = _statsdesk
        statsdesk.reset()

        active = None
        if spec.get("data_path"):
            active = pd.read_parquet(spec["data_path"])
        frames = {
            name: pd.read_parquet(path)
            for name, path in (spec.get("datasets") or {}).items()
        }
        statsdesk.configure(
            dataset_name=spec.get("dataset_name"),
            data=active,
            datasets=frames,
            params=spec.get("params") or {},
            save_dir=spec.get("save_dir"),
            case_settings=spec.get("case_settings"),
        )

        source = Path(spec["source_path"]).read_text(encoding="utf-8")
        ns = statsdesk.script_namespace()
        statsdesk._script_ns = ns
        code = compile(source, spec.get("filename") or "user_script.py", "exec")

        with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
            try:
                exec(code, ns)
            finally:
                statsdesk.capture_open_figures()
    except BaseException:  # noqa: BLE001 — surface everything to the client
        envelope["ok"] = False
        tb = traceback.format_exc(limit=40)
        envelope["error"] = tb.strip().splitlines()[-1] if tb else "Script failed."
        envelope["traceback"] = tb

    if statsdesk is not None:
        envelope["blocks"] = statsdesk.blocks()
        envelope["steps"] = statsdesk.steps()
        envelope["saved_datasets"] = statsdesk.saved_datasets()
        envelope["session"] = statsdesk.session()
    if not envelope["ok"] and not any(
        b.get("type") == "error" for b in envelope["blocks"]
    ):
        envelope["blocks"].append(
            {"type": "error", "content": envelope.get("error") or "Script failed."}
        )
    envelope["stdout"] = stdout_buf.getvalue()
    envelope["stderr"] = stderr_buf.getvalue()
    envelope["duration_ms"] = int((time.time() - started) * 1000)

    try:
        result_path.write_text(
            json.dumps(envelope, default=str), encoding="utf-8"
        )
    except Exception:  # pragma: no cover — last-resort stderr dump
        import sys

        sys.stderr.write(json.dumps(envelope, default=str))


if __name__ == "__main__":
    main()
