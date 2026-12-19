# Hotelling T² and MEWMA

> **Level:** Advanced · **Time:** 10–15 min ·
> **Datasets:** `spc_multivariate` ·
> **Manual links:** [Quality control and design of experiments — Multivariate SPC](../../manual/19-quality-control-and-doe.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Monitor three correlated measurements jointly with a Hotelling T² chart, read its out-of-control signals, and see what the multivariate EWMA (MEWMA) chart adds.

## Steps

1. On **Data**, choose **spc_multivariate** (80 observations; `observation`, `length`, `width`, `thickness`).
2. Open **Analyze → Quality & SPC → Hotelling T² Control Chart**. Set **Measured variables (2+)** = `length`, `width`, `thickness`; leave **Baseline observations (m)** blank (all rows are the baseline; or enter a Phase I count) and **Alpha** = 0.05. Run. Read the **Hotelling T² chart** table (variables, observations, baseline, UCL for baseline points, out-of-control count) and the message.
3. Notice that the T² chart uses the covariance structure among the variables; compare with univariate charts that would ignore the correlations.
4. The **Multivariate EWMA (MEWMA) Chart** (same **Measured variables (2+)**, **Smoothing λ** = 0.1) is the multivariate counterpart of EWMA: it smooths the vector of measurements over time, so it reacts faster than T² to small sustained shifts. Run it. Its control limit is found by simulating in-control samples of the same size; the run is seeded, so the numbers repeat.

## What you should see

- **Hotelling T²** (3 variables, 80 observations, baseline 80): **UCL, baseline points (Phase I, beta) = 7.5764**; **1 observation out of control: observation 7**. Footnote: baseline points are judged against the beta limit (Tracy, Young & Mason 1992); later points against the F limit. With the baseline left blank every point is a baseline point, so the F-limit row reads “— (no later points)”.
- **MEWMA** (λ = 0.1, 3 variables, 80 observations): **First MEV = 5.8246**, **Largest MEV = 7.8710**, **UCL (simulated) = 12.355** from 2000 simulations with **Seed** 20261009; **0 observations out of control**. The footnote says the observations are centred on the sample mean and scaled by the sample covariance (Phase I). MEWMA flags no point here, while T² flags observation 7: a single unusual point is diluted by the smoothing, which is built for small sustained shifts.
- Multivariate charts detect shifts in the joint mean vector; a process can look in-control on each univariate chart yet be out of control multivariately (or vice versa).

## Common pitfalls

- Assuming you must standardise variables with very different scales first: T² uses the covariance matrix, so it is scale-free, but a near-singular covariance (highly collinear variables) makes it unstable.
- Using a Phase I baseline with too few observations for the number of variables, or ignoring the beta (baseline points) versus F (later points) limit distinction.
- Reading a single flagged point as proof of a special cause: with 80 points and α = .05, an occasional false alarm is expected even when the process is stable. Check the measurement record for that observation first.

## Next steps

- [Xbar-R and I-MR control charts](xbar-r-imr.md)
- [SPC and process capability](../../course/lab26-spc-and-capability.md)
