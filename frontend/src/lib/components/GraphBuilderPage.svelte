<script lang="ts">
  import { onMount } from "svelte";
  import type { FigureBlock as FigureBlockType } from "../types";
  import {
    getBuilderCatalog,
    getDatasets,
    getVariables,
    renderBuilderChart,
    type BuilderCatalog,
    type BuilderChartMeta,
    type BuilderRenderResult,
    type BuilderSeries,
  } from "../api";
  import type { DatasetInfo, VariableInfo as VI } from "../types";
  import { activeDatasetId } from "../stores";
  import FigureBlock from "./FigureBlock.svelte";

  let datasets = $state<DatasetInfo[]>([]);
  let variables = $state<VI[]>([]);
  let catalog = $state<BuilderCatalog | null>(null);
  let datasetId = $state<string>("");
  let category = $state<string>("");
  let chartType = $state<string>("");
  let prop = $state<null | BuilderRenderResult>(null);
  let error = $state<string>("");
  let busy = $state<boolean>(false);
  let abortCtrl = $state<AbortController | null>(null);
  let refreshTimer: ReturnType<typeof setTimeout> | null = null;

  const mapping = $state<Record<string, string | string[]>>({});

  interface GraphBuilderOpts {
    palette: string;
    colorscale: string;
    legend_position: string;
    legend_title: string;
    title: string;
    subtitle: string;
    x_title: string;
    y_title: string;
    x_scale: string;
    y_scale: string;
    x_tick_format: string;
    y_tick_format: string;
    tick_angle: number;
    tick_dir: string;
    show_axis_line: boolean;
    axis_line_width: number;
    nbins: number;
    show_values: boolean;
    data_labels: boolean;
    dl_position: string;
    dl_show: string;
    dl_decimals: number;
    dl_font_size: number;
    show_markers: boolean;
    aggregation: string;
    marginal: string;
    barmode: string;
    dist_overlay: string;
    notched: boolean;
    box_points: string;
    violin_points: string;
    show_box: boolean;
    donut_hole: number;
    hex_bins: number;
    bubble_max_size: number;
    line_shape: string;
    show_grid: boolean;
    zero_baseline: boolean;
    regression_line: boolean;
    trend_line: boolean;
    trend_type: string;
    trend_degree: number;
    trend_ci: boolean;
    trend_eq: boolean;
    error_bars: boolean;
    eb_type: string;
    eb_direction: string;
    eb_cap: number;
    ref_line_x: number | null;
    ref_line_y: number | null;
    mean_line: boolean;
    median_line: boolean;
    fmt_opacity: number | null;
    fmt_line_style: string;
    fmt_marker_symbol: string;
    fmt_marker_size: number | null;
    annotation_enable: boolean;
    annotation_text: string;
    annotation_x: number;
    annotation_y: number;
    annotation_arrow: boolean;
    annotation_fontsize: number;
    font_title_family: string;
    font_title_size: number;
    font_title_bold: boolean;
    font_axis_family: string;
    font_axis_size: number;
    font_tick_family: string;
    font_tick_size: number;
    font_legend_family: string;
    font_legend_size: number;
    splom_dims?: string[];
    radar_vars?: string[];
    pc_dims?: string[];
    theme: string;
    x_range?: [number, number];
    y_range?: [number, number];
    opacity_3d: number;
    fmt_series_colors?: Record<string, string>;
  }

  const opts = $state<GraphBuilderOpts>({
    palette: "Plotly",
    colorscale: "Viridis",
    legend_position: "top",
    legend_title: "",
    title: "",
    subtitle: "",
    x_title: "",
    y_title: "",
    x_scale: "linear",
    y_scale: "linear",
    x_tick_format: "none",
    y_tick_format: "none",
    tick_angle: 0,
    tick_dir: "outside",
    show_axis_line: true,
    axis_line_width: 1,
    nbins: 30,
    show_values: false,
    data_labels: false,
    dl_position: "top center",
    dl_show: "value",
    dl_decimals: 2,
    dl_font_size: 11,
    show_markers: false,
    aggregation: "None",
    marginal: "none",
    barmode: "overlay",
    dist_overlay: "none",
    notched: false,
    box_points: "outliers",
    violin_points: "outliers",
    show_box: true,
    donut_hole: 0,
    hex_bins: 20,
    bubble_max_size: 40,
    line_shape: "linear",
    show_grid: true,
    zero_baseline: false,
    regression_line: false,
    trend_line: false,
    trend_type: "Polynomial",
    trend_degree: 2,
    trend_ci: true,
    trend_eq: false,
    error_bars: false,
    eb_type: "SE",
    eb_direction: "both",
    eb_cap: 8,
    ref_line_x: null,
    ref_line_y: null,
    mean_line: false,
    median_line: false,
    fmt_opacity: null,
    fmt_line_style: "solid",
    fmt_marker_symbol: "circle",
    fmt_marker_size: null,
    annotation_enable: false,
    annotation_text: "",
    annotation_x: 0.5,
    annotation_y: 0.5,
    annotation_arrow: true,
    annotation_fontsize: 14,
    font_title_family: "Arial",
    font_title_size: 18,
    font_title_bold: true,
    font_axis_family: "Arial",
    font_axis_size: 13,
    font_tick_family: "Arial",
    font_tick_size: 11,
    font_legend_family: "Arial",
    font_legend_size: 11,
    theme: "dark",
    opacity_3d: 0.8,
  });

  // Axis limits are typed as four separate boxes; a range is only sent once
  // both ends of an axis are filled in.
  const limits = $state<Record<"xmin" | "xmax" | "ymin" | "ymax", number | null>>({
    xmin: null, xmax: null, ymin: null, ymax: null,
  });
  function setLimit(key: "xmin" | "xmax" | "ymin" | "ymax", raw: string) {
    const v = raw.trim() === "" ? null : Number(raw);
    limits[key] = v !== null && Number.isFinite(v) ? v : null;
    if (limits.xmin !== null && limits.xmax !== null && limits.xmin < limits.xmax) {
      opts.x_range = [limits.xmin, limits.xmax];
    } else delete opts.x_range;
    if (limits.ymin !== null && limits.ymax !== null && limits.ymin < limits.ymax) {
      opts.y_range = [limits.ymin, limits.ymax];
    } else delete opts.y_range;
  }
  function clearLimits() {
    limits.xmin = limits.xmax = limits.ymin = limits.ymax = null;
    delete opts.x_range;
    delete opts.y_range;
  }

  // Named series in the drawn figure, for per-series colour overrides.
  function seriesNames(): string[] {
    const names = new Set<string>();
    for (const t of (prop?.plotly.data ?? []) as { name?: unknown; showlegend?: boolean }[]) {
      if (typeof t.name === "string" && t.name && t.showlegend !== false) names.add(t.name);
    }
    return [...names].slice(0, 24);
  }
  function setSeriesColor(name: string, color: string | null) {
    const cur = { ...(opts.fmt_series_colors ?? {}) };
    if (color) cur[name] = color;
    else delete cur[name];
    if (Object.keys(cur).length) opts.fmt_series_colors = cur;
    else delete opts.fmt_series_colors;
    refresh();
  }

  const REQUIRES: Record<string, string[]> = {
    "scatter plot": ["x", "y"],
    "line plot": ["x", "y"],
    "bar chart": ["x"],
    "stacked bar chart": ["x", "y"],
    histogram: ["x"],
    "box plot": ["y"],
    "violin plot": ["y"],
    "density plot": ["x", "y"],
    "area chart": ["x", "y"],
    "pie chart": ["x"],
    heatmap: ["x", "y"],
    "ecdf plot": ["x"],
    "bubble plot": ["x", "y"],
    "scatterplot matrix (splom)": [],
    "hexbin plot": ["x", "y"],
    "correlation heatmap": [],
    "q-q plot": ["x"],
    "parallel coordinates": [],
    "contour plot": ["x", "y"],
    "dot plot": ["x", "y"],
    "ridgeline plot": ["y"],
    "3d scatter plot": ["x", "y", "z"],
    sunburst: ["x"],
    treemap: ["x"],
    "radar / spider chart": [],
    "funnel chart": ["x", "y"],
    "parallel categories": [],
    "waterfall chart": ["x", "y"],
    "pareto chart": ["x"],
    "individual value plot": ["y"],
    "interval plot": ["x", "y"],
    "dual y-axis combo": ["x", "y", "y2"],
    "marginal plot": ["x", "y"],
    "time series plot": ["x", "y"],
    "run chart": ["x", "y"],
    correlogram: [],
  };

  const OPTIONAL_ROLES: { role: string; label: string }[] = [
    { role: "color", label: "Color by" },
    { role: "facet", label: "Facet by" },
    { role: "size", label: "Size by" },
  ];

  // Extra optional role fields shown per chart (e.g. X grouping for box/violin).
  const EXTRA_OPTIONAL: Record<string, string[]> = {
    "box plot": ["x"],
    "violin plot": ["x"],
    "ridgeline plot": ["x"],
    "individual value plot": ["x"],
  };

  const ROLE_LABELS: Record<string, string> = {
    x: "X variable",
    y: "Y variable",
    y2: "Y2 variable",
    z: "Z variable",
    color: "Color by",
    facet: "Facet by",
    size: "Size by",
  };

  const PALETTES = ["Plotly", "D3", "G10", "T10", "Alphabet", "Dark2", "Pastel1", "Set1", "Set2", "Bold"];
  const COLORSCALES = ["Viridis", "Plasma", "Inferno", "Magma", "RdBu", "Blues", "Greens", "YlOrRd", "Portland", "Electric"];
  const AGGREGATIONS = ["None", "Mean", "Sum", "Count", "Median", "Min", "Max"];
  const SCALES = ["linear", "log", "ln", "square root", "reversed"];
  // "percent" appends % to values already on a 0-100 scale; "proportion"
  // multiplies 0-1 values by 100 first.
  const TICK_FORMATS: { value: string; label: string }[] = [
    { value: "none", label: "none" },
    { value: "comma", label: "comma (1,000)" },
    { value: "percent", label: "percent (25 → 25%)" },
    { value: "proportion", label: "proportion (0.25 → 25%)" },
    { value: "scientific", label: "scientific" },
  ];
  // Which optional roles each chart actually draws.
  const FACET_CHARTS = new Set([
    "scatter plot", "line plot", "bar chart", "stacked bar chart", "box plot", "violin plot",
    "density plot", "area chart", "ecdf plot", "bubble plot", "contour plot",
  ]);
  const SIZE_CHARTS = new Set(["scatter plot", "bubble plot", "3d scatter plot", "sunburst", "treemap"]);
  const NO_COLOR_CHARTS = new Set([
    "heatmap", "correlation heatmap", "correlogram", "q-q plot", "hexbin plot", "pie chart",
    "waterfall chart", "pareto chart", "dot plot",
  ]);
  // Labels are positioned differently on bars and on points.
  const BAR_LABEL_CHARTS = new Set(["bar chart", "stacked bar chart", "pareto chart", "waterfall chart", "funnel chart", "dual y-axis combo"]);
  const LEGEND_POS = ["top", "bottom", "left", "right", "none"];
  const FONTS = ["Arial", "Helvetica", "Times New Roman", "Courier New", "Verdana", "Georgia", "Trebuchet MS", "Impact"];
  const LINE_STYLES = ["solid", "dash", "dot", "dashdot", "longdash"];
  const MARKER_SYMBOLS = ["circle", "square", "diamond", "triangle-up", "star", "cross", "x", "hexagon"];
  const TREND_TYPES = ["Polynomial", "Exponential", "Logarithmic", "Power"];
  const EB_TYPES = ["SE", "SD", "95% CI"];
  const EB_DIRS = ["both", "plus", "minus"];
  const TICK_DIRS = ["outside", "inside"];
  // Curves drawn over the histogram bars (the engine's dist_overlay values).
  const DIST_OVERLAYS = ["none", "normal", "kde", "both"];
  const MARGINALS = ["histogram", "box", "violin", "rug"];
  // Fitted curves need a numeric x-y plane (mirrors TREND_CHARTS in the engine).
  const TREND_CHARTS = new Set([
    "scatter plot", "line plot", "bubble plot", "area chart", "marginal plot",
    "time series plot", "run chart",
  ]);
  // Error bars summarise the raw rows behind each x category.
  const ERROR_BAR_CHARTS = new Set(["scatter plot", "line plot", "bar chart", "dot plot"]);
  const BOX_POINTS = ["outliers", "all", "suspectedoutliers", "false"];
  const VIOLIN_POINTS = ["outliers", "all", "suspectedoutliers", "false"];

  // show_markers only has an effect on point/line charts.
  const MARKER_CHARTS = new Set([
    "scatter plot", "line plot", "time series plot", "run chart",
    "dot plot", "dual y-axis combo", "marginal plot", "individual value plot",
  ]);
  // colorscale only has an effect on continuous-color charts.
  const COLORSCALE_CHARTS = new Set([
    "heatmap", "correlation heatmap", "correlogram", "hexbin plot",
    "density plot", "contour plot", "parallel coordinates", "parallel categories",
    "calendar heatmap",
  ]);
  function markerCharts(): boolean {
    return MARKER_CHARTS.has(chartType.toLowerCase());
  }
  function colorscaleCharts(): boolean {
    return COLORSCALE_CHARTS.has(chartType.toLowerCase());
  }

  // Charts built from a *set* of variables rather than x/y roles. Each names
  // the engine option that carries the set and the kind of variable it takes.
  type DimKey = "splom_dims" | "radar_vars" | "pc_dims";
  const MULTI_VAR: Record<string, { key: DimKey; numeric: boolean; hint: string; preselect: number }> = {
    "scatterplot matrix (splom)": {
      key: "splom_dims", numeric: true, preselect: 6,
      hint: "Ticked variables are compared pairwise in the matrix.",
    },
    "radar / spider chart": {
      key: "radar_vars", numeric: true, preselect: 6,
      hint: "Each ticked variable is one spoke (its mean). Use Color by for one shape per group.",
    },
    "parallel coordinates": {
      key: "pc_dims", numeric: true, preselect: 8,
      hint: "Each ticked variable is one vertical axis.",
    },
    "parallel categories": {
      key: "pc_dims", numeric: false, preselect: 4,
      hint: "Each ticked categorical variable is one column of the flow.",
    },
  };
  function multiVar() {
    return MULTI_VAR[chartType.toLowerCase()] ?? null;
  }
  function numericVars(): string[] {
    return variables.filter((v) => isNumeric(v.type)).map((v) => v.name);
  }
  function multiVarChoices(): string[] {
    const m = multiVar();
    if (!m) return [];
    return m.numeric
      ? numericVars()
      : variables.filter((v) => !isNumeric(v.type)).map((v) => v.name);
  }
  function multiDims(): string[] {
    const m = multiVar();
    const d = m ? opts[m.key] : undefined;
    return Array.isArray(d) ? d : [];
  }
  function toggleMultiDim(name: string, on: boolean) {
    const m = multiVar();
    if (!m) return;
    const cur = multiDims();
    opts[m.key] = on ? (cur.includes(name) ? cur : [...cur, name]) : cur.filter((n) => n !== name);
    refresh();
  }
  // Start a multi-variable chart with a sensible first selection.
  function seedMultiDims() {
    delete opts.splom_dims;
    delete opts.radar_vars;
    delete opts.pc_dims;
    const m = multiVar();
    if (!m) return;
    const choices = multiVarChoices();
    if (choices.length >= 2) opts[m.key] = choices.slice(0, m.preselect);
  }

  // Dot Plot and Interval Plot always summarise the raw rows themselves.
  const CAN_AGGREGATE = new Set(["Bar Chart", "Line Plot"]);
  const FALLBACK_CATALOG: { category: string; charts: string[] }[] = [
    { category: "Distribution", charts: ["Histogram", "Box Plot", "Violin Plot", "Density Plot", "ECDF Plot", "Q-Q Plot", "Ridgeline Plot", "Individual Value Plot"] },
    { category: "Comparison", charts: ["Bar Chart", "Stacked Bar Chart", "Dot Plot", "Funnel Chart", "Radar / Spider Chart", "Pareto Chart", "Interval Plot"] },
    { category: "Relationship", charts: ["Scatter Plot", "Line Plot", "Bubble Plot", "Scatterplot Matrix (SPLOM)", "Contour Plot", "3D Scatter Plot", "Hexbin Plot", "Marginal Plot", "Dual Y-axis Combo"] },
    { category: "Composition", charts: ["Pie Chart", "Area Chart", "Sunburst", "Treemap", "Waterfall Chart"] },
    { category: "Multivariate", charts: ["Heatmap", "Correlation Heatmap", "Parallel Coordinates", "Parallel Categories", "Correlogram"] },
    { category: "Time Series", charts: ["Time Series Plot", "Run Chart"] },
    { category: "Quality / SPC", charts: ["Pareto Chart"] },
  ];
  const NUMERIC_TYPES = new Set([
    "int", "float", "double", "tinyint", "smallint", "bigint",
    "ubigint", "utinyint", "usmallint", "hugeint", "uhugeint",
  ]);

  function isNumeric(type: string): boolean {
    return NUMERIC_TYPES.has((type || "").toLowerCase());
  }

  // Charts whose roles, labels and options come from the engine's catalog
  // (the statistical / clinical / SPC charts) rather than the tables above.
  function chartMeta(): BuilderChartMeta | null {
    return catalog?.meta?.[chartType] ?? null;
  }
  function reqRoles(): string[] {
    return chartMeta()?.required ?? REQUIRES[chartType.toLowerCase()] ?? [];
  }
  function roleLabel(role: string): string {
    return chartMeta()?.labels?.[role] ?? ROLE_LABELS[role] ?? role;
  }
  // Values of the engine-described options for the current chart.
  const extraOpts = $state<Record<string, number | boolean | string | null>>({});
  function seedExtraOpts() {
    for (const k of Object.keys(extraOpts)) delete extraOpts[k];
    for (const o of chartMeta()?.options ?? []) extraOpts[o.key] = o.default;
  }
  function setExtraOpt(key: string, value: number | boolean | string | null) {
    extraOpts[key] = value;
    refresh();
  }
  function sentOpts(): Record<string, unknown> {
    return Object.fromEntries(
      Object.entries({ ...opts, ...extraOpts }).filter(([, v]) => v !== undefined && v !== null && v !== ""),
    );
  }

  function roleOptions(role: string): VI[] {
    const tl = chartType.toLowerCase();
    const meta = chartMeta();
    if (meta) {
      return meta.numeric.includes(role) ? variables.filter((v) => isNumeric(v.type)) : variables;
    }
    if (tl === "box plot" || tl === "violin plot") {
      if (role === "y") return variables.filter((v) => isNumeric(v.type));
      if (role === "x") return variables.filter((v) => !isNumeric(v.type));
    }
    // Color by / Facet by take any variable: numeric codes with a handful of
    // values (arm 0/1, visit 1-4) are grouped by the engine, which reports a
    // clear error if a variable has too many distinct values to group by.
    if (role === "size") return variables.filter((v) => isNumeric(v.type));
    return variables;
  }

  function roleValue(role: string): string {
    const v = mapping[role];
    return Array.isArray(v) ? (v[0] ?? "") : (v ?? "");
  }
  function setRole(role: string, value: string) {
    mapping[role] = value;
    refresh();
  }

  // Drag a variable chip onto a role (JMP-style); the dropdowns stay for keyboard use.
  // Multi-series input: several column pairs (X, Y), or triples (X, Y, Z) for
  // 3-D charts, each drawn as its own series (wide data such as x, y1, y2 or
  // x1, y1, x2, y2). The engine stacks them into one frame, so colours,
  // facets and fits work per series.
  // The engine lists the charts that take series and the axes of each; an
  // engine started before series support lists none, so the option is not
  // offered against it.
  type SeriesAxis = "x" | "y" | "z";
  type SeriesRow = { x: string; y: string; z: string; name: string };
  let seriesMode = $state(false);
  const seriesRows = $state<SeriesRow[]>([]);
  function seriesCapable(): boolean {
    return (catalog?.series_charts ?? []).includes(chartType);
  }
  function seriesActive(): boolean {
    return seriesMode && seriesCapable();
  }
  function seriesAxes(): SeriesAxis[] {
    return catalog?.series_axes?.[chartType] ?? ["x", "y"];
  }
  // Axes that only take numbers: Y always; every axis of a 3-D chart.
  function numericAxis(axis: SeriesAxis): boolean {
    return axis === "y" || seriesAxes().includes("z");
  }
  function emptyRow(from?: SeriesRow): SeriesRow {
    // A new series reuses the previous X (and Z): the common case is one X,
    // many Ys.
    return { x: from?.x ?? "", y: "", z: from?.z ?? "", name: "" };
  }
  function rowComplete(r: SeriesRow): boolean {
    return seriesAxes().every((a) => r[a]);
  }
  function completeSeries(): BuilderSeries[] {
    return seriesRows.filter(rowComplete).map((r) => {
      const s: BuilderSeries = { x: r.x, y: r.y };
      if (seriesAxes().includes("z")) s.z = r.z;
      if (r.name.trim()) s.name = r.name.trim();
      return s;
    });
  }
  function numericVarNames(): string[] {
    return variables.filter((v) => isNumeric(v.type)).map((v) => v.name);
  }
  function setSeriesMode(on: boolean) {
    if (on === seriesMode) return;
    seriesMode = on;
    if (on) {
      // Start from what is already chosen as X / Y (/ Z).
      if (!seriesRows.length) {
        seriesRows.push({ x: roleValue("x"), y: roleValue("y"), z: roleValue("z"), name: "" });
      }
    } else {
      const first = seriesRows.find(rowComplete);
      if (first && !roleValue("x") && !roleValue("y")) {
        for (const ax of seriesAxes()) mapping[ax] = first[ax];
      }
    }
    refresh();
  }
  function addSeries() {
    seriesRows.push(emptyRow(seriesRows[seriesRows.length - 1]));
  }
  function removeSeries(i: number) {
    seriesRows.splice(i, 1);
    if (!seriesRows.length) seriesRows.push(emptyRow());
    refresh();
  }
  function setSeriesField(i: number, field: SeriesAxis | "name", value: string) {
    const row = seriesRows[i];
    if (!row) return;
    row[field] = value;
    refresh();
  }
  // Every other numeric column becomes a Y series against the first series'
  // X (and Z).
  // The first series with every non-Y axis filled: the template for the rest.
  function templateRow(): SeriesRow | undefined {
    const fixed = seriesAxes().filter((a) => a !== "y");
    return seriesRows.find((r) => fixed.every((a) => r[a]));
  }
  function addAllNumericSeries() {
    const first = templateRow();
    if (!first) return;
    const fixed = seriesAxes().filter((a) => a !== "y");
    const same = (r: SeriesRow) => fixed.every((a) => r[a] === first[a]);
    const used = new Set(seriesRows.filter((r) => same(r) && r.y).map((r) => r.y));
    for (let i = seriesRows.length - 1; i >= 0; i--) {
      if (!seriesRows[i].y) seriesRows.splice(i, 1);
    }
    const skip = new Set(fixed.map((a) => first[a]));
    for (const y of numericVarNames()) {
      if (!skip.has(y) && !used.has(y)) seriesRows.push({ ...emptyRow(first), y });
    }
    refresh();
  }
  function canAddAllNumeric(): boolean {
    return !!templateRow();
  }
  // How the series are told apart once Color by takes over the colour.
  const SERIES_CUE: Record<string, string> = {
    "Line Plot": "line style",
    "Time Series Plot": "line style",
    "Run Chart": "line style",
    "Area Chart": "fill pattern",
    "Bar Chart": "bar pattern",
    "Stacked Bar Chart": "bar pattern",
  };
  function seriesHint(): string {
    if (yOnlySeries()) {
      return "Each series is one numeric column; the columns sit side by side on the X axis. "
        + "Color by splits each column further. Leave a name blank to use the column name.";
    }
    const start = seriesAxes().includes("z")
      ? "Each series takes its own X, Y and Z column. A new series starts with the previous X and Z;"
      : "Each series pairs its own X and Y column. A new series starts with the previous X;";
    const cue = SERIES_CUE[chartType] ?? "marker shape";
    return `${start} leave a name blank to use the column name. With Color by set, colour shows `
      + `that variable and each series gets its own ${cue}.`;
  }
  // Charts whose series are just Y columns, compared side by side.
  function yOnlySeries(): boolean {
    return seriesAxes().length === 1;
  }
  function seriesPlaceholder(i: number): string {
    const row = seriesRows[i];
    if (!row?.y) return `Series ${i + 1}`;
    const done = seriesRows.filter(rowComplete);
    const varying = seriesAxes().filter((a) => a !== "y" && new Set(done.map((r) => r[a])).size > 1);
    if (!varying.length) return row.y;
    return seriesAxes().includes("z") ? seriesAxes().map((a) => row[a]).join(" / ") : `${row.y} vs ${row.x}`;
  }
  function seriesOptions(axis: SeriesAxis): VI[] {
    return numericAxis(axis) ? variables.filter((v) => isNumeric(v.type)) : variables;
  }
  function onSeriesDrop(e: DragEvent, i: number, field: SeriesAxis) {
    e.preventDefault();
    const name = e.dataTransfer?.getData("text/plain") || dragVar;
    dropRole = "";
    if (!name) return;
    if (numericAxis(field) && !numericVarNames().includes(name)) {
      dropNote = `${name} is not numeric, so it cannot be a series' ${field.toUpperCase()}.`;
      return;
    }
    dropNote = "";
    setSeriesField(i, field, name);
  }
  function seriesDropFits(field: SeriesAxis): boolean {
    return !numericAxis(field) || numericVarNames().includes(dragVar);
  }
  /** The mapping sent to the engine (series replace the X, Y and Z roles). */
  function sentMapping(): Record<string, string | string[] | BuilderSeries[]> {
    const out: Record<string, string | string[] | BuilderSeries[]> = {};
    for (const key of Object.keys(mapping)) {
      const v = mapping[key];
      if (v === undefined || v === "") continue;
      out[key] = v;
    }
    if (seriesActive()) {
      // The series supply these axes; for Y-only series the X axis is the
      // series themselves.
      for (const ax of [...seriesAxes(), "x"]) delete out[ax];
      out.series = completeSeries();
    }
    return out;
  }

  let dragVar = $state("");
  let dropRole = $state("");
  let dropNote = $state("");
  function fits(role: string, name: string): boolean {
    return roleOptions(role).some((v) => v.name === name);
  }
  function onDrop(e: DragEvent, role: string) {
    e.preventDefault();
    const name = e.dataTransfer?.getData("text/plain") || dragVar;
    dropRole = "";
    if (!name) return;
    if (!fits(role, name)) {
      dropNote = `${name} cannot be used as ${roleLabel(role)}.`;
      return;
    }
    dropNote = "";
    setRole(role, name);
  }

  function requiredRoles(): string[] {
    if (seriesActive()) {
      // X, Y and the colour come from the series; facet and size still apply.
      // X and Y come from the series. Color by still applies: it colours the
      // points and the series are then told apart by marker shape.
      return seriesRolesBase().filter((r) => ![...seriesAxes(), "x"].includes(r as SeriesAxis));
    }
    return seriesRolesBase();
  }
  function seriesRolesBase(): string[] {
    const meta = chartMeta();
    if (meta) return [...meta.required, ...meta.optional];
    const req = REQUIRES[chartType.toLowerCase()] ?? [];
    const extra = EXTRA_OPTIONAL[chartType.toLowerCase()] ?? [];
    const tl = chartType.toLowerCase();
    const optional = OPTIONAL_ROLES.map((o) => o.role).filter((r) =>
      r === "color" ? !NO_COLOR_CHARTS.has(tl)
      : r === "facet" ? FACET_CHARTS.has(tl)
      : SIZE_CHARTS.has(tl));
    return [...req, ...extra.filter((r) => !req.includes(r)), ...optional];
  }

  function canRender(): boolean {
    if (!datasetId || !chartType) return false;
    if (seriesActive()) return completeSeries().length > 0;
    const req = reqRoles();
    if (!req.every((r) => roleValue(r).trim() !== "")) return false;
    if (multiVar() && multiDims().length < 2) return false;
    return true;
  }

  async function render(persist = false) {
    abortCtrl?.abort();
    const ctrl = new AbortController();
    abortCtrl = ctrl;
    error = "";
    busy = true;
    try {
      const cleanMapping = sentMapping();
      const cleanOpts = sentOpts();
      const res = await renderBuilderChart({
        dataset_id: datasetId,
        chart_type: chartType,
        mapping: cleanMapping,
        opts: cleanOpts,
        max_rows: persist ? undefined : 20000,
      }, ctrl.signal);
      if (!ctrl.signal.aborted) prop = res;
    } catch (e) {
      if (e instanceof DOMException && e.name === "AbortError") return;
      error = e instanceof Error ? e.message : String(e);
      prop = null;
    } finally {
      if (!ctrl.signal.aborted) busy = false;
    }
  }

  function cancelRender() {
    abortCtrl?.abort();
    busy = false;
  }

  function refresh() {
    if (refreshTimer) clearTimeout(refreshTimer);
    // Nothing to draw until the required variables are assigned.
    if (!canRender()) return;
    refreshTimer = setTimeout(() => void render(false), 400);
  }

  async function pickDataset(id: string) {
    datasetId = id;
    prop = null;
    variables = [];
    error = "";
    if (!id) return;
    try {
      variables = await getVariables(id);
      for (const k of Object.keys(mapping)) delete mapping[k];
      seriesRows.splice(0, seriesRows.length);
      if (seriesMode) seriesRows.push(emptyRow());
      seedMultiDims();
    } catch (e) {
      error = String(e);
    }
  }

  function pickCategory(cat: string) {
    category = cat;
    chartType = "";
    prop = null;
    for (const k of Object.keys(mapping)) delete mapping[k];
  }

  function pickChart(type: string) {
    chartType = type;
    prop = null;
    error = "";
    for (const k of Object.keys(mapping)) delete mapping[k];
    seedMultiDims();
    seedExtraOpts();
    // Overlays that only make sense on some charts must not carry over.
    const tl = type.toLowerCase();
    if (!TREND_CHARTS.has(tl)) opts.trend_line = false;
    if (tl !== "scatter plot") opts.regression_line = false;
    if (!ERROR_BAR_CHARTS.has(tl)) opts.error_bars = false;
    // A bar per category should show a summary, not every row stacked up.
    opts.aggregation = type === "Bar Chart" ? "Mean" : "None";
    delete opts.fmt_series_colors;
    clearLimits();
    if (canRender()) refresh();
  }

  function chartsInCategory(): string[] {
    const cat = catalog?.categories.find((c) => c.category === category);
    return cat?.charts ?? [];
  }

  function figureBlock(): FigureBlockType {
    return {
      type: "figure",
      title: chartType ?? "Graph",
      // uirevision keeps zoom/pan while options change; a new chart or new
      // variables reset the view.
      plotly: prop
        ? ({
            data: prop.plotly.data,
            layout: { ...prop.plotly.layout, uirevision: `${chartType}|${JSON.stringify(sentMapping())}` },
          } as FigureBlockType["plotly"])
        : { data: [], layout: {} },
    };
  }

  function makePythonCode(): string {
    if (!chartType) return "";
    const cleanMapping = sentMapping();
    const cleanOpts = sentOpts();
    const mappingStr = JSON.stringify(cleanMapping, null, 4);
    const optsStr = JSON.stringify(cleanOpts, null, 4);
    // JSON literals are not Python literals: true/false/null must be converted.
    const py = (json: string) =>
      json.replace(/: true\b/g, ": True").replace(/: false\b/g, ": False").replace(/: null\b/g, ": None");
    return `# Run from the app's "engine" folder so graph_builder is importable.
import pandas as pd
import plotly.graph_objects as go
from graph_builder import make_chart

# Load your data — replace with your actual data source
df = pd.read_csv("data.csv")

fig_dict = make_chart(
    df,
    graph_type="${chartType}",
    mapping=${py(mappingStr)},
    opts=${py(optsStr)},
)
go.Figure(fig_dict).show()`;
  }

  onMount(async () => {
    try {
      datasets = await getDatasets();
      const preferred =
        $activeDatasetId && datasets.some((d) => d.id === $activeDatasetId)
          ? $activeDatasetId
          : (datasets.find((d) => d.default) ?? datasets[0])?.id;
      if (preferred && !datasetId) await pickDataset(preferred);
    } catch (e) {
      error = String(e);
    }
    // Fall back to the embedded static catalog so chart selection always works
    // even if the engine hasn't been restarted with the new endpoints yet.
    catalog = { categories: FALLBACK_CATALOG };
    try {
      const live = await getBuilderCatalog();
      if (live?.categories?.length) {
        catalog = live;
      }
    } catch (e) {
      console.warn("[builder] live catalog unavailable, using embedded fallback:", e);
    }
  });
</script>

<div class="builder">
  <div class="rail">
    <h3>Graph Builder</h3>

    <div class="field">
      <label>Dataset</label>
      <select bind:value={datasetId} onchange={() => pickDataset(datasetId)}>
        <option value="">— choose dataset —</option>
        {#each datasets as d (d.id)}
          <option value={d.id}>{d.label}</option>
        {/each}
      </select>
    </div>

    <div class="field">
      <label>Chart category</label>
      <select bind:value={category} onchange={() => pickCategory(category)}>
        <option value="">— all —</option>
        {#each catalog?.categories ?? [] as c (c.category)}
          <option value={c.category}>{c.category}</option>
        {/each}
      </select>
    </div>

    <div class="field">
      <label>Chart type</label>
      <select bind:value={chartType} onchange={() => pickChart(chartType)}>
        <option value="">— choose chart —</option>
        {#if category}
          {#each chartsInCategory() as t (t)}
            <option value={t}>{t}</option>
          {/each}
        {:else}
          {#each catalog?.categories ?? [] as c (c.category)}
            <optgroup label={c.category}>
              {#each c.charts as t (c.category + t)}
                <option value={t}>{t}</option>
              {/each}
            </optgroup>
          {/each}
        {/if}
      </select>
    </div>

    {#if chartType}
      {#if chartMeta()?.hint}
        <p class="chart-hint">{chartMeta()?.hint}</p>
      {/if}
      <div class="section-title">Variables</div>
      {#if requiredRoles().length}
        <div class="var-chips" aria-label="Variables you can drag onto a role">
          {#each variables as v (v.name)}
            <span
              class="var-chip"
              class:num={isNumeric(v.type)}
              draggable="true"
              role="listitem"
              title={`Drag ${v.name} onto a role`}
              ondragstart={(e) => { dragVar = v.name; e.dataTransfer?.setData("text/plain", v.name); }}
              ondragend={() => { dragVar = ""; dropRole = ""; }}
            >{v.name}</span>
          {/each}
        </div>
        {#if dropNote}<p class="chart-hint" role="status">{dropNote}</p>{/if}
      {/if}
      {#if seriesCapable()}
        <div class="series-toggle" role="radiogroup" aria-label="How the data is laid out">
          <button type="button" role="radio" aria-checked={!seriesMode} class:on={!seriesMode}
            onclick={() => setSeriesMode(false)}>One X / Y</button>
          <button type="button" role="radio" aria-checked={seriesMode} class:on={seriesMode}
            onclick={() => setSeriesMode(true)}>Several series</button>
        </div>
      {/if}
      {#if seriesActive()}
        <div class="series-list">
          {#each seriesRows as row, i (i)}
            <div class="series-card">
              <div class="series-head">
                <input
                  type="text"
                  class="series-name"
                  aria-label={`Name of series ${i + 1}`}
                  placeholder={seriesPlaceholder(i)}
                  value={row.name}
                  onchange={(e) => setSeriesField(i, "name", (e.target as HTMLInputElement).value)}
                />
                <button type="button" class="series-remove" aria-label={`Remove series ${i + 1}`}
                  title="Remove this series" onclick={() => removeSeries(i)}>×</button>
              </div>
              <div class="series-pair" class:three={seriesAxes().length === 3} class:one={seriesAxes().length === 1}>
                {#each seriesAxes() as field (field)}
                  <div
                    class="series-field drop-zone"
                    class:drop-ok={dropRole === `s${i}${field}` && seriesDropFits(field)}
                    class:drop-bad={dropRole === `s${i}${field}` && dragVar !== "" && !seriesDropFits(field)}
                    role="group"
                    ondragover={(e) => { e.preventDefault(); dropRole = `s${i}${field}`; }}
                    ondragleave={() => { if (dropRole === `s${i}${field}`) dropRole = ""; }}
                    ondrop={(e) => onSeriesDrop(e, i, field)}
                  >
                    <span class="series-axis">{field.toUpperCase()}</span>
                    <select
                      aria-label={`Series ${i + 1} ${field.toUpperCase()} variable`}
                      value={row[field]}
                      onchange={(e) => setSeriesField(i, field, (e.target as HTMLSelectElement).value)}
                    >
                      <option value="">—</option>
                      {#each seriesOptions(field) as v (v.name)}
                        <option value={v.name}>{v.name}</option>
                      {/each}
                    </select>
                  </div>
                {/each}
              </div>
            </div>
          {/each}
                    <div class="series-actions">
            <button type="button" class="series-add" disabled={seriesRows.length >= 30} onclick={addSeries}>+ Add series</button>
            <button type="button" class="link" disabled={!canAddAllNumeric()}
              title={yOnlySeries()
                ? "Add every other numeric column as a series"
                : seriesAxes().includes("z")
                ? "Add every other numeric column as a Y series with the first series' X and Z"
                : "Add every other numeric column as a series against the first series' X"}
              onclick={addAllNumericSeries}>{yOnlySeries() ? "All numeric columns"
                : seriesAxes().includes("z") ? "All numeric as Y" : "All numeric vs X"}</button>
          </div>
          <p class="splom-hint">{seriesHint()}</p>
        </div>
      {/if}
      {#each requiredRoles() as role}
        {@const req = reqRoles().includes(role)}
        <div
          class="field drop-zone"
          class:drop-ok={dropRole === role && fits(role, dragVar)}
          class:drop-bad={dropRole === role && dragVar !== "" && !fits(role, dragVar)}
          role="group"
          ondragover={(e) => { e.preventDefault(); dropRole = role; }}
          ondragleave={() => { if (dropRole === role) dropRole = ""; }}
          ondrop={(e) => onDrop(e, role)}
        >
          <label>{roleLabel(role)}{req ? " *" : ""}</label>
          <select
            value={roleValue(role)}
            onchange={(e) => setRole(role, (e.target as HTMLSelectElement).value)}
          >
            <option value="">— {req ? "required" : "optional"} —</option>
            {#each roleOptions(role) as v (v.name)}
              <option value={v.name}>{v.name}</option>
            {/each}
          </select>
        </div>
      {/each}
      {#if multiVar()}
        {@const mv = multiVar()}
        <div class="field">
          <label>Variables to plot ({mv?.numeric ? "numeric" : "categorical"}) *</label>
          <div class="splom-var-grid">
            {#each multiVarChoices() as v (v)}
              <label class="splom-var">
                <input
                  type="checkbox"
                  checked={multiDims().includes(v)}
                  onchange={(e) => toggleMultiDim(v, (e.target as HTMLInputElement).checked)}
                />
                <span>{v}</span>
              </label>
            {/each}
          </div>
          {#if multiVarChoices().length < 2}
            <p class="splom-hint">This chart needs at least 2 {mv?.numeric ? "numeric" : "categorical"} variables; this dataset has {multiVarChoices().length}.</p>
          {:else}
            <p class="splom-hint">{mv?.hint} Select at least 2.</p>
          {/if}
        </div>
      {/if}
    {/if}
  </div>

  <div class="main">
    {#if !chartType}
      <div class="hint">
        <p>Select a dataset and a chart type to begin building a graph on your data.</p>
      </div>
    {:else}
      <div class="toolbar">
        <h4>{chartType}</h4>
        <button class="primary" disabled={!canRender() && !busy} onclick={() => busy ? cancelRender() : render(true)}>
          {busy ? "Cancel" : "Render"}
        </button>
      </div>

      <div class="body">
        <div class="options">
          <details class="opt-group" open>
            <summary class="opt-title">Axes</summary>
            <label class="row"><span>X scale</span>
              <select bind:value={opts.x_scale} onchange={refresh}>
                {#each SCALES as s (s)}<option value={s}>{s}</option>{/each}
              </select>
            </label>
            <label class="row"><span>Y scale</span>
              <select bind:value={opts.y_scale} onchange={refresh}>
                {#each SCALES as s (s)}<option value={s}>{s}</option>{/each}
              </select>
            </label>
            <label class="row"><span>X tick format</span>
              <select bind:value={opts.x_tick_format} onchange={refresh}>
                {#each TICK_FORMATS as t (t.value)}<option value={t.value}>{t.label}</option>{/each}
              </select>
            </label>
            <label class="row"><span>Y tick format</span>
              <select bind:value={opts.y_tick_format} onchange={refresh}>
                {#each TICK_FORMATS as t (t.value)}<option value={t.value}>{t.label}</option>{/each}
              </select>
            </label>
            <div class="row"><span>X limits</span>
              <span class="pair">
                <input type="number" step="any" placeholder="min" value={limits.xmin ?? ""}
                  oninput={(e) => setLimit("xmin", (e.target as HTMLInputElement).value)} onchange={refresh} />
                <input type="number" step="any" placeholder="max" value={limits.xmax ?? ""}
                  oninput={(e) => setLimit("xmax", (e.target as HTMLInputElement).value)} onchange={refresh} />
              </span>
            </div>
            <div class="row"><span>Y limits</span>
              <span class="pair">
                <input type="number" step="any" placeholder="min" value={limits.ymin ?? ""}
                  oninput={(e) => setLimit("ymin", (e.target as HTMLInputElement).value)} onchange={refresh} />
                <input type="number" step="any" placeholder="max" value={limits.ymax ?? ""}
                  oninput={(e) => setLimit("ymax", (e.target as HTMLInputElement).value)} onchange={refresh} />
              </span>
            </div>
            <label class="row"><span>Grid</span>
              <input type="checkbox" bind:checked={opts.show_grid} onchange={refresh} />
            </label>
            <label class="row"><span>Zero baseline</span>
              <input type="checkbox" bind:checked={opts.zero_baseline} onchange={refresh} />
            </label>
            <label class="row"><span>Tick angle</span>
              <input type="number" value={String(opts.tick_angle ?? 0)} step={1}
                oninput={(e) => { opts.tick_angle = Number((e.target as HTMLInputElement).value); }}
                onchange={refresh} />
            </label>
            <label class="row"><span>Tick direction</span>
              <select bind:value={opts.tick_dir} onchange={refresh}>
                {#each TICK_DIRS as t (t)}<option value={t}>{t}</option>{/each}
              </select>
            </label>
            <label class="row"><span>Axis line</span>
              <input type="checkbox" bind:checked={opts.show_axis_line} onchange={refresh} />
            </label>
            <label class="row"><span>Axis line width</span>
              <input type="number" value={String(opts.axis_line_width ?? 1)} step={1}
                oninput={(e) => { opts.axis_line_width = Number((e.target as HTMLInputElement).value); }}
                onchange={refresh} />
            </label>
          </details>

          <details class="opt-group" open>
            <summary class="opt-title">Legend & color</summary>
            <label class="row"><span>Position</span>
              <select bind:value={opts.legend_position} onchange={refresh}>
                {#each LEGEND_POS as p (p)}<option value={p}>{p}</option>{/each}
              </select>
            </label>
            <label class="row" title="Light draws a white, print-ready figure; exports match what you see"><span>Theme</span>
              <select bind:value={opts.theme} onchange={refresh}>
                <option value="dark">dark</option>
                <option value="light">light (print)</option>
              </select>
            </label>
            <label class="row"><span>Palette</span>
              <select bind:value={opts.palette} onchange={refresh} disabled={colorscaleCharts()}>
                {#each PALETTES as p (p)}<option value={p}>{p}</option>{/each}
              </select>
            </label>
            {#if colorscaleCharts()}
              <label class="row"><span>Colorscale</span>
                <select bind:value={opts.colorscale} onchange={refresh}>
                  {#each COLORSCALES as c (c)}<option value={c}>{c}</option>{/each}
                </select>
              </label>
            {/if}
          </details>

          {#if seriesNames().length > 1}
            <details class="opt-group">
              <summary class="opt-title">Series colours</summary>
              {#each seriesNames() as name (name)}
                <div class="row">
                  <span class="series-name" title={name}>{name}</span>
                  <span class="pair">
                    <input type="color" aria-label={`Colour for ${name}`}
                      value={opts.fmt_series_colors?.[name] ?? "#4c78a8"}
                      onchange={(e) => setSeriesColor(name, (e.target as HTMLInputElement).value)} />
                    {#if opts.fmt_series_colors?.[name]}
                      <button class="link" onclick={() => setSeriesColor(name, null)}>reset</button>
                    {/if}
                  </span>
                </div>
              {/each}
            </details>
          {/if}

          <details class="opt-group" open>
            <summary class="opt-title">Aggregation</summary>
            <label class="row"><span>Method</span>
              <select
                bind:value={opts.aggregation}
                onchange={refresh}
                disabled={!CAN_AGGREGATE.has(chartType)}
              >
                {#each AGGREGATIONS as a (a ?? "None")}<option value={a ?? "None"}>{a ?? "None"}</option>{/each}
              </select>
            </label>
          </details>

          <details class="opt-group" open>
            <summary class="opt-title">Values & markers</summary>
            <label class="row" title="Print each value on the chart"><span>Data labels</span>
              <input type="checkbox" checked={opts.data_labels}
                onchange={(e) => {
                  // "show_values" is the engine's older name for the same switch.
                  opts.data_labels = opts.show_values = (e.target as HTMLInputElement).checked;
                  refresh();
                }} />
            </label>
            {#if opts.data_labels}
              <label class="row"><span>Label position</span>
                <select bind:value={opts.dl_position} onchange={refresh}>
                  {#if BAR_LABEL_CHARTS.has(chartType.toLowerCase())}
                    <option value="outside">outside the bar</option>
                    <option value="inside">inside the bar</option>
                  {:else}
                    <option value="top center">above the point</option>
                    <option value="middle center">on the point</option>
                    <option value="bottom center">below the point</option>
                  {/if}
                </select>
              </label>
              <label class="row"><span>Show</span>
                <select bind:value={opts.dl_show} onchange={refresh}>
                  <option value="value">Y value</option>
                  <option value="label">X value</option>
                </select>
              </label>
              <label class="row"><span>Decimals</span>
                <input type="number" value={String(opts.dl_decimals ?? 2)} step={1}
                  oninput={(e) => { opts.dl_decimals = Number((e.target as HTMLInputElement).value); }}
                  onchange={refresh} />
              </label>
              <label class="row"><span>Font size</span>
                <input type="number" value={String(opts.dl_font_size ?? 11)} step={1}
                  oninput={(e) => { opts.dl_font_size = Number((e.target as HTMLInputElement).value); }}
                  onchange={refresh} />
              </label>
            {/if}
            {#if markerCharts()}
              <label class="row"><span>Show markers</span>
                <input type="checkbox" bind:checked={opts.show_markers} onchange={refresh} />
              </label>
            {/if}
          </details>

          <details class="opt-group" open>
            <summary class="opt-title">Labels & legend</summary>
            <label class="colfield"><span>Title</span>
              <input type="text" bind:value={opts.title} onchange={refresh} placeholder="Chart title" />
            </label>
            <label class="colfield"><span>Subtitle</span>
              <input type="text" bind:value={opts.subtitle} onchange={refresh} placeholder="Optional subtitle" />
            </label>
            <label class="colfield"><span>X axis title</span>
              <input type="text" bind:value={opts.x_title} onchange={refresh} placeholder="Auto" />
            </label>
            <label class="colfield"><span>Y axis title</span>
              <input type="text" bind:value={opts.y_title} onchange={refresh} placeholder="Auto" />
            </label>
            <label class="colfield"><span>Legend title</span>
              <input type="text" bind:value={opts.legend_title} onchange={refresh} placeholder="" />
            </label>
            <div class="row"><span>Title font</span>
              <select bind:value={opts.font_title_family} onchange={refresh}>
                {#each FONTS as f (f)}<option value={f}>{f}</option>{/each}
              </select>
            </div>
            <label class="row"><span>Title size</span>
              <input type="number" value={String(opts.font_title_size ?? 18)} step={1}
                oninput={(e) => { opts.font_title_size = Number((e.target as HTMLInputElement).value); }}
                onchange={refresh} />
            </label>
            <label class="row"><span>Bold title</span>
              <input type="checkbox" bind:checked={opts.font_title_bold} onchange={refresh} />
            </label>
            <div class="row"><span>Axis font</span>
              <select bind:value={opts.font_axis_family} onchange={refresh}>
                {#each FONTS as f (f)}<option value={f}>{f}</option>{/each}
              </select>
            </div>
            <label class="row"><span>Axis title size</span>
              <input type="number" value={String(opts.font_axis_size ?? 13)} step={1} min={6}
                oninput={(e) => { opts.font_axis_size = Number((e.target as HTMLInputElement).value) || 13; }}
                onchange={refresh} />
            </label>
            <div class="row"><span>Tick font</span>
              <select bind:value={opts.font_tick_family} onchange={refresh}>
                {#each FONTS as f (f)}<option value={f}>{f}</option>{/each}
              </select>
            </div>
            <label class="row"><span>Tick size</span>
              <input type="number" value={String(opts.font_tick_size ?? 11)} step={1} min={6}
                oninput={(e) => { opts.font_tick_size = Number((e.target as HTMLInputElement).value) || 11; }}
                onchange={refresh} />
            </label>
            <div class="row"><span>Legend font</span>
              <select bind:value={opts.font_legend_family} onchange={refresh}>
                {#each FONTS as f (f)}<option value={f}>{f}</option>{/each}
              </select>
            </div>
            <label class="row"><span>Legend size</span>
              <input type="number" value={String(opts.font_legend_size ?? 11)} step={1} min={6}
                oninput={(e) => { opts.font_legend_size = Number((e.target as HTMLInputElement).value) || 11; }}
                onchange={refresh} />
            </label>
          </details>

          <details class="opt-group" open>
            <summary class="opt-title">Overlays</summary>

            {#if chartType.toLowerCase() === "scatter plot"}
              <label class="row"><span>Regression</span>
                <input type="checkbox" bind:checked={opts.regression_line} onchange={refresh} />
              </label>
            {/if}
            {#if TREND_CHARTS.has(chartType.toLowerCase())}
            <label class="row"><span>Trend line</span>
              <input type="checkbox" bind:checked={opts.trend_line} onchange={refresh} />
            </label>
            {/if}
            {#if opts.trend_line && TREND_CHARTS.has(chartType.toLowerCase())}
              <div class="row"><span>Trend type</span>
                <select bind:value={opts.trend_type} onchange={refresh}>
                  {#each TREND_TYPES as t (t)}<option value={t}>{t}</option>{/each}
                </select>
              </div>
              {#if opts.trend_type === "Polynomial"}
                <label class="row"><span>Degree</span>
                  <input type="number" value={String(opts.trend_degree ?? 2)} step={1} min={1} max={6}
                    oninput={(e) => { opts.trend_degree = Number((e.target as HTMLInputElement).value); }}
                    onchange={refresh} />
                </label>
              {/if}
              <label class="row" title="Shaded band of ±1.96 residual standard deviations around the fitted curve"><span>Residual band</span>
                <input type="checkbox" bind:checked={opts.trend_ci} onchange={refresh} />
              </label>
              <label class="row"><span>Equation</span>
                <input type="checkbox" bind:checked={opts.trend_eq} onchange={refresh} />
              </label>
            {/if}
            {#if ERROR_BAR_CHARTS.has(chartType.toLowerCase())}
            <label class="row" title="Spread of the raw values within each X category (and colour group)"><span>Error bars</span>
              <input type="checkbox" bind:checked={opts.error_bars} onchange={refresh} />
            </label>
            {/if}
            {#if opts.error_bars && ERROR_BAR_CHARTS.has(chartType.toLowerCase())}
              <div class="row"><span>Error type</span>
                <select bind:value={opts.eb_type} onchange={refresh}>
                  {#each EB_TYPES as t (t)}<option value={t}>{t}</option>{/each}
                </select>
              </div>
              <div class="row"><span>Direction</span>
                <select bind:value={opts.eb_direction} onchange={refresh}>
                  {#each EB_DIRS as d (d)}<option value={d}>{d}</option>{/each}
                </select>
              </div>
              <label class="row"><span>Cap width</span>
                <input type="number" value={String(opts.eb_cap ?? 8)} step={1} min={0} max={30}
                  oninput={(e) => { opts.eb_cap = Number((e.target as HTMLInputElement).value) || 0; }}
                  onchange={refresh} />
              </label>
            {/if}
            <label class="row"><span>Ref line X</span>
              <input type="number" value={opts.ref_line_x === null ? "" : String(opts.ref_line_x)} step="any"
                oninput={(e) => {
                  const v = (e.target as HTMLInputElement).value;
                  opts.ref_line_x = v === "" || v === "-" ? null : Number(v);
                }}
                onchange={refresh} placeholder="—" />
            </label>
            <label class="row"><span>Ref line Y</span>
              <input type="number" value={opts.ref_line_y === null ? "" : String(opts.ref_line_y)} step="any"
                oninput={(e) => {
                  const v = (e.target as HTMLInputElement).value;
                  opts.ref_line_y = v === "" || v === "-" ? null : Number(v);
                }}
                onchange={refresh} placeholder="—" />
            </label>
            <label class="row"><span>Mean line</span>
              <input type="checkbox" bind:checked={opts.mean_line} onchange={refresh} />
            </label>
            <label class="row"><span>Median line</span>
              <input type="checkbox" bind:checked={opts.median_line} onchange={refresh} />
            </label>
          </details>

          <details class="opt-group" open>
            <summary class="opt-title">Format</summary>
            <label class="row"><span>Opacity</span>
              <input type="number" value={opts.fmt_opacity === null ? "" : String(opts.fmt_opacity)} step={0.1} min={0} max={1}
                oninput={(e) => {
                  const v = (e.target as HTMLInputElement).value;
                  opts.fmt_opacity = v === "" ? null : Math.min(1, Math.max(0, Number(v)));
                }}
                onchange={refresh} placeholder="auto" />
            </label>
            <div class="row"><span>Line style</span>
              <select bind:value={opts.fmt_line_style} onchange={refresh}>
                {#each LINE_STYLES as s (s)}<option value={s}>{s}</option>{/each}
              </select>
            </div>
            <div class="row"><span>Marker symbol</span>
              <select bind:value={opts.fmt_marker_symbol} onchange={refresh}>
                {#each MARKER_SYMBOLS as s (s)}<option value={s}>{s}</option>{/each}
              </select>
            </div>
            <label class="row"><span>Marker size</span>
              <input type="number" value={opts.fmt_marker_size === null ? "" : String(opts.fmt_marker_size)} step={1} min={1}
                oninput={(e) => {
                  const v = (e.target as HTMLInputElement).value;
                  opts.fmt_marker_size = v === "" ? null : Number(v);
                }}
                onchange={refresh} placeholder="auto" />
            </label>
          </details>

          <details class="opt-group" open>
            <summary class="opt-title">Annotation</summary>
            <label class="row"><span>Add annotation</span>
              <input type="checkbox" bind:checked={opts.annotation_enable} onchange={refresh} />
            </label>
            {#if opts.annotation_enable}
              <label class="colfield"><span>Text</span>
                <input type="text" bind:value={opts.annotation_text} onchange={refresh} placeholder="Annotation text" />
              </label>
              <label class="row"><span>X (0–1)</span>
                <input type="number" value={String(opts.annotation_x ?? 0.5)} step={0.05} min={0} max={1}
                  oninput={(e) => { opts.annotation_x = Number((e.target as HTMLInputElement).value); }}
                  onchange={refresh} />
              </label>
              <label class="row"><span>Y (0–1)</span>
                <input type="number" value={String(opts.annotation_y ?? 0.5)} step={0.05} min={0} max={1}
                  oninput={(e) => { opts.annotation_y = Number((e.target as HTMLInputElement).value); }}
                  onchange={refresh} />
              </label>
              <label class="row"><span>Arrow</span>
                <input type="checkbox" bind:checked={opts.annotation_arrow} onchange={refresh} />
              </label>
              <label class="row"><span>Font size</span>
                <input type="number" value={String(opts.annotation_fontsize ?? 14)} step={1}
                  oninput={(e) => { opts.annotation_fontsize = Number((e.target as HTMLInputElement).value); }}
                  onchange={refresh} />
              </label>
            {/if}
          </details>

          <details class="opt-group" open>
            <summary class="opt-title">Chart-specific</summary>
            {#each chartMeta()?.options ?? [] as o (o.key)}
              {#if o.kind === "boolean"}
                <label class="row"><span>{o.label}</span>
                  <input type="checkbox" checked={!!extraOpts[o.key]}
                    onchange={(e) => setExtraOpt(o.key, (e.target as HTMLInputElement).checked)} />
                </label>
              {:else if o.kind === "select"}
                <label class="row"><span>{o.label}</span>
                  <select value={String(extraOpts[o.key] ?? o.default ?? "")}
                    onchange={(e) => setExtraOpt(o.key, (e.target as HTMLSelectElement).value)}>
                    {#each o.options ?? [] as c (c)}<option value={c}>{c}</option>{/each}
                  </select>
                </label>
              {:else}
                <label class="row"><span>{o.label}</span>
                  <input type="number" min={o.min} max={o.max} step={o.step ?? "any"}
                    placeholder={o.default === null ? "—" : ""}
                    value={extraOpts[o.key] === null || extraOpts[o.key] === undefined ? "" : String(extraOpts[o.key])}
                    oninput={(e) => {
                      const raw = (e.target as HTMLInputElement).value;
                      const v = raw.trim() === "" ? null : Number(raw);
                      extraOpts[o.key] = v !== null && Number.isFinite(v) ? v : null;
                    }}
                    onchange={refresh} />
                </label>
              {/if}
            {/each}
            {#if chartType.toLowerCase() === "histogram"}
              <label class="row"><span>Bins</span>
                <input type="number" value={String(opts.nbins ?? 30)} step={1} min={1}
                  oninput={(e) => { opts.nbins = Number((e.target as HTMLInputElement).value); }}
                  onchange={refresh} />
              </label>
            {/if}
            {#if chartType.toLowerCase() === "histogram"}
              <div class="row"><span>Marginal</span>
                <select bind:value={opts.marginal} onchange={refresh}>
                  <option value="none">none</option>
                  <option value="box">box</option>
                  <option value="violin">violin</option>
                  <option value="rug">rug</option>
                </select>
              </div>
              <div class="row"><span>Bar mode</span>
                <select bind:value={opts.barmode} onchange={refresh}>
                  <option value="overlay">overlay</option>
                  <option value="stack">stack</option>
                  <option value="group">group</option>
                </select>
              </div>
              <div class="row" title="Overlay a fitted normal curve and/or a kernel density estimate"><span>Fitted curve</span>
                <select bind:value={opts.dist_overlay} onchange={refresh}>
                  {#each DIST_OVERLAYS as d (d)}<option value={d}>{d}</option>{/each}
                </select>
              </div>
            {/if}
            {#if chartType.toLowerCase() === "marginal plot"}
              <div class="row"><span>Marginals</span>
                <select
                  value={MARGINALS.includes(opts.marginal) ? opts.marginal : "histogram"}
                  onchange={(e) => { opts.marginal = (e.target as HTMLSelectElement).value; refresh(); }}
                >
                  {#each MARGINALS as m (m)}<option value={m}>{m}</option>{/each}
                </select>
              </div>
            {/if}
            {#if chartType.toLowerCase() === "box plot"}
              <label class="row"><span>Notched</span>
                <input type="checkbox" bind:checked={opts.notched} onchange={refresh} />
              </label>
            {/if}
            {#if chartType.toLowerCase() === "box plot"}
              <div class="row"><span>Points</span>
                <select bind:value={opts.box_points} onchange={refresh}>
                  {#each BOX_POINTS as p (p)}<option value={p}>{p}</option>{/each}
                </select>
              </div>
            {/if}
            {#if chartType.toLowerCase() === "violin plot"}
              <div class="row"><span>Points</span>
                <select bind:value={opts.violin_points} onchange={refresh}>
                  {#each VIOLIN_POINTS as p (p)}<option value={p}>{p}</option>{/each}
                </select>
              </div>
              <label class="row"><span>Show box</span>
                <input type="checkbox" bind:checked={opts.show_box} onchange={refresh} />
              </label>
            {/if}
            {#if chartType.toLowerCase() === "pie chart"}
              <label class="row"><span>Donut hole</span>
                <input type="number" value={String(opts.donut_hole ?? 0)} step={0.05} min={0} max={0.9}
                  oninput={(e) => { opts.donut_hole = Number((e.target as HTMLInputElement).value); }}
                  onchange={refresh} />
              </label>
            {/if}
            {#if chartType.toLowerCase() === "hexbin plot"}
              <label class="row"><span>Bins per axis</span>
                <input type="number" value={String(opts.hex_bins ?? 20)} step={1} min={2}
                  oninput={(e) => { opts.hex_bins = Number((e.target as HTMLInputElement).value); }}
                  onchange={refresh} />
              </label>
            {/if}
            {#if chartType.toLowerCase() === "3d scatter plot"}
              <label class="row"><span>Point opacity</span>
                <input type="number" value={String(opts.opacity_3d ?? 0.8)} step={0.1} min={0.1} max={1}
                  oninput={(e) => {
                    const v = Number((e.target as HTMLInputElement).value);
                    opts.opacity_3d = Number.isFinite(v) ? Math.min(1, Math.max(0.1, v)) : 0.8;
                  }}
                  onchange={refresh} />
              </label>
            {/if}
            {#if chartType.toLowerCase() === "bubble plot"}
              <label class="row"><span>Max size</span>
                <input type="number" value={String(opts.bubble_max_size ?? 40)} step={1} min={1}
                  oninput={(e) => { opts.bubble_max_size = Number((e.target as HTMLInputElement).value); }}
                  onchange={refresh} />
              </label>
            {/if}
            {#if ["line plot", "time series plot", "area chart", "run chart"].includes(chartType.toLowerCase())}
              <div class="row"><span>Curve</span>
                <select bind:value={opts.line_shape} onchange={refresh}>
                  <option value="linear">linear</option>
                  <option value="spline">spline</option>
                  <option value="hv">hv</option>
                  <option value="vh">vh</option>
                  <option value="hvh">hvh</option>
                </select>
              </div>
            {/if}
          </details>
        </div>

        <div class="canvas">
          {#if error}
            <div class="error">{error}</div>
          {:else if prop}
            {#if busy}<div class="updating" aria-live="polite">Updating…</div>{/if}
            {#if prop.sampled}
              <div class="sample-note">
                Preview drawn from a random {prop.sampled.shown.toLocaleString()} of
                {prop.sampled.total.toLocaleString()} rows. Click <b>Render</b> to chart every row.
              </div>
            {/if}
            <FigureBlock block={figureBlock()} bare plain={opts.theme === "light"} pythonCode={makePythonCode()}
              linkDataset={prop.sampled ? undefined : datasetId} />
            <p class="muted small">Box- or lasso-select points to select those rows in every linked graph and on the
              Data page.</p>
          {:else if busy}
            <div class="loading">Rendering…</div>
          {:else}
            <div class="hint">Assign variables above and click Render.</div>
          {/if}
        </div>
      </div>
    {/if}
  </div>
</div>

<style>
  .builder {
    display: flex;
    gap: 18px;
    height: 100%;
    overflow: hidden;
  }

  .rail {
    width: 280px;
    flex-shrink: 0;
    padding: 18px;
    border-radius: 14px;
    background: rgba(30, 32, 42, 0.4);
    border: 1px solid var(--border-soft);
    -webkit-backdrop-filter: blur(18px) saturate(140%);
    backdrop-filter: blur(18px) saturate(140%);
    overflow-y: auto;
  }

  .rail h3 {
    margin: 0 0 14px;
    font-size: 16px;
  }

  .field {
    margin-bottom: 12px;
  }
  .field label {
    display: block;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--muted);
    margin-bottom: 5px;
  }

  .splom-var-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(130px, 1fr));
    gap: 6px;
  }
  .splom-var {
    display: flex;
    align-items: center;
    gap: 7px;
    padding: 6px 8px;
    border-radius: 8px;
    border: 1px solid var(--border-soft);
    background: rgba(255, 255, 255, 0.04);
    cursor: pointer;
    user-select: none;
    transition: transform 0.12s ease, border-color 0.12s ease, background 0.12s ease;
  }
  .splom-var:hover {
    border-color: rgba(108, 179, 255, 0.5);
    background: rgba(108, 179, 255, 0.1);
  }
  .splom-var input {
    accent-color: #4c78a8;
    cursor: pointer;
  }
  .splom-var span {
    font-size: 12px;
    color: var(--text);
  }
  .series-toggle {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 4px;
    padding: 3px;
    margin-bottom: 12px;
    border-radius: 9px;
    border: 1px solid var(--border-soft);
    background: rgba(255, 255, 255, 0.03);
  }
  .series-toggle button {
    padding: 6px 4px;
    border: none;
    border-radius: 7px;
    background: transparent;
    color: var(--muted);
    font-size: 12px;
    cursor: pointer;
  }
  .series-toggle button.on {
    background: rgba(77, 163, 255, 0.18);
    color: var(--text);
  }
  .series-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin-bottom: 12px;
  }
  .series-card {
    padding: 8px;
    border-radius: 9px;
    border: 1px solid var(--border-soft);
    background: rgba(255, 255, 255, 0.03);
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .series-head {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .series-name {
    flex: 1;
    min-width: 0;
    padding: 5px 8px;
    border-radius: 7px;
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid var(--border-soft);
    color: var(--text);
    font-size: 12px;
  }
  .series-remove {
    width: 26px;
    height: 26px;
    flex-shrink: 0;
    border-radius: 7px;
    border: 1px solid var(--border-soft);
    background: transparent;
    color: var(--muted);
    font-size: 15px;
    line-height: 1;
    cursor: pointer;
  }
  .series-remove:hover {
    color: #ff8080;
    border-color: rgba(255, 128, 128, 0.5);
  }
  .series-pair {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px;
  }
  /* X and Y side by side, Z on its own row: three selects do not fit the rail. */
  .series-pair.three .series-field:last-child {
    grid-column: 1 / -1;
  }
  .series-pair.one {
    grid-template-columns: 1fr;
  }
  .series-field {
    display: flex;
    align-items: center;
    gap: 5px;
    min-width: 0;
    border-radius: 8px;
  }
  .series-axis {
    font-size: 10px;
    font-weight: 600;
    color: var(--muted);
    width: 10px;
    flex-shrink: 0;
  }
  .series-field select {
    min-width: 0;
    padding: 5px 6px;
    font-size: 12px;
  }
  .series-actions {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .series-add {
    padding: 6px 10px;
    border-radius: 8px;
    border: 1px dashed rgba(77, 163, 255, 0.5);
    background: rgba(77, 163, 255, 0.08);
    color: var(--text);
    font-size: 12px;
    cursor: pointer;
  }
  .series-add:disabled,
  .series-actions .link:disabled {
    opacity: 0.45;
    cursor: not-allowed;
  }
  .splom-hint {
    margin: 6px 0 0;
    font-size: 11px;
    color: var(--muted);
  }

  .chart-hint {
    margin: 0 0 4px;
    font-size: 12px;
    line-height: 1.4;
    color: var(--muted);
  }

  .section-title {
    margin: 12px 0 8px;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--muted);
    border-top: 1px solid var(--border-soft);
    padding-top: 12px;
  }

  select {
    width: 100%;
    padding: 7px 9px;
    border-radius: 8px;
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid var(--border-soft);
    color: var(--text);
    font-size: 13px;
  }
  input[type="checkbox"] {
    accent-color: #4da3ff;
  }

  .main {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .toolbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 14px 18px;
    border-radius: 14px;
    background: rgba(30, 32, 42, 0.4);
    border: 1px solid var(--border-soft);
    -webkit-backdrop-filter: blur(18px);
    backdrop-filter: blur(18px);
  }
  .toolbar h4 {
    margin: 0;
    font-size: 15px;
  }

  .body {
    flex: 1;
    display: flex;
    gap: 18px;
    min-height: 0;
  }

  .options {
    width: 240px;
    flex-shrink: 0;
    display: flex;
    flex-direction: column;
    gap: 14px;
    padding: 16px;
    border-radius: 14px;
    background: rgba(30, 32, 42, 0.4);
    border: 1px solid var(--border-soft);
    overflow-y: auto;
  }

  .opt-group {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .opt-title {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--muted);
    cursor: pointer;
    user-select: none;
    padding: 6px 0;
    list-style: none;
  }
  .opt-title::-webkit-details-marker { display: none; }
  .opt-title::marker { content: ""; }
  .row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    font-size: 13px;
  }
  .row select {
    width: auto;
    max-width: 140px;
  }
  .row input[type="number"] {
    width: 70px;
    padding: 5px 7px;
    border-radius: 7px;
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid var(--border-soft);
    color: var(--text);
    font-size: 12px;
  }
  .colfield {
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 12px;
  }
  .colfield input[type="text"],
  .colfield input {
    width: 100%;
    padding: 6px 8px;
    border-radius: 7px;
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid var(--border-soft);
    color: var(--text);
    font-size: 12px;
    box-sizing: border-box;
  }

  .canvas {
    flex: 1;
    min-width: 0;
    padding: 18px;
    border-radius: 14px;
    background: rgba(30, 32, 42, 0.25);
    border: 1px solid var(--border-soft);
    -webkit-backdrop-filter: blur(18px);
    backdrop-filter: blur(18px);
    overflow: auto;
  }

  .hint {
    height: 100%;
    display: grid;
    place-items: center;
    color: var(--muted);
    text-align: center;
    font-size: 14px;
  }
  .canvas {
    position: relative;
  }
  .updating {
    position: absolute;
    top: 10px;
    right: 14px;
    z-index: 2;
    padding: 3px 9px;
    border-radius: 999px;
    background: rgba(20, 23, 32, 0.85);
    border: 1px solid var(--border-soft);
    color: var(--muted);
    font-size: 11px;
    pointer-events: none;
  }
  .sample-note {
    margin-bottom: 10px;
    padding: 7px 11px;
    border-radius: 8px;
    background: rgba(233, 196, 106, 0.12);
    border: 1px solid rgba(233, 196, 106, 0.3);
    color: var(--text);
    font-size: 12px;
  }
  .pair {
    display: flex;
    align-items: center;
    gap: 5px;
  }
  .row .pair input[type="number"] {
    width: 58px;
  }
  .series-name {
    max-width: 110px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .link {
    border: none;
    background: none;
    color: var(--muted);
    font-size: 11px;
    cursor: pointer;
    text-decoration: underline;
    padding: 0;
  }
  .loading,
  .error {
    height: 100%;
    display: grid;
    place-items: center;
    font-size: 14px;
  }
  .error {
    color: #ff6b6b;
  }

  .primary {
    padding: 8px 16px;
    border-radius: 9px;
    border: none;
    background: linear-gradient(135deg, #4da3ff, #7a6bff);
    color: #fff;
    font-weight: 600;
    font-size: 13px;
  }
  .primary:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
  .var-chips { display: flex; flex-wrap: wrap; gap: 4px; margin: 4px 0 8px; max-height: 120px; overflow: auto; }
  .var-chip { font-size: 0.78rem; padding: 2px 8px; border-radius: 10px; border: 1px solid var(--border, #444);
    cursor: grab; user-select: none; }
  .var-chip.num { border-color: #4da3ff; }
  .drop-zone { border: 1px dashed transparent; border-radius: 6px; }
  .drop-zone.drop-ok { border-color: #21c354; }
  .drop-zone.drop-bad { border-color: #e45756; }
</style>
