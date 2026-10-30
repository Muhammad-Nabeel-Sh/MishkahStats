"""The exact Jacobians of the curve-fit models match their functions."""

import numpy as np
import pytest

from tests.nonlinear import MODELS

POINTS = {
    "exponential_growth": [1.3, 0.21],
    "exponential_decay": [4.2, 0.35, 1.1],
    "power": [0.77, 1.9],
    "logarithmic": [2.0, 0.6],
    "michaelis_menten": [9.5, 2.3],
    "logistic": [5.0, 1.4, 3.2],
}


@pytest.mark.parametrize("model", sorted(MODELS))
def test_exact_jacobian_matches_central_differences(model):
    spec = MODELS[model]
    assert "jac" in spec and len(POINTS[model]) == len(spec["params"])
    x = np.linspace(0.5, 6.0, 25)
    p = np.array(POINTS[model], dtype=float)
    exact = spec["jac"](x, *p)
    assert exact.shape == (len(x), len(p))
    for j in range(len(p)):
        h = 1e-6 * max(1.0, abs(p[j]))
        up, down = p.copy(), p.copy()
        up[j] += h
        down[j] -= h
        numeric = (spec["fn"](x, *up) - spec["fn"](x, *down)) / (2 * h)
        np.testing.assert_allclose(exact[:, j], numeric, rtol=1e-6, atol=1e-8,
                                   err_msg=f"{model}: d/d{spec['params'][j]}")
