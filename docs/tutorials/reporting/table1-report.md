# Building Table 1 from the Report page

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `clinical_example` ·
> **Manual links:** [Publication tables and exports — Table 1](../../manual/20-publication-tables-and-exports.md) · [Publication tables and exports](../../manual/20-publication-tables-and-exports.md)

## Goal

Create a formatted baseline characteristics Table 1 in the Report page, add a caption/note, and verify group counts and p-values.

## Steps

1. On **Data**, choose **clinical_example** (240 rows). Open **Report** (Reporting group) and type a title (e.g., `Clinical example report`).
2. Set **Template** = **APA 7** and **Number style** = **APA 7**; open **Page setup** to choose **Paper**, **Orientation**, **Margins (in)** and **Page numbers**.
3. In the left panel open the **Curated** tab and set **Table type** = **Table 1 — Baseline characteristics**. Set **Group / strata (optional)** = `group`; tick **Variables** `age`, `score`, `sex` and `response`. **p-value** is ticked by default; also tick **Overall** and **N**. Keep **Missing** = If any and **Group test** = Automatic. Press **Generate & add**.
4. Select the added table block on the canvas. Edit its **Title** (the caption text, e.g., `Baseline characteristics by treatment group`; the table number is added for you), read the **Table footnote (from the analysis)**, and add **Your note (printed after the footnote)** if needed (e.g., abbreviations).
5. If you want a second numbered table, run a One-way ANOVA (`score` by `group`) and press **Add to report** on its Output card, or use the **From output** tab in the Report sources panel and press **Add tables**. Compare table numbering and footnotes.

## What you should see

- The table header reads **Overall N = 240**, **A N = 73**, **B N = 57**, **C N = 55**, **D N = 55**, with a column for N and a **p-value** column. The footnote reads "n = 240. Stratified comparison with p-values." and then names the test used for each variable (Kruskal–Wallis for age and score, chi-square for sex and response).
- With **Group test** = Automatic, continuous variables are shown as **median (Q1, Q3)**, not mean (SD). Age: overall **48 (29, 64)**, groups 47 (29, 63), 47 (28, 62), 46 (28, 66) and 53 (37, 69), p = **.185**. Score: overall **46 (34, 58)**, groups 30 (25, 35), 44 (38, 46), 52 (50, 58) and 66 (62, 71), p < **.001**.
- With **Group test** = **Parametric**, continuous rows show **mean (SD)** and are compared by Welch's one-way ANOVA (age p = **.196**, score p < .001); categorical rows keep the chi-square test. **Non-parametric** keeps median (Q1, Q3) with Kruskal–Wallis and uses Fisher's exact test for categorical rows. The footnote says which test each p-value comes from.
- Categorical rows show n (%): Sex F 123 (51%), M 117 (49%), p = **.095**; Response Fail 69 (29%), Success 171 (71%), p = **.986**.
- For comparison, the One-way ANOVA of `score` by `group` gives means 30.06, 42.18, 53.30 and 66.17 (SDs 6.85, 7.29, 6.50, 7.97) and F(3, 236) = 291.05, p < .001; overall age is mean 47.85 (SD 18.55). Table 1 and the ANOVA answer the same question in different forms (medians with a Kruskal–Wallis test versus means with ANOVA).
- Table blocks get automatic numbers (Table 1, Table 2…) in document order; tables and figures are numbered **separately**. Caption = display title; analysis footnote = inherited methods/statistic note; Your note = custom text printed after it.
- Moving/deleting/reordering blocks renumbers automatically. In APA 7, table captions print **above** tables and figures **below** figures; APA 7 uses Times New Roman 12 pt, double spacing.
- The left-panel curated source lets you regenerate with different variables/options; the table is editable as a report block.

## Common pitfalls

- Typing “Table 1.” inside the caption field: numbers are generated automatically; enter the title only.
- Confusing p-values in Table 1 as evidence of confounding; they describe baseline balance and should not drive covariate selection.
- Editing the original data to fix a display label instead of using value labels/Variable View.

## Next steps

- [Adding references and managing numbering](references-numbering.md)
- [Reporting and reproducibility capstone](../../course/lab28-reporting-reproducibility-capstone.md)
