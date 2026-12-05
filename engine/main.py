"""Mishkah Stats — Python analysis engine.

FastAPI sidecar hosting DuckDB datasets + statistical computations.
Once the dataset store is open, the chosen port is announced on stdout as
"ENGINE_PORT=<port>" for the Tauri shell to read (use --auto-port to bind an
OS-assigned port); if it cannot be opened, "ENGINE_ERROR=<reason>" instead.

Run standalone:  python main.py [--port 8765] [--data-dir PATH] [--legacy-dir PATH]
"""

from __future__ import annotations

import argparse
import os
import re
import socket
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import job_queue
import provenance
import r_bridge
from datasets import DatasetManager
from routers.deps import install_exception_handlers
from security import EngineGuard, allowed_origins, take_token
from routers import (
    automation,
    calculators,
    datasets,
    distributions,
    epidemiology,
    examples,
    graphs,
    health,
    jobs,
    meta,
    output,
    r_compute,
    report,
    scripts,
    study_designs,
    tests,
)


def startup_error_message(exc: Exception) -> str:
    """One line for the person using the app: what stopped the engine starting."""
    text = str(exc)
    if "used by another process" in text or "already open" in text or "Conflicting lock" in text:
        holder = re.search(r"PID (\d+)", text)
        who = f" (process {holder.group(1)})" if holder else ""
        return (f"Another Mishkah Stats engine{who} has your datasets open, and only one can use "
                "them at a time. Close it, then start the app again.")
    first_line = text.strip().splitlines()[0] if text.strip() else type(exc).__name__
    return f"The engine could not open your datasets: {first_line}"


def create_app(data_dir=None, legacy_dir=None, token: str | None = None, announce_port: int | None = None) -> FastAPI:
    """``announce_port``: print the startup handshake the desktop shell reads.

    The port is announced only once the dataset store is open. An engine that
    cannot open it prints ``ENGINE_ERROR=<reason>`` instead, so the shell never
    points the app at a port nothing will ever listen on.
    """

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            app.state.datasets = DatasetManager(data_dir=data_dir, legacy_dir=legacy_dir)
        except Exception as exc:
            if announce_port is not None:
                print(f"ENGINE_ERROR={startup_error_message(exc)}", flush=True)
            raise
        # Analysis modules: the bundled ones and those installed in the data folder.
        import module_sdk
        from analyzer import TEST_REGISTRY as _REG
        from pathlib import Path as _Path

        module_sdk.load_all(_REG, _Path(app.state.datasets.data_dir) / "modules")
        if announce_port is not None:
            print(f"ENGINE_PORT={announce_port}", flush=True)
        from scheduler import Scheduler

        app.state.scheduler = Scheduler(app.state.datasets)
        app.state.scheduler.start()
        # Start the first persistent R worker now so the first R-backed
        # analysis does not pay the start-up cost.
        r_bridge.warm_pool()
        yield
        job_queue.shutdown()  # cancels queued/running jobs, kills their R work
        r_bridge.shutdown_pool()
        app.state.scheduler.stop()
        app.state.datasets.conn.close()

    app = FastAPI(title="Mishkah Stats Engine", version=provenance.APP_VERSION, lifespan=lifespan)
    origins = allowed_origins()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    # Added last so it runs first (outermost): reject foreign origins, hosts and
    # unauthenticated requests before CORS or any route sees them.
    app.add_middleware(EngineGuard, token=token, origins=origins)
    install_exception_handlers(app)

    app.include_router(health.router)
    app.include_router(datasets.router)
    app.include_router(jobs.router)
    app.include_router(tests.router)
    app.include_router(calculators.router)
    app.include_router(distributions.router)
    app.include_router(study_designs.router)
    app.include_router(examples.router)
    app.include_router(graphs.router)
    app.include_router(epidemiology.router)
    app.include_router(meta.router)
    app.include_router(output.router)
    app.include_router(r_compute.router)
    app.include_router(report.router)
    app.include_router(scripts.router)
    app.include_router(automation.router)
    from routers import modules as _modules

    app.include_router(_modules.router)

    return app


def bind_random_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main():
    parser = argparse.ArgumentParser(description="Mishkah Stats engine")
    parser.add_argument("--port", type=int, default=int(os.environ.get("ENGINE_PORT", "8765")))
    parser.add_argument("--auto-port", action="store_true", help="bind an OS-assigned port and announce it")
    parser.add_argument("--data-dir", default=os.environ.get("MISHKAH_DATA_DIR") or os.environ.get("STATSDESKTOP_DATA_DIR"))
    parser.add_argument("--legacy-dir", default=os.environ.get("MISHKAH_LEGACY_DATASETS") or os.environ.get("STATSDESKTOP_LEGACY_DATASETS"))
    # Headless automation (no server): run a script / recipe / batch and exit.
    parser.add_argument("--run-script", metavar="PATH", help="run a Python or R script file and exit")
    parser.add_argument("--run-recipe", metavar="PATH", help="run a recipe JSON file (or list) and exit")
    parser.add_argument("--run-batch", metavar="PATH", help="run a batch JSON file and exit")
    parser.add_argument("--dataset", help="dataset id for --run-script")
    parser.add_argument("--language", default="python", choices=["python", "r"])
    parser.add_argument("--out", metavar="FILE", help="write results to FILE (.html report, or JSON)")
    parser.add_argument("--timeout", type=float, default=None, help="per-run timeout in seconds")
    parser.add_argument("--stop-on-error", action="store_true", help="halt a batch on the first failure")
    parser.add_argument("--no-record", action="store_true", help="do not write to the run history")
    args = parser.parse_args()

    if args.run_script or args.run_recipe or args.run_batch:
        from cli import run_headless

        raise SystemExit(run_headless(args))

    token = take_token()
    port = bind_random_port() if args.auto_port else args.port
    if token is None:
        print("engine: no MISHKAH_TOKEN set; running in browser-dev mode "
              "(Origin/Host checks only)", flush=True)

    app = create_app(data_dir=args.data_dir, legacy_dir=args.legacy_dir, token=token, announce_port=port)
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
