# Universal "Add to report", publication figures, and a Graph Builder that keeps its chart

Status: approved approach (2026-12-11), design for review.

## Why

The report builder only takes Output results, Tabulation tables and Data
Tables today. Users build much of their write-up elsewhere: power analyses,
study designs, test descriptions and charts. Each of those should reach the
report in one click, from a button that looks and behaves the same everywhere.
Charts are the most-used piece, but the publication figure dialog (where Add to
report for figures lives) is buried in the export menu, and the Graph Builder
forgets the chart as soon as you leave the page.

## Goals

1. One **Add to report** button, the same component on every page that can add
   something, with the same "Added ✓" feedback.
2. New sources:
   - **Power & Sample Size Calculator**: the sample-size justification paragraph
     (the existing "protocol" text) plus a table of inputs and results.
   - **Study Designs**: the recommended design (name, rationale) as text; the
     bias checklist as a table. **Trial Design** and **Design of Experiments**:
     their result tables. (Including these two is my call: they are the other
     "study design" pages and already produce tables.)
   - **Test Catalog**: a methods paragraph for the test, its assumptions, and
     its citations.
3. **Publication figure** is its own button in every chart's header, next to
   the export menu. Add to report for figures stays inside that dialog.
4. **Graph Builder keeps its chart** when you leave the page and come back,
   for as long as the app is open. A fresh launch starts empty.
5. **Add to output** in the Graph Builder puts the chart into the Output log as
   a result of its own.

## Non-goals

- Hand-written methods wording per test (the catalog paragraph is assembled
  from the catalog's own text, and the user edits it in the report).
- Keeping Graph Builder charts between launches.
- Re-running a chart from Output (chart entries have no Re-run).
- Adding new block kinds to the report model. Everything becomes heading,
  text, table or figure blocks.

## Anti-goals

- A second, different-looking add button on some page.
- Made-up citations. A test with no known reference gets a paragraph without
  one, never a guessed reference.
- Report items that silently lose their origin: every block keeps a SourceRef.

## Constraints found in the code

- `lib/report/store.ts` already has `insertBlocks`, `addTable`, `addFigure`;
  blocks are `heading | text | table | figure | pagebreak | references`.
  Citations are full reference strings on table/figure blocks and are
  collected into the references list at render time.
- Text blocks carry no citations today. The catalog paragraph needs its
  references to reach the references list, so `TextBlock` gains an optional
  `citations?: string[]`, and `collectCitations` reads it. This is a model
  change (additive, old reports still load).
- Every chart goes through `FigureBlock.svelte`, which opens
  `PublicationExportDialog.svelte` (already has Add to report). So goal 3 is one
  change in `FigureBlock`, and it applies app-wide.
- Catalog entries (`FinderDefinition`) have no citations. Citations exist only
  in a few engine method modules (`CITATIONS` dicts in bayes, causal, meta,
  mixed, psych, survival, reporting methods; module manifests). Most core tests
  have none.
- `App.svelte` unmounts a page when you leave it, so page-local `$state` is
  lost. Graph Builder holds ~15 pieces of state locally.
- Output entries are `RunEntry` objects in the `runs` store, synced to the
  engine by `outputSync.ts`; a result's `blocks` can contain figure blocks,
  which `BlockRenderer` already draws.

## Approaches considered

**Universal button.** (a) One shared `AddToReportButton` component; each page
passes a function that returns the blocks to insert. (b) A separate button per
page. Picked (a): one look, one behaviour, and the per-page part is only "what
to add".

**Catalog paragraph.** (a) Assembled from the catalog entry: an opening
sentence from the explanation, the assumptions as a list, then citations.
(b) Methods wording written by hand for each of 100+ tests. Picked (a); the
user trims it in the report.

**Graph Builder memory.** (a) Kept in a store while the app is open. (b) Also
saved between launches. Picked (a), matching the fresh-start Output.

## Design

### Shared button

`lib/components/AddToReportButton.svelte`:

- Props: `build: () => ReportBlock[] | Promise<ReportBlock[]>`, `label`
  (default "Add to report"), `disabled`, `size` ("small" default).
- On click: calls `build`, inserts the blocks at the end of the report with
  `insertBlocks`, shows "Added ✓" for ~2 s, and offers a "View report" link
  that switches to the Reporting page. It does not jump pages by itself (the
  current Output button does; it changes to this behaviour too, so all pages
  agree).
- If `build` returns nothing it shows "Nothing to add".
- Helpers in `lib/report/store.ts` build blocks without inserting them:
  `makeHeading(text, level)`, `makeText(text, citations?)`,
  `makeTable(...)` (the existing `tableBlock`). Existing `addTable` /
  `addFigure` stay for current callers.

Existing Add to report buttons (Output, Tabulation, Data Tables) switch to the
shared component.

### Per page

- **Calculator.** Heading "Sample size", a text block with `protocolText`, and a
  table of the summary rows (the same rows `exportSummaryCsv` writes). Source
  kind `calculator`, params = the calculator inputs. Disabled until there is a
  result.
- **Study Designs.** Wizard results: heading with the design name and a text
  block with its rationale and key strengths/limitations (fields the page
  already shows). Bias checklist: a table of bias, domain, response. Source
  kind `other`, label "Study designs".
- **Trial Design, DOE.** Their result tables through `makeTable`, source kind
  `other`.
- **Test Catalog** (test detail view). A heading with the test name, then one
  text block:
  - Paragraph 1: "<Test name> was used to <first sentence of the explanation,
    lower-cased start>." When the explanation's first sentence does not read
    as a purpose, the paragraph is just that sentence.
  - "Its assumptions are:" followed by the `core_assumptions` items as a
    markdown list (the field is already list-like rich text; strip formatting
    the report's markdown subset does not support).
  - The block's `citations` come from a new engine endpoint (below).
  Source kind `other`, testId = the entry's `test_id`.

### Test citations endpoint

`GET /api/tests/{test_id}/citations` → `{ citations: string[] }`.

- Backed by `engine/data/test_citations.json`: `{ test_id: [reference, ...] }`.
- Seeded from the references already in engine code (the `CITATIONS` dicts and
  module manifests, mapped to the tests that use them) plus the original
  papers for the most common core tests (t-tests, ANOVA, chi-square, Fisher,
  Mann-Whitney, Wilcoxon, Kruskal-Wallis, Shapiro-Wilk, Pearson, Spearman,
  linear and logistic regression). Each added reference must be checked
  against the published source; if one cannot be checked it is left out.
- Unknown test → empty list. The catalog paragraph then has no citation.

### Publication figure button

In `FigureBlock.svelte`'s header, a visible "Publication figure" button next to
the export menu opens the same dialog. The menu entry goes away. It shows in
`bare` mode too (Graph Builder, Graph Explorer, Calculator).

### Graph Builder memory

A store `lib/graphBuilderState.ts` holding the builder's settings (dataset,
chart type, mappings, options, theme, title, and the rest of the page's
persistent `$state`). The page reads it on mount and writes to it on change.
It lives in memory only, so a relaunch starts empty. If the dataset in the
store no longer exists, the builder resets to empty.

### Add to output

A Graph Builder button "Add to output" next to Publication figure. It appends a
`RunEntry` to `runs`:

- `testId: "graph"`, `title`: the chart title, or the chart type and variables.
- `result.blocks`: the figure block the builder draws (same spec), plus the
  chart settings in `params` for traceability.
- Saved and exported with Output like any result. OutputPage hides Re-run for
  `testId === "graph"`.
- Feedback: "Added to Output ✓".

## Left to the builder

- Exact wording and placement of "View report" feedback.
- Which Study Designs fields make up the rationale text.
- How to split the first sentence of an explanation.
- Which Graph Builder `$state` values are settings versus transient UI (open
  menus, hover) — only settings go in the store.

## Testing

- Unit: block builders (`makeText` with citations; catalog paragraph assembly
  from a sample definition, including one with no assumptions); citations
  reach the references list from a text block; `AddToReportButton` inserts the
  blocks and shows feedback.
- Engine: citations endpoint returns the seeded list and `[]` for an unknown
  test.
- Graph Builder store: settings survive unmount/remount; a missing dataset
  resets.
- Output: a graph entry renders its figure and shows no Re-run.
- In the app: add one item from each page, check the report preview and the
  references list; leave and return to the Graph Builder; add a chart to
  Output.
