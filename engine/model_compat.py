"""Compatibility mode for the model builder: another package's defaults.

Choosing "SPSS", "SAS", "Stata" or "R" sets the dialog's options to that package's
defaults for the matching procedure, before the analysis runs, and the output
says which settings were changed and which of the package's conventions are not
available here. The user's own choices for every other option are kept.

The procedures matched are: SPSS UNIANOVA, GENLIN, MIXED, GENLINMIXED and COXREG;
SAS PROC GLM, GENMOD, MIXED, GLIMMIX and PHREG; Stata anova/regress, glm, mixed,
melogit, xtgee and stcox; R's lm/anova, glm, lmerTest, glmer, geepack and coxph.
"""

from __future__ import annotations

from typing import Any, Callable

from results import info

SYSTEMS = {"app": "Statistics Desktop (recommended settings)", "spss": "SPSS", "sas": "SAS", "stata": "Stata",
           "r": "R"}

OPTION = {"name": "compat", "label": "Use the defaults of", "kind": "select", "default": "app",
          "options": [{"value": k, "label": v} for k, v in SYSTEMS.items()]}

_LAST = "treatment_last"
_FIRST = "treatment"

# dialog -> system -> (option overrides, conventions not available here)
PRESETS: dict[str, dict[str, tuple[dict[str, Any], list[str]]]] = {
    "linear": {
        "spss": ({"ss_type": "3", "contrast": _LAST, "levene_center": "mean"},
                 ["SPSS's parameter estimates set the last level of each factor to zero, as here."]),
        "sas": ({"ss_type": "3", "contrast": _LAST},
                ["PROC GLM also prints Type I sums of squares; choose Type I to see them."]),
        "stata": ({"ss_type": "3", "contrast": _FIRST, "levene_center": "mean"},
                  ["Stata's anova reports partial sums of squares, which equal Type III here when no cell is empty."]),
        "r": ({"ss_type": "1", "contrast": _FIRST}, ["R's anova() gives sequential (Type I) sums of squares."]),
    },
    "glm": {
        "spss": ({"ss_type": "3", "test": "Wald", "ci_method": "wald", "contrast": _LAST}, []),
        "sas": ({"ss_type": "3", "test": "LR", "ci_method": "wald", "contrast": _LAST},
                ["PROC GENMOD gives Type 3 tests only with the TYPE3 option; they are likelihood-ratio tests. "
                 "PROC LOGISTIC models the probability of the lower-ordered response unless EVENT= or DESCENDING "
                 "is given, which flips the signs; this model, like GENMOD's with DESCENDING, models the "
                 "higher-ordered value."]),
        "stata": ({"ss_type": "3", "test": "Wald", "ci_method": "wald", "contrast": _FIRST},
                  ["Stata's term tests (testparm, contrast) are Wald tests."]),
        "r": ({"ss_type": "1", "test": "LR", "ci_method": "profile", "contrast": _FIRST},
              ["R's anova(fit, test = \"Chisq\") is sequential; confint() profiles the likelihood."]),
    },
    "mixed": {
        "spss": ({"method": "reml", "ddf": "satterthwaite", "ss_type": "3", "contrast": _LAST}, []),
        "sas": ({"method": "reml", "ddf": "satterthwaite", "ss_type": "3", "contrast": _LAST},
                ["PROC MIXED's default denominator df are the containment method, which is not available here; "
                 "Satterthwaite (DDFM=SATTERTH) is shown, and can differ from containment df in unbalanced designs."]),
        "stata": ({"method": "ml", "ddf": "asymptotic", "ss_type": "3", "contrast": _FIRST},
                  ["Stata's mixed fits by maximum likelihood and tests with z and χ² statistics by default."]),
        "r": ({"method": "reml", "ddf": "satterthwaite", "ss_type": "3", "contrast": _FIRST},
              ["As lmerTest's anova(): Type III with Satterthwaite df."]),
    },
    "glmm": {
        "spss": ({"ss_type": "3", "contrast": _LAST, "estimation": "laplace"},
                 ["GENLINMIXED estimates by penalized quasi-likelihood, which is not available here; the Laplace "
                  "approximation is shown and can differ, most with binary data and few observations per group."]),
        "sas": ({"ss_type": "3", "contrast": _LAST, "estimation": "laplace"},
                ["PROC GLIMMIX's default is pseudo-likelihood (RSPL), which is not available here; Laplace "
                 "(METHOD=LAPLACE) is shown."]),
        "stata": ({"ss_type": "3", "contrast": _FIRST, "estimation": "laplace"},
                  ["Stata's melogit integrates by adaptive quadrature with 7 points by default; choose adaptive "
                   "quadrature here for a model with one random intercept."]),
        "r": ({"ss_type": "2", "contrast": _FIRST, "estimation": "laplace"},
              ["As glmer() with car::Anova(): Laplace, Type II Wald χ²."]),
    },
    "gee": {
        "spss": ({"corstr": "independence", "std_err": "san.se", "contrast": _LAST}, []),
        "sas": ({"corstr": "independence", "std_err": "san.se", "contrast": _LAST},
                ["PROC GENMOD's Type 3 tests for GEE are generalized score tests, which are not available here; "
                 "robust Wald tests are shown."]),
        "stata": ({"corstr": "exchangeable", "std_err": "san.se", "contrast": _FIRST},
                  ["Stata's xtgee reports model-based SEs unless vce(robust) is given; robust SEs are shown, as in "
                   "xtgee, vce(robust)."]),
        "r": ({"corstr": "independence", "std_err": "san.se", "contrast": _FIRST}, ["As geepack's geeglm()."]),
    },
    "survival": {
        "spss": ({"ties": "breslow", "test": "Wald", "ss_type": "3", "contrast": _LAST}, []),
        "sas": ({"ties": "breslow", "test": "Wald", "ss_type": "3", "contrast": _LAST},
                ["PROC PHREG's Type 3 tests are Wald tests by default."]),
        "stata": ({"ties": "breslow", "test": "Wald", "ss_type": "3", "contrast": _FIRST}, []),
        "r": ({"ties": "efron", "test": "LR", "ss_type": "1", "contrast": _FIRST},
              ["As coxph() with anova(): Efron ties, sequential likelihood-ratio tests."]),
    },
}


def prepare(dialog: str, options: list[dict]) -> Callable[[dict], dict]:
    """Params hook: apply the chosen package's defaults and record what changed."""
    labels = {o["name"]: o for o in options}

    def shown(name: str, value: Any) -> str:
        o = labels.get(name) or {}
        for choice in o.get("options") or []:
            if str(choice.get("value")) == str(value):
                return f"{o.get('label', name)}: {choice.get('label')}"
        return f"{o.get('label', name)}: {value}"

    def apply(params: dict) -> dict:
        system = str(params.get("compat") or "app")
        if system == "app":
            return params
        if system not in PRESETS[dialog]:
            raise ValueError(f"unknown compatibility mode '{system}'")
        overrides, notes = PRESETS[dialog][system]
        out = dict(params)
        out.update(overrides)
        out["_compat"] = {"system": SYSTEMS[system], "set": [shown(k, v) for k, v in overrides.items()], "notes": notes}
        return out

    return apply


def note_block(params: dict) -> dict | None:
    c = params.get("_compat")
    if not c:
        return None
    text = f"**Defaults of {c['system']}.** Set: {'; '.join(c['set'])}."
    if c["notes"]:
        text += " " + " ".join(c["notes"])
    return info(text)
