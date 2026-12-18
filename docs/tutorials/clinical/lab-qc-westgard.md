# Laboratory QC and Westgard rules

> **Level:** Core · **Time:** 10–15 min ·
> **Datasets:** `lab_qc_controls` ·
> **Manual links:** [Clinical, diagnostic and survival analysis — Laboratory QC](../../manual/14-clinical-and-diagnostic-analysis.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Run Levey–Jennings/Westgard QC on two control materials, count rejection-rule violations, and read the Sigma metric.

## Steps

1. On **Data**, choose **lab_qc_controls** (80 rows = 40 runs × 2 levels, `low`/`high`; columns `run`, `level`, `value`, plus `target_mean` and `target_sd`, which this tutorial does not use).
2. Open **Analyze → Advanced / Specialized → Laboratory QC (Levey–Jennings, Westgard Rules, Sigma Metric)**.
3. Set **Control results (in time order)** = `value`, **Control material / level (optional)** = `level`, **Run (optional; for R-4s and 2-2s across levels)** = `run`. Leave **Target mean** and **Target SD** blank (they are estimated from the first **20** results, the **Baseline results for the mean and SD** default), set **Allowable total error TEa, % (for the sigma metric)** = `10` and **Bias, % (for the sigma metric)** = `0`. Run.
4. Read **Control Targets** (mean, SD, CV%, baseline/results), the **Westgard Rule Violations** table and the summary message, and **Sigma Metric** (sigma value, interpretation).
5. Optional: enter explicit target mean/SD or change TEa/bias to see the Sigma metric change; inspect the Levey–Jennings chart if shown.

## What you should see

- **Control Targets** from first 20 results: `low` mean **2.46305**, SD **0.08812**, CV **3.58%** (40 results); `high` mean **7.97705**, SD **0.21572**, CV **2.70%** (40 results).
- **Westgard Rule Violations**: 22 result rows/violation entries; message **“19 result(s) break a rejection rule; 3 only warn (1-2s).”** The first flags are run 13 high 7.385 (z = −2.74, a 1-2s warning), run 20 low 2.65 and run 26 high 8.409 (also 1-2s warnings), then run 31 low/high 2-2s and, from run 33 on, 1-3s, 4-1s, 2-2s and 10-x flags. The table footnote says: 1-2s is a warning; 1-3s and R-4s suggest random error; 2-2s, 4-1s and 10-x suggest systematic error.
- **Sigma Metric** (TEa 10%, bias 0): low **σ = 2.80 (poor)**, high **σ = 3.70 (marginal)**. Sigma = (TEa − |bias|)/CV.
- Westgard flags are based on the baseline mean/SD; adjusting baseline or target values changes rules, so document the QC plan.

## Common pitfalls

- Treating a 1-2s warning as automatic rejection: it is a warning rule; 1-3s, 2-2s, R-4s, 4-1s and 10-x are rejection rules (check your lab's chosen rules).
- Estimating mean/SD from contaminated data including out-of-control points; the baseline should reflect stable performance.
- Using Sigma metric without agreed TEa/bias; the classification depends on those inputs.

## Next steps

- [Xbar-R and I-MR control charts](../quality/xbar-r-imr.md)
- [SPC and process capability](../../course/lab26-spc-and-capability.md)
