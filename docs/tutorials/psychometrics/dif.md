# DIF in 10 minutes

> **Level:** Advanced · **Time:** 10–15 min ·
> **Datasets:** `dif_items` ·
> **Manual links:** [Agreement and psychometrics — DIF](../../manual/28-agreement-and-psychometrics.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Test six dichotomous items for differential item functioning between groups A and B using Mantel–Haenszel and logistic methods, and interpret flagged items cautiously.

## Steps

1. On **Data**, choose **dif_items** (400 respondents; `group` A/B; `item1`–`item6` dichotomous). Open **Analyze → Psychometrics → DIF → Differential Item Functioning**.
2. Select **Dichotomous items** = `item1`–`item6`; **Group variable** = `group`; **Method** = **Mantel-Haenszel**. Run. Read the **DIF tests (MH)** table: Item, Statistic, Effect size, p; the footnote gives the focal group and the number of flagged items.
3. Change **Method** = **Logistic regression** and rerun (the table is now **DIF tests (logistic)**). Compare flagged items, statistics, effect sizes and p.
4. Consider multiplicity: six items tested at α=.05; Bonferroni threshold ≈ .0083. Check whether flagged item3 survives under each method and discuss effect size.

## What you should see

- **Mantel–Haenszel:** **item3** flagged — statistic **7.743**, effect size **.322**, **p = .00539**. Other items not flagged: item1 p=.944, item2 p=.920, item4 p=.406, item5 p=.656, item6 p=.628. One of six flagged.
- **Logistic regression:** **item3** flagged — statistic **9.660**, effect size **.040**, **p = .00799**; others p ≥ .154. Same one item flagged; p≈.008 is just below Bonferroni .0083.
- The effect size is method specific. For Mantel–Haenszel it is the common odds ratio (1 = no DIF), so .322 is far from 1: at equal total score, group B (the focal group) does much better on item 3 than group A. For the logistic method it is the gain in pseudo R² from adding group (.040, below the .13 that Zumbo and Thomas treat as the start of a moderate effect, so negligible by that guideline). The dataset is synthetic and was built so that item 3 is easier for group B. Statistical flagging is a signal to review item content, translation/curriculum exposure and sample size — not automatic proof of bias or deletion.

## Common pitfalls

- Declaring an item biased solely from p < .05 without effect size, content review and replication.
- Ignoring multiple testing across six items; report raw and adjusted p or frame as exploratory.
- Testing DIF with small group samples or without matching on ability (MH/logistic adjust for total score/covariates as implemented).

## Next steps

- [IRT: Rasch and 2PL](irt-rasch-2pl.md)
- [IRT and differential item functioning](../../course/lab20-irt-and-dif.md)
