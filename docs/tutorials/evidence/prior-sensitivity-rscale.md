# Prior sensitivity: changing `rscale`

> **Level:** Core · **Time:** 5–10 min ·
> **Datasets:** `mtcars` ·
> **Manual links:** [Bayesian analysis — Priors and sensitivity](../../manual/27-bayesian-analysis.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Change the Cauchy prior scale (`rscale`) of a Bayesian t-test and see how BF₁₀ responds.

## Steps

1. On **Data**, choose **mtcars**. The Bayesian t-test needs the two groups in two separate columns, so open **Analyze → Data Preparation → Transform Variables → Compute New Variable** twice. First **New variable name** = `mpg_manual`, **Expression (SQL)** = `CASE WHEN am = 1 THEN mpg END`; then **New variable name** = `mpg_auto`, **Expression (SQL)** = `CASE WHEN am = 0 THEN mpg END`. Each new column is empty (missing) for the other group's cars.
2. Open **Analyze → Bayesian → Bayesian t-test**. Set **Sample 1** = `mpg_manual` and **Sample 2 (optional)** = `mpg_auto`. Leave **Paired samples** unticked, **Prior scale (rscale)** at 0.707 and **Posterior draws** at 10000. Run and record BF₁₀ and BF₀₁ from the **Bayes factor** table.
3. Run again with **Prior scale (rscale)** = `0.2`, `0.5`, `1`, `1.414` and `2`, recording BF₁₀ each time.
4. Optional: the Bayesian regression dialogs (**Bayesian Linear Regression**, **Bayesian All-Subsets Regression**) have no prior-scale field, so for those the prior cannot be changed; the Bayesian t-test is where this tutorial varies it.

## What you should see

- At the default rscale 0.707, BF₁₀ ≈ **86.58** (BF₀₁ ≈ 0.0115), the same value as the Bayesian option of the Student's t-test. The **Bayes factor** table also shows n = 13, which is the size of Sample 1 only.
- BF₁₀ at other prior scales: rscale 0.2 → **34.79**; 0.5 → **71.39**; 0.707 → **86.58**; 1 → **97.59**; 1.414 → **100.41**; 2 → **93.60**.
- So the evidence changes with the prior but stays above 30 (very strong) over this whole range: a narrow prior (0.2) lowers BF₁₀ because it puts little weight on large effects, while a wider prior helps up to about 1.4 here (the observed effect is large, d ≈ 1.5) and then BF₁₀ starts to fall as the prior spreads over unrealistically large effects. For a borderline effect the swings could be larger.
- Always report the prior and show that conclusions are robust (or not) across a reasonable range of `rscale`; default priors are conventions, not laws.

## Common pitfalls

- Tuning `rscale` until a desired BF appears: pre-specify priors or show sensitivity transparently.
- Assuming a Bayes factor is prior-free; it is a ratio of marginal likelihoods under a specific prior and model.
- Mixing up which column is Sample 1: BF₁₀ is the same either way for a two-sided test, but the sign of the posterior effect flips.

## Next steps

- [Adding a Bayes factor to a t-test](bayes-factor-t-test.md)
- [Bayesian thinking and Bayes factors](../../course/lab22-bayesian-analysis.md)
