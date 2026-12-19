"""Golden + integration tests for the Quality & SPC module (control charts,
capability, Pareto)."""

import numpy as np
import pandas as pd
import pytest

from quality_methods import detect_runs, detect_runs_std
from tests import quality as q


def _tbl(res, title_fragment):
    return next(b for b in res["blocks"]
                if b.get("type") == "table" and title_fragment in b["title"])


def _cells(res, title_fragment):
    t = _tbl(res, title_fragment)
    return {row[0]: row[1:] for row in t["data"]}


def _const_subgroups(value, k=5, n=5):
    rows = []
    for s in range(k):
        for j in range(n):
            rows.append({"grp": s, "x": value[j]})
    return pd.DataFrame(rows)


# ── control limits ───────────────────────────────────────────────────────────
def test_xbar_r_limits_golden():
    df = _const_subgroups([10, 11, 12, 13, 14])
    res = q.quality_xbar_r(df, "ds", measure="x", subgroup="grp")
    cells = _cells(res, "X̄-R chart limits")
    xbar = cells["X̄"]
    r = cells["R"]
    # A2=0.577, D4=2.114, D3=0 for n=5; xbarbar=12, rbar=4.
    assert float(xbar[1]) == pytest.approx(14.308, abs=1e-3)
    assert float(xbar[2]) == pytest.approx(9.692, abs=1e-3)
    assert float(r[1]) == pytest.approx(8.456, abs=1e-3)
    assert float(r[2]) == pytest.approx(0.0, abs=1e-9)


def test_xbar_s_limits_golden():
    df = _const_subgroups([10, 11, 12, 13, 14])
    res = q.quality_xbar_s(df, "ds", measure="x", subgroup="grp")
    cells = _cells(res, "X̄-S chart limits")
    # S of [10..14] = 1.5811; c4=0.94, A3=3/(c4*sqrt(5))=1.4276; B4=2.089.
    assert float(cells["S"][1]) == pytest.approx(2.089 * 1.5811, abs=1e-3)
    assert float(cells["X̄"][1]) == pytest.approx(12 + 1.4276 * 1.5811, abs=1e-2)


def test_imr_limits_golden():
    df = pd.DataFrame({"x": [10, 11, 12, 13, 14, 15]})
    res = q.quality_imr(df, "ds", measure="x")
    cells = _cells(res, "I-MR chart limits")
    # MRbar=1, sigma=1/1.128=0.8865, xbar=12.5.
    assert float(cells["Individuals"][1]) == pytest.approx(12.5 + 3 * 0.8865, abs=1e-3)
    assert float(cells["Moving range"][1]) == pytest.approx(3.267, abs=1e-3)


def test_c_chart_limits_golden():
    df = pd.DataFrame({"c": [1, 2, 3, 4, 5]})
    res = q.quality_c_chart(df, "ds", defects="c")
    cells = _cells(res, "c-chart")
    assert float(cells["c̄ (center)"][0]) == pytest.approx(3.0)
    assert float(cells["UCL"][0]) == pytest.approx(3 + 3 * np.sqrt(3), abs=1e-4)
    assert float(cells["LCL"][0]) == pytest.approx(0.0)


# ── capability ───────────────────────────────────────────────────────────────
def test_capability_golden():
    df = pd.DataFrame({"x": [47, 48, 49, 50, 51, 52, 53]})
    res = q.quality_capability(df, "ds", measure="x", lsl=44, usl=56)
    cells = _cells(res, "Process capability")
    # within sigma = MRbar/d2 = 1/1.128 = 0.8865; overall sd = 2.1602.
    assert float(cells["Cp"][0]) == pytest.approx(12 / (6 * 0.8865), abs=1e-2)
    assert float(cells["Cpk"][0]) == pytest.approx(6 / (3 * 0.8865), abs=1e-2)
    assert float(cells["Pp"][0]) == pytest.approx(12 / (6 * 2.16025), abs=1e-2)
    assert float(cells["Ppk"][0]) == pytest.approx(6 / (3 * 2.16025), abs=1e-2)


def test_capability_methods_run():
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"x": rng.gamma(2, 3, 200)})
    for method in ("normal", "box-cox", "percentile"):
        res = q.quality_capability(df, "ds", measure="x", lsl=2, usl=20,
                                   method=method)
        assert res["steps"]
        assert any(b["type"] == "table" for b in res["blocks"])


# ── run rules ────────────────────────────────────────────────────────────────
def test_rule1_and_rule4_detected():
    z = np.zeros(12)
    z[5] = 4.0  # beyond 3σ
    viol = detect_runs_std(z)
    assert any(v["rule"] == 1 for v in viol)

    z2 = np.full(8, 0.5)  # 8 on one side
    viol2 = detect_runs_std(z2)
    assert any(v["rule"] == 4 for v in viol2)

    assert detect_runs_std(z, rules=[]) == []


# ── registry / catalog ───────────────────────────────────────────────────────
def test_quality_tests_registered_and_catalogued():
    from analyzer import TEST_REGISTRY
    from finder import categorize_registry

    ids = {t for t in TEST_REGISTRY if t.startswith("quality_")}
    assert {"quality_xbar_r", "quality_xbar_s", "quality_imr", "quality_ewma",
            "quality_cusum", "quality_p_chart", "quality_np_chart",
            "quality_c_chart", "quality_u_chart", "quality_capability",
            "quality_pareto"} <= ids

    groups = [g for g in categorize_registry(TEST_REGISTRY)
              if g["main"] == "Quality & SPC"]
    subs = {g["sub"]: set(g["tests"]) for g in groups}
    assert "quality_xbar_r" in subs["Control Charts"]
    assert "quality_capability" in subs["Process Capability"]


def test_quality_details_complete():
    from registry_details import REGISTRY_DETAILS

    required = ["name", "test_id", "explanation", "formula", "decision_rules",
                "core_assumptions", "interpretation", "example"]
    for tid in ("quality_xbar_r", "quality_imr", "quality_capability",
                "quality_c_chart", "quality_pareto", "quality_gage_rr"):
        entry = REGISTRY_DETAILS[tid]
        for f in required:
            assert entry.get(f), f"{tid} missing {f}"
        assert entry["test_id"] == tid


def test_gage_rr_components_and_guardrails():
    # Strong part-to-part signal, small measurement error.
    rng = np.random.default_rng(11)
    rows = []
    for part in range(10):
        pv = rng.normal(0, 3.0)
        for op in range(3):
            av = rng.normal(0, 0.2)
            for _ in range(3):
                rows.append({"part": f"P{part}", "op": f"O{op}",
                             "m": 50 + pv + av + rng.normal(0, 0.2)})
    df = pd.DataFrame(rows)
    res = q.quality_gage_rr(df, "ds", part="part", operator="op", measurement="m")
    cells = {row[0]: row for row in _tbl(res, "Gage R&R")["data"]}
    assert cells["Part-to-part"][2] > cells["Total GRR"][2]
    assert int(_tbl(res, "Gage R&R")["footnote"].split("ndc = ")[1].rstrip(".")) >= 5

    unbalanced = df[~((df["part"] == "P0") & (df["op"] == "O0") & (df.index % 7 == 0))]
    with pytest.raises(ValueError):
        q.quality_gage_rr(unbalanced, "ds", part="part", operator="op",
                          measurement="m")


def test_factorial_recovers_effects():
    import itertools
    rng = np.random.default_rng(5)
    rows = []
    for a, b, c in itertools.product([-1, 1], repeat=3):
        rows.append({"A": a, "B": b, "C": c,
                     "y": 10 + 2 * a + 1.5 * b + 0.3 * c + rng.normal(0, 0.1)})
    df = pd.DataFrame(rows)
    res = q.quality_factorial(df, "ds", response="y", factors=["A", "B", "C"],
                              order="two_way")
    effects = {row[0]: float(row[2]) for row in _tbl(res, "Coded effects")["data"]}
    assert effects["A"] == pytest.approx(4.0, abs=0.3)
    assert effects["B"] == pytest.approx(3.0, abs=0.3)
    assert effects["C"] == pytest.approx(0.6, abs=0.3)


def test_rsm_stationary_point():
    import itertools
    rows = []
    for a, b in itertools.product([-1, 1], repeat=2):
        rows.append({"A": a, "B": b, "y": 50 + 2 * a + 3 * b - 2 * a * a
                     - 2 * b * b + 1.5 * a * b})
    for i in range(2):
        for s in (-1, 1):
            row = [0.0, 0.0]
            row[i] = s * 1.414
            a, b = row
            rows.append({"A": a, "B": b,
                         "y": 50 + 2 * a + 3 * b - 2 * a * a - 2 * b * b + 1.5 * a * b})
    rows += [{"A": 0, "B": 0, "y": 50}] * 3
    df = pd.DataFrame(rows)
    res = q.quality_rsm(df, "ds", response="y", factors=["A", "B"])
    text = " ".join(b.get("content", "") for b in res["blocks"]
                    if b.get("type") == "info")
    assert "Stationary point" in text
    # Gradient zero of the fitted quadratic: [[-4, 1.5], [1.5, -4]] x = [-2, -3].
    assert "A = 0.909" in text and "B = 1.091" in text



def test_hotelling_t2_and_mewma():
    rng = np.random.default_rng(7)
    mv = pd.DataFrame(
        rng.multivariate_normal([0, 0, 0],
                                [[1, .4, .2], [.4, 1, .3], [.2, .3, 1]], 120),
        columns=["x1", "x2", "x3"])
    t2 = q.quality_hotelling_t2_chart(mv, "ds", variables=["x1", "x2", "x3"])
    assert any(b["type"] == "figure" for b in t2["blocks"])
    assert float(_cells(t2, "Hotelling")["UCL, baseline points (Phase I, beta)"][0]) > 0

    me = q.quality_mewma(mv, "ds", variables=["x1", "x2", "x3"], lam=0.1, n_sim=300)
    assert any(b["type"] == "figure" for b in me["blocks"])
    assert float(_cells(me, "MEWMA")["UCL (simulated)"][0]) > 0


def test_xbar_r_varying_n():
    rng = np.random.default_rng(3)
    rows = []
    for s in range(12):
        n = int(rng.integers(3, 7))
        for _ in range(n):
            rows.append({"g": s, "x": 50 + rng.normal(0, 2)})
    res = q.quality_xbar_r(pd.DataFrame(rows), "ds", measure="x", subgroup="g")
    assert "Varying subgroup sizes" in _tbl(res, "X̄-R chart limits")["footnote"]


def test_attribute_agreement_and_gage_linearity():
    rng = np.random.default_rng(4)
    aa = pd.DataFrame({
        "item": range(20),
        "app1": rng.choice(["Pass", "Fail"], 20, p=[.7, .3]),
        "app2": rng.choice(["Pass", "Fail"], 20, p=[.7, .3]),
        "std": rng.choice(["Pass", "Fail"], 20, p=[.7, .3]),
    })
    res = q.quality_attribute_agreement(aa, "ds", item="item",
                                        appraisers=["app1", "app2"], standard="std")
    titles = [b["title"] for b in res["blocks"] if b["type"] == "table"]
    assert "Appraiser agreement" in titles and "Agreement with standard" in titles

    gl = pd.DataFrame({"ref": np.linspace(10, 100, 20)})
    gl["meas"] = gl["ref"] + rng.normal(0, 0.5, 20)
    res2 = q.quality_gage_linearity(gl, "ds", reference="ref", measurement="meas")
    assert any(b["type"] == "figure" for b in res2["blocks"])


def test_rsm_three_factor_surface():
    import itertools
    rows = []
    for a, b, c in itertools.product([-1, 1], repeat=3):
        rows.append({"A": a, "B": b, "C": c, "y": 10 + a + b + c + 0.5 * a * b})
    for i in range(3):
        for s in (-1, 1):
            row = [0.0, 0.0, 0.0]
            row[i] = s * 1.414
            rows.append({"A": row[0], "B": row[1], "C": row[2],
                         "y": 10 + sum(row)})
    rows += [{"A": 0, "B": 0, "C": 0, "y": 10}] * 3
    res = q.quality_rsm(pd.DataFrame(rows), "ds", response="y",
                        factors=["A", "B", "C"])
    titles = [b["title"] for b in res["blocks"] if b["type"] == "figure"]
    assert "Contour" in titles and "3D surface" in titles


def test_mewma_is_centred_on_the_mean():
    """MEWMA must subtract the in-control mean before smoothing. Reference
    values from a hand computation in R (Lowry et al. 1992 recursion with
    Sigma_z = lam/(2-lam)(1-(1-lam)^(2i)) S on the centred data): first MEV
    5.824574, largest 7.871047 at observation 17."""
    import os
    path = os.path.join(os.path.dirname(__file__), "..", "data", "datasets",
                        "spc_multivariate.csv")
    df = pd.read_csv(path)
    res = q.quality_mewma(df, "ds", variables=["length", "width", "thickness"],
                          lam=0.1)
    cells = _cells(res, "MEWMA")
    assert float(cells["First MEV"][0]) == pytest.approx(5.824574, abs=1e-5)
    assert float(cells["Largest MEV"][0]) == pytest.approx(7.871047, abs=1e-5)
    assert cells["Out of control"][0] == "0"
    ucl = float(cells["UCL (simulated)"][0])
    assert 9 < ucl < 14

    # A sustained shift in the second half is detected.
    shifted = df.copy()
    shifted.loc[40:, "length"] += 2 * df["length"].std()
    res2 = q.quality_mewma(shifted, "ds",
                           variables=["length", "width", "thickness"], lam=0.1)
    assert int(_cells(res2, "MEWMA")["Out of control"][0]) > 0


def test_ewma_signals_only_beyond_its_limits():
    """Run rules do not apply to the autocorrelated EWMA series (Montgomery,
    Introduction to SQC, 9.2): the chart signals when z_i is outside
    mu0 +/- L sigma sqrt(lam/(2-lam)(1-(1-lam)^(2i))), at the user's L."""
    import os
    path = os.path.join(os.path.dirname(__file__), "..", "data", "datasets", "spc_individuals.csv")
    df = pd.read_csv(path)
    col = [c for c in df.columns if c not in ("observation", "sample", "id")][0]
    res = q.quality_ewma(df, "ds", measure=col, lam=0.2, L=3.0)
    assert not any(b["type"] == "warning" for b in res["blocks"])

    # Hand recursion on data with a late shift, at L = 2.5.
    rng = np.random.default_rng(11)
    x = np.r_[rng.normal(10, 1, 40), rng.normal(11.2, 1, 20)]
    d = pd.DataFrame({"x": x})
    lam, L = 0.2, 2.5
    mu = x.mean()
    sd = np.mean(np.abs(np.diff(x))) / 1.128
    z, prev, out = [], mu, []
    for i, xi in enumerate(x, start=1):
        prev = lam * xi + (1 - lam) * prev
        h = L * sd * np.sqrt(lam / (2 - lam) * (1 - (1 - lam) ** (2 * i)))
        if abs(prev - mu) > h:
            out.append(i)
    res = q.quality_ewma(d, "ds", measure="x", lam=lam, L=L)
    msg = next(b["content"] for b in res["blocks"] if b["type"] in ("warning", "success"))
    if out:
        assert f"{len(out)} point(s) beyond the EWMA limits" in msg
        assert ", ".join(map(str, out)) in msg
    else:
        assert "No points beyond" in msg
