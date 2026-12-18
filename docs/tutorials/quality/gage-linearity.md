# Gage linearity and bias

> **Level:** Advanced · **Time:** 10 min ·
> **Datasets:** `gage_linearity` ·
> **Manual links:** [Quality control and design of experiments — Gage linearity](../../manual/19-quality-control-and-doe.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Test whether a gauge's bias changes across the measurement range (linearity) and whether overall bias differs from zero.

## Steps

1. On **Data**, choose **gage_linearity** (12 parts with `reference` and `measurement`).
2. Open **Analyze → Quality & SPC → Gage Linearity & Bias**. Set **Reference / true value** = `reference`, **Measured value** = `measurement`, **Alpha** = 0.05. Run.
3. Read the **Linearity & bias** table: mean bias, slope (linearity), intercept (bias), linearity p (slope=0), bias p (intercept=0), parts; read the warning/message.
4. Compute the predicted bias at the low and high ends of the reference range (10 and 100) using intercept + slope × reference.

## What you should see

- **Mean bias = 0.51025** (measurement − reference; gauge reads 0.51 higher on average).
- **Slope (linearity) = −0.02610**; **Intercept (bias) = 1.94568**.
- **Linearity p = .000267** (< .001); **Bias p = .0000597** (< .001); parts = 12.
- Warning: **“Evidence of significant linearity (slope ≠ 0) and significant bias (intercept ≠ 0).”**
- Predicted bias = 1.94568 − 0.02610 × reference: at reference 10, bias ≈ **1.685**; at reference 100, bias ≈ **−0.664**. Negative slope means the gauge reads relatively higher at low reference values and the bias shrinks, then changes sign, across the range; a single constant-bias subtraction would not correct it across the range.

## Common pitfalls

- Trying to correct with one overall mean bias when linearity is significant; bias depends on magnitude (fit/recalibrate or repair).
- Ignoring sign conventions: here bias = measurement − reference; swapping variables flips signs.
- Treating significant intercept/slope as the only issue; check residuals and whether the gauge is fit for its intended range.

## Next steps

- [Attribute agreement](attribute-agreement.md)
- [Measurement systems and DOE](../../course/lab27-msa-and-doe.md)
