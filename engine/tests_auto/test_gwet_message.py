"""Gwet's AC1 message and table use the same agreement label.

At AC1 = .672 the message said "Moderate" and the table "Substantial". The
AC1 here is checked by hand: pa = observed agreement, pe = sum pi_k (1 -
pi_k) / (K - 1) with pi_k the mean of the two raters' marginal proportions
(Gwet 2008).
"""

import numpy as np
import pandas as pd
import pytest

from tests.agreement import gwets_ac1


def test_message_matches_table_label():
    # 20 items, 3 categories, 15 agreements.
    a = list("AAAAABBBBBCCCCCAABBC")
    b = list("AAAABBBBBACCCCAABCBC")
    df = pd.DataFrame({"r1": a, "r2": b})
    res = gwets_ac1(df, "ds", col1="r1", col2="r2")
    pa = np.mean(np.array(a) == np.array(b))
    pi = [(a.count(k) + b.count(k)) / 40 for k in "ABC"]
    pe = sum(p * (1 - p) for p in pi) / 2
    ac1 = (pa - pe) / (1 - pe)
    t = next(x for x in res["blocks"] if x.get("type") == "table")
    rows = {r[0]: r[1] for r in t["data"]}
    assert float(rows.get("AC1", rows.get("Gwet's AC1", "nan"))) == pytest.approx(ac1, abs=1e-3)
    label = rows["Interpretation"]
    msg = next(x["content"] for x in res["blocks"] if x.get("type") in ("success", "info"))
    assert msg.startswith(label)
