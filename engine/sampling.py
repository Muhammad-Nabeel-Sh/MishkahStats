"""Draw a sample from a dataset: simple random, stratified, systematic or cluster.

Every sampled row gets the design information that Complex Samples needs:
``sample_prob`` (inclusion probability), ``sample_weight`` (its inverse),
``sample_population`` (the size of the frame, stratum or set of clusters, for the
finite population correction), and ``sample_stratum`` / ``sample_cluster``.
Textbook formulas: Cochran (1977), *Sampling Techniques*, ch. 2 (simple random),
5 (stratified), 8 (systematic) and 9 (cluster).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

METHODS = ("simple", "stratified", "systematic", "cluster")
ALLOCATIONS = ("proportional", "equal", "fixed")
OUTPUT_COLUMNS = ("sample_prob", "sample_weight", "sample_population", "sample_stratum", "sample_cluster")


def _levels(series: pd.Series) -> list:
    values = list(pd.unique(series))
    try:
        return sorted(values)
    except TypeError:
        return sorted(values, key=str)


def _largest_remainder(total: int, shares: list[float]) -> list[int]:
    """Whole numbers close to ``shares`` (which sum to ``total``) that add up to ``total``."""
    base = [int(np.floor(s)) for s in shares]
    order = sorted(range(len(shares)), key=lambda i: (-(shares[i] - base[i]), i))
    for i in order[: total - sum(base)]:
        base[i] += 1
    return base


def _target_n(n, fraction, frame_n: int) -> int:
    if n is not None:
        return int(n)
    if fraction is not None:
        if not 0 < fraction <= 1:
            raise ValueError("The sampling fraction must be above 0 and at most 1.")
        return max(1, int(round(fraction * frame_n)))
    raise ValueError("Give the sample size (n) or a sampling fraction.")


def _take(rng, size: int, n: int, replace: bool) -> np.ndarray:
    """Row positions (0..size-1) of a simple random draw, in their original order."""
    if replace:
        return np.sort(rng.integers(0, size, n))
    return np.sort(rng.choice(size, n, replace=False))


def draw_sample(
    df: pd.DataFrame, *, method: str, n: int | None = None, fraction: float | None = None,
    replace: bool = False, strata: str | None = None, allocation: str = "proportional",
    n_per_stratum: int | None = None, interval: int | None = None, cluster: str | None = None,
    n_clusters: int | None = None, seed: int,
) -> tuple[pd.DataFrame, dict]:
    """Return ``(sampled rows with design columns, summary)``; raise ``ValueError`` on bad input."""
    if method not in METHODS:
        raise ValueError(f"Unknown sampling method '{method}'.")
    if allocation not in ALLOCATIONS:
        raise ValueError(f"Unknown allocation '{allocation}'.")
    clash = [c for c in OUTPUT_COLUMNS if c in df.columns]
    if clash:
        raise ValueError(f"The dataset already has {', '.join(clash)}: rename or remove "
                         "it before drawing a sample (it would be overwritten).")
    if replace and method in ("systematic", "cluster"):
        raise ValueError("Drawing with replacement is available for simple and stratified samples only.")

    names = {"simple": "Simple random", "stratified": "Stratified",
             "systematic": "Systematic", "cluster": "Cluster"}
    if strata and method != "stratified":
        raise ValueError(
            f"You chose strata '{strata}' but the method is {names[method]}. "
            "Choose the method Stratified, or clear Strata.")
    if cluster and method != "cluster":
        raise ValueError(
            f"You chose cluster '{cluster}' but the method is {names[method]}. "
            "Choose the method Cluster, or clear Cluster.")

    key = strata if method == "stratified" else cluster if method == "cluster" else None
    if method == "stratified" and not strata:
        raise ValueError("Choose the strata variable for a stratified sample.")
    if method == "cluster" and not cluster:
        raise ValueError("Choose the cluster variable for a cluster sample.")
    if key is not None and key not in df.columns:
        raise ValueError(f"Column not found: {key}")

    rng = np.random.default_rng(int(seed))
    frame = df.reset_index(drop=True)
    excluded = 0
    if key is not None:
        keep = frame[key].notna()
        excluded = int((~keep).sum())
        frame = frame[keep].reset_index(drop=True)
    frame_n = len(frame)
    if frame_n == 0:
        raise ValueError("There are no cases to sample from.")

    positions: list[int] = []      # row positions in ``frame`` (repeats allowed with replacement)
    prob: list[float] = []
    population: list[float] = []
    label: list = []               # stratum or cluster value per sampled row
    per_group: list[tuple] = []

    if method == "simple":
        size = _target_n(n, fraction, frame_n)
        if size < 1:
            raise ValueError("The sample size must be at least 1.")
        if not replace and size > frame_n:
            raise ValueError(f"The sample size ({size}) is larger than the {frame_n} cases "
                             "available; reduce it or draw with replacement.")
        pick = _take(rng, frame_n, size, replace)
        positions = list(pick)
        prob = [size / frame_n] * size
        population = [frame_n] * size
        per_group = [("All cases", frame_n, size)]

    elif method == "stratified":
        levels = _levels(frame[strata])
        sizes = [int((frame[strata] == lv).sum()) for lv in levels]
        if allocation == "proportional":
            total = _target_n(n, fraction, frame_n)
            if not replace and total > frame_n:
                raise ValueError(f"The sample size ({total}) is larger than the {frame_n} cases available.")
            alloc = _largest_remainder(total, [total * s / frame_n for s in sizes])
        else:
            if n_per_stratum is not None:
                alloc = [int(n_per_stratum)] * len(levels)
            elif allocation == "equal" and (n is not None or fraction is not None):
                total = _target_n(n, fraction, frame_n)
                alloc = _largest_remainder(total, [total / len(levels)] * len(levels))
            else:
                raise ValueError("Give the number of cases to take from each stratum.")
        for lv, size, take in zip(levels, sizes, alloc):
            if take < 1:
                raise ValueError(f"Stratum '{lv}' would get no cases ({size} in the frame): "
                                 "raise the sample size or choose another allocation.")
            if not replace and take > size:
                raise ValueError(f"Stratum '{lv}' has only {size} cases but {take} were requested.")
        for lv, size, take in zip(levels, sizes, alloc):
            idx = np.flatnonzero((frame[strata] == lv).to_numpy())
            chosen = idx[_take(rng, size, take, replace)]
            positions.extend(chosen)
            prob.extend([take / size] * take)
            population.extend([size] * take)
            label.extend([lv] * take)
            per_group.append((str(lv), size, take))
        order = np.argsort(positions, kind="stable")
        positions = [positions[i] for i in order]
        prob = [prob[i] for i in order]
        population = [population[i] for i in order]
        label = [label[i] for i in order]

    elif method == "systematic":
        if interval is not None:
            k = int(interval)
        else:
            size = _target_n(n, fraction, frame_n)
            if size < 1:
                raise ValueError("The sample size must be at least 1.")
            if size > frame_n:
                raise ValueError(f"The sample size ({size}) is larger than the {frame_n} cases available.")
            k = max(1, frame_n // size)
        if k < 1:
            raise ValueError("The sampling interval must be at least 1.")
        if k > frame_n:
            raise ValueError(f"The interval ({k}) is larger than the {frame_n} cases available.")
        start = int(rng.integers(1, k + 1))
        positions = list(range(start - 1, frame_n, k))
        prob = [1.0 / k] * len(positions)
        population = [frame_n] * len(positions)
        per_group = [("All cases", frame_n, len(positions))]

    else:  # cluster
        levels = _levels(frame[cluster])
        total = len(levels)
        if n_clusters is None:
            raise ValueError("Give the number of clusters to draw.")
        m = int(n_clusters)
        if m < 1:
            raise ValueError("Draw at least one cluster.")
        if m > total:
            raise ValueError(f"There are only {total} clusters; {m} were requested.")
        chosen = set(rng.choice(total, m, replace=False).tolist())
        for i, lv in enumerate(levels):
            if i not in chosen:
                continue
            idx = np.flatnonzero((frame[cluster] == lv).to_numpy())
            positions.extend(idx)
            prob.extend([m / total] * len(idx))
            population.extend([total] * len(idx))
            label.extend([lv] * len(idx))
            per_group.append((str(lv), len(idx), len(idx)))
        order = np.argsort(positions, kind="stable")
        positions = [positions[i] for i in order]
        prob = [prob[i] for i in order]
        population = [population[i] for i in order]
        label = [label[i] for i in order]

    out = frame.iloc[positions].reset_index(drop=True)
    prob_arr = np.asarray(prob, dtype=float)
    out["sample_prob"] = prob_arr
    out["sample_weight"] = 1.0 / prob_arr
    out["sample_population"] = np.asarray(population)
    if method == "stratified":
        out["sample_stratum"] = label
    if method == "cluster":
        out["sample_cluster"] = label
    summary = {"frame_n": frame_n, "sample_n": len(out), "excluded_missing": excluded,
               "seed": int(seed), "per_group": per_group}
    return out, summary
