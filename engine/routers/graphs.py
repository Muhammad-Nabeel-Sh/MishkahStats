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

def _builder_dataframe(
    datasets: DatasetManager,
    dataset_id: str,
    max_rows: int | None = None,
):
    """Load a dataset as a pandas DataFrame for the Builder (or 404/400 if
    the dataset is too large / missing)."""
    from datasets import MAX_IN_MEMORY_ROWS
    if max_rows is None:
        max_rows = MAX_IN_MEMORY_ROWS
    return datasets.get_df(dataset_id, max_rows=max_rows)


@router.get("/api/graph/builder/catalog")
def graph_builder_catalog():
    from graph_builder import get_catalog
    return {"categories": get_catalog()}


@router.post("/api/graph/builder/render")
def graph_builder_render(
    body: GraphBuilderRequest,
    datasets: DatasetManager = Depends(get_datasets),
):
    from graph_builder import make_chart
    if not body.dataset_id:
        raise HTTPException(status_code=400, detail="dataset_id is required")
    df = _builder_dataframe(datasets, body.dataset_id)
    try:
        return {"plotly": make_chart(df, body.chart_type, body.mapping, body.opts)}
    except Exception as exc:  # noqa: BLE001 — chart construction errors surface as figures
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/api/graph/builder/preview")
def graph_builder_preview(
    body: GraphBuilderPreviewRequest,
    datasets: DatasetManager = Depends(get_datasets),
):
    """Same as render but caps the rows so live re-preview stays fast."""
    from graph_builder import make_chart
    if not body.dataset_id:
        raise HTTPException(status_code=400, detail="dataset_id is required")
    df = _builder_dataframe(datasets, body.dataset_id, max_rows=body.max_rows)
    try:
        return {"plotly": make_chart(df, body.chart_type, body.mapping, body.opts)}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc))