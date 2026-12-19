# Lab 17: Diagnostic accuracy and clinical utility

> **Level:** Core · **Time:** 60–75 min · **Datasets:** `asah_biomarkers`, `heart_disease` ·
> **Prerequisites:** Lab 12 recommended
> **Manual links:** [Clinical, diagnostic and survival analysis](../manual/14-clinical-and-diagnostic-analysis.md) ·
> [Interpreting statistics](../manual/13-interpreting-statistics.md)

## Learning goals

By the end of this lab, students should be able to:

- run a ROC/cut-off analysis for a continuous biomarker and choose an
  operating threshold;
- report sensitivity, specificity, likelihood ratios and predictive values
  with confidence intervals;
- explain why predictive values depend on prevalence and why threshold
  direction matters;
- evaluate calibration and clinical utility with calibration curves and
  decision-curve analysis.

## Before you start

You will use two bundled datasets:

1. **Aneurysmal subarachnoid haemorrhage biomarkers** (`asah_biomarkers`, 113
   patients): binary clinical `outcome` (Good/Poor) and biomarkers `s100b`,
   `ndka`; higher biomarker values suggest poorer outcome.
2. **UCI Heart Disease (Cleveland)** (`heart_disease`, 303 patients): binary
   `disease` (0/1) and clinical predictors including `age`, `sex`, `oldpeak`,
   `exang`, `thalach`.

## Part 1 — Threshold analysis for a biomarker (asah_biomarkers)

1. On **Data**, choose `asah_biomarkers`. In **Data View → Summary**, note
   the counts of `outcome` (Good vs Poor) and the distribution of `s100b`.
2. Open **Analyze** and find **ROC Criterion Analysis (cut-offs, likelihood
   ratios, predictive values)** (it sits under Advanced / Specialized; or search "ROC Criterion Analysis"
   in the Analyze search box).
   Set **True condition (two values)** = `outcome`, **Test result** = `s100b`.
   Leave **Value meaning diseased** blank (the app uses the last sorted
   category, Poor), **Positive when the result is** = Higher, **Prevalence**
   blank (uses the sample's), **Optimal cut-off by** = Youden index, and
   keep **Bootstrap resamples** at the default 1000. Run.
3. In the long **Criterion Values and Coordinates** table, find the row
   marked **★** (optimal criterion). Also read the **Optimal Criterion**
   table and the footnote.
4. Read the row at that cut-off for sensitivity, specificity, +LR, −LR, PPV
   and NPV.

**Questions.**

- What is the optimal `s100b` cut-off by Youden index? What are sensitivity
  and specificity at that cut-off?
- What are the positive and negative likelihood ratios, and PPV/NPV at the
  sample prevalence? What is the sample prevalence of Poor outcome?
- Interpret the positive LR using the rule-of-thumb "LR+ > 10 rules in,
  LR− < 0.1 rules out". What do these values tell you about `s100b` as a
  stand-alone test?
- If the same test were used in a clinic with a much lower prevalence of Poor
  outcome, what would happen to PPV and NPV? (Reason from Bayes' rule; set a
  lower **Prevalence** in the dialog to check.)

## Part 2 — ROC analysis in a second dataset (heart_disease)

1. Switch to `heart_disease` (Data → Browse datasets or **Choose dataset**).
   Check the counts of `disease` (0/1) and note there are no missing values
   in `age`, `sex`, `oldpeak`, `exang`, `thalach` (some other columns like
   `ca`/`thal` have missing text values, so keep them out for now).
2. Run **Analyze → Prediction & Accuracy → ROC Curve Analysis** with
   **Outcome (binary)** = `disease` and **Test score (continuous)** =
   `oldpeak`. Record AUC, its 95% CI, n and events.
3. Repeat with `thalach` as the test score. Why is the AUC below 0.5 for a
   clinically useful variable? Check the direction of the relationship
   (lower maximum heart rate in disease); how would you present the ROC for
   `thalach` correctly?

**Questions.**

- Report AUC, n and number of events for `oldpeak` predicting `disease`. Is
  discrimination poor, acceptable or excellent according to the footnote?
- What is the AUC for `thalach` as entered? Explain why a value below .5 can
  indicate that lower scores (not higher) are associated with disease.
- Could you infer calibration or clinical usefulness from the AUC alone? Why
  not?

## Part 3 — Calibration and decision curves (heart_disease)

1. Run **Analyze → Prediction & Accuracy → Calibration Curve** with
   **Outcome** = `disease`, **Predictors** = `age`, `sex`, `oldpeak`,
   `exang` and set **Bootstrap resamples** = 100 (or use the default 200 if your
   instructor asks). The bias-corrected column and the error are
   bootstrapped with a fixed **Random seed** (20261009 by default, named in
   the footnote), so they repeat. Read the
   predicted vs observed risk table and the **Mean absolute error (corrected)** in the
   footnote.
2. Run **Decision Curve Analysis** with the same outcome and predictors,
   **Outcome type** = binary. Read **Net benefit at selected thresholds**
   comparing **Treat All**, **Treat None** and **Prediction model**.
3. Note that both analyses are evaluated on the data used to fit the model;
   they are optimistic and need external validation before clinical use.

**Questions.**

- Report the observed vs predicted risks at the lowest and highest risk
  groups (from the table) and the bias-corrected mean absolute error.
- At which thresholds does the model have higher net benefit than both
  default strategies (treat all and treat none)? Give the numbers at
  threshold 0.20.
- Why is discriminant ability (AUC) alone insufficient for deciding whether
  to use a prediction model in practice?

## Discussion questions

- In Part 1, `s100b` has only moderate sensitivity and specificity. Would you
  recommend it as a stand-alone diagnostic test? What other information or
  combination might improve decisions?
- Suppose you wanted to use the heart-disease decision model in a new
  hospital with a different case mix. What validation steps would you plan
  (internal, temporal, external)? What could change calibration?
- Why do predictive values, net benefit and optimal cut-offs depend on
  prevalence/clinical context while sensitivity/specificity/LRs are less
  dependent on prevalence (but still spectrum-dependent)?

## Instructor notes and answers

**Answers.**

- `asah_biomarkers`: n = **113**; outcome counts **Good 72, Poor 41**
  (sample prevalence of Poor = **36.3%**); s100b has no missing values;
  mean s100b 0.162 (Good) vs 0.397 (Poor).
- ROC Criterion Analysis with `outcome` (text) and `s100b`, positive = Poor,
  higher values positive, Youden:
  - **Optimal criterion 0.22** (s100b ≥ 0.22 called positive); **Youden
    J = 0.4397**; sensitivity **63.4%** (95% CI ~46.9–77.9), specificity
    **80.6%** (69.5–88.9), at this cut-off: **+LR 3.26**, **−LR 0.454**;
    **PPV 65.0%**, **NPV 79.5%** at sample prevalence 36.3%.
  - At higher cut-offs, specificity rises and sensitivity falls (e.g., ≥0.30:
    Se 51.2%, Sp 83.3%). Lower cut-offs raise sensitivity, lower specificity.
  - LR+ 3.26 gives only small-to-moderate shifts in probability (not >10 rule
    in); LR− 0.454 is far from <0.1 rule out → `s100b` alone is not
    diagnostic; it may be useful combined with other information.
  - At lower prevalence, PPV falls and NPV rises for the same sensitivity/
    specificity/likelihood ratios; predictive values are prevalence-dependent
    (you can demonstrate by setting Prevalence, e.g., 0.10: PPV falls to
    26.6% and NPV rises to 95.2% at the same cut-off).
  - Common pitfall: **ROC Curve Analysis** on `outcome` (text) produces
    "Need at least 20 complete observations" because numeric coercion fails;
    use ROC Criterion Analysis for the text outcome (or recode outcome to
    0/1 first).
- `heart_disease`: n = 303; disease 0 = 164, 1 = 139 (45.9% events).
  - ROC Curve Analysis `disease` ~ `oldpeak`: **AUC 0.735** (SE 0.0288,
    95% DeLong CI 0.679 to 0.792; n 303, events 139) → acceptable discrimination (0.7–0.8). No missing values in these
    columns.
  - `thalach`: **AUC 0.255** when higher is treated as positive. Lower
    maximum heart rate is associated with disease, so the test's direction is
    reversed; the AUC should be read as **0.745** (1 − 0.255) after aligning
    direction (or reverse coding the predictor). Orientation matters; a
    below-0.5 AUC is not "negative discrimination" without checking direction.
  - Calibration Curve (outcome `disease`, predictors age/sex/oldpeak/exang,
    **Bootstrap resamples = 100**): predicted risk rises from **0.0415** to
    **0.8966** over ten rows; observed (apparent) risk from **0.0155** to
    **0.8870** (these two columns are the same every run). The
    bias-corrected column and the error come from a bootstrap that is not
    seeded, so they vary slightly between runs: expect roughly 0.03 in the
    first row and 0.875-0.88 in the last, and a **mean absolute error
    (corrected) of about 0.013-0.016** (three runs gave 0.0150, 0.0132 and
    0.0142). Calibration is good in this sample, but apparent and bootstrap
    estimates on the same data are optimistic.
  - Decision Curve Analysis (same predictors, binary outcome): net benefit at
    thresholds: model vs treat-all: 0.05 → .4315 vs .4303; 0.10 → .4030 vs
    .3986; 0.20 → **.3556 vs .3234**; 0.30 → **.3135 vs .2268**; 0.50 →
    **.2244 vs −.0825**; treat-none = 0 at all thresholds. The model has
    higher net benefit than both defaults at all displayed thresholds
    (narrowly at .05/.10, clearly from .15 upward). In-sample optimism
    applies; external validation needed.
- AUC measures ranking/discrimination only, not whether predicted
  probabilities match observed risks (calibration) or whether using the model
  improves clinical decisions (net benefit/decision curves), hence the
  additional analyses.

**Teaching notes.** Start with the conceptual difference between sensitivity
(among diseased), specificity (among non-diseased), PPV/NPV (among test
positive/negative) and prevalence dependence. The asah `outcome` text coding
is a useful practical lesson: always check the outcome coding/direction
before ROC. For the calibration and decision-curve commands, tell students
that the bias-corrected values and the error come from a seeded bootstrap:
they repeat with the same seed and resamples, and change a little with
another seed (more resamples smooths them).

**Extension.** Use **ROC Criterion Analysis** on `ndka` (the other biomarker)
and compare AUC/cut-offs with `s100b`; or use **ROC Comparison (DeLong)** on
heart_disease to compare `oldpeak` vs `age` (note direction of thalach).
Alternatively run **Optimal ROC Cut-off** and compare criteria (Youden vs Liu
vs cost). Or vary prevalence in ROC Criterion Analysis to fill a small table
of PPV/NPV at prevalences 5%, 20%, 36.3%.

**Checklist for marking.**

- [ ] Correct sample counts/prevalence and criterion table reading.
- [ ] Sensitivity, specificity, LRs, PPV/NPV at optimal cut-off correct;
      prevalence dependence explained.
- [ ] Heart-disease AUCs and orientation issue for thalach explained.
- [ ] Calibration error and decision-curve net benefit read and interpreted;
      optimism/external validation noted.
