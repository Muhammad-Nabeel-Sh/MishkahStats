# Bayesian regression and all-subsets comparison

> **Level:** Core · **Time:** 10–15 min ·
> **Datasets:** `mtcars` ·
> **Manual links:** [Bayesian analysis](../../manual/27-bayesian-analysis.md) · [Building regression models](../../manual/11-model-builder.md)

## Goal

Fit a Bayesian linear regression for `mpg` on `wt` and `hp`, read posterior medians/credible intervals and BF₁₀, then compare all predictor subsets.

## Steps

1. On **Data**, choose **mtcars**. Open **Analyze**, expand **Bayesian** and choose **Bayesian Linear Regression** (or search “Bayesian”).
2. Set **Outcome** = `mpg`, **Predictors** = `wt`, `hp`. Leave **Posterior draws** at 10000 and run. Read the **Bayes factor** table (BF₁₀, BF₀₁, Jeffreys label) and the **Posterior summary (95% credible interval)** table (mean, median, 2.5% and 97.5% for each coefficient).
3. Open **Analyze → Bayesian → Bayesian All-Subsets Regression** with **Outcome** = `mpg`, **Predictors** = `wt`, `hp`, `disp` (or `wt`, `hp`, `qsec`). Run. Read **Predictor subsets ranked by Bayes factor**: each subset's BF₁₀ against the intercept-only model and its “vs best” ratio. There are no inclusion probabilities.
4. Compare the top model's BF₁₀ with the single fitted model. The regression dialogs have no prior setting; the only option is the number of posterior draws.

## What you should see

- Bayesian regression `mpg ~ wt + hp` (32 cars): **BF₁₀ ≈ 7.89×10⁸** (labelled extreme evidence against the intercept-only model), BF₀₁ ≈ 1.27×10⁻⁹. Posterior median for `wt` is about **−3.79** (95% credible interval about −5.07 to −2.48) and for `hp` about **−0.031** (about −0.049 to −0.012). Both intervals exclude 0; heavier and more powerful cars have lower mpg. The posterior values come from random draws, so the last digits differ between runs; the Bayes factor is stable.
- Posterior medians are Bayes estimates; 95% CrI means 95% posterior probability the coefficient lies in that interval under the model/prior (not repeated-sampling coverage).
- All-subsets with `wt`, `hp`, `disp` compares 7 models. The best is `wt + hp` (BF₁₀ 7.89×10⁸), then `wt + hp + disp` (1.12×10⁸, 0.14 of the best), `wt` (4.57×10⁷), `wt + disp`, `disp`, `hp + disp` and `hp` (5.70×10⁴). With `wt`, `hp`, `qsec` the best is again `wt + hp`, and `wt + qsec` is close behind (7.66×10⁸, 0.97 of the best), so the data barely distinguish those two.
- BF₁₀ depends on the default prior (fixed in these dialogs); results are not identical to p-values, and the Bayes factor for a weak model can favour the null.

## Common pitfalls

- Reading a 95% credible interval as a frequentist CI or p-value; interpret as posterior probability given data/prior.
- Ignoring prior sensitivity and sampling noise; raise **Posterior draws** to steady the credible intervals, and check the prior with the Bayesian t-test, which has a prior scale option.
- Including many correlated predictors in all-subsets and interpreting model probabilities as causal variable selection; check collinearity and theory.

## Next steps

- [Prior sensitivity: changing `rscale`](prior-sensitivity-rscale.md)
- [Bayesian thinking and Bayes factors](../../course/lab22-bayesian-analysis.md)
