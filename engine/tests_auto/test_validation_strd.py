"""Certified-value validation against the NIST StRD (validation/strd.py).

Every certified quantity the app can compute must reach the required number of
significant digits (or, for pre-formatted text cells, match to the digits
shown). Quantities the app cannot compute yet are listed as "unsupported" and
pinned here, so adding support shows up as a deliberate test change.
"""

import collections

import pytest

import r_bridge
from validation import strd

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


@pytest.fixture(scope="module")
def checks():
    return strd.run_all()


def _fmt(c):
    lre = "—" if c.lre is None else f"{c.lre:.1f}"
    return f"{c.suite} / {c.dataset} / {c.quantity}: got {c.computed!r}, certified {c.certified!r}, LRE {lre} ({c.note})"


def test_every_supported_certified_value_is_accurate(checks):
    bad = [_fmt(c) for c in checks if not c.ok]
    assert not bad, "\n".join(bad)


def test_suites_are_all_exercised(checks):
    datasets = {(c.suite, c.dataset) for c in checks}
    assert len(datasets) == 58  # 11 linear, 11 ANOVA, 9 univariate, 27 nonlinear


def test_unsupported_scope_is_pinned(checks):
    unsupported = collections.Counter(c.suite for c in checks if c.status == "unsupported")
    # Regression through the origin (NoInt1/2), lag-1 autocorrelation, and the
    # 24 nonlinear model forms the curve-fit dialog cannot express.
    assert unsupported == {"Linear regression": 8, "Univariate": 9, "Nonlinear regression": 113}


@pytest.mark.parametrize("dataset, minimum", [
    # Wampler5 is left out: ~6 digits is the double-precision floor there and
    # its last digit is platform-dependent (see strd.MIN_LRE).
    ("Longley", 10.0), ("Norris", 12.0), ("Filip", 7.0), ("Wampler4", 7.0),
    ("SiRstv", 12.0), ("PiDigits", 14.0), ("DanWood", 9.0), ("Misra1d", 9.0),
])
def test_headline_accuracy(checks, dataset, minimum):
    lres = [c.lre for c in checks if c.dataset == dataset and c.status == "pass"]
    assert lres and min(lres) >= minimum, (dataset, min(lres) if lres else None)


def test_exactly_collinear_predictor_is_reported_not_dropped_silently():
    import pandas as pd

    from analyzer import TEST_REGISTRY

    df = pd.DataFrame({"y": [1.0, 2.1, 2.9, 4.2, 5.1, 5.8, 7.2, 8.1],
                       "a": [1, 2, 3, 4, 5, 6, 7, 8.0], "b": [2, 1, 4, 3, 6, 5, 8, 7.0]})
    df["c"] = df["a"] + df["b"]  # exact linear combination
    res = TEST_REGISTRY["multiple_linear_regression"]["run"](
        df=df, dataset_id="d", dv="y", predictors=["a", "b", "c"])
    assert res["blocks"][0]["type"] == "warning" and "c could not be estimated" in res["blocks"][0]["content"]
    coef = next(b for b in res["blocks"] if b.get("title") == "Regression Coefficients")
    assert ["c", None, None, None, "not estimable"] in coef["data"]
