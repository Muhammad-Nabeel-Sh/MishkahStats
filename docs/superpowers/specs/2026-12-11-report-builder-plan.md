# Report builder: plan and burden

Date: 2026-12-11
Status: Phases 0–2 implemented on 2026-12-11 (uncommitted); Phase 3 (live links) not started.
Question: should the Publication Tables page become a full report builder, and what would that cost?

## 1. Summary

The page already does the hard statistical part. It builds journal tables (gtsummary through R), collects tables from any analysis, Tabulation and the Output log, takes print-size figures from the graph builder, and exports to seven formats. What it lacks is the document around them. Reports exist only in memory, there are no text blocks, sections are not numbered, there is no page setup, and each of the seven exporters lays out the report in its own way.

Recommendation:

1. **Do a small Phase 0 first, whatever the decision.** Add one document model that all exporters render from, and save the report in the `.mishkah` project. Losing a report on reload is the biggest gap, and the fix is mostly plumbing (M).
2. **Then build a modest builder**: text and heading blocks, drag ordering, automatic table and figure numbers with captions, an APA template, page setup, and Word/HTML/PDF exports that match the preview in content and order. That is roughly M+M+M.
3. **Defer** live re-run links (L), user-managed citations (L), and cross-references inside text. Each is a real project, and each has a cheap interim version (described below).
4. **Leave out**: pixel-identical Word output, user-uploaded Word templates, a CSL style catalogue, and PowerPoint as a builder target.

Sizes: **S** ≈ 1–3 days, **M** ≈ 1–2 weeks, **L** ≈ 3+ weeks, including tests. These are relative estimates for one developer working with Claude, not commitments.

## 2. What exists today

### Naming: two different "tables" pages

| Sidebar label | Component | What it is |
|---|---|---|
| Data Tables | `frontend/src/lib/components/TablesPage.svelte` (2540 lines) | Prism-style typed data-entry tables. Analyses re-run live whenever a value changes. Tables are saved in the engine (`typed_tables`) and in `.mishkah`. |
| Publication Tables | `frontend/src/lib/components/ReportingPage.svelte` (805 lines) | The report workspace this plan is about. |

The brief called `TablesPage` the publication tables module. In fact it is a *source* of report content: its **Add tables to report** button calls `addResultTablesToReport`. It also matters as a precedent, for two reasons. It already does live re-runs, and it already persists to the engine and the project. A report builder can copy both patterns.

### The report store (`frontend/src/lib/stores.ts:121-175`)

- `ReportSection = { id, title, note?, columns, rows, cells?, source, footnote?, image? }`. A section is either a table (raw values, formatted at render time in the chosen number style) or a figure (a base64 300-dpi PNG with its print size in inches).
- A plain `writable<ReportSection[]>`, **in memory only**, documented as "cleared on reload". It is not saved in `.mishkah`. Closing the app loses the report.
- The operations are add, remove, update title/note, move up/down, and clear. There is no undo.
- `source` is a free string such as `output:<testId>`, `curated:summary_table`, `tab:<id>` or `figure`. It does **not** record the run id, the parameters or the dataset, so the section cannot be traced back or re-run.

### Entry points that add sections

- `ReportingPage`: the Curated tab (six R table types through `analyze({test_id: "r_<mode>"})`), From analysis (`GenericDialog captureTarget="report"`), and From output (`addResultTablesToReport(run.result, …)`).
- `OutputPage.svelte:206-218`: per table and per run.
- `TabulationPage.svelte:812`.
- `TablesPage.svelte:1269`.
- `PublicationExportDialog.svelte:180-210`: renders the figure off-screen with Plotly, stamps 300 dpi, and adds an image section.
- Shared helpers in `frontend/src/lib/tableUtils.ts`: `tableToSection` (line 174) and `addResultTablesToReport` (line 190).

That is six call sites. Changing the section shape touches all of them, but each is a one-line change once `tableToSection` absorbs it.

### Exporters (all in `ReportingPage.svelte`)

| Format | How | Engine/R? |
|---|---|---|
| Word (.docx) | `rFile("export_report", {format:"docx", …})` → `reporting_export_report` in `engine/r_scripts/reporting.R:330` (officer + flextable, booktabs theme) | **R** |
| PowerPoint | same R action, one slide per section | **R** |
| HTML | `reportHtml(false)`, a dark on-screen theme | no |
| Print / PDF | `reportHtml(true)` in `window.open` + `print()`, a white Times page | no (not R, contrary to the brief) |
| Markdown | `exportMarkdown`, figures as data URIs | no |
| LaTeX | `exportLatex`, booktabs; the figures are saved as separate PNGs | no |
| CSV | one file per table | no |

The engine side is thin: `engine/routers/report.py` (28 lines) plus the R action. Word and PowerPoint arrive as base64 and are saved through `downloadBase64` → `saveBlob`.

### Divergence already present

There are five hand-written layouts: the Svelte preview, the HTML string, Markdown, LaTeX, and R officer. They already disagree:

- **Notes.** In the preview and HTML the note sits above the table. LaTeX merges the note into the table foot ("Note. …"). Word puts it as a paragraph before the table. In PowerPoint the note is dropped whenever the section has a table or figure.
- **Figures.** LaTeX numbers figures; no other format numbers anything.
- **HTML export.** It uses a dark theme that matches the app, not the printed page.
- `exportReportHtml` builds a `parts` array it never uses (dead code, lines 291-305).
- `saveToOutput` hard-codes `style: "apa"` and `citations: []`.

This is the core risk of "export matches the preview". Without a shared model, every new feature (captions, numbering, text blocks) has to be written five times and drifts five ways.

### Things that help

- **R is bundled.** `engine/r/manifest.json` includes officer, flextable, gt, gtsummary, rmarkdown and knitr. pandoc, pagedown, quarto and TinyTeX are **not** bundled. Word output therefore needs no new dependency, but PDF through R would.
- **Analyses already return `citations: string[]`** (`engine/results.py:437`, `module_sdk.py`, `bayes_toggle.py`). Only the meta-analysis page shows them. That gives a methods reference list almost for free.
- **`verify_project` (`engine/project.py`) already re-runs every saved Output entry** and compares its numbers. This is the mechanism live links need.
- **`.mishkah` is a zip with a manifest and `FORMAT_VERSION`.** `typed_tables.json` was added to it recently, so the path for adding `reports.json` is known.
- **No public release yet.** The report shape can change now without migrating anyone's saved files, because reports are not saved today.

### Test coverage today

- `engine/tests_auto/test_report_export.py`: two export tests (a docx with footnotes and a figure, and a pptx slide count) plus two table-content tests. They are skipped when R is absent.
- No frontend unit tests cover the report store or any of the JS exporters. Vitest and Playwright are both set up.

## 3. The one design decision that drives everything

**What is the source of truth for layout?**

| Option | How | Pros | Cons |
|---|---|---|---|
| **A. A JSON document model; HTML is the reference renderer** (recommended) | A `ReportDoc` of typed blocks. One TS renderer produces the preview, HTML export and print/PDF from the same function. Word is a mapping of the same model in R officer. | One renderer for three outputs. PDF needs no R. The preview *is* the HTML. | Word stays a second renderer, kept equal by parity tests, not by construction. |
| B. Word is the truth, preview = rendered docx | Build the docx in R and preview it as images or HTML | Word is exactly right | Needs R for every preview refresh (slow, and R is a ~1 s subprocess per call). docx → preview needs LibreOffice or pandoc, which are not bundled. |
| C. Generate Word in TS (`docx` npm) instead of R | A model → docx in the frontend | Removes R from Word export. Faster. One language. | New dependency. Replaces proven officer/flextable code. Booktabs table styling must be redone by hand. |

**Recommendation: A, keeping R officer for Word.** C is worth looking at again only if R start-up time or bundle size becomes a problem. It is a swap behind the same model, so choosing A first doesn't block it.

"Match the preview" should be promised as **the same content, order, numbering, captions, notes and number formatting**, not as identical pixels. Word reflows text, and fonts differ by machine.

## 4. The pieces

Each piece covers what it involves, the files and engine parts it touches, the burden and risks, and what to cut or defer.

### 4.1 Document model and saving in the project (foundation)

**Involves.** Replace `ReportSection[]` with a `ReportDoc`:

```ts
interface ReportDoc {
  id: string; title: string; templateId: string; page: PageSetup;
  blocks: ReportBlock[];          // ordered
  version: 1;
}
type ReportBlock =
  | { kind: "heading"; id; level: 1 | 2 | 3; text }
  | { kind: "text"; id; text }                                   // limited markdown
  | { kind: "table"; id; caption; note?; footnote?; columns; rows; cells?; source: SourceRef }
  | { kind: "figure"; id; caption; note?; mediaId; widthIn; heightIn; source: SourceRef }
  | { kind: "pagebreak"; id };
type SourceRef = { kind: "output" | "curated" | "tabulation" | "datatable" | "figure";
                   label: string; testId?; datasetId?; params?; outputEntryId?; blockIndex? };
```

Persist it in the engine: a `reports` table in `engine/datasets.py`, modelled on `typed_tables`, and save it on edit with a debounce, as `TablesPage` does. Add `reports.json` plus `reports/media/<id>.png` to the `.mishkah` archive in `engine/project.py`, with dataset ids remapped on open the same way Output entries are. Figures go in as files, not base64 inside JSON.

**Touches.** `stores.ts`, `tableUtils.ts` (`tableToSection`), the six call sites, `ReportingPage.svelte`, `engine/datasets.py`, `engine/project.py`, a new router (or an extension of `routers/report.py`) for CRUD, `api.ts`, and `schemas.py`.

**Burden: M.**

Risks:

- **Migration.** Nothing is saved today, so there is no user data to migrate. There is only a code migration across the six call sites. The project format gains a file. Opening an older `.mishkah` just has no report. An *older app* opening a newer project silently ignores `reports.json`. Decide whether that is acceptable or whether it warrants a `FORMAT_VERSION` bump, which makes older apps refuse the file.
- **Size.** 300-dpi PNGs are 0.3–2 MB each. Ten figures make a noticeably larger project and a slower autosave. Store the media once and save the JSON alone on text edits.
- **Tests.** An engine round-trip test (save → export project → import → same doc, ids remapped) and store unit tests. Small.

**Cut or defer.** Multiple reports per project: model it (`id`), but show one in the UI at first.

### 4.2 Ordering, editing, text and heading blocks

**Involves.**

- Drag to reorder, keeping the ↑/↓ buttons for keyboard use.
- Insert heading, text and page-break blocks between any two blocks.
- Edit captions and notes inline.
- Undo/redo, using the snapshot pattern in `TablesPage` (`snapshotState` and `pushUndo`).
- Text blocks use a **small markdown subset**: paragraphs, bold, italic, bulleted and numbered lists, and super/subscript for statistics (italic *p*, χ²). `InlineText.svelte` already renders some inline markup, so extend that and avoid a rich-text editor.

**Touches.** `ReportingPage.svelte`, which should be split: the workspace becomes `ReportCanvas.svelte` with block components, and the sources panel stays. Also the markdown → HTML, LaTeX and officer mapping (officer needs `fpar`/`ftext` runs for bold and italic).

**Burden: M.**

Risks:

- Each inline style must be mapped in all renderers. Keep the subset small.
- Drag-and-drop accessibility.
- Tests: renderer unit tests per markup feature, and one Playwright reorder test.

**Cut or defer.**

- A WYSIWYG rich-text editor (Tiptap/ProseMirror): heavy, and it creates a second document model.
- Editing table cells in the report. It conflicts with live links and with "numbers come from the analysis". Allow caption, note, column header and row-label edits only, if any.

### 4.3 Table and figure numbering, captions, cross-references

**Involves.**

- **Numbering.** Tables and figures are numbered separately in document order, as a derived value that is never stored.
- **Captions.** Template-driven placement. In APA, the bold "Table 1" goes on its own line above an italic title, and the figure number and title also go above the figure.
- **Cross-references.** Text blocks contain tokens such as `[[tbl:<id>]]` or `@tbl:id`, which resolve to "Table 2" at render time. A picker inserts them.

**Touches.** The model, every renderer (HTML, LaTeX with `\label`/`\ref` for real refs, officer, Markdown), and the caption editor UI.

**Burden.** Numbering and captions **S–M**. Cross-references **M**.

Risks:

- **Double numbering.** Existing titles often start with "Table 1." (the R tables, the test fixtures, user habit). The model needs a separate `caption` with the number stripped, plus a one-off "strip a leading 'Table N.'" when a section is added.
- **Word numbers are plain text, not Word SEQ fields.** They will not update if the user reorders in Word. That is acceptable if stated.
- **Dangling references.** A cross-reference to a deleted block must render visibly (for example "Table ??") and be flagged in the UI.

**Cut or defer.** Defer cross-references to a later phase; numbering and captions alone give most of the value. Cut Word SEQ and REF fields (officer can write them, but they need a field refresh in Word and are fragile).

### 4.4 Templates (APA, journal styles)

**Involves.** A template is data:

- number style (the `numberStyle` store already has apa/ama/nejm/exact)
- body and heading fonts and sizes, line spacing
- table rules (booktabs) and caption placement and styling
- the "Note." footnote form
- heading levels and figure caption style
- for Word, a **reference .docx** with its styles, passed to `officer::read_docx(path)`

Ship **APA 7** and **Plain**, possibly **AMA** as a third. Journal-specific styles are mostly variations of these.

**Touches.** A new `frontend/src/lib/reportTemplates.ts`, the HTML renderer's CSS, `reporting.R` (choosing the reference docx and applying flextable styles from template fields), and new bundled assets `engine/r/templates/*.docx`. Bundled resources must be added to the Tauri bundle list.

**Burden: M** for two or three built-in templates. **L** if users can upload their own .docx template, because style-name mapping is fragile.

Risks:

- Preview/export drift on fonts. Times New Roman is not on every machine for the preview; embedding a web font affects only HTML.
- Reference docx files must be made by hand in Word and checked visually.
- Tests: one golden docx per template that checks style names in `document.xml`.

**Cut or defer.** Defer user-uploaded templates. Cut a "journal catalogue" (hundreds of styles); instead offer two or three base templates with editable fields (font, size, spacing).

### 4.5 Citations and references

There are two very different features here.

**(a) Methods and software references, automatic.** Collect `result.citations` from each block's source analysis, the R package citations behind curated tables (gtsummary, survival and so on, which `provenance.r_library()` already knows), and an app citation. Deduplicate them and emit a "References" block that the user can regenerate.
**Burden: S–M.** It needs the `SourceRef` to keep the citations, or a re-fetch. Formatting is plain strings as the analyses give them. Rendering them in APA format needs structured data, which the analyses don't provide. Accept the given strings.

**(b) User-managed bibliography.** Import BibTeX or RIS, cite in text, and format with CSL (citeproc-js is about 1 MB plus style files), with a references list rendered in every exporter.
**Burden: L**, and this space is already well served by Zotero and Mendeley, whose Word plugins users already have.

**Recommendation.** Build (a), and skip (b). Researchers write the paper in Word with their reference manager; the report builder's job is to produce correct tables, figures and methods text to paste into it.

**Touches (a).** `tableToSection` (keeping citations), the model, a "References" block kind, and the renderers.

### 4.6 Live links to analyses (re-run updates the report)

**Involves.**

- Each table block keeps a complete `SourceRef` with `testId`, `datasetId`, `params` and `blockIndex`, or an `outputEntryId`.
- A **Refresh** action re-runs the sources through `analyze` (the engine reuses the `verify_project` path) and replaces columns, rows and cells. It keeps the user's caption, note and position.
- Blocks show **"stale"** when the dataset has changed since the block was made. Datasets would need a modified stamp or a content hash.
- Figures would need the full graph spec (data request, layout and publication settings) stored, plus a headless re-render through `publicationFigure` and Plotly. That is a second, harder project.

**Touches.** `SourceRef` capture at all six call sites (`GenericDialog captureTarget="report"` must pass its params; Tabulation and Data Tables must pass their own configs), `engine/project.py`/`analyzer` for batch re-runs, dataset change tracking in `engine/datasets.py`, and the UI for stale badges and per-block and whole-report refresh.

**Burden.** **L** for tables. **L+** for figures.

Risks:

- **Shape changes.** After a re-run the result may have a different number of table blocks (`blockIndex` no longer matches), or a regression may lose a term. Detect this and ask; never silently replace with the wrong table.
- **Lost edits.** Any cell-level edits are lost, which is another reason not to allow them (4.2).
- **Hidden state.** Tabulation and Data Tables sources carry page-specific state that is not a plain `analyze` call. The first version could link only to Output and Curated sources.
- **Tests.** A heavy load. Re-runs need R for curated tables, so these are slow engine tests, plus a Playwright refresh test.
- **Expectations.** "Live" invites the expectation of automatic updates. Recommend **refresh on demand** with stale badges, not automatic re-runs; this matches how `verify_project` works.

**Cut or defer.** Defer the whole piece until 4.1–4.4 have shipped. Interim: record the full `SourceRef` from Phase 1 onward, even before refresh exists, so later reports can be linked. Cut live figures from the first version.

### 4.7 Page setup

**Involves.**

- Paper size (A4/Letter) and margins.
- Portrait or landscape.
- Header and footer text and page numbers.
- **Landscape for single wide tables**, which are common for regression and Table 1 with many strata.

The HTML side uses `@page` CSS (named pages for landscape sections). The Word side uses officer's `prop_section`/`page_size`/`block_section`.

**Touches.** The model, the HTML/print renderer, `reporting.R`, and a page-setup popover.

**Burden.** **S** for document-wide size, margins and orientation. **M** for per-block landscape and headers/footers.

Risks:

- Browser print engines honour named `@page` and running headers inconsistently. WebView2 (Chromium) is fine, but **the current `window.open` + `print()` path has not been checked inside the Tauri desktop shell**, where pop-ups may be blocked. This needs checking before relying on print for PDF.
- A preview that shows page breaks would need pagination in HTML (paged.js, about 100 KB, or a hand-written estimate). See 4.8.

**Cut or defer.** Defer running headers and footers beyond page numbers. Per-table landscape is worth keeping in the Phase 2 scope, because wide tables are the main reason people fight Word.

### 4.8 Word/PDF/HTML export that matches the preview

**Involves.**

- **One TS renderer**, `renderReportHtml(doc, template, mode: "screen" | "print")`, used for the canvas preview (inside a white "page" frame), HTML export and print/PDF. The Svelte canvas renders the same output for read-only parts and overlays editing controls.
- **Word**: `reporting.R` takes the *model* (blocks, template id, page setup), not pre-flattened sections, and maps each block kind to officer.
- **PDF**: print the print-mode HTML from the webview, which needs no R. Options, in order of preference:
  1. A Tauri webview print of a hidden window or iframe. This needs a check on Windows WebView2 and, later, macOS WKWebView.
  2. `pagedown::chrome_print`. It is not bundled and needs Chrome, so no.
  3. rmarkdown with LaTeX. It needs pandoc and TinyTeX (hundreds of MB), so no.
- **Markdown and LaTeX** stay, rewritten as renderers of the model. LaTeX gains real `\label`/`\ref`.
- **PowerPoint** stays as-is (one block per slide) and is **not** a builder target. Text and heading blocks either become title slides or are skipped.

**Touches.** A new `frontend/src/lib/reportRender/` (html.ts, markdown.ts, latex.ts, the shared numbering and caption logic), `ReportingPage.svelte`, `reporting.R`, and `routers/report.py`, if a dedicated endpoint with a typed schema replaces the generic `/api/r/file`.

**Burden: L.** It is the largest piece, because it includes rewriting all five existing exporters onto the model. It also removes the current drift, so part of it is paid for by Phase 0.

Risks:

- **R dependency for Word.** R is bundled, so the risk is not "R missing" but the cold start (~1–2 s) and officer/flextable version changes in a future `r-lock.json` bump. PDF and HTML stay R-free, so a broken R still leaves two good exports.
- **Keeping Word equal to the preview.** Enforce it with a **content-parity test**:
  1. Render a fixture doc to HTML and extract the text sequence (headings, captions, cells, notes).
  2. Render the same doc to docx and extract the same sequence from `word/document.xml`.
  3. Assert that the two sequences are equal.

  This catches ordering, numbering and footnote drift without comparing pixels.
- **Pagination.** Showing true page breaks in the preview means paged.js or similar. Recommend showing page-width "paper" with explicit page-break blocks only, and **not** live pagination in the first version.
- **Tests.** Parity tests per block kind and per template, about 10–15 engine tests behind the R skip, plus vitest snapshots for the HTML/Markdown/LaTeX renderers.

**Cut or defer.** Cut pixel parity and paginated preview. Defer PDF in Phase 1 if the Tauri print check fails; HTML → browser print remains the fallback.

### 4.9 Smaller items worth listing

- **Report → Output log** (`saveToOutput`): keep it, but derive it from the model and pass the real number style and citations. **S.**
- **Several reports per project** with a report switcher: **S** after 4.1. Defer.
- **Inserting from the canvas** ("+ Table from…" opening the existing source panel in context): **S**. A nice part of 4.2.
- **Accessibility**: a keyboard-reachable block toolbar, and figures with alt text (the caption is the default). **S**, but plan for it from the start.

## 5. Cross-cutting risks

| Risk | Where it bites | Mitigation |
|---|---|---|
| R for Word | 4.4, 4.8 | Keep HTML/PDF R-free. Word parity tests. Officer pinned via `r-lock.json`. |
| Export ≠ preview | 4.2–4.8 | One model, one HTML renderer for three outputs, a content-parity test for Word. Promise content parity, not pixel parity. |
| Migrating existing reports | 4.1 | None today: reports are in memory and unreleased. Doing 4.1 **before the first public release** keeps it free. After release, `reports.json` needs a version field and migrations. |
| Project format compatibility | 4.1 | Decide on a `FORMAT_VERSION` bump (open question 3). |
| Test load | all | Phase 0 adds the harness (fixture doc, renderers, parity test). Every later piece adds cases, not infrastructure. Expect about +40 vitest and +15 R-gated engine tests overall. |
| Project size and autosave cost | 4.1 | Media stored as files, saved once. Text edits save JSON only. |
| Scope creep toward a word processor | 4.2, 4.5 | Markdown subset, no WYSIWYG, no bibliography manager. The aim is "tables and figures ready for the manuscript", not "write the manuscript here". |
| `ReportingPage.svelte` growth | 4.2+ | Split it into canvas, blocks, sources panel and renderers in Phase 0. |

## 6. Suggested phased order

**Phase 0: foundation (M).** Worth doing even if the builder is never built.
- `ReportDoc` model, with `SourceRef` captured in full at all six call sites.
- Engine `reports` table and `.mishkah` `reports.json` plus media.
- Shared renderers (HTML screen/print, Markdown, LaTeX). R `export_report` takes the model.
- Fix the current drift (note placement, the dead code in `exportReportHtml`, the hard-coded APA in `saveToOutput`).
- A test harness with a fixture doc and the Word parity test.
- Check print/PDF inside the Tauri shell.

**Phase 1: an editable document (M).**
- Heading, text (markdown subset) and page-break blocks.
- Drag reorder, undo/redo.
- Separate caption from number, with automatic table and figure numbering.
- A white-paper preview.

**Phase 2: publication output (M).**
- APA 7 and Plain templates (reference docx files and HTML CSS).
- Page setup: size, margins, orientation, per-table landscape, page numbers.
- PDF via print.
- The automatic "Methods and software references" block (4.5a).

**Phase 3: links (L). Decide after Phase 2 ships.**
- Refresh tables from Output and Curated sources, stale badges, and handling of changed results.

**Later or never.**
- Cross-references inside text (M).
- Live figures (L+).
- Several reports per project (S).
- User-uploaded Word templates (L).
- A user bibliography with CSL (L).
- A paginated preview (M–L).
- TS-native docx (C in §3).

Rough total through Phase 2: **about 3 × M**, which is 4–6 weeks of focused work. Phase 3 adds about 3+ weeks.

## 7. Open questions for you

1. **Is the aim "tables and figures ready for the manuscript" or "write the report in the app"?** The first fits Phases 0–2. The second pulls in rich text, bibliography and pagination, and roughly doubles the cost.
2. **Should Phase 0 happen before the first public release?** It is the cheapest moment, because there are no saved reports to migrate. It does add a file to `.mishkah`.
3. **Project compatibility.** If someone opens a newer project in an older app, should the app refuse it (bump `FORMAT_VERSION`) or open it without the report?
4. **Is Word through R acceptable long-term,** or do you want Word generation without R (`docx` npm, §3 option C) on the roadmap?
5. **Which templates matter to your users:** APA 7 only, or also AMA/NEJM (which the number styles already include) or Vancouver?
6. **Live links.** Is refresh on demand with a stale badge enough, or is automatic re-run on data change expected?
7. **PowerPoint.** Keep it as a one-slide-per-block export only, or drop it once the builder exists?
8. **Naming.** With text blocks the page is more than "Publication Tables". Should it be renamed (for example "Report"), and should the sidebar label for Data Tables change to reduce the mix-up between the two "tables" pages?
