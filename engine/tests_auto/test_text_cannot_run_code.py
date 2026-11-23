"""Typed options and column names must not run code when an analysis is opened.

Shared project files and datasets carry lavaan model text and column names. Each hostile
input here writes a flag file if it is ever evaluated. PINNED holds numbers recorded from
the commit before these checks existed (ce849f3), so valid requests are shown unchanged.
The older mixed models have their own checks and tests; the Scripts page runs code on purpose.
"""

import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import r_bridge
from analyzer import TEST_REGISTRY

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")

R_SCRIPTS = Path(r_bridge.__file__).parent / "r_scripts"


def _frame():
    rng = np.random.default_rng(11)
    n = 120
    x1, x2, x3 = rng.normal(size=n), rng.normal(size=n), rng.normal(size=n)
    eta = 0.8 * x1 - 0.5 * x2
    time = rng.exponential(np.exp(-0.4 * x1)) + 0.05
    return pd.DataFrame({
        "x1": x1, "x2": x2, "x3": x3,
        "y": 1 + eta + rng.normal(size=n),
        "y2": 2 - eta + rng.normal(size=n),
        "m": 0.5 * x1 + rng.normal(size=n),
        "pre": rng.normal(size=n), "mid": rng.normal(size=n), "post": rng.normal(size=n),
        "bin": (eta + rng.logistic(size=n) > 0).astype(int),
        "cnt": rng.poisson(np.exp(0.3 + 0.3 * x1)),
        "zero": rng.poisson(np.exp(0.5 + 0.3 * x1)) * rng.binomial(1, 0.7, n),
        "ord": np.digitize(eta + rng.logistic(size=n), [-1, 1]) + 1,
        "cat": np.array(["a", "b", "c"])[(eta > 0.5).astype(int) + (eta + rng.normal(size=n) > 0).astype(int)],
        "prop": 1 / (1 + np.exp(-0.5 * x1 + rng.normal(0, 0.5, n))),
        "g": np.tile(["p", "q"], n // 2),
        "clust": np.repeat([f"c{i}" for i in range(n // 6)], 6),
        "time": time,
        "start": np.zeros(n),
        "stop": time,
        "status": rng.binomial(1, 0.75, n),
        "risk": 1 / (1 + np.exp(-eta)),
    })


# Every analysis (outside mixed.R) where a column name ran code on the base commit.
# `pin=False`: resampling varies the numbers, the result is only a plot, or the fit fails
# in the bundled survival package, so only the flag is checked.
CASES = {
    "logistic_regression": ({"dv": "bin", "predictor": "x1"}, True),
    "poisson_regression": ({"dv": "cnt", "predictor": "x1"}, True),
    "negative_binomial_regression": ({"dv": "cnt", "predictor": "x1"}, True),
    "multinomial_logistic": ({"dv": "cat", "predictor": "x1"}, True),
    "ordinal_logistic": ({"dv": "ord", "predictor": "x1"}, True),
    "beta_regression": ({"dv": "prop", "predictors": ["x1", "x2"]}, True),
    "quantile_regression": ({"dv": "y", "predictors": ["x1", "x2"]}, True),
    "tobit_regression": ({"dv": "y", "predictors": ["x1", "x2"], "lower": -2}, True),
    "zero_inflated_regression": ({"dv": "zero", "predictors": ["x1"], "inflate": ["x2"]}, True),
    "vif": ({"predictors": ["x1", "x2", "x3"]}, True),
    "tolerance": ({"predictors": ["x1", "x2", "x3"]}, True),
    "r_ps_match": ({"treatment": "bin", "outcome": "y", "covariates": ["x1", "x2"]}, True),
    "r_ps_weight": ({"treatment": "bin", "outcome": "y", "covariates": ["x1", "x2"]}, True),
    "r_aipw": ({"treatment": "bin", "outcome": "y", "covariates": ["x1", "x2"]}, True),
    "r_mediation": ({"treatment": "x1", "mediator": "m", "outcome": "y", "covariates": ["x2"], "boot": 20}, False),
    "r_did": ({"outcome": "y", "group": "bin", "time": "g", "covariates": ["x1"]}, True),
    "r_mancova": ({"dvs": ["y", "y2"], "group": "g", "covariates": ["x1"]}, True),
    "r_rm_manova": ({"measures": ["pre", "mid", "post"], "group": "g"}, True),
    "r_regression_table": ({"outcome": "bin", "predictors": ["x1", "x2"], "model_type": "logistic"}, True),
    "r_univariate_regression": ({"outcome": "bin", "predictors": ["x1", "x2"], "model_type": "logistic"}, True),
    "r_aft": ({"time": "time", "status": "status", "predictors": ["x1", "x2"]}, True),
    "r_cause_specific": ({"time": "time", "status": "status", "predictors": ["x1", "x2"]}, True),
    "r_cox_assumptions": ({"time": "time", "status": "status", "predictors": ["x1", "x2"]}, True),
    "r_cox_frailty": ({"time": "time", "status": "status", "cluster": "clust", "predictors": ["x1"]}, False),
    "r_cox_time_varying": ({"start": "start", "stop": "stop", "status": "status", "predictors": ["x1", "x2"]}, True),
    "r_martingale_residuals": ({"time": "time", "status": "status", "predictors": ["x1", "x2"]}, True),
    "r_decision_curve": ({"outcome": "bin", "predictors": ["x1", "x2"]}, False),
    "r_prediction_calibration": ({"outcome": "bin", "predictors": ["x1", "x2"], "B": 20}, False),
    "r_prediction_validate": ({"outcome": "bin", "predictors": ["x1", "x2"], "B": 20}, False),
}

PINNED = {
    'logistic_regression': [120.0, 0.637499869, 0.214360538, 2.9739609486, 0.0029398249, 0.1939967042, 0.0593679812, 159.3484963739, 0.6333333333, 25.0, 15.0, 29.0],
    'poisson_regression': [120.0, 0.2119057693, 0.4033819229, 0.0837251407, 1.4968784747, 1.4505e-06, 356.2359058263, 118.0, 146.5995154451, 135.0425732741, 1.242368775, 1.1444285871],
    'negative_binomial_regression': [120.0, 0.2120273464, 0.4030254896, 0.0894020226, 1.4963450324, 0.0860023962, 11.6275830045, 6.5438e-06, 357.4113527778],
    'multinomial_logistic': [0.5868903813, -0.2528222976, 1.7983874122, 3.0806512842, -1.5561399561, 21.7725779161, 120.0, 3.0, 201.8457810628, -96.9228905314, 63.6198322849, 2.0],
    'ordinal_logistic': [0.6639705255, 0.1897916389, 3.4984182088, 0.0004680266, 1.9424897479, 120.0, -124.7934388292, 255.5868776583, -0.9370536666, 0.7427284322],
    'beta_regression': [0.0092428093, 0.0440120621, 0.8336627737, 0.4075978703, 0.0478680609, 0.0, 0.041922408, 0.0495705866, 0.3977137874],
    'quantile_regression': [1.0519152307, 0.1392571603, 0.0, 0.761184742, 0.1253137702, 1.59e-08, -0.5848569965, 0.1359659596, 3.53607e-05],
    'tobit_regression': [0.9462770739, 0.0864117101, 0.0, 0.7367500213, 0.0915283692, 0.0, -0.4929236572, 0.0973469562, 4.115e-07, 0.9453185813, 0.061020052, 0.0],
    'zero_inflated_regression': [0.430044971, 0.1021122895, 2.53691e-05, 0.2101624287, 0.0930573141, 0.0239195342, -1.7264432254, 0.4933413917, 0.0004661492, 0.3534796627, 0.4129105529, 0.3919599646],
    'vif': [1.0218074217, 0.9786579925, 1.0176576793, 0.9826487043, 1.007346953, 0.992706631],
    'tolerance': [0.9786579925, 1.0218074217, 0.9826487043, 1.0176576793, 0.992706631, 1.007346953],
    'r_ps_match': [0.756, 1.077, 0.565, 0.795, -0.367, -0.528, 0.7446, 0.1789, 6.41937e-05, 0.6426, 0.2241, 0.0049866089],
    'r_ps_weight': [0.756, -0.035, 0.586, -0.017, -0.329, 0.063, 1.1233, 0.1958, 7.58e-08, -0.1633, 0.2547, 0.5227577389],
    'r_aipw': [-0.11, 0.197, -0.559, 0.5763491843],
    'r_did': [1.1688, 0.222, 6.623e-07, -0.4218, 0.2858, 0.1427742673, -0.4166, 0.3049, 0.1745383357, 0.6876, 0.1015, 6e-10],
    'r_mancova': [1.0, 0.6989057525, 134.6307143845, 2.0, 116.0, 0.0, 1.0, 0.0068862592, 0.4021724997, 2.0, 116.0, 0.6697943339],
    'r_rm_manova': [1.0, 0.0002392911, 0.0282431055, 1.0, 118.0, 0.8668262556, 1.0, 0.0001967286, 0.0232185482, 1.0, 118.0, 0.8791503565],
    # Publication tables show gtsummary's printed estimates; CIs are text cells, p values numeric.
    'r_regression_table': [2.09, 0.00115202929677576, 0.59, 0.0229472399806674],
    'r_univariate_regression': [120.0, 0.64, 0.00293981187091381, 120.0, -0.38, 0.0750897675231122],
    'r_aft': [0.2429, 0.0905, 2.68, 0.007257387, -0.1139, 0.0939, -1.21, 0.224858491, -0.0824, 0.0942, -0.87, 0.3822120681],
    'r_cause_specific': [0.124, 0.1106, 1.12, 0.2619610632, 0.1159, 0.1087, 1.07, 0.2862041494],
    'r_cox_assumptions': [0.091, 1.0, 0.7634534947, 0.008, 1.0, 0.9292234348, 0.102, 2.0, 0.9500671986],
    'r_cox_time_varying': [0.124, 0.1106, 1.12, 0.2619610632, 0.1159, 0.1087, 1.07, 0.2862041494],
    'r_martingale_residuals': [-2.8922562254, -0.4698688784, 0.2230201504, 0.729729573, 0.9893430747, 0.0, 0.8820122201, 120.0, 97.0, 24.0, -0.2506873275, -0.0022459921],
    'sem:defined': [7.15, 8.0, 0.5207, 1.0, 1.0039, 0.0, 0.0205, 5634.89, 5683.04, 1.0, 0.0, 0.671],
    'sem:equality': [2.11, 1.0, 0.1464, 0.9866, 0.9597, 0.0608, 0.0345, 2870.18, 2888.69, 1.0, 0.0, 0.615],
    'sem:bounds': [0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 2870.07, 2892.29, 1.0, 0.0, 0.609, 0.7635],
    'sem:starts': [0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 2870.07, 2892.29, 1.0, 0.0, 0.609, 0.7635],
    'sem:labels': [2.11, 1.0, 0.1464, 0.9866, 0.9597, 0.0608, 0.0345, 2870.18, 2888.69, 1.0, 0.0, 0.615],
    'sem:comments': [0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 2870.07, 2892.29, 1.0, 0.0, 0.609, 0.7635],
}


def _run(test, df, params):
    return TEST_REGISTRY[test]["run"](df=df, dataset_id="d", **params)


def _errors(res):
    return [str(b.get("content")) for b in res.get("blocks", []) if b.get("type") == "error"]


def _numbers(res, limit=12):
    """The first finite numbers in the result's tables."""
    out = []
    for block in res.get("blocks", []):
        for row in block.get("data") or []:
            for cell in row if isinstance(row, (list, tuple)) else ():
                if isinstance(cell, str):  # publication tables hold formatted text
                    try:
                        cell = float(cell)
                    except ValueError:
                        continue
                if isinstance(cell, (int, float, np.floating)) and not isinstance(cell, bool) and math.isfinite(cell):
                    out.append(float(cell))
    return out[:limit]


def _columns_of(params, df):
    names = []
    for value in params.values():
        for c in value if isinstance(value, list) else [value]:
            if isinstance(c, str) and c in df.columns and c not in names:
                names.append(c)
    return names


def _renamed(df, params, column, name):
    new = {k: ([name if x == column else x for x in v] if isinstance(v, list) else (name if v == column else v))
           for k, v in params.items()}
    return df.rename(columns={column: name}), new


def _attempt(test, df, params):
    """Run an analysis whose input may be refused; an exception is a refusal too."""
    try:
        return _run(test, df, params)
    except ValueError as exc:
        return {"blocks": [{"type": "error", "content": str(exc)}]}


def _names(flag):
    path = flag.as_posix()
    return {
        "backtick": f'pi`+file.create("{path}")+`pi',
        "bare_call": f'file.create("{path}")',
        "braces": '{file.create("%s")}' % path,
    }


# ── column names ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize("test", CASES)
def test_a_backtick_in_a_column_name_never_runs(test, tmp_path):
    params, _ = CASES[test]
    df = _frame()
    for column in _columns_of(params, df):
        flag = tmp_path / f"{test}_{column}"
        d2, p2 = _renamed(df, params, column, _names(flag)["backtick"])
        _attempt(test, d2, p2)
        assert not flag.exists(), f"{test}: the column in role of '{column}' ran code"


@pytest.mark.parametrize("test", ["r_ps_match", "r_ps_weight"])
@pytest.mark.parametrize("payload", ["bare_call", "braces"])
def test_the_response_of_a_formula_is_quoted(test, payload, tmp_path):
    """.mk_formula used to paste the response in unquoted, so no backtick was even needed."""
    params, _ = CASES[test]
    df = _frame()
    for column in _columns_of(params, df):
        flag = tmp_path / f"{test}_{column}"
        d2, p2 = _renamed(df, params, column, _names(flag)[payload])
        _attempt(test, d2, p2)
        assert not flag.exists(), f"{test}: the column in role of '{column}' ran code"


def test_a_refused_column_name_says_what_to_do(tmp_path):
    # r_did has no Python implementation to fall back on when R refuses.
    params, _ = CASES["r_did"]
    d2, p2 = _renamed(_frame(), params, "x1", _names(tmp_path / "f")["backtick"])
    res = _attempt("r_did", d2, p2)
    assert any("backtick" in e and "Rename the column" in e for e in _errors(res)), res


def test_a_refused_name_leaves_the_python_implementation_working(tmp_path):
    """Analyses migrated to R keep their Python fallback, which needs no formula."""
    params, _ = CASES["logistic_regression"]
    df = _frame()
    flag = tmp_path / "f"
    d2, p2 = _renamed(df, params, "x1", _names(flag)["backtick"])
    res = _run("logistic_regression", d2, p2)
    assert not flag.exists()
    assert not _errors(res)


@pytest.mark.parametrize("test", [t for t, (_, pin) in CASES.items() if pin])
def test_valid_requests_keep_their_numbers(test):
    params, _ = CASES[test]
    res = _run(test, _frame(), params)
    assert not _errors(res), _errors(res)
    assert _numbers(res) == pytest.approx(PINNED[test], rel=1e-6, abs=1e-8)


@pytest.mark.parametrize("test,column", [
    ("logistic_regression", "x1"), ("r_did", "x1"), ("r_mancova", "y"), ("vif", "x2"),
    ("r_aft", "x1"), ("zero_inflated_regression", "x2"), ("r_ps_match", "bin"),
])
def test_awkward_but_harmless_names_still_work(test, column):
    params, _ = CASES[test]
    df = _frame()
    plain = _run(test, df, params)
    d2, p2 = _renamed(df, params, column, "weight (kg) + 'a' {b} %")
    assert not _errors(_run(test, d2, p2))
    assert _numbers(_run(test, d2, p2)) == pytest.approx(_numbers(plain), rel=1e-9, abs=1e-10)


@pytest.mark.parametrize("family", ["binomial", "poisson"])
@pytest.mark.parametrize("payload", ["bare_call", "braces"])
def test_a_glmm_response_name_never_runs(family, payload, tmp_path):
    """glmer re-read a binomial response's name unquoted, however it was quoted."""
    df = _frame()
    params = {"y": "bin" if family == "binomial" else "cnt", "fixed": ["x1"], "group": ["clust"], "family": family}
    plain = _run("r_glmm", df, params)
    flag = tmp_path / "f"
    d2, p2 = _renamed(df, params, params["y"], _names(flag)[payload])
    res = _attempt("r_glmm", d2, p2)
    assert not flag.exists()
    assert not _errors(res), _errors(res)
    assert _numbers(res) == pytest.approx(_numbers(plain), rel=1e-9, abs=1e-10)


@pytest.mark.parametrize("test", ["r_ps_match", "r_ps_weight"])
def test_internal_names_do_not_reach_the_results(test):
    params, _ = CASES[test]
    d2, p2 = _renamed(_frame(), params, "x1", "weight (kg)")
    d2, p2 = _renamed(d2, p2, "bin", "treated arm")
    res = _run(test, d2, p2)
    assert not _errors(res), _errors(res)
    text = str(res)
    assert "weight (kg)" in text and "treated arm" in text
    assert not re.search(r"\.v\d+\.", text), text


@pytest.mark.parametrize("test", ["r_ps_match", "r_ps_weight"])
def test_a_package_error_names_the_users_column(test):
    params, _ = CASES[test]
    df = _frame().assign(constant=1.0)  # no variation, so the treatment cannot be used
    d2, p2 = _renamed(df, {**params, "treatment": "constant"}, "constant", "my treatment")
    res = _attempt(test, d2, p2)
    assert not re.search(r"\.v\d+\.", str(res)), res


def _builder_frame():
    rng = np.random.default_rng(23)
    n = 120
    return pd.DataFrame({
        "y": rng.normal(10, 2, n), "time": rng.exponential(5, n) + 0.5, "event": rng.binomial(1, 0.7, n),
        "a": np.tile(["p", "q"], n // 2), "b": np.tile(["r", "s", "t"], n // 3), "x": rng.normal(size=n),
        "w": rng.uniform(0.5, 2, n), "subject": np.repeat([f"s{i:02d}" for i in range(n // 6)], 6),
    })


BUILDERS = {
    "r_linear_model": {"dv": "y", "factors": ["a"], "covariates": ["x"], "weight": "w"},
    "r_generalized_linear_model": {"dv": "event", "factors": ["a"], "covariates": ["x"], "family": "binomial", "weight": "w"},
    "r_mixed_model": {"dv": "y", "factors": ["a"], "covariates": ["x"], "groups": ["subject"], "random_slopes": ["x"], "weight": "w"},
    "r_survival_model": {"dv": "time", "status": "event", "factors": ["a"], "covariates": ["x"], "strata": "b",
                         "cluster": "subject", "weight": "w"},
}
BUILDER_TEXT = {
    "r_linear_model": ["terms", "blocks", "emm"],
    "r_generalized_linear_model": ["terms", "blocks", "emm"],
    "r_mixed_model": ["terms", "random", "emm"],
    "r_survival_model": ["terms", "blocks", "emm", "event"],
}
BUILDER_ATTACKS = [
    'file.create("{f}")', 'a + file.create("{f}")', 'a; file.create("{f}")', 'I(file.create("{f}"))',
    'log(file.create("{f}"))', 'poly(file.create("{f}"), 2)', '`a` + `x`) + file.create("{f}") + (`a`',
    '(1 | file.create("{f}"))', '(file.create("{f}") | subject)', 'a | file.create("{f}")',
    '{{file.create("{f}")}}', '"); file.create("{f}"); ("',
]


@pytest.mark.parametrize("test", BUILDERS)
def test_the_model_builders_accept_their_ordinary_request(test):
    assert not _errors(_run(test, _builder_frame(), BUILDERS[test]))


@pytest.mark.parametrize("test", BUILDERS)
@pytest.mark.parametrize("payload", ["backtick", "bare_call", "braces"])
def test_a_model_builder_column_name_never_runs(test, payload, tmp_path):
    params = BUILDERS[test]
    df = _builder_frame()
    for column in _columns_of(params, df):
        flag = tmp_path / f"{test}_{column}"
        d2, p2 = _renamed(df, params, column, _names(flag)[payload])
        _attempt(test, d2, p2)
        assert not flag.exists(), f"{test}: the column in role of '{column}' ran code"


@pytest.mark.parametrize("test", BUILDERS)
@pytest.mark.parametrize("attack", BUILDER_ATTACKS)
def test_model_builder_text_never_runs(test, attack, tmp_path):
    df = _builder_frame()
    for i, option in enumerate(BUILDER_TEXT[test]):
        flag = tmp_path / f"{option}_{i}"
        _attempt(test, df, {**BUILDERS[test], option: attack.format(f=flag.as_posix())})
        assert not flag.exists(), f"{test}: the option '{option}' ran code"


def test_no_formula_builder_quotes_a_name_by_hand():
    """Outside dispatch.R's .bq(), nothing may do this again."""
    offenders = []
    for path in R_SCRIPTS.glob("*.R"):
        if path.name == "dispatch.R":
            continue
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            # A text left-hand side would be taken for a column name and fail, so it must be quote()d.
            if '`%s`' in line or re.search(r'\.mk_formula\("[^"]*\(', line):
                offenders.append(f"{path.name}:{i}: {line.strip()}")
    assert not offenders, offenders


# ── MANOVA and patsy ──────────────────────────────────────────────────────────


@pytest.mark.parametrize("payload", ["backtick", "bare_call", "braces", "python"])
def test_manova_formula_only_holds_internal_names(payload, tmp_path):
    df = _frame()
    params = {"variables": ["y", "y2"], "group": "g"}
    plain = _run("manova", df, params)
    flag = tmp_path / "flag"
    name = dict(_names(flag), python=f'__import__("pathlib").Path("{flag.as_posix()}").touch()')[payload]
    for column in ("y", "g"):
        d2, p2 = _renamed(df, params, column, name)
        res = _run("manova", d2, p2)
        assert not flag.exists()
        assert _numbers(res) == pytest.approx(_numbers(plain), rel=1e-12)


# ── lavaan model text ─────────────────────────────────────────────────────────

SEM_TESTS = ["r_cfa", "r_sem", "r_growth"]
BASE = "f =~ x1 + b*x2 + x3\nf2 =~ y + m + pre\n"
# P is a quote-free path: lavaan strips quotes from constraints, so this is what would reach R.
ATTACKS = {
    "defined": BASE + "q := file.create(P) + b",
    "defined_lhs": BASE + "file.create(P) := b",
    "equal_rhs": BASE + "b == file.create(P) + 0",
    "equal_lhs": BASE + "file.create(P) == b",
    "greater": BASE + "b > file.create(P)",
    "less": BASE + "b < file.create(P)",
    "wrapped_function": BASE + "q := (file.create)(P) + b",
    "namespace": BASE + "q := base::file.create(P) + b",
    "backtick_function": BASE + "q := `file.create`(P) + b",
    "string_function": BASE + 'q := "file.create"(P) + b',
    "split_over_lines": BASE + "q := file.create\n(P) + b",
    "modifier": "f =~ x1 + file.create(P)*x2 + x3",
    "start": "f =~ x1 + start(file.create(P))*x2 + x3",
    "start_shorthand": "f =~ x1 + file.create(P)?x2 + x3",
    "inside_allowed": "f =~ x1 + start(abs(file.create(P)))*x2 + x3",
    "efa": "efa(file.create(P))*f =~ x1 + x2 + x3",
    "regression": BASE + "f2 ~ file.create(P)*f",
    "intercept": BASE + "x1 ~ file.create(P)*1",
    "threshold": BASE + "x1 | file.create(P)*t1",
    "after_semicolon": "f =~ x1 + x2 + x3; q := file.create(P)",
    "after_comment_line": "# comment\nf =~ x1 + x2 + x3 # note\nq := file.create(P)",
    "carriage_return": "f =~ x1 + x2 + x3 # note\rq := file.create(P)",
    "rebound_name": "f =~ x1 + c(abs = file.create, abs(P))*x2 + x3",
    "assigned_name": "f =~ x1 + c((abs <- file.create), abs(P))*x2 + x3",
    "label_text": 'f =~ x1 + label("a+file.create(P)")*x2 + x3\nq := 2*a',
    "plain_label_text": 'f =~ x1 + "a+file.create(P)"*x2 + x3\nq := 2*a',
    "single_quoted": "f =~ x1 + 'file.create'(P)*x2 + x3",
    "unclosed_quote": 'f =~ x1 + "x2 + x3\nq := file.create(P)',
}


def _quote_free(flag):
    return "intToUtf8(c(" + ",".join(str(ord(c)) for c in flag.as_posix()) + "))"


@pytest.mark.parametrize("test", SEM_TESTS)
@pytest.mark.parametrize("attack", ATTACKS)
def test_lavaan_text_never_runs(test, attack, tmp_path):
    flag = tmp_path / "flag"
    df = _frame()
    res = _run(test, df, {"variables": ["x1", "x2", "x3", "y", "m", "pre"],
                          "model": ATTACKS[attack].replace("P", _quote_free(flag))})
    assert not flag.exists(), f"{attack} ran code in {test}"
    assert _errors(res), f"{attack} was not refused in {test}"


@pytest.mark.parametrize("test", SEM_TESTS)
def test_lavaan_text_with_quotes_never_runs(test, tmp_path):
    flag = tmp_path / "flag"
    model = f'f =~ x1 + file.create("{flag.as_posix()}")*x2 + x3'
    res = _run(test, _frame(), {"variables": ["x1", "x2", "x3"], "model": model})
    assert not flag.exists()
    assert any("cannot use" in e for e in _errors(res)), res


def _sem_frame():
    rng = np.random.default_rng(1)
    lat = rng.normal(size=300)
    return pd.DataFrame({f"x{i}": lat * (0.7 + i * 0.05) + rng.normal(size=300) for i in range(1, 7)})


VALID_MODELS = {
    "plain": "f =~ x1 + x2 + x3",
    "two_factors": "f =~ x1 + x2 + x3\nf2 =~ x4 + x5 + x6\nf2 ~ f",
    "defined": "f =~ x1 + a*x2 + x3\nf2 =~ x4 + b*x5 + x6\nf2 ~ c*f\nab := a*b\nt2 := a + b*c\nr := a/(1+b)^2",
    "defined_with_functions": "f =~ x1 + a*x2 + b*x3\nd := abs(a) - sqrt(b^2) + exp(log(a))\np := pnorm(a)",
    "power_stars": "f =~ x1 + a*x2 + x3\nq := a**2",
    "equality": "f =~ x1 + a*x2 + b*x3\na == b",
    "equality_expression": "f =~ x1 + a*x2 + b*x3\na - b == 0",
    "bounds": "f =~ x1 + a*x2 + b*x3\na > 0\nb < 5",
    "bound_expression": "f =~ x1 + a*x2 + b*x3\na - b > -3",
    "fixed": "f =~ 1*x1 + 0.5*x2 + x3",
    "fixed_modifier": "f =~ fixed(1)*x1 + x2 + x3",
    "freed": "f =~ NA*x1 + x2 + x3\nf ~~ 1*f",
    "starts": "f =~ x1 + start(0.8)*x2 + 0.9?x3",
    "labels": 'f =~ x1 + label("a")*x2 + equal("a")*x3',
    "single_quotes": "f =~ x1 + label('a')*x2 + x3",
    "equal_parameter": 'f =~ x1 + x2 + x3\nf2 =~ x4 + l5*x5 + equal("f2=~x5")*x6',
    "bound_modifiers": "f =~ x1 + lower(0)*x2 + upper(5)*x3",
    "numeric_expressions": "f =~ x1 + sqrt(2)*x2 + 1/3*x3",
    "negative_scientific": "f =~ x1 + -0.5*x2 + 1e-1*x3",
    "variances": "f =~ x1 + x2 + x3\nx1 ~~ x1\nx2 ~~ 0.5*x2",
    "intercepts": "f =~ x1 + x2 + x3\nx1 ~ 1\nf ~ 0*1",
    "comments": '# parens (x), a "quote", don\'t; f(x)\nf =~ x1 + x2 ! bang (x)\n  + x3 # more; system("x")',
    "semicolons": "f =~ x1 + x2 + x3; f2 =~ x4 + x5 + x6",
    "multiple_lines": "f =~ x1 +\n  x2 +\n  x3\n",
    "windows_lines": "f =~ x1 + a*x2 + x3\r\nq := 2*a\r\n",
    "formative": "f <~ x1 + x2\nf ~~ 0*f\nf ~ x3",
    "efa_block": 'efa("e")*f1 + efa("e")*f2 =~ x1 + x2 + x3 + x4 + x5 + x6',
    "scale": "f =~ x1 + x2 + x3\nx1 ~*~ 1*x1",
    "dotted_names": "f.a =~ x1 + l_1*x2 + l.2*x3\nq.1 := l_1*l.2",
    "split_operator": "f = ~ x1 + x2 + x3",
}


@pytest.mark.parametrize("name", VALID_MODELS)
def test_valid_lavaan_syntax_is_accepted(name):
    df = _sem_frame()
    res = _run("r_sem", df, {"variables": list(df.columns), "model": VALID_MODELS[name]})
    assert not _errors(res), _errors(res)


@pytest.mark.parametrize("name", ["defined", "equality", "bounds", "starts", "labels", "comments"])
def test_valid_lavaan_models_keep_their_numbers(name):
    df = _sem_frame()
    res = _run("r_sem", df, {"variables": list(df.columns), "model": VALID_MODELS[name]})
    assert _numbers(res) == pytest.approx(PINNED[f"sem:{name}"], rel=1e-5, abs=1e-6)


def test_a_defined_parameter_is_the_product_of_its_labels():
    df = _sem_frame()
    r = r_bridge.run_r("sem", {"data": {c: df[c].tolist() for c in df.columns}, "roles": {"variables": list(df.columns)},
                               "model": VALID_MODELS["defined"]})
    rows = r["parameters"]
    est = {(p["lhs"], p["rhs"]): p["est"] for p in rows if p["op"] in ("=~", "~")}
    ab = next(p["est"] for p in rows if p["op"] == ":=" and p["lhs"] == "ab")
    assert ab == pytest.approx(est[("f", "x2")] * est[("f2", "x5")], rel=1e-9)
