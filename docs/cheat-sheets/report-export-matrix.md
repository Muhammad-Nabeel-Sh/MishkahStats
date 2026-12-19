# Report export matrix

What each **Report → Export ▾** choice produces and where to use it. Details: [Publication tables and exports](../manual/20-publication-tables-and-exports.md), [Reports and graphs](../manual/05-reports-and-graphs.md). Try the [Report export tutorial](../tutorials/reporting/report-exports.md).

| Export | Best for | Preserves | Notes / checks |
|---|---|---|---|
| **Word (.docx)** | Journal submission, co-author editing, thesis chapters | Styled headings, table rules/footnotes, embedded figures, captions, page setup | Open in Word/LibreOffice to check pagination, headers, figure legibility; figures embedded at 300 dpi (guide) |
| **PowerPoint** | Presentations/journal club | One slide per table (report blocks) | Editable slides; check table size/fonts/overflow; not a substitute for full report |
| **PDF (print)...** | Final reading copy, submission PDF | Paged layout with template/page setup/page numbers; uses browser/OS print dialog → Save as PDF | Check page breaks, landscape pages, images embedded at print resolution, hyperlinks |
| **HTML** | Web posting, sharing viewable report | Self-contained styled report with tables/figures | Works in browser; layout may reflow responsively vs paged formats |
| **Markdown** | Reproducible text, GitHub/editors, conversion pipelines | Headings, bold/italic/code/math, lists, tables, figure references | Plain-text source; visual styling depends on renderer; markdown syntax `**bold**`, `*italic*`, `$math$` |
| **LaTeX** | Academic manuscripts/Overleaf | Source structure, tables, figures, math/captions | Requires LaTeX toolchain/packages; inspect tables/figure paths before compiling |
| **Tables as CSV** | Data re-use, supplementary files, custom formatting | Table data rows/columns | Does not include report text/captions; check labels/number formatting |
| **Save to Output** | Keeping report content inside Output log/project | Adds report content as blocks to Output; export Output via **Export HTML** | Output log includes provenance/validity badges; not identical to formatted report |
| **Output → Export HTML** | Full analysis audit log | All Output results, badges, figures, tables | Larger than report; useful for audit/review, not journal formatting |
| **Copy code** (per result/figure, not Report menu) | Reproducibility outside app | R or Python script that calls app engine on `data.csv` | Needs matching data.csv/engine/package versions; see [Exporting code](../tutorials/reporting/export-code.md) |

**Template & numbering differences (affect preview and exports):**

| Setting | Options | Effect |
|---|---|---|
| **Template** | APA 7 (Times New Roman 12 pt, double-spaced; table captions above; APA table styling) vs Plain (Calibri 11 pt, 1.15 spacing, one-line `Table 1. Title` captions) | Typography/spacing/caption layout; also applies to Word/PDF/HTML |
| **Number style** | APA 7 (`p = .031`, `p < .001`), AMA (`P = .03`, `P < .001`), NEJM (`P = 0.03`, `P<0.001`), Exact (15 significant digits) | Number/p-value formatting only (not fonts/spacing) |
| **Page setup** | Paper size (A4/Letter), orientation portrait/landscape, margins, page numbers | Paged preview/Word/PDF/HTML layout |
| **Table caption / footnote / Your note** | Auto-numbered caption; inherited analysis footnote; custom note after it | Numbering automatic and updates on reorder/add/delete; tables/figures numbered separately |
| **Figure** | Insert via **Publication figure → Add to report**; caption, note, width | APA 7 puts figure captions above the figure (as for tables), Plain puts them below; **Save PNG** only downloads, doesn't insert/number |

**Pre-export checklist:** set Title/Template/Number style/Page setup → build Table 1 from curated source → add results from Output/analysis → insert publication figures via **Add to report** → edit captions/notes → insert References (if citations used) → export Word/PDF/etc → **open the exported file** and inspect pagination, headers, figures and numbering → save `.mishkah` project for reproducibility (see [Save & Verify tutorial](../tutorials/reporting/save-verify-project.md)). Full checklist in [Publication tables and exports](../manual/20-publication-tables-and-exports.md#a-publication-workflow).
