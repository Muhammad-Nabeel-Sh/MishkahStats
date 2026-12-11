"""Number needed to treat or harm, with the direction defined once.

``rd`` is the risk in the exposed (or treated) group minus the risk in the
comparison group, for an outcome that is an adverse event (disease, death,
relapse). A risk increase (rd > 0) is harm: the number needed to harm (NNH).
A risk reduction (rd < 0) is benefit: the number needed to treat (NNT).
"""
from __future__ import annotations

import math
from typing import Any


def number_needed(rd: float) -> dict[str, Any]:
    """Return the label, value and a plain sentence for a risk difference."""
    if rd is None or not math.isfinite(rd) or rd == 0:
        return {"label": "NNT/NNH", "name": "Number needed to treat or harm",
                "value": float("inf"), "harm": None,
                "sentence": "The risks are equal, so the number needed is infinite."}
    value = 1.0 / abs(rd)
    whole = math.ceil(value - 1e-9)
    if rd > 0:
        return {"label": "NNH", "name": "Number needed to harm", "value": value,
                "harm": True,
                "sentence": f"For every {whole} people exposed or treated, one more has the "
                            "outcome than in the comparison group (number needed to harm)."}
    return {"label": "NNT", "name": "Number needed to treat", "value": value,
            "harm": False,
            "sentence": f"For every {whole} people exposed or treated, one fewer has the "
                        "outcome than in the comparison group (number needed to treat)."}
