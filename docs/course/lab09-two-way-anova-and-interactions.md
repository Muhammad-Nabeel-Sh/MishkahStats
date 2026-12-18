# Lab 9: Two factors, interactions and marginal means

> **Level:** Core · **Time:** 60–75 min · **Datasets:** `warpbreaks` ·
> **Prerequisites:** Labs 4 and 8 recommended
> **Manual links:** [Building regression models](../manual/11-model-builder.md) ·
> [Interpreting statistics](../manual/13-interpreting-statistics.md)

## Learning goals

By the end of this lab, students should be able to:

- run a two-factor ANOVA and read main effects and an interaction;
- interpret cell means rather than main effects alone when the interaction is
  significant;
- sketch/pick an interaction-style means plot;
- explain the difference between a two-way ANOVA preset and the general
  Linear Models builder (formula, sums of squares, EMMs).

## Before you start

On **Data**, choose **Warp breaks by wool and tension** (`warpbreaks`). It has
54 rows: `breaks` (number of warp breaks per loom), `wool` (A or B) and
`tension` (L, M, H); nine looms per wool × tension cell. There are no missing
values.

## Part 1 — Two-way ANOVA

1. Open **Analyze → Parametric → Two-way ANOVA**. Set **Test variable** =
   `breaks`, **Factor A** = `wool`, **Factor B** = `tension`. Run it.
2. Read the **Cell Statistics** table: n, mean and SD for each combination of
   wool and tension.
3. Read the **Two-way ANOVA** table: for each effect (wool, tension, wool ×
   tension) record F, df, p, partial η² and partial ω².

**Questions.**

- Give the cell means (and n per cell).
- Which effects are statistically significant at α = .05? Report F, degrees
  of freedom and p for each. Include η²p.
- Is the main effect of `wool` significant? What about the interaction?

## Part 2 — Read the interaction

1. Compute (or read from the cell means) the difference in mean breaks
   between wool A and wool B at each tension level: **A − B at L, at M and at
   H**.
2. On **Graph Builder**, choose **Means Plot (CI)**: X = `tension`,
   Y = `breaks`, Color by = `wool`. Look at whether the lines are parallel.
3. Write 2–3 sentences interpreting the interaction in words. Avoid saying
   "wool has no effect" when the interaction is significant.

**Questions.**

- What is mean(A) − mean(B) at low tension (L), medium (M) and high (H)?
  Round to 2 decimals.
- Do the lines for wool A and B look parallel? What pattern in the cell means
  creates the significant interaction?
- Why is it misleading to interpret the `wool` main effect alone when the
  interaction is significant? (Hint: check the sign of the A − B difference
  across tension.)

## Part 3 — Continue in the model builder (optional extension)

1. In the Two-way ANOVA result, use **Open in model builder** if available
   (or open **Analyze → Association & Regression → Linear Models** directly):
   Response = `breaks`, Factors = `wool` and `tension`. Leave **Model terms**
   blank or type `wool*tension`; check the dialog shows terms for main effects
   and interaction.
2. Request **Estimated marginal means** = `wool, tension` (or `tension | wool`
   for simple effects) with a post-hoc adjustment (for example Tukey or Holm).
   Run and compare the model-effect tests and EMM comparisons with the
   two-way ANOVA result.
3. In **Model terms**, try deleting the interaction (`wool + tension`) and
   compare model fit / tests. Does the interaction still matter?

**Questions.**

- What extra output does the model builder provide that the quick two-way
  ANOVA does not (for example sums-of-squares type, coding, estimated
  marginal means, planned contrasts, package presets)?
- When would you prefer the model builder over the preset?

## Discussion questions

- Suppose these were 54 looms randomly assigned to wool and tension. What does
  the significant interaction mean practically for choosing a wool type?
- Could a significant interaction arise from outliers or unequal cell
  variances? What would you check?
- How would you report this experiment in a short abstract? Write one or two
  sentences including an effect size.

## Instructor notes and answers

**Answers.**

- Cells: **n = 9** each with means (SD): A×H **24.56 (10.27)**, B×H **18.78
  (4.89)**, A×L **44.56 (18.10)**, B×L **28.22 (9.86)**, A×M **24.00
  (8.66)**, B×M **28.78 (9.43)**.
- Two-way ANOVA:
  - **wool:** F = **3.77**, df = 1, **p = .058**, η²p = **.073**, ω²p = .049
    (not significant at .05);
  - **tension:** F = **8.50**, df = 2, **p < .001**, η²p = **.261**, ω²p =
    .217;
  - **wool × tension:** F = **4.19**, df = 2, **p = .021**, η²p = **.149**,
    ω²p = .106.
  Significant effects at .05: **tension** and **wool × tension**.
- A − B means: at **L = 44.56 − 28.22 = 16.33** (wool A much higher breaks);
  at **M = 24.00 − 28.78 = −4.78** (wool B slightly higher); at **H = 24.56 −
  18.78 = 5.78** (wool A higher). The non-parallel pattern — especially the
  large low-tension difference in A's favour — drives the interaction. The
  wool main effect averages over tension and is not significant; once the
  interaction exists, do not read a single "wool effect" as universal.
- Model builder adds sums-of-squares type/coding, factor-level EMMs and
  comparisons, planned contrasts, hierarchical blocks, package compatibility
  presets and saving residuals/predicted values. Use it for adjusted models,
  multiple factors/covariates, EMMs, custom contrasts and reproducible R
  code.
- Practical report example: "Warp breaks differed by tension (F₂,₄₈ = 8.50,
  p < .001, η²p = .26), with a significant wool × tension interaction (F₂,₄₈
  = 4.19, p = .021, η²p = .15): wool A broke far more often than wool B at
  low tension (16.3 more breaks per loom on average) but less often at medium
  tension." (Residual df = 54 − 6 = 48.)
- Model builder (response `breaks`, factors `wool` and `tension`, default
  settings): the effect tests match the two-way ANOVA (same F and p; it is a
  balanced design), and R² = 0.378, adjusted R² = 0.313, AIC = 419.27.
  Dropping the interaction (`wool + tension`) gives R² = 0.269, AIC = 423.96,
  tension F(2, 50) = 7.54, p = .0014 and wool F(1, 50) = 3.34, p = .074: the
  fit is worse (higher AIC), so the interaction still matters. With `tension | wool`
  the simple effects of tension are F(2, 48) = 10.31, p < .001 within wool A
  and F(2, 48) = 2.37, p = .104 within wool B. The model's assumption checks
  also show unequal variances (Levene F = 5.15, p < .001; the cell SDs run
  from 4.9 to 18.1), a caution for the discussion question about unequal
  cell variances.

**Teaching notes.** Make students compute the three A−B differences before
reading the table; this cements why interactions matter. Remind them that a
non-significant main effect does not cancel an interaction. For the model
builder extension, the exact F/p may match the two-way ANOVA preset or differ
slightly if sums-of-squares options change; ask students to explain why.

**Extension.** Look at the *Assumption Checks* table in Linear Models
(Levene and Breusch–Pagan reject equal variances here) and try a log
transform of `breaks` with **Compute New Variable**; or change **Use the
defaults of** to SPSS, SAS or R and compare the output (for this balanced
design the tests do not change).

**Checklist for marking.**

- [ ] Cell means and n per cell correct.
- [ ] F, df, p and η²p for all three effects; significance correctly stated.
- [ ] A − B differences at L/M/H correct; interaction interpreted in context.
- [ ] Model builder differences identified and discussed.
