# Adding a Bayes factor to a t-test

> **Level:** Core · **Time:** 5–10 min ·
> **Datasets:** `mtcars` ·
> **Manual links:** [Bayesian analysis](../../manual/27-bayesian-analysis.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Add JZS Bayes factors to the `mpg` by `am` t-test and interpret BF₁₀/BF₀₁ alongside the frequentist p-value.

## Steps

1. On **Data**, choose **mtcars** (n=32). Open **Analyze**, expand **Parametric** and choose **Student's t-test (Independent)**.
2. Set **Test variable** = `mpg`, **Grouping variable** = `am`. Tick **Bayesian: add Bayes factors (JZS default priors)**. Keep Alpha .05 and Alternative = Two-tailed, then run.
3. Below the classical results, read the **Bayes factor** table (BF₁₀, BF₀₁, a Jeffreys evidence label and the prior scale) and the **Posterior summary (95% credible interval)** table.
4. Compare with the frequentist Student's t = 4.106, df = 30, p < .001 in the Test Results table. To change the prior, use the separate **Bayesian t-test** (Analyze → Bayesian), see the prior sensitivity tutorial.

## What you should see

- Frequentist result: Student's t(30) = **4.106**, p = .0003, mean difference **7.245** (95% CI 3.64–10.85; the app compares group 1, manual, with group 0, automatic); Cohen's d **1.478**. Group means: 24.39 (n = 13) and 17.15 (n = 19).
- Bayesian JZS t-test: **BF₁₀ ≈ 86.58**, **BF₀₁ ≈ 0.0115**, prior scale 0.707. The data are about **87 times more likely** under the alternative than under the null; the app labels this **very strong evidence for H₁**. BF₁₀ and BF₀₁ are reciprocals (1/86.58 = .01155).
- The posterior summary shows the standardized effect (delta) median **1.30** with a 95% credible interval of **0.48 to 2.14**, and `beta (x - y)` **6.47** (2.68 to 10.17), in the same direction as the frequentist difference (manual minus automatic). It is computed from random draws, but the run is seeded (the **Random seed** row, 20261009 by default), so the numbers repeat; the table's **n** reads 13 + 19.
- Unlike a p-value, a Bayes factor can also quantify evidence for the null (BF₀₁ > 1).
- The default JZS prior is a Cauchy prior on the standardized effect size with scale r = 0.707; results change with the prior (see the prior sensitivity tutorial).

## Common pitfalls

- Reading BF₁₀ = 86.6 as an 86.6% probability that the alternative is true; it is a ratio of marginal likelihoods.
- Confusing BF₀₁ and BF₁₀ (reciprocals); state which direction you report.
- Treating a p-value and Bayes factor as interchangeable; they answer related but differently framed questions and depend on priors.

## Next steps

- [Bayesian regression and all-subsets comparison](bayesian-regression-subsets.md)
- [Prior sensitivity: changing `rscale`](prior-sensitivity-rscale.md)
