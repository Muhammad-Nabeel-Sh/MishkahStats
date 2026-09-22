<script lang="ts">
  import { onMount } from "svelte";
  import { activeDatasetId, currentPage, runs, addReportSection } from "../stores";
  import { analyze, getDatasets, getVariables, runExplorer } from "../api";
  import { tableToSection } from "../tableUtils";
  import type {
    Block,
    Column,
    DatasetInfo,
    Result,
    VariableInfo,
  } from "../types";
  import FigureBlock from "./FigureBlock.svelte";
  import InlineText from "./InlineText.svelte";
  import RichText from "./RichText.svelte";

  const EXAMPLE_DATASET_ID = "clinical_example";

  let datasets = $state<DatasetInfo[]>([]);
  let variables = $state<VariableInfo[]>([]);
  let loading = $state(false);
  let error = $state<string | null>(null);
  let resultBlocks = $state<Result | null>(null);

  // Data source: preset illustrative example (default, like the original
  // webapp) or the currently selected dataset.
  let dataMode = $state<"example" | "dataset">("example");
  let activeDs = $derived(
    dataMode === "example" ? EXAMPLE_DATASET_ID : ($activeDatasetId ?? ""),
  );

  let activeSection = $state("oneTwo");
  let activeSubtab = $state("oneway");

  // Variable selections (engine tabs)
  let selectedVars = $state<string[]>([]);
  let rowVar = $state("");
  let colVar = $state("");
  let valueVar = $state("");
  let groupVar = $state("");
  let factorVar = $state("");
  let dependentVar = $state("");
  let predictorVars = $state<string[]>([]);
  let rater1Var = $state("");
  let rater2Var = $state("");
  let exposureVar = $state("");
  let outcomeVar = $state("");
  let testVar = $state("");
  let referenceVar = $state("");

  // Engine options
  let nbins = $state(10);
  let showCumulative = $state(true);
  let showExpected = $state(true);
  let showHeatmap = $state(true);
  let showDeviations = $state(true);
  let aggfunc = $state("mean");
  let method = $state("iqr");
  let threshold = $state(1.5);
  let posthocMethod = $state("tukey");
  let includeIntercept = $state(true);
  let cutoff = $state("");

  // Explorer controls (one object per explorer subtab)
  let expCfg = $state<Record<string, Record<string, any>>>({
    oneway: { n: 100, cats: 3, probs_opt: "Equal", transpose: false },
    twoway: {
      n: 200,
      rows: 2,
      cols: 2,
      assoc: 0.3,
      show: "Counts",
      transpose: false,
    },
    healthcare: {
      n: 500,
      base_rate: 0.4,
      treat_effect: 0.2,
      show_pct: false,
      transpose: false,
    },
    epidemiology: {
      n: 1000,
      exposure_rate: 0.4,
      risk_e: 0.15,
      risk_u: 0.05,
      show_pct: false,
      transpose: false,
    },
    crossEx: { rows: 2, cols: 2, show_expected: true, show_conditional: true },
    expectedEx: { rows: 2, cols: 2, a: 40, b: 20, c: 10, d: 30 },
    oddsRisk: { a: 40, b: 20, c: 10, d: 30 },
    condProb: { a: 30, b: 10, c: 20, d: 40, direction: "P(A | B)" },
    bayes: {
      prevalence: 0.1,
      sensitivity: 0.85,
      specificity: 0.9,
      n_pop: 1000,
    },
    freqEx: {
      n: 100,
      bins: 6,
      dist: "Normal",
      show_abs: true,
      show_rel: true,
      show_cum: true,
    },
    wideLong: { topic: "Tidy Data Principles" },
    survival: { n: 100, event_rate: 0.1, censoring: 0.15, n_intervals: 10 },
    power: {
      test_type: "Two-sample t-test",
      effect_sizes: [0.2, 0.5, 0.8],
      alpha: 0.05,
      max_n: 200,
    },
    apa: {
      table_type: "Descriptive Statistics",
      decimal_places: 3,
      include_stars: true,
      include_ci: true,
    },
  });

  const SECTIONS = [
    { id: "desc", label: "Descriptive Tabulation" },
    { id: "oneTwo", label: "One-way & Two-way Tables" },
    { id: "cross", label: "Cross-Tabulation" },
    { id: "diag", label: "Diagnostic Accuracy" },
    { id: "agree", label: "Agreement Tables" },
    { id: "reg", label: "Regression Summary" },
    { id: "effects", label: "Effect Sizes" },
    { id: "survival", label: "Survival / Life Tables" },
    { id: "multi", label: "Multiple Testing" },
    { id: "power", label: "Power Curve Summary" },
    { id: "posthoc", label: "Post-Hoc Tables" },
    { id: "edu", label: "Educational Modules" },
    { id: "apa", label: "APA / Journal Export" },
  ];

  interface Subtab {
    id: string;
    label: string;
    kind: "engine" | "explorer";
    testId?: string;
    explorer?: string;
  }

  const SUBTABS: Record<string, Subtab[]> = {
    desc: [
      {
        id: "freq",
        label: "Frequency Tables",
        kind: "engine",
        testId: "tab_frequency",
      },
      {
        id: "relfreq",
        label: "Relative Frequency",
        kind: "engine",
        testId: "tab_relative_frequency",
      },
      {
        id: "cumfreq",
        label: "Cumulative Frequency",
        kind: "engine",
        testId: "tab_cumulative_frequency",
      },
      {
        id: "dist",
        label: "Distribution Summary",
        kind: "engine",
        testId: "tab_distribution_summary",
      },
      {
        id: "pivot",
        label: "Pivot Tables",
        kind: "engine",
        testId: "tab_pivot",
      },
      {
        id: "outliers",
        label: "Outlier Detection",
        kind: "engine",
        testId: "tab_outliers",
      },
    ],
    oneTwo: [
      {
        id: "oneway",
        label: "One-way Frequency",
        kind: "explorer",
        explorer: "oneway",
      },
      {
        id: "twoway",
        label: "Two-way Contingency",
        kind: "explorer",
        explorer: "twoway",
      },
      {
        id: "healthcare",
        label: "Healthcare Example",
        kind: "explorer",
        explorer: "healthcare",
      },
      {
        id: "epidemiology",
        label: "Epidemiology Example",
        kind: "explorer",
        explorer: "epidemiology",
      },
    ],
    cross: [
      {
        id: "crosstab2",
        label: "2×2 Table",
        kind: "engine",
        testId: "tab_crosstab_2x2",
      },
      {
        id: "crosstabRxC",
        label: "RxC Table",
        kind: "engine",
        testId: "tab_crosstab_rxc",
      },
      {
        id: "proportion",
        label: "Proportion",
        kind: "engine",
        testId: "tab_proportion",
      },
      {
        id: "crossEx",
        label: "Cross-Tab Explorer",
        kind: "explorer",
        explorer: "crosstab",
      },
      {
        id: "expectedEx",
        label: "Expected Frequency",
        kind: "explorer",
        explorer: "expected_freq",
      },
    ],
    diag: [
      {
        id: "accuracy",
        label: "Diagnostic Accuracy",
        kind: "engine",
        testId: "tab_diagnostic_accuracy",
      },
      {
        id: "bayes",
        label: "Bayesian Updater",
        kind: "explorer",
        explorer: "bayes",
      },
    ],
    agree: [
      {
        id: "agreement",
        label: "Cohen's Kappa",
        kind: "engine",
        testId: "tab_agreement",
      },
    ],
    reg: [
      {
        id: "coef",
        label: "Regression Coefficients",
        kind: "engine",
        testId: "tab_regression_coefficients",
      },
      {
        id: "anova",
        label: "ANOVA Summary",
        kind: "engine",
        testId: "tab_anova",
      },
      {
        id: "odds",
        label: "Odds Ratio",
        kind: "engine",
        testId: "tab_odds_ratio",
      },
    ],
    effects: [
      {
        id: "effect",
        label: "Effect Sizes",
        kind: "engine",
        testId: "tab_effect_sizes",
      },
      {
        id: "oddsRisk",
        label: "Odds/Risk Explorer",
        kind: "explorer",
        explorer: "odds_risk",
      },
    ],
    survival: [
      {
        id: "survival",
        label: "Life Table & K-M Curve",
        kind: "explorer",
        explorer: "survival",
      },
    ],
    multi: [
      {
        id: "multiTest",
        label: "Multiple Testing Corr.",
        kind: "engine",
        testId: "tab_multiple_testing",
      },
    ],
    power: [
      {
        id: "power",
        label: "Power Curves",
        kind: "explorer",
        explorer: "power",
      },
    ],
    posthoc: [
      {
        id: "posthoc",
        label: "Post-Hoc Tables",
        kind: "engine",
        testId: "tab_posthoc",
      },
    ],
    edu: [
      {
        id: "freqEx",
        label: "Frequency Table Explorer",
        kind: "explorer",
        explorer: "frequency",
      },
      {
        id: "crossExEdu",
        label: "Cross-Tabulation Explorer",
        kind: "explorer",
        explorer: "crosstab",
      },
      {
        id: "expectedExEdu",
        label: "Expected Frequency Explorer",
        kind: "explorer",
        explorer: "expected_freq",
      },
      {
        id: "oddsRiskEdu",
        label: "Odds / Risk Ratio Explorer",
        kind: "explorer",
        explorer: "odds_risk",
      },
      {
        id: "condProb",
        label: "Conditional Probability",
        kind: "explorer",
        explorer: "cond_prob",
      },
      {
        id: "bayesEdu",
        label: "Bayesian Updating Table",
        kind: "explorer",
        explorer: "bayes",
      },
      {
        id: "wideLong",
        label: "Wide vs Long / Tidy Data",
        kind: "explorer",
        explorer: "wide_long",
      },
    ],
    apa: [
      {
        id: "apa",
        label: "APA Table Generator",
        kind: "explorer",
        explorer: "apa",
      },
    ],
  };

  let subtabs = $derived(SUBTABS[activeSection] ?? []);
  let currentSub = $derived(
    subtabs.find((s) => s.id === activeSubtab) ?? subtabs[0],
  );

  function isNumericType(type: string): boolean {
    return [
      "DOUBLE",
      "FLOAT",
      "REAL",
      "DECIMAL",
      "BIGINT",
      "INTEGER",
      "INT",
      "SMALLINT",
      "TINYINT",
      "HUGEINT",
      "UTINYINT",
      "UINTEGER",
      "UBIGINT",
      "USMALLINT",
    ].includes(type.toUpperCase());
  }

  let numericVars = $derived(
    variables.filter((v) => isNumericType(v.type)).map((v) => v.name),
  );
  let categoricalVars = $derived(
    variables.filter((v) => !isNumericType(v.type)).map((v) => v.name),
  );
  let allVars = $derived([...categoricalVars, ...numericVars]);

  onMount(async () => {
    try {
      datasets = await getDatasets();
      if ($activeDatasetId == null && datasets.length > 0) {
        $activeDatasetId = datasets[0].id;
      }
    } catch (e) {
      error = String(e);
    }
  });

  $effect(() => {
    if (activeDs) {
      getVariables(activeDs)
        .then((v) => {
          variables = v;
        })
        .catch((e) => {
          error = String(e);
        });
    }
  });

  // Preset example-mode variable selections per engine subtab, mirroring the
  // meaningful column pairs of the built-in clinical_example dataset.
  const EXAMPLE_DEFAULTS: Record<string, () => void> = {
    freq: () => {
      selectedVars = ["score"];
      nbins = 10;
      showCumulative = true;
    },
    relfreq: () => {
      selectedVars = ["score"];
      nbins = 10;
    },
    cumfreq: () => {
      selectedVars = ["score"];
      nbins = 10;
    },
    dist: () => {
      selectedVars = ["score", "age"];
      nbins = 10;
    },
    pivot: () => {
      rowVar = "group";
      colVar = "sex";
      valueVar = "score";
      aggfunc = "mean";
    },
    outliers: () => {
      selectedVars = ["score", "bp"];
      method = "iqr";
      threshold = 1.5;
    },
    proportion: () => {
      selectedVars = ["response", "exposure"];
    },
    crosstab2: () => {
      rowVar = "sex";
      colVar = "response";
      showExpected = true;
      showHeatmap = true;
      showDeviations = true;
    },
    crosstabRxC: () => {
      rowVar = "group";
      colVar = "site";
      showExpected = true;
      showHeatmap = true;
    },
    accuracy: () => {
      testVar = "test_marker";
      referenceVar = "reference";
      cutoff = "";
    },
    agreement: () => {
      rater1Var = "rater1";
      rater2Var = "rater2";
    },
    coef: () => {
      dependentVar = "dv";
      predictorVars = ["pred1", "pred2", "pred3"];
      includeIntercept = true;
    },
    anova: () => {
      dependentVar = "score";
      factorVar = "group";
    },
    effect: () => {
      groupVar = "group";
      selectedVars = ["score", "age", "bp"];
    },
    odds: () => {
      exposureVar = "exposure";
      outcomeVar = "outcome";
    },
    multiTest: () => {
      selectedVars = [
        "age",
        "score",
        "bp",
        "cholesterol",
        "test_marker",
        "dv",
        "pred1",
        "pred2",
      ];
      groupVar = "group";
    },
    posthoc: () => {
      dependentVar = "score";
      factorVar = "group";
      posthocMethod = "tukey";
    },
  };

  function applyExampleDefaults(subtab: string) {
    EXAMPLE_DEFAULTS[subtab]?.();
  }

  function setMode(mode: "example" | "dataset") {
    dataMode = mode;
    resultBlocks = null;
    error = null;
    if (mode === "example" && currentSub.kind === "engine")
      applyExampleDefaults(currentSub.id);
  }

  function selectSubtab(s: Subtab) {
    activeSubtab = s.id;
    resultBlocks = null;
    error = null;
    if (dataMode === "example" && s.kind === "engine")
      applyExampleDefaults(s.id);
  }

  function selectSection(id: string) {
    activeSection = id;
    const first = SUBTABS[id]?.[0];
    if (first) selectSubtab(first);
  }

  function toggleVar<T extends string | number>(
    v: T,
    list: T[],
    setter: (val: T[]) => void,
  ) {
    if (list.includes(v)) setter(list.filter((x) => x !== v));
    else setter([...list, v]);
  }

  // ── engine analysis ────────────────────────────────────────────────

  function engineParams(subtab: string): {
    testId: string;
    params: Record<string, any>;
  } {
    switch (subtab) {
      case "freq":
        return {
          testId: "tab_frequency",
          params: {
            variables: selectedVars,
            nbins,
            show_cumulative: showCumulative,
          },
        };
      case "relfreq":
        return {
          testId: "tab_relative_frequency",
          params: { variables: selectedVars, nbins },
        };
      case "cumfreq":
        return {
          testId: "tab_cumulative_frequency",
          params: { variables: selectedVars, nbins },
        };
      case "dist":
        return {
          testId: "tab_distribution_summary",
          params: { variables: selectedVars, nbins },
        };
      case "pivot":
        return {
          testId: "tab_pivot",
          params: { row: rowVar, column: colVar, values: valueVar, aggfunc },
        };
      case "outliers":
        return {
          testId: "tab_outliers",
          params: { variables: selectedVars, method, threshold },
        };
      case "proportion":
        return {
          testId: "tab_proportion",
          params: { variables: selectedVars },
        };
      case "crosstab2":
        return {
          testId: "tab_crosstab_2x2",
          params: {
            row: rowVar,
            column: colVar,
            show_expected: showExpected,
            show_heatmap: showHeatmap,
            show_deviations: showDeviations,
          },
        };
      case "crosstabRxC":
        return {
          testId: "tab_crosstab_rxc",
          params: {
            row: rowVar,
            column: colVar,
            show_expected: showExpected,
            show_heatmap: showHeatmap,
          },
        };
      case "accuracy": {
        const p: Record<string, any> = {
          test: testVar,
          reference: referenceVar,
        };
        if (cutoff !== "") p.cutoff = Number(cutoff);
        return { testId: "tab_diagnostic_accuracy", params: p };
      }
      case "agreement":
        return {
          testId: "tab_agreement",
          params: { rater1: rater1Var, rater2: rater2Var },
        };
      case "coef":
        return {
          testId: "tab_regression_coefficients",
          params: {
            dependent: dependentVar,
            predictors: predictorVars,
            include_intercept: includeIntercept,
          },
        };
      case "anova":
        return {
          testId: "tab_anova",
          params: { dependent: dependentVar, factor: factorVar },
        };
      case "odds":
        return {
          testId: "tab_odds_ratio",
          params: { exposure: exposureVar, outcome: outcomeVar },
        };
      case "effect":
        return {
          testId: "tab_effect_sizes",
          params: { group: groupVar, variables: selectedVars },
        };
      case "multiTest":
        return {
          testId: "tab_multiple_testing",
          params: { variables: selectedVars, group: groupVar },
        };
      case "posthoc":
        return {
          testId: "tab_posthoc",
          params: {
            dependent: dependentVar,
            factor: factorVar,
            method: posthocMethod,
          },
        };
    }
    return { testId: subtab, params: {} };
  }

  async function runEngine(subtab: string) {
    if (!activeDs) {
      error =
        "No dataset selected. Switch to Preset Example mode or pick one from the toolbar.";
      return;
    }
    loading = true;
    error = null;
    resultBlocks = null;
    try {
      if (dataMode === "example") applyExampleDefaults(subtab);
      const { testId, params } = engineParams(subtab);
      const clean: Record<string, unknown> = {};
      for (const [k, v] of Object.entries(params)) {
        if (v !== "" && v !== null && v !== undefined) clean[k] = v;
      }
      const result = await analyze({
        test_id: testId,
        dataset_id: activeDs,
        params: clean,
      });
      resultBlocks = result;
      pushRun(result, testId, clean);
    } catch (e) {
      error = String(e);
    } finally {
      loading = false;
    }
  }

  // ── explorer ───────────────────────────────────────────────────────

  async function runExplorerNow(name: string, cfg: Record<string, any>) {
    loading = true;
    error = null;
    try {
      const result = await runExplorer(name, cfg);
      resultBlocks = result;
      pushRun(result, `explorer:${name}`, cfg);
    } catch (e) {
      error = String(e);
    } finally {
      loading = false;
    }
  }

  // Auto-run explorers on control change (debounced) and on subtab switch.
  let lastExplorerSig = "";
  $effect(() => {
    const s = currentSub;
    if (!s || s.kind !== "explorer" || !s.explorer) return;
    const sig = JSON.stringify({ sub: s.id, cfg: expCfg[s.id] ?? {} });
    if (sig === lastExplorerSig) return;
    lastExplorerSig = sig;
    const t = setTimeout(() => {
      runExplorerNow(s.explorer!, expCfg[s.id] ?? {});
    }, 350);
    return () => clearTimeout(t);
  });

  function runActive() {
    if (!currentSub) return;
    if (currentSub.kind === "engine") {
      runEngine(currentSub.id);
    } else if (currentSub.explorer) {
      runExplorerNow(currentSub.explorer, expCfg[currentSub.id] ?? {});
    }
  }

  function pushRun(
    result: Result,
    testId: string,
    params: Record<string, unknown>,
  ) {
    runs.update((r) => [
      ...r,
      {
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        ts: Date.now(),
        title: result.title,
        datasetId: activeDs,
        testId,
        params,
        result,
      },
    ]);
  }

  // ── block rendering ────────────────────────────────────────────────

  function fmtCell(value: unknown, col: Column): string {
    if (typeof value === "string") return value;
    if (typeof value === "number" && Number.isFinite(value)) {
      if (col.type === "int") return String(Math.round(value));
      const fmt = col.format ?? ".3f";
      const m = fmt.match(/\.(\d+)f/);
      if (m) return value.toFixed(parseInt(m[1], 10));
      return String(value);
    }
    if (value == null) return "";
    return String(value);
  }

  function calloutSec(type: string): string {
    switch (type) {
      case "success":
        return "sec-teal";
      case "warning":
        return "sec-amber";
      case "error":
        return "sec-error";
      default:
        return "sec-blue";
    }
  }

  function isCallout(b: Block): b is Extract<Block, { type: "text" | "info" | "success" | "warning" | "error" }> {
    return ["text", "info", "success", "warning", "error"].includes(b.type);
  }

  async function copyTsv(b: Extract<Block, { type: "table" }>) {
    const lines = [b.columns.map((c) => c.name).join("\t")];
    for (const row of b.data) {
      lines.push(row.map((cell, i) => fmtCell(cell, b.columns[i])).join("\t"));
    }
    await navigator.clipboard.writeText(lines.join("\n"));
  }

  async function copyCsv(b: Extract<Block, { type: "table" }>) {
    const esc = (s: string) =>
      s.includes(",") || s.includes('"') ? `"${s.replaceAll('"', '""')}"` : s;
    const lines = [
      b.columns
        .map((c) => c.name)
        .map(esc)
        .join(","),
    ];
    for (const row of b.data) {
      lines.push(
        row.map((cell, i) => esc(fmtCell(cell, b.columns[i]))).join(","),
      );
    }
    await navigator.clipboard.writeText(lines.join("\n"));
  }

  const copyOpen = $state<Record<string, boolean>>({});

  function addToReport(b: Extract<Block, { type: "table" }>) {
    addReportSection(tableToSection(b, `tab:${currentSub?.id ?? "tabulation"}`));
    currentPage.set("reporting");
  }

  // Explore control groups shown when active
  const isExplorer = () => currentSub?.kind === "explorer";
</script>

<div class="tabulation-page">
  <div class="toolbar">
    <div class="brand">
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
      >
        <rect x="3" y="3" width="18" height="18" rx="2" /><path
          d="M3 9h18"
        /><path d="M3 15h18" /><path d="M9 3v18" />
      </svg>
      <span>Tabulation & Cross-Tabulation</span>
    </div>
    <div class="dataset-select">
      <div class="mode-switch">
        <button
          class="mode-btn"
          class:active={dataMode === "example"}
          onclick={() => setMode("example")}>Preset Example</button
        >
        <button
          class="mode-btn"
          class:active={dataMode === "dataset"}
          onclick={() => setMode("dataset")}>Selected Data</button
        >
      </div>
      {#if dataMode === "dataset"}
        <select bind:value={$activeDatasetId}>
          {#each datasets as d}
            <option value={d.id}>{d.label}</option>
          {/each}
        </select>
      {:else}
        <span class="dataset-badge" title={EXAMPLE_DATASET_ID}
          >{EXAMPLE_DATASET_ID}</span
        >
      {/if}
    </div>
  </div>

  <div class="tabulation-layout">
    <div class="sidebar">
      {#each SECTIONS as sec}
        <button
          class="section-item"
          class:active={activeSection === sec.id}
          onclick={() => selectSection(sec.id)}>{sec.label}</button
        >
      {/each}
    </div>

    <div class="subnav">
      {#each subtabs as st}
        <button
          class="sub-item"
          class:active={currentSub?.id === st.id}
          onclick={() => selectSubtab(st)}>{st.label}</button
        >
      {/each}
    </div>

    <div class="main">
      <div class="config-panel">
        <h3>{currentSub?.label}</h3>

        {#if currentSub?.kind === "engine"}
          <!-- shared engine variable pickers -->
          {#if ["freq", "relfreq", "cumfreq", "dist", "outliers", "proportion", "effect"].includes(currentSub.id)}
            <label class="field-label">Variables</label>
            <div class="var-chips">
              {#each currentSub.id === "proportion" ? categoricalVars : numericVars as v}
                <button
                  class="chip"
                  class:selected={selectedVars.includes(v)}
                  onclick={() =>
                    toggleVar(v, selectedVars, (val) => (selectedVars = val))}
                  >{v}</button
                >
              {/each}
            </div>
          {/if}

          {#if ["freq", "relfreq", "cumfreq", "dist"].includes(currentSub.id)}
            <label class="field-label">Bins</label>
            <input
              type="number"
              bind:value={nbins}
              min="2"
              max="50"
              class="field-input"
            />
          {/if}

          {#if currentSub.id === "freq"}
            <label class="checkbox-label"
              ><input type="checkbox" bind:checked={showCumulative} /> Cumulative</label
            >
          {/if}

          {#if currentSub.id === "pivot"}
            <label class="field-label">Row Variable</label>
            <select bind:value={rowVar} class="field-select"
              ><option value="">Select...</option>{#each allVars as v}<option
                  value={v}>{v}</option
                >{/each}</select
            >
            <label class="field-label">Column Variable</label>
            <select bind:value={colVar} class="field-select"
              ><option value="">Select...</option>{#each allVars as v}<option
                  value={v}>{v}</option
                >{/each}</select
            >
            <label class="field-label">Values (numeric)</label>
            <select bind:value={valueVar} class="field-select"
              ><option value="">Select...</option
              >{#each numericVars as v}<option value={v}>{v}</option
                >{/each}</select
            >
            <label class="field-label">Aggregation</label>
            <select bind:value={aggfunc} class="field-select">
              <option value="mean">Mean</option><option value="sum">Sum</option
              ><option value="count">Count</option>
              <option value="median">Median</option><option value="min"
                >Min</option
              ><option value="max">Max</option><option value="std"
                >Std Dev</option
              >
            </select>
          {/if}

          {#if currentSub.id === "crosstab2" || currentSub.id === "crosstabRxC"}
            <label class="field-label">Row Variable</label>
            <select bind:value={rowVar} class="field-select"
              ><option value="">Select...</option>{#each allVars as v}<option
                  value={v}>{v}</option
                >{/each}</select
            >
            <label class="field-label">Column Variable</label>
            <select bind:value={colVar} class="field-select"
              ><option value="">Select...</option>{#each allVars as v}<option
                  value={v}>{v}</option
                >{/each}</select
            >
            <label class="checkbox-label"
              ><input type="checkbox" bind:checked={showExpected} /> Expected</label
            >
            <label class="checkbox-label"
              ><input type="checkbox" bind:checked={showHeatmap} /> Heatmap</label
            >
            {#if currentSub.id === "crosstab2"}
              <label class="checkbox-label"
                ><input type="checkbox" bind:checked={showDeviations} /> Deviations</label
              >
            {/if}
          {/if}

          {#if currentSub.id === "accuracy"}
            <label class="field-label">Test Variable (numeric)</label>
            <select bind:value={testVar} class="field-select"
              ><option value="">Select...</option
              >{#each numericVars as v}<option value={v}>{v}</option
                >{/each}</select
            >
            <label class="field-label">Reference (binary)</label>
            <select bind:value={referenceVar} class="field-select"
              ><option value="">Select...</option>{#each allVars as v}<option
                  value={v}>{v}</option
                >{/each}</select
            >
            <label class="field-label">Cutoff (optional)</label>
            <input
              type="number"
              bind:value={cutoff}
              class="field-input"
              placeholder="Auto"
            />
          {/if}

          {#if currentSub.id === "agreement"}
            <label class="field-label">Rater 1</label>
            <select bind:value={rater1Var} class="field-select"
              ><option value="">Select...</option
              >{#each categoricalVars as v}<option value={v}>{v}</option
                >{/each}</select
            >
            <label class="field-label">Rater 2</label>
            <select bind:value={rater2Var} class="field-select"
              ><option value="">Select...</option
              >{#each categoricalVars as v}<option value={v}>{v}</option
                >{/each}</select
            >
          {/if}

          {#if currentSub.id === "coef"}
            <label class="field-label">Dependent</label>
            <select bind:value={dependentVar} class="field-select"
              ><option value="">Select...</option
              >{#each numericVars as v}<option value={v}>{v}</option
                >{/each}</select
            >
            <label class="field-label">Predictors</label>
            <div class="var-chips">
              {#each numericVars as v}
                <button
                  class="chip"
                  class:selected={predictorVars.includes(v)}
                  onclick={() =>
                    toggleVar(v, predictorVars, (val) => (predictorVars = val))}
                  >{v}</button
                >
              {/each}
            </div>
            <label class="checkbox-label"
              ><input type="checkbox" bind:checked={includeIntercept} /> Intercept</label
            >
          {/if}

          {#if currentSub.id === "anova" || currentSub.id === "posthoc"}
            <label class="field-label">Dependent</label>
            <select bind:value={dependentVar} class="field-select"
              ><option value="">Select...</option
              >{#each numericVars as v}<option value={v}>{v}</option
                >{/each}</select
            >
            <label class="field-label">Factor</label>
            <select bind:value={factorVar} class="field-select"
              ><option value="">Select...</option
              >{#each categoricalVars as v}<option value={v}>{v}</option
                >{/each}</select
            >
            {#if currentSub.id === "posthoc"}
              <label class="field-label">Correction</label>
              <select bind:value={posthocMethod} class="field-select">
                <option value="tukey">Tukey HSD</option><option
                  value="bonferroni">Bonferroni</option
                >
                <option value="scheffe">Scheffe</option><option value="none"
                  >Uncorrected</option
                >
              </select>
            {/if}
          {/if}

          {#if currentSub.id === "effect"}
            <label class="field-label">Grouping Variable</label>
            <select bind:value={groupVar} class="field-select"
              ><option value="">Select...</option
              >{#each categoricalVars as v}<option value={v}>{v}</option
                >{/each}</select
            >
          {/if}

          {#if currentSub.id === "odds"}
            <label class="field-label">Exposure</label>
            <select bind:value={exposureVar} class="field-select"
              ><option value="">Select...</option
              >{#each categoricalVars as v}<option value={v}>{v}</option
                >{/each}</select
            >
            <label class="field-label">Outcome</label>
            <select bind:value={outcomeVar} class="field-select"
              ><option value="">Select...</option
              >{#each categoricalVars as v}<option value={v}>{v}</option
                >{/each}</select
            >
          {/if}

          {#if currentSub.id === "outliers"}
            <label class="field-label">Method</label>
            <select bind:value={method} class="field-select"
              ><option value="iqr">IQR</option><option value="zscore"
                >Z-Score</option
              ></select
            >
            <label class="field-label">Threshold</label>
            <input
              type="number"
              bind:value={threshold}
              min="0.5"
              max="5"
              step="0.1"
              class="field-input"
            />
          {/if}

          {#if currentSub.id === "multiTest"}
            <label class="field-label">Grouping Variable</label>
            <select bind:value={groupVar} class="field-select"
              ><option value="">Select...</option
              >{#each categoricalVars as v}<option value={v}>{v}</option
                >{/each}</select
            >
          {/if}

          <button
            class="run-btn"
            onclick={runActive}
            disabled={loading || !$activeDatasetId}
          >
            {loading ? "Running..." : "Run Analysis"}
          </button>
        {/if}

        {#if currentSub?.kind === "explorer"}
          <!-- one-way -->
          {#if currentSub.id === "oneway"}
            <label class="field-label">Sample Size</label>
            <input
              type="number"
              bind:value={expCfg.oneway.n}
              min="10"
              max="500"
              class="field-input"
            />
            <label class="field-label">Number of Categories</label>
            <select bind:value={expCfg.oneway.cats} class="field-select"
              ><option value={3}>3</option><option value={4}>4</option><option
                value={5}>5</option
              ><option value={6}>6</option></select
            >
            <label class="field-label">Distribution</label>
            <select bind:value={expCfg.oneway.probs_opt} class="field-select">
              <option value="Equal">Equal</option><option value="Skewed"
                >Skewed</option
              ><option value="Dominant">Dominant</option>
            </select>
            <label class="checkbox-label"
              ><input type="checkbox" bind:checked={expCfg.oneway.transpose} /> Transpose</label
            >
          {/if}

          <!-- two-way -->
          {#if currentSub.id === "twoway"}
            <label class="field-label">Sample Size</label>
            <input
              type="number"
              bind:value={expCfg.twoway.n}
              min="20"
              max="500"
              class="field-input"
            />
            <label class="field-label">Row Categories</label>
            <select bind:value={expCfg.twoway.rows} class="field-select"
              ><option value={2}>2</option><option value={3}>3</option><option
                value={4}>4</option
              ></select
            >
            <label class="field-label">Column Categories</label>
            <select bind:value={expCfg.twoway.cols} class="field-select"
              ><option value={2}>2</option><option value={3}>3</option><option
                value={4}>4</option
              ></select
            >
            <label class="field-label">Association Strength</label>
            <input
              type="number"
              bind:value={expCfg.twoway.assoc}
              min="0"
              max="1"
              step="0.05"
              class="field-input"
            />
            <label class="field-label">Show</label>
            <select bind:value={expCfg.twoway.show} class="field-select">
              <option value="Counts">Counts</option><option value="Row %"
                >Row %</option
              ><option value="Column %">Column %</option><option
                value="Expected">Expected</option
              >
            </select>
            <label class="checkbox-label"
              ><input type="checkbox" bind:checked={expCfg.twoway.transpose} /> Transpose</label
            >
          {/if}

          <!-- healthcare -->
          {#if currentSub.id === "healthcare"}
            <label class="field-label">Total Patients</label>
            <input
              type="number"
              bind:value={expCfg.healthcare.n}
              min="50"
              max="2000"
              step="50"
              class="field-input"
            />
            <label class="field-label">Baseline Recovery Rate</label>
            <input
              type="number"
              bind:value={expCfg.healthcare.base_rate}
              min="0.1"
              max="0.9"
              step="0.05"
              class="field-input"
            />
            <label class="field-label">Treatment Effect</label>
            <input
              type="number"
              bind:value={expCfg.healthcare.treat_effect}
              min="0"
              max="0.5"
              step="0.05"
              class="field-input"
            />
            <label class="checkbox-label"
              ><input
                type="checkbox"
                bind:checked={expCfg.healthcare.show_pct}
              /> Percentages</label
            >
            <label class="checkbox-label"
              ><input
                type="checkbox"
                bind:checked={expCfg.healthcare.transpose}
              /> Transpose</label
            >
          {/if}

          <!-- epidemiology -->
          {#if currentSub.id === "epidemiology"}
            <label class="field-label">Total Subjects</label>
            <input
              type="number"
              bind:value={expCfg.epidemiology.n}
              min="100"
              max="5000"
              step="100"
              class="field-input"
            />
            <label class="field-label">Exposure Rate</label>
            <input
              type="number"
              bind:value={expCfg.epidemiology.exposure_rate}
              min="0.1"
              max="0.8"
              step="0.05"
              class="field-input"
            />
            <label class="field-label">Disease Risk (Exposed)</label>
            <input
              type="number"
              bind:value={expCfg.epidemiology.risk_e}
              min="0.01"
              max="0.5"
              step="0.01"
              class="field-input"
            />
            <label class="field-label">Disease Risk (Unexposed)</label>
            <input
              type="number"
              bind:value={expCfg.epidemiology.risk_u}
              min="0.01"
              max="0.5"
              step="0.01"
              class="field-input"
            />
            <label class="checkbox-label"
              ><input
                type="checkbox"
                bind:checked={expCfg.epidemiology.show_pct}
              /> Percentages</label
            >
            <label class="checkbox-label"
              ><input
                type="checkbox"
                bind:checked={expCfg.epidemiology.transpose}
              /> Transpose</label
            >
          {/if}

          <!-- crosstab explorer -->
          {#if currentSub.id === "crossEx" || currentSub.id === "crossExEdu"}
            <label class="field-label">Rows</label>
            <select bind:value={expCfg.crossEx.rows} class="field-select"
              ><option value={2}>2</option><option value={3}>3</option></select
            >
            <label class="field-label">Columns</label>
            <select bind:value={expCfg.crossEx.cols} class="field-select"
              ><option value={2}>2</option><option value={3}>3</option></select
            >
            <label class="checkbox-label"
              ><input
                type="checkbox"
                bind:checked={expCfg.crossEx.show_expected}
              /> Expected Frequencies</label
            >
            <label class="checkbox-label"
              ><input
                type="checkbox"
                bind:checked={expCfg.crossEx.show_conditional}
              /> Conditional Probabilities</label
            >
          {/if}

          <!-- expected frequency explorer -->
          {#if currentSub.id === "expectedEx" || currentSub.id === "expectedExEdu"}
            <label class="field-label">Rows</label>
            <select bind:value={expCfg.expectedEx.rows} class="field-select"
              ><option value={2}>2</option><option value={3}>3</option></select
            >
            <label class="field-label">Columns</label>
            <select bind:value={expCfg.expectedEx.cols} class="field-select"
              ><option value={2}>2</option><option value={3}>3</option></select
            >
            {#if expCfg.expectedEx.rows === 2 && expCfg.expectedEx.cols === 2}
              <label class="field-label">Cell (R1,C1)</label>
              <input
                type="number"
                bind:value={expCfg.expectedEx.a}
                min="1"
                max="100"
                class="field-input"
              />
              <label class="field-label">Cell (R1,C2)</label>
              <input
                type="number"
                bind:value={expCfg.expectedEx.b}
                min="1"
                max="100"
                class="field-input"
              />
              <label class="field-label">Cell (R2,C1)</label>
              <input
                type="number"
                bind:value={expCfg.expectedEx.c}
                min="1"
                max="100"
                class="field-input"
              />
              <label class="field-label">Cell (R2,C2)</label>
              <input
                type="number"
                bind:value={expCfg.expectedEx.d}
                min="1"
                max="100"
                class="field-input"
              />
            {:else}
              <div class="hint">
                Cells are randomly generated for non-2×2 tables.
              </div>
            {/if}
          {/if}

          <!-- odds/risk explorer -->
          {#if currentSub.id === "oddsRisk" || currentSub.id === "oddsRiskEdu"}
            {#if currentSub.id === "oddsRiskEdu"}
              <label class="field-label">Exposed + Outcome +</label>
              <input
                type="number"
                bind:value={expCfg.oddsRisk.a}
                min="1"
                max="200"
                class="field-input"
              />
              <label class="field-label">Exposed + Outcome −</label>
              <input
                type="number"
                bind:value={expCfg.oddsRisk.b}
                min="0"
                max="200"
                class="field-input"
              />
              <label class="field-label">Unexposed + Outcome +</label>
              <input
                type="number"
                bind:value={expCfg.oddsRisk.c}
                min="0"
                max="200"
                class="field-input"
              />
              <label class="field-label">Unexposed + Outcome −</label>
              <input
                type="number"
                bind:value={expCfg.oddsRisk.d}
                min="1"
                max="200"
                class="field-input"
              />
            {:else}
              <label class="field-label">Exposed + Outcome +</label>
              <input
                type="number"
                bind:value={expCfg.oddsRisk.a}
                min="1"
                max="200"
                class="field-input"
              />
              <label class="field-label">Exposed + Outcome −</label>
              <input
                type="number"
                bind:value={expCfg.oddsRisk.b}
                min="0"
                max="200"
                class="field-input"
              />
              <label class="field-label">Unexposed + Outcome +</label>
              <input
                type="number"
                bind:value={expCfg.oddsRisk.c}
                min="0"
                max="200"
                class="field-input"
              />
              <label class="field-label">Unexposed + Outcome −</label>
              <input
                type="number"
                bind:value={expCfg.oddsRisk.d}
                min="1"
                max="200"
                class="field-input"
              />
            {/if}
            <div class="hint">
              Adjust the 2×2 table to see how OR, RR, ARR, RRR & NNT change.
            </div>
          {/if}

          <!-- conditional probability -->
          {#if currentSub.id === "condProb"}
            <label class="field-label">Cell (A∩B)</label>
            <input
              type="number"
              bind:value={expCfg.condProb.a}
              min="0"
              max="100"
              class="field-input"
            />
            <label class="field-label">Cell (A∩¬B)</label>
            <input
              type="number"
              bind:value={expCfg.condProb.b}
              min="0"
              max="100"
              class="field-input"
            />
            <label class="field-label">Cell (¬A∩B)</label>
            <input
              type="number"
              bind:value={expCfg.condProb.c}
              min="0"
              max="100"
              class="field-input"
            />
            <label class="field-label">Cell (¬A∩¬B)</label>
            <input
              type="number"
              bind:value={expCfg.condProb.d}
              min="0"
              max="100"
              class="field-input"
            />
            <label class="field-label">Direction</label>
            <select bind:value={expCfg.condProb.direction} class="field-select">
              <option value="P(A | B)">P(A | B)</option><option value="P(B | A)"
                >P(B | A)</option
              >
              <option value="P(A | ¬B)">P(A | ¬B)</option><option
                value="P(¬A | B)">P(¬A | B)</option
              >
            </select>
          {/if}

          <!-- bayes -->
          {#if currentSub.id === "bayes" || currentSub.id === "bayesEdu"}
            <label class="field-label">Prevalence (Pre-test P(Disease))</label>
            <input
              type="number"
              bind:value={expCfg.bayes.prevalence}
              min="0.001"
              max="0.5"
              step="0.001"
              class="field-input"
            />
            <label class="field-label">Sensitivity P(+|Disease)</label>
            <input
              type="number"
              bind:value={expCfg.bayes.sensitivity}
              min="0.5"
              max="0.999"
              step="0.001"
              class="field-input"
            />
            <label class="field-label">Specificity P(−|No Disease)</label>
            <input
              type="number"
              bind:value={expCfg.bayes.specificity}
              min="0.5"
              max="0.999"
              step="0.001"
              class="field-input"
            />
            <label class="field-label">Population Size</label>
            <input
              type="number"
              bind:value={expCfg.bayes.n_pop}
              min="100"
              max="10000"
              step="100"
              class="field-input"
            />
          {/if}

          <!-- frequency explorer -->
          {#if currentSub.id === "freqEx"}
            <label class="field-label">Sample Size</label>
            <input
              type="number"
              bind:value={expCfg.freqEx.n}
              min="20"
              max="500"
              class="field-input"
            />
            <label class="field-label">Bins</label>
            <input
              type="number"
              bind:value={expCfg.freqEx.bins}
              min="3"
              max="15"
              class="field-input"
            />
            <label class="field-label">Distribution</label>
            <select bind:value={expCfg.freqEx.dist} class="field-select">
              <option value="Normal">Normal</option><option value="Skewed"
                >Skewed</option
              >
              <option value="Uniform">Uniform</option><option value="Bimodal"
                >Bimodal</option
              >
            </select>
            <label class="checkbox-label"
              ><input type="checkbox" bind:checked={expCfg.freqEx.show_abs} /> Absolute
              Freq</label
            >
            <label class="checkbox-label"
              ><input type="checkbox" bind:checked={expCfg.freqEx.show_rel} /> Relative
              Freq</label
            >
            <label class="checkbox-label"
              ><input type="checkbox" bind:checked={expCfg.freqEx.show_cum} /> Cumulative
              Freq</label
            >
          {/if}

          <!-- wide vs long -->
          {#if currentSub.id === "wideLong"}
            <label class="field-label">Topic</label>
            <select bind:value={expCfg.wideLong.topic} class="field-select">
              <option value="Tidy Data Principles">Tidy Data Principles</option>
              <option value="Wide vs Long Format">Wide vs Long Format</option>
              <option value="Pivoting (Long → Wide)"
                >Pivoting (Long → Wide)</option
              >
              <option value="Melting / Unpivoting (Wide → Long)"
                >Melting / Unpivoting</option
              >
              <option value="Transposing">Transposing</option>
              <option value="Putting It All Together"
                >Putting It All Together</option
              >
            </select>
          {/if}

          <!-- survival -->
          {#if currentSub.id === "survival"}
            <label class="field-label">Sample Size</label>
            <input
              type="number"
              bind:value={expCfg.survival.n}
              min="20"
              max="500"
              class="field-input"
            />
            <label class="field-label">Event Rate (hazard)</label>
            <input
              type="number"
              bind:value={expCfg.survival.event_rate}
              min="0.02"
              max="0.3"
              step="0.01"
              class="field-input"
            />
            <label class="field-label">Censoring Rate</label>
            <input
              type="number"
              bind:value={expCfg.survival.censoring}
              min="0"
              max="0.5"
              step="0.05"
              class="field-input"
            />
            <label class="field-label">Time Intervals</label>
            <select
              bind:value={expCfg.survival.n_intervals}
              class="field-select"
            >
              <option value={5}>5</option><option value={10}>10</option><option
                value={15}>15</option
              ><option value={20}>20</option>
            </select>
          {/if}

          <!-- power -->
          {#if currentSub.id === "power"}
            <label class="field-label">Test Type</label>
            <select bind:value={expCfg.power.test_type} class="field-select">
              <option value="Two-sample t-test">Two-sample t-test</option>
              <option value="One-sample t-test">One-sample t-test</option>
              <option value="Two-proportion z-test"
                >Two-proportion z-test</option
              >
            </select>
            <label class="field-label">Effect Sizes to Plot</label>
            <div class="var-chips">
              {#each [0.2, 0.3, 0.5, 0.8, 1.0, 1.2] as d}
                <button
                  class="chip"
                  class:selected={expCfg.power.effect_sizes.includes(d)}
                  onclick={() =>
                    toggleVar(
                      d,
                      expCfg.power.effect_sizes,
                      (val) => (expCfg.power.effect_sizes = val),
                    )}>{d}</button
                >
              {/each}
            </div>
            <label class="field-label">α Level</label>
            <input
              type="number"
              bind:value={expCfg.power.alpha}
              min="0.001"
              max="0.10"
              step="0.001"
              class="field-input"
            />
            <label class="field-label">Max Sample Size (per group)</label>
            <input
              type="number"
              bind:value={expCfg.power.max_n}
              min="20"
              max="500"
              step="10"
              class="field-input"
            />
          {/if}

          <!-- apa -->
          {#if currentSub.id === "apa"}
            <label class="field-label">Table Type</label>
            <select bind:value={expCfg.apa.table_type} class="field-select">
              <option value="Descriptive Statistics"
                >Descriptive Statistics</option
              >
              <option value="Correlation Matrix">Correlation Matrix</option>
              <option value="Regression Results">Regression Results</option>
              <option value="ANOVA Summary">ANOVA Summary</option>
              <option value="Contingency Table">Contingency Table</option>
              <option value="Effect Size Summary">Effect Size Summary</option>
            </select>
            <label class="field-label">Decimal Places</label>
            <select bind:value={expCfg.apa.decimal_places} class="field-select">
              <option value={2}>2</option><option value={3}>3</option><option
                value={4}>4</option
              >
            </select>
            <label class="checkbox-label"
              ><input type="checkbox" bind:checked={expCfg.apa.include_stars} />
              Significance Stars</label
            >
            <label class="checkbox-label"
              ><input type="checkbox" bind:checked={expCfg.apa.include_ci} /> Include
              95% CI</label
            >
          {/if}

          {#if currentSub.kind === "explorer"}
            <button class="run-btn" onclick={runActive} disabled={loading}>
              {loading ? "Running..." : "Run / Refresh"}
            </button>
            <div class="hint">
              This tool teaches a concept using simulated data — no dataset
              required.
            </div>
          {/if}
        {/if}

        {#if error}
          <div class="error-msg">{error}</div>
        {/if}
      </div>

      <div class="results-panel">
        {#if loading}
          <div class="results-empty">Running…</div>
        {:else if resultBlocks}
          <div class="result-head">
            <strong><InlineText text={resultBlocks.title} /></strong>
          </div>
          {#each resultBlocks.blocks as b, j}
            {#if isCallout(b)}
              <div class="sec {calloutSec(b.type)}">
                <RichText text={b.content} />
              </div>
            {:else if b.type === "table"}
              <div class="card">
                <div class="block-head">
                  <h4><InlineText text={b.title} /></h4>
                  <div class="copy-dropdown">
                    <button
                      class="ghost small"
                      onclick={() =>
                        (copyOpen[`${currentSub?.id}-${j}`] =
                          !copyOpen[`${currentSub?.id}-${j}`])}
                    >
                      Copy ▾
                    </button>
                    {#if copyOpen[`${currentSub?.id}-${j}`]}
                      <div class="copy-menu">
                        <button
                          class="copy-item"
                          onclick={() => {
                            copyTsv(b);
                            copyOpen[`${currentSub?.id}-${j}`] = false;
                          }}>Copy TSV</button
                        >
                        <button
                          class="copy-item"
                          onclick={() => {
                            copyCsv(b);
                            copyOpen[`${currentSub?.id}-${j}`] = false;
                          }}>Copy CSV</button
                        >
                      </div>
                    {/if}
                    <button
                      class="ghost small"
                      title="Add this table to the Publication Tables report"
                      onclick={() => addToReport(b)}
                      >Add to report</button
                    >
                  </div>
                </div>
                <table class="block-table">
                  <thead>
                    <tr>
                      {#each b.columns as c, ci (ci)}
                        <th><InlineText text={c.name} /></th>
                      {/each}
                    </tr>
                  </thead>
                  <tbody>
                    {#each b.data as row}
                      <tr>
                        {#each row as cell, ci (ci)}
                          <td
                            ><InlineText
                              text={fmtCell(cell, b.columns[ci])}
                            /></td
                          >
                        {/each}
                      </tr>
                    {/each}
                  </tbody>
                </table>
                {#if b.footnote}
                  <div class="muted" style="margin-top: 8px">
                    <InlineText text={b.footnote} />
                  </div>
                {/if}
              </div>
            {:else if b.type === "figure"}
              <FigureBlock block={b} cacheKey={`tab-${currentSub?.id}-${j}`} />
            {/if}
          {/each}
        {:else}
          <div class="results-empty">
            {#if isExplorer()}
              Results appear here instantly — adjust the controls on the left.
            {:else if dataMode === "example"}
              Press <strong>Run Analysis</strong> to tabulate the preset
              clinical example (or switch to <strong>Selected Data</strong> to analyze
              an imported dataset).
            {:else}
              Configure the analysis on the left, then press <strong
                >Run Analysis</strong
              >.
            {/if}
          </div>
        {/if}
      </div>
    </div>
  </div>
</div>

<style>
  .tabulation-page {
    display: flex;
    flex-direction: column;
    height: 100%;
    overflow: hidden;
  }
  .toolbar {
    display: flex;
    align-items: center;
    gap: 16px;
    padding: 12px 20px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    flex-shrink: 0;
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 8px;
    font-weight: 600;
    font-size: 15px;
  }
  .brand svg {
    width: 20px;
    height: 20px;
  }
  .dataset-badge {
    font-size: 11px;
    opacity: 0.85;
  }
  .dataset-select {
    display: flex;
    align-items: center;
    gap: 8px;
    width: 40%;
  }
  .mode-switch {
    display: flex;
    width: 100%;
    overflow: hidden;
  }
  .mode-btn {
    padding: 5px 10px;
    font-size: 13px;
    border: none;
    background: rgba(255, 255, 255, 0.04);
    color: inherit;
    cursor: pointer;
    opacity: 0.85;
    transition: all 0.15s;
  }
  .mode-btn:hover {
    opacity: 1;
  }
  .mode-btn.active {
    background: var(--accent, #4c78a8);
    color: #fff;
    opacity: 1;
    font-weight: 600;
  }
  .dataset-select select {
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 6px;
    color: inherit;
    padding: 3px 10px;
    font-size: 13px;
    min-width: 160px;
  }
  .tabulation-layout {
    display: flex;
    flex: 1;
    overflow: hidden;
  }
  .sidebar {
    width: 170px;
    border-right: 1px solid rgba(255, 255, 255, 0.08);
    overflow-y: auto;
    flex-shrink: 0;
    padding: 8px 0;
  }
  .section-item {
    display: block;
    width: 100%;
    text-align: left;
    padding: 8px 14px;
    border: none;
    background: none;
    color: inherit;
    font-size: 12px;
    cursor: pointer;
    opacity: 0.85;
    transition: all 0.15s;
  }
  .section-item:hover {
    opacity: 1;
    background: rgba(255, 255, 255, 0.04);
  }
  .section-item.active {
    opacity: 1;
    background: rgba(255, 255, 255, 0.08);
    color: var(--accent, #4c78a8);
    font-weight: 600;
  }
  .subnav {
    width: 160px;
    border-right: 1px solid rgba(255, 255, 255, 0.08);
    overflow-y: auto;
    flex-shrink: 0;
    padding: 8px 0;
    background: rgba(255, 255, 255, 0.02);
  }
  .sub-item {
    display: block;
    width: 100%;
    text-align: left;
    padding: 7px 12px;
    border: none;
    background: none;
    color: inherit;
    font-size: 11.5px;
    cursor: pointer;
    opacity: 0.8;
    transition: all 0.15s;
  }
  .sub-item:hover {
    opacity: 1;
    background: rgba(255, 255, 255, 0.04);
  }
  .sub-item.active {
    opacity: 1;
    background: rgba(255, 255, 255, 0.09);
    color: var(--accent, #4c78a8);
    font-weight: 600;
  }
  .main {
    flex: 1;
    display: flex;
    overflow: hidden;
  }
  .config-panel {
    width: 240px;
    border-right: 1px solid rgba(255, 255, 255, 0.08);
    padding: 16px;
    overflow-y: auto;
    flex-shrink: 0;
  }
  .config-panel h3 {
    margin: 0 0 16px;
    font-size: 14px;
    font-weight: 600;
  }
  .field-label {
    display: block;
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    color: var(--muted, #888);
    margin: 12px 0 4px;
  }
  .field-select,
  .field-input {
    width: 100%;
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 6px;
    color: inherit;
    padding: 6px 10px;
    font-size: 13px;
    box-sizing: border-box;
  }
  .field-select:focus,
  .field-input:focus {
    outline: none;
    border-color: var(--accent, #4c78a8);
  }
  .var-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    margin-top: 4px;
  }
  .chip {
    padding: 4px 10px;
    border-radius: 12px;
    border: 1px solid rgba(255, 255, 255, 0.12);
    background: rgba(255, 255, 255, 0.04);
    color: inherit;
    font-size: 11px;
    cursor: pointer;
    transition: all 0.15s;
  }
  .chip:hover {
    background: rgba(255, 255, 255, 0.08);
  }
  .chip.selected {
    background: var(--accent, #4c78a8);
    border-color: var(--accent, #4c78a8);
    color: white;
  }
  .checkbox-label {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    margin: 8px 0;
    cursor: pointer;
  }
  .checkbox-label input {
    width: 14px;
    height: 14px;
  }
  .run-btn {
    width: 100%;
    margin-top: 20px;
    padding: 8px 16px;
    border: none;
    border-radius: 6px;
    background: var(--accent, #4c78a8);
    color: white;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    transition: opacity 0.15s;
  }
  .run-btn:hover:not(:disabled) {
    opacity: 0.9;
  }
  .run-btn:disabled {
    opacity: 0.4;
    cursor: not-allowed;
  }
  .hint {
    margin-top: 10px;
    font-size: 11px;
    opacity: 0.8;
    line-height: 1.4;
  }
  .error-msg {
    margin-top: 12px;
    padding: 8px 12px;
    border-radius: 6px;
    background: rgba(228, 87, 86, 0.15);
    border: 1px solid rgba(228, 87, 86, 0.3);
    color: #ff6b6b;
    font-size: 12px;
  }
  .results-panel {
    flex: 1;
    overflow-y: auto;
    padding: 20px;
  }
  .results-empty {
    padding: 40px 20px;
    text-align: center;
    color: var(--muted, #555);
    font-size: 13px;
  }
  .result-head {
    margin-bottom: 14px;
  }
  .result-head strong {
    font-size: 17px;
  }
  .sec {
    padding: 10px 14px;
    border-radius: 8px;
    margin-bottom: 12px;
    font-size: 13px;
    line-height: 1.5;
  }
  .sec-blue {
    background: rgba(76, 120, 168, 0.12);
    border: 1px solid rgba(76, 120, 168, 0.25);
  }
  .sec-teal {
    background: rgba(0, 204, 150, 0.1);
    border: 1px solid rgba(0, 204, 150, 0.25);
  }
  .sec-amber {
    background: rgba(245, 133, 24, 0.12);
    border: 1px solid rgba(245, 133, 24, 0.3);
  }
  .sec-error {
    background: rgba(228, 87, 86, 0.12);
    border: 1px solid rgba(228, 87, 86, 0.3);
  }
  .card {
    margin-bottom: 14px;
    background: rgba(255, 255, 255, 0.03);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 10px;
    padding: 12px 14px;
  }
  .block-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 8px;
  }
  .block-head h4 {
    margin: 0;
    font-size: 13px;
    font-weight: 600;
  }
  .copy-dropdown {
    position: relative;
  }
  .copy-menu {
    position: absolute;
    right: 0;
    top: 100%;
    background: var(--bg-elevated, #1e1e2e);
    border: 1px solid var(--border, #333);
    border-radius: 6px;
    padding: 4px 0;
    z-index: 100;
    min-width: 110px;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.4);
  }
  .copy-item {
    display: block;
    width: 100%;
    padding: 6px 12px;
    border: none;
    background: none;
    color: inherit;
    font-size: 12px;
    text-align: left;
    cursor: pointer;
  }
  .copy-item:hover {
    background: rgba(255, 255, 255, 0.08);
  }
  .ghost {
    border: 1px solid rgba(255, 255, 255, 0.15);
    background: transparent;
    color: inherit;
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 11px;
    cursor: pointer;
  }
  .ghost:hover {
    background: rgba(255, 255, 255, 0.08);
  }
  .small {
    font-size: 11px;
  }
  .block-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 12px;
  }
  .block-table th,
  .block-table td {
    padding: 5px 8px;
    text-align: left;
    border-bottom: 1px solid rgba(255, 255, 255, 0.06);
  }
  .block-table th {
    font-weight: 600;
    color: var(--muted, #999);
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.4px;
  }
  .muted {
    color: var(--muted, #777);
    font-size: 12px;
  }
</style>
