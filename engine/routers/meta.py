"""R-backed meta-analysis and evidence-synthesis endpoints.

These routes are thin wrappers over ``r_bridge`` + ``r_modules.meta_analysis``.
When the bundled R runtime is unavailable they return HTTP 503 with a clear
message so the frontend can degrade gracefully instead of showing wrong results.
"""

from fastapi import APIRouter, HTTPException

from schemas import (
    MetaComputeRequest,
    MetaConvertRequest,
    MetaScriptRequest,
    RevmanParseRequest,
)

router = APIRouter()


@router.get("/api/r/health")
def r_health():
    import r_bridge

    return r_bridge.r_health()


@router.get("/api/r/packages")
def r_packages():
    import r_bridge

    return {"packages": r_bridge.r_packages_installed()}


@router.get("/api/meta/methods")
def meta_methods():
    import meta_methods

    return meta_methods.catalog()


@router.post("/api/meta/convert")
def meta_convert(req: MetaConvertRequest):
    import r_modules.meta_analysis as rmeta
    from r_bridge import RComputationError, RNotAvailable

    try:
        return {"result": rmeta.convert_es(req.model_dump())}
    except RNotAvailable as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except RComputationError as exc:
        raise HTTPException(status_code=400, detail="; ".join(exc.errors))


@router.post("/api/meta/compute")
def meta_compute(req: MetaComputeRequest):
    import meta_methods
    import r_modules.meta_analysis as rmeta
    from r_bridge import RComputationError, RNotAvailable

    analysis = req.analysis
    params = req.model_dump()
    params.pop("analysis", None)
    # Risk of bias and GRADE are assembled in Python (no R action).
    if analysis in ("rob", "grade"):
        return {"result": meta_methods.assemble(analysis, {}, params), "r_result": {}}
    try:
        r = rmeta.run(analysis, params)
    except RNotAvailable as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except RComputationError as exc:
        raise HTTPException(status_code=400, detail="; ".join(exc.errors))

    bundle = meta_methods.assemble(analysis, r, params)
    return {"result": bundle, "r_result": r}


@router.post("/api/meta/r-script")
def meta_r_script(req: MetaScriptRequest):
    import r_bridge
    from r_modules.meta_analysis import DISPATCH

    if req.analysis not in DISPATCH:
        raise HTTPException(status_code=400, detail=f"Unknown analysis: {req.analysis}")
    params = req.model_dump()
    params.pop("analysis", None)
    clean = {k: v for k, v in params.items() if v is not None}
    return {"script": r_bridge.r_source(req.analysis, clean)}


@router.post("/api/meta/revman/export")
def meta_revman_export(req: MetaComputeRequest):
    import revman

    params = req.model_dump()
    return revman.export_csv(params)


@router.post("/api/meta/revman/parse")
def meta_revman_parse(req: RevmanParseRequest):
    import revman

    try:
        return revman.parse_csv(req.csv)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
