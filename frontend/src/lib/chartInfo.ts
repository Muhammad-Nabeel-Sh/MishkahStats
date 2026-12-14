import type { BuilderCatalog, BuilderChartMeta } from "./api";

export const REQUIRES: Record<string, string[]> = {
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

export const OPTIONAL_ROLES: { role: string; label: string }[] = [
  { role: "color", label: "Color by" },
  { role: "facet", label: "Facet by" },
  { role: "size", label: "Size by" },
];

// Extra optional role fields shown per chart (e.g. X grouping for box/violin).
export const EXTRA_OPTIONAL: Record<string, string[]> = {
  "box plot": ["x"],
  "violin plot": ["x"],
  "ridgeline plot": ["x"],
  "individual value plot": ["x"],
};

export const ROLE_LABELS: Record<string, string> = {
  x: "X variable",
  y: "Y variable",
  y2: "Y2 variable",
  z: "Z variable",
  color: "Color by",
  facet: "Facet by",
  size: "Size by",
};

// Which optional roles each chart actually draws.
export const FACET_CHARTS = new Set([
  "scatter plot", "line plot", "bar chart", "stacked bar chart", "box plot", "violin plot",
  "density plot", "area chart", "ecdf plot", "bubble plot", "contour plot",
]);
export const SIZE_CHARTS = new Set(["scatter plot", "bubble plot", "3d scatter plot", "sunburst", "treemap"]);
export const NO_COLOR_CHARTS = new Set([
  "heatmap", "correlation heatmap", "correlogram", "q-q plot", "hexbin plot", "pie chart",
  "waterfall chart", "pareto chart", "dot plot",
]);

// Charts built from a *set* of variables rather than x/y roles. Each names
// the engine option that carries the set and the kind of variable it takes.
export type DimKey = "splom_dims" | "radar_vars" | "pc_dims";
export const MULTI_VAR: Record<string, { key: DimKey; numeric: boolean; hint: string; preselect: number }> = {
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

// Keep in step with engine/graph_builder get_catalog().
export const FALLBACK_CATALOG: { category: string; charts: string[] }[] = [
  { category: "Distribution", charts: ["Histogram", "Box Plot", "Violin Plot", "Density Plot", "ECDF Plot", "Q-Q Plot", "Ridgeline Plot", "Individual Value Plot", "Density (KDE) Plot", "Raincloud Plot"] },
  { category: "Comparison", charts: ["Bar Chart", "Stacked Bar Chart", "Dot Plot", "Funnel Chart", "Radar / Spider Chart", "Pareto Chart", "Interval Plot", "Means Plot (CI)", "Lollipop Chart", "Dumbbell Plot", "Paired (Before-After) Plot", "Population Pyramid", "Bullet Chart", "Slope Chart"] },
  { category: "Relationship", charts: ["Scatter Plot", "Line Plot", "Bubble Plot", "Scatterplot Matrix (SPLOM)", "Contour Plot", "3D Scatter Plot", "Hexbin Plot", "Marginal Plot", "Dual Y-axis Combo"] },
  { category: "Composition", charts: ["Pie Chart", "Area Chart", "Sunburst", "Treemap", "Waterfall Chart", "100% Stacked Bar", "Mosaic Plot", "Waffle Chart", "Likert Diverging Bar", "Marimekko Chart", "Streamgraph"] },
  { category: "Multivariate", charts: ["Heatmap", "Correlation Heatmap", "Parallel Coordinates", "Parallel Categories", "Correlogram"] },
  { category: "Time Series", charts: ["Time Series Plot", "Run Chart", "Calendar Heatmap", "ACF / PACF Plot", "Sparklines", "Lag Plot", "Seasonal Subseries Plot"] },
  { category: "Clinical / Diagnostic", charts: ["Kaplan-Meier Plot", "Forest Plot", "Bland-Altman Plot", "ROC Curve", "Confusion Matrix", "Precision-Recall Curve", "Sensitivity-Specificity Plot", "Calibration Plot", "Fagan Nomogram", "Nelson-Aalen Plot", "RMST Plot", "Volcano Plot", "Leave-One-Out Forest Plot", "Mountain Plot", "Decision Curve", "Cumulative Incidence Plot", "ROC Comparison", "Meta-Analysis Funnel Plot", "Galbraith Plot", "Baujat Plot"] },
  { category: "Quality / SPC", charts: ["Pareto Chart", "I-MR Chart", "Xbar-R Chart", "P Chart", "U Chart", "Capability Histogram", "Xbar-S Chart", "Tolerance Interval Plot", "NP Chart", "C Chart", "EWMA Chart", "CUSUM Chart"] },
];

export const CATEGORY_COLORS: Record<string, string> = {
  Distribution: "#4da3ff",
  Comparison: "#21c354",
  Relationship: "#a78bfa",
  Composition: "#f472b6",
  Multivariate: "#2dd4bf",
  "Time Series": "#e9c46a",
  "Clinical / Diagnostic": "#ff7a59",
  "Quality / SPC": "#94a3b8",
};

export function categoryColor(category: string): string {
  return CATEGORY_COLORS[category] ?? "#94a3b8";
}

export const CHART_INFO: Record<string, { description: string; keywords: string[] }> = {
  "Histogram": { description: "Bars showing how often values fall into each range of one numeric variable.", keywords: ["frequency", "bins", "shape"] },
  "Box Plot": { description: "Median, quartiles and outliers of a numeric variable, optionally split by group.", keywords: ["quartiles", "outliers", "spread"] },
  "Violin Plot": { description: "A box plot with the full density shape drawn on each side, to compare distributions by group.", keywords: ["density", "distribution", "groups"] },
  "Density Plot": { description: "A smooth curve of how values are spread, or a density surface over two variables.", keywords: ["kde", "smooth", "distribution"] },
  "ECDF Plot": { description: "The share of observations at or below each value, drawn as a step curve.", keywords: ["cumulative", "percentile", "distribution"] },
  "Q-Q Plot": { description: "Compares sample quantiles with a normal distribution to check whether the data look normal.", keywords: ["normality", "quantile", "normal probability"] },
  "Ridgeline Plot": { description: "Stacked, overlapping density curves, one per group, to compare distributions side by side.", keywords: ["joyplot", "density", "groups"] },
  "Individual Value Plot": { description: "Every observation drawn as a point per group, so small samples stay visible.", keywords: ["raw data", "strip plot", "points"] },
  "Density (KDE) Plot": { description: "A kernel density estimate of one numeric variable, optionally split by group.", keywords: ["kde", "kernel", "smooth"] },
  "Raincloud Plot": { description: "A half violin, a box and the raw points together, for a full view of each group.", keywords: ["violin", "raw data", "distribution"] },
  "Bar Chart": { description: "Bars sized by a count or an aggregated value for each category.", keywords: ["categories", "counts", "compare"] },
  "Stacked Bar Chart": { description: "Bars split into stacked segments to show how each category is made up.", keywords: ["stacked", "parts", "categories"] },
  "Dot Plot": { description: "A point for each category showing its mean or value, with optional error bars.", keywords: ["means", "categories", "cleveland"] },
  "Funnel Chart": { description: "Horizontal bars that narrow stage by stage, to show drop-off through a process.", keywords: ["stages", "conversion", "drop-off"] },
  "Radar / Spider Chart": { description: "Several variables on spokes around a centre, to compare profiles of groups.", keywords: ["spider", "profile", "multivariate"] },
  "Pareto Chart": { description: "Bars sorted from largest to smallest with a cumulative percentage line.", keywords: ["80/20", "defects", "cumulative"] },
  "Interval Plot": { description: "Group means with confidence intervals, to see which groups differ.", keywords: ["confidence interval", "means", "groups"] },
  "Means Plot (CI)": { description: "Group means joined by a line, with confidence interval bars around each.", keywords: ["confidence interval", "means", "anova"] },
  "Lollipop Chart": { description: "Bars drawn as a line with a dot on the end, a lighter alternative to a bar chart.", keywords: ["ranking", "categories", "compare"] },
  "Dumbbell Plot": { description: "Two points per category joined by a line, to show the change between two values.", keywords: ["change", "before after", "gap"] },
  "Paired (Before-After) Plot": { description: "Lines linking each subject's two measurements, to show paired change.", keywords: ["paired", "before after", "repeated measures"] },
  "Population Pyramid": { description: "Back-to-back horizontal bars comparing two groups across age bands or levels.", keywords: ["age", "demographics", "back to back"] },
  "Scatter Plot": { description: "Points showing how two numeric variables relate, with optional trend line.", keywords: ["correlation", "xy", "trend"] },
  "Line Plot": { description: "Points joined by lines to show how a value changes across an ordered variable.", keywords: ["trend", "sequence", "change"] },
  "Bubble Plot": { description: "A scatter plot where the size of each point carries a third variable.", keywords: ["size", "scatter", "three variables"] },
  "Scatterplot Matrix (SPLOM)": { description: "A grid of scatter plots for every pair among several numeric variables.", keywords: ["pairs", "splom", "correlation"] },
  "Contour Plot": { description: "Contour lines of the density of two numeric variables, like a map of where points cluster.", keywords: ["density", "2d", "topographic"] },
  "3D Scatter Plot": { description: "Points in three dimensions that you can rotate, for three numeric variables.", keywords: ["three dimensional", "rotate", "xyz"] },
  "Hexbin Plot": { description: "Hexagonal bins coloured by count, for scatter plots with too many points.", keywords: ["overplotting", "density", "large data"] },
  "Marginal Plot": { description: "A scatter plot with a histogram, box or violin along each axis.", keywords: ["scatter", "marginal", "distribution"] },
  "Dual Y-axis Combo": { description: "Bars and a line on two different y axes, for measures on different scales.", keywords: ["two axes", "combo", "secondary axis"] },
  "Pie Chart": { description: "A circle divided into slices showing each category's share of the total.", keywords: ["proportion", "share", "percent"] },
  "Area Chart": { description: "A line chart with the area below filled in, to show totals or stacked parts over an ordered axis.", keywords: ["filled", "cumulative", "trend"] },
  "Sunburst": { description: "Nested rings showing how a total splits across levels of a hierarchy.", keywords: ["hierarchy", "nested", "rings"] },
  "Treemap": { description: "Nested rectangles sized by value, to show a hierarchy and its biggest parts.", keywords: ["hierarchy", "rectangles", "share"] },
  "Waterfall Chart": { description: "Floating bars showing how a starting value rises and falls to a total.", keywords: ["bridge", "increase decrease", "running total"] },
  "100% Stacked Bar": { description: "Stacked bars scaled to the same length, to compare the mix between groups.", keywords: ["proportion", "stacked", "percent"] },
  "Mosaic Plot": { description: "Rectangles sized by the counts in a cross-tabulation of two categorical variables.", keywords: ["contingency", "cross tab", "categorical"] },
  "Heatmap": { description: "A grid of coloured cells showing a value for each pair of x and y categories.", keywords: ["matrix", "grid", "intensity"] },
  "Correlation Heatmap": { description: "A coloured matrix of correlations between all numeric variables.", keywords: ["correlation", "matrix", "pearson"] },
  "Parallel Coordinates": { description: "One line per row across several vertical axes, to compare many numeric variables at once.", keywords: ["multivariate", "axes", "profiles"] },
  "Parallel Categories": { description: "Ribbons flowing between categorical variables, to follow how groups combine.", keywords: ["flow", "categorical", "alluvial"] },
  "Correlogram": { description: "A correlation matrix with a scatter, histogram and coefficient for each pair.", keywords: ["correlation", "pairs", "matrix"] },
  "Time Series Plot": { description: "A variable plotted against time to show trend and seasonality.", keywords: ["time", "trend", "temporal"] },
  "Run Chart": { description: "Values in time order with the median line, to spot shifts and trends in a process.", keywords: ["process", "median", "quality improvement"] },
  "Calendar Heatmap": { description: "Days laid out as a calendar and coloured by value, to see weekly and seasonal patterns.", keywords: ["calendar", "daily", "seasonal"] },
  "ACF / PACF Plot": { description: "Autocorrelation and partial autocorrelation by lag, to find structure in a time series.", keywords: ["autocorrelation", "lag", "arima"] },
  "Kaplan-Meier Plot": { description: "Survival curves showing the chance of staying event-free over time, by group.", keywords: ["survival", "time to event", "censoring"] },
  "Forest Plot": { description: "Effect estimates with confidence intervals, one row per study or subgroup.", keywords: ["meta-analysis", "effect size", "odds ratio"] },
  "Bland-Altman Plot": { description: "Differences between two measurement methods against their average, with limits of agreement.", keywords: ["agreement", "method comparison", "bias"] },
  "ROC Curve": { description: "Sensitivity against 1 minus specificity across thresholds, with the area under the curve.", keywords: ["diagnostic accuracy", "AUC", "sensitivity"] },
  "I-MR Chart": { description: "Individual values and their moving range, to monitor a process measured one value at a time.", keywords: ["control chart", "SPC", "moving range"] },
  "Xbar-R Chart": { description: "Subgroup means and ranges, to monitor the centre and spread of a process.", keywords: ["control chart", "SPC", "subgroups"] },
  "P Chart": { description: "The proportion of defective items per sample, with control limits.", keywords: ["control chart", "SPC", "proportion defective"] },
  "U Chart": { description: "Defects per unit across samples, with control limits.", keywords: ["control chart", "SPC", "defects per unit"] },
  "Capability Histogram": { description: "A histogram with specification limits, to judge whether a process meets requirements.", keywords: ["process capability", "Cpk", "specification limits"] },
  "Confusion Matrix": { description: "Counts of actual against predicted classes, with accuracy and kappa.", keywords: ["classification", "accuracy", "diagnostic"] },
  "Precision-Recall Curve": { description: "Precision against recall across thresholds, best when positives are rare.", keywords: ["precision", "recall", "average precision"] },
  "Sensitivity-Specificity Plot": { description: "Sensitivity and specificity at each threshold, to choose a cut-off.", keywords: ["threshold", "cut-off", "Youden"] },
  "Calibration Plot": { description: "Observed against predicted risk by risk group, with the Brier score.", keywords: ["calibration", "prediction model", "Brier"] },
  "Fagan Nomogram": { description: "How a test result moves pre-test probability to post-test probability.", keywords: ["likelihood ratio", "post-test", "diagnostic"] },
  "Nelson-Aalen Plot": { description: "Cumulative hazard over time, by group, with a confidence band.", keywords: ["survival", "cumulative hazard", "time to event"] },
  "RMST Plot": { description: "Survival curves with the restricted mean survival time shaded up to a time limit.", keywords: ["survival", "RMST", "restricted mean"] },
  "Volcano Plot": { description: "Effect size against significance, to pick out large significant effects.", keywords: ["omics", "fold change", "p-value"] },
  "Leave-One-Out Forest Plot": { description: "The pooled estimate recomputed with each study left out in turn.", keywords: ["meta-analysis", "sensitivity", "influence"] },
  "Mountain Plot": { description: "The folded distribution of differences between two measurement methods.", keywords: ["method comparison", "agreement", "differences"] },
  "Xbar-S Chart": { description: "Subgroup means and standard deviations, for larger subgroups.", keywords: ["control chart", "SPC", "standard deviation"] },
  "Tolerance Interval Plot": { description: "Limits expected to cover a stated share of the population.", keywords: ["tolerance", "specification", "coverage"] },
  "Waffle Chart": { description: "A 10 by 10 grid where each square is one percent of the total.", keywords: ["parts of whole", "percent", "proportion"] },
  "Bullet Chart": { description: "Actual values against a target marker for each category.", keywords: ["target", "KPI", "progress"] },
  "Slope Chart": { description: "Lines between two to five time points, showing what rose and what fell.", keywords: ["change", "before after", "ranking"] },
  "Sparklines": { description: "Small trend lines, one per series, marking the low, high and last value.", keywords: ["trend", "small multiples", "compact"] },
  "Decision Curve": { description: "Net benefit of acting on a prediction model at each risk threshold, against treating all or none.", keywords: ["net benefit", "clinical utility", "threshold"] },
  "Cumulative Incidence Plot": { description: "Probability of each type of event over time when events compete with each other.", keywords: ["competing risks", "survival", "Aalen-Johansen"] },
  "ROC Comparison": { description: "Two ROC curves on the same cases, with DeLong's test of the difference in AUC.", keywords: ["ROC", "AUC", "DeLong"] },
  "Meta-Analysis Funnel Plot": { description: "Study estimates against their standard errors, to look for small-study effects.", keywords: ["meta-analysis", "publication bias", "Egger"] },
  "Galbraith Plot": { description: "Standardised estimate against precision; outlying studies fall outside the band.", keywords: ["meta-analysis", "radial plot", "heterogeneity"] },
  "Baujat Plot": { description: "Which studies add most to heterogeneity and move the pooled result most.", keywords: ["meta-analysis", "heterogeneity", "influence"] },
  "NP Chart": { description: "Number of defective items per sample of constant size, with control limits.", keywords: ["control chart", "SPC", "defectives"] },
  "C Chart": { description: "Number of defects per inspection unit, with Poisson control limits.", keywords: ["control chart", "SPC", "defects"] },
  "EWMA Chart": { description: "Exponentially weighted moving average that picks up small persistent shifts.", keywords: ["control chart", "SPC", "small shifts"] },
  "CUSUM Chart": { description: "Cumulative sums of deviations from target, upward and downward.", keywords: ["control chart", "SPC", "cumulative sum"] },
  "Lag Plot": { description: "Each value against the value a fixed number of steps later.", keywords: ["autocorrelation", "time series", "randomness"] },
  "Seasonal Subseries Plot": { description: "One small series per month, quarter or weekday, with its mean.", keywords: ["seasonality", "time series", "month plot"] },
  "Likert Diverging Bar": { description: "Share of each answer per question, disagreement left and agreement right.", keywords: ["survey", "Likert", "ordinal"] },
  "Marimekko Chart": { description: "Column widths show each group's share; segments show the mix within it.", keywords: ["mosaic", "market share", "parts of whole"] },
  "Streamgraph": { description: "Stacked areas around a centre line showing a changing composition over time.", keywords: ["composition", "stacked area", "trend"] },
};

export function chartDescription(chart: string, catalog: BuilderCatalog | null): string {
  return CHART_INFO[chart]?.description ?? catalog?.meta?.[chart]?.hint ?? "";
}

// Mirrors seriesRolesBase() and roleLabel() in GraphBuilderPage.svelte.
export function chartNeeds(
  chart: string,
  catalog: BuilderCatalog | null,
): { required: string[]; optional: string[] } {
  const meta = catalog?.meta?.[chart];
  const label = (role: string) => meta?.labels?.[role] ?? ROLE_LABELS[role] ?? role;
  if (meta) {
    return { required: meta.required.map(label), optional: meta.optional.map(label) };
  }
  const tl = chart.toLowerCase();
  const req = REQUIRES[tl] ?? [];
  const extra = EXTRA_OPTIONAL[tl] ?? [];
  const optional = OPTIONAL_ROLES.map((o) => o.role).filter((r) =>
    r === "color" ? !NO_COLOR_CHARTS.has(tl)
    : r === "facet" ? FACET_CHARTS.has(tl)
    : SIZE_CHARTS.has(tl));
  const required = req.map(label);
  const multi = MULTI_VAR[tl];
  if (multi) required.unshift(multi.numeric ? "2+ numeric variables" : "2+ categorical variables");
  return { required, optional: [...extra.filter((r) => !req.includes(r)), ...optional].map(label) };
}

export function needsLine(chart: string, catalog: BuilderCatalog | null): string {
  const { required, optional } = chartNeeds(chart, catalog);
  const req = required.join(", ");
  if (!optional.length) return req;
  const opt = `optional ${optional.join(", ")}`;
  return req ? `${req} · ${opt}` : opt;
}

export function searchCharts(
  catalog: BuilderCatalog,
  query: string,
): { category: string; charts: string[] }[] {
  const q = query.trim().toLowerCase();
  if (!q) return catalog.categories.map((c) => ({ category: c.category, charts: [...c.charts] }));
  return catalog.categories
    .map((c) => ({
      category: c.category,
      charts: c.charts.filter((n) => {
        const info = CHART_INFO[n];
        return (
          n.toLowerCase().includes(q) ||
          c.category.toLowerCase().includes(q) ||
          chartDescription(n, catalog).toLowerCase().includes(q) ||
          (info?.keywords ?? []).some((k) => k.toLowerCase().includes(q))
        );
      }),
    }))
    .filter((c) => c.charts.length > 0);
}

export function distinctChartCount(catalog: BuilderCatalog): number {
  return new Set(catalog.categories.flatMap((c) => c.charts)).size;
}

export function pickAction(current: string, chosen: string): "keep" | "switch" {
  return current === chosen ? "keep" : "switch";
}

// Must match the hard-coded `chartType.toLowerCase() === …` rows in GraphBuilderPage's Chart-specific group.
// Charts whose Chart-specific group has hard-coded rows in the options column.
const CHART_SPECIFIC_ROWS = new Set([
  "histogram",
  "marginal plot",
  "box plot",
  "violin plot",
  "pie chart",
  "hexbin plot",
  "3d scatter plot",
  "bubble plot",
  "line plot",
  "time series plot",
  "area chart",
  "run chart",
]);

export function hasChartSpecific(chartType: string, meta: BuilderChartMeta | null): boolean {
  return (meta?.options?.length ?? 0) > 0 || CHART_SPECIFIC_ROWS.has(chartType.toLowerCase());
}
