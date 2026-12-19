# IRT: Rasch and 2PL

> **Level:** Advanced · **Time:** 10–15 min ·
> **Datasets:** `lsat6` ·
> **Manual links:** [Agreement and psychometrics — Item response theory](../../manual/28-agreement-and-psychometrics.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Fit Rasch (1PL) and 2PL item response models to the five LSAT items, compare difficulty and discrimination parameters, and check limited-information fit.

## Steps

1. On **Data**, choose **lsat6** (1,000 respondents; dichotomous `Item_1`–`Item_5`). Open **Analyze → Psychometrics → IRT → Item Response Theory**.
2. Select **Items** = `Item_1`–`Item_5`; **Model** = **Rasch (1PL)**; **Dimensions** = 1. Run. Read the **Item parameters (Rasch)** table (a, b, g, u) and the limited-information fit message (df, p, RMSEA).
3. Change **Model** = **2PL** with the same items and run. Compare a and b across models and the fit line.
4. Identify easiest/hardest items (higher b = harder) and highest/lowest discrimination (a).

## What you should see

- **Rasch (1PL):** b = **Item_1 −2.731**, **Item_2 −0.999**, **Item_3 −0.240**, **Item_4 −1.307**, **Item_5 −2.100**; a=1, g=0, u=1 by construction. Easiest **Item_1** (most negative b), hardest **Item_3**; all b negative → items are relatively easy for this sample. Fit df=9, **p=.808**, **RMSEA=.000** (the M2 statistic itself is shown as —).
- **2PL:** discrimination a and difficulty b: Item_1 **a .825, b −3.361**; Item_2 **.723, −1.370**; Item_3 **.890, −0.280**; Item_4 **.689, −1.866**; Item_5 **.658, −3.123**. Highest discrimination **Item_3 (.890)**, lowest **Item_5 (.658)**. Fit df=5, **p=.449**, RMSEA=.000.
- Difficulty ordering is the same in both models: Item_1 easiest < Item_5 < Item_4 < Item_2 < Item_3 hardest; freeing discrimination shifts numerical b values but not ordering.
- 2PL adds five discrimination parameters; both fit adequately here, but 2PL needs larger samples for stable estimates.

## Common pitfalls

- Reading b backwards: higher b = harder, not easier.
- Treating failure to reject fit (p=.449/.808) as proof of exact fit; with limited-information tests power can be low.
- Using IRT item parameters as sample-independent truth without checking dimensionality, local independence and model fit.

## Next steps

- [DIF in 10 minutes](dif.md)
- [IRT and differential item functioning](../../course/lab20-irt-and-dif.md)
