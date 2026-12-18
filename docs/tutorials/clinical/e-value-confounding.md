# E-value and unmeasured confounding

> **Level:** Core · **Time:** 5–10 min ·
> **Datasets:** none (calculator only) ·
> **Manual links:** [Clinical, diagnostic and survival analysis — Epi Calculator](../../manual/14-clinical-and-diagnostic-analysis.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Use the **Study designs** page, **Epi Calculator → E-value** to quantify how strong unmeasured confounding would need to be to explain away an estimated association.

## Steps

1. Open **Study designs** (Reference group in the left navigation) → **Epi Calculator** → **Tests and bias** → **E-value**.
2. Enter `2.0` as the **Estimate (RR or OR)**, keep **Estimate type** = Relative Risk (RR) and leave **CI lower (optional)** and **CI upper (optional)** blank. Click **Compute**.
3. Read the **E-value Analysis** table (Observed estimate, Risk ratio used, E-value (point estimate), E-value (confidence limit)) and the interpretation text above it.
4. Next, enter an estimate with confidence limits (for example RR = **1.8**, **CI lower** = `1.2`, **CI upper** = `2.7`) and compute again to see both the point and CI-limit E-values.
5. Set **Estimate type** = Odds Ratio (OR) with the estimate `2.0` and leave **Outcome frequency** = Common (≥ 15%); compute and compare. Then set **Outcome frequency** = Rare (< 15%) to see the OR used as the RR, or enter a **Baseline risk p₀ (optional)** for an exact conversion.

## What you should see

- For RR = **2.0**: **E-value = 3.41** (point estimate; no CI limit if left blank). Interpretation: an unmeasured confounder associated with both exposure and outcome by an RR of **3.41** each (beyond measured confounders) could explain away the estimate; weaker confounding could not.
- For RR = 1.8, 95% CI 1.2–2.7: E-value point **3.00**, E-value for the confidence limit **1.69** (based on the CI bound closer to null). The CI-limit E-value is the more relevant robustness measure.
- For OR = 2.0 with **Outcome frequency** = Common (≥ 15%): E-value **2.18**, because the OR is converted to an approximate RR of √2 = 1.414 (no baseline risk given); it differs from the RR input (3.41). With **Outcome frequency** = Rare (< 15%) the OR is used as the RR and the E-value is **3.41** again.
- E-value shows robustness to unmeasured confounding only on the risk-ratio scale; it does not account for selection bias, measurement error or multiple biases.

## Common pitfalls

- Entering an OR as if it were an RR; set **Estimate type** to Odds Ratio (OR) and choose the right **Outcome frequency**, or give the baseline risk.
- Reporting only the point-estimate E-value and ignoring the CI-limit E-value.
- Treating a large E-value as proof of causality; it only says confounding would need to be strong.

## Next steps

- [2×2 odds ratio, risk ratio and NNT](../comparisons/risk-odds-nnt.md)
- [Study Designs reference](../../manual/14-clinical-and-diagnostic-analysis.md)
