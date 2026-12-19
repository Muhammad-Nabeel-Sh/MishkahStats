"""Event (status) codes for survival analyses, read as R's survival::Surv does.

0/1 and FALSE/TRUE mean censored/event. A status whose values are 1 and 2
(with at least one 2) uses the 1 = censored, 2 = event convention of the
lung data and of Surv(), so it is shifted to 0/1.
"""

from __future__ import annotations

import numpy as np


def as_event01(values) -> np.ndarray:
    """``values`` (numeric or boolean) as a float 0/1 array; codes other than
    0/1 or 1/2 are returned unchanged for the caller's own check."""
    e = np.asarray(values, dtype=float)
    u = set(np.unique(e[~np.isnan(e)]).tolist())
    if u and u <= {1.0, 2.0} and 2.0 in u:
        return e - 1.0
    return e
