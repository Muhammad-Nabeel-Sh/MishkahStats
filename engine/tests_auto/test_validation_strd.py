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
    # 11 linear, 11 ANOVA, 9 univariate, 27 nonlinear, and the 3 nonlinear
    # models the curve-fit dialog's built-in models can express.
    assert len(datasets) == 61


def test_every_certified_quantity_is_supported(checks):
    unsupported = collections.Counter(c.suite for c in checks if c.status == "unsupported")
    assert not unsupported


def test_nonconvergence_is_reported_only_for_the_classic_far_starts(checks):
    # NIST's start 2 is near the solution and must always converge. From the
    # far start 1 these four problems end at a singular gradient or stall
    # (as in most packages); the app reports that instead of a wrong answer.
    failed = {(c.dataset, c.quantity[-1]) for c in checks if c.status == "nonconv"}
    assert all(start == "1" for _, start in failed), failed
    assert {d for d, _ in failed} <= {"BoxBOD", "Eckerle4", "MGH10", "MGH17"}, failed
    converged = {c.dataset for c in checks if c.suite == "Nonlinear regression"
                 and c.quantity.endswith("start 1") and c.status == "pass"}
    assert len(converged) >= 23


@pytest.mark.parametrize("dataset, minimum", [
    # Wampler5 is left out: ~6 digits is the double-precision floor there and
    # its last digit is platform-dependent (see strd.MIN_LRE).
    ("Longley", 10.0), ("Norris", 12.0), ("Filip", 7.0), ("Wampler4", 7.0),
    ("SiRstv", 12.0), ("NoInt1", 13.0), ("NoInt2", 13.0), ("PiDigits", 14.0),
    ("Lew", 14.0), ("Michelso", 13.0), ("DanWood", 9.0), ("Misra1d", 9.0),
    # Nonlinear regression from both NIST starts (estimates, SEs, RSS):
    # ill-conditioned problems that stock nls() fits to only 4-8 digits.
    ("ENSO", 9.5), ("Lanczos3", 9.5), ("Thurber", 9.5), ("MGH09", 9.5),
    ("Bennett5", 9.5), ("Hahn1", 9.5),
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
