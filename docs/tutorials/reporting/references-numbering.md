# Adding references and managing table/figure numbering

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `clinical_example` ·
> **Manual links:** [Publication tables and exports — Numbering and captions](../../manual/20-publication-tables-and-exports.md) · [Publication tables and exports — References](../../manual/20-publication-tables-and-exports.md)

## Goal

Insert a References block and observe how tables/figures are numbered automatically when blocks are added, moved or deleted.

## Steps

1. On **Data**, choose **clinical_example** (240 rows). Run at least one analysis that carries citations/methods (e.g., **Parametric → One-way ANOVA** `score` by `group`, which cites Fisher 1925) and press **Add to report** on its Output card. Then open **Report** and add a Table 1 block (**Curated** tab → **Generate & add**) and a text block (the **+** between blocks, then **Text**).
2. Insert a **References** block: use the insert control between blocks on the Report canvas and choose **References** (only one References block is allowed). Set its **Heading** if you wish. Read whether it lists sources or says that none of the analyses cite sources yet.
3. Run a second analysis that carries a citation (e.g., **Parametric → Student's t-test (Independent)** with `score` by `sex`), add its tables to the report with **Add to report** on its Output card (or **From output → Add tables**), and check that the References block updates and in what order (order of first use in the document).
4. Move blocks with the **Move up** / **Move down** buttons or drag them; add/delete a table or figure; watch the auto-numbering of **Table 1/2…** and **Figure 1/2…** independently.
5. Use **Export ▾** to export Word (.docx) or HTML and check that references and captions appear correctly.

## What you should see

- Adding a **References** block compiles the distinct citations of the tables, figures and text blocks in the report, in the order of first use in the document; if none of the included methods carry citations, it shows "References — none of the analyses in this report cite sources yet." rather than inventing references. The Table 1 block cites the gtsummary and officer packages.
- Table and figure numbers are generated automatically in document order, numbered **separately** (Table 1, Table 2…; Figure 1, Figure 2…), and renumber when you add, delete or reorder blocks. The caption is the block's **Title** field (do not type “Table 1” there).
- APA 7 template positions table captions above tables and figure captions below figures; Plain uses one-line captions. Changing **Template** or **Number style** updates caption and number formatting, not the underlying citation list.
- Citation entries come from the analysis metadata; changing which analyses are in the report can update the References block. Check the exported document to ensure references match the methods actually reported.

## Common pitfalls

- Manually typing citations/caption numbers in block text, breaking automatic updates and numbering.
- Assuming citations appear for every analysis if none carry references; the References block may legitimately say no sources are cited.
- Moving tables/figures without checking that in-text mentions still match the new numbers.

## Next steps

- [Saving and verifying a project with Verify](save-verify-project.md)
- [Publication tables and exports](../../manual/20-publication-tables-and-exports.md)
