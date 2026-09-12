<script lang="ts">
  import { onMount } from "svelte";
  import {
    getDistributionsCatalog,
    plotDistribution,
    runClt,
    runOverlay,
    runSampling,
    generateData,
  } from "../api";
  import type {
    DistributionMeta,
    DistributionParam,
    DistributionPlotResult,
    DistributionsCatalog,
    CltResult,
    OverlayResult,
    SamplingResult,
    GenerateResult,
  } from "../api";
  import type { FigureBlock as FigureBlockType } from "../types";
  import FigureBlock from "./FigureBlock.svelte";
  import RichText from "./RichText.svelte";

  let catalog = $state<DistributionsCatalog | null>(null);
  let error = $state("");

  type Section = "discrete" | "continuous" | "rdg" | "clt" | "overlay" | "sampling";
  let section = $state<Section>("discrete");

  const SECTIONS: { id: Section; label: string }[] = [
    { id: "discrete", label: "Discrete Distributions" },
    { id: "continuous", label: "Continuous Distributions" },
    { id: "rdg", label: "Random Data Generator" },
    { id: "clt", label: "CLT Simulator" },
    { id: "overlay", label: "Distribution Overlay" },
    { id: "sampling", label: "Sampling Simulator" },
  ];

  function goTo(s: Section) {
    section = s;
    if (s === "discrete" || s === "continuous") selectedId = null;
  }

  // ── Distribution browser ────────────────────────────────────────────────
  let selectedId = $state<string | null>(null);
  let params = $state<Record<string, unknown>>({});
  let plot = $state<DistributionPlotResult | null>(null);
  let plotLoading = $state(false);
  let plotError = $state("");

  const dists = $derived(catalog?.distributions ?? []);
  const sectionDists = $derived(
    dists.filter((d) =>
      section === "discrete" ? d.type === "Discrete" : d.type === "Continuous",
    ),
  );
  const selectedMeta = $derived<DistributionMeta | null>(
    dists.find((d) => d.id === selectedId) ?? null,
  );

  function openDist(id: string) {
    selectedId = id;
    const meta = dists.find((d) => d.id === id);
    if (!meta) return;
    params = {};
    for (const p of meta.params) {
      params[p.name] = p.default;
    }
    requestPlot();
  }

  let plotTimer: ReturnType<typeof setTimeout> | undefined;
  function requestPlot() {
    clearTimeout(plotTimer);
    plotTimer = setTimeout(async () => {
      if (!selectedId) return;
      plotLoading = true;
      plotError = "";
      try {
        plot = await plotDistribution(selectedId, params);
      } catch (e) {
        plotError = String(e);
      } finally {
        plotLoading = false;
      }
    }, 120);
  }

  function setParam(p: DistributionParam, value: unknown) {
    params[p.name] = value;
    requestPlot();
  }

  function fmt(v: unknown): string {
    if (typeof v === "number") return String(v);
    return String(v ?? "");
  }

  const plotBlock = $derived<FigureBlockType | null>(
    plot
      ? { type: "figure", title: selectedMeta?.name ?? "", plotly: plot.figure }
      : null,
  );

  // ── Random Data Generator ───────────────────────────────────────────────
  let rdgDist = $state("Normal");
  let rdgParams = $state<Record<string, unknown>>({});
  let rdgRows = $state(100);
  let rdgCols = $state(1);
  let rdgFixedSeed = $state(true);
  let rdgSeed = $state(42);
  let rdgClamp = $state(false);
  let rdgClampMin = $state(-100);
  let rdgClampMax = $state(100);
  let rdgRound = $state(false);
  let rdgRoundPlaces = $state(2);
  let rdgForceInt = $state(false);
  let rdgResult = $state<GenerateResult | null>(null);
  let rdgLoading = $state(false);
  let rdgError = $state("");

  const rdgDistMeta = $derived(
    catalog?.rdg.dists.find((d) => d.name === rdgDist) ?? null,
  );

  function defaultsFor(ps: DistributionParam[] | undefined): Record<string, unknown> {
    const out: Record<string, unknown> = {};
    for (const p of ps ?? []) out[p.name] = p.default;
    return out;
  }

  function selectRdgDist(e: Event) {
    rdgDist = (e.currentTarget as HTMLSelectElement).value;
    rdgParams = defaultsFor(
      catalog?.rdg.dists.find((d) => d.name === rdgDist)?.params,
    );
  }

  async function doGenerate() {
    if (!catalog) return;
    rdgLoading = true;
    rdgError = "";
    try {
      rdgResult = await generateData({
        dist: rdgDist,
        params: rdgParams,
        rows: rdgRows,
        cols: rdgCols,
        fixed_seed: rdgFixedSeed,
        seed: rdgFixedSeed ? rdgSeed : null,
        clamp_min: rdgClamp ? rdgClampMin : null,
        clamp_max: rdgClamp ? rdgClampMax : null,
        round_decimals: rdgRound ? rdgRoundPlaces : null,
        force_int: rdgForceInt,
      });
    } catch (e) {
      rdgError = String(e);
    } finally {
      rdgLoading = false;
    }
  }

  function downloadCsv() {
    if (!rdgResult) return;
    const blob = new Blob([rdgResult.csv], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `random_data_${rdgDist.toLowerCase().replace(/[^a-z0-9]+/g, "_")}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  // ── CLT Simulator ───────────────────────────────────────────────────────
  let cltSource = $state("Uniform");
  let cltParams = $state<Record<string, unknown>>({});
  let cltN = $state(5);
  let cltReps = $state(1000);
  let cltBins = $state(40);
  let cltNormal = $state(true);
  let cltQq = $state(true);
  let cltResult = $state<CltResult | null>(null);
  let cltLoading = $state(false);
  let cltError = $state("");

  const cltSourceMeta = $derived(
    catalog?.clt.sources.find((s) => s.name === cltSource) ?? null,
  );

  function selectCltSource(e: Event) {
    cltSource = (e.currentTarget as HTMLSelectElement).value;
    cltParams = defaultsFor(
      catalog?.clt.sources.find((s) => s.name === cltSource)?.params,
    );
    requestClt();
  }

  let cltTimer: ReturnType<typeof setTimeout> | undefined;
  function requestClt() {
    clearTimeout(cltTimer);
    cltTimer = setTimeout(async () => {
      cltLoading = true;
      cltError = "";
      try {
        cltResult = await runClt({
          source: cltSource,
          params: cltParams,
          n: cltN,
          reps: cltReps,
          bins: cltBins,
          show_normal: cltNormal,
          show_qq: cltQq,
        });
      } catch (e) {
        cltError = String(e);
      } finally {
        cltLoading = false;
      }
    }, 120);
  }

  // ── Overlay ─────────────────────────────────────────────────────────────
  let ovDist1 = $state("Normal");
  let ovParams1 = $state<Record<string, unknown>>({});
  let ovDist2 = $state("t");
  let ovParams2 = $state<Record<string, unknown>>({});
  let ovResult = $state<OverlayResult | null>(null);
  let ovLoading = $state(false);
  let ovError = $state("");

  const ovMeta1 = $derived(
    catalog?.overlay.dists.find((d) => d.name === ovDist1) ?? null,
  );
  const ovMeta2 = $derived(
    catalog?.overlay.dists.find((d) => d.name === ovDist2) ?? null,
  );

  function selectOv1(e: Event) {
    ovDist1 = (e.currentTarget as HTMLSelectElement).value;
    ovParams1 = defaultsFor(
      catalog?.overlay.dists.find((d) => d.name === ovDist1)?.params,
    );
    requestOverlay();
  }

  function selectOv2(e: Event) {
    ovDist2 = (e.currentTarget as HTMLSelectElement).value;
    ovParams2 = defaultsFor(
      catalog?.overlay.dists.find((d) => d.name === ovDist2)?.params,
    );
    requestOverlay();
  }

  let ovTimer: ReturnType<typeof setTimeout> | undefined;
  function requestOverlay() {
    clearTimeout(ovTimer);
    ovTimer = setTimeout(async () => {
      ovLoading = true;
      ovError = "";
      try {
        ovResult = await runOverlay(ovDist1, ovParams1, ovDist2, ovParams2);
      } catch (e) {
        ovError = String(e);
      } finally {
        ovLoading = false;
      }
    }, 120);
  }

  // ── Sampling Simulator ──────────────────────────────────────────────────
  let ssDist = $state("Normal");
  let ssN = $state(500);
  let ssBins = $state(40);
  let ssResult = $state<SamplingResult | null>(null);
  let ssLoading = $state(false);
  let ssError = $state("");

  let ssTimer: ReturnType<typeof setTimeout> | undefined;
  function requestSampling() {
    clearTimeout(ssTimer);
    ssTimer = setTimeout(async () => {
      ssLoading = true;
      ssError = "";
      try {
        ssResult = await runSampling(ssDist, ssN, ssBins);
      } catch (e) {
        ssError = String(e);
      } finally {
        ssLoading = false;
      }
    }, 120);
  }

  onMount(async () => {
    try {
      catalog = await getDistributionsCatalog();
      if (catalog) {
        rdgParams = defaultsFor(
          catalog.rdg.dists.find((d) => d.name === rdgDist)?.params,
        );
        cltParams = defaultsFor(
          catalog.clt.sources.find((s) => s.name === cltSource)?.params,
        );
        ovParams1 = defaultsFor(
          catalog.overlay.dists.find((d) => d.name === ovDist1)?.params,
        );
        ovParams2 = defaultsFor(
          catalog.overlay.dists.find((d) => d.name === ovDist2)?.params,
        );
        requestClt();
        requestOverlay();
        requestSampling();
      }
    } catch (e) {
      error = String(e);
    }
  });
</script>

<h2>Distributions</h2>
<p class="hint">
  Interactive probability distributions: explore shapes, moments and the
  statistics built on them. All computation runs on the local engine.
</p>

{#if error}
  <div class="sec sec-error">{error}</div>
{/if}

<div class="subnav">
  {#each SECTIONS as s (s.id)}
    <button class:active={section === s.id} onclick={() => goTo(s.id)}>
      {s.label}
    </button>
  {/each}
</div>

{#if !catalog}
  <div class="sec sec-blue">Loading distribution catalog…</div>

{:else if section === "discrete" || section === "continuous"}
  {#if selectedId === null}
    <p class="hint">
      {section === "discrete"
        ? "These distributions model **counts** and **event frequencies** — the probability of each specific outcome is non-zero."
        : "These distributions model **measurements** and **continuous quantities** — probability is defined over intervals."}
    </p>
    <div class="dist-grid">
      {#each sectionDists as d (d.id)}
        <button class="dist-btn" onclick={() => openDist(d.id)}>{d.name}</button>
      {/each}
    </div>
  {:else if selectedMeta}
    <button class="secondary" onclick={() => (selectedId = null)}>
      ← Back
    </button>
    <h3 style="margin: 10px 0 0">{selectedMeta.name}</h3>

    <div class="dist-layout">
      <div class="col-controls">
        <div class="card">
          <h4 class="sec-title">Formula</h4>
          <RichText text={`$$${selectedMeta.formula}$$`} />
          <h4 class="sec-title" style="margin-top: 16px">Parameters</h4>
          {#each selectedMeta.params as p (p.name)}
            {#if p.kind === "select"}
              <label for="dp-{p.name}">{p.label}</label>
              <select
                id="dp-{p.name}"
                value={String(params[p.name] ?? "")}
                onchange={(e) =>
                  setParam(p, (e.currentTarget as HTMLSelectElement).value)}
              >
                {#each p.options ?? [] as opt}
                  <option value={opt}>{opt}</option>
                {/each}
              </select>
            {:else}
              <label for="dp-{p.name}">{p.label}</label>
              <div class="slider-row">
                <input
                  id="dp-{p.name}"
                  type="range"
                  min={p.min}
                  max={p.max}
                  step={p.step}
                  value={Number(params[p.name] ?? p.default ?? 0)}
                  oninput={(e) =>
                    setParam(p, Number((e.currentTarget as HTMLInputElement).value))}
                />
                <span class="slider-val">{fmt(params[p.name] ?? p.default)}</span>
              </div>
            {/if}
          {/each}
        </div>
      </div>

      <div class="col-plot">
        {#if plotError}
          <div class="sec sec-error">{plotError}</div>
        {/if}
        {#if plotLoading}
          <div class="sec sec-blue">Computing…</div>
        {:else if plot}
          {#if plotBlock}
            <FigureBlock block={plotBlock} cacheKey={selectedMeta.id + JSON.stringify(params)} />
          {/if}

          {#if plot.moments}
            <div class="metrics-row">
              <div class="metric">
                <span class="metric-label">Mean</span>
                <span class="metric-value">{plot.moments.mean?.toFixed(4) ?? "—"}</span>
              </div>
              <div class="metric">
                <span class="metric-label">Variance</span>
                <span class="metric-value">{plot.moments.variance?.toFixed(4) ?? "—"}</span>
              </div>
              <div class="metric">
                <span class="metric-label">Skewness</span>
                <span class="metric-value">{plot.moments.skewness?.toFixed(4) ?? "—"}</span>
              </div>
              <div class="metric">
                <span class="metric-label">Kurtosis</span>
                <span class="metric-value">{plot.moments.kurtosis?.toFixed(4) ?? "—"}</span>
              </div>
            </div>
          {/if}
          {#if plot.moments_note}
            <p class="hint">{plot.moments_note}</p>
          {/if}
          {#if plot.metrics}
            <div class="metrics-row">
              {#each plot.metrics as m (m.label)}
                <div class="metric">
                  <span class="metric-label">{m.label}</span>
                  <span class="metric-value">{m.value}</span>
                </div>
              {/each}
            </div>
          {/if}

          <div class="sec sec-blue">
            <h4 class="sec-title">Interpretation</h4>
            <RichText text={plot.interpretation} />
          </div>
          <div class="sec sec-indigo">
            <h4 class="sec-title">Applications</h4>
            <RichText text={plot.applications.map((a) => `- ${a}`).join("\n")} />
          </div>
          <div class="sec sec-amber">
            <h4 class="sec-title">Associated Tests</h4>
            <RichText text={plot.associated_tests.map((a) => `- ${a}`).join("\n")} />
          </div>
        {/if}
      </div>
    </div>
  {/if}

{:else if section === "rdg"}
  <p class="hint">
    Generate random data following a specified distribution. Similar to
    <b>Minitab's Calc → Random Data</b>. Generate single or multiple columns
    and download as CSV.
  </p>
  <div class="tool-layout">
    <div class="col-controls">
      <div class="card">
        <h4 class="sec-title">Configuration</h4>
        <label for="rdg-dist">Distribution</label>
        <select id="rdg-dist" value={rdgDist} onchange={selectRdgDist}>
          {#each catalog.rdg.dists as d (d.name)}
            <option value={d.name}>{d.name}</option>
          {/each}
        </select>

        <label for="rdg-rows">Rows (Observations)</label>
        <div class="slider-row">
          <input id="rdg-rows" type="range" min="1" max="10000" step="1" bind:value={rdgRows} />
          <span class="slider-val">{rdgRows}</span>
        </div>

        <label for="rdg-cols">Columns (Samples)</label>
        <div class="slider-row">
          <input id="rdg-cols" type="range" min="1" max="100" step="1" bind:value={rdgCols} />
          <span class="slider-val">{rdgCols}</span>
        </div>

        <label class="check-row">
          <input type="checkbox" bind:checked={rdgFixedSeed} />
          <span>Fixed Seed</span>
        </label>
        {#if rdgFixedSeed}
          <label for="rdg-seed">Seed Value</label>
          <input id="rdg-seed" type="number" min="0" max="999999" step="1" bind:value={rdgSeed} />
        {/if}

        {#if rdgDistMeta}
          <h4 class="sec-title" style="margin-top: 16px">Distribution Parameters</h4>
          {#each rdgDistMeta.params as p (p.name)}
            <label for="rdgp-{p.name}">{p.label}</label>
            <div class="slider-row">
              <input
                id="rdgp-{p.name}"
                type="range"
                min={p.min}
                max={p.max}
                step={p.step}
                value={Number(rdgParams[p.name] ?? p.default ?? 0)}
                oninput={(e) =>
                  (rdgParams[p.name] = Number((e.currentTarget as HTMLInputElement).value))}
              />
              <span class="slider-val">{fmt(rdgParams[p.name] ?? p.default)}</span>
            </div>
          {/each}
        {/if}

        <h4 class="sec-title" style="margin-top: 16px">Optional Constraints</h4>
        <label class="check-row">
          <input type="checkbox" bind:checked={rdgClamp} />
          <span>Min/Max Range</span>
        </label>
        {#if rdgClamp}
          <label for="rdg-cmin">Min Value</label>
          <input id="rdg-cmin" type="number" bind:value={rdgClampMin} />
          <label for="rdg-cmax">Max Value</label>
          <input id="rdg-cmax" type="number" bind:value={rdgClampMax} />
        {/if}
        <label class="check-row">
          <input type="checkbox" bind:checked={rdgRound} />
          <span>Round to Decimals</span>
        </label>
        {#if rdgRound}
          <label for="rdg-places">Decimal Places</label>
          <div class="slider-row">
            <input id="rdg-places" type="range" min="0" max="10" step="1" bind:value={rdgRoundPlaces} />
            <span class="slider-val">{rdgRoundPlaces}</span>
          </div>
        {/if}
        <label class="check-row">
          <input type="checkbox" bind:checked={rdgForceInt} />
          <span>Force Integers</span>
        </label>
        {#if rdgDistMeta?.discrete}
          <p class="hint">This distribution generates integers by default.</p>
        {/if}

        <button class="calc-btn" onclick={doGenerate} disabled={rdgLoading}>
          {rdgLoading ? "Generating…" : "Generate Data"}
        </button>
        {#if rdgError}
          <div class="sec sec-error">{rdgError}</div>
        {/if}
      </div>
    </div>

    <div class="col-plot">
      {#if rdgResult}
        <div class="sec sec-blue">
          <h4 class="sec-title">Summary</h4>
          <RichText
            text={`**Summary:** ${rdgResult.summary.shape[0]} rows × ${rdgResult.summary.shape[1]} columns\n\n**Distribution:** ${rdgResult.summary.distribution}\n\n**Parameters:** ${JSON.stringify(rdgResult.summary.parameters)}`}
          />
        </div>

        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                {#each rdgResult.preview.columns as c (c)}
                  <th>{c}</th>
                {/each}
              </tr>
            </thead>
            <tbody>
              {#each rdgResult.preview.rows as row, i (i)}
                <tr>
                  {#each row as cell, j (j)}
                    <td>{typeof cell === "number" ? cell.toFixed(4) : cell}</td>
                  {/each}
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
        {#if rdgResult.summary.shape[0] > 100}
          <p class="hint">Showing first 100 of {rdgResult.summary.shape[0]} rows</p>
        {/if}

        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Column</th>
                <th>Count</th>
                <th>Mean</th>
                <th>Std</th>
                <th>Min</th>
                <th>Max</th>
              </tr>
            </thead>
            <tbody>
              {#each rdgResult.describe as d (d.column)}
                <tr>
                  <td>{d.column}</td>
                  <td>{d.count}</td>
                  <td>{d.mean.toFixed(4)}</td>
                  <td>{d.std?.toFixed(4) ?? "—"}</td>
                  <td>{d.min.toFixed(4)}</td>
                  <td>{d.max.toFixed(4)}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>

        <button onclick={downloadCsv}>Download as CSV</button>
      {:else}
        <div class="sec sec-blue">
          Configure the generator and click "Generate Data".
        </div>
      {/if}
    </div>
  </div>

{:else if section === "clt"}
  <p class="hint">
    The <b>Central Limit Theorem</b> states that the sampling distribution of
    the mean approaches a Normal distribution as the sample size increases,
    <b>regardless of the source distribution's shape</b>.
  </p>
  <div class="tool-layout">
    <div class="col-controls">
      <div class="card">
        <h4 class="sec-title">Controls</h4>
        <label for="clt-src">Source Distribution</label>
        <select id="clt-src" value={cltSource} onchange={selectCltSource}>
          {#each catalog.clt.sources as s (s.name)}
            <option value={s.name}>{s.name}</option>
          {/each}
        </select>

        {#each cltSourceMeta?.params ?? [] as p (p.name)}
          <label for="cltp-{p.name}">{p.label}</label>
          <div class="slider-row">
            <input
              id="cltp-{p.name}"
              type="range"
              min={p.min}
              max={p.max}
              step={p.step}
              value={Number(cltParams[p.name] ?? p.default ?? 0)}
              oninput={(e) => {
                cltParams[p.name] = Number((e.currentTarget as HTMLInputElement).value);
                requestClt();
              }}
            />
            <span class="slider-val">{fmt(cltParams[p.name] ?? p.default)}</span>
          </div>
        {/each}

        <label for="clt-n">Sample Size (n)</label>
        <div class="slider-row">
          <input id="clt-n" type="range" min="2" max="200" step="1" bind:value={cltN} oninput={requestClt} />
          <span class="slider-val">{cltN}</span>
        </div>

        <label for="clt-reps">Number of Repetitions</label>
        <div class="slider-row">
          <input id="clt-reps" type="range" min="100" max="10000" step="100" bind:value={cltReps} oninput={requestClt} />
          <span class="slider-val">{cltReps}</span>
        </div>

        <label for="clt-bins">Histogram Bins</label>
        <div class="slider-row">
          <input id="clt-bins" type="range" min="10" max="100" step="5" bind:value={cltBins} oninput={requestClt} />
          <span class="slider-val">{cltBins}</span>
        </div>

        <label class="check-row">
          <input type="checkbox" bind:checked={cltNormal} onchange={requestClt} />
          <span>Show Normal Fit</span>
        </label>
        <label class="check-row">
          <input type="checkbox" bind:checked={cltQq} onchange={requestClt} />
          <span>Show Q-Q Plot</span>
        </label>
      </div>
    </div>

    <div class="col-plot">
      {#if cltError}
        <div class="sec sec-error">{cltError}</div>
      {/if}
      {#if cltLoading}
        <div class="sec sec-blue">Simulating…</div>
      {:else if cltResult}
        {#each cltResult.figures as f (f.title)}
          <FigureBlock
            block={{ type: "figure", title: f.title, plotly: f.figure }}
            cacheKey={"clt-" + f.title + cltN + cltReps + cltBins + cltSource + JSON.stringify(cltParams)}
          />
        {/each}
        {#if cltResult.qq}
          <FigureBlock
            block={{ type: "figure", title: "Q-Q Plot", plotly: cltResult.qq }}
            cacheKey={"cltqq" + cltN + cltReps + cltSource}
          />
        {/if}

        <div class="metrics-row">
          {#each cltResult.metrics as m (m.label)}
            <div class="metric">
              <span class="metric-label">{m.label}</span>
              <span class="metric-value">{m.value}</span>
              {#if m.delta}
                <span class="metric-delta">{m.delta}</span>
              {/if}
            </div>
          {/each}
        </div>

        {#if cltResult.normality}
          <div class="sec sec-amber">
            <RichText text={cltResult.normality} />
          </div>
        {/if}

        <div class="sec sec-blue">
          <RichText text={cltResult.explanation} />
        </div>
      {/if}
    </div>
  </div>

{:else if section === "overlay"}
  <p class="hint">Compare two distributions side by side to understand how they differ.</p>
  <div class="tool-layout">
    <div class="col-controls">
      <div class="card">
        <h4 class="sec-title">Distribution 1</h4>
        <label for="ov-d1">Distribution</label>
        <select id="ov-d1" value={ovDist1} onchange={selectOv1}>
          {#each catalog.overlay.dists as d (d.name)}
            <option value={d.name}>{d.name}</option>
          {/each}
        </select>
        {#each ovMeta1?.params ?? [] as p (p.name)}
          <label for="ovp1-{p.name}">{p.label}</label>
          <div class="slider-row">
            <input
              id="ovp1-{p.name}"
              type="range"
              min={p.min}
              max={p.max}
              step={p.step}
              value={Number(ovParams1[p.name] ?? p.default ?? 0)}
              oninput={(e) => {
                ovParams1[p.name] = Number((e.currentTarget as HTMLInputElement).value);
                requestOverlay();
              }}
            />
            <span class="slider-val">{fmt(ovParams1[p.name] ?? p.default)}</span>
          </div>
        {/each}

        <h4 class="sec-title" style="margin-top: 16px">Distribution 2</h4>
        <label for="ov-d2">Distribution</label>
        <select id="ov-d2" value={ovDist2} onchange={selectOv2}>
          {#each catalog.overlay.dists as d (d.name)}
            <option value={d.name}>{d.name}</option>
          {/each}
        </select>
        {#each ovMeta2?.params ?? [] as p (p.name)}
          <label for="ovp2-{p.name}">{p.label}</label>
          <div class="slider-row">
            <input
              id="ovp2-{p.name}"
              type="range"
              min={p.min}
              max={p.max}
              step={p.step}
              value={Number(ovParams2[p.name] ?? p.default ?? 0)}
              oninput={(e) => {
                ovParams2[p.name] = Number((e.currentTarget as HTMLInputElement).value);
                requestOverlay();
              }}
            />
            <span class="slider-val">{fmt(ovParams2[p.name] ?? p.default)}</span>
          </div>
        {/each}
      </div>
    </div>

    <div class="col-plot">
      {#if ovError}
        <div class="sec sec-error">{ovError}</div>
      {/if}
      {#if ovLoading}
        <div class="sec sec-blue">Computing…</div>
      {:else if ovResult}
        <FigureBlock
          block={{ type: "figure", title: `${ovDist1} vs ${ovDist2}`, plotly: ovResult.figure }}
          cacheKey={"ov" + ovDist1 + ovDist2 + JSON.stringify(ovParams1) + JSON.stringify(ovParams2)}
        />
        <div class="sec sec-blue">
          <h4 class="sec-title">Interpretation</h4>
          <RichText text={ovResult.interpretation} />
        </div>
      {/if}
    </div>
  </div>

{:else}
  <p class="hint">
    Draw random samples from a distribution and observe how the empirical
    histogram approximates the theoretical PDF.
  </p>
  <div class="tool-layout">
    <div class="col-controls">
      <div class="card">
        <h4 class="sec-title">Controls</h4>
        <label for="ss-dist">Distribution</label>
        <select id="ss-dist" bind:value={ssDist} onchange={requestSampling}>
          {#each catalog.sampling.dists as d (d)}
            <option value={d}>{d}</option>
          {/each}
        </select>

        <label for="ss-n">Number of Samples</label>
        <div class="slider-row">
          <input id="ss-n" type="range" min="50" max="5000" step="50" bind:value={ssN} oninput={requestSampling} />
          <span class="slider-val">{ssN}</span>
        </div>

        <label for="ss-bins">Histogram Bins</label>
        <div class="slider-row">
          <input id="ss-bins" type="range" min="10" max="100" step="5" bind:value={ssBins} oninput={requestSampling} />
          <span class="slider-val">{ssBins}</span>
        </div>
      </div>
    </div>

    <div class="col-plot">
      {#if ssError}
        <div class="sec sec-error">{ssError}</div>
      {/if}
      {#if ssLoading}
        <div class="sec sec-blue">Sampling…</div>
      {:else if ssResult}
        <FigureBlock
          block={{ type: "figure", title: ssDist, plotly: ssResult.figure }}
          cacheKey={"ss" + ssDist + ssN + ssBins}
        />
        <div class="metrics-row">
          {#each ssResult.metrics as m (m.label)}
            <div class="metric">
              <span class="metric-label">{m.label}</span>
              <span class="metric-value">{m.value}</span>
            </div>
          {/each}
        </div>
        <div class="sec sec-blue">
          <h4 class="sec-title">Interpretation</h4>
          <RichText text={ssResult.interpretation} />
        </div>
      {/if}
    </div>
  </div>
{/if}

<style>
  .hint {
    color: var(--muted);
    font-size: 14px;
    margin-top: 4px;
  }

  .subnav {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin: 14px 0 18px;
  }

  .subnav button {
    padding: 7px 14px;
    border-radius: 999px;
    border: 1px solid var(--border-soft);
    background: transparent;
    color: var(--text);
    font-size: 13px;
    cursor: pointer;
  }

  .subnav button:hover {
    background: rgba(255, 255, 255, 0.05);
  }

  .subnav button.active {
    background: var(--accent);
    border-color: var(--accent);
    color: #fff;
  }

  .dist-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
    gap: 8px;
    margin-top: 12px;
  }

  .dist-btn {
    text-align: left;
    padding: 12px 14px;
    border: 1px solid var(--border-soft);
    border-radius: var(--radius);
    background: var(--card-bg);
    color: var(--text);
    font-size: 14px;
    font-weight: 500;
    cursor: pointer;
  }

  .dist-btn:hover {
    border-color: var(--accent);
    background: rgba(255, 255, 255, 0.04);
  }

  .dist-layout,
  .tool-layout {
    display: grid;
    grid-template-columns: minmax(280px, 0.9fr) minmax(0, 2fr);
    gap: 18px;
    align-items: start;
    margin-top: 12px;
  }

  .col-controls {
    min-width: 0;
  }

  .col-plot {
    min-width: 0;
  }

  .card {
    background: var(--card-bg);
    border: 1px solid var(--border-soft);
    border-radius: var(--radius);
    padding: 14px 16px;
  }

  label {
    display: block;
    font-size: 12px;
    color: var(--muted);
    margin: 10px 0 3px;
    text-transform: uppercase;
    letter-spacing: 0.03em;
  }

  select {
    width: 100%;
  }

  .slider-row {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-top: 4px;
  }

  .slider-row input[type="range"] {
    flex: 1;
    min-width: 0;
    height: 6px;
    -webkit-appearance: none;
    appearance: none;
    background: var(--border-soft);
    border-radius: 3px;
    outline: none;
  }

  .slider-row input[type="range"]::-webkit-slider-thumb {
    -webkit-appearance: none;
    appearance: none;
    width: 16px;
    height: 16px;
    border-radius: 50%;
    background: var(--accent);
    cursor: pointer;
  }

  .slider-val {
    min-width: 48px;
    text-align: right;
    font-size: 13px;
    font-weight: 600;
    color: var(--accent);
    font-variant-numeric: tabular-nums;
  }

  .check-row {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 10px 0 0;
    text-transform: none;
    letter-spacing: 0;
    color: var(--text);
    font-size: 13px;
    cursor: pointer;
  }

  .calc-btn {
    margin-top: 16px;
    width: 100%;
  }

  .metrics-row {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
    gap: 8px;
    margin: 12px 0;
  }

  .metric {
    display: flex;
    flex-direction: column;
    gap: 2px;
    padding: 10px 12px;
    border: 1px solid var(--border-soft);
    border-radius: var(--radius);
    background: var(--card-bg);
  }

  .metric-label {
    font-size: 11px;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }

  .metric-value {
    font-size: 16px;
    font-weight: 600;
    color: var(--text);
    font-variant-numeric: tabular-nums;
  }

  .metric-delta {
    font-size: 11px;
    color: var(--green);
  }

  .table-wrap {
    overflow-x: auto;
    margin: 12px 0;
    border: 1px solid var(--border-soft);
    border-radius: var(--radius);
  }

  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }

  th,
  td {
    padding: 6px 10px;
    text-align: right;
    border-bottom: 1px solid var(--border-soft);
    font-variant-numeric: tabular-nums;
  }

  th:first-child,
  td:first-child {
    text-align: left;
  }

  th {
    color: var(--muted);
    font-weight: 600;
  }

  tr:last-child td {
    border-bottom: none;
  }
</style>
