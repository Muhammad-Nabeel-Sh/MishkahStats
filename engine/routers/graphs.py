"""Graph explorer + builder endpoints (audit S4)."""

from fastapi import APIRouter, Depends, HTTPException

from datasets import DatasetManager
from routers.deps import get_datasets
from schemas import GraphBuilderPreviewRequest, GraphBuilderRequest, GraphRenderRequest

router = APIRouter()


# ── Graph Explorer (pre-built teaching graphs) ──────────────────────────────

@router.get("/api/graph/explorer/catalog")
def graph_explorer_catalog():
    from graphs import get_catalog
    return {"categories": get_catalog()}


@router.post("/api/graph/explorer/render")
def graph_explorer_render(
    body: GraphRenderRequest,
    datasets: DatasetManager = Depends(get_datasets),
):
    from graphs import render_graph
    dataset = None
    if body.dataset_id:
        try:
            dataset = datasets.get_df(body.dataset_id)
        except (KeyError, ValueError):
            dataset = None
    try:
        return render_graph(body.graph_id, body.controls, dataset)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown graph: {exc}")


# ── Graph Builder (charts on user data) ─────────────────────────────────────

PREVIEW_ROWS = 20_000


def _load(fn):
    """Run a dataset read, turning a missing / oversized dataset into a clear
    client error instead of a 500."""
    try:
        return fn()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown dataset: {exc}")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


def _build(df, body: GraphBuilderRequest) -> dict:
    from graph_builder import make_chart
    try:
        return make_chart(df, body.chart_type, body.mapping, body.opts)
    except Exception as exc:  # noqa: BLE001 — ChartError carries a user-facing message
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/api/graph/builder/catalog")
def graph_builder_catalog():
    from graph_builder import SERIES_AXES, get_catalog, get_chart_meta
    # series_charts / series_axes: charts that take several series and the
    # axes each series supplies, so the page only offers "Several series"
    # when the running engine supports it.
    return {"categories": get_catalog(), "meta": get_chart_meta(),
            "series_charts": sorted(SERIES_AXES), "series_axes": SERIES_AXES}


@router.post("/api/graph/builder/render")
def graph_builder_render(
    body: GraphBuilderRequest,
    datasets: DatasetManager = Depends(get_datasets),
):
    """Chart every row of the dataset."""
    if not body.dataset_id:
        raise HTTPException(status_code=400, detail="dataset_id is required")
    df = _load(lambda: datasets.get_df(body.dataset_id))
    return {"plotly": _build(df, body)}


@router.post("/api/graph/builder/preview")
def graph_builder_preview(
    body: GraphBuilderPreviewRequest,
    datasets: DatasetManager = Depends(get_datasets),
):
    """Same as render, but a large dataset is reduced to a random sample so
    live re-preview stays fast. ``sampled`` reports when that happened."""
    if not body.dataset_id:
        raise HTTPException(status_code=400, detail="dataset_id is required")
    cap = body.max_rows or PREVIEW_ROWS
    df, total = _load(lambda: datasets.get_df_sample(body.dataset_id, cap))
    if total > len(df):
        body.opts = {**(body.opts or {}), "_sampled": True}
    out = {"plotly": _build(df, body)}
    if total > len(df):
        out["sampled"] = {"shown": len(df), "total": total}
    return out
