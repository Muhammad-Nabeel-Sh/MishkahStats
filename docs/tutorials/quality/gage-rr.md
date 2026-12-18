# Gage R&R

> **Level:** Advanced · **Time:** 10–15 min ·
> **Datasets:** `gage_rr` ·
> **Manual links:** [Quality control and design of experiments — Gage R&R](../../manual/19-quality-control-and-doe.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Run a crossed ANOVA Gage R&R study, decompose measurement variation into repeatability/reproducibility and judge whether the gauge is acceptable.

## Steps

1. On **Data**, choose **gage_rr** (90 rows = 10 parts × 3 operators × 3 replicates; `part`, `operator`, `measurement`).
2. Open **Analyze → Quality & SPC → Gage R&R (Crossed ANOVA)**. Set **Part / sample ID** = `part`, **Operator / appraiser** = `operator`, **Measurement** = `measurement`, leave **Tolerance (optional)** blank, **Study-variation multiplier (k)** = 6.0. Run.
3. Read the **Gage R&R (ANOVA)** table: variance, % contribution, % study variation for Repeatability, Reproducibility, Interaction, Part-to-part, Total GRR, Total variation; read the footnote (ndc) and message.
4. Optional: enter a **Tolerance (optional)** (e.g. 2.0) to get an extra **Tolerance** table with the study variation (k × σ_GRR = 2.0392), the tolerance and **% Tolerance** (≈ 102% for a tolerance of 2.0). Changing k rescales that study variation; the % study variation column does not change, because k cancels in the ratio.

## What you should see

- Repeatability: variance **.04123**, % contribution **5.45%**, % study var **23.35%**.
- Reproducibility: variance **.07428**, % contribution **9.82%**, % study var **31.34%**.
- Interaction: variance 0, % study var 0; Part-to-part: variance **.64068**, % contribution **84.72%**, % study var **92.05%**.
- Total GRR: variance **.11551**, % contribution **15.28%**, % study var **39.08%**; Total variation variance .75620. Footnote: “Parts = 10, operators = 3, replicates = 3. ndc = 3.”
- Message: **“Measurement system unacceptable (%study var = 39.1%).”** AIAG-style guides: <10% acceptable, 10–30% marginal, >30% unacceptable; ndc=3 (<5) means gauge distinguishes too few part categories. Reproducibility (operator differences) exceeds repeatability, so operator training/standard work is a priority.

## Common pitfalls

- Focusing on % contribution (variance ratio) vs % study variation (SD ratio) without stating which; the acceptance message uses % study variation.
- Ignoring ndc; a gauge with ndc<5 cannot reliably separate parts.
- Thinking k changes % study variation: it does not, because % study variation = (k × component SD) / (k × total SD) × 100 and k cancels. k (6 covers about 99.73% of a normal spread) only matters for the study-variation width and % tolerance.

## Next steps

- [Gage linearity and bias](gage-linearity.md)
- [Measurement systems and DOE](../../course/lab27-msa-and-doe.md)
