// The Graph Builder's settings, kept in memory while the app is open so the
// chart is still there when the user leaves the page and comes back. Nothing
// is written to disk: a fresh launch starts with an empty builder.

export interface GraphBuilderOpts {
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

export interface GraphBuilderSeriesRow {
  x: string;
  y: string;
  z: string;
  name: string;
}

export interface GraphBuilderSnapshot {
  datasetId: string;
  category: string;
  chartType: string;
  mapping: Record<string, string | string[]>;
  opts: GraphBuilderOpts;
  limits: Record<"xmin" | "xmax" | "ymin" | "ymax", number | null>;
  extraOpts: Record<string, number | boolean | string | null>;
  seriesMode: boolean;
  seriesRows: GraphBuilderSeriesRow[];
}

let saved: GraphBuilderSnapshot | null = null;

export function saveGraphBuilder(s: GraphBuilderSnapshot): void {
  saved = structuredClone(s);
}

export function loadGraphBuilder(knownDatasetIds: string[]): GraphBuilderSnapshot | null {
  if (!saved || !knownDatasetIds.includes(saved.datasetId)) return null;
  return structuredClone(saved);
}

export function clearGraphBuilder(): void {
  saved = null;
}
