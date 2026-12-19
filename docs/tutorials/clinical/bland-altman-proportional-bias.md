# Bland-Altman and proportional bias

> **Level:** Core · **Time:** 10–15 min ·
> **Datasets:** `lab_method_comparison` ·
> **Manual links:** [Agreement and psychometrics — Method comparison](../../manual/28-agreement-and-psychometrics.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Use Bland–Altman to compare a new method with a reference method and test whether the difference depends on the measurement magnitude.

## Steps

1. On **Data**, choose **lab_method_comparison** (160 rows: 80 samples × 2 replicates; `reference`, `new_method`). Open **Analyze → Data Preparation → Select Cases**, enter the **Condition** `replicate = 1` and apply it, so each sample is used once (the other rows stay in the dataset).
2. Open **Analyze → Reliability & Agreement → Reliability → Bland-Altman Analysis**. Set **Method 1** = `reference`, **Method 2** = `new_method`, **Alpha** = .05. Run. Read bias, bias 95% CI, SD of differences, upper/lower LoA with CIs, and points outside LoA.
3. Open **Analyze → Reliability & Agreement → Reliability → Bland–Altman Limits of Agreement (Proportional Bias)** (or search “Proportional Bias”) with **Method 1 (measurement)** = `reference`, **Method 2 (measurement)** = `new_method`. Run. In the **Bland–Altman limits of agreement** table read the regression slope of difference on average, the intercept, the slope p-value and the proportional-bias verdict.
4. Interpret the sign: difference = Method 1 − Method 2. For Passing–Bablok and Deming regression see **Analyze → Advanced / Specialized → Method Comparison Report (CLSI EP09: Bland–Altman, Passing–Bablok, Deming)**.

## What you should see

- With Select Cases `replicate = 1` (n = 80 pairs): **bias = −0.2784** (95% CI −0.3578 to −0.1990); SD differences = .3568; **upper LoA = 0.4209** (.2834 to .5584); **lower LoA = −0.9778** (−1.1153 to −0.8403); **5 / 80** points outside the limits.
- Proportional-bias regression (`difference ~ average`): slope = **0.0122**, intercept **−0.3559**, **p = .250** → **“Not detected”**; message: difference is constant across the range, classical LoA apply.
- Difference = reference − new_method, so the new method reads on average **0.278 higher** than the reference; swapping method order flips the bias sign.
- Whether ±LoA are acceptable depends on a pre-specified clinical/allowable total error, not on p-values. With all 160 pairs treated as independent, CIs are too narrow and results can change (see Lab 18); selecting `replicate = 1` avoids pseudoreplication.

## Common pitfalls

- Treating the 160 duplicate pairs as 160 independent samples: CIs too narrow and significance can change.
- Concluding interchangeability just because bias CI excludes 0 or because LoA are “small”: judge against an allowable-error limit set in advance.
- Ignoring proportional bias when the slope is significant; then use regression-based LoA/ratio scale.

## Next steps

- [Reference intervals CLSI EP28](reference-intervals-clsi.md)
- [Agreement and reliability](../../course/lab18-agreement-reliability.md)
