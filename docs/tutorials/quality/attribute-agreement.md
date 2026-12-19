# Attribute agreement

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `attribute_agreement` ·
> **Manual links:** [Quality control and design of experiments — Attribute agreement](../../manual/19-quality-control-and-doe.md) · [Agreement and psychometrics](../../manual/28-agreement-and-psychometrics.md)

## Goal

Evaluate agreement among three appraisers and against a reference standard on 30 pass/fail items, and identify where retraining is needed.

## Steps

1. On **Data**, choose **attribute_agreement** (30 items; `appraiser1`, `appraiser2`, `appraiser3`, `standard`).
2. Open **Analyze → Quality & SPC → Attribute Agreement Analysis**. Set **Item / part ID** = `item`, **Appraiser rating columns (2+)** = `appraiser1`, `appraiser2`, `appraiser3`, **Reference standard (optional)** = `standard`; **Alpha** = 0.05. Run.
3. Read **Appraiser agreement** (pairwise % agreement and Cohen's κ), **Agreement with standard** (each appraiser % agreement/κ) and the **overall agreement** message/info.
4. Compare pairwise consistency vs accuracy against the standard; decide which appraiser/training/definitions need attention.

## What you should see

- Pairwise appraiser agreement: 1 vs 2 **70.0%**, κ **.389**; 1 vs 3 **70.0%**, κ **.389**; 2 vs 3 **66.7%**, κ **.282**.
- Agreement with standard: appraiser1 **90.0%**, κ **.796**; appraiser2 **80.0%**, κ **.569**; appraiser3 **80.0%**, κ **.569**.
- **Overall agreement across 3 appraisers = 53.3%** over 30 items (all three agree on 16/30 items); message: “Overall agreement across 3 appraisers is 53.3% over 30 items.”
- Appraiser1 is most accurate against the standard (κ .796, substantial); pairwise κ .28–.39 are only fair. The attribute system is weak; retrain appraisers 2/3, clarify operational definitions and boundary examples before using ratings for decisions.

## Common pitfalls

- Confusing agreement with the standard (accuracy) with pairwise agreement (consistency): raters can agree with each other yet both be wrong.
- Using percent agreement alone without chance correction; report κ alongside the percent agreement.
- Treating κ labels as universal; with skewed pass/fail rates κ can be low despite high raw agreement.

## Next steps

- [Kappa vs Gwet's AC1](../clinical/kappa-vs-gwet-ac1.md)
- [Measurement systems and DOE](../../course/lab27-msa-and-doe.md)
