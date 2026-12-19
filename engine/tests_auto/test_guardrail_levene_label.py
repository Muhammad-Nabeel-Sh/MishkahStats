"""The unequal-variance caution names the test it reports.

It reported a median-centred Levene p (.050 on mtcars mpg by am) under the
name "Levene p", while the t-test table's Levene's p is mean-centred (.021).
The caution now says Brown-Forsythe (median-centred Levene). Values checked
with scipy.stats.levene(center="median" / "mean").
"""

import pandas as pd
import pytest
from scipy import stats

from guardrails import _levene_p
import guardrails


def test_caution_names_the_median_centred_test():
    import os
    df = pd.read_csv(os.path.join(os.path.dirname(__file__), "..", "data", "datasets", "mtcars.csv"))
    a, b = df[df.am == 0].mpg.to_numpy(), df[df.am == 1].mpg.to_numpy()
    assert _levene_p([a, b]) == pytest.approx(stats.levene(a, b, center="median").pvalue)
    assert stats.levene(a, b, center="mean").pvalue == pytest.approx(0.0211, abs=1e-4)
    src = open(guardrails.__file__, encoding="utf-8").read()
    assert "Levene p = {lev" not in src and "Brown–Forsythe (median-centred Levene)" in src
