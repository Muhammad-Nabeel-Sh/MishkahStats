"""Published worked examples (validation/reference.py): NIST/SEMATECH e-Handbook.

Every number the Handbook prints for these examples (computed with NIST's
Dataplot, an independent package) must be reproduced at the digits printed.
"""

import pytest

import r_bridge
from validation import reference

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


@pytest.fixture(scope="module")
def checks():
    return reference.run_all()


def test_every_published_value_is_reproduced(checks):
    bad = [f"{c.dataset} / {c.quantity}: app {c.computed!r}, published {c.certified!r} ({c.note})"
           for c in checks if c.status not in ("pass", "display")]
    assert not bad, "\n".join(bad)


def test_every_case_is_checked(checks):
    from validation import textbook

    cases = [*reference.CASES, *textbook.CASES]
    assert {c.dataset for c in checks} == {case.name for case in cases}
    assert len(checks) == sum(len(case.expected) for case in cases)


def test_matching_rule_accepts_rounding_or_truncation_at_the_printed_digits():
    m = reference._matches
    assert m("3.118", 3.11890604898244)  # Dataplot truncates some values
    assert m("3.179", 3.17942393671784)  # and rounds others
    assert m("-2.25", -2.2473683785362)
    assert not m("3.118", 3.1196)
    assert not m("9.59", 9.6)
