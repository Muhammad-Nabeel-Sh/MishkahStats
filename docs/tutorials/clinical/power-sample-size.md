# Designing a simple clinical study: power and sample size

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** none (calculator only) ·
> **Manual links:** [Calculators and design tools — Power & Sample Size](../../manual/06-calculators-and-design-tools.md) · [Clinical, diagnostic and survival analysis](../../manual/14-clinical-and-diagnostic-analysis.md)

## Goal

Plan a two-group comparison with **Power & Sample Size**, get the required sample size for a moderate effect and 80% power, and adjust for dropout.

## Steps

1. Open **Power & Sample Size** (Calculators group).
2. Under **Test Type**, choose **Independent Two-Sample t-Test**. Set **Analysis Mode** = **A Priori (Find Sample Size)**.
3. Set **Cohen's d** = `0.5`, **Significance level (α)** = `0.05`, **Statistical power (1−β)** = `0.80`, **Alternative hypothesis** = Two-sided and **Allocation ratio n₂/n₁** = `1`. Press **Calculate**.
4. Read the **Results** panel: the **Summary** table (n₁, n₂, N), the **Sensitivity Analysis** table and the power curve.
5. In the **Study Adjustments** panel set **Expected dropout / attrition rate** = `0.10` and press **Calculate** again. Read the **Adjusted N** in the Summary table. Optionally **Save scenario** or **Copy protocol**.
6. Choose the **Survey Sample Size (Margin of Error)** test type if your study is a prevalence survey.

## What you should see

- Summary: **Independent t-test**, **n₁ = 64, n₂ = 64, N = 128**, Cohen's d = **0.5**, α = .05, **power = 0.80** (two-sided, equal allocation).
- Message: **Minimum detectable Cohen’s d: 0.4991** with N=128, α=.05, power 80%; sensitivity table shows e.g. 0.50× effect → N=506, 2.00× → N=34.
- With **10% dropout**: statistical minimum **N = 128**, **adjusted N = 144** recruited; a message notes that the power curves and sensitivity tables use the statistical N while the minimum detectable effect and the what-if explorer use the recruitment N (minimum detectable d = **0.4701** with N = 144).
- **Copy protocol** gives a text paragraph; **Summary CSV** and **All CSV** download the tables; **Save scenario** keeps inputs for later.

## Common pitfalls

- Planning with the observed effect from a tiny pilot (inflated effect size → underpowered study); use the smallest clinically important effect and uncertainty.
- Forgetting dropout/design effect adjustments: inflate recruitment N, not just mention attrition.
- Confusing power (1−β) with alpha; set both and avoid post-hoc “observed power” reasoning.

## Next steps

- [Acceptance sampling plan](../quality/acceptance-sampling.md)
- [Trial Design and other planners](../../manual/06-calculators-and-design-tools.md)
