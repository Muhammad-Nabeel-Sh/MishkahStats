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
  2007), Table 2.3 / Section 2.2-2.3: myocardial infarction by aspirin or placebo.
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
]
