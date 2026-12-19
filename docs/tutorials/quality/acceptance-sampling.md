# Acceptance sampling plan

> **Level:** Core · **Time:** 5–10 min ·
> **Datasets:** none (calculator only) ·
> **Manual links:** [Quality control and design of experiments — Acceptance sampling](../../manual/19-quality-control-and-doe.md) · [Calculators and design tools](../../manual/06-calculators-and-design-tools.md)

## Goal

Use the **Acceptance Sampling Plan (AQL / LTPD)** calculator to solve for a minimal single-sampling plan meeting producer and consumer risks.

## Steps

1. Open **Power & Sample Size** (in the **Calculators** group of the sidebar) and choose **Acceptance Sampling Plan (AQL / LTPD)** from the list of calculators. Set **Analysis Mode** = **A Priori**.
2. Set **Acceptable quality level (fraction defective)** = `0.01` (1%), **Lot tolerance percent defective (fraction)** = `0.06` (6%), **Significance level (α)** = `0.05` (the producer's risk) and **Statistical power (1−β)** = `0.90` (so the consumer's risk β = 0.10). The default power is 0.80, which gives a different plan, so change it. Leave **Acceptance number for post hoc** at −1; it is only used in Post Hoc mode. Press **Calculate**.
3. Read the **Summary** table: n, acceptance number (c), P(accept | AQL), producer's risk (α), consumer's risk (β) and power, and look at the **OC curve** (operating characteristic curve).
4. Optional: try a smaller AQL, a lower LTPD or a higher power and see n increase; or try the default power of 0.80 to get a smaller plan (n = 71, c = 2). The generic **Sensitivity Analysis** table below the summary lists the same required N for every multiplier, so it adds nothing for this calculator; use the OC curve to see how the plan treats other quality levels.

## What you should see

- Plan: **n = 110**, **acceptance number c = 3**. A lot is accepted if **≤3 defectives** in the sample of 110; rejected if ≥4.
- **P(accept | AQL=1%) = 0.975**, producer's risk α = **0.025** (≤.05); **P(accept | LTPD=6%) = 0.098**, consumer's risk β = **0.098** (≤.10); **power = 0.902**.
- The **OC curve** plots the probability of accepting a lot against the lot fraction defective for this n and c; it falls as the defect rate rises, passing through about 0.975 at 1% and 0.098 at 6%. Changing the inputs recomputes the smallest plan that meets both risks.
- This is attributes (go/no-go) single sampling; variables sampling plans or sequential plans have different n/risk trade-offs.

## Common pitfalls

- Confusing AQL and LTPD: AQL is an acceptable quality level (low defect rate producer can meet), LTPD is a bad quality level consumer wants to reject; do not swap them.
- Treating consumer/producer risks as probabilities of a specific lot after sampling; they are operating-characteristic risks at defined quality levels.
- Using a plan designed for defectives when measuring defects per unit (use c/u or variables plans).

## Next steps

- [Designing a simple clinical study: power and sample size](../clinical/power-sample-size.md)
- [Quality control and design of experiments](../../manual/19-quality-control-and-doe.md)
