# Reliability and survival for industrial data

> **Level:** Advanced · **Time:** 10–15 min ·
> **Datasets:** `bearing_life` ·
> **Manual links:** [Quality control and design of experiments — Reliability](../../manual/19-quality-control-and-doe.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Fit a Weibull life model to bearing failure times with right-censoring, compare distributions, read B10/B50 life and competing failure modes.

## Steps

1. On **Data**, choose **bearing_life** (60 units; `unit`, `hours`, `failed` 1=failure 0=censored, `mode` wear/fatigue/blank).
2. Open **Analyze → Advanced / Specialized → Reliability → Life Data Analysis (Weibull, lognormal; censoring; B10 life; warranty)**. (The search box on the Analyze page finds it by name.)
3. Set **Time to failure or censoring** = `hours`, **Failed (1) or censored (0); blank: all failed** = `failed`, **Failure mode (optional)** = `mode`. Keep **Distribution** = **Weibull**, **Percentiles (% failed)** = `10, 50` and **Alpha** = 0.05. Run. (The app may note that `mode` is blank for the 14 censored units; that is expected.)
4. Read **Distribution Comparison** (log-likelihood, AIC), **Weibull Parameters**, **Percentiles and Reliability** (B10/B50 with CIs), **Competing Failure Modes** and the probability plot.
5. Optional: rerun with Lognormal or Log-logistic, or enter a **Warranty period (optional)** and **Units in the field (optional)** to estimate expected warranty failures.

## What you should see

- Dataset: **46 failures, 14 right-censored**; mode counts fatigue 15, wear 31.
- Distribution comparison: **Weibull** log-likelihood −364.13, **AIC 732.26** (★ lowest); Log-logistic −364.44, AIC 732.87; Lognormal −366.62, AIC 737.24; Exponential −376.74, AIC 755.49. Weibull has the lowest AIC (AIC = −2 log L + 2k), with log-logistic close behind (a difference under about 2 is no real preference).
- **Weibull parameters**: scale η (characteristic life) **1251.17** (95% CI 1089.98–1436.21); shape β **2.095** (95% CI 1.633–2.689) — β>1 indicates increasing failure rate (wear-out).
- Percentiles: **B10 = 427.43 hours** (95% CI 316.29–577.61); **B50 = 1050.38 hours** (908.97–1213.79).
- **Competing Failure Modes** table (each mode is fitted with the other modes' failures treated as censored), showing the B10 life of each mode alone: **fatigue** 734.50 hours (15 failures); **wear** 513.33 hours (31 failures). Wear limits life more. The system survives only if every mode does, so system reliability is the product of the mode reliabilities. Right-censoring is handled by maximum likelihood.

## Common pitfalls

- Treating censored units as failures at their stop time (or dropping them): this biases the life estimates (treating them as failures at their stop time makes life look shorter; dropping them throws away information); include them with `failed = 0`.
- Selecting the distribution with the best-looking plot only; compare AIC and check fit/plausibility.
- Reading B10 as “10% of units will fail by 427 hours” without mentioning it is an estimate with uncertainty and model assumption; CIs are wide.

## Next steps

- [SPC and process capability](../../course/lab26-spc-and-capability.md)
- [Quality control and design of experiments](../../manual/19-quality-control-and-doe.md)
