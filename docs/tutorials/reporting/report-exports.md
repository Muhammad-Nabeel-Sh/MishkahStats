# Exporting Word, PDF, PowerPoint, HTML, LaTeX and Markdown

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `clinical_example` ·
> **Manual links:** [Publication tables and exports — Exporting the report](../../manual/20-publication-tables-and-exports.md) · [Reports and graphs](../../manual/05-reports-and-graphs.md)

## Goal

Export the same report to multiple formats, compare what each preserves, and choose the right format for a journal, presentation or reproducible pipeline.

## Steps

1. Build or open a report with a title, a Table 1 block and at least one text/heading block on `clinical_example` (see Table 1 and Publication figure tutorials).
2. Press **Export ▾** on the Report toolbar (it is disabled while the report is empty). Choose **Word (.docx)**, save and open it in Word/LibreOffice; inspect headings, table rules/footnotes, figure caption and page setup.
3. Press **Export ▾** again and export **HTML**, **Markdown**, **LaTeX**, **PowerPoint (a slide per table)** and **PDF (print)…** one at a time (for PDF, choose Save as PDF in the print dialog). Open each and note layout/numbering differences.
4. Use **Export ▾ → Save to Output** to add the report content as blocks to Output, then on **Output** press **Export HTML** (next to **Runs**) for the full result log. Optional: export **Tables as CSV (N)**, which saves each table as a CSV file, if you need raw table data.
5. Compare: which formats are editable, which preserve pagination/figures, and which are best for submission vs presentation.

## What you should see

- **Word (.docx)** gives an editable document with styled headings, tables, footnotes and embedded figures in the template's fonts; **PowerPoint (a slide per table)** gives one slide per table; **PDF (print)** uses the print dialog with paged report and page setup/template styling; **HTML** is a self-contained web version; **Markdown** and **LaTeX** are plain-text/source versions; **Tables as CSV** exports each table's data; **Save to Output** adds report blocks to Output.
- Formatting differences: Word/PDF/HTML apply template fonts/spacing, caption placement, page setup and numbering; PowerPoint focuses on table slides; Markdown/LaTeX give source structure with less exact visual fidelity. Always open the exported file to check pagination, table headers and figure legibility.
- The report's Template (APA 7 vs Plain) and Number style (APA 7 / AMA / NEJM / Exact) are set before export and affect how p-values/numbers and captions render across formats; Page setup controls paper/margins/page numbers for paged formats.
- Output page **Export HTML** exports the complete result log (not just the report), including provenance badges and figures; `.mishkah` project saving is separate and needed for reproducibility.

## Common pitfalls

- Assuming all formats render identically; check tables/figures in the final format.
- Exporting before setting Template/Number style/Page setup, then manually reformatting in Word.
- Treating a Word/PDF report as the analysis record; also save the `.mishkah` project and code for reproducibility.

## Next steps

- [Adding references and managing numbering](references-numbering.md)
- [Saving and verifying a project with Verify](save-verify-project.md)
