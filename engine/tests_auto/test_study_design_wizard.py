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


# ── Wizard ranking (goal and trial-feature questions, tie handling) ───────

_YES = "Yes - I control the exposure"
_NO = "No - I observe exposures as they occur"
_PROSP = "After the intervention (prospective)"
_RETRO = "Looking back (retrospective)"
_CTRL = "Yes - a separate control/comparison group"
_OWN = "Each participant serves as their own control"


def _names(**answers):
    return [r["name"] for r in get_wizard_recommendations(answers)["recommendations"]]


def test_group_level_answer_is_used():
    # The page sends "Yes - group/school/clinic level"; it used to be ignored.
    names = _names(goal="effect", trial_feature="standard", has_intervention=_YES,
                   randomization="Yes", timeline=_PROSP, comparison=_CTRL,
                   cluster="Yes - group/school/clinic level")
    assert names[:2] == ["Cluster Randomized Trial (CRT)", "Stepped Wedge Design"]


def test_plain_individual_trial_puts_rct_first():
    names = _names(goal="effect", trial_feature="standard", has_intervention=_YES,
                   randomization="Yes", timeline=_PROSP, comparison=_CTRL,
                   cluster="No - individual level")
    assert names[0] == "Randomized Controlled Trial (RCT)"
    assert "Screening Program Study" not in names


def test_trial_features_pick_the_specialised_designs():
    assert _names(goal="effect", trial_feature="dose", has_intervention=_YES)[0] \
        == "Dose-Escalation Trial (3+3, CRM, BOIN)"
    adaptive = _names(goal="effect", trial_feature="adaptive", has_intervention=_YES)[:4]
    assert set(adaptive) == {"Adaptive / Platform Trial", "Seamless Phase II/III Trial",
                             "Multi-Arm Multi-Stage (MAMS) Trial",
                             "Response-Adaptive Randomization Trial"}


def test_rare_outcome_looking_back_gives_case_based_designs():
    names = _names(goal="effect", has_intervention=_NO,
                   randomization="Not applicable (no intervention)", timeline=_RETRO,
                   comparison=_CTRL, outcome_rarity="Yes - rare outcome (<5%)")
    assert names[0] == "Case-Control Study"


def test_self_controlled_observational():
    names = _names(goal="effect", has_intervention=_NO, timeline=_RETRO, comparison=_OWN,
                   outcome_rarity="Yes - rare outcome (<5%)")
    assert set(names[:3]) == {"Case-Crossover Study", "Self-Controlled Case Series (SCCS)",
                              "Case-Time-Control Study"}


def test_goal_excludes_designs_with_another_purpose():
    out = get_wizard_recommendations({"goal": "synthesis"})
    every = out["recommendations"] + out["also_matching"]
    assert len(every) == 13
    assert all(get_design_by_id(r["id"])["attributes"]["goals"] == ["synthesis"] for r in every)
    assert _names(goal="qualitative") == ["Qualitative Study", "Mixed-Methods Study",
                                          "Delphi / Consensus Study"]


def test_not_sure_is_not_read_as_no():
    a = get_wizard_recommendations({"goal": "effect", "has_intervention": _NO,
                                    "outcome_rarity": "Not sure"})
    b = get_wizard_recommendations({"goal": "effect", "has_intervention": _NO})
    assert a["recommendations"] == b["recommendations"]


def test_trial_feature_ignored_without_intervention():
    a = get_wizard_recommendations({"goal": "policy", "has_intervention": _NO,
                                    "trial_feature": "dose"})
    b = get_wizard_recommendations({"goal": "policy", "has_intervention": _NO})
    assert a["recommendations"] == b["recommendations"]


def test_designs_tied_with_the_fifth_are_returned_not_dropped():
    out = get_wizard_recommendations({"goal": "synthesis"})
    assert len(out["recommendations"]) == 5
    last = out["recommendations"][-1]["match_pct"]
    assert out["also_matching"] and all(r["match_pct"] == last for r in out["also_matching"])
