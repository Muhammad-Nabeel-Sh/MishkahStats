<script lang="ts">
  import { onMount } from "svelte";
  import type { FigureBlock as FigureBlockType } from "../types";
  import {
    getDatasets,
    getVariables,
    renderBuilderChart,
    type BuilderCatalog,
    type DatasetInfo,
  } from "../api";
  import type { VariableInfo as VI } from "../types";
  import FigureBlock from "./FigureBlock.svelte";

  let datasets = $state<DatasetInfo[]>([]);
  let variables = $state<VI[]>([]);
  let catalog = $state<BuilderCatalog | null>(null);
  let datasetId = $state<string>("");
  let category = $state<string>("");
  let chartType = $state<string>("");
  let prop = $state<null | { plotly: { data: unknown[]; layout: Record<string, unknown> } }>(null);
  let error = $state<string>("");
  let busy = $state<boolean>(false);

  const mapping = $state<Record<string, string | string[]>>({});
  const opts = $state<Record<string, unknown>>({
    palette: "Plotly",
    colorscale: "Viridis",
    legend_position: "top",
    x_scale: "linear",
    y_scale: "linear",
    x_tick_format: "none",
    y_tick_format: "none",
    nbins: 30,
    show_values: false,
    data_labels: false,
    show_markers: false,
    aggregation: "None",
    marginal: "none",
    barmode: "overlay",
  });

  const REQUIRES: Record<string, string[]> = {
    "scatter plot": ["x", "y"],
    "line plot": ["x", "y"],
    "bar chart": ["x"],
    "stacked bar chart": ["x", "y"],
    histogram: ["x"],
    "box plot": [],
    "violin plot": [],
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
    "ridgeline plot": ["x", "y"],
    "3d scatter plot": ["x", "y", "z"],
    sunburst: ["x"],
    treemap: ["x"],
    "radar / spider chart": [],
    "funnel chart": ["x", "y"],
    "parallel categories": [],
    "waterfall chart": ["x", "y"],
    "pareto chart": ["x"],
    "individual value plot": ["x", "y"],
    "interval plot": ["x", "y"],
    "dual y-axis combo": ["x", "y", "y2"],
    "marginal plot": ["x", "y"],
    "time series plot": ["x", "y"],
    "run chart": ["x", "y"],
  };

  const OPTIONAL_ROLES: { role: string; label: string }[] = [
    { role: "color", label: "Color by" },
    { role: "facet", label: "Facet by" },
    { role: "size", label: "Size by" },
  ];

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
  const TICK_FORMATS = ["none", "comma", "percent", "scientific"];
  const LEGEND_POS = ["top", "bottom", "left", "right", "none"];

  const CAN_AGGREGATE = new Set(["Bar Chart", "Line Plot", "Dot Plot", "Interval Plot"]);
  const NUMERIC_TYPES = new Set([
    "int", "float", "double", "tinyint", "smallint", "bigint",
    "ubigint", "utinyint", "usmallint", "hugeint", "uhugeint",
  ]);

  function isNumeric(type: string): boolean {
    return NUMERIC_TYPES.has((type || "").toLowerCase());
  }
  function numericNames(): Set<string> {
    return new Set(variables.filter((v) => isNumeric(v.type)).map((v) => v.name));
  }

  const CATEGORICAL_ROLES = new Set(["color", "facet"]);

  function roleOptions(role: string): VI[] {
    if (CATEGORICAL_ROLES.has(role)) {
      const num = numericNames();
      return variables.filter((v) => !num.has(v.name));
    }
    return variables;
  }

  function roleValue(role: string): string {
    const v = mapping[role];
    return Array.isArray(v) ? (v[0] ?? "") : (v ?? "");
  }
  function setRole(role: string, value: string) {
    mapping[role] = value || undefined;
  }

  function requiredRoles(): string[] {
    const req = REQUIRES[chartType.toLowerCase()] ?? [];
    return [...req, ...OPTIONAL_ROLES.map((o) => o.role)];
  }

  function canRender(): boolean {
    if (!datasetId || !chartType) return false;
    const req = REQUIRES[chartType.toLowerCase()] ?? [];
    return req.every((r) => roleValue(r).trim() !== "");
  }

  async function render(persist = false) {
    error = "";
    busy = true;
    try {
      const cleanMapping: Record<string, string | string[]> = {};
      for (const key of Object.keys(mapping)) {
        const v = mapping[key];
        if (v === undefined || v === "") continue;
        cleanMapping[key] = v;
      }
      const cleanOpts = Object.fromEntries(
        Object.entries(opts).filter(([, v]) => v !== undefined && v !== null && v !== "")
      );
      const res = await renderBuilderChart({
        dataset_id: datasetId,
        chart_type: chartType,
        mapping: cleanMapping,
        opts: cleanOpts,
        max_rows: persist ? undefined : 20000,
      });
      prop = res;
    } catch (e) {
      error = String(e);
      prop = null;
    } finally {
      busy = false;
    }
  }

  function refresh() {
    void render(false);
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
  }

  function chartsInCategory(): string[] {
    const cat = catalog?.categories.find((c) => c.category === category);
    return cat?.charts ?? [];
  }

  function figureBlock(): FigureBlockType {
    return {
      type: "figure",
      title: chartType ?? "Graph",
      plotly: prop ? (prop.plotly as FigureBlockType["plotly"]) : { data: [], layout: {} },
    };
  }

  onMount(async () => {
    try {
      datasets = await getDatasets();
      catalog = await getBuilderCatalog();
    } catch (e) {
      error = String(e);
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
      <div class="section-title">Variables</div>
      {#each requiredRoles() as role}
        {@const req = (REQUIRES[chartType.toLowerCase()] ?? []).includes(role)}
        <div class="field">
          <label>{ROLE_LABELS[role]}{req ? " *" : ""}</label>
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
        <button class="primary" disabled={!canRender()} onclick={() => render(true)}>
          {busy ? "Rendering…" : "Render"}
        </button>
      </div>

      <div class="body">
        <div class="options">
          <div class="opt-group">
            <div class="opt-title">Axes</div>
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
                {#each TICK_FORMATS as t (t)}<option value={t}>{t}</option>{/each}
              </select>
            </label>
            <label class="row"><span>Y tick format</span>
              <select bind:value={opts.y_tick_format} onchange={refresh}>
                {#each TICK_FORMATS as t (t)}<option value={t}>{t}</option>{/each}
              </select>
            </label>
            <label class="row"><span>Grid</span>
              <input type="checkbox" bind:checked={opts.show_grid} onchange={refresh} />
            </label>
            <label class="row"><span>Zero baseline</span>
              <input type="checkbox" bind:checked={opts.zero_baseline} onchange={refresh} />
            </label>
          </div>

          <div class="opt-group">
            <div class="opt-title">Legend & color</div>
            <label class="row"><span>Position</span>
              <select bind:value={opts.legend_position} onchange={refresh}>
                {#each LEGEND_POS as p (p)}<option value={p}>{p}</option>{/each}
              </select>
            </label>
            <label class="row"><span>Palette</span>
              <select bind:value={opts.palette} onchange={refresh}>
                {#each PALETTES as p (p)}<option value={p}>{p}</option>{/each}
              </select>
            </label>
            <label class="row"><span>Colorscale</span>
              <select bind:value={opts.colorscale} onchange={refresh}>
                {#each COLORSCALES as c (c)}<option value={c}>{c}</option>{/each}
              </select>
            </label>
          </div>

          <div class="opt-group">
            <div class="opt-title">Aggregation</div>
            <label class="row"><span>Method</span>
              <select
                bind:value={opts.aggregation}
                onchange={refresh}
                disabled={!CAN_AGGREGATE.has(chartType)}
              >
                {#each AGGREGATIONS as a (a ?? "None")}<option value={a ?? "None"}>{a ?? "None"}</option>{/each}
              </select>
            </label>
          </div>

          <div class="opt-group">
            <div class="opt-title">Values & markers</div>
            <label class="row"><span>Show values</span>
              <input type="checkbox" bind:checked={opts.show_values} onchange={refresh} />
            </label>
            <label class="row"><span>Data labels</span>
              <input type="checkbox" bind:checked={opts.data_labels} onchange={refresh} />
            </label>
            {#if opts.data_labels}
              <label class="row"><span>Label position</span>
                <select bind:value={opts.dl_position} onchange={refresh}>
                  <option value="top center">top center</option>
                  <option value="middle center">middle center</option>
                  <option value="outside">outside</option>
                  <option value="inside">inside</option>
                </select>
              </label>
            {/if}
            <label class="row"><span>Show markers</span>
              <input type="checkbox" bind:checked={opts.show_markers} onchange={refresh} />
            </label>
          </div>
        </div>

        <div class="canvas">
          {#if busy}
            <div class="loading">Rendering…</div>
          {:else if error}
            <div class="error">{error}</div>
          {:else if prop}
            <FigureBlock block={figureBlock()} bare />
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
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--muted);
  }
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
</style>
