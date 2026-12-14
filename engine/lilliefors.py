"""Lilliefors (Kolmogorov-Smirnov) normality test with estimated mean and SD.

A line-for-line port of R's ``nortest::lillie.test``: the Dallal-Wilkinson
(1986) approximation for small p-values and Stephens' (1974) modified
statistic when that approximation exceeds 0.1.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.stats import norm


def lilliefors_normal(x) -> tuple[float, float]:
    """Return (D, p) for the Lilliefors normality test, matching nortest."""
    x = np.sort(np.asarray(x, dtype=float)[np.isfinite(x)])
    n = len(x)
    if n < 5:
        raise ValueError("The Lilliefors test needs at least 5 observations.")
    p = norm.cdf((x - x.mean()) / x.std(ddof=1))
    i = np.arange(1, n + 1)
    k = float(max(np.max(i / n - p), np.max(p - (i - 1) / n)))
    if n <= 100:
        kd, nd = k, n
    else:
        kd, nd = k * (n / 100) ** 0.49, 100
    pval = math.exp(-7.01256 * kd ** 2 * (nd + 2.78019) + 2.99587 * kd * math.sqrt(nd + 2.78019)
                    - 0.122119 + 0.974598 / math.sqrt(nd) + 1.67997 / nd)
    if pval > 0.1:
        kk = (math.sqrt(n) - 0.01 + 0.85 / math.sqrt(n)) * k
        if kk <= 0.302:
            pval = 1.0
        elif kk <= 0.5:
            pval = 2.76773 - 19.828315 * kk + 80.709644 * kk ** 2 - 138.55152 * kk ** 3 + 81.218052 * kk ** 4
        elif kk <= 0.9:
            pval = -4.901232 + 40.662806 * kk - 97.490286 * kk ** 2 + 94.029866 * kk ** 3 - 32.355711 * kk ** 4
        elif kk <= 1.31:
            pval = 6.198765 - 19.558097 * kk + 23.186922 * kk ** 2 - 12.234627 * kk ** 3 + 2.423045 * kk ** 4
        else:
            pval = 0.0
    return k, float(pval)
