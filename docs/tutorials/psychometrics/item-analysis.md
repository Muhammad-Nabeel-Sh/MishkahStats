# Item analysis and removing weak items

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `big5_personality` ·
> **Manual links:** [Agreement and psychometrics — Item analysis](../../manual/28-agreement-and-psychometrics.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Use **Item Analysis** on the five Extraversion items to find weak items, compare item-total correlations and alpha-if-deleted, and decide whether removal is justified.

## Steps

1. On **Data**, choose **big5_personality**. Open **Analyze → Psychometrics → Reliability → Item Analysis**.
2. Select **Items** = `Extraversion_1`, `Extraversion_2`, `Extraversion_3`, `Extraversion_4`, `Extraversion_5`. Run.
3. Read the **Item statistics** table columns: Item, Mean, SD, Item-total r, α if deleted; note the overall Cronbach's α in the table footnote.
4. Identify the item with the lowest item-total correlation and the highest α-if-deleted. Compare with the others.
5. Optional: re-run after removing that item (select four items) and compare alpha and item-total rs; check the item's wording/content before dropping it.

## What you should see

- Overall **Cronbach's α = .871** (5 items, n=200).
- Item statistics:
  - `Extraversion_1`: mean 3.095, SD .812, item-total **r=.693**, α if deleted .845
  - `Extraversion_2`: mean 3.145, SD .865, r=.684, α if deleted .848
  - `Extraversion_3`: mean 3.120, SD .767, r=**.654** (lowest), α if deleted **.854** (highest)
  - `Extraversion_4`: mean 3.335, SD .791, r=.685, α if deleted .847
  - `Extraversion_5`: mean 3.165, SD .788, r=**.776** (highest), α if deleted .825
- No item's deletion raises alpha above .871: deleting `Extraversion_3` would lower alpha to **.854**, even though it has the lowest item-total correlation. Item 3 is weakest but still moderately correlated with the scale; content review, not alpha alone, decides removal.

## Common pitfalls

- Dropping items solely to raise alpha: can narrow construct coverage and capitalize on sample noise.
- Confusing item-total r with a factor loading; the app's item-total r is the corrected correlation (the item is left out of the total), but it is still not a substitute for CFA loadings.
- Ignoring reverse-worded items not recoded before analysis (check item wording/scoring).

## Next steps

- [McDonald's omega vs Cronbach's alpha](omega-vs-alpha.md)
- [EFA with parallel analysis](efa-parallel-analysis.md)
