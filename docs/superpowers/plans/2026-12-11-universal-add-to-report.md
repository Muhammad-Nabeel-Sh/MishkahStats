# Universal Add to Report Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One shared Add to report button across the app (calculator, study designs, trial design, DOE, test catalog, plus the existing Output/Tabulation/Data Tables), a header Publication figure button on every chart, a Graph Builder that keeps its chart while the app is open, and Add to output for Graph Builder charts.

**Architecture:** Logic lives in small TypeScript modules with unit tests (`lib/report/blocks.ts`, `lib/report/methods.ts`, `lib/graphBuilderState.ts`); Svelte components stay thin. The engine gains one read-only endpoint backed by a JSON file of checked references.

**Tech Stack:** Svelte 5 runes, TypeScript, vitest (jsdom where needed), FastAPI, pytest.

**Spec:** `docs/superpowers/specs/2026-12-11-universal-add-to-report-design.md`

## Global Constraints

- Branch: `export-save-dialog`. Commit after each task; never commit `Tidy vs Wide/`. Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- No new report block kinds. Content becomes `heading | text | table | figure` blocks; every table/figure/text block from a page carries a `SourceRef`.
- `TextBlock` gains optional `citations?: string[]`; old saved reports (no field) must still load and render.
- Button label "Add to report"; success feedback "Added ✓" for about 2 s with a "View report" link; empty result shows "Nothing to add". The button never switches page by itself.
- Graph Builder label "Add to output", feedback "Added to Output ✓". Output entries from it use `testId: "graph"` and show no Re-run.
- Publication figure button label "Publication figure".
- Never add a reference that was not checked against its published source. Unknown test → `[]`.
- Graph Builder memory is in-memory only (module-level store), never written to disk or the engine.
- Frontend checks: `cd frontend && npx vitest run` (all pass) and `npx svelte-check --threshold error` (no new errors beyond the 28 present before this plan). Engine: `cd engine && .venv/Scripts/python -m pytest tests_auto -q -k <name>`.
- Do not touch the dev engine on port 8765 or `.devdata`.

## Review Focus

1. A test catalog entry with `test_id: null` (catalog-only) → paragraph still added, no citations request is made, no error.
2. A catalog entry with empty `explanation` or `core_assumptions` → no "undefined", no empty "Its assumptions are:" heading line.
3. Rich text in catalog fields (bold, `$tex$`, bullets "•", HTML-ish tags) → reaches the report as the report's markdown subset, with stray tags removed.
4. Leaving Graph Builder mid-render, or after the dataset it used was deleted → returning shows an empty builder, not a crash or a stale dataset id.
5. The same citation string on a text block and a table block → listed once in References.

---

### Task 1: Report blocks helpers and text-block citations

**Files:**
- Modify: `frontend/src/lib/report/model.ts` (`TextBlock` gains optional `citations?: string[]` and `source?: SourceRef`; `collectCitations` at ~160)
- Create: `frontend/src/lib/report/blocks.ts`
- Modify: `frontend/src/lib/report/store.ts` (`tableBlock` moves to `blocks.ts` and is re-exported from `store.ts`)
- Test: `frontend/src/lib/report/blocks.test.ts`

**Interfaces:**
- Produces (in `blocks.ts`): `headingBlock(text: string, level?: 1|2|3): HeadingBlock` (default 2); `textBlock(text: string, citations?: string[], source?: SourceRef): TextBlock` (omits `citations` when empty and `source` when not given); `tableBlock(...)` (unchanged signature, moved); `tablesFromResult(result, source, note?): TableBlock[]` (the block-building half of `addTablesFromResult`, which now calls it); `addBlocksToReport(blocks: ReportBlock[]): number` (calls `insertBlocks`, returns `blocks.length`).

- [ ] **Step 1: Write the failing tests**

```ts
test("textBlock keeps citations and drops an empty list", () => {
  expect(textBlock("x", ["A"]).citations).toEqual(["A"]);
  expect("citations" in textBlock("x", [])).toBe(false);
});
test("collectCitations reads text blocks and de-duplicates across kinds", () => {
  const t = textBlock("p", ["Ref A", "Ref B"]);
  const tb = tableBlock({ title: "T", columns: [], data: [] } as any, { kind: "other", label: "x" }, { citations: ["Ref A"] });
  expect(collectCitations([t, tb])).toEqual(["Ref A", "Ref B"]);
});
test("a saved text block without citations still collects nothing", () => {
  expect(collectCitations([{ kind: "text", id: "1", text: "p" } as any])).toEqual([]);
});
test("addBlocksToReport appends and returns the count", () => { /* clearBlocks(); add 2; get(report).blocks.length === 2 */ });
test("tablesFromResult keeps blockIndex and the result's citations", () => { /* two table blocks + one text block → 2 TableBlocks, blockIndex 0,1 */ });
```

- [ ] **Step 2: Run** `npx vitest run src/lib/report/blocks.test.ts` — expect FAIL (module missing).
- [ ] **Step 3: Implement** the interfaces above; `collectCitations` includes `kind === "text"`.
- [ ] **Step 4: Run** the new test file and `src/lib/report` — expect PASS (existing store/render tests still pass).
- [ ] **Step 5: Commit** "Report: text blocks can carry citations; shared block helpers".

### Task 2: Shared AddToReportButton and the existing buttons

**Files:**
- Create: `frontend/src/lib/components/AddToReportButton.svelte`
- Modify: `OutputPage.svelte` (~257-267, button ~502), `TabulationPage.svelte` (~812, ~1768), `TablesPage.svelte` (~1269, ~1787)

**Interfaces:**
- Consumes: `addBlocksToReport`, `tablesFromResult`, `tableBlock` (Task 1).
- Produces: `<AddToReportButton build={() => ReportBlock[] | Promise<ReportBlock[]>} label?="Add to report" disabled?={false} small?={true} />`. States: idle → "Adding…" (while a Promise resolves) → "Added ✓" + "View report" link (sets `currentPage` to `"reporting"`) for 2000 ms, or "Nothing to add" for 2000 ms when `build` returns `[]`, or the error message when `build` throws.

- [ ] **Step 1: Implement** the component (styles match the existing `ghost small` buttons).
- [ ] **Step 2: Replace** the three existing buttons. Output no longer calls `currentPage.set("reporting")`. Remove the now-unused `addToReport`/`addRunTablesToReport`/status-text code they replace.
- [ ] **Step 3: Run** `npx vitest run` and `npx svelte-check --threshold error` — all tests pass, no new errors.
- [ ] **Step 4: Commit** "Report: one Add to report button, shared by Output, Tabulation and Data Tables".

### Task 3: Engine endpoint for a test's references

**Files:**
- Create: `engine/data/test_citations.json`
- Modify: `engine/routers/tests.py` (new route next to `/api/finder/definition/{test_id}`)
- Modify: `frontend/src/lib/api.ts` (`getTestCitations`)
- Test: `engine/tests_auto/test_test_citations.py`

**Interfaces:**
- Produces: `GET /api/tests/{test_id}/citations` → `{"citations": list[str]}` (200, `[]` for unknown ids, never 404). Frontend `getTestCitations(testId: string): Promise<string[]>`.

Candidate references (verify each against the publisher's or PubMed/JSTOR record before adding; drop any that do not match exactly). Registry ids confirmed: `independent_ttest`, `one_sample_ttest`, `paired_ttest`, `welch_ttest`, `one_way_anova`, `welch_anova`, `mann_whitney`, `wilcoxon_paired`, `one_sample_wilcoxon`, `kruskal_wallis`, `chi_square_gof`, `chi_square_2x2`, `chi_square_independence`, `fisher_exact_test`, `pearson_correlation`, `spearman_correlation`, `logistic_regression`; find the Shapiro-Wilk id in `TEST_REGISTRY`.

- Student. The probable error of a mean. Biometrika. 1908;6(1):1-25. — t-tests (independent, one-sample, paired)
- Welch BL. The generalization of "Student's" problem when several different population variances are involved. Biometrika. 1947;34(1-2):28-35. — welch_ttest
- Fisher RA. Statistical Methods for Research Workers. Edinburgh: Oliver and Boyd; 1925. — one_way_anova
- Welch BL. On the comparison of several mean values: an alternative approach. Biometrika. 1951;38(3-4):330-336. — welch_anova
- Mann HB, Whitney DR. On a test of whether one of two random variables is stochastically larger than the other. Ann Math Stat. 1947;18(1):50-60. — mann_whitney
- Wilcoxon F. Individual comparisons by ranking methods. Biometrics Bulletin. 1945;1(6):80-83. — wilcoxon_paired, one_sample_wilcoxon, mann_whitney
- Kruskal WH, Wallis WA. Use of ranks in one-criterion variance analysis. J Am Stat Assoc. 1952;47(260):583-621. — kruskal_wallis
- Pearson K. On the criterion that a given system of deviations from the probable in the case of a correlated system of variables is such that it can be reasonably supposed to have arisen from random sampling. Philos Mag. 1900;50(302):157-175. — chi-square tests
- Fisher RA. On the interpretation of χ² from contingency tables, and the calculation of P. J R Stat Soc. 1922;85(1):87-94. — fisher_exact_test
- Pearson K. Mathematical contributions to the theory of evolution. III. Regression, heredity, and panmixia. Philos Trans R Soc Lond A. 1896;187:253-318. — pearson_correlation
- Spearman C. The proof and measurement of association between two things. Am J Psychol. 1904;15(1):72-101. — spearman_correlation
- Shapiro SS, Wilk MB. An analysis of variance test for normality (complete samples). Biometrika. 1965;52(3-4):591-611. — Shapiro-Wilk
- Cox DR. The regression analysis of binary sequences. J R Stat Soc B. 1958;20(2):215-242. — logistic_regression

Also map the references already in engine code (`CITATIONS` dicts in `bayes_methods.py`, `causal_methods.py`, `meta_methods.py`, `mixed_methods.py`, `psych_methods.py`, `survival_methods.py`, `_CITATIONS` in `corr_poly_methods.py`, and `modules/*/module.json`) to the test ids that cite them in their results; copy the strings exactly.

- [ ] **Step 1: Write the failing tests**

```python
def test_known_test_returns_its_references(client):
    r = client.get("/api/tests/mann_whitney/citations")
    assert r.status_code == 200
    assert any(c.startswith("Mann HB, Whitney DR.") for c in r.json()["citations"])

def test_unknown_test_returns_empty_list(client):
    r = client.get("/api/tests/no_such_test/citations")
    assert r.status_code == 200 and r.json() == {"citations": []}

def test_every_key_is_a_registered_test():
    data = json.loads((ENGINE / "data/test_citations.json").read_text(encoding="utf-8"))
    assert set(data) <= set(TEST_REGISTRY)
```

(Use the same client fixture as `tests_auto/test_finder.py`.)
- [ ] **Step 2: Run** `pytest tests_auto/test_test_citations.py -q` — expect FAIL (404).
- [ ] **Step 3: Implement** the route (load the JSON once, lazily) and the JSON; add `getTestCitations` to `api.ts` (returns `[]` on any error).
- [ ] **Step 4: Run** the test file — PASS.
- [ ] **Step 5: Commit** "Engine: references for each test, for methods paragraphs".

### Task 4: Test Catalog methods paragraph

**Files:**
- Create: `frontend/src/lib/report/methods.ts`
- Modify: `frontend/src/lib/components/TestDetail.svelte` (button in the detail header)
- Test: `frontend/src/lib/report/methods.test.ts`

**Interfaces:**
- Consumes: `headingBlock`, `textBlock` (Task 1), `getTestCitations` (Task 3), `FinderDefinition` (`lib/types.ts`).
- Produces: `methodsText(def: FinderDefinition): string`; `methodsBlocks(def: FinderDefinition, citations: string[], source?: SourceRef): ReportBlock[]` → `[headingBlock(def.name, 2), textBlock(methodsText(def), citations, source)]`; `plainMarkdown(rich: string): string` (strips HTML tags, turns "•"/"·" bullets into "- ", keeps `**bold**`, `*italic*`, `` `code` ``, `$tex$`).

Paragraph rule: `"<name> was used."`, then a space and the first sentence of `plainMarkdown(explanation)` (split at the first `. ` followed by an uppercase letter, or the whole text if none) when the explanation is non-empty. Then, if assumptions exist: a blank line, `"Its assumptions are:"`, and each non-empty line of `plainMarkdown(core_assumptions)` as `- item` (strip any existing bullet or number prefix).

- [ ] **Step 1: Write the failing tests**

```ts
const def = { name: "Mann-Whitney U Test", test_id: "mann_whitney",
  explanation: "Compares two independent groups using ranks. It is robust to outliers.",
  core_assumptions: "• Independent observations\n• **Ordinal** or continuous outcome", /* other fields null */ } as FinderDefinition;
test("paragraph names the test and uses the first sentence", () => {
  expect(methodsText(def)).toMatch(/^Mann-Whitney U Test was used\. Compares two independent groups using ranks\.\n\nIts assumptions are:\n- Independent observations\n- \*\*Ordinal\*\* or continuous outcome$/);
});
test("no assumptions → no assumptions line", () => {
  expect(methodsText({ ...def, core_assumptions: null })).not.toContain("assumptions");
});
test("empty explanation → just the name sentence, never 'undefined'", () => {
  expect(methodsText({ ...def, explanation: null, core_assumptions: null })).toBe("Mann-Whitney U Test was used.");
});
test("html tags are removed", () => { expect(plainMarkdown("<b>x</b><br/>y")).toBe("x\ny"); });
test("methodsBlocks carries citations on the text block", () => {
  const [h, t] = methodsBlocks(def, ["Ref"]);
  expect(h.kind).toBe("heading"); expect((t as TextBlock).citations).toEqual(["Ref"]);
});
```

- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Implement** `methods.ts`; in `TestDetail.svelte` add `<AddToReportButton build={...}>` in the detail header: `build` fetches citations only when `detail.test_id` is set, else uses `[]`, and returns `methodsBlocks(detail, citations, source)` with source `{ kind: "other", label: "Test catalog", testId: detail.test_id ?? undefined }`.
- [ ] **Step 4: Run** tests and svelte-check — PASS.
- [ ] **Step 5: Commit** "Test catalog: add a test to the report as a methods paragraph with its references".

### Task 5: Calculator, Study Designs, Trial Design and DOE

**Files:**
- Modify: `CalculatorPage.svelte` (near Copy protocol / CSV buttons ~1262), `StudyDesignsPage.svelte` (detail view ~1077, bias checklist section), `TrialDesignPage.svelte` (Results ~139), `DoeDesignerPage.svelte` (results ~178)
- Create: `frontend/src/lib/report/pageBlocks.ts`
- Test: `frontend/src/lib/report/pageBlocks.test.ts`

**Interfaces:**
- Consumes: Task 1 helpers, `AddToReportButton` (Task 2).
- Produces:
  - `calculatorBlocks(result: Result, typeLabel: string, params: Record<string, unknown>): ReportBlock[]` → `headingBlock("Sample size", 2)`, `textBlock(<the text block containing "**Sample Size Justification**", with that bold title line removed>)` when present, and the table titled "Summary" (else the first table) via `tableBlock`, source `{ kind: "calculator", label: \`Power & sample size: ${typeLabel}\`, params }`. Returns `[]` when the result has neither.
  - `designBlocks(design: { name: string; sections?: { definition?: string; when_to_use?: string; assumptions?: string[] } }): ReportBlock[]` → heading = design name; text = `plainMarkdown(definition)`, blank line, `plainMarkdown(when_to_use)`, then "Assumptions:" + `- item` lines when present (skip missing parts).
  - `checklistBlock(designName: string, biases: { label: string; risk?: string }[], responses: Record<string, string>, keyOf: (b) => string): TableBlock` → caption `Bias checklist: ${designName}`, columns `Bias`, `Risk`, `Response`; response defaults to "Not answered".
  - Trial Design and DOE use `tablesFromResult(result, { kind: "other", label: "Trial design" | "Design of experiments" })`.

- [ ] **Step 1: Write failing tests** for `calculatorBlocks` (justification + Summary table → 3 blocks, table source kind `calculator`; result with no text and no table → `[]`), `designBlocks` (missing `when_to_use` → no blank double paragraph; assumptions listed), `checklistBlock` (unanswered → "Not answered", row order kept).
- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Implement** `pageBlocks.ts` and place one `AddToReportButton` per spot: Calculator results header (disabled without a result); Study Designs detail header; bias checklist header (disabled until biases load); Trial Design and DOE result headers (disabled without a result).
- [ ] **Step 4: Run** tests and svelte-check — PASS.
- [ ] **Step 5: Commit** "Report: add power analyses, study designs, trial designs and DOE designs".

### Task 6: Publication figure in every chart header

**Files:**
- Modify: `frontend/src/lib/components/FigureBlock.svelte` (header ~451-495; menu entry at ~488)

- [ ] **Step 1: Move** the "Publication figure…" menu entry to a visible header button labelled "Publication figure", next to the export menu button, shown in both `card` and `bare` modes; remove the menu entry. It sets `publishing = true`.
- [ ] **Step 2: Run** `npx vitest run` and svelte-check — PASS.
- [ ] **Step 3: Check in a browser** (built copy against a throwaway engine, as in earlier sessions): Graph Builder, Output figure and Calculator power curve each show the button; it opens the dialog; its Add to report adds a figure.
- [ ] **Step 4: Commit** "Figures: Publication figure is its own button on every chart".

### Task 7: Graph Builder keeps its chart while the app is open

**Files:**
- Create: `frontend/src/lib/graphBuilderState.ts`
- Modify: `frontend/src/lib/components/GraphBuilderPage.svelte` (state at lines 38-48, 132, 210, 359, 410)
- Test: `frontend/src/lib/__tests__/graphBuilderState.test.ts`

**Interfaces:**
- Produces: `interface GraphBuilderSnapshot { datasetId: string; category: string; chartType: string; mapping: Record<string, string | string[]>; opts: GraphBuilderOpts; limits: Record<"xmin"|"xmax"|"ymin"|"ymax", number|null>; extraOpts: Record<string, number|boolean|string|null>; seriesMode: boolean }`; `saveGraphBuilder(s: GraphBuilderSnapshot): void` (stores a deep copy); `loadGraphBuilder(knownDatasetIds: string[]): GraphBuilderSnapshot | null` (null when nothing saved or its `datasetId` is not in the list); `clearGraphBuilder(): void`.

- [ ] **Step 1: Write failing tests**: save → load returns an equal but not identical object; mutating the saved input afterwards does not change what load returns; load with a list lacking the dataset → `null`; clear → `null`.
- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Implement** the module (module-level variable, `structuredClone`). In the page: after datasets load, apply `loadGraphBuilder(datasets.map(d => d.id))` to the state (assign fields into the `$state` objects), then re-render; an `$effect` calls `saveGraphBuilder(...)` with `$state.snapshot` of the fields. Transient state (`pickerOpen`, `prop`, `error`, `busy`, `abortCtrl`, drag state) is not saved.
- [ ] **Step 4: Run** tests and svelte-check — PASS. In the browser copy: build a chart, go to Data and back → same chart; reload the page → empty builder.
- [ ] **Step 5: Commit** "Graph Builder: the chart stays when you leave the page and come back".

### Task 8: Add to output from the Graph Builder

**Files:**
- Modify: `GraphBuilderPage.svelte` (next to the chart, line ~1462), `OutputPage.svelte` (Re-run button ~503)
- Create: `frontend/src/lib/graphOutput.ts`
- Test: `frontend/src/lib/__tests__/graphOutput.test.ts`

**Interfaces:**
- Consumes: `figureBlock()` already in the page; `runs` store; the pattern of `sendToOutput` in `CalculatorPage.svelte:690-703`.
- Produces: `graphRunEntry(figure: FigureBlockType, opts: { datasetId: string; chartType: string; title?: string; params: Record<string, unknown> }): RunEntry` → `id` `graph-<ts>-<rand5>`, `testId: "graph"`, `title` = `title?.trim()` or `chartType`, `result: { test_id: "graph", title, dataset_id, blocks: [figure], citations: [], steps: [] }` (match the `Result` type's required fields).

- [ ] **Step 1: Write failing tests**: entry has `testId "graph"`, one figure block, title falls back to chart type when title is blank; two calls give different ids.
- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Implement**; the page button "Add to output" does `runs.update(l => [entry, ...l])`, shows "Added to Output ✓" for 2000 ms, and stays on the page. OutputPage hides Re-run when `entry.testId === "graph"`.
- [ ] **Step 4: Run** tests and svelte-check — PASS. In the browser copy: add a chart to Output, open Output → figure shows, no Re-run; Publication figure → Add to report works from there.
- [ ] **Step 5: Commit** "Graph Builder: Add to output puts the chart in the Output log".

### Task 9: Whole-app check

- [ ] **Step 1:** Full `npx vitest run`, svelte-check, and `pytest tests_auto -q -k "output or report or citation or finder"`.
- [ ] **Step 2:** In the browser copy, add one item from each page to a fresh report; the preview shows them in order, and References lists each citation once (Review Focus 5).
- [ ] **Step 3:** Fix anything found; commit only if there were fixes.
