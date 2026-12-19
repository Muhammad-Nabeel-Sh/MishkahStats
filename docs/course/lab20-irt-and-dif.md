# Lab 20: IRT and differential item functioning

> **Level:** Advanced · **Time:** 45–60 min · **Datasets:** `lsat6`, `dif_items` ·
> **Prerequisites:** Lab 19 recommended
> **Manual links:** [Agreement and psychometrics](../manual/28-agreement-and-psychometrics.md) ·
> [Interpreting statistics](../manual/13-interpreting-statistics.md)

## Learning goals

By the end of this lab, students should be able to:

- fit Rasch (1PL) and 2PL item response theory models and read item
  parameters (discrimination a, difficulty b, guessing g, upper asymptote u);
- explain what item difficulty and discrimination mean on the logit scale;
- test differential item functioning (DIF) with Mantel–Haenszel and logistic
  regression;
- interpret DIF cautiously, distinguishing statistical flagging from
  substantive bias.

## Before you start

Two datasets:

1. **LSAT Section 6** (`lsat6`: 1,000 respondents, five dichotomous items
   `Item_1`–`Item_5`; classic Thurstone data).
2. **DIF Item Responses (synthetic)** (`dif_items`: 400 respondents, `group`
   A/B and six dichotomous items `item1`–`item6`; the synthetic data include
   an item with differential functioning by group).

## Part 1 — Rasch (1PL) model on LSAT6

1. On **Data**, choose `lsat6`. Confirm 1,000 rows and five 0/1 item columns.
2. Open **Analyze → Psychometrics → Item Response Theory**. Select
   **Items** = `Item_1`–`Item_5`; **Model** = **Rasch (1PL)** (the default is
   Graded response, so change it); **Dimensions** = 1. Run.
3. Read the **Item parameters (Rasch)** table: discrimination a, difficulty b,
   guessing g, upper u. Note the limited-information fit line (M2, df, p,
   RMSEA).

**Questions.**

- Report the difficulty b for each item (3 decimals). Which item is the
  easiest and which is the hardest? (Higher b = more difficult.)
- In the Rasch model, what values do a, g and u have by construction? Why?
- Report the limited-information fit statistics (df, p, RMSEA). Does the
  Rasch model fit these data adequately?
- Are these items generally easy or hard for this sample? What does a
  negative b mean?

## Part 2 — 2PL model on LSAT6

1. Return to **Item Response Theory**, keep the same five items and set
   **Model** = **2PL**. Run.
2. Read the new **Item parameters (2PL)** table (a, b, g, u) and fit line.
3. Compare the 2PL and Rasch results for item ordering and discrimination.

**Questions.**

- Report a and b for each item under 2PL. Which item discriminates best
  (largest a)? Which worst?
- Does the difficulty ordering (easy → hard) match the Rasch results? Does
  freeing discrimination change relative difficulty much?
- Report the limited-information fit (df, p, RMSEA) for the 2PL model. Which
  model fits better here, and what is the trade-off in parameters?

## Part 3 — Differential item functioning on `dif_items`

1. On **Data**, choose `dif_items`. Confirm 400 rows, `group` (A/B) and six
   dichotomous items `item1`–`item6`.
2. Open **Analyze → Psychometrics → Differential Item Functioning**. Select
   **Dichotomous items** = `item1`–`item6`; **Group variable** = `group`;
   **Method** = **Mantel-Haenszel**. Run.
3. Read the **DIF tests (MH)** table: Item, Statistic, Effect size, p; note
   the footnote naming the focal group and number flagged at p < .05.
4. Change **Method** to **Logistic regression** and rerun. Compare which item(s) are
   flagged, the statistic and effect size.

**Questions.**

- Which item is flagged by Mantel–Haenszel? Report its statistic, effect size
  and p-value. How many items are flagged at p < .05?
- With logistic regression, which item is flagged? Report statistic, effect
  size and p. Are the flagged item(s) the same under both methods?
- Why might a p-value flag an item while the effect size is small or
  moderate? (Note that the effect size means different things for the two
  methods: odds ratio for MH, change in R² for logistic.) What would you inspect next before calling the item biased?

## Discussion questions

- Compare the Rasch and 2PL models: when would you prefer one over the other
  for a short educational test? What does a discrimination parameter add?
- DIF was evaluated with two methods on a synthetic dataset with one
  intentionally affected item. Why is DIF not automatically "bias"? What
  sources of DIF are benign or expected (for example curriculum exposure)?
- Six items were tested for DIF at α = .05 without multiplicity adjustment.
  Would an adjustment change your confidence in item3? Why? (Both p-values are below .05/6 = .0083.)

## Instructor notes and answers

**Answers.**

- **Rasch (1PL)** on `lsat6` (n = 1,000, 5 items; a fixed = 1, g = 0, u = 1):
  - `Item_1` b = **−2.731**, `Item_2` b = **−0.999**, `Item_3` b = **−0.240**,
    `Item_4` b = **−1.307**, `Item_5` b = **−2.100**.
  - Easiest: **Item_1** (most negative b = −2.731); hardest: **Item_3**
    (b = −0.240). All b are negative, so even the hardest item is easier than
    the sample's average ability (logit 0).
  - Fit: limited-information M2 not reported (printed "—"), df = 9,
    p = **.808**, RMSEA = **0.000** → no evidence of misfit; Rasch fits well.
- **2PL** on `lsat6`:
  - a/b: Item_1 **a .825, b −3.361**; Item_2 **.723, −1.370**; Item_3
    **.890, −0.280**; Item_4 **.689, −1.866**; Item_5 **.658, −3.123**;
    g = 0, u = 1.
  - Highest discrimination a: **Item_3 (.890)**; lowest: **Item_5 (.658)**.
  - Difficulty order stays Item_1 < Item_5 < Item_4 < Item_2 < Item_3
    (easiest → hardest), same ordering as Rasch even though b values shift.
    Fit: M2 not reported, df = 5, p = **.449**, RMSEA = **0.000**; both models
    are acceptable on limited-information fit here; 2PL frees the
    discrimination of all five items (the fit df drops from 9 to 5) and needs a
    larger sample for stable estimation.
- **DIF (dif_items, focal group B per footnote)**:
  - **Mantel–Haenszel:** **item3** flagged: statistic **7.743**, effect size
    **0.322**, p = **.00539**; other items: item1 p=.944 (stat .005, ES .954),
    item2 p=.920 (.010, 1.070), item4 p=.406 (.690, 1.286), item5 p=.656
    (.198, 1.170), item6 p=.628 (.235, 1.178). One item flagged at p < .05.
  - **Logistic regression:** **item3** flagged: statistic **9.660**, effect
    size **0.040**, p = **.00799**; others all p ≥ .154 (item4 p=.154, others
    > .70). Same item flagged; one of six at p < .05.
  - item3 p = .0054 (MH) and .0080 (logistic) are both below a Bonferroni
    threshold of .05/6 = .0083, so it survives the adjustment, but only just
    for logistic. The "Effect size" column is not the same quantity for the
    two methods: for MH it is the common odds ratio (.322 for item3, where
    1 means no DIF; this is a large departure, about 3:1 odds in favour of
    group B at the same total score), and for logistic regression it is the
    change in R² (.040, small by the usual Zumbo-Thomas cut-off of .13). So
    the two methods agree on the item but not on how big the DIF is.
    Statistical flagging should prompt item review (content, translation,
    subgroup curriculum, sample size), not automatic deletion. Synthetic data were constructed with DIF on one item; focal
    group B.

**Teaching notes.** In the app's output table, M2 is printed as "—" for these
models; direct students to look at df, p and RMSEA. Remind them that higher
b means harder item; because all b are negative, the items are relatively
easy for this high-ability sample. For DIF, point out the footnote "Focal
group: B" and explain group direction; multiple testing and effect size
matter. Warn that DIF detection with 400 synthetic observations is a teaching
illustration.

**Extension.** On `lsat6`, run **Model = Graded response** (even though items
are binary; compare behaviour) or **Nominal**; discuss why item response
models need adequate sample size (1000 is large; n = 400 for six synthetic
items is modest).

**Checklist for marking.**

- [ ] Rasch item b values, easiest/hardest and fit reported correctly.
- [ ] 2PL a/b values, discrimination comparison and difficulty ordering
      correct.
- [ ] DIF item3 results for MH and logistic reported with statistic, ES, p;
      one item flagged under both.
- [ ] Cautious interpretation, multiple testing and item-content review
      discussed.
