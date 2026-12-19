# ICC model choices: ICC(1,1), ICC(2,1), ICC(3,1)

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `lab_method_comparison` ·
> **Manual links:** [Agreement and psychometrics — ICC models](../../manual/28-agreement-and-psychometrics.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Compare the three ICC model choices on method-comparison data and understand which variance components each assumes.

## Steps

1. On **Data**, choose **lab_method_comparison** (160 rows = 80 samples × 2 replicates). Open **Analyze → Data Preparation → Select Cases** and apply the **Condition** `replicate = 1` so 80 independent samples remain.
2. Open **Analyze → Reliability & Agreement → Reliability → Intraclass Correlation Coefficient (ICC)**. Set **Rater columns (2+, numeric)** = `reference`, `new_method`, **ICC type** = `ICC(1,1)`. Run. Record ICC, F, df, p, 95% CI.
3. Repeat with **ICC(2,1)** and **ICC(3,1)** (same two columns). Compare values, CIs and model assumptions.
4. Pair the ICC with Bland–Altman (see the linked tutorial) to judge absolute agreement, not just consistency.

## What you should see

- **ICC(1,1)** (one-way random, each subject rated by different raters): **ICC = .9930** (95% CI **.9899–.9961**), F(79, 80) = **284.71**, p<.001; 80 subjects, 2 raters.
- **ICC(2,1)** (two-way random, raters random and crossed): **ICC = .9930** (95% CI **.9899–.9961**), F(79, 79) = **454.52**, p<.001.
- **ICC(3,1)** (two-way mixed, raters fixed): **ICC = .9956** (95% CI **.9937–.9975**), F(79, 79) = **454.52**, p<.001.
- All indicate excellent reliability (the app says so under each table), but ICC(3,1) is a consistency index (not generalisable to other raters) and is slightly higher because systematic rater/method differences are excluded from error. ICC(2,1) is the absolute-agreement two-way random model if these two methods represent two raters and you want generalisability; ICC(1,1) treats rater effects as part of error.
- High ICC does not guarantee agreement within clinically acceptable limits: Bland–Altman bias/LoA still matter.

## Common pitfalls

- Using ICC(3,1) to claim generalisable agreement: it treats raters as fixed and ignores systematic differences.
- Treating 160 duplicate pairs as 160 independent samples: select replicate=1 to avoid artificially narrow CIs.
- Reading high ICC as proof of interchangeability; pair with Bland–Altman and pre-specified allowable error.

## Next steps

- [Bland-Altman and proportional bias](../clinical/bland-altman-proportional-bias.md)
- [Agreement and reliability](../../course/lab18-agreement-reliability.md)
