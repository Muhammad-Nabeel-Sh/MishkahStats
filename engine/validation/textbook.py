"""Worked examples from standard textbooks, run through the analyses a user would run.

Each value below is the number printed in the book; a case passes when the app's
result, rounded to the printed decimals, gives exactly that number (the rule in
``reference.py``). The data are the books' own: Montgomery's battery-life
experiment and Agresti's Physicians' Health Study table are short enough to
write out here; Hosmer & Lemeshow's low birth weight study ships with R's MASS
package (``MASS::birthwt``), which is read from the bundled R.

* Montgomery, D. C. *Design and Analysis of Experiments* (Wiley), Example 5.1:
  battery life by plate material and temperature, a 3 x 3 factorial with n = 4.
* Hosmer, D. W. & Lemeshow, S. *Applied Logistic Regression*, 2nd ed. (Wiley,
  2000), Table 2.2: low birth weight on age, weight at last period, race and
  first-trimester physician visits.
* Agresti, A. *An Introduction to Categorical Data Analysis*, 2nd ed. (Wiley,
  2007), Table 2.3 / Section 2.2-2.3: myocardial infarction by aspirin or placebo, and
  Table 8.1 / Section 8.1: approval of the President's performance in two surveys.
* Fisher, R. A. *Statistical Methods for Research Workers* (Oliver & Boyd, 1925),
  Section 24: Student's (1908) sleep data (Cushny & Peebles), paired t.
* Hollander, M. & Wolfe, D. A. *Nonparametric Statistical Methods* (Wiley, 1973):
  the signed-rank example of Section 3.1 (Hamilton depression scale, n = 9), the
  rank-sum example of Section 4.1 (n = 10 and 5) and Kendall's tau in Section 8.1.
* Mendel's (1866) dihybrid pea counts against the 9:3:3:1 ratio, as worked in
  every introductory text (chi-square goodness of fit).
"""

from __future__ import annotations

import io
import subprocess
from functools import lru_cache

import pandas as pd

from validation.reference import Case, cell, metric

MONTGOMERY = "Montgomery, Design and Analysis of Experiments, Example 5.1"
HOSMER = "Hosmer & Lemeshow, Applied Logistic Regression (2nd ed.), Table 2.2"
AGRESTI = "Agresti, An Introduction to Categorical Data Analysis (2nd ed.), Section 2.2-2.3"


def _battery() -> pd.DataFrame:
    life = {("1", "15"): [130, 155, 74, 180], ("1", "70"): [34, 40, 80, 75], ("1", "125"): [20, 70, 82, 58],
            ("2", "15"): [150, 188, 159, 126], ("2", "70"): [136, 122, 106, 115], ("2", "125"): [25, 70, 58, 45],
            ("3", "15"): [138, 110, 168, 160], ("3", "70"): [174, 120, 150, 139], ("3", "125"): [96, 104, 82, 60]}
    return pd.DataFrame([(m, t, v) for (m, t), vs in life.items() for v in vs],
                        columns=["material", "temperature", "life"])


@lru_cache(maxsize=1)
def _birthwt_csv() -> str:
    import r_bridge

    run = subprocess.run([r_bridge.find_rscript(), "--vanilla", "-e",
                          "write.csv(MASS::birthwt, stdout(), row.names = FALSE)"],
                         capture_output=True, text=True, timeout=120, check=True)
    return run.stdout


def _birthwt() -> pd.DataFrame:
    df = pd.read_csv(io.StringIO(_birthwt_csv()))
    df["race"] = df["race"].astype(str)  # 1 white, 2 black, 3 other
    return df


def _aspirin() -> pd.DataFrame:
    cells = [("Placebo", "Yes", 189), ("Placebo", "No", 10845), ("Aspirin", "Yes", 104), ("Aspirin", "No", 10933)]
    return pd.DataFrame([(g, o) for g, o, n in cells for _ in range(n)], columns=["group", "mi"])


def _ci(title: str, name: str, end: int):
    def get(res):
        return metric(title, name)(res)[end]
    return get


FISHER = "Fisher, Statistical Methods for Research Workers (1925), Section 24"
HW = "Hollander & Wolfe, Nonparametric Statistical Methods (1973)"
MENDEL = "Mendel (1866), dihybrid cross 315 : 108 : 101 : 32"
FLEISS = "Fleiss (1971), Measuring nominal scale agreement among many raters, Psychol Bull 76:378-382"
KRIPPENDORFF = "Krippendorff (2011), Computing Krippendorff's alpha-reliability (worked example)"


def _sleep() -> pd.DataFrame:
    return pd.DataFrame({"drug1": [0.7, -1.6, -0.2, -1.2, -0.1, 3.4, 3.7, 0.8, 0.0, 2.0],
                         "drug2": [1.9, 0.8, 1.1, 0.1, -0.1, 4.4, 5.5, 1.6, 4.6, 3.4]})


def _hamilton() -> pd.DataFrame:
    return pd.DataFrame({"first": [1.83, 0.50, 1.62, 2.48, 1.68, 1.88, 1.55, 3.06, 1.30],
                         "second": [0.878, 0.647, 0.598, 2.05, 1.06, 1.29, 1.06, 3.14, 1.29]})


def _ranksum() -> pd.DataFrame:
    x = [0.80, 0.83, 1.89, 1.04, 1.45, 1.38, 1.91, 1.64, 0.73, 1.46]
    y = [1.15, 0.88, 0.90, 0.74, 1.21]
    return pd.DataFrame({"value": x + y, "group": ["x"] * 10 + ["y"] * 5})


def _kendall() -> pd.DataFrame:
    return pd.DataFrame({"x": [44.4, 45.9, 41.9, 53.3, 44.7, 44.1, 50.7, 45.2, 60.1],
                         "y": [2.6, 3.1, 2.5, 5.0, 3.6, 4.0, 5.2, 2.8, 3.8]})


def _fleiss_diagnoses() -> pd.DataFrame:
    """Fleiss (1971), Table 1: 30 patients, 6 psychiatrists, 5 diagnoses (irr::diagnoses)."""
    from pathlib import Path

    return pd.read_csv(Path(__file__).resolve().parents[1] / "data" / "datasets" / "psych_diagnoses.csv")


def _krippendorff() -> pd.DataFrame:
    """Krippendorff (2011), 'Computing Krippendorff's alpha-reliability': 4 coders, 12 units."""
    nan = float("nan")
    by_unit = [[1, 1, nan, 1], [2, 2, 3, 2], [3, 3, 3, 3], [3, 3, 3, 3], [2, 2, 2, 2], [1, 2, 3, 4],
               [4, 4, 4, 4], [1, 1, 2, 1], [2, 2, 2, 2], [nan, 5, 5, 5], [nan, nan, 1, 1], [nan, nan, 3, nan]]
    return pd.DataFrame(by_unit, columns=["A", "B", "C", "D"])


def _approval() -> pd.DataFrame:
    cells = [("approve", "approve", 794), ("approve", "disapprove", 150), ("disapprove", "approve", 86),
             ("disapprove", "disapprove", 570)]
    return pd.DataFrame([(a, b) for a, b, n in cells for _ in range(n)], columns=["first", "second"])


def _mcnemar_z(res):
    import math

    return math.sqrt(float(metric("McNemar's Test", "χ²")(res)))


def _peas() -> pd.DataFrame:
    return pd.DataFrame({"phenotype": ["round yellow"] * 315 + ["wrinkled yellow"] * 101
                         + ["round green"] * 108 + ["wrinkled green"] * 32})


_ME = "Tests of Model Effects"
_HL = "Coefficients"
_OR = "Odds Ratio & Relative Risk"

CASES: list[Case] = [
    Case("Two-way factorial ANOVA (battery life)", "Example 5.1", MONTGOMERY, "r_linear_model", _battery,
         {"dv": "life", "factors": ["material", "temperature"]},
         {"SS material": ("10683.72", cell(_ME, "material", "SS")),
          "SS temperature": ("39118.72", cell(_ME, "temperature", "SS")),
          "SS interaction": ("9613.78", cell(_ME, "material × temperature", "SS")),
          "SS error": ("18230.75", cell(_ME, "Error", "SS")),
          "F material": ("7.91", cell(_ME, "material", "F")),
          "F temperature": ("28.97", cell(_ME, "temperature", "F")),
          "F interaction": ("3.56", cell(_ME, "material × temperature", "F"))}),
    Case("Logistic regression (low birth weight)", "Table 2.2", HOSMER, "r_generalized_linear_model", _birthwt,
         {"dv": "low", "factors": ["race"], "covariates": ["age", "lwt", "ftv"], "family": "binomial"},
         {"B age": ("-0.024", cell(_HL, "age", "B")), "SE age": ("0.0337", cell(_HL, "age", "SE")),
          "B lwt": ("-0.014", cell(_HL, "lwt", "B")), "SE lwt": ("0.0065", cell(_HL, "lwt", "SE")),
          "B race black": ("1.004", cell(_HL, "race [2]", "B")), "SE race black": ("0.4979", cell(_HL, "race [2]", "SE")),
          "B race other": ("0.433", cell(_HL, "race [3]", "B")), "SE race other": ("0.3622", cell(_HL, "race [3]", "SE")),
          "B ftv": ("-0.049", cell(_HL, "ftv", "B")), "SE ftv": ("0.1672", cell(_HL, "ftv", "SE")),
          "B constant": ("1.295", cell(_HL, "Intercept", "B")), "SE constant": ("1.0714", cell(_HL, "Intercept", "SE"))}),
    Case("Odds ratio and relative risk (aspirin and heart attacks)", "Sections 2.2-2.3", AGRESTI, "tab_odds_ratio",
         _aspirin, {"exposure": "group", "outcome": "mi"},
         {"odds ratio": ("1.83", metric(_OR, "Odds Ratio (OR)")),
          "95% CI lower": ("1.44", _ci(_OR, "95% CI for OR", 0)), "95% CI upper": ("2.33", _ci(_OR, "95% CI for OR", 1)),
          "relative risk": ("1.82", metric(_OR, "Relative Risk (RR)")),
          "difference of proportions": ("0.0077", metric(_OR, "Attributable Risk"))},
         note="Agresti reports placebo relative to aspirin, as the app's table orders them."),
    Case("Paired t-test (Student's sleep data)", "Section 24", FISHER, "paired_ttest", _sleep,
         {"dv1": "drug2", "dv2": "drug1"},
         {"mean difference": ("1.58", metric("Paired Samples Test", "Mean difference")),
          "t": ("4.06", metric("Paired Samples Test", "t")),
          "df": ("9", metric("Paired Samples Test", "df"))}),
    Case("Wilcoxon signed-rank test (Hamilton depression scale)", "Section 3.1", HW, "wilcoxon_paired",
         _hamilton, {"dv1": "first", "dv2": "second", "tails": "greater"},
         {"T+": ("40", metric("Wilcoxon Signed-Rank Test (paired)", "W")),
          "exact one-sided P": ("0.020", metric("Wilcoxon Signed-Rank Test (paired)", "p-value"))}),
    Case("Wilcoxon rank-sum / Mann–Whitney test", "Section 4.1", HW, "mann_whitney", _ranksum,
         {"dv": "value", "group": "group", "tails": "greater"},
         {"U": ("35", metric("Mann-Whitney U Test", "U")),
          "exact one-sided P": ("0.127", metric("Mann-Whitney U Test", "p-value"))},
         note="The book's W = 30 is the rank sum of the second sample; U = n₁n₂ + n₂(n₂ + 1)/2 − W = 50 + 15 − 30 = 35."),
    Case("Kendall's tau", "Section 8.1", HW, "kendall_tau_b", _kendall, {"x_col": "x", "y_col": "y"},
         {"tau": ("0.444", metric("Kendall's Tau-b", "τ-b (Kendall)"))},
         note="The book's K = 16 concordant minus discordant pairs of 36; τ = 16/36."),
    Case("McNemar's test (presidential approval, two surveys)", "Section 8.1", AGRESTI, "mcnemar_test", _approval,
         {"col1": "first", "col2": "second", "correction": "no"},
         {"z": ("4.17", _mcnemar_z)},
         note="Agresti's z = (n12 − n21)/√(n12 + n21), the square root of the uncorrected McNemar χ²."),
    Case("Fleiss' kappa (psychiatric diagnoses, 6 raters)", "Table 1", FLEISS, "fleiss_kappa", _fleiss_diagnoses,
         {"variables": [f"rater{i}" for i in range(1, 7)]},
         {"kappa": ("0.430", metric("Fleiss' Kappa", "κ"))}),
    *[Case(f"Krippendorff's alpha, {lvl.lower()} (reliability data with missing values)", "Krippendorff 2011",
           KRIPPENDORFF, "krippendorff_alpha", _krippendorff, {"variables": ["A", "B", "C", "D"], "level": lvl},
           {"alpha": (val, metric("Krippendorff's Alpha", "α"))})
      for lvl, val in (("Nominal", "0.743"), ("Ordinal", "0.815"), ("Interval", "0.849"))],
    Case("Chi-square goodness of fit (Mendel's peas, 9:3:3:1)", "Mendel 1866", MENDEL, "chi_square_gof", _peas,
         {"dv": "phenotype",
          "expected": "round yellow=9, wrinkled yellow=3, round green=3, wrinkled green=1"},
         {"chi-square": ("0.47", metric("Test Result", "χ²")), "df": ("3", metric("Test Result", "df"))},
         note="Counts 315 round yellow, 101 wrinkled yellow, 108 round green, 32 wrinkled green."),
]
