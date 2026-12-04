"""Optimal and modern designs (calculators/doe_optimal.py) against known results."""

import itertools

import numpy as np
import pytest

import calculators
from calculators import doe_optimal as opt


def test_d_optimal_quadratic_in_one_factor_is_minus_one_zero_one():
    x = opt.optimal_design(1, 3, "quadratic", "D")
    assert sorted(x[:, 0]) == [-1.0, 0.0, 1.0]


def test_d_optimal_main_effects_in_four_runs_is_the_factorial():
    x = opt.optimal_design(2, 4, "linear", "D")
    assert sorted(map(tuple, x)) == sorted(itertools.product([-1.0, 1.0], repeat=2))


def test_i_optimal_predicts_better_than_d_optimal():
    xd = opt.optimal_design(2, 9, "quadratic", "D")
    xi = opt.optimal_design(2, 9, "quadratic", "I")
    Fc = opt.model_matrix(opt.candidates(2, "quadratic"), "quadratic")
    apv = lambda x: opt._avg_pred_var(opt.model_matrix(x, "quadratic"), Fc)  # noqa: E731
    assert apv(xi) <= apv(xd) + 1e-12


def test_constraints_and_augmentation():
    x = opt.optimal_design(2, 6, "interaction", "D", constraints="A + B <= 1", factors=["A", "B"])
    assert np.all(x.sum(axis=1) <= 1 + 1e-12)
    kept = np.array([[1.0, 1.0], [-1.0, -1.0]])
    new = opt.optimal_design(2, 3, "linear", "D", fixed_runs=kept)
    assert len(new) == 3


@pytest.mark.parametrize("m", [4, 6, 8, 12, 14])
def test_conference_matrices(m):
    C = opt.conference_matrix(m)
    np.testing.assert_allclose(C.T @ C, (m - 1) * np.eye(m), atol=1e-12)


@pytest.mark.parametrize("k", [3, 5, 6, 7, 10])
def test_definitive_screening_main_effects_are_clear_of_second_order_terms(k):
    D = opt.definitive_screening(k)
    m = k + (k % 2)
    while not opt._is_prime(m - 1):
        m += 2
    assert len(D) == 2 * m + 1  # [C; -C; 0]
    main = D
    second = np.column_stack([D[:, i] * D[:, j] for i, j in itertools.combinations(range(k), 2)] +
                             [D[:, j] ** 2 for j in range(k)])
    np.testing.assert_allclose(main.T @ main, np.diag(np.diag(main.T @ main)), atol=1e-12)
    np.testing.assert_allclose(main.T @ second, 0, atol=1e-12)
    assert set(np.unique(D)) <= {-1.0, 0.0, 1.0}


def test_mixtures_and_latin_hypercubes():
    lat = opt.simplex_lattice(3, 2)
    assert len(lat) == 6 and np.allclose(lat.sum(axis=1), 1)
    cen = opt.simplex_centroid(3)
    assert len(cen) == 7
    act = opt.pseudo_to_actual(lat, np.array([0.1, 0.2, 0.0]))
    assert np.allclose(act.sum(axis=1), 1) and np.all(act[:, 0] >= 0.1 - 1e-12)
    lhs = opt.maximin_lhs(8, 3)
    for j in range(3):
        strata = np.floor((lhs[:, j] + 1) / 2 * 8).astype(int)
        assert sorted(strata) == list(range(8))  # one point per stratum in every column


def test_power_matches_the_noncentral_t_for_a_factorial():
    from scipy import stats

    X = opt.model_matrix(np.array(list(itertools.product([-1.0, 1.0], repeat=3)) * 2, float), "linear")
    pw = opt.term_power(X, 1.0)
    lam, dfe = 1.0 / np.sqrt(1 / 16), 12
    tc = stats.t.ppf(0.975, dfe)
    assert pw[1] == pytest.approx(stats.nct.sf(tc, dfe, lam) + stats.nct.cdf(-tc, dfe, lam))


def test_calculator_methods_run():
    for method, extra in [("optimal", {"factors": "A, B", "runs": 8}), ("definitive_screening", {"factors": "A,B,C,D"}),
                          ("mixture", {"factors": "A,B,C"}), ("space_filling", {"factors": "A,B", "runs": 6})]:
        res = calculators.calculate("doe", {"method": method, **extra})
        assert any(b.get("title") == "Run sheet" for b in res["blocks"]), method
