<script lang="ts">
  import { saveBlob } from "../download";
  import { onDestroy, onMount } from "svelte";
  import {
    getCalculatorSpec,
    calculate,
    convertEffectSize,
    getVariables,
    observedEffect,
  } from "../api";
  import type { Result, Block, RunEntry, VariableInfo } from "../types";
  import { activeDatasetId, currentPage, runs } from "../stores";
  import FigureBlock from "./FigureBlock.svelte";
  import StepByStepPanel from "./StepByStepPanel.svelte";
  import InlineText from "./InlineText.svelte";
  import RichText from "./RichText.svelte";
  import AddToReportButton from "./AddToReportButton.svelte";
  import { calculatorBlocks } from "../report/pageBlocks";

  let spec = $state<any>(null);
  let error = $state("");
  let fieldErrors = $state<Record<string, string>>({});
  let loading = $state(false);

  let selectedType = $state("");
  let selectedMode = $state("A Priori");
  let values = $state<Record<string, any>>({});
  let result = $state<Result | null>(null);
  let runSeq = 0;
  let activeController: AbortController | null = null;
  let autoTimer: ReturnType<typeof setTimeout> | null = null;

  let convType = $state("d_to_r");
  let convParams = $state<Record<string, number>>({});
  let convResult = $state("");
  let convError = $state("");
  let convValue = $state<number | null>(null);

  interface SavedScenario {
    id: string;
    label: string;
    ts: number;
    type: string;
    mode: string;
    values: Record<string, any>;
    summary: { n?: number; power?: number | null; alpha?: number; confidence?: number | null; status?: string };
  }

  const SCENARIO_KEY = "statsdesk.powerScenarios";
  let scenarios = $state<SavedScenario[]>([]);
  let compareId = $state<string | null>(null);
  let scenarioMessage = $state("");

  let observedOpen = $state(false);
  let observedVars = $state<VariableInfo[]>([]);
  let observedDv = $state("");
  let observedGroup = $state("");
  let observedBusy = $state(false);
  let observedError = $state("");

  const ADJUST_IDS = [
    "dropout_rate",
    "mc_method",
    "num_tests",
    "cost_ratio",
    "cost_per_participant",
    "recruitment_rate",
  ];
  let adjustValues = $state<Record<string, any>>({});

  const CONVERSIONS: {
    id: string;
    label: string;
    fields: [string, string][];
  }[] = [
    { id: "d_to_r", label: "Cohen's d → r", fields: [["d", "d"]] },
    { id: "r_to_d", label: "r → Cohen's d", fields: [["r", "r"]] },
    { id: "d_to_or", label: "Cohen's d → Odds ratio", fields: [["d", "d"]] },
    { id: "or_to_d", label: "Odds ratio → Cohen's d", fields: [["or", "OR"]] },
    { id: "eta2_to_f", label: "η² → Cohen's f", fields: [["eta2", "η²"]] },
    { id: "f_to_eta2", label: "Cohen's f → η²", fields: [["f", "f"]] },
    { id: "r2_to_f2", label: "R² → f²", fields: [["r2", "R²"]] },
    { id: "f2_to_r2", label: "f² → R²", fields: [["f2", "f²"]] },
    {
      id: "means_to_d",
      label: "Means & SD → Cohen's d",
      fields: [
        ["m1", "Mean 1"],
        ["m2", "Mean 2"],
        ["sd", "Pooled SD"],
      ],
    },
    {
      id: "prop_to_d",
      label: "Proportions → Cohen's h",
      fields: [
        ["p1", "p₁"],
        ["p2", "p₂"],
      ],
    },
    {
      id: "rd_to_d",
      label: "Risk difference → Cohen's d",
      fields: [
        ["rd", "Risk difference"],
        ["p0", "Baseline risk"],
      ],
    },
    {
      id: "d_to_rd",
      label: "Cohen's d → Risk difference",
      fields: [
        ["d", "Cohen's d"],
        ["p0", "Baseline risk"],
      ],
    },
    {
      id: "or_to_rd",
      label: "Odds ratio → Risk difference",
      fields: [
        ["or", "OR"],
        ["p0", "Baseline risk"],
      ],
    },
    {
      id: "rd_to_or",
      label: "Risk difference → Odds ratio",
      fields: [
        ["rd", "Risk difference"],
        ["p0", "Baseline risk"],
      ],
    },
    {
      id: "or_to_rr",
      label: "Odds ratio → Risk ratio",
      fields: [
        ["or", "OR"],
        ["p0", "Baseline risk"],
      ],
    },
    {
      id: "rr_to_or",
      label: "Risk ratio → Odds ratio",
      fields: [
        ["rr", "RR"],
        ["p0", "Baseline risk"],
      ],
    },
    {
      id: "rr_to_rd",
      label: "Risk ratio → Risk difference",
      fields: [
        ["rr", "RR"],
        ["p0", "Baseline risk"],
      ],
    },
    {
      id: "rd_to_rr",
      label: "Risk difference → Risk ratio",
      fields: [
        ["rd", "Risk difference"],
        ["p0", "Baseline risk"],
      ],
    },
    {
      id: "rr_to_d",
      label: "Risk ratio → Cohen's d",
      fields: [
        ["rr", "RR"],
        ["p0", "Baseline risk"],
      ],
    },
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
      try {
        const raw = localStorage.getItem(SCENARIO_KEY);
        if (raw) scenarios = JSON.parse(raw) as SavedScenario[];
      } catch {
        scenarios = [];
      }
    } catch (e) {
      error = String(e);
    }
  });

  const typeDef = $derived(spec?.types?.[selectedType] ?? null);

  const availableModes = $derived(() => {
    if (!typeDef) return [];
    const allowed = typeDef.modes ?? Object.keys(spec?.modes ?? {});
    return Object.entries(spec?.modes ?? {}).filter(([mid]) =>
      allowed.includes(mid),
    );
  });

  const modeSolveFor = $derived.by(() => {
    let solved = typeDef?.solve_for?.[selectedMode] ?? "n_total";
    if (selectedType === "twoway_anova" && selectedMode === "Sensitivity") {
      solved =
        values.focus === "B"
          ? "f_b"
          : values.focus === "AB"
            ? "f_ab"
            : "f_a";
    }
    return solved;
  });

  const visibleParams = $derived(() => {
    if (!typeDef) return [];
    return typeDef.params.filter((p: any) => {
      if (p.name === modeSolveFor || p.name === "mode" || p.name === "type")
        return false;
      if (p.when) {
        for (const [dep, want] of Object.entries(p.when)) {
          const vals = Array.isArray(want) ? want : [want];
          if (!vals.includes(values[dep])) return false;
        }
      }
      return true;
    });
  });

  const solvedLabel = $derived(() => {
    if (!typeDef) return "";
    const p = typeDef.params.find((pp: any) => pp.name === modeSolveFor);
    if (p?.label) return p.label;
    return modeSolveFor === "n_total" ? "Total sample size (N)" : modeSolveFor;
  });

  function initValues() {
    const def = spec?.types?.[selectedType];
    if (!def) return;
    const newVals: Record<string, any> = {};
    for (const p of def.params) {
      newVals[p.name] = values[p.name] ?? p.default;
    }
    newVals["type"] = selectedType;
    newVals["mode"] = selectedMode;
    values = newVals;
  }

  function clearAutoTimer() {
    if (autoTimer !== null) {
      clearTimeout(autoTimer);
      autoTimer = null;
    }
  }

  function stopActiveRun() {
    clearAutoTimer();
    runSeq++;
    activeController?.abort();
    activeController = null;
    loading = false;
  }

  onDestroy(clearAutoTimer);

  function selectType(tid: string) {
    stopActiveRun();
    selectedType = tid;
    result = null;
    const modes: string[] = spec?.types?.[tid]?.modes ?? [];
    if (modes.length && !modes.includes(selectedMode)) {
      selectedMode = modes[0];
    }
    initValues();
  }

  function selectMode(mode: string) {
    stopActiveRun();
    selectedMode = mode;
    values["mode"] = mode;
    result = null;
  }

  function clearFieldError(name: string) {
    if (!(name in fieldErrors)) return;
    const next = { ...fieldErrors };
    delete next[name];
    fieldErrors = next;
  }

  function validateForm(): boolean {
    const next: Record<string, string> = {};
    const shown = new Set(visibleParams().map((p: any) => p.name));
    const num = (name: string) => {
      const value = values[name];
      return value === "" || value === null || value === undefined
        ? Number.NaN
        : Number(value);
    };
    const add = (name: string, message: string) => {
      if (shown.has(name)) next[name] = message;
    };

    for (const p of visibleParams()) {
      if (p.kind !== "number") continue;
      const value = num(p.name);
      if (!Number.isFinite(value)) {
        next[p.name] = "Enter a number.";
      } else if (p.min !== undefined && value < p.min) {
        next[p.name] = `Must be at least ${p.min}.`;
      } else if (p.max !== undefined && value > p.max) {
        next[p.name] = `Must be at most ${p.max}.`;
      }
    }

    if (values.prop_null !== undefined && values.prop_alt !== undefined &&
        num("prop_null") === num("prop_alt")) {
      add("prop_alt", "Alternative proportion must differ from the null proportion.");
    }
    if (values.prop1 !== undefined && values.prop2 !== undefined &&
        num("prop1") === num("prop2")) {
      add("prop2", "The two proportions must differ.");
    }
    if (values.p1 !== undefined && values.p2 !== undefined &&
        num("p1") === num("p2")) {
      add("p2", "The two proportions must differ.");
    }
    if (values.p0 !== undefined && values.p1 !== undefined &&
        num("p0") === num("p1")) {
      add("p1", "Alternative proportion must differ from the null proportion.");
    }
    if (values.kappa !== undefined && values.null_kappa !== undefined &&
        num("kappa") <= num("null_kappa")) {
      add("kappa", "Expected kappa must exceed the null kappa.");
    }
    if (values.auc !== undefined && values.null_auc !== undefined &&
        num("auc") <= num("null_auc")) {
      add("auc", "Expected AUC must exceed the null AUC.");
    }
    if (values.margin !== undefined && values.expected_diff !== undefined &&
        num("margin") <= Math.abs(num("expected_diff"))) {
      add("margin", "The equivalence margin must exceed the expected difference.");
    }

    fieldErrors = next;
    return Object.keys(next).length === 0;
  }

  async function run() {
    if (!selectedType) return;
    if (!validateForm()) {
      error = "Fix the highlighted fields before calculating.";
      return;
    }
    activeController?.abort();
    const controller = new AbortController();
    activeController = controller;
    const seq = ++runSeq;
    loading = true;
    error = "";
    try {
      values["type"] = selectedType;
      values["mode"] = selectedMode;
      applyAdjustToRun();
      const next = await calculate("power", values, controller.signal);
      if (seq !== runSeq) return; // a newer request superseded this one
      result = next;
    } catch (e) {
      if ((e as Error)?.name === "AbortError") return;
      if (seq === runSeq) error = String(e);
    } finally {
      if (seq === runSeq) {
        loading = false;
        activeController = null;
      }
    }
  }

  function cancelRun() {
    stopActiveRun();
    error = "";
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
    if (!selectedType) return;
    clearAutoTimer();
    autoTimer = setTimeout(() => {
      autoTimer = null;
      run();
    }, 350);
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

  const commonParams = $derived((spec?.common as any[]) ?? []);

  const adjustParams = $derived(() => {
    if (!typeDef) return [];
    const typeNames = new Set(typeDef.params.map((p: any) => p.name));
    return commonParams.filter(
      (p: any) =>
        ADJUST_IDS.includes(p.name) &&
        !["alpha", "power", "alternative"].includes(p.name) &&
        !(p.name === "dropout_rate" && typeNames.has("dropout_rate")) &&
        !(p.name === "cost_ratio" && selectedMode !== "Compromise") &&
        !(["mc_method", "num_tests"].includes(p.name) &&
          ["precision", "pilot", "simulation", "survey"].includes(selectedType)) &&
        !(p.name === "dropout_rate" && selectedType === "survey"),
    );
  });

  function initAdjustValues() {
    const next: Record<string, any> = {};
    for (const p of commonParams) {
      if (ADJUST_IDS.includes(p.name))
        next[p.name] = adjustValues[p.name] ?? p.default;
    }
    adjustValues = next;
  }

  function applyAdjustToRun() {
    const shown = new Set(adjustParams().map((p: any) => p.name));
    for (const pid of ADJUST_IDS) {
      if (shown.has(pid) && adjustValues[pid] !== undefined)
        values[pid] = adjustValues[pid];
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
    {
      types: string[];
      param: (t: string) => string;
      transform: (v: number, t: string) => number;
    }[]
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
    r: [
      {
        types: ["correlation"],
        param: () => "effect_size",
        transform: (v) => v,
      },
    ],
    f: [
      {
        types: ["anova", "rm_anova", "kruskal"],
        param: () => "effect_size",
        transform: (v) => v,
      },
      {
        types: ["twoway_anova"],
        param: (t) =>
          values["focus"] === "B"
            ? "f_b"
            : values["focus"] === "AB"
              ? "f_ab"
              : "f_a",
        transform: (v) => v,
      },
    ],
    "f\u00b2": [
      {
        types: ["regression"],
        param: () => "effect_size",
        transform: (v) => v,
      },
    ],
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
    prop_to_d: "h",
  };

  const applyIsAvailable = $derived.by(() => {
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

  let copied = $state(false);

  const protocolText = $derived.by(() => {
    const block = allBlocks.find(
      (b: any) =>
        b.type === "text" &&
        String(b.content ?? "").includes("**Sample Size Justification**"),
    );
    return block ? String(block.content ?? "") : "";
  });

  async function copyProtocol() {
    if (!protocolText) return;
    try {
      await navigator.clipboard.writeText(protocolText);
      copied = true;
      setTimeout(() => (copied = false), 1600);
    } catch {
      copied = false;
    }
  }

  function exportSummaryCsv() {
    const tableBlock =
      allBlocks.find(
        (b: any) => b.type === "table" && b.title === "Summary",
      ) ?? allBlocks.find((b: any) => b.type === "table");
    if (!tableBlock) return;
    const escape = (value: unknown) =>
      `"${String(value ?? "").replaceAll('"', '""')}"`;
    const lines = [
      tableBlock.columns.map((c: any) => escape(c.name)).join(","),
      ...tableBlock.data.map((row: any[]) => row.map(escape).join(",")),
    ];
    const blob = new Blob([lines.join("\r\n")], {
      type: "text/csv;charset=utf-8",
    });
    saveBlob(blob, `power-${selectedType}-${selectedMode.replaceAll(" ", "-")}.csv`)
      .catch((e) => console.error("CSV export failed", e));
  }

  const resultSummary = $derived.by(() => {
    const meta = (result as any)?.meta;
    if (!meta) return null;
    return {
      n: meta.sample?.n_total,
      // margin-of-error calculators (Precision, Survey) have no power; confidence applies
      power: meta.has_power === false ? null : meta.achieved_power,
      alpha: meta.has_power === false ? null : meta.alpha,
      confidence: meta.has_power === false ? meta.confidence : null,
      status: meta.status,
    };
  });

  function persistScenarios() {
    try {
      localStorage.setItem(SCENARIO_KEY, JSON.stringify(scenarios));
    } catch {
      scenarioMessage = "This browser cannot persist saved scenarios.";
    }
  }

  function saveScenario() {
    if (!resultSummary || !typeDef) return;
    const scenario: SavedScenario = {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      label: `${typeDef.label} · ${selectedMode}`,
      ts: Date.now(),
      type: selectedType,
      mode: selectedMode,
      values: { ...$state.snapshot(values), type: selectedType, mode: selectedMode },
      summary: resultSummary,
    };
    scenarios = [scenario, ...scenarios].slice(0, 20);
    persistScenarios();
    compareId = scenario.id;
    scenarioMessage = "Scenario saved in this browser.";
  }

  function loadScenario(scenario: SavedScenario) {
    stopActiveRun();
    selectedType = scenario.type;
    selectedMode = scenario.mode;
    result = null;
    error = "";
    values = { ...scenario.values, type: scenario.type, mode: scenario.mode };
    setTimeout(() => run(), 0);
  }

  function removeScenario(id: string) {
    scenarios = scenarios.filter((s) => s.id !== id);
    if (compareId === id) compareId = null;
    persistScenarios();
  }

  const comparedScenario = $derived.by(() =>
    scenarios.find((s) => s.id === compareId) ?? null,
  );

  const scenarioDiff = $derived.by(() => {
    if (!comparedScenario || !resultSummary) return [];
    const a = comparedScenario.summary;
    const b = resultSummary;
    const rows = [
      ["N", a.n, b.n],
      ["Power", a.power, b.power],
      ["Alpha", a.alpha, b.alpha],
      ["Confidence", a.confidence ?? null, b.confidence ?? null],
      ["Status", a.status, b.status],
    ];
    return rows.filter(([, left, right]) => left !== right);
  });

  function sendToOutput() {
    if (!result) return;
    const entry: RunEntry = {
      id: `power-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      ts: Date.now(),
      title: `${typeDef?.label ?? selectedType} — ${selectedMode}`,
      datasetId: $activeDatasetId ?? "",
      testId: `power:${selectedType}`,
      params: { ...$state.snapshot(values), type: selectedType, mode: selectedMode },
      result: $state.snapshot(result) as typeof result,
    };
    runs.update((list) => [entry, ...list]);
    currentPage.set("output");
  }

  function exportAllCsv() {
    if (!allBlocks.length) return;
    const escape = (value: unknown) =>
      `"${String(value ?? "").replaceAll('"', '""')}"`;
    const lines: string[] = [];
    for (const block of allBlocks) {
      if (block.type !== "table") continue;
      lines.push(escape(block.title ?? "Table"));
      lines.push(block.columns.map((c: any) => escape(c.name)).join(","));
      for (const row of block.data) {
        lines.push(row.map(escape).join(","));
      }
      lines.push("");
    }
    const blob = new Blob([lines.join("\r\n")], {
      type: "text/csv;charset=utf-8",
    });
    saveBlob(blob, `power-${selectedType}-${selectedMode.replaceAll(" ", "-")}-all.csv`)
      .catch((e) => console.error("CSV export failed", e));
  }

  function printResult() {
    window.print();
  }

  function numeric(value: unknown): number | null {
    if (typeof value === "number" && Number.isFinite(value)) return value;
    const match = String(value ?? "").match(/-?\d+(?:\.\d+)?/);
    if (!match) return null;
    const parsed = Number(match[0]);
    return Number.isFinite(parsed) ? parsed : null;
  }

  function observedScale(label: string): string | null {
    const text = label.toLowerCase().replaceAll("’", "'");
    if (text.includes("cohen's d") || text.includes("hedges")) return "d";
    if (text.includes("cohen's f")) return "f";
    if (text.includes("eta") && text.includes("²")) return "eta2";
    if (text.includes("odds ratio") || text.trim() === "or") return "OR";
    if (text.includes("hazard ratio") || text.trim() === "hr") return "HR";
    if (text.includes("auc") || text.includes("c-statistic")) return "AUC";
    if (text.includes("kappa") || text.includes("κ")) return "kappa";
    if (text.includes("risk difference")) return "RD";
    if (text.trim() === "r" || text.includes("pearson r")) return "r";
    return null;
  }

  const observedCandidates = $derived.by(() => {
    const seen = new Set<string>();
    const found: {
      key: string;
      label: string;
      value: number;
      scale: string;
      source: string;
    }[] = [];
    for (const run of $runs) {
      if ($activeDatasetId && run.datasetId && run.datasetId !== $activeDatasetId)
        continue;
      for (const block of run.result?.blocks ?? []) {
        if (block.type !== "table") continue;
        for (const row of block.data ?? []) {
          const label = String(row?.[0] ?? "");
          const scale = observedScale(label);
          if (!scale) continue;
          const value = numeric(row?.[1]);
          if (value === null) continue;
          const key = `${scale}:${value}:${run.id}`;
          if (seen.has(key)) continue;
          seen.add(key);
          found.push({
            key,
            label: label || scale,
            value,
            scale,
            source: run.title,
          });
        }
      }
    }
    return found.slice(0, 8);
  });

  const observedNumericVars = $derived(
    observedVars.filter((v) => v.measure === "scale"),
  );
  const observedGroupVars = $derived(
    observedVars.filter((v) => v.measure !== "scale"),
  );

  async function openObservedForm() {
    observedError = "";
    if (!$activeDatasetId) {
      scenarioMessage = "Select a dataset on the Data page first.";
      return;
    }
    try {
      observedVars = await getVariables($activeDatasetId);
      observedDv =
        observedVars.find((v) => v.measure === "scale")?.name ?? "";
      observedGroup =
        observedVars.find((v) => v.measure !== "scale")?.name ?? "";
      observedOpen = true;
    } catch (e) {
      observedError = String(e);
    }
  }

  async function computeObserved() {
    if (!$activeDatasetId || !observedDv || !observedGroup) return;
    observedBusy = true;
    observedError = "";
    try {
      const effect = await observedEffect({
        dataset_id: $activeDatasetId,
        dv: observedDv,
        group: observedGroup,
        alpha: 0.05,
      });
      applyObserved({
        value: effect.value,
        scale: "d",
        label: `Cohen's d (${effect.group1} vs ${effect.group2})`,
      });
      scenarioMessage =
        `Observed ${effect.label} = ${effect.value.toFixed(3)} ` +
        `(95% CI ${effect.ci_low.toFixed(3)} to ${effect.ci_high.toFixed(3)}; ` +
        `n = ${effect.n1} vs ${effect.n2}).`;
      observedOpen = false;
    } catch (e) {
      observedError = String(e);
    } finally {
      observedBusy = false;
    }
  }

  function applyObserved(candidate: {
    value: number;
    scale: string;
    label: string;
  }) {
    const set = (name: string, value: number) => {
      values[name] = value;
    };
    let applied = false;
    const v = candidate.value;
    const scale = candidate.scale;
    if (
      ["one_mean", "paired", "two_means", "cluster_rct", "permutation_test"].includes(
        selectedType,
      )
    ) {
      if (scale === "d") {
        set("effect_size", Math.abs(v));
        applied = true;
      } else if (scale === "r" && Math.abs(v) < 1) {
        set("effect_size", 2 * Math.abs(v) / Math.sqrt(1 - v * v));
        applied = true;
      }
    } else if (selectedType === "correlation" && scale === "r") {
      set("effect_size", Math.abs(v));
      applied = true;
    } else if (selectedType === "logistic" && scale === "OR" && v > 0) {
      set("or", v);
      applied = true;
    } else if (["logrank", "cox", "rmst"].includes(selectedType) && scale === "HR" && v > 0) {
      set("hr", v);
      applied = true;
    } else if (selectedType === "parametric_survival" && scale === "HR" && v > 0) {
      set("hazard_ratio", v);
      applied = true;
    } else if (selectedType === "roc_auc" && scale === "AUC" && v > 0 && v < 1) {
      set("auc", v);
      applied = true;
    } else if (selectedType === "kappa" && scale === "kappa" && v > 0 && v < 1) {
      set("kappa", v);
      applied = true;
    } else if (["anova", "kruskal", "mixed_anova", "polynomial_regression"].includes(selectedType)) {
      if (scale === "f") {
        set("effect_size", Math.abs(v));
        applied = true;
      } else if (scale === "d" && selectedType === "anova") {
        set("effect_size", Math.abs(v) / 2);
        applied = true;
      } else if (scale === "eta2" && v > 0 && v < 1) {
        set("effect_size", Math.sqrt(v / (1 - v)));
        applied = true;
      }
    } else if (selectedType === "twoway_anova" && scale === "f") {
      const key = values.focus === "B" ? "f_b" : values.focus === "AB" ? "f_ab" : "f_a";
      set(key, Math.abs(v));
      applied = true;
    } else if (selectedType === "two_prop" && scale === "RD") {
      set("prop2", Math.max(0.001, Math.min(0.999, Number(values.prop1) + v)));
      applied = true;
    } else if (selectedType === "fisher" && scale === "RD") {
      set("p2", Math.max(0.001, Math.min(0.999, Number(values.p1) + v)));
      applied = true;
    } else if (selectedType === "one_prop" && scale === "RD") {
      set("prop_alt", Math.max(0.001, Math.min(0.999, Number(values.prop_null) + v)));
      applied = true;
    }
    if (!applied) {
      scenarioMessage = `Cannot apply ${candidate.label} (${scale}) to ${typeDef?.label ?? selectedType}.`;
      return;
    }
    result = null;
    scenarioMessage = `Applied ${candidate.label} = ${candidate.value.toFixed(4)} from “${candidate.source}”.`;
    autoRun();
  }

  const resultFormula = $derived(
    allBlocks.filter(
      (b: any) =>
        b.type === "text" && String(b.content ?? "").includes("**Formula:**"),
    ),
  );

  const resultLeft = $derived(
    allBlocks.filter(
      (b: any) =>
        b.type !== "figure" &&
        !(
          b.type === "text" && String(b.content ?? "").includes("**Formula:**")
        ),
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
    "sec-orange",
    "sec-pink",
    "sec-cyan",
    "sec-green",
  ];

  function sectionClass(block: any, i: number): string {
    const c = String(block.content ?? "").toLowerCase();
    if (c.includes("budget") || c.includes("cost")) return "sec-teal";
    if (c.includes("interpret")) return "sec-violet";
    if (c.includes("reference")) return "sec-slate";
    if (c.includes("protocol") || c.includes("justif")) return "sec-indigo";
    if (c.includes("minimum detectable") || c.includes("mde"))
      return "sec-amber";
    return SECTION_CLASSES[i % SECTION_CLASSES.length];
  }
</script>

<h2>Power & Sample Size Calculator</h2>
<p class="hint">
  Compute a priori, post-hoc, sensitivity, criterion, and compromise power
  analyses for 43 statistical tests. Includes power curves, distribution
  plots, exact options, and sensitivity tables.
</p>

<div class="verification-banner">
  <strong>Verify independently.</strong> Sample sizes and power values must be
  checked against a trusted reference before use in a protocol, grant, or
  clinical decision. Approximate calculators are labelled in their results.
</div>

{#if error}
  <div class="sec sec-error" role="alert">{error}</div>
{/if}

{#if !spec}
  <div class="sec sec-blue">Loading calculator spec…</div>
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
            <span>{(tdef as any).label}</span>
            {#if (tdef as any).validation !== "validated"}
              <span class="validation-badge {(tdef as any).validation}">
                {(tdef as any).validation === "approximate"
                  ? "Approx."
                  : (tdef as any).validation === "mixed"
                    ? "Exact option"
                    : "Heuristic"}
              </span>
            {/if}
          </button>
        {/each}
      </div>
    </div>

    <div class="calc-main">
    <div class="right-split">
      <div class="card form-panel">
        {#if typeDef}
          <h3>
            {typeDef.label}
            {#if (typeDef as any).validation}
              <span class="validation-badge {(typeDef as any).validation}">
                {(typeDef as any).validation === "validated"
                  ? "Validated"
                  : (typeDef as any).validation === "approximate"
                    ? "Approximate"
                    : (typeDef as any).validation === "mixed"
                      ? "Exact option available"
                      : "Heuristic"}
              </span>
            {/if}
          </h3>

          <label for="calc-mode">Analysis Mode</label>
          <select
            id="calc-mode"
            onchange={(e) => selectMode((e.target as HTMLSelectElement).value)}
            value={selectedMode}
          >
            {#each availableModes() as [mid, mlabel] (mid)}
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
            {:else if p.kind === "text"}
              <textarea
                id="calc-{p.name}"
                rows="5"
                spellcheck="false"
                placeholder={p.placeholder ?? ""}
                bind:value={values[p.name]}
                onchange={autoRun}
              ></textarea>
            {:else if p.name === "alpha" || p.name === "power"}
              <div class="slider-row">
                <input
                  id="calc-{p.name}"
                  type="range"
                  bind:value={values[p.name]}
                  min={p.min}
                  max={p.max}
                  step={p.step}
                  aria-invalid={fieldErrors[p.name] ? "true" : undefined}
                  oninput={() => clearFieldError(p.name)}
                  onchange={autoRun}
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
                aria-invalid={fieldErrors[p.name] ? "true" : undefined}
                oninput={() => clearFieldError(p.name)}
                onchange={autoRun}
              />
            {/if}
            {#if p.help}
              <p class="param-help"><RichText text={p.help} /></p>
            {/if}
            {#if fieldErrors[p.name]}
              <p class="param-error">{fieldErrors[p.name]}</p>
            {/if}
          {/each}

          <button class="calc-btn" onclick={run} disabled={loading}>
            {loading ? "Computing…" : "Calculate"}
          </button>
          {#if loading}
            <button class="calc-btn calc-cancel" onclick={cancelRun}>
              Cancel
            </button>
          {/if}

          <button class="ghost-btn observed-open" onclick={openObservedForm}>
            Observed effect from dataset…
          </button>
          {#if observedOpen}
            <div class="observed-form">
              <label for="observed-dv">Outcome</label>
              <select id="observed-dv" bind:value={observedDv}>
                {#each observedNumericVars as v (v.name)}
                  <option value={v.name}>{v.label || v.name}</option>
                {/each}
              </select>
              <label for="observed-group">Group</label>
              <select id="observed-group" bind:value={observedGroup}>
                {#each observedGroupVars as v (v.name)}
                  <option value={v.name}>{v.label || v.name}</option>
                {/each}
              </select>
              <button
                class="calc-btn"
                onclick={computeObserved}
                disabled={observedBusy || !observedDv || !observedGroup}
              >
                {observedBusy ? "Computing…" : "Use observed effect"}
              </button>
              {#if observedError}
                <p class="param-error">{observedError}</p>
              {/if}
            </div>
          {/if}

          {#if observedCandidates.length}
            <details class="observed-panel">
              <summary>Use observed effect ({observedCandidates.length})</summary>
              {#each observedCandidates as candidate (candidate.key)}
                <button
                  class="observed-row"
                  onclick={() => applyObserved(candidate)}
                >
                  <span>{candidate.label}</span>
                  <strong>{candidate.value.toFixed(4)}</strong>
                  <span class="muted">{candidate.scale}</span>
                </button>
              {/each}
              <p class="param-help">
                Found in recent analyses for the active dataset. Confirm the
                direction and scale before applying.
              </p>
            </details>
          {/if}
          {#if scenarioMessage}
            <p class="param-help">{scenarioMessage}</p>
          {/if}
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
            <p class="param-help"><RichText text={p.help} /></p>
          {/if}
        {/each}

        <hr class="split-hr" />

        <h3>Effect Size Converter</h3>
        <label for="conv-type">Conversion</label>
        <select
          id="conv-type"
          onchange={(e) => selectConv((e.target as HTMLSelectElement).value)}
        >
          {#each CONVERSIONS as c (c.id)}
            <option value={c.id}>{c.label}</option>
          {/each}
        </select>

        {#each CONVERSIONS.find((c) => c.id === convType)?.fields ?? [] as [name, label] (name)}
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
          <div class="sec sec-error">{convError}</div>
        {/if}
        {#if convResult}
          <div class="sec sec-teal">Result: {convResult}</div>
        {/if}
      </div>
    </div>
    {#if result}
      <div class="result-panel" aria-live="polite" aria-busy={loading}>
        <h3>Results</h3>
        {#if resultSummary}
          <div class="sticky-summary">
            <strong>{typeDef?.label ?? "Power result"}</strong>
            {#if resultSummary.n !== null && resultSummary.n !== undefined}
              <span>N = {renderValue(resultSummary.n)}</span>
            {/if}
            {#if resultSummary.power !== null && resultSummary.power !== undefined}
              <span>Power = {(resultSummary.power * 100).toFixed(1)}%</span>
            {/if}
            {#if resultSummary.confidence !== null && resultSummary.confidence !== undefined}
              <span>Confidence = {renderValue(resultSummary.confidence)}%</span>
            {/if}
            {#if resultSummary.alpha !== null && resultSummary.alpha !== undefined}
              <span>α = {renderValue(resultSummary.alpha)}</span>
            {/if}
            {#if resultSummary.status && resultSummary.status !== "ok"}
              <span class="summary-status">{resultSummary.status}</span>
            {/if}
            <div class="result-actions">
              {#if protocolText}
                <button class="ghost-btn" onclick={copyProtocol}>
                  {copied ? "Copied" : "Copy protocol"}
                </button>
              {/if}
              <button class="ghost-btn" onclick={exportSummaryCsv}>
                Summary CSV
              </button>
              <button class="ghost-btn" onclick={exportAllCsv}>
                All CSV
              </button>
              <button class="ghost-btn" onclick={printResult}>
                Print / PDF
              </button>
              <AddToReportButton
                disabled={!result}
                build={() => (result ? calculatorBlocks(result, typeDef?.label ?? selectedType, $state.snapshot(values), `power:${selectedType}`) : [])}
              />
              <button class="ghost-btn" onclick={sendToOutput}>
                Send to Output
              </button>
              <button class="ghost-btn" onclick={saveScenario}>
                Save scenario
              </button>
            </div>
          </div>
        {/if}
        {#if scenarios.length}
          <details class="scenario-panel">
            <summary>Saved scenarios ({scenarios.length})</summary>
            <div class="scenario-list">
              {#each scenarios as s (s.id)}
                <div class="scenario-row">
                  <button class="scenario-load" onclick={() => loadScenario(s)}>
                    {s.label}
                    <span class="muted">
                      N={s.summary.n ?? "—"} · power={s.summary.power != null
                        ? (s.summary.power * 100).toFixed(1) + "%"
                        : "—"}
                    </span>
                  </button>
                  <button
                    class="ghost-btn"
                    class:active={compareId === s.id}
                    onclick={() => (compareId = compareId === s.id ? null : s.id)}
                  >
                    Compare
                  </button>
                  <button class="ghost-btn" onclick={() => removeScenario(s.id)}>
                    Remove
                  </button>
                </div>
              {/each}
            </div>
            {#if comparedScenario}
              <div class="scenario-diff">
                <strong>Current vs {comparedScenario.label}</strong>
                {#if scenarioDiff.length}
                  {#each scenarioDiff as [label, oldValue, newValue] (label)}
                    <span>{label}: {oldValue ?? "—"} → {newValue ?? "—"}</span>
                  {/each}
                {:else}
                  <span>No summary differences.</span>
                {/if}
              </div>
            {/if}
            {#if scenarioMessage}<p class="param-help">{scenarioMessage}</p>{/if}
          </details>
        {/if}
        {#each resultFormula as block (block)}
          <div class="formula-hero"><RichText text={block.content} /></div>
        {/each}
        {#if result?.steps?.length}
          <StepByStepPanel steps={result.steps} />
        {/if}
        <div class="result-split">
          <div class="result-col">
            {#each resultLeft as block, i (block)}
              {#if block.type === "text"}
                <div class="sec {sectionClass(block, i)}">
                  <RichText text={block.content} />
                </div>
              {:else if block.type === "table"}
                <div class="table-wrap">
                  {#if block.title}
                    <h4 class="table-title">{block.title}</h4>
                  {/if}
                  <table>
                    <thead>
                      <tr>
                        {#each block.columns as col}
                          <th><InlineText text={col.name} /></th>
                        {/each}
                      </tr>
                    </thead>
                    <tbody>
                      {#each block.data as row}
                        <tr>
                          {#each row as cell}
                            <td><InlineText text={cell} /></td>
                          {/each}
                        </tr>
                      {/each}
                    </tbody>
                  </table>
                  {#if block.footnote}
                    <p class="table-footnote">
                      <InlineText text={block.footnote} />
                    </p>
                  {/if}
                </div>
              {:else if block.type === "info"}
                <div class="sec sec-blue"><RichText text={block.content} /></div>
              {:else if block.type === "success"}
                <div class="sec sec-teal">
                  <RichText text={block.content} />
                </div>
              {:else if block.type === "warning"}
                <div class="sec sec-amber">
                  <RichText text={block.content} />
                </div>
              {:else if block.type === "error"}
                <div class="sec sec-error"><RichText text={block.content} /></div>
              {/if}
            {/each}
          </div>
          <div class="result-col">
            {#each resultRight as block (block)}
              <FigureBlock {block} bare reportSource={{ kind: "calculator", label: "Power curve" }} />
            {/each}
          </div>
        </div>
      </div>
    {/if}
    </div>
  </div>
{/if}

<style>
  .calc-grid {
    display: grid;
    grid-template-columns: 220px 1fr;
    gap: 18px;
    align-items: start;
    margin-top: 14px;
  }

  .calc-main {
    display: flex;
    flex-direction: column;
    gap: 16px;
    min-width: 0;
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

  .verification-banner {
    margin-top: 12px;
    padding: 10px 14px;
    border: 1px solid rgba(255, 180, 50, 0.45);
    border-radius: var(--radius);
    background: rgba(255, 180, 50, 0.10);
    color: var(--text);
    font-size: 13px;
    line-height: 1.5;
  }

  .table-title {
    margin: 0 0 6px;
    font-size: 13px;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: 0.04em;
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
    border: 1px solid rgba(200, 200, 255, 0.25);
    background: rgba(50, 50, 50, 0.05);
    border-radius: 10px;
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
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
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

  .validation-badge {
    display: inline-block;
    margin-left: 8px;
    padding: 1px 6px;
    border-radius: 999px;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.02em;
    vertical-align: middle;
    white-space: nowrap;
  }

  .validation-badge.validated {
    color: #7ee2a8;
    border: 1px solid rgba(80, 200, 120, 0.4);
    background: rgba(80, 200, 120, 0.1);
  }

  .validation-badge.approximate {
    color: #ffd27a;
    border: 1px solid rgba(255, 180, 50, 0.4);
    background: rgba(255, 180, 50, 0.1);
  }

  .validation-badge.mixed {
    color: #c7b3ff;
    border: 1px solid rgba(160, 120, 255, 0.4);
    background: rgba(160, 120, 255, 0.1);
  }

  .validation-badge.heuristic {
    color: #9cc7ff;
    border: 1px solid rgba(100, 160, 255, 0.4);
    background: rgba(100, 160, 255, 0.1);
  }

  .form-panel {
    max-height: none;
    overflow: visible;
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
  .form-panel input,
  .form-panel textarea {
    width: 100%;
    box-sizing: border-box;
  }

  .form-panel textarea {
    font: inherit;
    color: var(--text);
    background: rgba(38, 39, 48, 0.5);
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: var(--radius);
    padding: 6px 12px;
    resize: vertical;
  }

  .form-panel textarea:focus {
    outline: none;
    border-color: var(--accent);
    box-shadow: 0 0 0 1px var(--accent);
  }

  .form-panel textarea::placeholder {
    color: var(--muted);
    opacity: 0.7;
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

  .calc-cancel {
    margin-top: 6px;
    border-color: rgba(255, 120, 120, 0.5);
    color: #ffb4b4;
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

  .result-panel {
    margin-top: 18px;
  }

  .result-panel h3 {
    margin: 0 0 12px;
  }

  .sticky-summary {
    position: sticky;
    top: 8px;
    z-index: 20;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px 16px;
    margin: 0 0 14px;
    padding: 9px 14px;
    border: 1px solid rgba(0, 191, 255, 0.35);
    border-radius: var(--radius);
    background: rgba(12, 20, 32, 0.94);
    backdrop-filter: blur(8px);
    font-size: 12.5px;
  }

  .sticky-summary strong {
    color: var(--text);
  }

  .summary-status {
    color: #ffd27a;
    text-transform: capitalize;
  }

  .result-actions {
    display: flex;
    gap: 6px;
    margin-left: auto;
  }

  .ghost-btn {
    padding: 3px 8px;
    border: 1px solid var(--border-soft);
    border-radius: 6px;
    background: transparent;
    color: var(--muted);
    font-size: 11px;
    cursor: pointer;
  }

  .ghost-btn:hover {
    color: var(--text);
    border-color: var(--accent);
  }

  .ghost-btn.active {
    color: var(--text);
    border-color: var(--accent);
    background: rgba(0, 191, 255, 0.12);
  }

  .scenario-panel {
    margin: 0 0 14px;
    padding: 8px 12px;
    border: 1px solid var(--border-soft);
    border-radius: var(--radius);
    background: rgba(255, 255, 255, 0.02);
    font-size: 12px;
  }

  .scenario-panel summary {
    cursor: pointer;
    font-weight: 600;
  }

  .scenario-list {
    display: flex;
    flex-direction: column;
    gap: 6px;
    margin-top: 8px;
  }

  .observed-open {
    display: block;
    width: 100%;
    margin-top: 10px;
  }

  .observed-form {
    display: flex;
    flex-direction: column;
    gap: 4px;
    margin-top: 8px;
    padding: 8px 10px;
    border: 1px solid var(--border-soft);
    border-radius: var(--radius);
  }

  .observed-form select {
    margin-bottom: 4px;
  }

  .observed-panel {
    margin-top: 12px;
    padding: 8px 10px;
    border: 1px solid var(--border-soft);
    border-radius: var(--radius);
    font-size: 12px;
  }

  .observed-panel summary {
    cursor: pointer;
    font-weight: 600;
  }

  .observed-row {
    display: flex;
    align-items: center;
    gap: 8px;
    width: 100%;
    margin-top: 5px;
    padding: 4px 6px;
    border: 0;
    border-radius: 5px;
    background: transparent;
    color: var(--text);
    text-align: left;
    cursor: pointer;
  }

  .observed-row:hover {
    background: rgba(255, 255, 255, 0.05);
  }

  .observed-row span:first-child {
    flex: 1;
  }

  .scenario-row {
    display: flex;
    align-items: center;
    gap: 6px;
  }

  .scenario-load {
    flex: 1;
    display: flex;
    justify-content: space-between;
    gap: 10px;
    padding: 4px 6px;
    border: 0;
    background: transparent;
    color: var(--text);
    text-align: left;
    cursor: pointer;
  }

  .scenario-load:hover {
    background: rgba(255, 255, 255, 0.05);
    border-radius: 5px;
  }

  .scenario-diff {
    display: flex;
    flex-wrap: wrap;
    gap: 6px 14px;
    margin-top: 8px;
    padding-top: 8px;
    border-top: 1px solid var(--border-soft);
  }

  @media print {
    .type-panel,
    .form-panel,
    .verification-banner,
    .result-actions,
    .scenario-panel {
      display: none !important;
    }
    .calc-grid,
    .right-split,
    .result-split {
      display: block !important;
    }
    .result-panel {
      margin: 0;
    }
    .sticky-summary {
      position: static;
      background: transparent;
    }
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

  .param-error {
    margin: 3px 0 0;
    font-size: 11.5px;
    line-height: 1.4;
    color: #ffb4b4;
  }

  input[aria-invalid="true"] {
    border-color: rgba(255, 100, 100, 0.75);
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
