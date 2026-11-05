"""Nonlinear Regression (Custom Model): r_scripts/nonlinear.R + nonlinear_methods.py.

The NIST StRD suite (test_validation_strd.py) checks accuracy on 27 certified
problems; these tests pin the rest: the expression allow-list (a typed model
must never run code), starting-value parsing, an independent Python
recomputation of estimates, SEs and profile intervals, and the edge cases.
"""

import numpy as np
import pandas as pd
import pytest
from scipy import optimize, stats

import r_bridge
from analyzer import TEST_REGISTRY

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")

# Puromycin, treated cells (Treloar 1974; R's datasets::Puromycin): enzyme
# velocity against substrate concentration, Michaelis–Menten kinetics.
PUROMYCIN = pd.DataFrame({
    "conc": [0.02, 0.02, 0.06, 0.06, 0.11, 0.11, 0.22, 0.22, 0.56, 0.56, 1.10, 1.10],
    "rate": [76.0, 47, 97, 107, 123, 139, 159, 152, 191, 201, 207, 200],
})
MM = {"dv": "rate", "predictors": ["conc"], "model": "Vm * conc / (K + conc)",
      "start": "Vm = 200, K = 0.1"}


def _run(df, **params):
    return TEST_REGISTRY["r_nonlinear_regression"]["run"](df=df, dataset_id="d", **params)


def _error(res):
    assert res["title"] == "Error", res["title"]
    return res["blocks"][0]["content"]


def _table(res, title):
    return next(b for b in res["blocks"] if b.get("title") == title)


def _mm_fit():
    """Independent least-squares fit with scipy and the analytic Jacobian."""
    x, y = PUROMYCIN["conc"].to_numpy(), PUROMYCIN["rate"].to_numpy()

    def resid(t):
        return y - t[0] * x / (t[1] + x)

    def jac(t):  # of the residuals
        return -np.column_stack([x / (t[1] + x), -t[0] * x / (t[1] + x) ** 2])

    theta = optimize.least_squares(resid, [200, 0.1], jac=jac, xtol=1e-15, ftol=1e-15, gtol=1e-15).x
    for _ in range(5):  # least_squares stops ~1e-5 short in the gradient; finish with Gauss-Newton
        theta = theta - np.linalg.lstsq(jac(theta), resid(theta), rcond=None)[0]
    df = len(y) - 2
    s2 = np.sum(resid(theta) ** 2) / df
    cov = s2 * np.linalg.inv(jac(theta).T @ jac(theta))
    return theta, np.sqrt(np.diag(cov)), resid, df


def test_estimates_and_ses_match_an_independent_fit():
    theta, se, _, df = _mm_fit()
    res = _run(PUROMYCIN, **MM)
    assert res.get("_engine", "R") == "R"
    rows = {r[0]: r for r in _table(res, "Parameter Estimates")["data"]}
    for i, name in enumerate(["Vm", "K"]):
        assert rows[name][1] == pytest.approx(theta[i], rel=1e-10)
        assert rows[name][2] == pytest.approx(se[i], rel=1e-8)
        t = theta[i] / se[i]
        assert rows[name][3] == pytest.approx(t, rel=1e-8)
        q = stats.t.ppf(0.975, df)
        assert rows[name][5] == pytest.approx(theta[i] - q * se[i], rel=1e-8)
        assert rows[name][6] == pytest.approx(theta[i] + q * se[i], rel=1e-8)
    summary = {r[0]: r[1] for r in _table(res, "Model Summary")["data"]}
    assert summary["Residual df"] == df
    assert any(b.get("type") == "success" and "Converged" in b["content"] for b in res["blocks"])
    assert any(b.get("title") == "Fitted curve" for b in res["blocks"])


def test_profile_intervals_match_an_independent_profile():
    theta, _, resid, df = _mm_fit()
    s_min = np.sum(resid(theta) ** 2)
    s2 = s_min / df
    cut = stats.t.ppf(0.975, df)

    def tau(j, value):
        # Profile t: minimise S over the other parameter with this one fixed.
        other = 1 - j

        def s_of(u):
            t = np.empty(2)
            t[j], t[other] = value, u
            return np.sum(resid(t) ** 2)

        u = optimize.minimize_scalar(s_of, bracket=(theta[other] * 0.5, theta[other] * 1.5),
                                     tol=1e-14).fun
        return np.sign(value - theta[j]) * np.sqrt(max(u - s_min, 0) / s2)

    res = _run(PUROMYCIN, **MM, ci_method="profile")
    rows = {r[0]: r for r in _table(res, "Parameter Estimates")["data"]}
    for j, name in enumerate(["Vm", "K"]):
        lo = optimize.brentq(lambda v: tau(j, v) + cut, theta[j] * 0.5, theta[j])
        hi = optimize.brentq(lambda v: tau(j, v) - cut, theta[j], theta[j] * 2)
        # R interpolates the profile with a spline, so agreement is to ~4 digits.
        assert rows[name][5] == pytest.approx(lo, rel=2e-4)
        assert rows[name][6] == pytest.approx(hi, rel=2e-4)
    assert "profile-likelihood" in _table(res, "Parameter Estimates")["footnote"]
    assert not any("R reported" in b.get("content", "") for b in res["blocks"])


@pytest.mark.parametrize("model", [
    'system("echo pwned > {flag}")',
    'Vm * conc / (K + conc) + system("echo pwned > {flag}")',
    "Vm * conc / (K + conc); system('echo pwned > {flag}')",
    "base::exp(K) * Vm * conc",
    "Vm * conc[1] / (K + conc)",
    "(Vm <- 3) * conc / (K + conc)",
    "Vm * conc / (K + get('conc'))",
    "(function(a) a)(Vm) * conc / (K + conc)",
    "Vm * conc / (K + conc) + 'a'",
    "Vm * exp(x = conc) / (K + conc)",
    "Vm * log(conc, 2) / (K + conc)",
    "Vm * Sys.time() / (K + conc)",
    "Vm * conc / (K + conc) + TRUE",
])
def test_expressions_outside_the_allow_list_are_refused_unevaluated(model, tmp_path):
    flag = tmp_path / "flag.txt"
    res = _run(PUROMYCIN, **{**MM, "model": model.format(flag=flag.as_posix())})
    msg = _error(res)
    assert "not allowed" in msg or "single model expression" in msg or "neither" in msg, msg
    assert not flag.exists()


@pytest.mark.parametrize("start, expected", [
    ("Vm = 200", "'K' in the model is neither"),
    ("Vm = 200, K = 0.1, c = 1", "'c' has a starting value but does not appear"),
    ("Vm = 200, Vm = 1, K = 0.1", "'Vm' is given twice"),
    ("Vm = abc, K = 0.1", "starting value of 'Vm' is not a finite number"),
    ("Vm: 200, K = 0.1", "not of the form name = number"),
    ("", "give every parameter a starting value"),
])
def test_starting_values_are_validated(start, expected):
    assert expected in _error(_run(PUROMYCIN, **{**MM, "start": start}))


def test_parameter_named_like_a_variable_or_function_is_refused():
    df = PUROMYCIN.assign(exp=PUROMYCIN["conc"])
    msg = _error(_run(df, dv="rate", predictors=["conc"], model="Vm * conc / (exp + conc)",
                      start="Vm = 200, exp = 0.1"))
    assert "'exp' has the name of a variable or function" in msg


def test_y_tilde_form_and_unicode_minus_are_accepted():
    res = _run(PUROMYCIN, **{**MM, "model": "rate ~ Vm * conc / (K + conc)",
                             "start": "Vm = 200; K = 0.1"})
    rows = {r[0]: r for r in _table(res, "Parameter Estimates")["data"]}
    assert rows["K"][1] == pytest.approx(_mm_fit()[0][1], rel=1e-10)
    res = _run(PUROMYCIN, **{**MM, "model": "Vm * (1 − exp(−conc / K))"})
    assert res["title"] != "Error"


def test_undefined_derivative_at_zero_uses_a_central_difference():
    # d/db2 of b1 * x^b2 is b1 * x^b2 * log(x): 0 * -Inf at x = 0.
    rng = np.random.default_rng(4)
    x = np.linspace(0, 4, 40)
    df = pd.DataFrame({"x": x, "y": 3 * x ** 1.7 + rng.normal(0, 0.2, x.size)})
    res = _run(df, dv="y", predictors=["x"], model="b1 * x^b2", start="b1 = 1, b2 = 1")
    rows = {r[0]: r for r in _table(res, "Parameter Estimates")["data"]}
    pos = df[df.x > 0]
    ref = optimize.curve_fit(lambda t, a, b: a * t ** b, pos.x, pos.y, p0=[1, 1])[0]
    # The x = 0 point has zero residual sensitivity, so the fits coincide.
    assert rows["b1"][1] == pytest.approx(ref[0], rel=1e-6)
    assert rows["b2"][1] == pytest.approx(ref[1], rel=1e-6)
    assert any("central differences" in b.get("content", "") for b in res["blocks"])


def test_nonconvergence_is_an_error_with_advice():
    # NIST BoxBOD from its far start 1: the iteration ends at a singular gradient.
    df = pd.DataFrame({"y": [109.0, 149, 149, 191, 213, 224], "x": [1.0, 2, 3, 5, 7, 10]})
    msg = _error(_run(df, dv="y", predictors=["x"], model="b1 * (1 - exp(-b2 * x))",
                      start="b1 = 1, b2 = 1"))
    assert "singular gradient" in msg and "Try other starting values" in msg
    res = _run(df, dv="y", predictors=["x"], model="b1 * (1 - exp(-b2 * x))",
               start="b1 = 100, b2 = 0.75")  # NIST start 2
    rows = {r[0]: r for r in _table(res, "Parameter Estimates")["data"]}
    assert rows["b1"][1] == pytest.approx(213.80940889, rel=1e-9)  # NIST certified


def test_gauss_newton_and_port_run_r_nls_as_is():
    for algorithm, label in (("gauss_newton", "Gauss–Newton"), ("port", "PORT")):
        res = _run(PUROMYCIN, **MM, algorithm=algorithm)
        assert any(label in b.get("content", "") for b in res["blocks"] if b.get("type") == "success")
        rows = {r[0]: r for r in _table(res, "Parameter Estimates")["data"]}
        assert rows["Vm"][1] == pytest.approx(_mm_fit()[0][0], rel=1e-5)


def test_column_names_need_backticks_only_in_the_expression():
    df = PUROMYCIN.rename(columns={"conc": "conc (mM)"})
    res = _run(df, dv="rate", predictors=["conc (mM)"], model="Vm * `conc (mM)` / (K + `conc (mM)`)",
               start="Vm = 200, K = 0.1")
    rows = {r[0]: r for r in _table(res, "Parameter Estimates")["data"]}
    assert rows["Vm"][1] == pytest.approx(_mm_fit()[0][0], rel=1e-10)


def test_unused_selected_predictor_is_mentioned_and_correlation_shown():
    res = _run(PUROMYCIN.assign(other=1.0), dv="rate", predictors=["conc", "other"],
               model=MM["model"], start=MM["start"])
    assert any("not used in the model: other" in b.get("content", "") for b in res["blocks"])
    corr = _table(res, "Correlation of Estimates")
    assert corr["data"][0][1] == pytest.approx(1.0) and -1 <= corr["data"][0][2] <= 1


def test_large_dataset_goes_through_the_binary_path():
    rng = np.random.default_rng(9)
    x = rng.uniform(0, 5, 6000)
    df = pd.DataFrame({"x": x, "y": 10 * np.exp(-0.7 * x) + 2 + rng.normal(0, 0.1, x.size)})
    res = _run(df, dv="y", predictors=["x"], model="a * exp(-k * x) + c",
               start="a = 5, k = 1, c = 0")
    rows = {r[0]: r for r in _table(res, "Parameter Estimates")["data"]}
    assert rows["k"][1] == pytest.approx(0.7, abs=0.01)
    resid = next(b for b in res["blocks"] if b.get("title") == "Residual plot")
    assert len(resid["plotly"]["data"][0]["y"]) == 6000
