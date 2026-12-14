# Graph Builder Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Restyle the Graph Builder options column as always-open, colour-tinted groups, and replace the chart category/type drop-downs with a chart button that opens an illustrated chart picker modal.

**Architecture:** Chart data that is pure (role tables, fallback catalog, descriptions, "needs", search, group visibility) moves into a new `chartInfo.ts` with unit tests. Drawings live in `chartIllustrations.ts` as static SVG strings. A new `ChartPickerModal.svelte` follows the `DatasetPickerModal.svelte` overlay pattern. `GraphBuilderPage.svelte` swaps the two selects for a button and the modal, and re-wraps its option groups. No engine changes.

**Tech Stack:** Svelte 5 (runes), TypeScript, Vitest, svelte-check, Tauri 2 webview.

**Spec:** `docs/superpowers/specs/2026-12-09-graph-builder-redesign-design.md`

## Global Constraints

- No engine changes; catalog and render endpoints untouched.
- Every option in the spec's "Option inventory" stays, with today's show/hide conditions and handlers.
- Theme: use the app's CSS variables (`--text`, `--muted`, `--border-soft`, `--danger`, `--accent`, `--amber`, `--blue`, `--green`) and the exact hex colours in the spec.
- Options column width stays 240px.
- Group order and titles exactly: Chart-specific, Axes, Titles & fonts, Legend & color, Series colours, Values & markers, Aggregation, Overlays, Format, Annotation.
- Category colours exactly: Distribution `#4da3ff`, Comparison `#21c354`, Relationship `#a78bfa`, Composition `#f472b6`, Multivariate `#2dd4bf`, Time Series `#e9c46a`, Clinical / Diagnostic `#ff7a59`, Quality / SPC `#94a3b8`; unknown `#94a3b8`.
- Work on a feature branch (`graph-builder-redesign`). Commit only once the user has approved starting execution. Never commit the `Tidy vs Wide/` folder, and use `git add` with explicit paths only. Every commit message ends with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Don't touch the dev engine on port 8765 or `.devdata`.

## Review Focus

1. Re-picking the current chart (its tile, Enter on search, or Pareto from its other category) must keep mappings, limits and series colours. Pinned in Task 1 (`pickAction`) and Task 3 (app check).
2. A chart from the live engine catalog that isn't in `FALLBACK_CATALOG` must still show, with the placeholder drawing and the engine `hint`, and still be pickable. Pinned in Task 1 (`chartDescription` fallback) and Task 2 (placeholder test).
3. When the engine catalog fails to load, the picker must offer all 56 charts in 8 categories. Pinned in Task 1 (fallback catalog test).
4. Search with leading or trailing spaces, mixed case, or a category word ("spc") must find charts, and Enter with no results must do nothing. Pinned in Task 1 (`searchCharts` tests) and Task 3.
5. A chart with no chart-specific rows must not show an empty Chart-specific box. A chart with only engine options, such as Kaplan-Meier, must show one. Pinned in Task 4 (`hasChartSpecific` tests).

---

### Task 1: `chartInfo.ts`: tables, fallback catalog, needs, search, pick rule

**Files:**
- Create: `frontend/src/lib/chartInfo.ts`
- Modify: `frontend/src/lib/components/GraphBuilderPage.svelte` (delete the moved constants at lines ~228–289, 305–313, 357–375 and 414–422, and import them instead)
- Test: `frontend/src/lib/__tests__/chartInfo.test.ts`

**Interfaces:**
- Consumes: `BuilderCatalog`, `BuilderChartMeta` from `../api`.
- Produces:
  - `export const REQUIRES, EXTRA_OPTIONAL, ROLE_LABELS, OPTIONAL_ROLES, FACET_CHARTS, SIZE_CHARTS, NO_COLOR_CHARTS, MULTI_VAR` (moved verbatim; `MULTI_VAR` keeps its `DimKey` type, which is also exported)
  - `export const FALLBACK_CATALOG: { category: string; charts: string[] }[]`
  - `export const CATEGORY_COLORS: Record<string, string>` and `export function categoryColor(category: string): string`
  - `export const CHART_INFO: Record<string, { description: string; keywords: string[] }>`
  - `export function chartDescription(chart: string, catalog: BuilderCatalog | null): string`
  - `export function chartNeeds(chart: string, catalog: BuilderCatalog | null): { required: string[]; optional: string[] }`
  - `export function needsLine(chart: string, catalog: BuilderCatalog | null): string`
  - `export function searchCharts(catalog: BuilderCatalog, query: string): { category: string; charts: string[] }[]`
  - `export function distinctChartCount(catalog: BuilderCatalog): number`
  - `export function pickAction(current: string, chosen: string): "keep" | "switch"`

- [ ] **Step 1: Write the failing tests** in `chartInfo.test.ts`:

```ts
import { describe, expect, it } from "vitest";
import { FALLBACK_CATALOG, CHART_INFO, categoryColor, chartDescription, chartNeeds,
  needsLine, searchCharts, distinctChartCount, pickAction } from "../chartInfo";
import type { BuilderCatalog } from "../api";

const cat: BuilderCatalog = { categories: FALLBACK_CATALOG };
const km: BuilderCatalog = { categories: FALLBACK_CATALOG, meta: { "Kaplan-Meier Plot": {
  required: ["x", "y"], optional: ["color"], labels: { x: "Time", y: "Event" },
  numeric: ["x"], hint: "Survival over time.", options: [] } } };

describe("fallback catalog", () => {
  it("mirrors the engine: 8 categories, 57 entries, 56 charts", () => {
    expect(FALLBACK_CATALOG.map((c) => c.category)).toEqual(["Distribution", "Comparison",
      "Relationship", "Composition", "Multivariate", "Time Series", "Clinical / Diagnostic", "Quality / SPC"]);
    expect(FALLBACK_CATALOG.flatMap((c) => c.charts)).toHaveLength(57);
    expect(distinctChartCount(cat)).toBe(56);
  });
  it("every chart has a description and keywords", () => {
    for (const n of FALLBACK_CATALOG.flatMap((c) => c.charts)) {
      expect(CHART_INFO[n]?.description, n).toBeTruthy();
    }
  });
});

describe("chartNeeds", () => {
  it("table chart", () => expect(chartNeeds("Histogram", cat)).toEqual({ required: ["X variable"], optional: ["Color by"] }));
  it("extra optional roles", () => expect(chartNeeds("Box Plot", cat)).toEqual({ required: ["Y variable"], optional: ["X variable", "Color by", "Facet by"] }));
  it("multi-variable chart", () => expect(chartNeeds("Scatterplot Matrix (SPLOM)", cat).required).toEqual(["2+ numeric variables"]));
  it("engine meta wins", () => expect(chartNeeds("Kaplan-Meier Plot", km)).toEqual({ required: ["Time", "Event"], optional: ["Color by"] }));
  it("needsLine", () => expect(needsLine("Box Plot", cat)).toBe("Y variable · optional X variable, Color by, Facet by"));
});

describe("chartDescription", () => {
  it("unknown chart falls back to the engine hint", () => {
    const c: BuilderCatalog = { categories: [{ category: "New", charts: ["Zz Plot"] }],
      meta: { "Zz Plot": { required: [], optional: [], labels: {}, numeric: [], hint: "From engine.", options: [] } } };
    expect(chartDescription("Zz Plot", c)).toBe("From engine.");
    expect(chartDescription("Nope", null)).toBe("");
  });
});

describe("searchCharts", () => {
  it("matches name, ignoring case and spaces", () => {
    const r = searchCharts(cat, "  HISTO ");
    expect(r[0]).toEqual(expect.objectContaining({ category: "Distribution" }));
    expect(r[0].charts[0]).toBe("Histogram");
    expect(r.flatMap((g) => g.charts)).toContain("Capability Histogram");
  });
  it("matches keywords", () => expect(searchCharts(cat, "survival").flatMap((g) => g.charts)).toContain("Kaplan-Meier Plot"));
  it("matches category words", () => expect(searchCharts(cat, "spc").flatMap((g) => g.charts)).toContain("I-MR Chart"));
  it("empty query returns everything", () => expect(searchCharts(cat, "").flatMap((g) => g.charts)).toHaveLength(57));
  it("nonsense returns nothing", () => expect(searchCharts(cat, "qwxzv")).toEqual([]));
});

describe("pickAction", () => {
  it("same chart keeps the setup", () => expect(pickAction("Pareto Chart", "Pareto Chart")).toBe("keep"));
  it("different chart switches", () => expect(pickAction("Histogram", "Box Plot")).toBe("switch"));
  it("first pick switches", () => expect(pickAction("", "Histogram")).toBe("switch"));
});

it("unknown category colour", () => expect(categoryColor("Whatever")).toBe("#94a3b8"));
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd frontend && npx vitest run src/lib/__tests__/chartInfo.test.ts`
Expected: FAIL, because `../chartInfo` can't be resolved.

- [ ] **Step 3: Implement `chartInfo.ts`**

Move the listed constants out of `GraphBuilderPage.svelte` unchanged. `FALLBACK_CATALOG` is the engine catalog verbatim, in its order:

| Category | Charts |
|---|---|
| Distribution | Histogram, Box Plot, Violin Plot, Density Plot, ECDF Plot, Q-Q Plot, Ridgeline Plot, Individual Value Plot, Density (KDE) Plot, Raincloud Plot |
| Comparison | Bar Chart, Stacked Bar Chart, Dot Plot, Funnel Chart, Radar / Spider Chart, Pareto Chart, Interval Plot, Means Plot (CI), Lollipop Chart, Dumbbell Plot, Paired (Before-After) Plot, Population Pyramid |
| Relationship | Scatter Plot, Line Plot, Bubble Plot, Scatterplot Matrix (SPLOM), Contour Plot, 3D Scatter Plot, Hexbin Plot, Marginal Plot, Dual Y-axis Combo |
| Composition | Pie Chart, Area Chart, Sunburst, Treemap, Waterfall Chart, 100% Stacked Bar, Mosaic Plot |
| Multivariate | Heatmap, Correlation Heatmap, Parallel Coordinates, Parallel Categories, Correlogram |
| Time Series | Time Series Plot, Run Chart, Calendar Heatmap, ACF / PACF Plot |
| Clinical / Diagnostic | Kaplan-Meier Plot, Forest Plot, Bland-Altman Plot, ROC Curve |
| Quality / SPC | Pareto Chart, I-MR Chart, Xbar-R Chart, P Chart, U Chart, Capability Histogram |

Put this comment above it: `// Keep in step with engine/graph_builder get_catalog().`

How the functions work:
- `chartNeeds` mirrors `seriesRolesBase()` and `roleLabel()` in the page. If there's engine meta, its required and optional roles are labelled through `meta.labels`, then `ROLE_LABELS`. Otherwise use `REQUIRES`, then `EXTRA_OPTIONAL`, then the colour, facet and size roles filtered by the three sets. A `MULTI_VAR` chart puts `"2+ numeric variables"` or `"2+ categorical variables"` first in `required`.
- `needsLine` joins the required labels with ", ". If there are optional roles, it adds ` · optional ` followed by the optional labels joined with ", ". If there are no required roles, the line starts with "optional ".
- `searchCharts` trims and lower-cases the query. A chart matches when the query appears in its name, its description, its keywords or its category name. It keeps catalog order and drops empty categories.
- `chartDescription` returns `CHART_INFO[chart]?.description`, else `catalog?.meta?.[chart]?.hint`, else `""`.
- Write a 1–2 sentence description and 2–4 keywords for each of the 56 charts.

In `GraphBuilderPage.svelte`, replace the moved declarations with one import from `../chartInfo`. Nothing else changes in this task.

- [ ] **Step 4: Run the tests and type check**

Run: `cd frontend && npx vitest run src/lib/__tests__/chartInfo.test.ts && npx svelte-check --threshold error`
Expected: all tests pass, and svelte-check reports 0 errors.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/lib/chartInfo.ts frontend/src/lib/__tests__/chartInfo.test.ts frontend/src/lib/components/GraphBuilderPage.svelte
git commit -m "Graph builder: chart info module (needs, search, fallback catalog)"
```

---

### Task 2: `chartIllustrations.ts`: a drawing for each chart

**Files:**
- Create: `frontend/src/lib/chartIllustrations.ts`
- Test: `frontend/src/lib/__tests__/chartIllustrations.test.ts`

**Interfaces:**
- Consumes: `FALLBACK_CATALOG` from `./chartInfo`.
- Produces: `export function chartIllustration(name: string, color: string): string` and `export function hasIllustration(name: string): boolean`.

- [ ] **Step 1: Write the failing tests**

```ts
import { describe, expect, it } from "vitest";
import { chartIllustration, hasIllustration } from "../chartIllustrations";
import { FALLBACK_CATALOG } from "../chartInfo";

const names = [...new Set(FALLBACK_CATALOG.flatMap((c) => c.charts))];

describe("chart illustrations", () => {
  it("every catalog chart has its own drawing", () => {
    for (const n of names) expect(hasIllustration(n), n).toBe(true);
    expect(new Set(names.map((n) => chartIllustration(n, "#4da3ff"))).size).toBe(56);
  });
  it("returns an svg in the given colour", () => {
    const s = chartIllustration("Histogram", "#123456");
    expect(s.startsWith("<svg")).toBe(true);
    expect(s).toContain('viewBox="0 0 120 72"');
    expect(s).toContain("#123456");
  });
  it("unknown chart gets the placeholder, still an svg", () => {
    expect(hasIllustration("Zz Plot")).toBe(false);
    expect(chartIllustration("Zz Plot", "#4da3ff").startsWith("<svg")).toBe(true);
  });
});
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd frontend && npx vitest run src/lib/__tests__/chartIllustrations.test.ts`
Expected: FAIL, because the module isn't found.

- [ ] **Step 3: Implement**

Build a `Record<string, (c: string) => string>` with one drawing function per chart. Each returns the inner SVG markup, and `chartIllustration` wraps it in `<svg viewBox="0 0 120 72" xmlns="http://www.w3.org/2000/svg">`. The style follows the spec:
- a faint axis `#4a4f5e`
- marks in `c`
- `#a78bfa` for a second series
- `#ff7a59` for cumulative or fitted lines

The mockup file `.superpowers/brainstorm/1309-1796846807/content/graph-builder-v1.html` already has 22 drawings in this style (the `ico()` function). Port those and draw the remaining 34 the same way. The placeholder is a rounded rectangle with three faint bars.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `cd frontend && npx vitest run src/lib/__tests__/chartIllustrations.test.ts`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/lib/chartIllustrations.ts frontend/src/lib/__tests__/chartIllustrations.test.ts
git commit -m "Graph builder: illustrations for every chart type"
```

---

### Task 3: Chart picker modal and chart button

**Files:**
- Create: `frontend/src/lib/components/ChartPickerModal.svelte`
- Modify: `frontend/src/lib/components/GraphBuilderPage.svelte` (the rail's "Chart category" and "Chart type" fields at lines ~868–896, `pickCategory`, `chartsInCategory`, and the empty-state hint)

**Interfaces:**
- Consumes: `chartIllustration` (Task 2); `categoryColor`, `chartDescription`, `chartNeeds`, `needsLine`, `searchCharts`, `distinctChartCount`, `pickAction` (Task 1); the existing `pickChart(type)`.
- Produces: `ChartPickerModal` with props `{ catalog: BuilderCatalog; current: string; currentCategory: string; onpick: (chart: string, category: string) => void; onclose: () => void }`.

- [ ] **Step 1: Build `ChartPickerModal.svelte`** following the spec's §3. The overlay and dialog markup and the Esc handling copy `DatasetPickerModal.svelte`: `role="dialog"`, `aria-modal="true"`, a click on the overlay closes, and clicks inside the dialog are stopped.

  State:
  - `query`
  - `selectedCategory`: `currentCategory`, or `"all"` when there's no current chart
  - `previewed`: the hovered or focused chart

  The grid shows `searchCharts(catalog, query)` whenever the query isn't empty. Otherwise it shows the selected category, or every category under coloured headers for "All charts".
  - Each tile is a `<button>` with `style="--c:{categoryColor(cat)}"`, `{@html chartIllustration(name, categoryColor(cat))}`, the name and `needsLine`. It gets the class `cur` when `name === current`.
  - `onmouseenter` and `onfocus` set `previewed`.
  - In the right panel, "Use this chart" calls `onpick(previewed, itsCategory)`.
  - Enter in the search box picks the first result, and does nothing when there are no results.
  - With no results, show `No charts match '{query.trim()}'`.
  - The search box gets focus on mount.

  Sizes are 960×560, capped with `min(960px, calc(100vw - 48px))` and `min(560px, calc(100vh - 48px))`. Tile and panel styles follow the mockup's `.tile`, `.m-side` and `.detail` rules, using `color-mix`.

- [ ] **Step 2: Wire the button into the rail.** Replace the two fields with a "Chart" field holding a `<button class="chartbtn">`. With a chart chosen, it shows a 64×40 thumbnail of `chartIllustration(chartType, categoryColor(category))`, the chart name, its category and "Change". With none, it shows the dashed empty state, "Choose a chart…" and `` `${distinctChartCount(catalog)} charts in ${catalog.categories.length} groups` ``.

  Add `let pickerOpen = $state(false)`. The modal's `onpick(chart, cat)` does three things:
  - sets `category = cat`
  - calls `pickChart(chart)` only when `pickAction(chartType, chart) === "switch"`
  - sets `pickerOpen = false`

  When `pickChart` is called, `category` must already hold the picked category, so set it first.

  Delete `pickCategory` and `chartsInCategory`. Change the empty hint to "Select a dataset and choose a chart to begin building a graph on your data."

- [ ] **Step 3: Type check and run the unit tests**

Run: `cd frontend && npx svelte-check --threshold error && npx vitest run`
Expected: 0 errors, and every test passes.

- [ ] **Step 4: Check in the running app** (use the `run` skill or the project's launch skill; don't use port 8765)

Check each of these:
- Open the picker from the empty button. It opens on "All charts" with 8 coloured headers.
- Type `survival` and press Enter. Kaplan-Meier Plot is picked and the modal closes.
- Assign X and Y, set an X limit, and reopen the picker. The KM tile is outlined.
- Click the outlined tile. The assignments and the limit are still there.
- Pick Pareto Chart from Comparison, assign X, reopen, and pick Pareto from Quality / SPC. The assignment stays, and the button now says Quality / SPC.
- Esc, × and a click on the overlay each close the picker without changes.
- Type `qwxzv` and press Enter. The no-match line shows and nothing changes.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/lib/components/ChartPickerModal.svelte frontend/src/lib/components/GraphBuilderPage.svelte
git commit -m "Graph builder: chart picker modal with illustrations replaces the chart drop-downs"
```

---

### Task 4: Options column as tinted, always-open groups

**Files:**
- Modify: `frontend/src/lib/chartInfo.ts` (add `hasChartSpecific`)
- Modify: `frontend/src/lib/components/GraphBuilderPage.svelte` (the options markup at lines ~1047–1552 and the `.opt-group` and `.opt-title` CSS)
- Test: `frontend/src/lib/__tests__/chartInfo.test.ts`

**Interfaces:**
- Produces: `export function hasChartSpecific(chartType: string, meta: BuilderChartMeta | null): boolean`. It returns true when `meta?.options.length` is non-zero, or when the lower-cased type is one of: `histogram`, `marginal plot`, `box plot`, `violin plot`, `pie chart`, `hexbin plot`, `3d scatter plot`, `bubble plot`, `line plot`, `time series plot`, `area chart`, `run chart`.

- [ ] **Step 1: Write the failing tests**

```ts
describe("hasChartSpecific", () => {
  it("hard-coded rows", () => { expect(hasChartSpecific("Histogram", null)).toBe(true); expect(hasChartSpecific("Run Chart", null)).toBe(true); });
  it("no rows", () => { expect(hasChartSpecific("Scatter Plot", null)).toBe(false); expect(hasChartSpecific("Treemap", null)).toBe(false); });
  it("engine options only", () => expect(hasChartSpecific("Kaplan-Meier Plot",
    { required: [], optional: [], labels: {}, numeric: [], hint: "", options: [{ key: "ci", label: "CI", kind: "boolean", default: true }] } as never)).toBe(true));
});
```

- [ ] **Step 2: Run it to verify it fails**

Run: `cd frontend && npx vitest run src/lib/__tests__/chartInfo.test.ts`
Expected: FAIL, because `hasChartSpecific` isn't exported.

- [ ] **Step 3: Implement `hasChartSpecific`**, then restyle the column.
  - Turn every `<details class="opt-group" open>` and `<summary class="opt-title">` into `<section class="opt-group" style="--c:…">` and `<h5 class="opt-title">`. Series colours loses its closed default.
  - Reorder the groups to the Global Constraints order, with the colours from the spec table.
  - Wrap Chart-specific in `{#if hasChartSpecific(chartType, chartMeta())}`.
  - Rename the title "Labels & legend" to "Titles & fonts".
  - Don't change any row inside a group.
  - The CSS follows spec §1: `.opt-group` gets the radius, borders and background using `--c`, and `.opt-title` gets the colour `var(--c)`. Remove the `cursor:pointer` and the marker rules. The `.options` gap becomes 10px.
  - The `.opt-group` padding is `8px 10px 10px`. Check that number inputs and selects still fit in 240px. If they don't, reduce the `.row select` max-width to 120px.

- [ ] **Step 4: Run the tests and type check**

Run: `cd frontend && npx vitest run && npx svelte-check --threshold error`
Expected: every test passes, with 0 errors.

- [ ] **Step 5: Check in the running app.** For each of Histogram, Scatter Plot, Kaplan-Meier Plot and Treemap, go through the spec's Option inventory and confirm every row that applies is present and changes the chart.
  - Histogram has Chart-specific at the top with Bins, Marginal, Bar mode and Fitted curve.
  - Scatter Plot has no Chart-specific box. It shows Regression and Trend line, and turning on Trend line reveals Trend type, Degree, Residual band and Equation.
  - Kaplan-Meier shows its engine options in Chart-specific.
  - Turning on Data labels and Add annotation reveals their rows.
  - With Color by set to a grouping variable, Series colours appears open.
  - Take a screenshot to show the user.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/lib/chartInfo.ts frontend/src/lib/__tests__/chartInfo.test.ts frontend/src/lib/components/GraphBuilderPage.svelte
git commit -m "Graph builder: options in tinted, always-open groups"
```
