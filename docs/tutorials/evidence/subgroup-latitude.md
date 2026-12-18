# Subgroup analysis by latitude

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `bcg_meta` ·
> **Manual links:** [Meta-analysis in depth — Subgroup analysis](../../manual/18-meta-analysis-in-depth.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Run a subgroup analysis of the BCG trials by a study-level latitude band, compare subgroup pooled ORs, and interpret it cautiously.

## Steps

1. Open **Meta-Analysis** and press **Load example (BCG)** (Events + total, OR).
2. Set **Analysis** = **Subgroup analysis**; the app adds `group` to **Extra columns** for you. Fill the `group` column for the 13 studies in table order from a split you fix in advance: `low` for latitude < 30° and `high` for ≥ 30°. The latitudes in table order are 44, 55, 42, 52, 13, 44, 19, 13, 27, 42, 18, 33, 33 (see Lab 21), so the groups are: high, high, high, high, low, high, low, low, low, high, low, high, high. Every cell must be filled before the run.
3. Keep **Model** = Random effects, **Estimator** = REML, confidence level 95%. Press **Run analysis**.
4. Read the **Subgroup estimates** plot, the **Subgroup results** table (k, estimate, CI, p for each group) and the line **Test for subgroup differences** (QM, df, p).
5. Optional: change the cut-point and rerun to see how sensitive the result is to it; compare with the continuous latitude meta-regression.

## What you should see

- With the split above (high: 8 trials, latitudes 33–55; low: 5 trials, latitudes 13–27) the table shows estimates on the **log-OR scale**: high latitude **−0.985** (95% CI −1.449 to −0.520; OR 0.37, 0.23–0.59), low latitude **−0.376** (95% CI −0.743 to −0.009; OR 0.69, 0.48–0.99). Protection is stronger in the high-latitude group, but the low-latitude group still shows some.
- **Test for subgroup differences: QM = 3.07, df = 1, p = 0.080**, so the difference between bands is not statistically significant at .05, and it depends on the cut-point.
- Treat the subgroup result as **hypothesis-generating**: the cut-point was chosen post hoc, subgroups contain few studies, and latitude is a study-level proxy for population/environment/vaccine strain.
- Continuous latitude meta-regression gives far more information than a dichotomous split (next tutorial); subgroup Q_between and meta-regression QM answer related but not identical questions.

## Common pitfalls

- Choosing the cut-point after seeing the result and reporting the most significant split without acknowledging it.
- Interpreting a subgroup difference (or lack of one) as proof of an effect modifier: subgroup tests have low power.
- Confusing within-subgroup heterogeneity with between-subgroup differences.

## Next steps

- [Meta-regression](meta-regression.md)
- [Publication bias and trim-and-fill](publication-bias.md)
