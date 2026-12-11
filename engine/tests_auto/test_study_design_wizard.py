"""The design wizard's recommendations carry the design id (so View Details can load the full record)."""

from study_designs import get_design_by_id, get_wizard_recommendations


def test_wizard_recommendations_carry_a_resolvable_id():
    out = get_wizard_recommendations({
        "has_intervention": "Yes - I control the exposure",
        "randomization": "Yes",
        "timeline": "After the intervention (prospective)",
        "comparison": "Yes - a separate control/comparison group",
        "outcome_rarity": "No - common outcome (>10%)",
        "cluster": "No - individual level",
    })
    recs = out["recommendations"]
    assert recs
    for r in recs:
        assert r["id"]
        assert get_design_by_id(r["id"])["name"] == r["name"]
