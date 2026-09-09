"""Statistics Desktop — Python analysis engine.

FastAPI sidecar hosting DuckDB datasets + statistical computations.
The chosen port is announced on stdout as "ENGINE_PORT=<port>" for the
Tauri shell to read (use --auto-port to bind an OS-assigned port).

Run standalone:  python main.py [--port 8765] [--data-dir PATH] [--legacy-dir PATH]
"""

from __future__ import annotations

import argparse
import os
import socket
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from analyzer import analyze, list_tests
from calculators import calculate, get_spec, list_calculators
from datasets import DatasetManager
from finder import find_matching_tests, get_catalog, get_conditional
from results import _sanitize_nan


def create_app(data_dir=None, legacy_dir=None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        global _jobs_datasets
        app.state.datasets = DatasetManager(data_dir=data_dir, legacy_dir=legacy_dir)
        _jobs_datasets = app.state.datasets
        yield
        app.state.datasets.conn.close()

    app = FastAPI(title="Statistics Desktop Engine", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health():
        return {"status": "ok", "datasets": len(app.state.datasets.list_datasets())}

    @app.get("/api/datasets")
    def datasets_list():
        return app.state.datasets.list_datasets()

    @app.post("/api/datasets/import")
    async def datasets_import(file: UploadFile):
        raw = await file.read()
        try:
            return app.state.datasets.import_file(raw, file.filename or "import.csv")
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/datasets/{dataset_id}/add_column")
    def datasets_add_column(dataset_id: str, body: dict):
        try:
            return app.state.datasets.add_column(
                dataset_id, body.get("name") or "", body.get("dtype") or "VARCHAR"
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/datasets/{dataset_id}/reset")
    def datasets_reset(dataset_id: str):
        try:
            return app.state.datasets.reset(dataset_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.delete("/api/datasets/{dataset_id}")
    def datasets_delete(dataset_id: str):
        try:
            app.state.datasets.delete_dataset(dataset_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        return {"deleted": dataset_id}

    @app.get("/api/datasets/{dataset_id}/variables")
    def datasets_variables(dataset_id: str):
        try:
            return app.state.datasets.meta(dataset_id)["variables"]
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.put("/api/datasets/{dataset_id}/variables")
    def datasets_variables_update(dataset_id: str, body: dict):
        try:
            return app.state.datasets.update_variables(dataset_id, body.get("variables") or [])
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/datasets/{dataset_id}/window")
    def datasets_window(dataset_id: str, limit: int = 100000, offset: int = 0):
        try:
            return app.state.datasets.window(dataset_id, limit=limit, offset=offset)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/datasets/{dataset_id}/replace")
    def datasets_replace(dataset_id: str, body: dict):
        try:
            return app.state.datasets.replace_dataset(
                dataset_id, body.get("columns") or [], body.get("rows") or []
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/datasets/{dataset_id}/cells")
    def datasets_cells(dataset_id: str, body: dict):
        try:
            return app.state.datasets.update_cells(
                dataset_id, body.get("edits") or [], offset=body.get("offset") or 0
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.get("/api/datasets/{dataset_id}/syntax")
    def datasets_syntax(dataset_id: str):
        try:
            return app.state.datasets.syntax_log(dataset_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/datasets/{dataset_id}/transform")
    def datasets_transform(dataset_id: str, body: dict):
        try:
            return app.state.datasets.transform(dataset_id, body.get("ops") or [])
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/datasets/functions")
    def datasets_functions(query: str = "", limit: int = 1500):
        """List SQL functions available in the console (scalar/aggregate/window)."""
        return app.state.datasets.sql_functions(query=query, limit=limit)

    @app.post("/api/datasets/{dataset_id}/sql")
    def datasets_sql(dataset_id: str, body: dict):
        """Execute a single SELECT/CTE statement against the dataset.

        The active dataset is referenced as ``{src}``; other datasets by id.
        A checkpoint is saved first so "Undo last prep" can roll back.
        """
        try:
            app.state.datasets.checkpoint(dataset_id)
            meta = app.state.datasets.transform(
                dataset_id, [{"op": "sql", "sql": body.get("sql") or ""}]
            )
            meta["head"] = app.state.datasets.window(dataset_id, limit=10, offset=0)
            return meta
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except Exception as exc:  # noqa: BLE001 — DuckDB/validation errors
            # the statement never applied — drop the checkpoint we just saved
            app.state.datasets.discard_last_checkpoint(dataset_id)
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/datasets/{dataset_id}/transform/preview")
    def datasets_transform_preview(dataset_id: str, body: dict):
        try:
            return app.state.datasets.preview_transform(dataset_id, body.get("ops") or [])
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/prep/preview")
    def prep_preview(body: dict):
        """Dry-run a Data Preparation recipe (dialog params → ops → preview)."""
        from tests.preparation import preview_prep

        dataset_id = body.get("dataset_id")
        try:
            return preview_prep(
                app.state.datasets, dataset_id, body.get("test_id", ""), body.get("params") or {}
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/datasets/{dataset_id}/checkpoint")
    def datasets_checkpoint(dataset_id: str):
        try:
            return app.state.datasets.checkpoint(dataset_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/datasets/{dataset_id}/rollback")
    def datasets_rollback(dataset_id: str):
        try:
            return app.state.datasets.rollback(dataset_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/datasets/merge")
    def datasets_merge(body: dict):
        try:
            return app.state.datasets.merge(
                body.get("left"),
                body.get("right"),
                how=body.get("how") or "append",
                name=body.get("name"),
                left_on=body.get("left_on"),
                right_on=body.get("right_on"),
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/datasets/{dataset_id}/meta")
    def datasets_meta(dataset_id: str):
        try:
            return app.state.datasets.meta(dataset_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.get("/api/datasets/{dataset_id}/levels")
    def datasets_levels(dataset_id: str, column: str):
        try:
            return {"column": column, "levels": app.state.datasets.levels(dataset_id, column)}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/datasets/{dataset_id}/data")
    def datasets_data(
        dataset_id: str,
        columns: str | None = None,
        offset: int = 0,
        limit: int | None = None,
        sort: str | None = None,
    ):
        try:
            cols = [c.strip() for c in columns.split(",")] if columns else None
            payload = app.state.datasets.query_arrow(
                dataset_id, columns=cols, offset=offset, limit=limit, sort=sort
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return Response(
            content=payload,
            media_type="application/vnd.apache.arrow.stream",
        )

    @app.get("/api/jobs/{job_id}")
    def jobs_get(job_id: str):
        job = _JOBS.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Unknown job")
        if job.get("result"):
            job["result"] = _sanitize_nan(job["result"])
        return job

    @app.post("/api/jobs")
    def jobs_create(spec: dict):
        if not spec.get("test_id") or not spec.get("dataset_id"):
            raise HTTPException(status_code=400, detail="test_id and dataset_id are required")
        return create_job(spec)

    @app.get("/api/tests")
    def tests():
        return list_tests()

    @app.get("/api/tests/grouped")
    def tests_grouped():
        from analyzer import TEST_REGISTRY
        from finder import categorize_registry

        return categorize_registry(TEST_REGISTRY)

    @app.get("/api/finder/catalog")
    def finder_catalog():
        from analyzer import TEST_REGISTRY

        titles = {tid: entry["name"] for tid, entry in TEST_REGISTRY.items()}
        return get_catalog(titles, TEST_REGISTRY)

    @app.post("/api/finder/match")
    def finder_match(body: dict):
        user_input = {
            "objective": body.get("objective"),
            "dependent_var": body.get("dependent_var"),
            "independent_var": body.get("independent_var"),
            "groups": body.get("groups"),
            "relation": body.get("relation"),
            "distribution": body.get("distribution"),
        }
        matches = find_matching_tests(user_input)
        conditional = get_conditional(user_input)
        if conditional:
            question, answer_map = conditional
            return {
                "matches": matches,
                "conditional": {
                    "question": question,
                    "options": [
                        {"label": label, "tests": answer_map[label]}
                        for label in answer_map
                    ],
                },
            }
        return {"matches": matches, "conditional": None}

    @app.get("/api/calculators")
    def calculators_list():
        return list_calculators()

    @app.get("/api/calculators/{calculator_id}/spec")
    def calculator_spec(calculator_id: str):
        try:
            return get_spec(calculator_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/calculators/{calculator_id}/calculate")
    def calculator_calculate(calculator_id: str, body: dict):
        try:
            return calculate(calculator_id, body)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/calculators/effect-size-convert")
    def effect_size_convert(body: dict):
        """Convert between effect size measures (d, r, OR, f, eta2, w)."""
        import math
        conversion = body.get("conversion")
        params = body.get("params", {})
        try:
            if conversion == "d_to_r":
                d = params["d"]
                r = d / math.sqrt(d ** 2 + 4)
                return {"result": round(r, 4), "label": "r"}
            elif conversion == "r_to_d":
                r = params["r"]
                d = 2 * r / math.sqrt(1 - r ** 2)
                return {"result": round(d, 4), "label": "d"}
            elif conversion == "d_to_or":
                d = params["d"]
                or_val = math.exp(d * math.pi / math.sqrt(3))
                return {"result": round(or_val, 4), "label": "OR"}
            elif conversion == "or_to_d":
                or_val = params["or"]
                d = math.log(or_val) * math.sqrt(3) / math.pi
                return {"result": round(d, 4), "label": "d"}
            elif conversion == "eta2_to_f":
                eta2 = params["eta2"]
                f_val = math.sqrt(eta2 / (1 - eta2))
                return {"result": round(f_val, 4), "label": "f"}
            elif conversion == "f_to_eta2":
                f_val = params["f"]
                eta2 = f_val ** 2 / (1 + f_val ** 2)
                return {"result": round(eta2, 4), "label": "\u03b7\u00b2"}
            elif conversion == "r2_to_f2":
                r2 = params["r2"]
                f2 = r2 / (1 - r2)
                return {"result": round(f2, 4), "label": "f\u00b2"}
            elif conversion == "f2_to_r2":
                f2 = params["f2"]
                r2 = f2 / (1 + f2)
                return {"result": round(r2, 4), "label": "R\u00b2"}
            elif conversion == "means_to_d":
                m1, m2, sd = params["m1"], params["m2"], params["sd"]
                d = abs(m1 - m2) / sd if sd > 0 else 0
                return {"result": round(d, 4), "label": "d"}
            elif conversion == "prop_to_d":
                p1, p2 = params["p1"], params["p2"]
                from statsmodels.stats.proportion import proportion_effectsize
                d = abs(proportion_effectsize(p2, p1))
                return {"result": round(d, 4), "label": "d"}
            else:
                return {"error": f"Unknown conversion: {conversion}"}
        except Exception as e:
            return {"error": str(e)}

    @app.get("/api/study-designs")
    def study_designs_list():
        from study_designs import get_designs
        return get_designs()

    @app.get("/api/study-designs/bias-matrix")
    def study_designs_bias_matrix():
        from study_designs import get_bias_matrix
        return get_bias_matrix()

    @app.get("/api/study-designs/meta")
    def study_designs_meta():
        from study_designs import get_study_design_meta
        return get_study_design_meta()

    @app.get("/api/study-designs/detail")
    def study_design_detail_query(name: str = "", id: str = ""):
        """Detail lookup by query param — ids are preferred (stable slugs);
        names are supported for backward compatibility, including names
        containing '/' which cannot be path segments."""
        from study_designs import get_design, get_design_by_id, get_outcome_measure
        if id:
            d = get_design_by_id(id)
        else:
            d = get_design(name)
        if d is None:
            raise HTTPException(status_code=404, detail=f"Design not found: {id or name}")
        d["outcome_measures"] = get_outcome_measure(d["name"])
        return d

    @app.get("/api/study-designs/by-id/{design_id}")
    def study_design_get_by_id(design_id: str):
        from study_designs import get_design_by_id, get_outcome_measure
        d = get_design_by_id(design_id)
        if d is None:
            raise HTTPException(status_code=404, detail=f"Design not found: {design_id}")
        d["outcome_measures"] = get_outcome_measure(d["name"])
        return d

    @app.get("/api/study-designs/{design_name}")
    def study_design_get(design_name: str):
        from study_designs import get_design, get_outcome_measure
        d = get_design(design_name)
        if d is None:
            raise HTTPException(status_code=404, detail=f"Design not found: {design_name}")
        d["outcome_measures"] = get_outcome_measure(design_name)
        return d

    @app.post("/api/study-designs/bias-checklist")
    def study_designs_bias_checklist(body: dict):
        from study_designs import get_bias_checklist, get_design_by_id
        design_id = body.get("design_id", "")
        name = body.get("design_name", "")
        if design_id:
            d = get_design_by_id(design_id)
            name = d["name"] if d else name
        return get_bias_checklist(name)

    @app.post("/api/study-designs/compute")
    def study_designs_compute(body: dict):
        from study_designs import compute_outcome, get_design_by_id
        design_id = body.get("design_id", "")
        name = body.get("design_name", "")
        if design_id:
            d = get_design_by_id(design_id)
            name = d["name"] if d else name
        try:
            return compute_outcome(name, body.get("params", {}))
        except Exception as e:
            return {"error": str(e)}

    @app.post("/api/study-designs/wizard")
    def study_designs_wizard(body: dict):
        from study_designs import get_wizard_recommendations
        return get_wizard_recommendations(body)

    @app.post("/api/solved-examples/compute")
    def solved_examples_compute(body: dict):
        from solved_examples import compute_example
        try:
            return compute_example(body.get("test_id", ""), body.get("params", {}))
        except Exception as e:
            return {"error": str(e)}

    @app.post("/api/explorers/compute")
    def explorers_compute(body: dict):
        from explorers import compute_explorer
        return compute_explorer(body.get("name", ""), body.get("params") or {})

    @app.post("/api/analyze")
    def analyze_endpoint(spec: dict):
        test_id = spec.get("test_id")
        dataset_id = spec.get("dataset_id")
        params = spec.get("params") or {}
        if not test_id or not dataset_id:
            raise HTTPException(status_code=400, detail="test_id and dataset_id are required")
        if spec.get("async"):
            return create_job(spec)
        return _sanitize_nan(analyze(test_id, dataset_id, params, app.state.datasets))

    # ── Graph Explorer (pre-built teaching graphs) ──────────────────────────

    @app.get("/api/graph/explorer/catalog")
    def graph_explorer_catalog():
        from graphs import get_catalog
        return {"categories": get_catalog()}

    @app.post("/api/graph/explorer/render")
    def graph_explorer_render(body: dict):
        from graphs import render_graph
        graph_id = body.get("graph_id", "")
        controls = body.get("controls") or {}
        dataset = None
        dataset_id = body.get("dataset_id")
        if dataset_id:
            try:
                dataset = app.state.datasets.get_df(dataset_id)
            except (KeyError, ValueError):
                dataset = None
        try:
            return render_graph(graph_id, controls, dataset)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown graph: {graph_id}")

    # ── Graph Builder (charts on user data) ─────────────────────────────────

    @app.get("/api/graph/builder/catalog")
    def graph_builder_catalog():
        from graph_builder import get_catalog
        return {"categories": get_catalog()}

    def _builder_dataframe(dataset_id: str, max_rows: int | None = None):
        """Load a dataset as a pandas DataFrame for the Builder (or 403 if
        the dataset is too large / missing)."""
        from datasets import MAX_IN_MEMORY_ROWS
        if max_rows is None:
            max_rows = MAX_IN_MEMORY_ROWS
        try:
            return app.state.datasets.get_df(dataset_id, max_rows=max_rows)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/graph/builder/render")
    def graph_builder_render(body: dict):
        from graph_builder import make_chart
        dataset_id = body.get("dataset_id")
        chart_type = body.get("chart_type", "")
        mapping = body.get("mapping") or {}
        opts = body.get("opts") or {}
        if not dataset_id:
            raise HTTPException(status_code=400, detail="dataset_id is required")
        df = _builder_dataframe(dataset_id)
        try:
            return {"plotly": make_chart(df, chart_type, mapping, opts)}
        except Exception as exc:  # noqa: BLE001 — chart construction errors surface as figures
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/graph/builder/preview")
    def graph_builder_preview(body: dict):
        """Same as render but caps the rows so live re-preview stays fast."""
        from graph_builder import make_chart
        dataset_id = body.get("dataset_id")
        chart_type = body.get("chart_type", "")
        mapping = body.get("mapping") or {}
        opts = body.get("opts") or {}
        if not dataset_id:
            raise HTTPException(status_code=400, detail="dataset_id is required")
        df = _builder_dataframe(dataset_id, max_rows=body.get("max_rows", 20000))
        try:
            return {"plotly": make_chart(df, chart_type, mapping, opts)}
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail=str(exc))

    return app


_job_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="analyze")
_JOBS: dict[str, dict] = {}


def create_job(spec: dict) -> dict:
    from analyzer import analyze

    job_id = str(uuid.uuid4())
    _JOBS[job_id] = {"status": "running", "result": None, "error": None}

    def worker():
        try:
            result = analyze(
                spec.get("test_id"),
                spec.get("dataset_id"),
                spec.get("params") or {},
                _jobs_datasets,
            )
            _JOBS[job_id] = {"status": "done", "result": _sanitize_nan(result), "error": None}
        except Exception as exc:  # pragma: no cover
            _JOBS[job_id] = {"status": "error", "result": None, "error": str(exc)}

    _job_executor.submit(worker)
    return {"job_id": job_id}


_jobs_datasets = None  # bound at startup (see lifespan)


def bind_random_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main():
    parser = argparse.ArgumentParser(description="Statistics Desktop engine")
    parser.add_argument("--port", type=int, default=int(os.environ.get("ENGINE_PORT", "8765")))
    parser.add_argument("--auto-port", action="store_true", help="bind an OS-assigned port and announce it")
    parser.add_argument("--data-dir", default=os.environ.get("STATSDESKTOP_DATA_DIR"))
    parser.add_argument("--legacy-dir", default=os.environ.get("STATSDESKTOP_LEGACY_DATASETS"))
    args = parser.parse_args()

    port = bind_random_port() if args.auto_port else args.port
    print(f"ENGINE_PORT={port}", flush=True)

    app = create_app(data_dir=args.data_dir, legacy_dir=args.legacy_dir)
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
