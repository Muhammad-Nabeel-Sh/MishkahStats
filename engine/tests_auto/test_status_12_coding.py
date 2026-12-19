"""Survival tests accept status coded 1/2 (2 = event), as survival::Surv does.

log_rank, Kaplan-Meier, Cox regression and the Graph Builder Kaplan-Meier
plot rejected lung's status (1 = censored, 2 = dead) while r_survival_model
accepted it. Reference: R survdiff(Surv(time, status) ~ sex, lung):
chi-square 10.326742, p 0.00131116; survfit: 112 and 53 events.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from event_coding import as_event01
from tests.misc import log_rank

LUNG = Path(__file__).resolve().parents[1] / "data" / "datasets" / "lung.csv"


def test_as_event01():
    assert as_event01([1, 2, 2, 1]).tolist() == [0, 1, 1, 0]
    assert as_event01([0, 1, 1]).tolist() == [0, 1, 1]
    assert as_event01([1, 1, 1]).tolist() == [1, 1, 1]  # all events in 0/1 coding


def test_log_rank_on_lung_status_12():
    df = pd.read_csv(LUNG)
    res = log_rank(df, "lung", time_col="time", event_col="status", group="sex")
    rows = {r[0]: r[1] for r in next(b for b in res["blocks"] if b.get("type") == "table")["data"]}
    assert rows["Events"] == "165"
    chi = next(v for k, v in rows.items() if "χ" in k or "Chi" in k or "chi" in k)
    assert float(chi) == pytest.approx(10.326742, abs=1e-3)


def test_graph_builder_km_accepts_status_12():
    from graph_builder import make_chart

    df = pd.read_csv(LUNG)
    res = make_chart(df, "Kaplan-Meier Plot", {"x": "time", "y": "status", "color": "sex"}, {})
    names = " ".join(str(t.get("name")) for t in res["data"] if t.get("name"))
    assert "events=112" in names and "events=53" in names
