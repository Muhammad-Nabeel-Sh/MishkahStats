<script lang="ts">
  import { saveText } from "../download";
  import { onMount } from "svelte";
  import {
    getDistributionsCatalog,
    plotDistribution,
    distributionProbability,
    runClt,
    runOverlay,
    runSampling,
    generateData,
    generateCsv,
    generatePatterned,
    fitDistributions,
    importFile,
    getDatasets,
    getMeta,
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
    PatternedResult,
    FitResultEntry,
  } from "../api";
  import type { DatasetInfo, FigureBlock as FigureBlockType } from "../types";
  import { currentPage, catalogSearch, activeDatasetId } from "../stores";
  import { defaultDatasetId } from "../datasetSelect";
  import FigureBlock from "./FigureBlock.svelte";
  import RichText from "./RichText.svelte";
  import InlineText from "./InlineText.svelte";

  let catalog = $state<DistributionsCatalog | null>(null);
  let error = $state("");

  type Section =
    | "discrete"
    | "continuous"
    | "rdg"
    | "clt"
    | "overlay"
    | "sampling"
    | "patterned"
    | "fit";
  let section = $state<Section>("discrete");

  const SECTIONS: { id: Section; label: string }[] = [
    { id: "discrete", label: "Discrete Distributions" },
    { id: "continuous", label: "Continuous Distributions" },
    { id: "rdg", label: "Random Data Generator" },
    { id: "patterned", label: "Patterned Data" },
    { id: "clt", label: "CLT Simulator" },
    { id: "overlay", label: "Distribution Overlay" },
    { id: "sampling", label: "Sampling Simulator" },
    { id: "fit", label: "Distribution Fitting" },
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
  const discreteDists = $derived(dists.filter((d) => d.type === "Discrete"));
  const continuousDists = $derived(dists.filter((d) => d.type === "Continuous"));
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
    requestProb();
  }

  function fmt(v: unknown): string {
    if (typeof v === "number") return String(v);
    return String(v ?? "");
  }

  let plotMode = $state<"pdf" | "cdf">("pdf");
  const plotBlock = $derived<FigureBlockType | null>(
    plot
      ? {
          type: "figure",
          title: `${selectedMeta?.name ?? ""} ${plotMode === "cdf" ? "(CDF)" : ""}`,
          plotly: plotMode === "cdf" && plot.figure_cdf ? plot.figure_cdf : plot.figure,
        }
      : null,
  );
  const plotCacheKey = $derived(
    `${selectedId ?? ""}-${plotMode}-${JSON.stringify(params)}`,
  );

  // ── Probability calculator ───────────────────────────────────────────────
  let probMode = $state<"prob" | "quantile">("prob");
  let probValue = $state(0);
  let probResult = $state<{ value: number; text: string } | null>(null);
  let probError = $state("");

  let probTimer: ReturnType<typeof setTimeout> | undefined;
  function requestProb() {
    clearTimeout(probTimer);
    probTimer = setTimeout(async () => {
      if (!selectedId) return;
      probError = "";
      try {
        probResult = await distributionProbability(
          selectedId,
          params,
          probMode,
          probValue,
        );
      } catch (e) {
        probError = String(e);
      }
    }, 120);
  }

  function openCatalogTest(name: string) {
    catalogSearch.set(name);
    currentPage.set("test_catalog");
  }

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

  function rdgBody() {
    return {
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
    };
  }

  async function downloadCsv() {
    try {
      const { csv } = await generateCsv(rdgBody());
      await saveText(
        `random_data_${rdgDist.toLowerCase().replace(/[^a-z0-9]+/g, "_")}.csv`,
        csv,
        "text/csv",
      );
    } catch (e) {
      rdgError = String(e);
    }
  }

  let rdgSavedId = $state<string | null>(null);
  let rdgSaving = $state(false);

  async function saveAsDataset() {
    if (!rdgResult) return;
    rdgSaving = true;
    rdgError = "";
    try {
      const { csv } = await generateCsv(rdgBody());
      const file = new File(
        [csv],
        `random_data_${rdgDist.toLowerCase().replace(/[^a-z0-9]+/g, "_")}.csv`,
        { type: "text/csv" },
      );
      const meta = await importFile(file);
      rdgSavedId = meta.id ?? null;
    } catch (e) {
      rdgError = String(e);
    } finally {
      rdgSaving = false;
    }
  }

  // ── CLT Simulator ───────────────────────────────────────────────────────
  let cltSource = $state("Uniform");
  let cltParams = $state<Record<string, unknown>>({});
  let cltN = $state(5);
  let cltReps = $state(1000);
  let cltBins = $state(40);
  let cltNormal = $state(true);
  let cltQq = $state(true);
  let cltFixedSeed = $state(true);
  let cltSeed = $state(42);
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

  function resampleClt() {
    cltSeed = Math.floor(Math.random() * 1_000_000);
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
          seed: cltFixedSeed ? cltSeed : null,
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
  let ssParams = $state<Record<string, unknown>>({});
  let ssN = $state(500);
  let ssBins = $state(40);
  let ssFixedSeed = $state(true);
  let ssSeed = $state(42);
  let ssResult = $state<SamplingResult | null>(null);
  let ssLoading = $state(false);
  let ssError = $state("");

  const ssDistMeta = $derived(
    catalog?.sampling.dists.find((d) => d.name === ssDist) ?? null,
  );

  function selectSsDist(e: Event) {
    ssDist = (e.currentTarget as HTMLSelectElement).value;
    ssParams = defaultsFor(
      catalog?.sampling.dists.find((d) => d.name === ssDist)?.params,
    );
    requestSampling();
  }

  function resampleSs() {
    ssSeed = Math.floor(Math.random() * 1_000_000);
    requestSampling();
  }

  let ssTimer: ReturnType<typeof setTimeout> | undefined;
  function requestSampling() {
    clearTimeout(ssTimer);
    ssTimer = setTimeout(async () => {
      ssLoading = true;
      ssError = "";
      try {
        ssResult = await runSampling(
          ssDist,
          ssN,
          ssBins,
          ssParams,
          ssFixedSeed ? ssSeed : null,
        );
      } catch (e) {
        ssError = String(e);
      } finally {
        ssLoading = false;
      }
    }, 120);
  }

  // ── Patterned Data ──────────────────────────────────────────────────────
  let patKind = $state<"simple" | "arbitrary" | "text" | "random_text">("simple");
  let patValues = $state("1, 2, 3");
  let patStart = $state(1);
  let patEnd = $state(10);
  let patStep = $state(1);
  let patEach = $state(1);
  let patSeq = $state(1);
  let patGroups = $state(1);
  let patShuffle = $state(false);
  let patSeed = $state(42);
  let patAlphabet = $state("ATCG");
  let patProbs = $state("");
  let patLenMin = $state(10);
  let patLenMax = $state(10);
  let patCount = $state(20);
  let patCols = $state(1);
  let patGc = $state(false);
  let patGcVal = $state(0.5);
  let patNoRepeat = $state(false);
  let patUnique = $state(false);
  let patCase = $state<"as-is" | "upper" | "lower">("as-is");
  let patSeparator = $state(0);
  let patPrefix = $state("");
  let patSuffix = $state("");
  let patResult = $state<PatternedResult | null>(null);
  let patLoading = $state(false);
  let patError = $state("");

  async function doPatterned() {
    patLoading = true;
    patError = "";
    try {
      patResult = await generatePatterned({
        kind: patKind,
        values: patValues,
        start: patStart,
        end: patEnd,
        step: patStep,
        repeat_each: patEach,
        repeat_sequence: patSeq,
        groups: patGroups,
        shuffle: patShuffle,
        seed: patShuffle ? patSeed : patKind === "random_text" ? patSeed : null,
        alphabet: patAlphabet,
        length_min: patLenMin,
        length_max: patLenMax,
        count: patCount,
        cols: patCols,
        probs: patProbs,
        gc_target: patGc ? patGcVal : null,
        no_repeat: patNoRepeat,
        unique: patUnique,
        case: patCase,
        separator: patSeparator,
        prefix: patPrefix,
        suffix: patSuffix,
      });
    } catch (e) {
      patError = String(e);
    } finally {
      patLoading = false;
    }
  }

  async function downloadPatCsv() {
    if (!patResult) return;
    try {
      await saveText("patterned_data.csv", patResult.csv, "text/csv");
    } catch (e) {
      patError = String(e);
    }
  }

  let patSavedId = $state<string | null>(null);

  async function savePatAsDataset() {
    if (!patResult) return;
    patError = "";
    try {
      const file = new File([patResult.csv], "patterned_data.csv", {
        type: "text/csv",
      });
      const meta = await importFile(file);
      patSavedId = meta.id ?? null;
    } catch (e) {
      patError = String(e);
    }
  }

  // ── Distribution Fitting ────────────────────────────────────────────────
  let fitDatasets = $state<DatasetInfo[]>([]);
  let fitDataset = $state<string>("");
  let fitColumns = $state<{ name: string }[]>([]);
  let fitColumn = $state("");
  let fitCandidates = $state<Record<string, boolean>>({});
  let fitResult = $state<{ results: FitResultEntry[]; n: number } | null>(null);
  let fitLoading = $state(false);
  let fitError = $state("");

  async function loadFitDatasets() {
    try {
      fitDatasets = await getDatasets();
      if (fitDatasets.length > 0) {
        fitDataset = $activeDatasetId && fitDatasets.some((d) => d.id === $activeDatasetId)
          ? $activeDatasetId
          : (defaultDatasetId(fitDatasets) ?? fitDatasets[0].id);
        await loadFitColumns();
      }
    } catch (e) {
      fitError = String(e);
    }
  }

  async function loadFitColumns() {
    if (!fitDataset) return;
    fitError = "";
    try {
      const meta = await getMeta(fitDataset);
      const numericTypes = [
        "DOUBLE", "FLOAT", "REAL", "DECIMAL", "BIGINT", "INTEGER", "INT",
        "SMALLINT", "TINYINT", "HUGEINT", "UTINYINT", "UINTEGER", "UBIGINT",
        "USMALLINT",
      ];
      fitColumns = (meta.variables ?? [])
        .filter((v: { type?: string }) =>
          numericTypes.includes((v.type ?? "").toUpperCase()))
        .map((v: { name: string }) => ({ name: v.name }));
      fitColumn = fitColumns.length > 0 ? fitColumns[0].name : "";
    } catch (e) {
      fitError = String(e);
    }
  }

  function selectFitDataset(e: Event) {
    fitDataset = (e.currentTarget as HTMLSelectElement).value;
    loadFitColumns();
  }

  function toggleCandidate(id: string) {
    fitCandidates[id] = !fitCandidates[id];
  }

  const selectedCandidates = $derived(
    Object.keys(fitCandidates).filter((k) => fitCandidates[k]),
  );

  async function doFit() {
    if (!fitDataset || !fitColumn) {
      fitError = "Select a dataset and a numeric column first.";
      return;
    }
    fitLoading = true;
    fitError = "";
    try {
      fitResult = await fitDistributions({
        dataset_id: fitDataset,
        column: fitColumn,
        candidates: selectedCandidates,
      });
    } catch (e) {
      fitError = String(e);
    } finally {
      fitLoading = false;
    }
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
        ssParams = defaultsFor(
          catalog.sampling.dists.find((d) => d.name === ssDist)?.params,
        );
        const fitIds = catalog.fit.dists.map((d) => d.id);
        fitCandidates = {};
        for (const id of fitIds) fitCandidates[id] = false;
        requestClt();
        requestOverlay();
        requestSampling();
        loadFitDatasets();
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

<div class="dist-shell">
  <nav class="dist-nav" aria-label="Distribution sections">
    {#each SECTIONS as s (s.id)}
      <button
        class="nav-l1"
        class:active={section === s.id}
        aria-current={section === s.id ? "page" : undefined}
        onclick={() => goTo(s.id)}
      >
        {s.label}
      </button>
      {#if (s.id === "discrete" || s.id === "continuous") && section === s.id}
        <div class="nav-l2">
          {#each (s.id === "discrete" ? discreteDists : continuousDists) as d (d.id)}
            <button
              class="nav-l2-btn"
              class:active={selectedId === d.id}
              onclick={() => openDist(d.id)}
            >
              {d.name}
            </button>
          {/each}
        </div>
      {/if}
    {/each}
  </nav>

  <div class="dist-body">
{#if !catalog}
  <div class="sec sec-blue">Loading distribution catalog…</div>

{:else if section === "discrete" || section === "continuous"}
  {#if selectedId === null}
    <div class="sec sec-blue">
      Pick a distribution from the left to explore its shape, moments and
      probability calculator.
    </div>
  {:else if selectedMeta}
    <h3 class="dist-title">{selectedMeta.name}</h3>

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

          <h4 class="sec-title" style="margin-top: 16px">Probability Calculator</h4>
          <select
            id="prob-mode"
            value={probMode}
            onchange={(e) => {
              probMode = (e.currentTarget as HTMLSelectElement).value as
                | "prob"
                | "quantile";
              requestProb();
            }}
          >
            <option value="prob">P(X ≤ x)</option>
            <option value="quantile">Find x (quantile)</option>
          </select>
          <label for="prob-value">
            {probMode === "prob" ? "x value" : "Probability p (0–1)"}
          </label>
          <div class="slider-row">
            <input
              id="prob-value"
              type="number"
              step="any"
              bind:value={probValue}
              onchange={requestProb}
              oninput={requestProb}
            />
          </div>
          {#if probError}
            <div class="sec sec-error">{probError}</div>
          {:else if probResult}
            <div class="sec sec-blue" style="margin-top: 10px">
              <RichText text={`**${probResult.text}**`} />
            </div>
          {/if}
        </div>
      </div>

      <div class="col-plot">
        {#if plotError}
          <div class="sec sec-error">{plotError}</div>
        {/if}
        {#if plotLoading}
          <div class="sec sec-blue">Computing…</div>
        {:else if plot}
          {#if plot.figure_cdf}
            <div class="mode-toggle">
              <button
                class:active={plotMode === "pdf"}
                onclick={() => (plotMode = "pdf")}
              >
                {selectedMeta.type === "Discrete" ? "PMF" : "PDF"}
              </button>
              <button
                class:active={plotMode === "cdf"}
                onclick={() => (plotMode = "cdf")}
              >
                CDF
              </button>
            </div>
          {/if}
          {#if plotBlock}
            <FigureBlock block={plotBlock} cacheKey={plotCacheKey} />
          {/if}

          {#if plot.table}
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    {#each plot.table.columns as c (c)}
                      <th><InlineText text={String(c)} /></th>
                    {/each}
                  </tr>
                </thead>
                <tbody>
                  {#each plot.table.rows as row, i (i)}
                    <tr>
                      {#each row as cell, j (j)}
                        <td><InlineText text={String(cell ?? "")} /></td>
                      {/each}
                    </tr>
                  {/each}
                </tbody>
              </table>
            </div>
          {/if}

          {#if plot.metrics.length > 0}
            <div class="metrics-row">
              {#each plot.metrics as m (m.label)}
                <div class="metric">
                  <span class="metric-label"><InlineText text={m.label} /></span>
                  <span class="metric-value"><InlineText text={String(m.value)} /></span>
                </div>
              {/each}
            </div>
          {/if}
          {#if plot.moments_note}
            <div class="hint"><RichText text={plot.moments_note} /></div>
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
            <div class="test-chips">
              {#each plot.associated_tests as t (t)}
                <button class="chip" onclick={() => openCatalogTest(t)}>
                  {t}
                </button>
              {/each}
            </div>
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
            {#if p.kind === "text"}
              <input
                id="rdgp-{p.name}"
                type="text"
                value={String(rdgParams[p.name] ?? p.default ?? "")}
                oninput={(e) =>
                  (rdgParams[p.name] = (e.currentTarget as HTMLInputElement).value)}
              />
            {:else}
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
            {/if}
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
            text={`**Summary:** ${rdgResult.summary.shape[0]} rows × ${rdgResult.summary.shape[1]} columns\n\n**Distribution:** ${rdgResult.summary.distribution}\n\n**Parameters:** ${JSON.stringify(rdgResult.summary.parameters)}\n\n**Syntax:** \`${rdgResult.syntax}\``}
          />
        </div>

        <FigureBlock
          block={{ type: "figure", title: "Distribution of C1", plotly: rdgResult.figure }}
          cacheKey={"rdg-hist-" + rdgResult.summary.distribution + rdgRows + rdgSeed}
        />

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
                <th>25%</th>
                <th>50%</th>
                <th>75%</th>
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
                  <td>{d.p25.toFixed(4)}</td>
                  <td>{d.p50.toFixed(4)}</td>
                  <td>{d.p75.toFixed(4)}</td>
                  <td>{d.max.toFixed(4)}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>

        <div class="rdg-actions">
          <button onclick={downloadCsv}>Download as CSV</button>
          <button class="secondary" onclick={saveAsDataset} disabled={rdgSaving}>
            {rdgSaving ? "Saving…" : "Save as dataset"}
          </button>
        </div>
        {#if rdgSavedId}
          <div class="sec sec-teal" style="margin-top: 10px">
            Saved as dataset <b>{rdgSavedId}</b>.
            <button class="ghost small" onclick={() => currentPage.set("data")}>
              Open Data page
            </button>
          </div>
        {/if}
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

        <label class="check-row">
          <input type="checkbox" bind:checked={cltFixedSeed} onchange={requestClt} />
          <span>Fixed Seed</span>
        </label>
        {#if cltFixedSeed}
          <label for="clt-seed">Seed Value</label>
          <input
            id="clt-seed"
            type="number"
            min="0"
            max="999999"
            step="1"
            bind:value={cltSeed}
            onchange={requestClt}
          />
        {/if}
        <button class="secondary" style="margin-top: 12px" onclick={resampleClt}>
          Resample
        </button>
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
            cacheKey={"clt-" + f.title + cltN + cltReps + cltBins + cltSource + JSON.stringify(cltParams) + cltSeed + cltFixedSeed}
          />
        {/each}
        {#if cltResult.qq}
          <FigureBlock
            block={{ type: "figure", title: "Q-Q Plot", plotly: cltResult.qq }}
            cacheKey={"cltqq" + cltN + cltReps + cltSource + cltSeed}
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

{:else if section === "patterned"}
  <p class="hint">
    Build patterned data like <b>Minitab's Calc → Make Patterned Data</b>: a
    simple numeric sequence, an arbitrary list of numbers, text values, or
    random text sequences (e.g. DNA) — with per-value and whole-sequence
    repetition, optional shuffling, and a group column for repeated designs.
  </p>
  <div class="tool-layout">
    <div class="col-controls">
      <div class="card">
        <h4 class="sec-title">Controls</h4>
        <label for="pat-kind">Pattern type</label>
        <select id="pat-kind" bind:value={patKind}>
          <option value="simple">Simple set of numbers</option>
          <option value="arbitrary">Arbitrary set of numbers</option>
          <option value="text">Text values</option>
          <option value="random_text">Random text sequences (e.g. DNA)</option>
        </select>

        {#if patKind === "simple"}
          <label for="pat-start">From</label>
          <input id="pat-start" type="number" step="any" bind:value={patStart} />
          <label for="pat-end">To</label>
          <input id="pat-end" type="number" step="any" bind:value={patEnd} />
          <label for="pat-step">In steps of</label>
          <input id="pat-step" type="number" step="any" bind:value={patStep} />
        {:else if patKind === "random_text"}
          <label for="pat-alphabet">
            Alphabet (tokens separated by commas/spaces, or plain characters)
          </label>
          <input id="pat-alphabet" type="text" bind:value={patAlphabet} />
          <label for="pat-probs">
            Token probabilities (optional, comma-separated — must match tokens)
          </label>
          <input id="pat-probs" type="text" bind:value={patProbs} />

          <h4 class="sec-title" style="margin-top: 14px">Sequences</h4>
          <label for="pat-lenmin">Minimum characters per sequence</label>
          <input id="pat-lenmin" type="number" min="1" max="1000" step="1" bind:value={patLenMin} />
          <label for="pat-lenmax">Maximum characters per sequence</label>
          <input id="pat-lenmax" type="number" min="1" max="1000" step="1" bind:value={patLenMax} />
          <label for="pat-count">Number of sequences</label>
          <input id="pat-count" type="number" min="1" max="100000" step="1" bind:value={patCount} />
          <label for="pat-cols">Number of columns</label>
          <input id="pat-cols" type="number" min="1" max="10" step="1" bind:value={patCols} />

          <h4 class="sec-title" style="margin-top: 14px">Constraints</h4>
          <label class="check-row">
            <input type="checkbox" bind:checked={patGc} />
            <span>Target GC content</span>
          </label>
          {#if patGc}
            <label for="pat-gc">GC proportion (0–1)</label>
            <div class="slider-row">
              <input id="pat-gc" type="range" min="0" max="1" step="0.01" bind:value={patGcVal} />
              <span class="slider-val">{patGcVal}</span>
            </div>
          {/if}
          <label class="check-row">
            <input type="checkbox" bind:checked={patNoRepeat} />
            <span>No consecutive repeats</span>
          </label>
          <label class="check-row">
            <input type="checkbox" bind:checked={patUnique} />
            <span>Unique sequences only</span>
          </label>

          <h4 class="sec-title" style="margin-top: 14px">Formatting</h4>
          <label for="pat-case">Case</label>
          <select id="pat-case" bind:value={patCase}>
            <option value="as-is">As typed</option>
            <option value="upper">UPPERCASE</option>
            <option value="lower">lowercase</option>
          </select>
          <label for="pat-sep">Separator every N characters (0 = none)</label>
          <input id="pat-sep" type="number" min="0" max="10" step="1" bind:value={patSeparator} />
          <label for="pat-prefix">Prefix</label>
          <input id="pat-prefix" type="text" bind:value={patPrefix} />
          <label for="pat-suffix">Suffix</label>
          <input id="pat-suffix" type="text" bind:value={patSuffix} />
          <label for="pat-seed">Seed Value</label>
          <input id="pat-seed" type="number" min="0" max="999999" step="1" bind:value={patSeed} />
        {:else}
          <label for="pat-values">
            {patKind === "arbitrary" ? "Values (comma-separated)" : "Text values (comma-separated)"}
          </label>
          <input id="pat-values" type="text" bind:value={patValues} />
        {/if}

        <label for="pat-each">Repeat each value</label>
        <input
          id="pat-each"
          type="number"
          min="1"
          max="10000"
          step="1"
          bind:value={patEach}
        />

        <label for="pat-seq">Repeat whole sequence</label>
        <input
          id="pat-seq"
          type="number"
          min="1"
          max="10000"
          step="1"
          bind:value={patSeq}
        />

        <label for="pat-groups">Number of groups</label>
        <input
          id="pat-groups"
          type="number"
          min="1"
          max="100"
          step="1"
          bind:value={patGroups}
        />

        <label class="check-row">
          <input type="checkbox" bind:checked={patShuffle} />
          <span>Shuffle values randomly</span>
        </label>
        {#if patShuffle && patKind !== "random_text"}
          <label for="pat-shuffle-seed">Seed Value</label>
          <input id="pat-shuffle-seed" type="number" min="0" max="999999" step="1" bind:value={patSeed} />
        {/if}

        <button class="calc-btn" onclick={doPatterned} disabled={patLoading}>
          {patLoading ? "Generating…" : "Generate Pattern"}
        </button>
        {#if patError}
          <div class="sec sec-error">{patError}</div>
        {/if}
      </div>
    </div>

    <div class="col-plot">
      {#if patResult}
        <div class="sec sec-blue">
          <h4 class="sec-title">Summary</h4>
          <RichText
            text={`**Length:** ${patResult.summary.length} values · **Type:** ${patResult.summary.kind}${patResult.summary.groups > 1 ? ` · **Groups:** ${patResult.summary.groups}` : ""}${patResult.summary.shuffled ? " · **Shuffled**" : ""}\n\n**Syntax:** \`${patResult.syntax}\``}
          />
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                {#each patResult.preview.columns as c (c)}
                  <th>{c}</th>
                {/each}
              </tr>
            </thead>
            <tbody>
              {#each patResult.preview.rows as row, i (i)}
                <tr>
                  {#each row as cell, j (j)}
                    <td>{cell}</td>
                  {/each}
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
        {#if patResult.composition}
          <h4 class="sec-title" style="margin-top: 14px">Composition summary</h4>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Token</th>
                  <th>Observed</th>
                  <th>Expected</th>
                </tr>
              </thead>
              <tbody>
                {#each patResult.composition.tokens as t, i (t)}
                  <tr>
                    <td><b>{t}</b></td>
                    <td>{patResult.composition.observed[i]}</td>
                    <td>{patResult.composition.expected[i]}</td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
          {#if patResult.composition_figure}
            <FigureBlock
              block={{
                type: "figure",
                title: `Observed vs Expected (${patResult.composition.draws} draws)`,
                plotly: patResult.composition_figure,
              }}
              cacheKey={"pat-comp-" + patResult.summary.length + patSeed}
            />
          {/if}
        {/if}
        <div class="rdg-actions">
          <button onclick={downloadPatCsv}>Download as CSV</button>
          <button class="secondary" onclick={savePatAsDataset}>
            Save as dataset
          </button>
        </div>
        {#if patSavedId}
          <div class="sec sec-teal" style="margin-top: 10px">
            Saved as dataset <b>{patSavedId}</b>.
            <button class="ghost small" onclick={() => currentPage.set("data")}>
              Open Data page
            </button>
          </div>
        {/if}
      {:else}
        <div class="sec sec-blue">
          Configure the pattern and click "Generate Pattern".
        </div>
      {/if}
    </div>
  </div>

{:else if section === "fit"}
  <p class="hint">
    <b>Distribution fitting</b> (like Minitab's Individual Distribution
    Identification): fit candidate distributions to a dataset column, rank
    them by the Anderson-Darling statistic, and inspect probability plots.
    KS p-values are also reported.
  </p>
  <div class="tool-layout">
    <div class="col-controls">
      <div class="card">
        <h4 class="sec-title">Data</h4>
        <label for="fit-ds">Dataset</label>
        <select id="fit-ds" value={fitDataset} onchange={selectFitDataset}>
          {#each fitDatasets as d (d.id)}
            <option value={d.id}>{d.label ?? d.id}</option>
          {/each}
        </select>
        <label for="fit-col">Numeric column</label>
        <select id="fit-col" bind:value={fitColumn}>
          {#each fitColumns as c (c.name)}
            <option value={c.name}>{c.name}</option>
          {/each}
        </select>

        <h4 class="sec-title" style="margin-top: 16px">Candidate distributions</h4>
        {#each catalog.fit.dists as d (d.id)}
          <label class="check-row">
            <input
              type="checkbox"
              checked={fitCandidates[d.id] ?? false}
              onchange={() => toggleCandidate(d.id)}
            />
            <span>{d.name}</span>
          </label>
        {/each}

        <button class="calc-btn" onclick={doFit} disabled={fitLoading}>
          {fitLoading ? "Fitting…" : "Fit Distributions"}
        </button>
        {#if fitError}
          <div class="sec sec-error">{fitError}</div>
        {/if}
      </div>
    </div>

    <div class="col-plot">
      {#if fitResult}
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Rank</th>
                <th>Distribution</th>
                <th>Anderson-Darling</th>
                <th>KS statistic</th>
                <th>KS p-value</th>
                <th>Fitted parameters</th>
              </tr>
            </thead>
            <tbody>
              {#each fitResult.results as r, i (r.id)}
                <tr>
                  <td>{i + 1}</td>
                  <td><b>{r.name}</b></td>
                  <td>{r.ad}</td>
                  <td>{r.ks}</td>
                  <td>{r.ks_p}</td>
                  <td class="fit-params">
                    {Object.entries(r.params).map(([k, v]) => `${k}=${v}`).join(", ")}
                  </td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
        <p class="hint">
          Ranked by the Anderson-Darling statistic (smaller = better fit);
          n = {fitResult.n}.
        </p>
        {#each fitResult.results.filter((r) => r.figure) as r (r.id)}
          <FigureBlock
            block={{ type: "figure", title: `${r.name} — Probability Plot`, plotly: r.figure! }}
            cacheKey={"fit-" + r.id + fitDataset + fitColumn}
          />
        {/each}
      {:else}
        <div class="sec sec-blue">
          Pick a dataset, a numeric column and at least one candidate, then
          click "Fit Distributions".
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
        <select id="ss-dist" value={ssDist} onchange={selectSsDist}>
          {#each catalog.sampling.dists as d (d.name)}
            <option value={d.name}>{d.name}</option>
          {/each}
        </select>

        {#each ssDistMeta?.params ?? [] as p (p.name)}
          <label for="ssp-{p.name}">{p.label}</label>
          <div class="slider-row">
            <input
              id="ssp-{p.name}"
              type="range"
              min={p.min}
              max={p.max}
              step={p.step}
              value={Number(ssParams[p.name] ?? p.default ?? 0)}
              oninput={(e) => {
                ssParams[p.name] = Number((e.currentTarget as HTMLInputElement).value);
                requestSampling();
              }}
            />
            <span class="slider-val">{fmt(ssParams[p.name] ?? p.default)}</span>
          </div>
        {/each}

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

        <label class="check-row">
          <input type="checkbox" bind:checked={ssFixedSeed} onchange={requestSampling} />
          <span>Fixed Seed</span>
        </label>
        {#if ssFixedSeed}
          <label for="ss-seed">Seed Value</label>
          <input
            id="ss-seed"
            type="number"
            min="0"
            max="999999"
            step="1"
            bind:value={ssSeed}
            onchange={requestSampling}
          />
        {/if}
        <button class="secondary" style="margin-top: 12px" onclick={resampleSs}>
          Resample
        </button>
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
          cacheKey={"ss" + ssDist + ssN + ssBins + JSON.stringify(ssParams) + ssSeed + ssFixedSeed}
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
  </div>
</div>

<style>
  .hint {
    color: var(--muted);
    font-size: 14px;
    margin-top: 4px;
  }

  .dist-shell {
    display: grid;
    grid-template-columns: 232px minmax(0, 1fr);
    gap: 22px;
    align-items: start;
    margin-top: 16px;
  }

  .dist-nav {
    position: sticky;
    top: 0;
    display: flex;
    flex-direction: column;
    gap: 3px;
    padding: 12px;
    border: 1px solid var(--border-soft);
    border-radius: var(--radius);
    background: var(--card-bg);
    max-height: calc(100vh - 90px);
    overflow-y: auto;
  }

  .nav-l1 {
    text-align: left;
    padding: 9px 12px;
    border: 1px solid transparent;
    border-radius: 8px;
    background: transparent;
    color: var(--text);
    font-size: 13.5px;
    font-weight: 600;
    cursor: pointer;
  }

  .nav-l1:hover {
    background: rgba(255, 255, 255, 0.05);
  }

  .nav-l1.active {
    background: var(--accent-strong);
    border-color: var(--accent);
    color: #fff;
    box-shadow: 0 4px 14px rgba(77, 163, 255, 0.25);
  }

  .nav-l2 {
    display: flex;
    flex-direction: column;
    gap: 2px;
    margin: 2px 6px 6px 14px;
    padding-left: 8px;
    border-left: 2px solid var(--border-soft);
  }

  .nav-l2-btn {
    text-align: left;
    padding: 6px 10px;
    border: 1px solid transparent;
    border-radius: 7px;
    background: transparent;
    color: var(--muted);
    font-size: 12.5px;
    cursor: pointer;
    transition:
      background 0.14s ease,
      color 0.14s ease;
  }

  .nav-l2-btn:hover {
    background: rgba(255, 255, 255, 0.05);
    color: var(--text);
  }

  .nav-l2-btn.active {
    background: rgba(77, 163, 255, 0.16);
    color: var(--text);
    font-weight: 600;
  }

  .dist-body {
    min-width: 0;
    container: distbody / inline-size;
  }

  .dist-title {
    margin: 0 0 4px;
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

  /* Controls beside the chart need room; when the body is narrow the chart
     goes under the controls at full width instead of shrinking to a strip. */
  @container distbody (max-width: 780px) {
    .dist-layout,
    .tool-layout {
      grid-template-columns: minmax(0, 1fr);
    }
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
    background: var(--accent-strong);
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

  .mode-toggle {
    display: inline-flex;
    gap: 4px;
    margin-bottom: 8px;
    border: 1px solid var(--border-soft);
    border-radius: 999px;
    padding: 3px;
  }

  .mode-toggle button {
    padding: 4px 14px;
    border: none;
    border-radius: 999px;
    background: transparent;
    color: var(--muted);
    font-size: 12px;
    cursor: pointer;
  }

  .mode-toggle button.active {
    background: var(--accent-strong);
    color: #fff;
  }

  .test-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .chip {
    padding: 5px 12px;
    border: 1px solid var(--border-soft);
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.04);
    color: var(--text);
    font-size: 12px;
    cursor: pointer;
  }

  .chip:hover {
    border-color: var(--accent);
  }

  .rdg-actions {
    display: flex;
    gap: 10px;
    margin-top: 12px;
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
