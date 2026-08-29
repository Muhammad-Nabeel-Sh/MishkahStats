<script lang="ts">
  import { onMount } from "svelte";
  import { getCalculatorSpec, calculate, convertEffectSize } from "../api";
  import type { Result, Block } from "../types";
  import FigureBlock from "./FigureBlock.svelte";
  import RichText from "./RichText.svelte";

  let spec = $state<any>(null);
  let error = $state("");
  let loading = $state(false);

  let selectedType = $state("");
  let selectedMode = $state("A Priori");
  let values = $state<Record<string, any>>({});
  let result = $state<Result | null>(null);

  let convType = $state("d_to_r");
  let convParams = $state<Record<string, number>>({});
  let convResult = $state("");
  let convError = $state("");
  let convValue = $state<number | null>(null);

  const ADJUST_IDS = ["dropout_rate", "mc_method", "num_tests", "cost_per_participant", "recruitment_rate"];
  let adjustValues = $state<Record<string, any>>({});

  const CONVERSIONS: { id: string; label: string; fields: [string, string][] }[] = [
    { id: "d_to_r", label: "Cohen's d → r", fields: [["d", "d"]] },
    { id: "r_to_d", label: "r → Cohen's d", fields: [["r", "r"]] },
    { id: "d_to_or", label: "Cohen's d → Odds ratio", fields: [["d", "d"]] },
    { id: "or_to_d", label: "Odds ratio → Cohen's d", fields: [["or", "OR"]] },
    { id: "eta2_to_f", label: "η² → Cohen's f", fields: [["eta2", "η²"]] },
    { id: "f_to_eta2", label: "Cohen's f → η²", fields: [["f", "f"]] },
    { id: "r2_to_f2", label: "R² → f²", fields: [["r2", "R²"]] },
    { id: "f2_to_r2", label: "f² → R²", fields: [["f2", "f²"]] },
    { id: "means_to_d", label: "Means & SD → Cohen's d", fields: [["m1", "Mean 1"], ["m2", "Mean 2"], ["sd", "Pooled SD"]] },
    { id: "prop_to_d", label: "Proportions → Cohen's d", fields: [["p1", "p₁"], ["p2", "p₂"]] },
  ];

  onMount(async () => {
    try {
      spec = await getCalculatorSpec("power");
      const types = Object.keys(spec.types);
      if (types.length > 0) {
        selectedType = types[0];
        initValues();
        initAdjustValues();
      }
    } catch (e) {
      error = String(e);
    }
  });

  const typeDef = $derived(spec?.types?.[selectedType] ?? null);

  const visibleParams = $derived(() => {
    if (!typeDef) return [];
    const solveFor = typeDef.solve_for?.[selectedMode] ?? "n_total";
    return typeDef.params.filter((p: any) => {
      if (p.name === solveFor || p.name === "mode" || p.name === "type") return false;
      if (p.when) {
        for (const [dep, want] of Object.entries(p.when)) {
          const vals = Array.isArray(want) ? want : [want];
          if (!vals.includes(values[dep])) return false;
        }
      }
      return true;
    });
  });

  const modeSolveFor = $derived(
    typeDef?.solve_for?.[selectedMode] ?? "n_total",
  );

  const solvedLabel = $derived(() => {
    if (!typeDef) return "";
    const p = typeDef.params.find((pp: any) => pp.name === modeSolveFor);
    return p?.label ?? modeSolveFor;
  });

  function initValues() {
    if (!typeDef) return;
    const newVals: Record<string, any> = {};
    for (const p of typeDef.params) {
      newVals[p.name] = values[p.name] ?? p.default;
    }
    newVals["type"] = selectedType;
    newVals["mode"] = selectedMode;
    values = newVals;
  }

  function selectType(tid: string) {
    selectedType = tid;
    result = null;
    initValues();
  }

  function selectMode(mode: string) {
    selectedMode = mode;
    values["mode"] = mode;
    result = null;
  }

  async function run() {
    if (!selectedType) return;
    loading = true;
    error = "";
    try {
      values["type"] = selectedType;
      values["mode"] = selectedMode;
      applyAdjustToRun();
      result = await calculate("power", values);
    } catch (e) {
      error = String(e);
    } finally {
      loading = false;
    }
  }

  function renderValue(v: any): string {
    if (typeof v === "number") {
      return Number.isInteger(v)
        ? String(v)
        : v.toFixed(4).replace(/0+$/, "").replace(/\.$/, "");
    }
    return String(v);
  }

  function autoRun() {
    if (selectedType) run();
  }

  function selectConv(id: string) {
    convType = id;
    convResult = "";
    convError = "";
    const f = CONVERSIONS.find((c) => c.id === id);
    if (f) {
      const next: Record<string, number> = {};
      for (const [name] of f.fields) next[name] = convParams[name] ?? 0.3;
      convParams = next;
    }
  }

  async function runConvert() {
    convError = "";
    convResult = "";
    convValue = null;
    try {
      const r = await convertEffectSize(convType, convParams);
      if (r.error) {
        convError = r.error;
      } else {
        convValue = Number(r.result);
        convResult = `${r.label} = ${r.result}`;
      }
    } catch (e) {
      convError = String(e);
    }
  }

  const commonParams = $derived(
    (spec?.common as any[]) ?? [],
  );

  const adjustParams = $derived(() => {
    if (!typeDef) return [];
    const typeNames = new Set(typeDef.params.map((p: any) => p.name));
    return commonParams.filter(
      (p: any) =>
        ADJUST_IDS.includes(p.name) &&
        !["alpha", "power", "alternative"].includes(p.name) &&
        !(p.name === "dropout_rate" && typeNames.has("dropout_rate")),
    );
  });

  function initAdjustValues() {
    const next: Record<string, any> = {};
    for (const p of commonParams) {
      if (ADJUST_IDS.includes(p.name)) next[p.name] = adjustValues[p.name] ?? p.default;
    }
    adjustValues = next;
  }

  function applyAdjustToRun() {
    for (const pid of ADJUST_IDS) {
      if (adjustValues[pid] !== undefined) values[pid] = adjustValues[pid];
    }
  }

  function commitAdjustSelect(name: string, raw: string) {
    adjustValues[name] = raw;
    autoRun();
  }

  function commitAdjustNumber(name: string, raw: string) {
    if (raw === "") {
      adjustValues[name] = 0;
    } else {
      adjustValues[name] = Number(raw);
    }
    autoRun();
  }

  // Effect-size converter -> test back-feed (mirrors legacy "Apply to current test").
  const clamp = (v: number, lo: number, hi: number) =>
    Math.min(hi, Math.max(lo, v));
  // Output measure label -> target test param(s)
  const APPLY_TARGETS: Record<
    string,
    { types: string[]; param: (t: string) => string; transform: (v: number, t: string) => number }[]
  > = {
    d: [
      {
        types: ["one_mean", "two_means", "paired", "cluster_rct"],
        param: () => "effect_size",
        transform: (v) => v,
      },
      {
        types: ["mannwhitney", "wilcoxon_sr"],
        param: () => "effect_size",
        // d -> P(X>Y), like legacy: p = 0.5 + d/(2*sqrt(3))
        transform: (v) => clamp(0.5 + v / (2 * Math.sqrt(3)), 0.51, 0.99),
      },
    ],
    r: [{ types: ["correlation"], param: () => "effect_size", transform: (v) => v }],
    f: [
      {
        types: ["anova", "rm_anova", "kruskal"],
        param: () => "effect_size",
        transform: (v) => v,
      },
      {
        types: ["twoway_anova"],
        param: (t) => (values["focus"] === "B" ? "f_b" : values["focus"] === "AB" ? "f_ab" : "f_a"),
        transform: (v) => v,
      },
    ],
    "f\u00b2": [{ types: ["regression"], param: () => "effect_size", transform: (v) => v }],
    OR: [{ types: ["logistic"], param: () => "or", transform: (v) => v }],
  };
  const CONV_OUTPUT: Record<string, string> = {
    d_to_r: "r",
    r_to_d: "d",
    d_to_or: "OR",
    or_to_d: "d",
    eta2_to_f: "f",
    r2_to_f2: "f\u00b2",
    means_to_d: "d",
    prop_to_d: "d",
  };

  const applyIsAvailable = $derived(() => {
    const out = CONV_OUTPUT[convType];
    if (!out || convValue === null) return false;
    return (
      APPLY_TARGETS[out]?.some((t) => t.types.includes(selectedType)) ?? false
    );
  });

  function applyConvToTest() {
    const out = CONV_OUTPUT[convType];
    if (!out || convValue === null) return;
    const t = APPLY_TARGETS[out]?.find((x) => x.types.includes(selectedType));
    if (!t) return;
    const paramName = t.param(selectedType);
    const applied = t.transform(convValue, selectedType);
    values[paramName] = applied;
    result = null;
    run();
    convResult = `Applied ${out} = ${applied.toFixed(4)} to ${selectedType}.${paramName}`;
  }

  const allBlocks = $derived((result?.blocks ?? []) as any[]);

  const resultFormula = $derived(
    allBlocks.filter(
      (b: any) => b.type === "text" && String(b.content ?? "").includes("**Formula:**"),
    ),
  );

  const resultLeft = $derived(
    allBlocks.filter(
      (b: any) =>
        b.type !== "figure" &&
        !(b.type === "text" && String(b.content ?? "").includes("**Formula:**")),
    ),
  );
  const resultRight = $derived(
    allBlocks.filter((b: any) => b.type === "figure"),
  );

  const SECTION_CLASSES = [
    "sec-blue",
    "sec-teal",
    "sec-violet",
    "sec-amber",
    "sec-indigo",
    "sec-slate",
  ];

  function sectionClass(block: any, i: number): string {
    const c = String(block.content ?? "").toLowerCase();
    if (c.includes("budget") || c.includes("cost")) return "sec-teal";
    if (c.includes("interpret")) return "sec-violet";
    if (c.includes("reference")) return "sec-slate";
    if (c.includes("protocol") || c.includes("justif")) return "sec-indigo";
    if (c.includes("minimum detectable") || c.includes("mde")) return "sec-amber";
    return SECTION_CLASSES[i % SECTION_CLASSES.length];
  }
</script>

<h2>Power & Sample Size Calculator</h2>
<p class="hint">
  Compute a priori, post-hoc, sensitivity, criterion, and compromise power
  analyses for 28 statistical tests. Includes power curves, distribution plots,
  and sensitivity tables.
</p>

{#if error}
  <div class="callout error">{error}</div>
{/if}

{#if !spec}
  <div class="callout">Loading calculator spec…</div>
{:else}
  <div class="calc-grid">
    <div class="card type-panel">
      <h3>Test Type</h3>
      <div class="type-list">
        {#each Object.entries(spec.types) as [tid, tdef] (tid)}
          <button
            class="type-btn"
            class:active={selectedType === tid}
            onclick={() => selectType(tid)}
          >
            {(tdef as any).label}
          </button>
        {/each}
      </div>
    </div>

    <div class="right-split">
      <div class="card form-panel">
      {#if typeDef}
        <h3>{typeDef.label}</h3>

        <label for="calc-mode">Analysis Mode</label>
        <select
          id="calc-mode"
          onchange={(e) => selectMode((e.target as HTMLSelectElement).value)}
          value={selectedMode}
        >
          {#each Object.entries(spec.modes) as [mid, mlabel] (mid)}
            <option value={mid}>{mlabel}</option>
          {/each}
        </select>

        <div class="solve-for">
          Solving for: <strong>{solvedLabel()}</strong>
        </div>

        {#each visibleParams() as p (p.name)}
          <label for="calc-{p.name}">{p.label}</label>
          {#if p.kind === "select"}
            <select
              id="calc-{p.name}"
              bind:value={values[p.name]}
              onchange={autoRun}
            >
              {#each p.options as opt}
                <option value={opt.value}>{opt.label}</option>
              {/each}
            </select>
          {:else if p.name === "alpha" || p.name === "power"}
            <div class="slider-row">
              <input
                id="calc-{p.name}"
                type="range"
                bind:value={values[p.name]}
                min={p.min}
                max={p.max}
                step={p.step}
                oninput={autoRun}
              />
              <span class="slider-val"
                >{values[p.name]?.toFixed?.(3) ?? values[p.name]}</span
              >
            </div>
          {:else}
            <input
              id="calc-{p.name}"
              type="number"
              bind:value={values[p.name]}
              min={p.min}
              max={p.max}
              step={p.step}
              onchange={autoRun}
            />
          {/if}
          {#if p.help}
            <p class="param-help">{p.help}</p>
          {/if}
        {/each}

        <button class="calc-btn" onclick={run} disabled={loading}>
          {loading ? "Computing…" : "Calculate"}
        </button>
      {/if}
      </div>

      <div class="card form-panel col-right">
        <h3>Study Adjustments</h3>
        <p class="hint" style="margin-top:4px">
          Attrition, multiple-testing correction, and budget / feasibility
          estimates.
        </p>
        {#each adjustParams() as p (p.name)}
          <label for="adj-{p.name}">{p.label}</label>
          {#if p.kind === "select"}
            <select
              id="adj-{p.name}"
              value={adjustValues[p.name] ?? p.default}
              onchange={(e) =>
                commitAdjustSelect(
                  p.name,
                  (e.currentTarget as HTMLSelectElement).value,
                )}
            >
              {#each p.options as opt}
                <option value={opt.value}>{opt.label}</option>
              {/each}
            </select>
          {:else}
            <input
              id="adj-{p.name}"
              type="number"
              value={adjustValues[p.name] ?? p.default}
              min={p.min}
              max={p.max}
              step={p.step}
              onchange={(e) =>
                commitAdjustNumber(
                  p.name,
                  (e.currentTarget as HTMLInputElement).value,
                )}
            />
          {/if}
          {#if p.help}
            <p class="param-help">{p.help}</p>
          {/if}
        {/each}

        <hr class="split-hr" />

        <h3>Effect Size Converter</h3>
        <label for="conv-type">Conversion</label>
        <select id="conv-type" onchange={(e) => selectConv((e.target as HTMLSelectElement).value)}>
          {#each CONVERSIONS as c (c.id)}
            <option value={c.id}>{c.label}</option>
          {/each}
        </select>

        {#each (CONVERSIONS.find((c) => c.id === convType)?.fields ?? []) as [name, label] (name)}
          <label for="conv-{name}">{label}</label>
          <input
            id="conv-{name}"
            type="number"
            bind:value={convParams[name]}
            step="0.01"
          />
        {/each}

        <button class="calc-btn" onclick={runConvert} disabled={loading}>
          Convert
        </button>

        {#if applyIsAvailable}
          <button
            class="calc-btn apply-btn"
            onclick={applyConvToTest}
            disabled={loading}
          >
            Apply to current test
          </button>
        {/if}

        {#if convError}
          <div class="callout error">{convError}</div>
        {/if}
        {#if convResult}
          <div class="callout success">Result: {convResult}</div>
        {/if}
      </div>
    </div>
  </div>

  {#if result}
    <div class="result-panel">
      <h3>Results</h3>
      {#each resultFormula as block (block)}
        <div class="formula-hero"><RichText text={block.content} /></div>
      {/each}
      <div class="result-split">
        <div class="result-col">
          {#each resultLeft as block, i (block)}
            {#if block.type === "text"}
              <div class="sec {sectionClass(block, i)}"><RichText text={block.content} /></div>
            {:else if block.type === "table"}
              <div class="table-wrap">
                <table>
                  <thead>
                    <tr>
                      {#each block.columns as col}
                        <th>{col.name}</th>
                      {/each}
                    </tr>
                  </thead>
                  <tbody>
                    {#each block.data as row}
                      <tr>
                        {#each row as cell}
                          <td>{cell}</td>
                        {/each}
                      </tr>
                    {/each}
                  </tbody>
                </table>
                {#if block.footnote}
                  <p class="table-footnote">{block.footnote}</p>
                {/if}
              </div>
            {:else if block.type === "info"}
              <div class="callout info"><RichText text={block.content} /></div>
            {:else if block.type === "success"}
              <div class="callout success"><RichText text={block.content} /></div>
            {:else if block.type === "warning"}
              <div class="callout warning"><RichText text={block.content} /></div>
            {:else if block.type === "error"}
              <div class="callout error"><RichText text={block.content} /></div>
            {/if}
          {/each}
        </div>
        <div class="result-col">
          {#each resultRight as block (block)}
            <FigureBlock {block} bare />
          {/each}
        </div>
      </div>
    </div>
  {/if}
{/if}

<style>
  .calc-grid {
    display: grid;
    grid-template-columns: 220px 1fr;
    gap: 18px;
    align-items: start;
    margin-top: 14px;
  }

  .right-split {
    display: grid;
    grid-template-columns: 1.08fr 0.92fr;
    gap: 18px;
    align-items: start;
  }

  .split-hr {
    margin: 18px 0;
    border: none;
    border-top: 1px solid var(--border-soft);
  }

  .result-split {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 18px;
    align-items: start;
  }

  .formula-hero {
    padding: 12px 14px;
    margin-bottom: 16px;
    border: 1px solid var(--border);
    border-radius: 10px;
    background: linear-gradient(180deg, rgba(77, 163, 255, 0.06), rgba(77, 163, 255, 0.02));
  }

  .formula-hero :global(.latex-block) {
    margin: 0;
    padding: 0;
    text-align: center;
    font-size: 1.05em;
  }

  .formula-hero :global(.latex-block .latex-expand) {
    display: none;
  }

  .form-panel.col-right {
    max-height: none;
    overflow: visible;
  }

  @media (max-width: 1100px) {
    .right-split,
    .result-split {
      grid-template-columns: 1fr;
    }
  }

  .type-panel {
    max-height: 70vh;
    overflow-y: auto;
  }

  .type-list {
    display: flex;
    flex-direction: column;
    gap: 2px;
    margin-top: 8px;
  }

  .type-btn {
    background: transparent;
    text-align: left;
    border-radius: var(--radius);
    padding: 7px 10px;
    color: var(--muted);
    font-size: 13px;
    font-weight: 500;
  }

  .type-btn.active {
    background: rgba(255, 75, 75, 0.15);
    color: var(--text);
  }

  .type-btn:hover {
    background: rgba(255, 255, 255, 0.05);
  }

  .form-panel {
    max-height: 70vh;
    overflow-y: auto;
  }

  .form-panel label {
    display: block;
    font-size: 12px;
    color: var(--muted);
    margin: 10px 0 3px;
    text-transform: uppercase;
    letter-spacing: 0.03em;
  }

  .form-panel select,
  .form-panel input {
    width: 100%;
    box-sizing: border-box;
  }

  .solve-for {
    margin: 10px 0;
    padding: 6px 10px;
    border-radius: var(--radius);
    background: rgba(255, 200, 60, 0.12);
    font-size: 13px;
    color: var(--text);
  }

  .calc-btn {
    margin-top: 16px;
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

  .result-panel {
    margin-top: 18px;
  }

  .result-panel h3 {
    margin: 0 0 12px;
  }

  .sec {
    position: relative;
    margin-bottom: 14px;
    padding: 14px 16px 14px 18px;
    border-radius: 10px;
    border: 1px solid transparent;
    border-left: 4px solid var(--border);
    font-size: 15px;
    line-height: 1.55;
    color: var(--text);
  }

  .sec :global(p) {
    margin: 0 0 8px;
  }

  .sec :global(p:last-child) {
    margin-bottom: 0;
  }

  .sec-blue {
    background: linear-gradient(180deg, rgba(77, 163, 255, 0.10), rgba(77, 163, 255, 0.04));
    border-left-color: #4da3ff;
  }

  .sec-teal {
    background: linear-gradient(180deg, rgba(33, 195, 84, 0.10), rgba(33, 195, 84, 0.04));
    border-left-color: #21c354;
  }

  .sec-violet {
    background: linear-gradient(180deg, rgba(180, 140, 255, 0.12), rgba(180, 140, 255, 0.04));
    border-left-color: #b48cff;
  }

  .sec-amber {
    background: linear-gradient(180deg, rgba(255, 164, 33, 0.10), rgba(255, 164, 33, 0.04));
    border-left-color: #ffa421;
  }

  .sec-indigo {
    background: linear-gradient(180deg, rgba(120, 132, 255, 0.10), rgba(120, 132, 255, 0.04));
    border-left-color: #7a84ff;
  }

  .sec-slate {
    background: linear-gradient(180deg, rgba(163, 168, 184, 0.10), rgba(163, 168, 184, 0.04));
    border-left-color: #8a91a3;
  }

  .table-wrap {
    overflow-x: auto;
    margin-bottom: 16px;
  }

  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 14px;
  }

  th {
    text-align: left;
    padding: 6px 10px;
    border-bottom: 2px solid var(--border-soft);
    font-weight: 600;
    color: var(--muted);
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }

  td {
    padding: 5px 10px;
    border-bottom: 1px solid var(--border-soft);
    color: var(--text);
  }

  .table-footnote {
    margin: 6px 0 14px;
    font-size: 12px;
    color: var(--muted);
    font-style: italic;
  }

  h3 {
    margin: 0;
    font-size: 16px;
    color: var(--amber);
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }

  .hint {
    color: var(--muted);
    font-size: 14px;
    margin-top: 4px;
  }

  .param-help {
    margin: 2px 0 0;
    font-size: 11.5px;
    line-height: 1.4;
    color: var(--muted);
    font-style: italic;
  }

  .apply-btn {
    margin-top: 8px;
    background: rgba(0, 191, 255, 0.15);
    border: 1px solid rgba(0, 191, 255, 0.35);
    color: var(--text);
  }

  .apply-btn:hover {
    background: rgba(0, 191, 255, 0.25);
  }
</style>
