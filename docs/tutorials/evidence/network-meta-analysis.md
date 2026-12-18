# Network meta-analysis from contrast data

> **Level:** Advanced · **Time:** 15 min ·
> **Datasets:** none (created in the tutorial) ·
> **Manual links:** [Meta-analysis in depth — Network meta-analysis](../../manual/18-meta-analysis-in-depth.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Enter a small connected network of treatment contrasts, run network meta-analysis with P-scores and a network graph, and read the relative-effect/ranking output.

## Steps

1. Open **Meta-Analysis** and set **Input mode** = **Network: treatment contrasts (TE + SE)**; **Effect measure** = **OR**. The table has columns `label`, `treat1`, `treat2`, `TE`, `seTE`, and the hint says the effect is on the log scale for ratios. Choosing the mode fills demo rows, which you will overwrite.
2. Replace the rows with these 6 (use **Add study** and × to adjust the count). TE = log OR of `treat1` vs `treat2`, seTE = its standard error (the first column is `label`):

   | Study | treat1 | treat2 | TE | seTE |
   |---|---|---|---|---|
   | S1 | A | B | 0.40 | 0.18 |
   | S2 | A | B | 0.25 | 0.22 |
   | S3 | B | C | 0.30 | 0.20 |
   | S4 | B | C | 0.55 | 0.24 |
   | S5 | A | C | 0.70 | 0.21 |
   | S6 | C | D | −0.10 | 0.19 |

3. Set **Analysis** = **Network meta-analysis (P-scores, network graph)** and leave **Model** at Random effects. Press **Run analysis**.
4. Read the **Network graph** (nodes are treatments, edges are direct comparisons), the **P-scores (higher = better)** table (its footnote gives the number of treatments and comparisons, Q and τ²) and the **Network estimates** table (every pair, estimate and 95% CI). **Copy reproducible R script** shows the `netmeta` code.

## What you should see

- A connected network graph with nodes A–D and edges A–B (2 studies), B–C (2), A–C (1) and C–D (1); footnote: 4 treatments, 6 comparisons, Q = 0.94, τ² = 0.
- **P-scores** run from 0 to 1 (not 0–100): A **0.997**, B **0.633**, D **0.270**, C **0.100**. The app treats larger effects as better, so with log ORs entered as `treat1` vs `treat2` the ordering depends on that direction convention; decide beforehand whether a high OR is good or bad for your outcome and read the ranking accordingly.
- **Network estimates** are shown on the **log-OR scale**, not as ORs: A vs B 0.330 (0.090–0.571), A vs C 0.721 (0.432–1.011), A vs D 0.621 (0.150–1.093), B vs C 0.391 (0.134–0.648), B vs D 0.291 (−0.162–0.744), C vs D −0.100 (−0.472–0.272). Exponentiate to get ORs, for example exp(0.721) = 2.06 for A vs C, which blends the direct A–C result (0.70) with indirect evidence through B.
- A P-score should be read alongside the estimates and CIs and the certainty of evidence, not as a definitive “best treatment”.
- Network meta-analysis assumes transitivity and consistency. With 6 rows and a single loop, the app reports no separate inconsistency test, and estimates are imprecise.

## Common pitfalls

- Entering raw ORs in `TE` when ratio measures expect the **log** effect and its SE (`seTE`).
- Including disconnected comparisons (e.g., E only vs F) that do not connect to the network: nodes must form a connected network.
- Over-interpreting P-scores without effect sizes/CIs and certainty; rankings are sensitive to small samples and heterogeneity.

## Next steps

- [Diagnostic accuracy meta-analysis](diagnostic-meta-analysis.md)
- [Meta-analysis in depth](../../manual/18-meta-analysis-in-depth.md)
