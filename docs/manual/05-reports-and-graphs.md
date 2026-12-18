# 5. Reports and graphs

The **Reporting** group of the navigation rail builds figures and publication
documents:

- **Graph Builder** — create a chart from any dataset.
- **Graph Explorer** — browse and adjust teaching graphs.
- **Report** — assemble a formatted document of tables and figures.
- **Tabulation** — generate standard summary tables.

## Graph Builder

**Graph Builder** builds a chart step by step. Its left rail holds the
dataset, the chart choice and the chart's roles; the right side renders the
preview and holds the options.

1. **Choose a dataset.** The **Dataset** drop-down lists your saved datasets.
   If one is already active it is selected.
2. **Choose a chart.** Press the chart button to open the chart picker. The
   app offers dozens of chart types (87 at present) in groups such as
   distribution, comparison, relationship, time series, survival, quality and
   more. Each thumbnail has a name and category.
3. **Fill the variables.** With a chart chosen, the required roles appear
   (for example **X**, **Y**, a grouping **Color**, size or facet). You can
   drag a variable chip from the chip row above onto a role box, or pick it
   from the role's drop-down. Required roles are marked `*`. For charts that
   accept several series, switch between **One X / Y** and **Several series**
   and fill each series card; **+ Add series** adds one (up to 30), and the
   **All numeric** buttons place the remaining numeric columns automatically.
4. **Render.** Press **Render**. While the engine draws the chart you can
   press **Cancel**.
5. **Adjust options.** With a chart shown, options appear in groups to the
   right:
   - **Chart-specific** — options defined by the chart type, such as bins,
     marginal plots or transform for a histogram, fit lines for a scatter
     plot, and so on;
   - axis titles, scales, tick formats, limits and tick appearance;
   - **Titles & fonts** — title, subtitle, axis and legend titles, font
     families and sizes, bold title;
   - **Legend & color** — legend position, **Theme** (**dark** for screen, or
     **light (print)** for a white, print-ready figure), palette, colourscale
     for heatmap-type charts, and individual series colours;
   - **Values & markers** — **Data labels** (with position, what to show, and
     decimal places), marker visibility;
   - **Aggregation** — how to summarise repeated values (for example mean or
     sum on bar/line charts);
   - **Overlays** — reference lines and annotations where the chart supports
     them.

   Changing an option re-renders the preview.
6. **Use the figure.** The preview's figure controls provide:
   - **Expand** — view the chart larger;
   - **Publication figure** — open a print-size export dialog: choose a size
     (or preset), width/height/unit, resolution (150/300/600/1200 dpi), text
     size, typeface and whether to include the title. It previews the page,
     then saves **PNG**, **SVG** (vector) or **JPEG**, or adds it to the
     report;
   - **Export ▾** — PNG, JPEG or SVG at 1×–4× scale, **Export as HTML**,
     **Download CSV** of the plotted data, or **Copy Python code**.

Graph Builder remembers its settings, so the chart you were building is
restored when you return to the page.

## Graph Explorer

**Graph Explorer** is a library of interactive teaching graphs (76 in about
ten categories). The left rail lists categories with counts and a
**Search graphs…** box. The **All** view lists every graph. Select a graph to
show it in the centre with its controls on the right:

- **Controls** — adjust the parameters of the graph (sliders, selectors,
  checkboxes depending on the graph). The preview updates;
- **Reset controls** — return every control to its default;
- **Interpretation & Guidance** — explanatory boxes below the graph that
  change with your control settings.

The graphs are self-contained demonstrations, not analyses of your dataset;
use them to explore a concept, then run the corresponding analysis from
**Analyze**.

## Report

The **Report** page assembles a publication-style document from tables and
figures. Its toolbar contains:

- the **report title** field;
- **Undo** and **Redo** (with **Ctrl+Z** / **Ctrl+Y**);
- **Template** — **APA 7** (Times New Roman 12 pt, double-spaced text, APA
  table and figure captions) or **Plain** (Calibri 11 pt, 1.15 spacing, one-line
  captions);
- the **number style** selector (APA, AMA, NEJM);
- **Page setup** — paper (A4 or US Letter), orientation (portrait or
  landscape), margins in inches (0.4–2), and **Page numbers**;
- **Choose dataset…** — switch the active dataset used by curated tables;
- **Export ▾** — **Word (.docx)**, **PDF (print)…** (opens the print dialog
  with the paged report), **HTML**, **Markdown**, **LaTeX**, **PowerPoint**
  (one slide per table), **Tables as CSV (n)**, and **Save to Output**;
- **Clear** — empties the report after a confirmation (**Keep** cancels);
- **Undo** restores a cleared report.

The report is saved automatically as you edit it. If saving fails while the
engine is offline, a banner says so and the changes stay in the window until
it reconnects.

### Adding content

The left panel has three source tabs:

- **Curated** — build a standard table from controls:
  - *Table 1 — Baseline characteristics* (grouping variable, variables, and
    p-value / Overall / N / 95% CI / Difference / FDR p options);
  - *Cross-tabulation* (row and column variables, percentages, p-value);
  - *Continuous outcome by group* (outcome, group-by, p-value);
  - *Regression table*;
  - *Survival summary (median by group)* (needs a time and event-status
    variable).

  Set the controls and press **Generate & add**.
- **From analysis** — search the analysis catalogue, choose an analysis,
  configure it in the dialog, and its tables are added to the report.
- **From output** — pick a result from the current Output log and press
  **Add tables** to bring in every table from it.

You can also add from elsewhere:

- **Add to report** buttons on the Output page (a result's tables), on
  **Tabulation** (a table), on **Data Tables** (its result tables), on the
  **Test Catalog** detail page (methods references) and on Study Designs;
- from figures: use **Publication figure** in any result's figure controls
  and press **Add to report** there, or add figures created in Graph Builder.

### Editing the canvas

The report canvas displays the formatted pages. The empty report offers
**+ Heading** and **+ Text** buttons; once there is content, press a `+`
button between blocks to insert a **Heading** (level 1–3), **Text**, **Page
break** or **References** list.

Every block has a hover toolbar:

- drag the handle (or press **Alt+↑/↓**) to move it; or use the **↑** / **↓**
  buttons;
- duplicate or remove it;
- for **Heading** — level and text;
- for **Text** — plain text with lightweight Markdown (`**bold**`, *italic*,
  `code`, `$maths$`, lines starting with `- ` or `1. ` become lists);
- for **Table** — caption (tables are numbered automatically), the analysis
  footnote, your own note, and **Print on its own landscape page** for wide
  tables;
- for **Figure** — caption, note, and **Width (in)**; the height follows the
  width;
- for **References** — heading text; it automatically lists the methods
  references of every analysis in the report, in order of first use, and
  updates as tables are added or removed.

The template controls numbering, fonts, captions and heading sizes in the
preview and in exported files.

## Tabulation

**Tabulation** generates ready-made summary tables without the full report
flow. Choose a section from the list (**Descriptive Tabulation**, **One-way
& Two-way Tables**, **Cross-Tabulation**, **Diagnostic Accuracy**,
**Agreement Tables**, **Regression Summary**, **Effect Sizes**, **Survival /
Life Tables**, **Multiple Testing**, **Power Curve Summary**, **Post-Hoc
Tables**, **Educational Modules**, **APA / Journal Export**), then a specific
table. Depending on the table choose variables, bins, aggregation or other
options and run it. Every output has **Add to report**.

## Practice

1. Open **Graph Builder**, choose a dataset, pick a chart, assign the roles
   and press **Render**.
2. Open **Publication figure**, pick a preset, and press **Add to report**.
3. Open **Report**, give it a title, choose **APA 7**, and add a **+ Heading**
   and a **+ Text** paragraph.
4. From **From output**, add the tables of your latest result.
5. From **Export ▾**, choose **Word (.docx)** or **PDF (print)…**.

See [Reports and code](../guide/reporting.md) for details on publication
tables and exported code.

Next article: [6. Calculators and design tools](06-calculators-and-design-tools.md).
