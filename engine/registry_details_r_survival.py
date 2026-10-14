"""Rich detail pages for the R-backed survival & clinical-prediction analyses.

Merged into ``REGISTRY_DETAILS`` from ``registry_details.py``. Kept separate so
the R survival/clinical family (previously absent from the Test Catalog) has a
single home alongside ``registry_details_r`` (Reporting / Mixed / Psychometrics
/ Causal). Fields mirror the other detail entries; entries reachable from the
Finder also carry the wizard criteria keys.
"""

from __future__ import annotations

R_SURVIVAL_DETAILS: dict[str, dict] = {
    "r_cox_assumptions": {
        "name": "Cox PH Assumptions (Schoenfeld)",
        "test_id": "r_cox_assumptions",
        "objective": "Survival Analysis",
        "dependent_var": "Time-to-event",
        "independent_var": ["Categorical", "Continuous", "Multiple Continuous"],
        "explanation": (
            "Tests the proportional-hazards assumption of a Cox model via "
            "**Schoenfeld residuals** (`survival::cox.zph`). A non-significant "
            "test per covariate (and globally) supports proportional hazards."
        ),
        "formula": (
            "Schoenfeld residual $r_{ij} = x_{ij} - \\hat{E}[x_i \\mid R_j]$; "
            "correlation with (transformed) time is tested by $\\chi^2$."
        ),
        "decision_rules": (
            "- $p > 0.05$: proportional hazards tenable.\n"
            "- A significant covariate suggests a time-varying effect — model it "
            "or stratify."
        ),
        "core_assumptions": "Cox model fitted; events are independent; the PH assumption itself is what is being checked.",
        "interpretation": "A flat Schoenfeld trend supports PH; a systematic trend means the hazard ratio changes over time.",
        "example": "Verifying PH before reporting a hazard ratio for treatment.",
        "realworld_apps": "Every Cox regression should be accompanied by this check.",
    },
    "r_cox_time_varying": {
        "name": "Cox Model with Time-Varying Covariates",
        "test_id": "r_cox_time_varying",
        "objective": "Survival Analysis",
        "dependent_var": "Time-to-event",
        "independent_var": ["Continuous", "Multiple Continuous"],
        "explanation": (
            "Fits a Cox model whose covariate effect changes with follow-up time "
            "(`survival::coxph` with a `tt()` term). Use it when proportional "
            "hazards fails for a predictor."
        ),
        "formula": "$$ h(t \\mid x) = h_0(t)\\,\\exp\\!\\big(\\beta x + \\theta\\, x\\,g(t)\\big) $$",
        "decision_rules": (
            "- A significant $\\theta$ indicates the effect varies with time.\n"
            "- Report the effect at clinically meaningful times, not a single HR."
        ),
        "core_assumptions": "Correct functional form $g(t)$; independent censoring.",
        "interpretation": "The hazard ratio is a function of time; describe its trajectory.",
        "example": "A treatment effect that is strong early and wanes over follow-up.",
        "realworld_apps": "Immunotherapy and surgical trials with non-proportional hazards.",
    },
    "r_cox_frailty": {
        "name": "Cox Frailty Model",
        "test_id": "r_cox_frailty",
        "objective": "Survival Analysis",
        "dependent_var": "Time-to-event",
        "independent_var": ["Categorical", "Multiple Continuous"],
        "explanation": (
            "Cox model with a random (frailty) term for clustered or unobserved "
            "heterogeneity (`survival::coxph(..., frailty(...))`), e.g. centre or "
            "family effects."
        ),
        "formula": "$$ h(t \\mid x, z) = h_0(t)\\, z\\, \\exp(\\beta x), \\quad z \\sim \\text{Gamma}(1/\\theta, 1/\\theta) $$",
        "decision_rules": (
            "- A frailty variance distinguishable from 0 indicates clustering.\n"
            "- Ignoring it can bias standard errors."
        ),
        "core_assumptions": "Clusters identified; frailty distribution (usually Gamma) adequate.",
        "interpretation": "Report the frailty variance (heterogeneity) alongside fixed-effect HRs.",
        "example": "Multi-centre trial where event rates differ by centre.",
        "realworld_apps": "Multi-centre trials, family/geographic clustering, recurrent events.",
    },
    "r_finegray": {
        "name": "Fine-Gray Competing-Risks Regression",
        "test_id": "r_finegray",
        "objective": "Survival Analysis",
        "dependent_var": "Time-to-event",
        "independent_var": ["Categorical", "Multiple Continuous"],
        "explanation": (
            "Models the **subdistribution hazard** for a cause of interest in the "
            "presence of competing risks (`cmprsk::crr`). Coefficients map directly "
            "to the cumulative incidence function."
        ),
        "formula": "$$ \\bar{h}_k(t \\mid x) = -\\frac{d}{dt}\\log\\{1 - F_k(t \\mid x)\\} = \\bar{h}_{k0}(t)\\,e^{\\beta' x} $$",
        "decision_rules": (
            "- Use for **etiologic** questions about the cumulative incidence.\n"
            "- A subdistribution HR > 1 raises the cause-specific cumulative incidence."
        ),
        "core_assumptions": "Competing events correctly classified; independent censoring.",
        "interpretation": "Report subdistribution hazard ratios with the cumulative-incidence curves.",
        "example": "Risk of cancer death when non-cancer death competes.",
        "realworld_apps": "Oncology, transplant, geriatrics — any competing endpoint.",
    },
    "r_cause_specific": {
        "name": "Cause-Specific Hazard Model",
        "test_id": "r_cause_specific",
        "objective": "Survival Analysis",
        "dependent_var": "Time-to-event",
        "independent_var": ["Categorical", "Multiple Continuous"],
        "explanation": (
            "Fits a Cox model for one cause treating competing events as censored "
            "(`survival::coxph` on the cause-specific event). Answers **etiologic** "
            "questions about the hazard of the cause."
        ),
        "formula": "$$ h_k(t \\mid x) = h_{k0}(t)\\,e^{\\beta_k' x} $$",
        "decision_rules": (
            "- Use for mechanisms (how a covariate acts on the cause hazard).\n"
            "- Do **not** read cause-specific HRs as effects on absolute risk."
        ),
        "core_assumptions": "Competing events classified; independent censoring.",
        "interpretation": "Cause-specific HRs describe the instantaneous hazard of that cause among those still at risk.",
        "example": "Effect of a biomarker on the hazard of relapse, ignoring death.",
        "realworld_apps": "Etiologic analysis in competing-risks settings.",
    },
    "r_rmst": {
        "name": "Restricted Mean Survival Time",
        "test_id": "r_rmst",
        "objective": "Survival Analysis",
        "dependent_var": "Time-to-event",
        "independent_var": ["Categorical"],
        "explanation": (
            "Estimates the **area under the survival curve up to a horizon τ** and "
            "the difference between groups (`survRM2::rmst2`) — interpretable when "
            "proportional hazards fails."
        ),
        "formula": "$$ \\text{RMST}(\\tau) = \\int_0^{\\tau} S(t)\\,dt $$",
        "decision_rules": (
            "- A positive RMST difference favours the group with longer mean survival "
            "to τ.\n"
            "- Choose τ a priori and before the smallest observed follow-up."
        ),
        "core_assumptions": "Independent censoring; τ within the follow-up range.",
        "interpretation": "Report RMST per group and the difference (with CI) at τ in time units.",
        "example": "Mean months of life gained within 5 years under a new therapy.",
        "realworld_apps": "Oncology/device trials with crossing or waning effects.",
    },
    "r_aft": {
        "name": "Accelerated Failure Time Model",
        "test_id": "r_aft",
        "objective": "Survival Analysis",
        "dependent_var": "Time-to-event",
        "independent_var": ["Categorical", "Multiple Continuous"],
        "explanation": (
            "Parametric survival regression modelling **log-time** "
            "(`survival::survreg`), giving time ratios rather than hazard ratios. "
            "Supports Weibull, exponential, log-normal and log-logistic baselines."
        ),
        "formula": "$$ \\log T = \\beta' x + \\sigma\\, \\epsilon $$",
        "decision_rules": (
            "- $\\exp(\\beta)$ is a **time ratio**: > 1 means longer survival.\n"
            "- Compare AIC across baselines to choose the distribution."
        ),
        "core_assumptions": "Correct baseline distribution; independent censoring.",
        "interpretation": "Report time ratios with CIs; they are directly interpretable as survival-time multipliers.",
        "example": "A covariate that extends median survival by 20%.",
        "realworld_apps": "Engineering reliability, oncology, health economics.",
    },
    "r_tdroc": {
        "name": "Time-Dependent ROC / AUC",
        "test_id": "r_tdroc",
        "objective": "Survival Analysis",
        "dependent_var": "Time-to-event",
        "independent_var": ["Continuous", "Multiple Continuous"],
        "explanation": (
            "Discrimination of a marker for an event occurring by time *t* "
            "(`timeROC::timeROC`), handling censoring. Produces AUC(t) curves and "
            "an integrated AUC."
        ),
        "formula": "$$ \\text{AUC}(t) = P\\big(\\hat{M}_i > \\hat{M}_j \\mid T_i \\le t < T_j\\big) $$",
        "decision_rules": (
            "- AUC(t) 0.5 = no discrimination; > 0.7 is useful.\n"
            "- Report AUC at clinically relevant horizons, not one arbitrary time."
        ),
        "core_assumptions": "Independent censoring; a monotone marker-risk relationship.",
        "interpretation": "Higher AUC(t) means the marker separates cases by time t.",
        "example": "Biomarker discrimination of 5-year mortality.",
        "realworld_apps": "Prognostic biomarker evaluation.",
    },
    "r_survival_curves": {
        "name": "Kaplan-Meier Curves (with risk tables)",
        "test_id": "r_survival_curves",
        "objective": "Survival Analysis",
        "dependent_var": "Time-to-event",
        "independent_var": ["Categorical"],
        "explanation": (
            "Publication-ready Kaplan-Meier survival curves with confidence bands "
            "and numbers-at-risk tables (`survminer::ggsurvplot`), optionally with "
            "a log-rank p-value."
        ),
        "formula": "$$ \\hat{S}(t) = \\prod_{t_i \\le t}\\left(1 - \\frac{d_i}{n_i}\\right) $$",
        "decision_rules": (
            "- Non-overlapping confidence bands indicate a group difference.\n"
            "- Read the risk table to judge how far the curves are reliable."
        ),
        "core_assumptions": "Independent censoring; censoring non-informative.",
        "interpretation": "The curve estimates the probability of surviving beyond each time; medians are read where S(t) = 0.5.",
        "example": "Overall-survival curves by treatment arm.",
        "realworld_apps": "Every time-to-event clinical report.",
    },
    "r_prediction_validate": {
        "name": "Prediction Model Validation",
        "test_id": "r_prediction_validate",
        "objective": "Prediction",
        "dependent_var": ["Binary/Dichotomous", "Time-to-event"],
        "independent_var": "Multiple Continuous",
        "explanation": (
            "Internal validation of a clinical prediction model via bootstrap "
            "**optimism correction** (`rms::validate`), reporting corrected "
            "discrimination (C/AUC) and calibration slope."
        ),
        "formula": "Optimism $= \\frac{1}{B}\\sum_b \\big(\\text{App}_b - \\text{Test}_b\\big)$; corrected $= \\text{App} - \\text{optimism}$.",
        "decision_rules": (
            "- A calibration slope near 1 and C-statistic > 0.7 indicate good performance.\n"
            "- Large optimism means overfitting."
        ),
        "core_assumptions": "Adequate events per variable; representative sample.",
        "interpretation": "Report the optimism-corrected C-statistic and calibration slope, not the apparent values.",
        "example": "Validating a risk score before external use.",
        "realworld_apps": "Clinical risk-model development.",
    },
    "r_prediction_calibration": {
        "name": "Prediction Model Calibration",
        "test_id": "r_prediction_calibration",
        "objective": "Prediction",
        "dependent_var": ["Binary/Dichotomous", "Time-to-event"],
        "independent_var": "Multiple Continuous",
        "explanation": (
            "Assesses agreement between predicted and observed risk "
            "(`rms::calibrate`): calibration curve, intercept, slope and "
            "Brier/Spiegelhalter scores."
        ),
        "formula": "Calibration model: $\\text{logit}\\,P(y=1) = \\alpha + \\beta\\,\\text{logit}(\\hat{p})$.",
        "decision_rules": (
            "- Intercept ≈ 0 and slope ≈ 1 indicate perfect calibration.\n"
            "- Slope < 1 signals overfitting; intercept ≠ 0 signals miscalibration."
        ),
        "core_assumptions": "Predictions on the probability (risk) scale; representative sample.",
        "interpretation": "The calibration curve should track the 45° line; report intercept, slope and Brier score.",
        "example": "Checking a sepsis risk score predicts the observed event rate.",
        "realworld_apps": "Any deployed risk model.",
    },
    "r_decision_curve": {
        "name": "Decision Curve Analysis",
        "test_id": "r_decision_curve",
        "objective": "Diagnostic Accuracy",
        "dependent_var": "Binary/Dichotomous",
        "independent_var": "Multiple Continuous",
        "explanation": (
            "Computes **net benefit** across threshold probabilities for competing "
            "strategies (`dcurves::dca`) — the clinically useful way to compare "
            "prediction models."
        ),
        "formula": "$$ \\text{NB} = \\frac{TP}{N} - \\frac{FP}{N}\\cdot\\frac{p_t}{1-p_t} $$",
        "decision_rules": (
            "- A model is useful where its net-benefit curve exceeds 'treat all' and "
            "'treat none'.\n"
            "- The widest threshold range of superiority wins."
        ),
        "core_assumptions": "Predicted probabilities available; thresholds clinically meaningful.",
        "interpretation": "Read net benefit at the decision thresholds relevant to practice.",
        "example": "Choosing between two risk models for referral decisions.",
        "realworld_apps": "Guideline and screening-policy decisions.",
    },
    "r_penalized_cox": {
        "name": "Penalized Cox Regression (lasso/ridge)",
        "test_id": "r_penalized_cox",
        "objective": "Survival Analysis",
        "dependent_var": "Time-to-event",
        "independent_var": "Multiple Continuous",
        "explanation": (
            "Fits a penalized Cox model (`glmnet::glmnet` with `family='cox'`) for "
            "high-dimensional or collinear predictors, with cross-validated "
            "penalty selection and a coefficient path."
        ),
        "formula": "$$ \\hat\\beta = \\arg\\min_\\beta\\; \\Big\\{-\\ell(\\beta) + \\lambda\\big[\\alpha\\|\\beta\\|_1 + \\tfrac{1-\\alpha}{2}\\|\\beta\\|_2^2\\big]\\Big\\} $$",
        "decision_rules": (
            "- Choose λ by cross-validated partial likelihood.\n"
            "- α = 1 lasso (selection), α = 0 ridge (shrinkage), between = elastic net."
        ),
        "core_assumptions": "Predictors standardised; independent censoring.",
        "interpretation": "Report the selected model and the CV partial-likelihood curve; interpret non-zero coefficients.",
        "example": "Building a prognostic signature from many genes.",
        "realworld_apps": "Omics prognostic modelling, high-dimensional registries.",
    },
    "r_roc_compare": {
        "name": "ROC Comparison & Partial AUC",
        "test_id": "r_roc_compare",
        "objective": "Diagnostic Accuracy",
        "dependent_var": "Binary/Dichotomous",
        "independent_var": "Multiple Continuous",
        "explanation": (
            "Compares the AUCs of two markers on the same subjects with the "
            "**DeLong** test and reports the **partial AUC** over a clinical FPR "
            "range (`pROC`)."
        ),
        "formula": "$$ z = \\frac{A_1 - A_2}{\\sqrt{\\text{Var}(A_1 - A_2)}} $$",
        "decision_rules": (
            "- A significant DeLong p indicates different discrimination.\n"
            "- Partial AUC summarises only the clinically relevant FPR region."
        ),
        "core_assumptions": "Paired marker measurements; independent subjects.",
        "interpretation": "Report both AUCs with CIs, the difference, and the DeLong p-value.",
        "example": "Showing a new biomarker outperforms an established one.",
        "realworld_apps": "Diagnostic-marker head-to-head studies.",
    },
}
