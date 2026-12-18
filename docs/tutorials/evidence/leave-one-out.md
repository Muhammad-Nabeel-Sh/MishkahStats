# Leave-one-out sensitivity

> **Level:** Core · **Time:** 5–10 min ·
> **Datasets:** `bcg_meta` ·
> **Manual links:** [Meta-analysis in depth — Sensitivity analyses](../../manual/18-meta-analysis-in-depth.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Re-pool the BCG meta-analysis omitting each study in turn, find the most influential study, and judge whether the overall conclusion is robust.

## Steps

1. Open **Meta-Analysis** and press **Load example (BCG)** (Events + total, OR); keep Random effects/REML.
2. Set **Analysis** = **Sensitivity (leave-one-out, cumulative)**. Press **Run analysis**.
3. Read the **Leave-one-out** plot: each row shows the pooled OR and CI with that study omitted (hover a point for the value). Record the range of pooled ORs and the study whose omission moves the pooled OR most.
4. Compare with the full pooled OR **0.475** (the dotted red line). Also inspect the **Cumulative meta-analysis** plot, which adds the studies one at a time in the order of the table rows (here the order of the example, not by year or precision).
5. Optional: remove the row `TPT Madras 1980` with the × button and rerun **Pooled effect + forest plot** (or **Heterogeneity**) to see the full output after omission.

## What you should see

- Full random-effects pooled OR **0.475 (95% CI 0.330–0.683)**. Leave-one-out pooled ORs range from **0.437** (omitting TPT Madras 1980) to **0.515** (omitting Hart & Sutherland 1977). Every leave-one-out CI stays below 1 (upper limits 0.63 to 0.74).
- TPT Madras 1980 is the most influential study: without it the pooled OR moves to 0.437 (0.303–0.629) and Cochran's Q falls from 163.2 to 72.7, so a large part of the heterogeneity comes from that one trial (OR 1.01 in the largest trial, against much stronger protection in others).
- Conclusion is robust in direction (BCG associated with lower TB odds), but the magnitude and heterogeneity depend on influential studies; report both full and sensitivity results.
- The cumulative plot shows how the pooled estimate changes as studies are added; its meaning depends on the row order you chose (sort by year first if you want a historical view).

## Common pitfalls

- Dropping an influential study merely to get a “nicer” p-value or lower I²; sensitivity analysis is for transparency, not selection.
- Treating leave-one-out as proof of no bias; it checks single-study influence only, not systematic publication bias or quality issues.
- Forgetting that removing a study changes τ² and weights for all remaining studies, not just one term.

## Next steps

- [Publication bias and trim-and-fill](publication-bias.md)
- [Diagnostic accuracy meta-analysis](diagnostic-meta-analysis.md)
