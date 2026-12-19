# Calibration and decision curves

> **Level:** Core · **Time:** 10–15 min ·
> **Datasets:** `heart_disease` ·
> **Manual links:** [Clinical, diagnostic and survival analysis — Prediction models](../../manual/14-clinical-and-diagnostic-analysis.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Fit a prediction model for heart disease, assess calibration and net benefit with calibration and decision curves, and recognise in-sample optimism.

## Steps

1. On **Data**, choose **heart_disease** (303 rows; `disease` 0=164, 1=139). Check predictors `age`, `sex`, `oldpeak`, `exang` have complete values.
2. Open **Analyze → Prediction & Accuracy → Clinical Prediction Models → Calibration Curve**. Set **Outcome (binary)** = `disease`, **Predictors** = `age`, `sex`, `oldpeak`, `exang`, **Model type** = Logistic, **Bootstrap resamples** = 100 (the default is 200). Run. Read the **Calibration (predicted vs observed)** table and, in its footnote, the **Mean absolute error (corrected)**.
3. Open **Analyze → Prediction & Accuracy → Clinical Prediction Models → Decision Curve Analysis** with the same outcome and predictors, **Outcome type** = Binary. Run. Read **Net benefit at selected thresholds** for Treat All, Treat None and the Prediction model.
4. Compare calibration error and net benefit at thresholds .05, .10, .20, .30, .50. Remember both are evaluated on the data used to fit the model.

## What you should see

- Calibration curve (10 predicted-risk rows; predictors age/sex/oldpeak/exang): predicted risk spans **0.042–0.897** and apparent observed risk **0.016–0.887** (both the same on every run). The bias-corrected column and the **mean absolute error (corrected)** come from a bootstrap with a fixed **Random seed** (20261009 by default; the footnote names it), so they repeat: with the default 200 resamples the bias-corrected values run from **0.0317** to **0.8763** and the corrected mean absolute error is **0.0142** (with 100 resamples: 0.0356 to 0.8750, error 0.0160). Another seed changes them slightly. Apparent calibration is good in this sample.
- Decision curve: net benefit model vs treat-all:
  - threshold .05: .4315 vs .4303
  - .10: .4030 vs .3986
  - .20: **.3556 vs .3234**
  - .30: **.3135 vs .2268**
  - .50: **.2244 vs −.0825**
  - treat-none = 0 at all thresholds. The model beats both defaults at every displayed threshold: narrowly at .05 and .10 (differences of about .001 and .004), by about .01 at .15 and clearly from .20 upward.
- Both calibration and net benefit are **in-sample/apparent**; bootstrap correction here is internal and still optimistic. External validation is needed before clinical use.
- AUC alone does not show calibration or clinical usefulness; curves answer those separate questions.

## Common pitfalls

- Thinking a high AUC guarantees good calibration or net benefit; check both curves.
- Treating the decision-curve result as proof of clinical utility without external validation, cost/benefit review and impact study.
- Reporting tiny net-benefit differences at low thresholds as meaningful; compare with CIs/uncertainty and clinical context.

## Next steps

- [ROC and optimal cut-off](roc-optimal-cutoff.md)
- [Diagnostic accuracy and clinical utility](../../course/lab17-diagnostic-accuracy.md)
