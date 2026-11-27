"""Registry listing + statistical-test finder endpoints (audit S4)."""

from fastapi import APIRouter, HTTPException

from analyzer import TEST_REGISTRY, list_tests
from finder import (
    categorize_registry,
    find_matching_tests,
    get_catalog,
    get_conditional,
    get_definition,
    rank_matches,
)
from schemas import FinderMatchRequest

router = APIRouter()


@router.get("/api/validation/tiers")
def validation_tiers_list():
    """Each analysis's validation tier and its evidence (docs/VALIDATION_TIERS.md)."""
    import validation_tiers

    data = validation_tiers.load()
    return {"counts": data.get("counts", {}), "labels": validation_tiers.LABELS,
            "meaning": validation_tiers.MEANING,
            "analyses": {tid: validation_tiers.tier_of(tid) for tid in data.get("analyses", {})}}


@router.get("/api/tests")
def tests():
    return list_tests()


@router.get("/api/tests/grouped")
def tests_grouped():
    return categorize_registry(TEST_REGISTRY)


@router.get("/api/finder/catalog")
def finder_catalog(include_details: bool = True):
    titles = {tid: entry["name"] for tid, entry in TEST_REGISTRY.items()}
    return get_catalog(titles, TEST_REGISTRY, include_details=include_details)


@router.get("/api/finder/definition/{test_id}")
def finder_definition(test_id: str):
    detail = get_definition(test_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"unknown test id: {test_id}")
    return detail


@router.post("/api/finder/match")
def finder_match(body: FinderMatchRequest):
    user_input = body.as_input()
    matches = find_matching_tests(user_input)
    conditional = get_conditional(user_input, matches)

    all_results = rank_matches(user_input, matches)
    rank_by_id = {item["test_id"]: item["rank"] for item in all_results}

    payload = {
        "matches": [item["test_id"] for item in all_results],
        "results": all_results,
        "all_matches": [item["test_id"] for item in all_results],
        "refinement": None,
        "conditional": None,
    }
    if not conditional:
        if body.refinement:
            raise HTTPException(
                status_code=422,
                detail=f"no refinement applies for objective {body.objective!r}",
            )
        return payload

    question, answer_map = conditional
    options = [
        {"label": label, "tests": sorted(
            answer_map[label], key=lambda tid: rank_by_id.get(tid, 10**9))}
        for label in answer_map
    ]
    payload["conditional"] = {"question": question, "options": options}

    selected = (body.refinement or "").strip()
    if not selected:
        return payload
    if selected not in answer_map:
        raise HTTPException(
            status_code=422,
            detail=(
                f"unknown refinement {selected!r}; expected one of "
                f"{sorted(answer_map)}"
            ),
        )
    final_matches = answer_map[selected]
    final_results = [item for item in all_results
                     if item["test_id"] in set(final_matches)]
    payload.update({
        "matches": [item["test_id"] for item in final_results],
        "results": final_results,
        "refinement": selected,
    })
    return payload