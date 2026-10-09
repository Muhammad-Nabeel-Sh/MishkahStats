"""Registry listing + statistical-test finder endpoints (audit S4)."""

from fastapi import APIRouter

from analyzer import TEST_REGISTRY, list_tests
from finder import categorize_registry, find_matching_tests, get_catalog, get_conditional
from schemas import FinderMatchRequest

router = APIRouter()


@router.get("/api/tests")
def tests():
    return list_tests()


@router.get("/api/tests/grouped")
def tests_grouped():
    return categorize_registry(TEST_REGISTRY)


@router.get("/api/finder/catalog")
def finder_catalog():
    titles = {tid: entry["name"] for tid, entry in TEST_REGISTRY.items()}
    return get_catalog(titles, TEST_REGISTRY)


@router.post("/api/finder/match")
def finder_match(body: FinderMatchRequest):
    user_input = {
        "objective": body.objective,
        "dependent_var": body.dependent_var,
        "independent_var": body.independent_var,
        "groups": body.groups,
        "relation": body.relation,
        "distribution": body.distribution,
    }
    matches = find_matching_tests(user_input)
    conditional = get_conditional(user_input, matches)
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