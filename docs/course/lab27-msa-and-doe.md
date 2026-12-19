# Lab 27: Measurement systems and DOE

> **Level:** Advanced · **Time:** 60–75 min ·
> **Datasets:** `gage_rr`, `gage_linearity`, `attribute_agreement`, `doe_factorial`, `doe_rsm` ·
> **Prerequisites:** Labs 9 and 26 recommended
> **Manual links:** [Quality control and design of experiments](../manual/19-quality-control-and-doe.md) ·
> [Interpreting statistics](../manual/13-interpreting-statistics.md)

## Learning goals

By the end of this lab, students should be able to:

- run Gage R&R (crossed ANOVA), Gage Linearity & Bias and Attribute Agreement
  and judge whether a measurement system is fit for use;
- interpret coded factorial effects and ANOVA for a 2³ design with replicates;
- fit and interpret a response-surface model (RSM) and its stationary point;
- connect Design of Experiments generation with analysis of the experiment's
  dataset.

## Before you start

Five bundled datasets:

- **MSA:** `gage_rr` (10 parts × 3 operators × 3 replicates = 90 rows),
  `gage_linearity` (12 parts with reference and measured values),
  `attribute_agreement` (30 items × 3 appraisers + reference standard).
- **DOE:** `doe_factorial` (full 2³ design with 2 replicates = 16 rows,
  coded factors `A`,`B`,`C` and `response`), `doe_rsm` (central composite
  design in two factors `A`,`B` with centre points = 13 rows, `response`).

All analysis commands are in **Analyze → Quality & SPC**, unless noted.

## Part 1 — Gage R&R (crossed ANOVA) on `gage_rr`

1. On **Data**, choose `gage_rr`. Confirm 90 rows, 10 parts (`part`), 3
   operators (`operator`) and 3 measurements per part × operator (90/10/3).
2. Run **Analyze → Quality & SPC → Gage R&R (Crossed ANOVA)** with
   **Part / sample ID** = `part`, **Operator / appraiser** = `operator`,
   **Measurement** = `measurement`. Leave **Tolerance** blank and keep **k**
   = 6.0. Run.
3. Read **Gage R&R (ANOVA)**: repeatability, reproducibility, interaction,
   part-to-part and total GRR variances, % contribution and % study
   variation; note `ndc` in the footnote and the warning/success message.

**Questions.**

- Report the variance and % study variation for repeatability,
  reproducibility, part-to-part variation and total GRR. What is ndc?
- Which component contributes most of the study variation? Is the
  measurement system acceptable, marginal or unacceptable under the app's
  message?
- What would you do next to improve the measurement system (operator
  training, fixture, gauge, procedure)? What is the role of `k = 6`? (Hint: does it change % study variation?)

## Part 2 — Gage linearity and bias on `gage_linearity`

1. On **Data**, choose `gage_linearity`: 12 parts with `reference` and
   `measurement`.
2. Run **Gage Linearity & Bias** with **Reference / true value** = `reference`
   and **Measured value** = `measurement`; alpha = 0.05. Run.
3. Read **Linearity & bias** table: mean bias, slope, intercept, linearity p,
   bias p, parts; note warning.

**Questions.**

- Report mean bias, linearity slope and intercept, and the two p-values. Is
  there significant bias? Is there a significant linearity problem?
- What does a negative slope between bias and reference mean in practical
  measurement terms? At which end of the range is the gauge more biased?
- If both linearity and bias are significant, can you simply subtract the
  overall mean bias and trust the gauge across the full range? Explain.

## Part 3 — Attribute agreement on `attribute_agreement`

1. On **Data**, choose `attribute_agreement`: 30 items, appraiser columns
   `appraiser1`, `appraiser2`, `appraiser3`, and `standard`.
2. Run **Attribute Agreement Analysis** with **Item / part ID** = `item`,
   **Appraiser rating columns (2+)** = `appraiser1`, `appraiser2`,
   `appraiser3`, **Reference standard** = `standard`; alpha .05. Run.
3. Read **Appraiser agreement** (pairwise % agreement and Cohen's κ),
   **Agreement with standard** (each appraiser % agreement and κ), and the
   overall agreement info.

**Questions.**

- Report overall agreement across all appraisers (30 items) and the three
  pairwise appraiser agreements with κ.
- Report each appraiser's agreement with the reference standard and κ.
  Which appraiser is most accurate against the standard?
- Interpret the kappa magnitudes. Is the attribute measurement system
  acceptable? Which appraisers need retraining or clearer operational
  definitions?

## Part 4 — Factorial design analysis on `doe_factorial`

1. On **Data**, choose `doe_factorial`: 16 rows, coded factors `A`, `B`, `C`
   (−1/+1) and `response`.
2. Run **Factorial Design Analysis** with **Response** = `response`,
   **Factor columns** = `A`, `B`, `C`, **Model** = **Main + 2-way
   interactions**, alpha .05. Run.
3. Read **Coded effects**: coefficient and effect = 2 × coefficient for each
   term. Read **Factorial ANOVA** (SS, df, F, p), residual, and model R².
4. Use **Graph Builder** to inspect the interaction: choose **Means Plot
   (CI)** with Factor (X) = `A`, Outcome = `response` and Second factor
   (lines) = `B` (the lines are not parallel when there is an interaction).

**Questions.**

- Report the regression coefficients (or effects = 2 × coefficient) for A,
  B, C, A:B, A:C and B:C. Which effects look large?
- Report F and p for each term. Which effects are statistically significant
  at α = .05? Report R² and adjusted R².
- Interpret the significant A:B interaction using the coefficients (and the
  factorial plot if you made one). What settings of A and B give the highest
  predicted response?
- The design was coded −1/+1. How would you convert a predicted value back
  to the original factor units? What would you need from the DOE run sheet?

## Part 5 — Response surface analysis on `doe_rsm`

1. On **Data**, choose `doe_rsm`: 13 runs, coded factors `A`, `B` and
   `response`.
2. Run **Response Surface Analysis** with **Response** = `response`,
   **Factor columns (2–3)** = `A`, `B`, alpha .05. Run.
3. Read the **Response surface ANOVA** (linear, interaction, squared terms,
   residual), **Model coefficients**, and the stationary-point info line.
4. Note the predicted response at the stationary point and identify whether
   it is a maximum, minimum or saddle point (check the signs of the squared
   coefficients).

**Questions.**

- Report the model coefficients (intercept, A, B, A:B, A², B²), the F/p for
  A, B, A:B, A² and B², and quadratic R².
- Report the stationary point (A, B) and predicted response. Is it a maximum
  or minimum? How do you know?
- What does the significant interaction plus curvature imply about simply
  testing A and B one factor at a time?
- If the stationary point lies outside the experimental region, what would
  you do next? (Mention confirmation runs and constraints/specifications.)

## Discussion questions

- A measurement system with % study variation of 39% can still produce
  statistically significant treatment differences in a huge study. Why is
  that not a reason to ignore the gauge?
- For the factorial experiment, if you dropped the nonsignificant A:C and
  B:C terms, would you expect the coefficients of A, B and A:B to change?
  What if the design were unbalanced or factors correlated?
- Compare the role of the **Design of Experiments** page (generates run
  sheets) with **Factorial/Response Surface Analysis** (analyses the
  resulting response data). What should be planned before generating a
  design? (Randomisation, replicates, centre points, blocking, specification
  of responses.)

## Instructor notes and answers

**Answers.**

**Part 1 — Gage R&R (`gage_rr`, n = 90, 10 parts, 3 operators, 3 reps):**
- Repeatability: variance **0.04123**, % contribution **5.45%**, % study
  variation **23.35%**.
- Reproducibility: variance **0.07428**, % contribution **9.82%**, % study
  variation **31.34%**.
- Interaction: variance 0, % study variation 0 (operators agree in pattern
  across parts).
- Part-to-part: variance **0.64068**, % contribution **84.72%**, % study
  variation **92.05%**.
- Total GRR: variance **0.11551**, % contribution **15.28%**, % study
  variation **39.08%**.
- Total variation variance **0.75620**. `ndc = 3`.
- Warning: **"Measurement system unacceptable (%study var = 39.1%)."**
  Standard AIAG-style guides: <10% acceptable, 10–30% marginal, >30%
  unacceptable; %study var for GRR 39.1% is too high, and ndc = 3 (<5) means
  the gauge cannot reliably distinguish enough part categories. Most
  variation is true part-to-part (good), but reproducibility (operator
  differences, 9.8%/31.3%) is larger than repeatability (5.45%/23.35%):
  improve operator training/standard work and measurement procedure. % study
  variation is the ratio of a component's SD to the total SD (× 100), so
  k does not change it. k = 6 sets the width of the "study variation"
  spread (6σ, about 99.7% of a normal distribution) that is compared with a
  tolerance when you enter one (% tolerance).

**Part 2 — Gage Linearity & Bias (`gage_linearity`, 12 parts, α = .05):**
- **Mean bias = 0.51025**; linearity **slope = −0.02610**; **intercept =
  1.94568**; linearity p (slope=0) **< .001** (p = .000267); bias p
  (intercept=0) **< .001** (p = .0000597); parts = 12.
- Warning: "Evidence of significant linearity (slope ≠ 0) and significant
  bias (intercept ≠ 0)." Since bias = measurement − reference likely, mean
  measurement is 0.51 higher than reference; negative slope means bias is
  larger at low reference values and decreases (becomes negative or less
  positive) at high reference values: intercept 1.95 at reference 0 and
  change −0.026 per unit. Example at ref 10: predicted bias ≈ 1.686; at ref
  80: predicted bias ≈ −0.142. You cannot correct by subtracting a single
  constant overall bias; correction must be function of reference (linearity)
  or gauge repaired. (Addition/subtraction bias relative to measured–ref
  scale; sign depends on formula but table states regress bias on reference.)

**Part 3 — Attribute Agreement (`attribute_agreement`, 30 items, 3 appraisers):**
- Pairwise appraiser agreement: appraiser1 vs 2 = **70.0%**, κ **.389**;
  appraiser1 vs 3 = **70.0%**, κ **.389**; appraiser2 vs 3 = **66.7%**,
  κ **.282**.
- Agreement with standard: appraiser1 **90.0%**, κ **.796**; appraiser2
  **80.0%**, κ **.569**; appraiser3 **80.0%**, κ **.569**.
- **Overall agreement across all appraisers = 53.3%** (all three agree on
  16/30 items). Appraiser1 is most accurate against the standard; the
  appraiser–appraiser kappas are only slight-to-fair while appraiser1 reaches
  substantial against standard. Attribute system is weak/needs work
  (definitions, training, boundary examples); do not use these ratings for
  decisions without improvement.

**Part 4 — Factorial (`doe_factorial`, n = 16, 2^3 with 2 replicates):**
- Coded coefficients (effect = 2 × coefficient):
  - **A**: coefficient **1.94875**, effect **3.8975**;
  - **B**: coefficient **1.4935**, effect **2.9870**;
  - **C**: coefficient **0.350875**, effect **0.70175**;
  - **A:B**: coefficient **0.81275**, effect **1.6255**;
  - **A:C**: coefficient **0.078125**, effect **0.15625**;
  - **B:C**: coefficient **0.008125**, effect **0.01625**.
- Factorial ANOVA: **A** SS 60.762, F(1,9) = **1141.87, p < .001**; **B**
  35.689, F = **670.68, p < .001**; **C** 1.970, F = **37.02, p = .000183**;
  **A:B** 10.569, F = **198.62, p < .001**; **A:C** .0977, F = **1.84,
  p = .209**; **B:C** .0011, F = **.020, p = .891**; residual SS .4789 on
  df 9. **R² = .996, adjusted R² = .993**.
- Significant: A, B, C, A:B (main effects and A×B interaction); A×C and B×C
  not significant. The model intercept is the grand mean response, **10.022**.
  Since A, B, C and the A:B coefficient are all positive, the highest predicted
  response is at **A = B = C = +1**: 10.022 + 1.94875 + 1.4935 + 0.350875 +
  0.81275 + 0.078125 + 0.008125 = **14.714** (the two observed +1/+1/+1
  replicates average 14.748). For the interaction, the positive A:B
  coefficient means the effect of A increases as B moves from −1 to +1 (and
  vice versa): with B low, A raises response by about 2×(1.949 − 0.813) =
  2.271; with B high, A raises it by about 2×(1.949 + 0.813) = 5.523.
- Converting a coded effect back to original units requires the half-range of
  the factor from the run sheet: original-unit effect for factor X = coded
  effect / (ΔX/2), where ΔX = high − low in original units. To predict at a
  setting, convert each original value to its coded value
  (2(X − midpoint)/ΔX) and apply the model, or refit using original units.

**Part 5 — RSM (`doe_rsm`, n = 13 runs, CCD 2 factors):**
- ANOVA: A SS **71.9891**, F(1,7) = **2236.45, p < .001**; B SS **31.9952**,
  F = **993.98, p < .001**; A:B SS **9.0000**, F = **279.60, p < .001**;
  I(A**2) SS **28.7722**, F = **893.85, p < .001**; I(B**2) SS **28.7722**,
  F = **893.85, p < .001**; residual SS **.2253**, df 7.
- Coefficients: intercept **50.0682**, A **+3.0000**, B **+2.0000**, A:B
  **+1.5000**, A² **−2.03416**, B² **−2.03416**. Quadratic **R² = .999**
  (n=13).
- Stationary point **A = 1.063, B = 0.884**, predicted response **52.547**.
  Both squared coefficients are negative and the Hessian
  [[−4.068, 1.5], [1.5, −4.068]] is negative definite (its determinant
  16.55 − 2.25 = 14.30 > 0), so the surface is a concave bowl and the
  stationary point is a **maximum**. The CCD's axial runs are at ±1.414, so
  the stationary point lies inside the experimental region (but near its
  edge). Confirm by running replicate confirmation runs at that setting; if a
  stationary point lies outside the region or specifications constrain the
  factors, use constrained optimisation/overlay contour plots to choose the
  best feasible setting instead of extrapolating blindly.
- Significant curvature and interaction mean one-factor-at-a-time misses
  combined optimum and interaction.

**Teaching notes.** For Gage R&R, read the % study variation rather than
only variance components; `ndc = 3`. For attribute agreement, distinguish
"agreement with the standard" (accuracy) from inter-appraiser agreement
(consistency) — appraiser1 is 90% against standard but only 70% with others.
For factorial analysis, show relation effect = 2×coefficient for ±1 coded
factors; check students don't interpret coefficient as the total effect for
the full two-level change. In RSM, have them compute predicted response at
stationary point from coefficients as a check: intercept + 3(1.063) +
2(0.884) + 1.5(1.063×0.884) −2.034(1.063²) −2.034(0.884²) ≈ 52.55. The
dataset descriptions note the generated design; optional use Design of
Experiments page to generate a 2^3 full factorial with centre points and
compare with dataset.

**Extension.** On `gage_rr`, re-run with a Tolerance (e.g. 2.0) to see
% tolerance output; or on `doe_rsm` constrain factors or inspect contour plot
if available. For a true design-generation exercise, choose **Design of
Experiments → Full factorial**, factors `A, B, C`, levels 2, centre points 2,
replicates 1, randomise with a seed, generate, **Create dataset**; then plan
response collection and analyse like Part 4.

**Checklist for marking.**

- [ ] Gage R&R components/%study var/ndc and decision/interpretation correct.
- [ ] Linearity/bias values and implications correct.
- [ ] Attribute agreement numbers and standard-vs-pairwise distinction correct.
- [ ] Factorial coefficients/effects, significant terms and interaction read
      correctly.
- [ ] RSM coefficients, stationary point, maximum determination and next step
      correct.
