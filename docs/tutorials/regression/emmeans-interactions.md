# Estimated marginal means and interactions

> **Level:** Core · **Time:** 10–15 min ·
> **Datasets:** `warpbreaks` ·
> **Manual links:** [Building regression models — EMMs and interactions](../../manual/11-model-builder.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Request estimated marginal means (EMMs) and simple effects for a 2×3 factorial model, and interpret the wool × tension interaction rather than a misleading main effect.

## Steps

1. On **Data**, choose **warpbreaks** (54 rows; balanced 2×3 with 9 per cell). Open **Analyze → Association & Regression → Linear Models → Linear Models (ANOVA, ANCOVA, Regression)**.
2. Set **Response (Y)** = `breaks`, **Factors** = `wool`, `tension`, **Model terms** = `wool * tension`. In the **Estimated marginal means** field type `wool` (marginal means averaged over tension) and run.
3. Read **Estimated Marginal Means: wool** and **Pairwise Comparisons: wool**; note the model-effect tests.
4. Re-run with **Estimated marginal means** = `wool | tension` (simple effects of wool within each tension). Read the six cell EMMs, **Simple Effects of wool within tension**, and the pairwise table.
5. Compare the cell means and simple effects to confirm the interaction.

## What you should see

- Model effects: wool F(1,48)=**3.765, p=.058**; tension F(2,48)=**8.498, p<.001**; **wool × tension F(2,48)=4.189, p=.021** (R²=.378). The interaction is significant, so the wool main effect is not a constant difference.
- EMMs for `wool` (averaged over tension): A **31.04** (SE 2.105, 95% CI 26.80–35.27), B **25.26** (SE 2.105, CI 21.03–29.49); difference A−B = **5.78** (SE 2.978, CI −0.21 to 11.76, p=.058).
- EMMs for `wool | tension`: A H 24.56, B H 18.78; A L 44.56, B L 28.22; A M 24.00, B M 28.78. Simple effects of wool: **H F(1,48)=1.255, p=.268**; **L F=10.030, p=.0027**; **M F=.858, p=.359**.
- Interpretation (more breaks is worse): wool A breaks far more often than wool B at low tension (A−B = **+16.33**, 95% CI 5.96–26.70), the difference is small and not significant at high tension (+5.78, p=.268), and wool A breaks slightly less at medium tension (−4.78, p=.359). Report simple effects/cell means, not a single wool main effect.
- Caution: the app's assumption checks flag unequal variances across the six cells (Levene p < .001, Breusch–Pagan p < .001), so treat these p-values as approximate; the **Coefficient SEs** option (HC3) gives robust standard errors.

## Common pitfalls

- Interpreting the significant interaction as “both factors still have the same effect everywhere”.
- Using EMMs `wool` alone when the interaction is significant: marginal means can conceal crossing/reversing patterns.
- Forgetting multiplicity adjustment for pairwise tests: the **Post-hoc adjustment** option defaults to Tukey HSD; note which one the table used.

## Next steps

- [Two factors, interactions and marginal means](../../course/lab09-two-way-anova-and-interactions.md)
- [Random slopes in Mixed Models](random-slopes-mixed.md)
