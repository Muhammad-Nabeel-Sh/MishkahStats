"""Solved-examples + explorers compute endpoints (audit S4)."""

from fastapi import APIRouter

from schemas import ExplorersRequest, SummaryRequest

router = APIRouter()


@router.post("/api/summary/compute")
def summary_compute(body: SummaryRequest):
    try:
        from summary_input import compute_summary

        return compute_summary(body.test_id, body.params)
    except Exception as e:
        return {"error": str(e)}


@router.post("/api/explorers/compute")
def explorers_compute(body: ExplorersRequest):
    from explorers import compute_explorer
    return compute_explorer(body.name, body.params)