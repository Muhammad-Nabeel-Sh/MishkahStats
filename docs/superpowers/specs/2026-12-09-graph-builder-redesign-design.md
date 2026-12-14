# Graph builder redesign: design

Date: 2026-12-09. Part of 0.9.0-beta.3 (the first public release).

## Why

The Graph Builder (`frontend/src/lib/components/GraphBuilderPage.svelte`) has
grown to about 60 options in ten groups and 56 chart types in eight categories (57 entries, since Pareto Chart is listed in two).
Two things make it hard to use:

- The options column is one long list. Group titles are small grey labels, so the
  groups run together, and some groups are collapsible and one (Series colours)
  starts closed, so options are easy to miss.
- The chart is chosen with two plain drop-downs (Chart category, Chart type). You
  can't see what a chart looks like or what it needs before picking it, and 56
  names in a drop-down are hard to scan.

The redesign makes the groups easy to tell apart and turns the chart choice into
a visual picker. It doesn't change what the builder can do.

## Goals

- The options column groups are clearly separate at a glance. Each group is a
  softly tinted box with a coloured top edge, and each group has one fixed colour.
- Every group is always expanded. There are no collapse toggles.
- Every option that exists today stays, with the same behaviour, including the
  rows that only show for certain charts or switches.
- The chart category and chart type drop-downs in the left panel are replaced by
  one chart button. The button opens a chart picker modal with a drawing of each
  of the 56 charts.
- The picker explains the chart under the pointer (or keyboard focus) and lists
  the variables it needs, so users can pick the right chart without trial and error.

## Non-goals

- No engine changes. The catalog endpoint (`/api/graph/builder/catalog`) and the
  render endpoint stay as they are.
- No new chart types and no new options.
- No change to the variable roles, drag-and-drop chips, series mode or
  multi-variable checkboxes in the left panel. Only the two chart drop-downs go.
- No change to the canvas, toolbar, Render button, sampling note or FigureBlock.
- Graph Explorer (`GraphExplorerPage.svelte`, `ExplorerControls.svelte`) is out of
  scope.

## Anti-goals (a failure even if it works)

- Any option disappearing or behaving differently, including for a chart that's
  rarely used.
- A chart that can be picked today but can't be reached from the picker. This
  includes charts the live engine catalog adds later that have no drawing yet.
- A picker that's slower than the drop-downs for someone who knows what they
  want. Typing a name and pressing Enter must work.
- Colours that make the column harder to read: text and inputs must keep today's
  contrast on the tinted backgrounds.

## Approaches considered

The user saw mockups (`.superpowers/brainstorm/…/graph-builder-v1.html`) and
picked from these.

**Options column separators**
- A. A coloured bar down the left of each group. It's light, but the groups
  still read as one list.
- B. A coloured divider line with the name set into it. This is the most
  compact, but it's the weakest at separating long groups.
- **C. Each group a softly tinted box with a coloured top edge. Chosen.** It's
  the clearest grouping. The cost is a little inner padding in a narrow column.

**Chart picker layout**
- A. A category list on the left and a grid of drawings on the right.
- B. One long gallery of all categories with coloured headers and jump buttons.
- **C. Like A, plus a panel on the right that explains the hovered chart and
  what it needs, with a "Use this chart" button. Chosen.** It's the best for
  users who don't yet know which chart they want. The cost is a wider modal.

The user also accepted three proposals: Chart-specific moves to the top of the
column, "Labels & legend" is renamed "Titles & fonts", and the chart button goes
in the left panel where the two drop-downs are now.

## Design

### 1. Options column

The column keeps its place and width (240px) between the left panel and the
canvas. Each `<details class="opt-group" open>` becomes a plain
`<section class="opt-group">` with a heading, so nothing can collapse. Each
group gets a `--c` custom property holding its colour.

The group style (from mockup C):
- a border-radius of 10px
- a 1px border in `color-mix(in srgb, var(--c) 28%, transparent)`
- a 3px top border in `var(--c)`
- a background of `color-mix(in srgb, var(--c) 6%, transparent)`
- the title is 11px uppercase, bold, with 0.1em letter spacing, in `var(--c)`

The gap between groups is about 10px. Row text and inputs keep today's
`--text`, `--muted` and `--border-soft` colours.

The group order and colours are fixed, so a group sits in the same place with the
same colour on every chart.

| # | Group (title shown) | Colour | Shown when |
|---|---|---|---|
| 1 | Chart-specific | amber `#ffa421` (`--amber`) | the chart has at least one chart-specific row |
| 2 | Axes | blue `#4da3ff` (`--blue`) | always |
| 3 | Titles & fonts (was "Labels & legend") | sky `#38bdf8` | always |
| 4 | Legend & color | violet `#a78bfa` | always |
| 5 | Series colours | pink `#f472b6` | the drawn figure has more than one named series (as today) |
| 6 | Values & markers | green `#21c354` (`--green`) | always |
| 7 | Aggregation | teal `#2dd4bf` | always (the select is disabled for charts that can't aggregate, as today) |
| 8 | Overlays | coral `#ff7a59` | always |
| 9 | Format | gold `#e9c46a` | always |
| 10 | Annotation | slate `#94a3b8` | always |

Chart-specific is hidden when it would be empty. Today it shows as an empty
heading for charts that have no specific rows. Its rows are the engine-described
`chartMeta().options` plus today's hard-coded rows for: Histogram, Marginal plot,
Box plot, Violin plot, Pie chart, Hexbin plot, 3D scatter plot, Bubble plot, and
the line-shape charts. Whether it has rows is worked out by one function that
mirrors those conditions.

Series colours used to start closed. It now shows open whenever it is shown.

**Option inventory (all stay, same conditions as today):**
- Axes: X scale, Y scale, X tick format, Y tick format, X limits (min/max),
  Y limits (min/max), Grid, Zero baseline, Tick angle, Tick direction, Axis line,
  Axis line width.
- Titles & fonts: Title, Subtitle, X axis title, Y axis title, Legend title,
  Title font, Title size, Bold title, Axis font, Axis title size, Tick font,
  Tick size, Legend font, Legend size.
- Legend & color: Position, Theme, Palette (disabled on colorscale charts),
  Colorscale (colorscale charts only).
- Series colours: one colour input per series, each with a reset.
- Values & markers: Data labels; when on: Label position (bar or point wording),
  Show, Decimals, Font size; Show markers (marker charts only).
- Aggregation: Method.
- Overlays: Regression (scatter only); Trend line (trend charts) with Trend type,
  Degree (polynomial), Residual band and Equation; Error bars (error-bar charts)
  with Error type, Direction and Cap width; Ref line X, Ref line Y, Mean line,
  Median line.
- Format: Opacity, Line style, Marker symbol, Marker size.
- Annotation: Add annotation; when on: Text, X (0–1), Y (0–1), Arrow, Font size.
- Chart-specific: engine `options` (boolean, select, number); Bins, Marginal,
  Bar mode, Fitted curve (histogram); Marginals (marginal plot); Notched, Points
  (box); Points, Show box (violin); Donut hole (pie); Bins per axis (hexbin);
  Point opacity (3D scatter); Max size (bubble); Curve (line, time series, area,
  run chart).

The markup for each row stays as it is. Only the group wrappers, their order,
one title and the CSS change.

### 2. Chart button (left panel)

The "Chart category" and "Chart type" fields are replaced by one field labelled
"Chart" that holds a button:
- With a chart chosen, the button shows a 64×40 thumbnail of the chart's drawing
  (in its category colour), the chart name, its category in muted text, and
  "Change" on the right in `--accent`.
- With no chart chosen, the button has a dashed border, a "+" in place of the
  thumbnail, the text "Choose a chart…" and the line "56 charts in 8 groups".
  The counts come from the catalog in use.

Clicking the button, or pressing Enter or Space on it, opens the picker. The
empty-state hint in the main area changes to "Select a dataset and choose a
chart to begin building a graph on your data."

The `category` state stays, as the category the chart was picked from. This
matters because Pareto Chart is listed in both Comparison and Quality / SPC.
`pickCategory` goes, since nothing calls it any more. `pickChart(type)` stays
unchanged and is what the picker calls for a different chart. Re-picking the
current chart only updates `category`; see "Calls made" below.

### 3. Chart picker modal

This is a new component, `ChartPickerModal.svelte`. It uses the same overlay
and dialog pattern as `DatasetPickerModal.svelte`: a blurred overlay that closes
on click, `role="dialog"`, `aria-modal="true"`, and Esc to close. It is about
960px wide, capped at the window width minus a margin, and about 560px tall,
capped at the window height.

Its props are `catalog` (the `BuilderCatalog` in use), `current` (the chart
name, or ""), `currentCategory`, `onpick(chart, category)` and `onclose()`.

Layout (mockup C):
- **Header:** the title "Choose a chart", a search box (focused on open) and a ×
  button.
- **Left list (about 210px):** "All charts" with the total, then each catalog
  category in catalog order. Each category shows its colour dot, its name and
  how many charts it has. It opens on the current chart's category, or on "All
  charts" when no chart is chosen.
- **Grid:** tiles about 132px wide, laid out with auto-fill. Each tile has the
  drawing, the chart name and a one-line "needs" summary. The current chart's
  tile is outlined in its category colour. "All charts" shows every category in
  one scroll with a coloured header for each.
- **Right panel (about 250px):** a large drawing, the chart name, a one- or
  two-sentence description, a "Needs" block listing the required and optional
  roles, and a "Use this chart" button. It shows the hovered or focused tile,
  otherwise the current chart, otherwise the first tile shown.

Behaviour:
- Clicking a tile, or pressing Enter on a focused tile, picks it.
  `onpick(chart, category)` runs and the modal closes. "Use this chart" picks
  the chart shown in the right panel.
- Esc, ×, or a click on the overlay closes without changing anything.
- Typing in search filters across all categories, whichever one is selected.
  It matches the chart name, its description and its keywords, ignoring case.
  Results are grouped under the category headers. Enter in the search box picks
  the first result. With no matches, the grid shows "No charts match '…'".
- Tiles are buttons, so Tab moves through them. Arrow keys moving through the
  grid are a nice-to-have, not required.
- A chart in the catalog with no drawing gets a generic placeholder drawing and
  is still pickable. One with no description gets the engine `hint` when there is
  one, otherwise no description.

### 4. Chart drawings

A new module, `frontend/src/lib/chartIllustrations.ts`, exports
`chartIllustration(name: string, color: string): string`. It returns an inline
SVG string (`viewBox="0 0 120 72"`) for each of the 56 charts in the engine
catalog, and a generic placeholder for any other name.

The drawings are simple line and shape sketches in the style of the mockup: a
faint axis, marks in the category colour, a secondary violet `#a78bfa` where a
second series is needed, and coral `#ff7a59` for cumulative or fitted lines.
They're rendered with `{@html}`. The strings are static and contain no user
data.

The category colours, in catalog order:
- Distribution: `#4da3ff`
- Comparison: `#21c354`
- Relationship: `#a78bfa`
- Composition: `#f472b6`
- Multivariate: `#2dd4bf`
- Time Series: `#e9c46a`
- Clinical / Diagnostic: `#ff7a59`
- Quality / SPC: `#94a3b8`

An unknown category gets `#94a3b8`.

### 5. Chart info and "needs"

A new module, `frontend/src/lib/chartInfo.ts`, holds:
- `CHART_INFO: Record<string, { description: string; keywords: string[] }>` for
  the 56 charts. For example, Kaplan-Meier Plot has the keywords "survival" and
  "time to event", and I-MR Chart has "control chart" and "SPC".
- The tables that work out each chart's roles, moved out of
  `GraphBuilderPage.svelte` without changes: `REQUIRES`, `EXTRA_OPTIONAL`,
  `ROLE_LABELS`, `OPTIONAL_ROLES`, `FACET_CHARTS`, `SIZE_CHARTS`,
  `NO_COLOR_CHARTS` and the multi-variable table (`MULTI_VAR`).
  `GraphBuilderPage` imports them from here.
- `chartNeeds(chart, catalog): { required: string[]; optional: string[] }`. This
  returns the human labels, using the engine `meta` when present and the tables
  otherwise. Multi-variable charts say "2+ numeric variables" or "2+ categorical
  variables". The tile line is built from it, for example "Y · optional X,
  Color by". So is the right panel's Needs block.
- `searchCharts(catalog, query)`, the filter the modal uses, as a pure function.

## Testing

- Vitest unit tests (`frontend/src/lib/__tests__/`):
  - `chartNeeds` for a table chart (Histogram), a meta chart (Kaplan-Meier, with
    a stub meta), a multi-variable chart (SPLOM) and a chart with extra optional
    roles (Box Plot).
  - `searchCharts`: matching by name, by keyword ("survival" finds Kaplan-Meier),
    ignoring case, and returning nothing for nonsense.
  - Every chart in `FALLBACK_CATALOG` (see below) has a drawing that isn't the placeholder, and
    a description.
  - The group order and visibility rule for Chart-specific, if the rule is pulled
    out as a function.
- `svelte-check` passes.
- A check in the running app: open the picker, search, pick by click and by
  Enter, close by Esc and ×. Look through the option groups for a Histogram, a
  Scatter plot (trend and regression rows) and a Kaplan-Meier plot (engine
  options). Confirm every option in the inventory above is present where it was.

## Left to the builder

- The exact drawing for each chart, within the style above.
- The description and keywords text for each chart.
- Small spacing adjustments so the tinted groups fit the 240px column.

## Calls made while writing this up (check these)

- **The chart list is the engine's:** 8 categories, 57 entries, 56 distinct
  charts (Pareto Chart is in Comparison and Quality / SPC). The mockup's "59"
  was a miscount. The button's counts are worked out from the catalog in use
  (distinct names), never hard-coded.
- **`FALLBACK_CATALOG` is brought up to match the engine exactly** and moves into
  `chartInfo.ts`. It's used only when the engine catalog fails to load. Today it
  has 7 categories and is missing 20 charts. The drawing and description test runs
  over it, so the test list can't drift from what the fallback offers. A
  comment beside it says to keep it in step with `engine/graph_builder`
  `get_catalog()`.
- **Picking the chart that's already selected doesn't reset anything.** This
  covers the outlined current tile, Enter in search when the current chart comes
  first, and Pareto from its other category. In these cases the picker only
  updates `category` and closes; `pickChart` isn't called. Today's drop-downs
  never reset in this case either, because re-choosing the same value doesn't
  fire `onchange`. Picking a different chart calls `pickChart` exactly as today.
