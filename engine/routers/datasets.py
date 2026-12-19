"""Dataset CRUD + SQL/prep endpoints (audit S4).

Bare KeyError/ValueError from the DatasetManager are converted to 404/400 by
the app-level handlers, so these routes no longer carry try/except blocks.
"""

from fastapi import Form, APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel
from fastapi.responses import Response

from datasets import DatasetManager
from schemas import (
    AddColumnRequest,
    CellsRequest,
    CreateDatasetRequest,
    DatasetStateRequest,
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


@router.get("/api/datasets/{dataset_id}/readiness")
def datasets_readiness(dataset_id: str, datasets: DatasetManager = Depends(get_datasets)):
    """Analysis-readiness scan: missingness, collinearity, tiny groups, skew."""
    import readiness

    return readiness.scan(datasets, dataset_id)


@router.post("/api/datasets/import")
async def datasets_import(
    file: UploadFile,
    options: str | None = Form(None),
    datasets: DatasetManager = Depends(get_datasets),
):
    """Import a data file; ``options`` is JSON (sheet, range, delimiter, decimal, ...)."""
    import json

    raw = await file.read()
    try:
        opts = json.loads(options) if options else {}
        if not isinstance(opts, dict):
            raise ValueError("options must be a JSON object")
        return datasets.import_file(raw, file.filename or "import.csv", opts)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/api/datasets/create")
async def datasets_create(
    body: CreateDatasetRequest,
    datasets: DatasetManager = Depends(get_datasets),
):
    """Create an empty typed dataset from a variable list (enter data by hand)."""
    return datasets.create_dataset(body.name, [v.model_dump() for v in body.variables])


@router.post("/api/datasets/sheets")
async def datasets_sheets(file: UploadFile):
    """Sheet names of an Excel or OpenDocument file."""
    import data_io

    try:
        return {"sheets": data_io.sheets(await file.read(), file.filename or "")}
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


class MrSetsRequest(BaseModel):
    sets: list[dict]


@router.get("/api/datasets/{dataset_id}/mr_sets")
def datasets_get_mr_sets(dataset_id: str, datasets: DatasetManager = Depends(get_datasets)):
    """The multiple-response sets that are valid against the dataset's columns; one whose
    counted value no longer fits carries a ``problem`` text."""
    import mr_sets

    return {"sets": mr_sets.load_with_problems(datasets, dataset_id)}


@router.put("/api/datasets/{dataset_id}/mr_sets")
def datasets_put_mr_sets(
    dataset_id: str,
    body: MrSetsRequest,
    datasets: DatasetManager = Depends(get_datasets),
):
    """Replace the dataset's multiple-response sets (a bad one is a 400 naming it)."""
    import mr_sets

    return {"sets": mr_sets.save(datasets, dataset_id, body.sets)}


@router.get("/api/datasets/{dataset_id}/state")
def datasets_get_state(
    dataset_id: str,
    key: str,
    datasets: DatasetManager = Depends(get_datasets),
):
    """Read a per-dataset string value (e.g. persisted grid view state)."""
    return {"key": key, "value": datasets.get_state(dataset_id, key)}


@router.put("/api/datasets/{dataset_id}/state")
def datasets_put_state(
    dataset_id: str,
    body: DatasetStateRequest,
    datasets: DatasetManager = Depends(get_datasets),
):
    """Persist a per-dataset string value (e.g. persisted grid view state)."""
    return datasets.set_state(dataset_id, body.key, body.value)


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


@router.post("/api/datasets/{dataset_id}/mark")
def datasets_mark(dataset_id: str, datasets: DatasetManager = Depends(get_datasets)):
    """Snapshot the dataset before a spreadsheet mutation (undo support)."""
    return datasets.mark(dataset_id)


@router.post("/api/datasets/{dataset_id}/undo")
def datasets_undo(dataset_id: str, datasets: DatasetManager = Depends(get_datasets)):
    return datasets.undo(dataset_id)


@router.post("/api/datasets/{dataset_id}/redo")
def datasets_redo(dataset_id: str, datasets: DatasetManager = Depends(get_datasets)):
    return datasets.redo(dataset_id)


@router.get("/api/datasets/{dataset_id}/history")
def datasets_history(dataset_id: str, datasets: DatasetManager = Depends(get_datasets)):
    return datasets.history(dataset_id)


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


@router.get("/api/datasets/{dataset_id}/summary")
def datasets_summary(dataset_id: str, datasets: DatasetManager = Depends(get_datasets)):
    """Per-column profile (type, null %, distinct, min/max/mean/std, quartiles)."""
    return datasets.summary(dataset_id)


@router.get("/api/datasets/{dataset_id}/export")
def datasets_export(
    dataset_id: str,
    format: str = "csv",
    columns: str | None = None,
    datasets: DatasetManager = Depends(get_datasets),
):
    """Download the dataset as CSV (optionally a column subset), SPSS, Stata, Excel or Parquet."""
    from urllib.parse import quote

    fmt = format.lower()
    if fmt != "csv":
        try:
            payload, notes = datasets.export_dataset(dataset_id, fmt)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        media = {"sav": "application/x-spss-sav", "dta": "application/x-stata-dta",
                 "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                 "parquet": "application/vnd.apache.parquet"}.get(fmt, "application/octet-stream")
        return Response(content=payload, media_type=media, headers={
            "Content-Disposition": f'attachment; filename="{dataset_id}.{fmt}"',
            "X-Export-Notes": quote(" ".join(notes)),
            "Access-Control-Expose-Headers": "X-Export-Notes",
        })
    cols = [c.strip() for c in columns.split(",")] if columns else None
    payload = datasets.export_csv(dataset_id, cols)
    return Response(
        content=payload,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{dataset_id}.csv"'
        },
    )


@router.get("/api/datasets/{dataset_id}/count")
def datasets_count(
    dataset_id: str,
    search: str | None = None,
    datasets: DatasetManager = Depends(get_datasets),
):
    """Row counts for grid paging (total and post-search)."""
    return datasets.count(dataset_id, search=search)


@router.get("/api/datasets/{dataset_id}/data")
def datasets_data(
    dataset_id: str,
    columns: str | None = None,
    offset: int = 0,
    limit: int | None = None,
    sort: str | None = None,
    labels: bool = False,
    search: str | None = None,
    datasets: DatasetManager = Depends(get_datasets),
):
    cols = [c.strip() for c in columns.split(",")] if columns else None
    payload = datasets.query_arrow(
        dataset_id,
        columns=cols,
        offset=offset,
        limit=limit,
        sort=sort,
        labels=labels,
        search=search,
    )
    return Response(
        content=payload,
        media_type="application/vnd.apache.arrow.stream",
    )

class TypedTableRequest(BaseModel):
    kind: str
    name: str = ""
    columns: list[str]
    rows: list[list]
    dataset_id: str | None = None
    table_id: str | None = None
    # Full editable definition (layout settings, replicates, chosen analyses,
    # formats and widths). Stored server-side so it survives restarts/projects.
    table: dict | None = None


class TypedTableDefinition(BaseModel):
    name: str = ""
    table: dict
    dataset_id: str | None = None


@router.get("/api/tables")
def tables_list(datasets: DatasetManager = Depends(get_datasets)):
    """Saved Prism-style data tables in this workspace."""
    return datasets.list_typed_tables()


@router.put("/api/tables/{table_id}")
def tables_upsert(
    table_id: str,
    body: TypedTableDefinition,
    datasets: DatasetManager = Depends(get_datasets),
):
    """Create/update a table definition without recomputing its dataset.

    Omitting ``dataset_id`` preserves the existing working dataset; the data
    save endpoint is the only writer that changes it.
    """
    payload: dict = {"id": table_id, "name": body.name, "table": body.table}
    if body.dataset_id is not None:
        payload["dataset_id"] = body.dataset_id
    return datasets.upsert_typed_table(payload)


@router.delete("/api/tables/{table_id}")
def tables_delete(table_id: str, datasets: DatasetManager = Depends(get_datasets)):
    datasets.delete_typed_table(table_id)
    return {"deleted": table_id}


@router.post("/api/tables/save")
def tables_save(body: TypedTableRequest, datasets: DatasetManager = Depends(get_datasets)):
    """A typed data table as a dataset, with the analyses that fit its type (typed_tables.py)."""
    import typed_tables

    try:
        result = typed_tables.save(
            datasets, body.kind, body.name, body.columns, body.rows, body.dataset_id
        )
        if body.table is not None:
            table = dict(body.table)
            table["datasetId"] = result["dataset"]["id"]
            result["table"] = datasets.upsert_typed_table({
                "id": body.table_id,
                "name": body.name,
                "table": table,
                "dataset_id": result["dataset"]["id"],
            })
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
