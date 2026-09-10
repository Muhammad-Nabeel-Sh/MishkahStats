"""Solved-examples + explorers compute endpoints (audit S4)."""

from fastapi import APIRouter

from schemas import ExplorersRequest, SolvedExamplesRequest

router = APIRouter()


@router.post("/api/solved-examples/compute")
def solved_examples_compute(body: SolvedExamplesRequest):
    from solved_examples import compute_example
    try:
        return compute_example(body.test_id, body.params)
    except Exception as e:
        return {"error": str(e)}


@router.post("/api/explorers/compute")
def explorers_compute(body: ExplorersRequest):
    from explorers import compute_explorer
    return compute_explorer(body.name, body.params)