# Cox regression + proportional hazards

> **Level:** Core · **Time:** 10–15 min ·
> **Datasets:** `lung` ·
> **Manual links:** [Clinical, diagnostic and survival analysis](../../manual/14-clinical-and-diagnostic-analysis.md) · [Interpreting statistics — Hazard ratios](../../manual/13-interpreting-statistics.md)

## Goal

Fit a Cox model for lung-cancer survival, interpret hazard ratios for sex and age, and check proportional hazards with Schoenfeld residuals.

## Steps

1. On **Data**, choose **lung** (228 patients; `time` days, `status` 1=censored, 2=death; 165 deaths). Open **Analyze → Advanced / Specialized → Survival Analysis → Survival Models (Cox Regression, Kaplan–Meier)**.
2. Set **Time to event or censoring (exit time)** = `time`, **Event status** = `status`, **Factors (categorical)** = `sex`, **Covariates (numeric)** = `age`. Set the option **Value of status meaning the event happened** to `2` (left blank it defaults to the last value in sort order, which is also 2 here). Run.
3. Read **Hazard Ratios** (B, hazard ratio, 95% CI, p), **Tests of Model Effects**, **Model Fit** (likelihood-ratio χ², Concordance (C)), **Proportional Hazards Check (Schoenfeld Residuals)** and the **Kaplan–Meier Summary**.
4. Optional: remove `age` to get the unadjusted sex hazard ratio and compare; the PH check reruns with every model, and **Cox PH Assumptions (Schoenfeld)** (under **Survival Analysis**) is a separate page for it.

## What you should see

- Model: 165 events in 228 observations; LR χ²(2) = **14.12, p = .00086**; concordance C = **.603**.
- Hazard ratios: `sex` (2=female vs 1=male) **HR = 0.599 (95% CI 0.431–0.831), p = .0022** (likelihood-ratio test p = .0017) — women's death hazard at any time is about **40% lower** than men's, adjusted for age. `age` HR **1.017 (0.999–1.036), p = .065** (not significant at .05).
- Unadjusted sex-only model: HR ≈ **0.588 (95% CI 0.424–0.816), p = .0015**. The Kaplan–Meier Summary shows median survival of 270 days for men and 426 for women, and the unadjusted log-rank test gives χ²(1) = 10.33, p = .001.
- Schoenfeld PH check: `sex` χ²(1)=2.608, p=.106; `age` χ²(1)=0.209, p=.647; **global χ²(2)=2.771, p=.250** — no evidence against proportional hazards at α=.05. Still inspect survival curves; p-values are low-powered.
- The event coding matters: status=2 is death, status=1 is censored; setting the wrong event value changes the analysis.

## Common pitfalls

- Forgetting to set the event value (`2`) when the status variable is coded 1/2, so you model the wrong event/censoring.
- Reading HR as a risk ratio: HR compares instantaneous hazards over follow-up, not cumulative risk.
- Checking PH only with a p-value; also inspect log(-log) survival curves and clinical plausibility.

## Next steps

- [Competing risks](competing-risks.md)
- [Survival analysis](../../course/lab3-survival.md)
