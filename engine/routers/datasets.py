"""Dataset CRUD + SQL/prep endpoints (audit S4).

Bare KeyError/ValueError from the DatasetManager are converted to 404/400 by
the app-level handlers, so these routes no longer carry try/except blocks.
"""

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import Response

from datasets import DatasetManager
from schemas import (
    AddColumnRequest,
    CellsRequest,
    MergeRequest,
    PrepPreviewRequest,
    ReplaceRequest,
    SqlRequest,
    TransformRequest,
    UpdateVariablesRequest,
)
from routers.deps import get_datasets

router = APIRouter()


@router.get("/api/datasets")
def datasets_list(datasets: DatasetManager = Depends(get_datasets)):
    return datasets.list_datasets()


@router.get("/api/datasets/recommended")
def datasets_recommended(test_id: str = "", datasets: DatasetManager = Depends(get_datasets)):
    """Return the preset dataset that best illustrates a given test id."""
    rec = datasets.recommended_dataset(test_id) if test_id else None
    if rec is None:
        raise HTTPException(status_code=404, detail="No recommended dataset for this analysis.")
    return rec


@router.post("/api/datasets/import")
async def datasets_import(
    file: UploadFile,
    datasets: DatasetManager = Depends(get_datasets),
):
    raw = await file.read()
    try:
        return datasets.import_file(raw, file.filename or "import.csv")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/api/datasets/{dataset_id}/add_column")
def datasets_add_column(
    dataset_id: str,
    body: AddColumnRequest,
    datasets: DatasetManager = Depends(get_datasets),
):
    return datasets.add_column(dataset_id, body.name, body.dtype)


@router.post("/api/datasets/{dataset_id}/reset")
def datasets_reset(dataset_id: str, datasets: DatasetManager = Depends(get_datasets)):
    return datasets.reset(dataset_id)


@router.delete("/api/datasets/{dataset_id}")
def datasets_delete(dataset_id: str, datasets: DatasetManager = Depends(get_datasets)):
    datasets.delete_dataset(dataset_id)
    return {"deleted": dataset_id}


@router.get("/api/datasets/{dataset_id}/variables")
def datasets_variables(dataset_id: str, datasets: DatasetManager = Depends(get_datasets)):
    return datasets.meta(dataset_id)["variables"]


@router.put("/api/datasets/{dataset_id}/variables")
def datasets_variables_update(
    dataset_id: str,
    body: UpdateVariablesRequest,
    datasets: DatasetManager = Depends(get_datasets),
):
    return datasets.update_variables(dataset_id, body.variables)


@router.get("/api/datasets/{dataset_id}/window")
def datasets_window(
    dataset_id: str,
    limit: int = 100000,
    offset: int = 0,
    datasets: DatasetManager = Depends(get_datasets),
):
    return datasets.window(dataset_id, limit=limit, offset=offset)


@router.post("/api/datasets/{dataset_id}/replace")
def datasets_replace(
    dataset_id: str,
    body: ReplaceRequest,
    datasets: DatasetManager = Depends(get_datasets),
):
    return datasets.replace_dataset(dataset_id, body.columns, body.rows)


@router.post("/api/datasets/{dataset_id}/cells")
def datasets_cells(
    dataset_id: str,
    body: CellsRequest,
    datasets: DatasetManager = Depends(get_datasets),
):
    return datasets.update_cells(dataset_id, body.edits, offset=body.offset)


@router.get("/api/datasets/{dataset_id}/syntax")
def datasets_syntax(dataset_id: str, datasets: DatasetManager = Depends(get_datasets)):
    return datasets.syntax_log(dataset_id)


@router.post("/api/datasets/{dataset_id}/transform")
def datasets_transform(
    dataset_id: str,
    body: TransformRequest,
    datasets: DatasetManager = Depends(get_datasets),
):
    return datasets.transform(dataset_id, body.ops)


@router.get("/api/datasets/functions")
def datasets_functions(
    query: str = "",
    limit: int = 1500,
    datasets: DatasetManager = Depends(get_datasets),
):
    """List SQL functions available in the console (scalar/aggregate/window)."""
    return datasets.sql_functions(query=query, limit=limit)


@router.post("/api/datasets/{dataset_id}/sql")
def datasets_sql(
    dataset_id: str,
    body: SqlRequest,
    datasets: DatasetManager = Depends(get_datasets),
):
    """Execute a single SELECT/CTE statement against the dataset.

    The active dataset is referenced as ``{src}``; other datasets by id.
    A checkpoint is saved first so "Undo last prep" can roll back.
    """
    try:
        datasets.checkpoint(dataset_id)
        meta = datasets.transform(dataset_id, [{"op": "sql", "sql": body.sql}])
        meta["head"] = datasets.window(dataset_id, limit=10, offset=0)
        return meta
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:  # noqa: BLE001 — DuckDB/validation errors
        # the statement never applied — drop the checkpoint we just saved
        datasets.discard_last_checkpoint(dataset_id)
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/api/datasets/{dataset_id}/transform/preview")
def datasets_transform_preview(
    dataset_id: str,
    body: TransformRequest,
    datasets: DatasetManager = Depends(get_datasets),
):
    return datasets.preview_transform(dataset_id, body.ops)


@router.post("/api/prep/preview")
def prep_preview(
    body: PrepPreviewRequest,
    datasets: DatasetManager = Depends(get_datasets),
):
    """Dry-run a Data Preparation recipe (dialog params → ops → preview)."""
    from tests.preparation import preview_prep

    return preview_prep(
        datasets, body.dataset_id, body.test_id, body.params
    )


@router.post("/api/datasets/{dataset_id}/checkpoint")
def datasets_checkpoint(dataset_id: str, datasets: DatasetManager = Depends(get_datasets)):
    return datasets.checkpoint(dataset_id)


@router.post("/api/datasets/{dataset_id}/rollback")
def datasets_rollback(dataset_id: str, datasets: DatasetManager = Depends(get_datasets)):
    return datasets.rollback(dataset_id)


@router.post("/api/datasets/merge")
def datasets_merge(
    body: MergeRequest,
    datasets: DatasetManager = Depends(get_datasets),
):
    return datasets.merge(
        body.left,
        body.right,
        how=body.how,
        name=body.name,
        left_on=body.left_on,
        right_on=body.right_on,
    )


@router.get("/api/datasets/{dataset_id}/meta")
def datasets_meta(dataset_id: str, datasets: DatasetManager = Depends(get_datasets)):
    return datasets.meta(dataset_id)


@router.get("/api/datasets/{dataset_id}/levels")
def datasets_levels(
    dataset_id: str,
    column: str,
    datasets: DatasetManager = Depends(get_datasets),
):
    return {"column": column, "levels": datasets.levels(dataset_id, column)}


@router.get("/api/datasets/{dataset_id}/data")
def datasets_data(
    dataset_id: str,
    columns: str | None = None,
    offset: int = 0,
    limit: int | None = None,
    sort: str | None = None,
    datasets: DatasetManager = Depends(get_datasets),
):
    cols = [c.strip() for c in columns.split(",")] if columns else None
    payload = datasets.query_arrow(
        dataset_id, columns=cols, offset=offset, limit=limit, sort=sort
    )
    return Response(
        content=payload,
        media_type="application/vnd.apache.arrow.stream",
    )