import numpy as np
from scipy import stats
from scipy.special import comb, gammaln
import io


def compute_example(test_id: str, params: dict) -> dict:
    dispatch = {
        "one_sample_ttest": _one_sample_ttest,
        "one_sample_ztest": _one_sample_ztest,
        "proportion_test": _proportion_test,
        "binomial_exact": _binomial_exact,
        "wilcoxon_signed_rank": _wilcoxon_signed_rank,
        "chisquare_gof": _chisquare_gof,
        "multinomial_test": _multinomial_test,
        "students_ttest": _students_ttest,
        "welch_ttest": _welch_ttest,
        "yuen_ttest": _yuen_ttest,
        "paired_ttest": _paired_ttest,
        "paired_sign_test": _paired_sign_test,
        "wilcoxon_paired": _wilcoxon_paired,
    }
    if test_id not in dispatch:
        raise ValueError(f"Unknown test_id: {test_id}")
    return dispatch[test_id](params)


def _make_summary(metrics, values):
    return {"metrics": metrics, "values": values}


def _make_csv(metrics, values, filename):
    lines = ["Metric,Value"]
    for m, v in zip(metrics, values):
        lines.append(f"{m},{v}")
    content = "\n".join(lines)
    return {"content": content, "filename": filename}


def _make_table_csv(columns, data):
    lines = [",".join(columns)]
    for row in data:
        lines.append(",".join(str(c) for c in row))
    return "\n".join(lines)


def _cohens_d_interp(d):
    d_abs = abs(d)
    if d_abs < 0.2:
        return "negligible"
    elif d_abs < 0.5:
        return "small"
    elif d_abs < 0.8:
        return "medium"
    else:
        return "large"


# =========================================================================
# 1. ONE-SAMPLE T-TEST
# =========================================================================
def _one_sample_ttest(params: dict) -> dict:
    if "raw_data" in params:
        vals = np.array(params["raw_data"], dtype=float)
        n = len(vals)
        sample_mean = float(np.mean(vals))
        s = float(np.std(vals, ddof=1))
        mu0 = float(params["mu0"])
    else:
        sample_mean = float(params["xbar"])
        mu0 = float(params["mu0"])
        s = float(params["s"])
        n = int(params["n"])

    df = n - 1
    se = s / np.sqrt(n)
    t_stat = (sample_mean - mu0) / se
    p_value = 2 * (1 - stats.t.cdf(abs(t_stat), df))
    cohens_d = (sample_mean - mu0) / s
    alpha = 0.05
    interpretation = _cohens_d_interp(cohens_d)

    steps = []
    steps.append({
        "header": "Step 1: State the hypotheses",
        "formula": rf"H_0: \mu = {mu0} \quad \text{{vs}} \quad H_1: \mu \neq {mu0}",
    })
    steps.append({
        "header": "Step 2: Compute the standard error of the mean",
        "formula": rf"SE = \frac{{s}}{{\sqrt{{n}}}} = \frac{{{s:.3f}}}{{\sqrt{{{n}}}}} = {se:.4f}",
    })
    steps.append({
        "header": "Step 3: Calculate the test statistic",
        "formula": rf"t = \frac{{\bar{{x}} - \mu_0}}{{SE}} = \frac{{{sample_mean:.3f} - ({mu0:.3f})}}{{{se:.4f}}} = {t_stat:.4f}",
    })
    steps.append({
        "header": "Step 4: Determine the degrees of freedom",
        "formula": rf"df = n - 1 = {n} - 1 = {df}",
    })
    steps.append({
        "header": "Step 5: Find the p-value",
        "formula": rf"p = 2 \times P(T_{{{df}}} > |{t_stat:.4f}|) = {p_value:.6f}",
    })
    if p_value < alpha:
        decision_formula = rf"\text{{Since p = }}{p_value:.6f} < \alpha = {alpha} \rightarrow \text{{reject H₀. There is sufficient evidence that the population mean differs from}} {mu0}."
    else:
        decision_formula = rf"\text{{Since p = }}{p_value:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject H₀. There is insufficient evidence that the population mean differs from}} {mu0}."
    steps.append({
        "header": "Step 6: Decision",
        "formula": decision_formula,
    })
    steps.append({
        "header": "Step 7: Effect size (Cohen's d)",
        "formula": rf"d = \frac{{\bar{{x}} - \mu_0}}{{s}} = \frac{{{sample_mean:.3f} - {mu0:.3f}}}{{{s:.3f}}} = {cohens_d:.4f}",
    })
    steps.append({
        "header": "",
        "formula": rf"\text{{Cohen's }} d = {cohens_d:.4f} \text{{— this is a }} {interpretation} \text{{ effect size. }}",
    })

    metrics = ["Sample mean", "Reference mean", "Sample SD", "n", "SE", "t", "df", "p-value", "Cohen's d"]
    values = [f"{sample_mean:.3f}", f"{mu0:.3f}", f"{s:.3f}", f"{n}", f"{se:.4f}", f"{t_stat:.4f}", f"{df}", f"{p_value:.6f}", f"{cohens_d:.4f}"]

    return {
        "steps": steps,
        "summary": _make_summary(metrics, values),
        "tables": [],
        "csv_data": _make_csv(metrics, values, "ttest_results.csv"),
    }


# =========================================================================
# 2. ONE-SAMPLE Z-TEST
# =========================================================================
def _one_sample_ztest(params: dict) -> dict:
    sample_mean = float(params["xbar"])
    mu0 = float(params["mu0"])
    sigma = float(params["sigma"])
    n = int(params["n"])

    se = sigma / np.sqrt(n)
    z_stat = (sample_mean - mu0) / se
    p_value = 2 * (1 - stats.norm.cdf(abs(z_stat)))
    alpha = 0.05
    z_crit = stats.norm.ppf(0.975)

    steps = []
    steps.append({
        "header": "Step 1: State the hypotheses",
        "formula": rf"H_0: \mu = {mu0} \quad \text{{vs}} \quad H_1: \mu \neq {mu0}",
    })
    steps.append({
        "header": "Step 2: Compute the standard error",
        "formula": rf"SE = \frac{{\sigma}}{{\sqrt{{n}}}} = \frac{{{sigma:.3f}}}{{\sqrt{{{n}}}}} = {se:.4f}",
    })
    steps.append({
        "header": "Step 3: Calculate the z-statistic",
        "formula": rf"z = \frac{{\bar{{x}} - \mu_0}}{{SE}} = \frac{{{sample_mean:.3f} - {mu0:.3f}}}{{{se:.4f}}} = {z_stat:.4f}",
    })
    steps.append({
        "header": "Step 4: Find the p-value",
        "formula": rf"p = 2 \times P(Z > |{z_stat:.4f}|) = {p_value:.6f}",
    })
    steps.append({
        "header": "Step 5: Decision",
        "formula": rf"\text{{Critical value (two-tailed, }}\alpha = {alpha}):  z_{{critical}} = \pm{z_crit:.4f}",
    })
    if abs(z_stat) > z_crit:
        steps.append({
            "header": "",
            "formula": rf"|z| = {abs(z_stat):.4f} > {z_crit:.4f} \rightarrow \text{{reject H₀.}}",
        })
    else:
        steps.append({
            "header": "",
            "formula": rf"|z| = {abs(z_stat):.4f} \leq {z_crit:.4f} \rightarrow \text{{fail to reject H₀.}}",
        })
    if p_value < alpha:
        steps.append({
            "header": "",
            "formula": rf"\text{{p = }}{p_value:.6f} < \alpha = {alpha} \rightarrow \text{{reject H₀.}} \newline \text{{There is sufficient evidence that the population mean differs from }} {mu0}.",
        })
    else:
        steps.append({
            "header": "",
            "formula": rf"\text{{p = }}{p_value:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject H₀.}} \newline \text{{There is insufficient evidence that the population mean differs from }} {mu0}.",
        })

    metrics = ["Sample mean", "Population mean", "Population SD", "n", "SE", "z", "p-value"]
    values = [f"{sample_mean:.3f}", f"{mu0:.3f}", f"{sigma:.3f}", f"{n}", f"{se:.4f}", f"{z_stat:.4f}", f"{p_value:.6f}"]

    return {
        "steps": steps,
        "summary": _make_summary(metrics, values),
        "tables": [],
        "csv_data": _make_csv(metrics, values, "ztest_results.csv"),
    }


# =========================================================================
# 3. ONE-SAMPLE PROPORTION TEST (NORMAL APPROXIMATION)
# =========================================================================
def _proportion_test(params: dict) -> dict:
    n = int(params["n"])
    k = int(params["k"])
    p0 = float(params["p0"])

    p_hat = k / n
    se = np.sqrt(p0 * (1 - p0) / n)
    z_stat = (p_hat - p0) / se
    p_value = 2 * (1 - stats.norm.cdf(abs(z_stat)))
    alpha = 0.05

    steps = []
    steps.append({
        "header": "Step 1: State the hypotheses",
        "formula": rf"H_0: p = {p0} \quad \text{{vs}} \quad H_1: p \neq {p0}",
    })
    steps.append({
        "header": "Step 2: Compute the sample proportion",
        "formula": rf"\hat{{p}} = \frac{{k}}{{n}} = \frac{{{k}}}{{{n}}} = {p_hat:.4f}",
    })

    np0 = n * p0
    nq0 = n * (1 - p0)
    steps.append({
        "header": "Step 3: Check the normality assumption",
        "formula": rf"n \times p_0 = {n} \times {p0:.3f} = {np0:.2f}",
    })
    steps.append({
        "header": "",
        "formula": rf"n \times (1 - p_0) = {n} \times {1-p0:.3f} = {nq0:.2f}",
    })
    if np0 >= 5 and nq0 >= 5:
        steps.append({
            "header": "",
            "formula": r"\text{Both} \geq 5 \rightarrow \text{normal approximation is valid.}",
        })
    else:
        steps.append({
            "header": "",
            "formula": r"\text{One or both} < 5 \rightarrow \text{normal approximation may be inaccurate; consider the Exact Binomial Test.}",
        })

    steps.append({
        "header": "Step 4: Compute the standard error under H_0",
        "formula": rf"SE = \sqrt{{\frac{{p_0(1-p_0)}}{{n}}}} = \sqrt{{\frac{{{p0:.3f} \times {1-p0:.3f}}}{{{n}}}}} = {se:.4f}",
    })
    steps.append({
        "header": "Step 5: Calculate the z-statistic",
        "formula": rf"z = \frac{{\hat{{p}} - p_0}}{{SE}} = \frac{{{p_hat:.4f} - {p0:.4f}}}{{{se:.4f}}} = {z_stat:.4f}",
    })
    steps.append({
        "header": "Step 6: Find the p-value",
        "formula": rf"p = 2 \times P(Z > |{z_stat:.4f}|) = {p_value:.6f}",
    })
    if p_value < alpha:
        steps.append({
            "header": "Step 7: Decision",
            "formula": rf"\text{{p}} = {p_value:.6f} < \alpha = {alpha} \rightarrow \text{{reject H₀. The proportion differs significantly from}} {p0}.",
        })
    else:
        steps.append({
            "header": "Step 7: Decision",
            "formula": rf"\text{{p}} = {p_value:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject H₀. The proportion does not differ significantly from}} {p0}.",
        })

    metrics = ["n", "Successes", "Sample proportion", "Hypothesized p_0", "SE", "z", "p-value"]
    values = [f"{n}", f"{k}", f"{p_hat:.4f}", f"{p0:.3f}", f"{se:.4f}", f"{z_stat:.4f}", f"{p_value:.6f}"]

    return {
        "steps": steps,
        "summary": _make_summary(metrics, values),
        "tables": [],
        "csv_data": _make_csv(metrics, values, "proportion_test_results.csv"),
    }


# =========================================================================
# 4. BINOMIAL TEST (EXACT)
# =========================================================================
def _binomial_exact(params: dict) -> dict:
    n = int(params["n"])
    k = int(params["k"])
    p0 = float(params["p0"])

    p_hat = k / n

    k_vals = np.arange(0, n + 1)
    probs = comb(n, k_vals) * (p0 ** k_vals) * ((1 - p0) ** (n - k_vals))
    observed_prob = comb(n, k) * (p0 ** k) * ((1 - p0) ** (n - k))
    p_value = float(np.sum(probs[probs <= observed_prob + 1e-12]))
    alpha = 0.05

    steps = []
    steps.append({
        "header": "Step 1: State the hypotheses",
        "formula": rf"H_0: p = {p0} \quad \text{{vs}} \quad H_1: p \neq {p0}",
    })
    steps.append({
        "header": "Step 2: Observed data",
        "subresult": f"k = {k} successes out of n = {n} trials",
        "formula": rf"\hat{{p}} = \frac{{{k}}}{{{n}}} = {p_hat:.4f}",
    })
    steps.append({
        "header": "Step 3: Probability of the observed outcome under H_0",
        "formula": rf"P(X = {k}) = \binom{{{n}}}{{{k}}} \times {p0}^{{{k}}} \times ({1-p0:.4f})^{{{n - k}}}",
    })
    steps.append({
        "header": "",
        "formula": rf"= {comb(n, k):.0f} \times {p0 ** k:.6f} \times {(1-p0) ** (n - k):.6f}",
    })
    steps.append({
        "header": "",
        "formula": rf"P(X = {k}) = {observed_prob:.6f}",
    })
    steps.append({
        "header": "Step 4: Compute the exact two-sided p-value",
        "subresult": "Sum the probabilities of all outcomes with probability \u2264 P(observed):",
    })
    steps.append({
        "header": "",
        "formula": rf"\text{{Exact two-sided p-value}} = {p_value:.6f}",
    })
    if p_value < alpha:
        steps.append({
            "header": "Step 5: Decision",
            "formula": rf"p = {p_value:.6f} < \alpha = {alpha} \rightarrow \text{{reject H₀.}} \newline \text{{The true probability differs significantly from }} {p0}.",
        })
    else:
        steps.append({
            "header": "Step 5: Decision",
            "formula": rf"p = {p_value:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject H₀.}} \newline \text{{The true probability does not differ significantly from }} {p0}.",
        })

    enum_table_data = []
    for ki, prob in zip(k_vals, probs):
        included = "\u2713" if prob <= observed_prob + 1e-12 else ""
        enum_table_data.append([str(ki), f"{prob:.6f}", included])
    tables = [{
        "columns": ["k", "P(X = k)", "Included?"],
        "data": enum_table_data,
    }]

    metrics = ["n", "Successes (k)", "Sample proportion", "Hypothesized p_0", "P(X = k) under H_0", "Exact p-value"]
    values = [f"{n}", f"{k}", f"{p_hat:.4f}", f"{p0:.3f}", f"{observed_prob:.6f}", f"{p_value:.6f}"]

    enum_csv = _make_table_csv(["k", "P(X = k)", "Included?"], enum_table_data)
    return {
        "steps": steps,
        "summary": _make_summary(metrics, values),
        "tables": tables,
        "csv_data": _make_csv(metrics, values, "binomial_exact_results.csv"),
    }


# =========================================================================
# 5. ONE-SAMPLE WILCOXON SIGNED-RANK TEST
# =========================================================================
def _wilcoxon_signed_rank(params: dict) -> dict:
    raw_data = np.array(params["raw_data"], dtype=float)
    theta0 = float(params["theta0"])

    n_total = len(raw_data)
    diffs = raw_data - theta0
    non_zero = diffs[diffs != 0]
    n = len(non_zero)
    abs_diffs = np.abs(non_zero)
    ranks = stats.rankdata(abs_diffs, method="average")
    signed_ranks = ranks * np.sign(non_zero)
    W_plus = float(np.sum(signed_ranks[signed_ranks > 0]))
    W_minus = float(abs(np.sum(signed_ranks[signed_ranks < 0])))
    W_stat = min(W_plus, W_minus)

    mu_W = n * (n + 1) / 4
    sigma_W = np.sqrt(n * (n + 1) * (2 * n + 1) / 24)

    unique_abs = np.unique(abs_diffs)
    tie_correction = 0
    for u in unique_abs:
        t = int(np.sum(abs_diffs == u))
        if t > 1:
            tie_correction += t * (t ** 2 - 1)
    if tie_correction > 0:
        sigma_W = np.sqrt((n * (n + 1) * (2 * n + 1) - tie_correction / 2) / 24)

    z_stat = (W_stat - mu_W) / sigma_W
    p_value = 2 * stats.norm.cdf(z_stat)
    alpha = 0.05

    steps = []
    steps.append({
        "header": "Step 1: State the hypotheses",
        "formula": rf"H_0: \theta = {theta0} \quad \text{{vs}} \quad H_1: \theta \neq {theta0}",
    })

    steps.append({
        "header": "Step 2: Compute deviations and absolute deviations",
    })

    steps.append({
        "header": "Step 3: Rank the absolute deviations (ignoring zeros)",
    })

    steps.append({
        "header": "Step 4: Sum the signed ranks",
        "formula": rf"W^+ = \text{{sum of positive ranks}} = {W_plus:.1f}",
    })
    steps.append({
        "header": "",
        "formula": rf"W^- = \text{{sum of negative ranks}} = {W_minus:.1f}",
    })
    steps.append({
        "header": "",
        "formula": rf"W = \min(W^+, W^-) = \min({W_plus:.1f}, {W_minus:.1f}) = {W_stat:.1f}",
    })

    steps.append({
        "header": "Step 5: Normal approximation (large sample)",
        "formula": rf"n = {n} \text{{ non-zero differences}}",
    })
    steps.append({
        "header": "",
        "formula": rf"\mu_W = \frac{{n(n+1)}}{{4}} = \frac{{{n} \times {n+1}}}{{4}} = {mu_W:.2f}",
    })
    steps.append({
        "header": "",
        "formula": rf"\sigma_W = \sqrt{{\frac{{n(n+1)(2n+1)}}{{24}}}} = \sqrt{{\frac{{{n} \times {n+1} \times {2*n+1}}}{{24}}}} = {sigma_W:.4f}",
    })
    steps.append({
        "header": "",
        "formula": rf"z = \frac{{W - \mu_W}}{{\sigma_W}} = \frac{{{W_stat:.1f} - {mu_W:.2f}}}{{{sigma_W:.4f}}} = {z_stat:.4f}",
    })
    steps.append({
        "header": "",
        "formula": rf"p = 2 \times P(Z < {z_stat:.4f}) = {p_value:.6f}",
    })

    if p_value < alpha:
        steps.append({
            "header": "Step 6: Decision",
            "formula": rf"p = {p_value:.6f} < \alpha = {alpha} \rightarrow \text{{reject H₀. }} \newline \text{{The median differs significantly from}} {theta0}.",
        })
    else:
        steps.append({
            "header": "Step 6: Decision",
            "formula": rf"p = {p_value:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject H₀ }}. \newline \text{{The median does not differ significantly from}} {theta0}.",
        })

    dev_table_data = []
    for i, v in enumerate(raw_data, start=1):
        d = v - theta0
        dev_table_data.append([str(i), f"{v:.1f}", f"{d:+.2f}", f"{abs(d):.2f}"])

    rank_table_data = []
    for i in range(len(non_zero)):
        ad = abs_diffs[i]
        r = ranks[i]
        sr = signed_ranks[i]
        sign = "+ve" if sr > 0 else "-ve"
        rank_table_data.append([f"{ad:.2f}", f"{r:.1f}", sign, f"{sr:+.1f}"])

    tables = [
        {
            "columns": ["Observation", "Value", "d_i = X_i - \u03b8_0", "|d_i|"],
            "data": dev_table_data,
        },
        {
            "columns": ["|d_i|", "Rank", "Sign", "Signed Rank"],
            "data": rank_table_data,
        },
    ]

    metrics = ["n (non-zero)", "W+", "W-", "W", "\u03bc_W", "\u03c3_W", "z", "p-value"]
    values = [f"{n}", f"{W_plus:.1f}", f"{W_minus:.1f}", f"{W_stat:.1f}", f"{mu_W:.2f}", f"{sigma_W:.4f}", f"{z_stat:.4f}", f"{p_value:.6f}"]

    return {
        "steps": steps,
        "summary": _make_summary(metrics, values),
        "tables": tables,
        "csv_data": _make_csv(metrics, values, "wilcoxon_results.csv"),
    }


# =========================================================================
# 6. CHI-SQUARE GOODNESS-OF-FIT TEST
# =========================================================================
def _chisquare_gof(params: dict) -> dict:
    labels = params["labels"]
    observed = np.array(params["observed"], dtype=float)
    expected_props = np.array(params["expected_props"], dtype=float)

    if abs(sum(expected_props) - 1.0) > 0.001:
        expected_props = expected_props / sum(expected_props)

    n_cats = len(labels)
    total_n = np.sum(observed)
    expected = expected_props * total_n

    chi_sq = np.sum((observed - expected) ** 2 / expected)
    df = n_cats - 1
    p_value = 1 - stats.chi2.cdf(chi_sq, df)
    alpha = 0.05
    critical = stats.chi2.ppf(0.95, df)

    steps = []
    steps.append({
        "header": "Step 1: State the hypotheses",
        "formula": rf"H_0: \text{{The observed frequencies follow the specified distribution}}",
    })
    steps.append({
        "header": "",
        "formula": rf"H_1: \text{{At least one proportion differs from the specified distribution}}",
    })
    steps.append({
        "header": "Step 2: Compute expected frequencies",
        "subresult": f"Total N = {int(total_n)}",
    })
    steps.append({
        "header": "Step 3: Compute the chi-square contributions",
    })
    steps.append({
        "header": "Step 4: Calculate the test statistic",
        "formula": rf"\chi^2 = \sum \frac{{(O - E)^2}}{{E}} = {chi_sq:.4f}",
    })
    steps.append({
        "header": "Step 5: Degrees of freedom",
        "formula": rf"df = k - 1 = {n_cats} - 1 = {df}",
    })
    steps.append({
        "header": "Step 6: Find the p-value",
        "formula": rf"p = P(\chi^2_{{{df}}} > {chi_sq:.4f}) = {p_value:.6f}",
    })
    steps.append({
        "header": "Step 7: Decision",
        "formula": rf"\text{{Critical value}} (\alpha = {alpha}, df = {df}): \chi^2_{{critical}} = {critical:.4f}",
    })
    if chi_sq > critical:
        steps.append({
            "header": "",
            "formula": rf"\chi^2 = {chi_sq:.4f} > {critical:.4f} \rightarrow \text{{reject}} H_0.",
        })
    else:
        steps.append({
            "header": "",
            "formula": rf"\chi^2 = {chi_sq:.4f} \leq {critical:.4f} \rightarrow \text{{fail to reject}} H_0.",
        })
    if p_value < alpha:
        steps.append({
            "header": "",
            "formula": rf"p = {p_value:.6f} < \alpha = {alpha} \rightarrow \text{{reject H₀.}} \newline \text{{The observed frequencies do not follow the specified distribution.}}",
        })
    else:
        steps.append({
            "header": "",
            "formula": rf"p = {p_value:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject H₀.}} \newline \text{{The observed frequencies follow the specified distribution.}}",
        })

    expected_table = []
    for i in range(n_cats):
        expected_table.append([labels[i], str(int(observed[i])), f"{expected_props[i]:.4f}", f"{expected[i]:.2f}"])

    contributions = (observed - expected) ** 2 / expected
    contrib_table = []
    for i in range(n_cats):
        diff = observed[i] - expected[i]
        contrib_table.append([labels[i], str(int(observed[i])), f"{expected[i]:.2f}", f"{diff:+.2f}", f"{diff**2:.2f}", f"{contributions[i]:.4f}"])

    tables = [
        {
            "columns": ["Category", "Observed (O)", "Expected Proportion", "Expected (E)"],
            "data": expected_table,
        },
        {
            "columns": ["Category", "O", "E", "O-E", "(O-E)^2", "(O-E)^2/E"],
            "data": contrib_table,
        },
    ]

    metrics = ["\u03c7^2", "df", "p-value", "Critical value"]
    values = [f"{chi_sq:.4f}", f"{df}", f"{p_value:.6f}", f"{critical:.4f}"]

    return {
        "steps": steps,
        "summary": _make_summary(metrics, values),
        "tables": tables,
        "csv_data": _make_csv(metrics, values, "gof_results.csv"),
    }


# =========================================================================
# 7. MULTINOMIAL TEST (EXACT)
# =========================================================================
def _multinomial_test(params: dict) -> dict:
    labels = params["labels"]
    observed = np.array(params["observed"], dtype=int)
    expected_probs = np.array(params["expected_probs"], dtype=float)

    if abs(sum(expected_probs) - 1.0) > 0.001:
        expected_probs = expected_probs / sum(expected_probs)

    n_cats = len(labels)
    total_n = int(np.sum(observed))
    expected_counts = expected_probs * total_n

    def multinomial_prob(counts, probs):
        n_total = int(np.sum(counts))
        log_prob = (
            gammaln(n_total + 1)
            - np.sum(gammaln(counts + 1))
            + np.sum(counts * np.log(probs))
        )
        return np.exp(log_prob)

    obs_prob = multinomial_prob(observed, expected_probs)

    def _enumerate_counts(n, k):
        if k == 1:
            yield [n]
        else:
            for i in range(n + 1):
                for rest in _enumerate_counts(n - i, k - 1):
                    yield [i] + rest

    all_counts = list(_enumerate_counts(total_n, n_cats))
    all_probs = np.array([multinomial_prob(np.array(c), expected_probs) for c in all_counts])
    p_value = float(np.sum(all_probs[all_probs <= obs_prob + 1e-15]))

    chi_sq = np.sum((observed - expected_counts) ** 2 / expected_counts)
    df = n_cats - 1
    chi_p = 1 - stats.chi2.cdf(chi_sq, df)
    alpha = 0.05

    steps = []
    steps.append({
        "header": "Step 1: State the hypotheses",
        "formula": rf"H_0: \text{{The counts follow probabilities }} ({', '.join(f'{p:.3f}' for p in expected_probs)})",
    })
    steps.append({
        "header": "",
        "formula": r"H_1: \text{At least one probability differs from the specified distribution}",
    })
    steps.append({
        "header": "Step 2: Observed data",
    })
    steps.append({
        "header": "Step 3: Probability of the observed outcome under H_0",
        "formula": rf"P_{{(\text{{observed}})}} = \frac{{{total_n}!}}{{{'!'.join(str(o) for o in observed)}!}} \times "
                   rf"{' \times '.join(f'{expected_probs[i]}^{observed[i]}' for i in range(n_cats))}",
    })
    steps.append({
        "header": "",
        "formula": rf"P_{{(\text{{observed}})}} = {obs_prob:.6e}",
    })
    steps.append({
        "header": "Step 4: Enumerate all possible outcomes and compute p-value",
        "subresult": f"Total possible outcomes (compositions of {total_n} into {n_cats} parts): {len(all_counts)}",
    })
    steps.append({
        "header": "",
        "formula": rf"\text{{Exact multinomial p-value}} = {p_value:.6f}",
    })
    steps.append({
        "header": "Step 5: Chi-square approximation (reference)",
        "formula": rf"\chi^2 = \sum \frac{{(O - E)^2}}{{E}} = {chi_sq:.4f}",
    })
    steps.append({
        "header": "",
        "formula": rf"df = k - 1 = {n_cats} - 1 = {df}",
    })
    steps.append({
        "header": "",
        "formula": rf"\text{{Approximate p-value (chi-square)}} = {chi_p:.6f}",
    })
    if p_value < alpha:
        steps.append({
            "header": "Step 6: Decision",
            "formula": rf"\text{{Exact p}} = {p_value:.6f} < \alpha = {alpha} \rightarrow \text{{reject H₀.}} \newline \text{{The observed distribution differs significantly from the hypothesized distribution.}}",
        })
    else:
        steps.append({
            "header": "Step 6: Decision",
            "formula": rf"\text{{Exact p}} = {p_value:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject H₀.}} \newline \text{{The observed distribution does not differ significantly from the hypothesized distribution.}}",
        })

    obs_table = []
    for i in range(n_cats):
        obs_table.append([labels[i], str(observed[i]), f"{expected_counts[i]:.2f}"])

    enum_table = []
    for idx in range(len(all_counts)):
        c = all_counts[idx]
        p = all_probs[idx]
        included = "\u2713" if p <= obs_prob + 1e-15 else ""
        enum_table.append([str(c), f"{p:.6e}", included])

    tables = [
        {
            "columns": ["Category", "Observed", "Expected (under H_0)"],
            "data": obs_table,
        },
        {
            "columns": ["Outcome", "Probability", "\u2264 Observed?"],
            "data": enum_table,
        },
    ]

    metrics = ["P(observed)", "Exact p-value", "\u03c7^2 (approx)", "df", "\u03c7^2 p-value"]
    values = [f"{obs_prob:.6e}", f"{p_value:.6f}", f"{chi_sq:.4f}", f"{df}", f"{chi_p:.6f}"]

    return {
        "steps": steps,
        "summary": _make_summary(metrics, values),
        "tables": tables,
        "csv_data": _make_csv(metrics, values, "multinomial_results.csv"),
    }


# =========================================================================
# 8. STUDENT'S T-TEST (INDEPENDENT)
# =========================================================================
def _students_ttest(params: dict) -> dict:
    if "raw1" in params and "raw2" in params:
        v1 = np.array(params["raw1"], dtype=float)
        v2 = np.array(params["raw2"], dtype=float)
        n1, n2 = len(v1), len(v2)
        mean1, mean2 = float(np.mean(v1)), float(np.mean(v2))
        s1, s2 = float(np.std(v1, ddof=1)), float(np.std(v2, ddof=1))
    else:
        n1 = int(params["n1"])
        mean1 = float(params["mean1"])
        s1 = float(params["s1"])
        n2 = int(params["n2"])
        mean2 = float(params["mean2"])
        s2 = float(params["s2"])

    df = n1 + n2 - 2
    sp2 = ((n1 - 1) * s1 ** 2 + (n2 - 1) * s2 ** 2) / df
    sp = np.sqrt(sp2)
    se = sp * np.sqrt(1 / n1 + 1 / n2)
    t_stat = (mean1 - mean2) / se
    p_value = 2 * (1 - stats.t.cdf(abs(t_stat), df))
    cohens_d = (mean1 - mean2) / sp
    alpha = 0.05
    t_crit = stats.t.ppf(0.975, df)
    interp = _cohens_d_interp(cohens_d)

    steps = []
    steps.append({
        "header": "Step 1: State the hypotheses",
        "formula": r"H_0: \mu_1 = \mu_2 \quad \text{vs} \quad H_1: \mu_1 \neq \mu_2",
    })
    steps.append({
        "header": "Step 2: Compute the pooled standard deviation",
        "formula": rf"s_p^2 = \frac{{(n_1-1)s_1^2 + (n_2-1)s_2^2}}{{n_1 + n_2 - 2}}",
    })
    steps.append({
        "header": "",
        "formula": rf"s_p^2 = \frac{{({n1-1})({s1:.3f})^2 + ({n2-1})({s2:.3f})^2}}{{{n1}+{n2}-2}} = {sp2:.4f}",
    })
    steps.append({
        "header": "",
        "formula": rf"s_p = \sqrt{{{sp2:.4f}}} = {sp:.4f}",
    })
    steps.append({
        "header": "Step 3: Compute the standard error of the difference",
        "formula": rf"SE = s_p \sqrt{{\frac{{1}}{{n_1}} + \frac{{1}}{{n_2}}}}",
    })
    steps.append({
        "header": "",
        "formula": rf"SE = {sp:.4f} \times \sqrt{{\frac{{1}}{{{n1}}} + \frac{{1}}{{{n2}}}}} = {se:.4f}",
    })
    steps.append({
        "header": "Step 4: Calculate the t-statistic",
        "formula": rf"t = \frac{{\bar{{x}}_1 - \bar{{x}}_2}}{{SE}} = \frac{{{mean1:.3f} - {mean2:.3f}}}{{{se:.4f}}} = {t_stat:.4f}",
    })
    steps.append({
        "header": "Step 5: Degrees of freedom",
        "formula": rf"df = n_1 + n_2 - 2 = {n1} + {n2} - 2 = {df}",
    })
    steps.append({
        "header": "Step 6: Find the p-value",
        "formula": rf"p = 2 \times P(T_{{{df}}} > |{t_stat:.4f}|) = {p_value:.6f}",
    })
    steps.append({
        "header": "Step 7: Decision",
        "formula": rf"\text{{Critical value (two-tailed, }}\alpha={alpha}\text{{, df=}}{df}\text{{): }} t_{{critical}} = \pm{t_crit:.4f}",
    })
    if abs(t_stat) > t_crit:
        steps.append({
            "header": "",
            "formula": rf"|t| = {abs(t_stat):.4f} > {t_crit:.4f} \rightarrow \text{{reject H₀.}}",
        })
    else:
        steps.append({
            "header": "",
            "formula": rf"|t| = {abs(t_stat):.4f} \leq {t_crit:.4f} \rightarrow \text{{fail to reject H₀.}}",
        })
    if p_value < alpha:
        steps.append({
            "header": "",
            "formula": rf"p = {p_value:.6f} < \alpha = {alpha} \rightarrow \text{{reject H₀. The group means differ significantly.}}",
        })
    else:
        steps.append({
            "header": "",
            "formula": rf"p = {p_value:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject H₀. The group means are not significantly different.}}",
        })
    steps.append({
        "header": "Step 8: Effect size (Cohen's d)",
        "formula": rf"d = \frac{{\bar{{x}}_1 - \bar{{x}}_2}}{{s_p}} = \frac{{{mean1:.3f} - {mean2:.3f}}}{{{sp:.3f}}} = {cohens_d:.4f}",
    })
    steps.append({
        "header": "",
        "formula": rf"\text{{Cohen's }} d = {cohens_d:.4f} \text{{ --- }} {interp} \text{{ effect.}}",
    })

    metrics = ["x\u0304_1", "x\u0304_2", "s_1", "s_2", "n_1", "n_2", "s_p", "SE", "t", "df", "p-value", "Cohen's d"]
    values = [f"{mean1:.3f}", f"{mean2:.3f}", f"{s1:.3f}", f"{s2:.3f}", f"{n1}", f"{n2}", f"{sp:.4f}", f"{se:.4f}", f"{t_stat:.4f}", f"{df}", f"{p_value:.6f}", f"{cohens_d:.4f}"]

    return {
        "steps": steps,
        "summary": _make_summary(metrics, values),
        "tables": [],
        "csv_data": _make_csv(metrics, values, "students_ttest_results.csv"),
    }


# =========================================================================
# 9. WELCH'S T-TEST (INDEPENDENT, UNEQUAL VARIANCES)
# =========================================================================
def _welch_ttest(params: dict) -> dict:
    if "raw1" in params and "raw2" in params:
        v1 = np.array(params["raw1"], dtype=float)
        v2 = np.array(params["raw2"], dtype=float)
        n1, n2 = len(v1), len(v2)
        mean1, mean2 = float(np.mean(v1)), float(np.mean(v2))
        s1, s2 = float(np.std(v1, ddof=1)), float(np.std(v2, ddof=1))
    else:
        n1 = int(params["n1"])
        mean1 = float(params["mean1"])
        s1 = float(params["s1"])
        n2 = int(params["n2"])
        mean2 = float(params["mean2"])
        s2 = float(params["s2"])

    se = np.sqrt(s1 ** 2 / n1 + s2 ** 2 / n2)
    t_stat = (mean1 - mean2) / se

    num = (s1 ** 2 / n1 + s2 ** 2 / n2) ** 2
    denom = (s1 ** 2 / n1) ** 2 / (n1 - 1) + (s2 ** 2 / n2) ** 2 / (n2 - 1)
    df_w = num / denom

    p_value = 2 * (1 - stats.t.cdf(abs(t_stat), df_w))
    alpha = 0.05
    t_crit = stats.t.ppf(0.975, df_w)

    sp2 = ((n1 - 1) * s1 ** 2 + (n2 - 1) * s2 ** 2) / (n1 + n2 - 2)
    sp = np.sqrt(sp2)
    cohens_d = (mean1 - mean2) / sp
    interp = _cohens_d_interp(cohens_d)

    steps = []
    steps.append({
        "header": "Step 1: State the hypotheses",
        "formula": r"H_0: \mu_1 = \mu_2 \quad \text{vs} \quad H_1: \mu_1 \neq \mu_2",
    })
    steps.append({
        "header": "Step 2: Compute the standard error (unequal variances)",
        "formula": rf"SE = \sqrt{{\frac{{s_1^2}}{{n_1}} + \frac{{s_2^2}}{{n_2}}}}",
    })
    steps.append({
        "header": "",
        "formula": rf"SE = \sqrt{{\frac{{{s1:.3f}^2}}{{{n1}}} + \frac{{{s2:.3f}^2}}{{{n2}}}}} = {se:.4f}",
    })
    steps.append({
        "header": "Step 3: Calculate the t-statistic",
        "formula": rf"t = \frac{{\bar{{x}}_1 - \bar{{x}}_2}}{{SE}} = \frac{{{mean1:.3f} - {mean2:.3f}}}{{{se:.4f}}} = {t_stat:.4f}",
    })
    steps.append({
        "header": "Step 4: Welch-Satterthwaite degrees of freedom",
        "formula": rf"\nu = \frac{{ \left( \frac{{s_1^2}}{{n_1}} + \frac{{s_2^2}}{{n_2}} \right)^2 }}{{ \frac{{ (s_1^2/n_1)^2 }}{{n_1-1}} + \frac{{ (s_2^2/n_2)^2 }}{{n_2-1}} }}",
    })
    steps.append({
        "header": "",
        "formula": rf"\nu = \frac{{ ({s1**2/n1:.4f} + {s2**2/n2:.4f})^2 }}{{ {((s1**2/n1)**2/(n1-1)):.4f} + {((s2**2/n2)**2/(n2-1)):.4f} }} = {df_w:.2f}",
    })
    steps.append({
        "header": "Step 5: Find the p-value",
        "formula": rf"p = 2 \times P(T_{{{df_w:.2f}}} > |{t_stat:.4f}|) = {p_value:.6f}",
    })
    steps.append({
        "header": "Step 6: Decision",
        "formula": rf"\text{{Critical value (two-tailed, }}\alpha={alpha}\text{{, df=}}{df_w:.2f}\text{{): }} t_{{critical}} = \pm{t_crit:.4f}",
    })
    if abs(t_stat) > t_crit:
        steps.append({
            "header": "",
            "formula": rf"|t| = {abs(t_stat):.4f} > {t_crit:.4f} \rightarrow \text{{reject H₀.}}",
        })
    else:
        steps.append({
            "header": "",
            "formula": rf"|t| = {abs(t_stat):.4f} \leq {t_crit:.4f} \rightarrow \text{{fail to reject H₀.}}",
        })
    if p_value < alpha:
        steps.append({
            "header": "",
            "formula": rf"p = {p_value:.6f} < \alpha = {alpha} \rightarrow \text{{reject H₀. The group means differ significantly.}}",
        })
    else:
        steps.append({
            "header": "",
            "formula": rf"p = {p_value:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject H₀. The group means are not significantly different.}}",
        })
    steps.append({
        "header": "Step 7: Effect size (Cohen's d using pooled SD for reference)",
        "formula": rf"s_p = \sqrt{{ \frac{{(n_1-1)s_1^2 + (n_2-1)s_2^2}}{{n_1+n_2-2}} }} = {sp:.4f}",
    })
    steps.append({
        "header": "",
        "formula": rf"d = \frac{{\bar{{x}}_1 - \bar{{x}}_2}}{{s_p}} = {cohens_d:.4f}",
    })
    steps.append({
        "header": "",
        "formula": rf"\text{{Cohen's }} d = {cohens_d:.4f} \text{{ --- }} {interp} \text{{ effect.}}",
    })

    metrics = ["x\u0304_1", "x\u0304_2", "s_1", "s_2", "n_1", "n_2", "SE", "t", "df (Welch)", "p-value", "Cohen's d"]
    values = [f"{mean1:.3f}", f"{mean2:.3f}", f"{s1:.3f}", f"{s2:.3f}", f"{n1}", f"{n2}", f"{se:.4f}", f"{t_stat:.4f}", f"{df_w:.2f}", f"{p_value:.6f}", f"{cohens_d:.4f}"]

    return {
        "steps": steps,
        "summary": _make_summary(metrics, values),
        "tables": [],
        "csv_data": _make_csv(metrics, values, "welch_ttest_results.csv"),
    }


# =========================================================================
# 10. YUEN'S TRIMMED T-TEST
# =========================================================================
def _yuen_ttest(params: dict) -> dict:
    v1 = np.array(params["raw1"], dtype=float)
    v2 = np.array(params["raw2"], dtype=float)
    gamma = float(params["gamma"])

    n1, n2 = len(v1), len(v2)
    v1_sorted = np.sort(v1)
    v2_sorted = np.sort(v2)
    g1 = int(np.floor(n1 * gamma))
    g2 = int(np.floor(n2 * gamma))
    h1 = n1 - 2 * g1
    h2 = n2 - 2 * g2

    trim1 = v1_sorted[g1:n1 - g1]
    trim2 = v2_sorted[g2:n2 - g2]
    mt1 = float(np.mean(trim1))
    mt2 = float(np.mean(trim2))

    w1 = np.concatenate([np.full(g1, v1_sorted[g1]), trim1, np.full(g1, v1_sorted[n1 - g1 - 1])])
    w2 = np.concatenate([np.full(g2, v2_sorted[g2]), trim2, np.full(g2, v2_sorted[n2 - g2 - 1])])
    sw1_2 = float(np.var(w1, ddof=1))
    sw2_2 = float(np.var(w2, ddof=1))

    denom = np.sqrt((n1 - 1) * sw1_2 / (h1 * (h1 - 1)) + (n2 - 1) * sw2_2 / (h2 * (h2 - 1)))
    t_y = (mt1 - mt2) / denom

    num_df = ((n1 - 1) * sw1_2 / (h1 * (h1 - 1)) + (n2 - 1) * sw2_2 / (h2 * (h2 - 1))) ** 2
    denom_df = ((n1 - 1) * sw1_2 / (h1 * (h1 - 1))) ** 2 / (h1 - 1) + ((n2 - 1) * sw2_2 / (h2 * (h2 - 1))) ** 2 / (h2 - 1)
    df_y = num_df / denom_df

    p_value = 2 * (1 - stats.t.cdf(abs(t_y), df_y))
    alpha = 0.05

    steps = []
    steps.append({
        "header": "Step 1: State the hypotheses",
        "formula": r"H_0: \mu_{t1} = \mu_{t2} \quad \text{vs} \quad H_1: \mu_{t1} \neq \mu_{t2}",
        "subresult": f"Trimming proportion \u03b3 = {gamma:.2f}",
    })
    steps.append({
        "header": "Step 2: Sort each group and determine trimming limits",
        "formula": rf"n_1 = {n1},\quad n_2 = {n2}",
    })
    steps.append({
        "header": "",
        "formula": rf"g_1 = \lfloor {n1} \times {gamma:.2f} \rfloor = {g1}",
    })
    steps.append({
        "header": "",
        "formula": rf"g_2 = \lfloor {n2} \times {gamma:.2f} \rfloor = {g2}",
    })
    steps.append({
        "header": "",
        "formula": rf"h_1 = n_1 - 2g_1 = {n1} - 2({g1}) = {h1}",
    })
    steps.append({
        "header": "",
        "formula": rf"h_2 = n_2 - 2g_2 = {n2} - 2({g2}) = {h2}",
    })
    steps.append({
        "header": "",
        "subresult": f"Observations to trim per tail: {g1} from Group 1, {g2} from Group 2",
    })
    steps.append({
        "header": "Step 3: Sorted data with trimming markers",
    })
    steps.append({
        "header": "Step 4: Compute trimmed means",
        "formula": rf"\bar{{X}}_{{t1}} = \text{{mean of kept values in Group 1}} = {mt1:.4f}",
    })
    steps.append({
        "header": "",
        "formula": rf"\bar{{X}}_{{t2}} = \text{{mean of kept values in Group 2}} = {mt2:.4f}",
    })
    steps.append({
        "header": "Step 5: Compute winsorized variances",
        "subresult": "Winsorization replaces trimmed values with the nearest retained value.",
    })
    steps.append({
        "header": "",
        "formula": rf"s_{{w1}}^2 = {sw1_2:.4f}",
    })
    steps.append({
        "header": "",
        "formula": rf"s_{{w2}}^2 = {sw2_2:.4f}",
    })
    steps.append({
        "header": "Step 6: Calculate Yuen's test statistic",
        "formula": rf"t_y = \frac{{\bar{{X}}_{{t1}} - \bar{{X}}_{{t2}}}}{{\sqrt{{ \frac{{(n_1-1)s_{{w1}}^2}}{{h_1(h_1-1)}} + \frac{{(n_2-1)s_{{w2}}^2}}{{h_2(h_2-1)}} }}}}",
    })
    steps.append({
        "header": "",
        "formula": rf"t_y = \frac{{{mt1:.4f} - {mt2:.4f}}}{{{denom:.4f}}} = {t_y:.4f}",
    })
    steps.append({
        "header": "Step 7: Degrees of freedom (Welch-type approximation)",
        "formula": rf"\nu = {df_y:.2f}",
    })
    steps.append({
        "header": "Step 8: Find the p-value",
        "formula": rf"p = 2 \times P(T_{{{df_y:.2f}}} > |{t_y:.4f}|) = {p_value:.6f}",
    })
    if p_value < alpha:
        steps.append({
            "header": "Step 9: Decision",
            "formula": rf"p = {p_value:.6f} < \alpha = {alpha} \rightarrow \text{{reject H₀. The trimmed group means differ significantly.}}",
        })
    else:
        steps.append({
            "header": "Step 9: Decision",
            "formula": rf"p = {p_value:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject H₀. The trimmed group means are not significantly different.}}",
        })

    def _make_trim_table(vals, g, n_val):
        rows = []
        for i, x in enumerate(vals):
            if i < g or i >= n_val - g:
                label = "trimmed"
            else:
                label = "kept"
            rows.append([str(i + 1), f"{x:.2f}", label])
        return rows

    tables = [
        {
            "columns": ["Rank", "Value", "Status"],
            "data": _make_trim_table(v1_sorted, g1, n1),
        },
        {
            "columns": ["Rank", "Value", "Status"],
            "data": _make_trim_table(v2_sorted, g2, n2),
        },
    ]

    metrics = ["n_1, n_2", "g_1, g_2", "h_1, h_2", "Trimmed mean_1", "Trimmed mean_2", "Winsorized var_1", "Winsorized var_2", "t_y", "df", "p-value"]
    values = [f"{n1}, {n2}", f"{g1}, {g2}", f"{h1}, {h2}", f"{mt1:.4f}", f"{mt2:.4f}", f"{sw1_2:.4f}", f"{sw2_2:.4f}", f"{t_y:.4f}", f"{df_y:.2f}", f"{p_value:.6f}"]

    return {
        "steps": steps,
        "summary": _make_summary(metrics, values),
        "tables": tables,
        "csv_data": _make_csv(metrics, values, "yuen_ttest_results.csv"),
    }


# =========================================================================
# 11. PAIRED T-TEST
# =========================================================================
def _paired_ttest(params: dict) -> dict:
    if "raw_data" in params:
        diffs = np.array(params["raw_data"], dtype=float)
        n = len(diffs)
        d_bar = float(np.mean(diffs))
        s_d = float(np.std(diffs, ddof=1))
        input_mode = "summary"
        before = None
        after = None
    elif "raw_before" in params and "raw_after" in params:
        before = np.array(params["raw_before"], dtype=float)
        after = np.array(params["raw_after"], dtype=float)
        if len(before) != len(after):
            raise ValueError("Both groups must have the same number of observations.")
        diffs = after - before
        n = len(diffs)
        d_bar = float(np.mean(diffs))
        s_d = float(np.std(diffs, ddof=1))
        input_mode = "raw"
    else:
        d_bar = float(params["mean_diff"])
        s_d = float(params["sd_diff"])
        n = int(params["n"])
        input_mode = "summary"
        before = None
        after = None

    se = s_d / np.sqrt(n)
    t_stat = d_bar / se
    df = n - 1
    p_value = 2 * (1 - stats.t.cdf(abs(t_stat), df))
    d_z = d_bar / s_d
    alpha = 0.05
    interp = _cohens_d_interp(d_z)

    steps = []
    steps.append({
        "header": "Step 1: State the hypotheses",
        "formula": r"H_0: \mu_d = 0 \quad \text{vs} \quad H_1: \mu_d \neq 0",
        "subresult": "Where \u03bc_d is the mean of the paired differences (After \u2212 Before).",
    })
    if input_mode == "raw":
        steps.append({
            "header": "Step 2: Compute differences",
        })
    steps.append({
        "header": f"Step {'3' if input_mode == 'raw' else '2'}: Calculate the mean and SD of differences",
        "formula": rf"\bar{{d}} = \frac{{\sum d_i}}{{n}} = {d_bar:.4f}",
    })
    steps.append({
        "header": "",
        "formula": rf"s_d = {s_d:.4f}",
    })
    step_compute_se = f"Step {'4' if input_mode == 'raw' else '3'}"
    steps.append({
        "header": f"{step_compute_se}: Compute the standard error",
        "formula": rf"SE = \frac{{s_d}}{{\sqrt{{n}}}} = \frac{{{s_d:.4f}}}{{\sqrt{{{n}}}}} = {se:.4f}",
    })
    step_t = int(step_compute_se.split()[-1]) + 1
    steps.append({
        "header": f"Step {step_t}: Calculate the t-statistic",
        "formula": rf"t = \frac{{\bar{{d}}}}{{SE}} = \frac{{{d_bar:.4f}}}{{{se:.4f}}} = {t_stat:.4f}",
    })
    steps.append({
        "header": f"Step {step_t + 1}: Degrees of freedom",
        "formula": rf"df = n - 1 = {n} - 1 = {df}",
    })
    steps.append({
        "header": f"Step {step_t + 2}: Find the p-value",
        "formula": rf"p = 2 \times P(T_{{{df}}} > |{t_stat:.4f}|) = {p_value:.6f}",
    })
    if p_value < alpha:
        steps.append({
            "header": f"Step {step_t + 3}: Decision",
            "formula": rf"p = {p_value:.6f} < \alpha = {alpha} \rightarrow \text{{reject H₀. The mean difference is significantly different from zero.}}",
        })
    else:
        steps.append({
            "header": f"Step {step_t + 3}: Decision",
            "formula": rf"p = {p_value:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject H₀. The mean difference is not significantly different from zero.}}",
        })
    steps.append({
        "header": f"Step {step_t + 4}: Effect size (Cohen's d_z)",
        "formula": rf"d_z = \frac{{\bar{{d}}}}{{s_d}} = \frac{{{d_bar:.4f}}}{{{s_d:.4f}}} = {d_z:.4f}",
    })
    steps.append({
        "header": "",
        "formula": rf"\text{{Cohen's }} d_z = {d_z:.4f} \text{{ --- }} {interp} \text{{ effect.}}",
    })

    tables = []
    if input_mode == "raw" and before is not None and after is not None:
        diff_table = []
        for i in range(n):
            diff_table.append([str(i + 1), f"{before[i]:.2f}", f"{after[i]:.2f}", f"{diffs[i]:+.2f}"])
        tables.append({
            "columns": ["Pair", "Before", "After", "d = After - Before"],
            "data": diff_table,
        })

    metrics = ["d\u0304", "s_d", "n", "SE", "t", "df", "p-value", "Cohen's d_z"]
    values = [f"{d_bar:.4f}", f"{s_d:.4f}", f"{n}", f"{se:.4f}", f"{t_stat:.4f}", f"{df}", f"{p_value:.6f}", f"{d_z:.4f}"]

    return {
        "steps": steps,
        "summary": _make_summary(metrics, values),
        "tables": tables,
        "csv_data": _make_csv(metrics, values, "paired_ttest_results.csv"),
    }


# =========================================================================
# 12. SIGN TEST (PAIRED)
# =========================================================================
def _paired_sign_test(params: dict) -> dict:
    before = np.array(params["raw_before"], dtype=float)
    after = np.array(params["raw_after"], dtype=float)

    if len(before) != len(after):
        raise ValueError("Both groups must have the same number of observations.")

    diffs = after - before
    n_total = len(diffs)
    signs = np.sign(diffs)
    n_pos = int(np.sum(signs == 1))
    n_neg = int(np.sum(signs == -1))
    n_zero = int(np.sum(signs == 0))
    n_eff = n_pos + n_neg
    k = min(n_pos, n_neg)

    p_value_exact = 2 * min(
        stats.binom.cdf(k, n_eff, 0.5),
        1 - stats.binom.cdf(k - 1, n_eff, 0.5),
    )
    p_value_exact = min(p_value_exact, 1.0)
    alpha = 0.05

    steps = []
    steps.append({
        "header": "Step 1: State the hypotheses",
        "formula": r"H_0: \text{median difference} = 0 \quad \text{vs} \quad H_1: \text{median difference} \neq 0",
    })
    steps.append({
        "header": "Step 2: Compute signs of differences",
    })
    steps.append({
        "header": "Step 3: Count signs",
        "formula": rf"\text{{Positive differences}}: {n_pos}",
    })
    steps.append({
        "header": "",
        "formula": rf"\text{{Negative differences}}: {n_neg}",
    })
    steps.append({
        "header": "",
        "formula": rf"\text{{Zeros (dropped)}}: {n_zero}",
    })
    steps.append({
        "header": "",
        "formula": rf"\text{{Effective sample size }} n' = {n_pos} + {n_neg} = {n_eff}",
    })
    steps.append({
        "header": "Step 4: Calculate the test statistic",
        "formula": rf"S = \min(S^+, S^-) = \min({n_pos}, {n_neg}) = {k}",
        "subresult": f"Under H_0, S ~ Binomial(n' = {n_eff}, p = 0.5)",
    })
    steps.append({
        "header": "Step 5: Compute the exact p-value",
        "formula": rf"p = 2 \times P(\text{{Binomial}}({n_eff}, 0.5) \leq {k})",
    })
    steps.append({
        "header": "",
        "formula": rf"p = {p_value_exact:.6f}",
    })
    if p_value_exact < alpha:
        steps.append({
            "header": "Step 6: Decision",
            "formula": rf"p = {p_value_exact:.6f} < \alpha = {alpha} \rightarrow \text{{reject H₀. The median difference is significantly different from zero.}}",
        })
    else:
        steps.append({
            "header": "Step 6: Decision",
            "formula": rf"p = {p_value_exact:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject H₀. The median difference is not significantly different from zero.}}",
        })

    prop_pos = n_pos / n_eff
    steps.append({
        "header": "Step 7: Effect size",
        "formula": rf"\text{{Proportion of positive differences}} = \frac{{{n_pos}}}{{{n_eff}}} = {prop_pos:.4f}",
    })
    steps.append({
        "header": "",
        "formula": rf"\text{{Median difference}} = {np.median(diffs):.4f}",
    })

    sign_table = []
    for i in range(n_total):
        d = diffs[i]
        if d > 0:
            s = "+"
        elif d < 0:
            s = "\u2212"
        else:
            s = "0"
        sign_table.append([str(i + 1), f"{before[i]:.2f}", f"{after[i]:.2f}", f"{d:+.2f}", s])

    tables = [{
        "columns": ["Pair", "Before", "After", "d", "Sign"],
        "data": sign_table,
    }]

    metrics = ["n_total", "n' (non-zero)", "S+", "S-", "S", "Exact p-value", "Prop. positive"]
    values = [f"{n_total}", f"{n_eff}", f"{n_pos}", f"{n_neg}", f"{k}", f"{p_value_exact:.6f}", f"{prop_pos:.4f}"]

    return {
        "steps": steps,
        "summary": _make_summary(metrics, values),
        "tables": tables,
        "csv_data": _make_csv(metrics, values, "sign_test_results.csv"),
    }


# =========================================================================
# 13. WILCOXON SIGNED-RANK TEST (PAIRED)
# =========================================================================
def _wilcoxon_paired(params: dict) -> dict:
    before = np.array(params["raw_before"], dtype=float)
    after = np.array(params["raw_after"], dtype=float)

    if len(before) != len(after):
        raise ValueError("Both groups must have the same number of observations.")

    diffs = after - before
    n_total = len(diffs)
    non_zero = diffs[diffs != 0]
    n = len(non_zero)
    abs_diffs = np.abs(non_zero)
    ranks = stats.rankdata(abs_diffs, method="average")
    signed_ranks = ranks * np.sign(non_zero)
    W_plus = float(np.sum(signed_ranks[signed_ranks > 0]))
    W_minus = float(abs(np.sum(signed_ranks[signed_ranks < 0])))
    W_stat = min(W_plus, W_minus)

    mu_W = n * (n + 1) / 4
    sigma_W = np.sqrt(n * (n + 1) * (2 * n + 1) / 24)
    unique_abs = np.unique(abs_diffs)
    tie_correction = 0
    for u in unique_abs:
        t = int(np.sum(abs_diffs == u))
        if t > 1:
            tie_correction += t * (t ** 2 - 1)
    if tie_correction:
        sigma_W = np.sqrt((n * (n + 1) * (2 * n + 1) - tie_correction / 2) / 24)

    z_stat = (W_stat - mu_W) / sigma_W
    p_value = 2 * stats.norm.cdf(z_stat)
    alpha = 0.05

    steps = []
    steps.append({
        "header": "Step 1: State the hypotheses",
        "formula": r"H_0: \text{median difference} = 0 \quad \text{vs} \quad H_1: \text{median difference} \neq 0",
    })
    steps.append({
        "header": "Step 2: Compute differences and absolute differences",
    })
    steps.append({
        "header": "Step 3: Rank absolute differences (exclude zeros)",
        "formula": rf"\text{{Non-zero differences}}: n = {n}",
    })
    steps.append({
        "header": "Step 4: Sum the signed ranks",
        "formula": rf"W^+ = {W_plus:.1f}, \quad W^- = {W_minus:.1f}",
    })
    steps.append({
        "header": "",
        "formula": rf"W = \min(W^+, W^-) = \min({W_plus:.1f}, {W_minus:.1f}) = {W_stat:.1f}",
    })
    steps.append({
        "header": "Step 5: Normal approximation (large sample)",
        "formula": rf"\mu_W = \frac{{n(n+1)}}{{4}} = \frac{{{n} \times {n+1}}}{{4}} = {mu_W:.2f}",
    })
    steps.append({
        "header": "",
        "formula": rf"\sigma_W = \sqrt{{\frac{{n(n+1)(2n+1)}}{{24}}}} = \sqrt{{\frac{{{n} \times {n+1} \times {2*n+1}}}{{24}}}} = {sigma_W:.4f}",
    })
    steps.append({
        "header": "",
        "formula": rf"z = \frac{{W - \mu_W}}{{\sigma_W}} = \frac{{{W_stat:.1f} - {mu_W:.2f}}}{{{sigma_W:.4f}}} = {z_stat:.4f}",
    })
    steps.append({
        "header": "",
        "formula": rf"p = 2 \times P(Z < {z_stat:.4f}) = {p_value:.6f}",
    })
    if p_value < alpha:
        steps.append({
            "header": "Step 6: Decision",
            "formula": rf"p = {p_value:.6f} < \alpha = {alpha} \rightarrow \text{{reject H₀. The median difference is significantly different from zero.}}",
        })
    else:
        steps.append({
            "header": "Step 6: Decision",
            "formula": rf"p = {p_value:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject H₀. The median difference is not significantly different from zero.}}",
        })

    r_effect = abs(z_stat) / np.sqrt(n)
    steps.append({
        "header": "Step 7: Effect size",
        "formula": rf"r = \frac{{|z|}}{{\sqrt{{n}}}} = \frac{{{abs(z_stat):.4f}}}{{\sqrt{{{n}}}}} = {r_effect:.4f}",
    })
    if r_effect < 0.1:
        r_interp = "negligible"
    elif r_effect < 0.3:
        r_interp = "small"
    elif r_effect < 0.5:
        r_interp = "medium"
    else:
        r_interp = "large"
    steps.append({
        "header": "",
        "formula": rf"r = {r_effect:.4f} \text{{ --- }} {r_interp} \text{{ effect.}}",
    })

    diff_table = []
    for i in range(n_total):
        d = diffs[i]
        diff_table.append([str(i + 1), f"{before[i]:.2f}", f"{after[i]:.2f}", f"{d:+.2f}", f"{abs(d):.2f}"])

    rank_table = []
    for i in range(n):
        ad = abs_diffs[i]
        r = ranks[i]
        sr = signed_ranks[i]
        sign_label = "+" if sr > 0 else "\u2212"
        rank_table.append([f"{ad:.2f}", f"{r:.1f}", sign_label, f"{sr:+.1f}"])

    tables = [
        {
            "columns": ["Pair", "Before", "After", "d", "|d|"],
            "data": diff_table,
        },
        {
            "columns": ["|d|", "Rank", "Sign", "Signed Rank"],
            "data": rank_table,
        },
    ]

    metrics = ["n (non-zero)", "W+", "W-", "W", "\u03bc_W", "\u03c3_W", "z", "p-value", "Effect size r"]
    values = [f"{n}", f"{W_plus:.1f}", f"{W_minus:.1f}", f"{W_stat:.1f}", f"{mu_W:.2f}", f"{sigma_W:.4f}", f"{z_stat:.4f}", f"{p_value:.6f}", f"{r_effect:.4f}"]

    return {
        "steps": steps,
        "summary": _make_summary(metrics, values),
        "tables": tables,
        "csv_data": _make_csv(metrics, values, "wilcoxon_paired_results.csv"),
    }
