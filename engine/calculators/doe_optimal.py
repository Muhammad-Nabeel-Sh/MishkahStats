"""Optimal and modern experimental designs (JMP parity), for the DOE calculator.

* D- and I-optimal designs for a linear, interaction or quadratic model, by
  Fedorov exchange over a candidate grid of coded levels (with linear
  constraints on the factors, and existing runs kept when augmenting a design).
  D maximises det(X'X); I minimises the average prediction variance over the
  candidate region.
* Definitive screening designs (Jones & Nachtsheim 2011): [C; -C; 0] from a
  conference matrix C (C'C = (m - 1) I), here by Paley's construction for
  m - 1 prime. Main effects are orthogonal to each other and to every
  second-order effect.
* Mixture designs: {q, m} simplex-lattice and simplex-centroid, with lower
  bounds through pseudo-components.
* Space-filling designs: maximin Latin hypercubes (best of many seeded draws).
* Power of each model term to detect an effect of a given size (in SDs), from
  the noncentral t with the design's (X'X)^-1 (as JMP's design evaluation).
"""

from __future__ import annotations

import itertools
import math
import re

import numpy as np
from scipy import stats


# ── model matrices ──────────────────────────────────────────────────────────

def model_matrix(x: np.ndarray, model: str) -> np.ndarray:
    n, k = x.shape
    cols = [np.ones(n)] + [x[:, j] for j in range(k)]
    if model in ("interaction", "quadratic"):
        cols += [x[:, i] * x[:, j] for i, j in itertools.combinations(range(k), 2)]
    if model == "quadratic":
        cols += [x[:, j] ** 2 for j in range(k)]
    return np.column_stack(cols)


def term_names(factors: list[str], model: str) -> list[str]:
    names = ["Intercept"] + list(factors)
    if model in ("interaction", "quadratic"):
        names += [f"{a}×{b}" for a, b in itertools.combinations(factors, 2)]
    if model == "quadratic":
        names += [f"{a}²" for a in factors]
    return names


def candidates(k: int, model: str, constraints: str = "", factors: list[str] | None = None) -> np.ndarray:
    levels = [-1.0, 0.0, 1.0] if model == "quadratic" else [-1.0, 0.0, 1.0]
    grid = np.array(list(itertools.product(levels, repeat=k)), float)
    if constraints:
        names = factors or [chr(65 + j) for j in range(k)]
        keep = np.ones(len(grid), bool)
        for part in re.split(r"[;\n]+", constraints):
            part = part.strip()
            if not part:
                continue
            m = re.fullmatch(r"(.+?)\s*(<=|>=|<|>)\s*(-?[0-9.]+)", part)
            if not m:
                raise ValueError(f"could not read the constraint '{part}'; use e.g. A + B <= 1")
            lhs = np.zeros(len(grid))
            for term in re.findall(r"([+-]?\s*[0-9.]*)\s*\*?\s*([A-Za-z_][A-Za-z0-9_]*)", m.group(1)):
                coef = term[0].replace(" ", "")
                c = float(coef) if coef not in ("", "+", "-") else (-1.0 if coef == "-" else 1.0)
                if term[1] not in names:
                    raise ValueError(f"'{term[1]}' is not a factor ({', '.join(names)})")
                lhs += c * grid[:, names.index(term[1])]
            v = float(m.group(3))
            keep &= {"<=": lhs <= v + 1e-12, "<": lhs < v, ">=": lhs >= v - 1e-12, ">": lhs > v}[m.group(2)]
        grid = grid[keep]
    return grid


def _avg_pred_var(X: np.ndarray, Fc: np.ndarray) -> float:
    try:
        M = np.linalg.inv(X.T @ X)
    except np.linalg.LinAlgError:
        return float("inf")
    return float(np.mean(np.einsum("ij,jk,ik->i", Fc, M, Fc)))


def optimal_design(k: int, n: int, model: str = "quadratic", criterion: str = "D", constraints: str = "",
                   factors: list[str] | None = None, fixed_runs: np.ndarray | None = None, seed: int = 1,
                   starts: int = 20) -> np.ndarray:
    """Fedorov exchange from several random starts; returns the new runs (fixed runs excluded)."""
    cand = candidates(k, model, constraints, factors)
    Fc = model_matrix(cand, model)
    p = Fc.shape[1]
    fixed = np.zeros((0, k)) if fixed_runs is None else np.asarray(fixed_runs, float)
    if n + len(fixed) < p:
        raise ValueError(f"the model has {p} terms, so it needs at least {p} runs (with any kept runs)")
    Ff = model_matrix(fixed, model) if len(fixed) else np.zeros((0, p))
    rng = np.random.default_rng(seed)

    def score(idx):
        X = np.vstack([Ff, Fc[idx]])
        if criterion == "D":
            sign, logdet = np.linalg.slogdet(X.T @ X)
            return logdet if sign > 0 else -np.inf
        return -_avg_pred_var(X, Fc)

    best_idx, best = None, -np.inf
    for _ in range(starts):
        idx = rng.choice(len(cand), n, replace=True)
        cur = score(idx)
        improved = True
        while improved:
            improved = False
            for i in range(n):
                for c in range(len(cand)):
                    if c == idx[i]:
                        continue
                    old = idx[i]
                    idx[i] = c
                    s = score(idx)
                    if s > cur + 1e-10:
                        cur, improved = s, True
                    else:
                        idx[i] = old
        if cur > best:
            best, best_idx = cur, idx.copy()
    if not np.isfinite(best):
        raise ValueError("no design of this size can estimate the model; add runs or relax the constraints")
    return cand[best_idx]


# ── definitive screening ────────────────────────────────────────────────────

def _is_prime(q: int) -> bool:
    return q >= 2 and all(q % d for d in range(2, int(q ** 0.5) + 1))


def conference_matrix(m: int) -> np.ndarray:
    """Paley's conference matrix of order m = q + 1, q prime (symmetric if q = 1 mod 4, skew if 3 mod 4)."""
    q = m - 1
    if not _is_prime(q):
        raise ValueError(f"no Paley conference matrix of order {m}")
    squares = {(i * i) % q for i in range(1, q)}
    chi = lambda a: 0 if a % q == 0 else (1 if a % q in squares else -1)  # noqa: E731
    Q = np.array([[chi(j - i) for j in range(q)] for i in range(q)], float)
    C = np.zeros((m, m))
    C[0, 1:] = 1
    C[1:, 0] = 1 if q % 4 == 1 else -1
    C[1:, 1:] = Q
    return C


def definitive_screening(k: int) -> np.ndarray:
    m = k + (k % 2)
    while not _is_prime(m - 1):
        m += 2
    C = conference_matrix(m)[:, :k]
    return np.vstack([C, -C, np.zeros((1, k))])


# ── mixtures and space filling ──────────────────────────────────────────────

def simplex_lattice(q: int, m: int) -> np.ndarray:
    pts = [c for c in itertools.product(range(m + 1), repeat=q) if sum(c) == m]
    return np.array(pts, float) / m


def simplex_centroid(q: int) -> np.ndarray:
    pts = []
    for r in range(1, q + 1):
        for comb in itertools.combinations(range(q), r):
            v = np.zeros(q)
            v[list(comb)] = 1 / r
            pts.append(v)
    return np.array(pts)


def pseudo_to_actual(z: np.ndarray, lower: np.ndarray) -> np.ndarray:
    """Pseudo-components (Cornell): x = L + (1 - sum L) z."""
    return lower + (1 - lower.sum()) * z


def maximin_lhs(n: int, k: int, seed: int = 1, draws: int = 200) -> np.ndarray:
    rng = np.random.default_rng(seed)
    best, best_d = None, -1.0
    for _ in range(draws):
        x = np.column_stack([(rng.permutation(n) + rng.random(n)) / n for _ in range(k)])
        d = min(np.linalg.norm(a - b) for a, b in itertools.combinations(x, 2))
        if d > best_d:
            best, best_d = x, d
    return best * 2 - 1  # coded -1 .. 1


# ── evaluation ─────────────────────────────────────────────────────────────

def term_power(X: np.ndarray, effect: float = 1.0, alpha: float = 0.05) -> np.ndarray:
    """Power to detect a coefficient of `effect` SDs (two-sided t test), for each term."""
    n, p = X.shape
    dfe = n - p
    if dfe < 1:
        return np.full(p, np.nan)
    M = np.linalg.inv(X.T @ X)
    lam = effect / np.sqrt(np.diag(M))
    tc = stats.t.ppf(1 - alpha / 2, dfe)
    return stats.nct.sf(tc, dfe, lam) + stats.nct.cdf(-tc, dfe, lam)


def efficiencies(X: np.ndarray) -> dict[str, float]:
    n, p = X.shape
    M = X.T @ X
    sign, logdet = np.linalg.slogdet(M)
    d_eff = 100 * math.exp(logdet / p) / n if sign > 0 else 0.0
    return {"D-efficiency %": d_eff, "Average variance of prediction (relative)": float(np.trace(np.linalg.inv(M)) / p)}
