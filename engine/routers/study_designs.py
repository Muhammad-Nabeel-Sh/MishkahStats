"""Study-design browser + outcome-compute endpoints (audit S4)."""

from fastapi import APIRouter, HTTPException

from schemas import BiasChecklistRequest, StudyDesignComputeRequest, WizardRequest

router = APIRouter()


@router.get("/api/study-designs")
def study_designs_list():
    from study_designs import get_designs
    return get_designs()


@router.get("/api/study-designs/bias-matrix")
def study_designs_bias_matrix():
    from study_designs import get_bias_matrix
    return get_bias_matrix()


@router.get("/api/study-designs/meta")
def study_designs_meta():
    from study_designs import get_study_design_meta
    return get_study_design_meta()


@router.get("/api/study-designs/detail")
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


@router.get("/api/study-designs/by-id/{design_id}")
def study_design_get_by_id(design_id: str):
    from study_designs import get_design_by_id, get_outcome_measure
    d = get_design_by_id(design_id)
    if d is None:
        raise HTTPException(status_code=404, detail=f"Design not found: {design_id}")
    d["outcome_measures"] = get_outcome_measure(d["name"])
    return d


@router.get("/api/study-designs/{design_name}")
def study_design_get(design_name: str):
    from study_designs import get_design, get_outcome_measure
    d = get_design(design_name)
    if d is None:
        raise HTTPException(status_code=404, detail=f"Design not found: {design_name}")
    d["outcome_measures"] = get_outcome_measure(design_name)
    return d


@router.post("/api/study-designs/bias-checklist")
def study_designs_bias_checklist(body: BiasChecklistRequest):
    from study_designs import get_bias_checklist, get_design_by_id
    name = body.design_name
    if body.design_id:
        d = get_design_by_id(body.design_id)
        name = d["name"] if d else name
    return get_bias_checklist(name)


@router.post("/api/study-designs/compute")
def study_designs_compute(body: StudyDesignComputeRequest):
    from study_designs import compute_outcome, get_design_by_id
    name = body.design_name
    if body.design_id:
        d = get_design_by_id(body.design_id)
        name = d["name"] if d else name
    try:
        return compute_outcome(name, body.params)
    except Exception as e:
        return {"error": str(e)}


@router.post("/api/study-designs/wizard")
def study_designs_wizard(body: WizardRequest):
    from study_designs import get_wizard_recommendations
    return get_wizard_recommendations(body.as_dict())