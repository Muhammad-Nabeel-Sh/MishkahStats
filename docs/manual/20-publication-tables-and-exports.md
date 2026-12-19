# 20. Publication tables and exports

The **Report** page (Reporting group) turns results into a formatted
publication document. This article is a practical guide to the table sources,
number styles, figure sizing, document formatting and export formats.

For the basic page tour see [Reports and graphs](05-reports-and-graphs.md).

## Where the tables come from

The Report page's left panel has three tabs.

### Curated tables (built for you)

Under **Curated**, choose a **Table type**:

| Curated table | Controls you set | What it produces |
|---|---|---|
| **Table 1 — Baseline characteristics** | **Group / strata (optional)**, tick **Variables**, **p-value**, **Overall**, **N**, **95% CI**, **Difference**, **FDR p**, **Group test** (Automatic / Parametric / Non-parametric), **Missing** (If any / Always / None) | A baseline table by group with optional overall column, p-values and multiple-comparison adjusted p-values |
| **Cross-tabulation** | **Row variable**, **Column variable**, **Percentages** (Column % / Row % / Cell %), **p-value** | A contingency table with chosen percentages and an optional test |
| **Continuous outcome by group** | **Outcome**, **Group by**, **p-value** | Group summaries `n`, mean (SD), median (IQR), etc., with a group comparison (formatted in the chosen number style) |
| **Univariate regression (screening)** | Same controls as **Regression table** | One simple model per predictor, to screen candidate predictors before a multivariable model |
| **Regression table** | **Model type** (Linear, Logistic, Cox proportional hazards), outcome or time+event status, tick **Predictors** | A model summary table (coefficients, CI, p) for the selected predictors |
| **Survival summary (median by group)** | **Time**, **Event status**, **Group (optional)** | Median survival and survival summaries by group |

Press **Generate & add** to build it; tables use the dataset's **variable
labels** and **value labels** (so binary groups read as `Control`/`Treatment`
rather than 1/2 when labels are defined) and the active number style.

The dataset used by curated tables is chosen with **Choose dataset** in the
toolbar (or the active dataset on the Data page).

### From an analysis

**From analysis** lets you search the catalogue by name and choose any
analysis. Its dialog opens; the result's tables are added to the report. This
is how to get a table from any analysis that does not have a curated shortcut.

### From the Output log

**From output** lists your runs; press **Add tables** on one to bring in
every table from that result. From anywhere else:

- **Output** result cards have **Add to report**;
- **Tabulation** tables have **Add to report**;
- **Data Tables** result cards have **Add tables to report**;
- **Test Catalog** detail pages have **Add to report** for the methods
  references;
- **Study Designs** pages can add design blocks;
- figures use **Publication figure → Add to report**.

## Organising the document

### Blocks and editing

The report canvas is a sequence of blocks:

- **Heading** (levels 1–3) and **Text**. Text is plain with lightweight
  Markdown: `**bold**`, *italic*, `code`, `$maths$`, and lines starting with
  `- ` or `1. ` for lists. One paragraph per line or blank-line-separated
  paragraphs.
- **Tables** and **figures**, each with a caption/number, source note and
  optional footnote/note.
- **Page break** and **References** (compiled automatically from the
  analyses' citations in order of first use).

Use the spacing between blocks to add a block: a `+` appears and opens
**Heading**, **Text**, **Page break** or **References** (when no references
block yet exists). Select a block to edit its properties in the in-place
panel:

- **Tables:** caption, the analysis's footnote, **Your note (printed after the
  footnote)** and **Print on its own landscape page (wide tables)**. Your note
  is where you put your own abbreviations or interpretation.
- **Figures:** caption, note, and **Width (in)**. The height follows the width
  to keep the aspect ratio.
- **Headings:** level and text.
- **References:** heading text.

Move a block by dragging its handle, by the **↑** / **↓** tools, or with
**Alt+↑/↓** while it is focused. **Duplicate** makes a copy; **Remove**
deletes it. **Undo** / **Redo** (**Ctrl+Z**, **Ctrl+Y** or **Ctrl+Shift+Z**)
cover editing steps.

### Numbering and captions

Tables and figures are numbered **separately** in document order: Table 1,
Table 2… and Figure 1, Figure 2…; the numbers are generated, not part of the
caption text. Numbering updates automatically when you reorder, add or delete
blocks.

The **Template** controls how captions and text look:

| Template | Text / captions |
|---|---|
| **APA 7** | Times New Roman 12 pt, double-spaced text, APA-style captions (**Table 1** bold on its own line, italic title below; figures captioned above) |
| **Plain** | Calibri 11 pt, 1.15 line spacing, one-line captions (`Table 1. Title`) |

The **Number style** (also available on the Output page and stored as your
preference) controls how numbers and p-values are formatted in tables and on
the page:

| Style | Typical p-value rendering |
|---|---|
| **APA 7** | `p = .031`, `p < .001` (3 decimals, no leading zero) |
| **AMA (JAMA)** | `P = .03`, `.004` below .01, `P < .001`, `P > .99` |
| **NEJM** | `P = 0.03`, `0.004` below 0.01, `P<0.001`, `P>0.99` |
| **Exact** | 15 significant digits; p to 4 significant digits |

Pick the style your target journal asks for and keep it consistent across the
report.

### Page setup

**Page setup** sets **Paper** (A4 or US Letter), **Orientation** (portrait
or landscape), **Margins (in)** (0.4–2) and **Page numbers**. Wide tables can
be rotated individually with **Print on its own landscape page**; the setup
and block options apply to the preview, Word/PDF and HTML.

### Adding figures

A figure from **Output** or **Graph Builder** is added through **Publication
figure** (see next section) and **Add to report**, or by adding a figure block
from a compatible figure tool. In the report, set the figure **Width (in)**
to fit your journal's column width; the height follows from the aspect ratio.
Captions and notes are written in the figure's edit panel.

## Publication figures

The **Publication figure** button on any Plotly figure (Output results and
Graph Builder) opens a print-size figure dialog:

- **Preset** sizes: **Single column (85 × 65 mm)**, **1.5 column (120 ×
  85 mm)**, **Double column (175 × 110 mm)**, **Square (85 × 85 mm)**, **Slide
  16:9 (254 × 143 mm)**, or enter your own **Width**, **Height** and **Unit**
  (mm, cm, in, px);
- **Resolution**: 150 dpi (draft), 300 dpi (print), 600 dpi (line art), or
  1200 dpi;
- **Text size**: Auto (based on width: about 8 pt for single-column up to
  10 pt across a page) or a chosen point size from 6 to 24 pt;
- **Typeface**: Times New Roman (serif), Georgia, Palatino, Cambria, or Arial
  / Helvetica (sans);
- **Include the title** checkbox;
- action buttons: **Save PNG**, **Save SVG** (vector, stays sharp at any
  size and its text stays editable), **JPEG**, and **Add to report**;
- a live print-page preview with the previewed physical size and text size.
  The dialog warns if the raster image would be too large for PNG/JPEG; choose
  SVG or lower the resolution.

The dialog uses a white page background and journal-style serif/sans styling
when printing. The settings you choose are remembered for the next figure.

Smaller figure exports are available without the dialog: the figure **Export
▾** menu gives PNG, JPEG or SVG at 1×–4× scale, **Export as HTML**,
**Download CSV** of the plotted data, and **Copy Python code** to reproduce
the figure. **Expand** opens the interactive figure larger; **Esc** closes
menus/expanded views.

## Exporting the report

The **Export ▾** menu on the Report page:

| Format | Notes |
|---|---|
| **Word (.docx)** | Editable Word document with styled headings, tables with booktabs-like rules, footnotes and embedded figures |
| **PowerPoint (a slide per table)** | One slide per table for presentations |
| **PDF (print)…** | Opens the browser/OS print dialog with the paged report; choose *Save as PDF* |
| **HTML** | Self-contained web version of the formatted report |
| **Markdown** | Markdown text with the report's sections, tables and figures |
| **LaTeX** | LaTeX source for the report |
| **Tables as CSV (n)** | Each table as CSV |
| **Save to Output** | Adds the report content as blocks to the **Output** page (for export to HTML or further project saving) |

The report is saved automatically as you work. If saving fails (for example
the engine is temporarily offline), a banner says the report could not be
saved and that changes are kept in the window until it reconnects.

For the Output log as a whole, use **Export HTML** on the Output page. For
analysis code, **Copy code** on any result gives R or Python.

## A publication workflow

1. Ensure the dataset has **variable labels** and **value labels**
   (Variable View) so tables read properly.
2. Set the **Number style** and **Template** to match your journal before
   composing.
3. Build **Table 1** from **Curated → Table 1 — Baseline characteristics**.
4. Add the primary result tables from **Output** (**Add to report**) or
   **From analysis**.
5. Add figures through each figure's **Publication figure** dialog
   (**Add to report**).
6. Write **+ Heading** and **+ Text** sections around the tables and figures;
   add a **Page break** if the journal requires a structured layout.
7. Edit captions, footnotes and notes; set wide tables to landscape.
8. Insert **References** so methods citations are listed automatically.
9. **Export ▾** to **Word** (or PDF/LaTeX) and save a `.mishkah` project so
   the report can be reproduced and verified later.

## Checklist

- [ ] Variable and value labels defined; labels shown in the tables.
- [ ] Number style set consistently (APA 7 / AMA / NEJM / Exact).
- [ ] Sample sizes and missing data stated (footnotes or notes).
- [ ] Table footnote and own note explain abbreviations and stars.
- [ ] Figures sized for a journal column; text legible at print size.
- [ ] References block added; citations match the methods used.
- [ ] Export checked in the final format (Word/PDF).

Next article: [21. Graph cookbook](21-graph-gallery.md).
