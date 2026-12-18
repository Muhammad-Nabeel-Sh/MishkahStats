# Process capability Cp/Cpk/Pp/Ppk

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `spc_individuals` ·
> **Manual links:** [Quality control and design of experiments — Capability](../../manual/19-quality-control-and-doe.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Compute process capability indices against user-specified specifications, compare within vs overall σ, and judge whether the process is capable.

## Steps

1. On **Data**, choose **spc_individuals** (60 observations; `observation`, `measurement`; range ≈ 45.4–53.4, mean 50.03).
2. Open **Analyze → Quality & SPC → Process Capability (Cp/Cpk/Pp/Ppk)**. Set **Measurement** = `measurement`, leave **Subgroup column (optional)** blank, **Lower spec limit (LSL)** = `45`, **Upper spec limit (USL)** = `55`, **Target** = `50`, **Capability method** = **Normal**. Run.
3. Read the **Process capability** table (Cp, Cpk, Pp, Ppk, Cpm, Within σ, Overall σ, Expected PPM, Shapiro-Wilk p), the footnote and the interpretation message.
4. Optional: change **Capability method** to **Box-Cox (non-normal)** and compare. The indices change (Cpk about 0.86 here), but σ and PPM are then on the Box-Cox scale, so do not compare them with the normal-method σ. Also check whether the process is stable enough to trust capability (see the I-MR and EWMA tutorials).

## What you should see

- **Cp = 1.0085**, **Cpk = 1.0033**, **Pp = 1.0642**, **Ppk = 1.0587**, **Cpm = 1.0641**; **Within σ = 1.6527**, **Overall σ = 1.5661**; **Expected PPM = 1412.1**; **Shapiro–Wilk p = .849** (normal plausible).
- Message: **“Cpk = 1.00 — marginally capable.”** Many industries expect Cpk ≥ 1.33 (higher for critical characteristics), so 1.00 is only marginal.
- Cp/Cpk use the within-subgroup/moving-range σ estimate (1.6527 here); Pp/Ppk use the overall sample SD (1.5661). Here within σ > overall σ, so Cp/Cpk are slightly lower than Pp/Ppk.
- Spec limits (LSL 45, USL 55, target 50) are chosen for this exercise — the bundled dataset has no real engineering specs; capability conclusions depend on whether these are meaningful.
- Check stability first: a process can be in statistical control but not capable; capability is about meeting specifications on a stable process.

## Common pitfalls

- Confusing control limits (from process variation) with specification limits (customer/engineering requirements).
- Using Cp/Cpk with a non-normal distribution or unstable process; check distribution and control charts first (the Box-Cox and percentile methods are alternatives).
- Treating capability indices as exact with n=60; there is sampling uncertainty, and expected PPM is model-based.

## Next steps

- [Tolerance intervals](tolerance-intervals.md)
- [SPC and process capability](../../course/lab26-spc-and-capability.md)
