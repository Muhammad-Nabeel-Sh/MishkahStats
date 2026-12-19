# Reference intervals CLSI EP28

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `reference_interval_alt` ·
> **Manual links:** [Clinical, diagnostic and survival analysis — Reference intervals](../../manual/14-clinical-and-diagnostic-analysis.md) · [Agreement and psychometrics](../../manual/28-agreement-and-psychometrics.md)

## Goal

Estimate a 95% reference interval for ALT with CLSI EP28-A3c methods, check partitioning by sex and see the nonparametric sample-size caveat.

## Steps

1. On **Data**, choose **reference_interval_alt** (240 healthy reference values: `age`, `sex`, `alt`; sex F=124, M=116).
2. Open **Analyze → Advanced / Specialized → Reference Intervals (CLSI EP28-A3c)**. Set **Measurements of the reference sample** = `alt`, **Partition by (optional, e.g. sex)** = `sex`, **Age, for age-related limits (optional)** = `age`, **Method** = **Nonparametric (CLSI, n ≥ 120)**, **Coverage** = .95, **Outlier screen** = **Dixon / Reed (CLSI)**, and leave **Leave flagged outliers out** unchecked. Run.
3. Read the **Reference Interval (95%)** table (overall and by sex), the **Possible Outliers** table, the **Partitioning (Harris–Boyd)** table and the **Age-Related Reference Limits** table. Note any caution message.
4. Re-run with **Method** = **Parametric (normal)** or **Parametric after Box–Cox** to compare, and try **Leave flagged outliers out** checked to see sensitivity.

## What you should see

- Nonparametric 95% reference intervals (lower limit to upper limit, with the 90% CI of each limit in brackets): **All** (n=240) **20.81 [18.6, 22.2] to 65.72 [61.5, 73]**; **sex = F** (n=124) **19.05 [18.2, 21.2] to 66.76 [61.5, 73]**; **sex = M** (n=116) **24.02 [20.8, 25.1] to 62.66 [57.9, 92.4]**. The footnote notes the 90% CIs per CLSI EP28-A3c; outliers are listed but kept. The very wide upper CI for males is caused by the outlier below.
- **Possible Outliers**: `sex = M` value **92.4** flagged by Dixon/Reed; excluding it would change the interval (try the checkbox).
- **Partitioning (Harris–Boyd)**: z = **3.567**, critical z = **3.0** (3·√(n̄/120)); SD ratio 1.075. The table footnote says z above critical or SD ratio >1.5 calls for partitioning; the sex-specific intervals are shown in the first table.
- **Caution**: `sex = M: n = 116; the nonparametric limits need 120 values for their 90% CIs (CLSI EP28).` The message reminds you a reference interval needs healthy, representative individuals and ≥120 per partition for nonparametric limits.
- **Age-Related Reference Limits (95%)** table gives smooth centile limits across age (e.g., at age 18.78 lower 18.35, median 31.13, upper 53.93) from quantile regression on a spline of age; clinical use depends on whether age-related variation is real.

## Common pitfalls

- Referring to a reference interval as a “normal range” implying diagnosis: it describes the central 95% of a healthy reference population, not individual diagnosis.
- Ignoring pre-analytical/outlier/partition checks and the ≥120 sample-size guidance.
- Using a non-representative “healthy” sample: reference intervals are only as good as the reference population.

## Next steps

- [Laboratory QC and Westgard rules](lab-qc-westgard.md)
- [Agreement and reliability](../../course/lab18-agreement-reliability.md)
