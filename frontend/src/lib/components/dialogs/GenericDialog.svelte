<script lang="ts">
  import ValidationBadge from "../ValidationBadge.svelte";
  import {
    cancelJob,
    getJob,
    getLevels,
    getMeta,
    getMrSets,
    previewPrep,
    summaryCompute,
    submitJob,
  } from "../../api";
  import type { PrepPreview } from "../../api";
  import { get } from "svelte/store";
  import { currentPage, finderContext, runs, openDatasetPicker, pendingParams } from "../../stores";
  import type {
    DatasetMeta,
    SpecField,
    TestInfo,
    TestSpec,
    VariableInfo,
  } from "../../types";
  import InlineText from "../InlineText.svelte";
  import VariableGroupsInput from "./VariableGroupsInput.svelte";
  import { validateGroups, type VariableGroup } from "../../variableGroups";
  import {
    NO_MR_SETS,
    defaultSets,
    fieldHidden,
    mrSetIssue,
    unmetRequirement,
  } from "../../runRequirements";
  import type { MrSet } from "../../mrSets";
  import {
    missingColumnsMessage,
    missingLevelsMessage,
    restoreParams,
    savesToDataset,
  } from "../../extraAnalyses";
  import { summarySpecFor } from "../../solvedExamples/comp/summarySpecs";
  import { addResultTablesToReport } from "../../tableUtils";
  import { fullFactorial, hasTerm, interactions, mainEffects, toggleTerm } from "../../modelTerms";

  let {
    test,
    datasetId,
    onPrepApplied,
    captureTarget = "output",
    onParams,
    initialParams,
  }: {
    test: TestInfo;
    datasetId: string;
    onPrepApplied?: () => void;
    /** "output" appends the run to the Output log; "report" sends table blocks
     *  to the report instead. */
    captureTarget?: "output" | "report";
    /** Set: the dialog only hands over its params. It never runs, logs, navigates,
     *  changes the dataset or offers another one. */
    onParams?: (params: Record<string, unknown>) => void;
    /** With onParams: saved params to open with, instead of the guessed variables. */
    initialParams?: Record<string, unknown>;
  } = $props();

  let meta = $state<DatasetMeta | null>(null);
  let levelOptions = $state<Record<string, unknown[]>>({});
  // The dataset's multiple-response sets, for "mr_set" fields; null until they were read.
  let mrSets = $state<MrSet[] | null>(null);
  let mrSetsError = $state("");
  let params = $state<Record<string, unknown>>({});
  let error = $state("");
  // onParams only: the fields are filled in, and what the saved params had that is gone.
  let ready = $state(false);
  let savedNotice = $state("");
  // Level fields whose saved group is gone: left empty, the engine would pick one by itself.
  let lostLevels = $state<string[]>([]);
  let running = $state(false);
  let elapsed = $state(0);
  let elapsedTimer: ReturnType<typeof setInterval> | null = null;
  let cancelled = $state(false);
  // The engine runs analyses on a job queue: "queued" while all its workers
  // are busy. jobId lets Cancel stop the job in the engine, not just here.
  let queued = $state(false);
  let jobId: string | null = null;
  let summaryRunning = $state(false);
  let varSearch = $state<Record<string, string>>({});

  // MedCalc-style: tests the engine reports as summary-capable get a Data /
  // Summary tab pair (the engine capability is authoritative).
  const summaryDef = $derived(test.summary === false ? undefined : summarySpecFor(test.id));
  let tab = $state<"data" | "summary">("data");
  let summaryValues = $state<Record<string, number | string>>({});

  // Preparation preview flow
  const isPrep = $derived(test.kind === "prep");
  const previewable = $derived(test.previewable ?? true);
  let previewing = $state(false);
  let preview = $state<PrepPreview | null>(null);
  let previewError = $state("");

  const spec = $derived<TestSpec>({
    roles: Array.isArray(test.spec?.roles) ? test.spec!.roles : [],
    // The engine's level fields (GROUP_LEVELS) carry no "kind"; without one
    // they fell through to the column picker and listed variables, not levels.
    levels: Array.isArray(test.spec?.levels)
      ? test.spec!.levels.map((f) => ({ ...f, kind: f.kind ?? "levels" }))
      : [],
    options: Array.isArray(test.spec?.options) ? test.spec!.options : [],
  });
  const allFields = $derived<SpecField[]>([
    ...spec.roles,
    ...spec.levels,
    ...spec.options,
  ]);

  $effect(() => {
    const def = summaryDef;
    tab = "data";
    if (!def) {
      summaryValues = {};
      return;
    }
    const next: Record<string, number | string> = {};
    for (const f of def.fields) next[f.key] = f.default;
    summaryValues = next;
  });

  $effect(() => {
    const id = datasetId;
    meta = null;
    levelOptions = {};
    params = {};
    error = "";
    ready = false;
    savedNotice = "";
    lostLevels = [];
    getMeta(id)
      .then(async (m) => {
        meta = m;
        // Defaults for role/option fields only. Level fields populate when
        // the user picks the source variable (see onRoleChange) — the role
        // *name* is not a column name at init time.
        for (const f of [...spec.roles, ...spec.options]) {
          if (f.kind === "variables" || f.kind === "variables_multi") {
            params[f.name] = [];
          } else if (f.default !== undefined) {
            params[f.name] = f.default;
          }
        }
        for (const f of spec.levels) {
          params[f.name] = null;
        }
        if (onParams) {
          if (initialParams) await restoreSaved(initialParams);
          else await applySmartDefaults(m);
          ready = true;
          return;
        }
        // "Open in model builder" hands over the narrow analysis's variables.
        const handed = get(pendingParams);
        if (handed && handed.testId === test.id) {
          for (const [k, v] of Object.entries(handed.params)) params[k] = v;
          pendingParams.set(null);
          return;
        }
        void applySmartDefaults(m);
      })
      .catch((e) => (error = String(e)));
  });

  // Saved params can name a column or group the table no longer has: say so and leave the field empty.
  async function restoreSaved(saved: Record<string, unknown>) {
    const restored = restoreParams(spec, saved, (f) => varsFor(f).map((v) => v.name));
    const notices = restored.missing.length ? [missingColumnsMessage(restored.missing)] : [];
    Object.assign(params, restored.params);
    for (const lf of spec.levels) {
      const source = typeof lf.from === "string" ? params[lf.from] : undefined;
      const level = params[lf.name] ?? null;
      params[lf.name] = null;
      if (typeof source !== "string" || !source) continue;
      const { levels } = await getLevels(datasetId, source);
      levelOptions[lf.name] = levels;
      if (levels.includes(level)) params[lf.name] = level;
      else if (level !== null) {
        notices.push(missingLevelsMessage([{ field: lf.label, level, column: source }]));
        lostLevels.push(lf.name);
      }
    }
    if (notices.length) savedNotice = `${notices.join(" ")} Check the choices below.`;
  }

  const usesMrSets = $derived(allFields.some((f) => f.kind === "mr_set"));

  $effect(() => {
    const id = datasetId;
    mrSets = null;
    mrSetsError = "";
    if (!usesMrSets || !id) return;
    let stale = false; // the dataset changed while its sets were being read
    getMrSets(id)
      .then((sets) => {
        if (stale) return;
        mrSets = sets;
        Object.assign(params, defaultSets(spec.roles, params, sets));
      })
      .catch((e) => {
        if (!stale) mrSetsError = e instanceof Error ? e.message : String(e);
      });
    return () => {
      stale = true;
    };
  });

  // Pre-select the most likely variables for required roles from the dataset's
  // metadata, so the user confirms rather than maps every field by hand.
  async function applySmartDefaults(m: DatasetMeta | null) {
    if (!m) return;
    const vars = m.variables ?? [];
    const used = new Set<string>(
      Object.values(params).filter((v): v is string => typeof v === "string"),
    );
    const pick = (pred: (v: VariableInfo) => boolean) =>
      vars.find((v) => pred(v) && !used.has(v.name));

    for (const f of spec.roles) {
      if (f.auto === false || f.kind === "mr_set") continue;
      if (f.kind === "variables" || f.kind === "variables_multi") {
        const want = f.min ?? (f.kind === "variables" ? 2 : 1);
        const cur = (params[f.name] as string[]) ?? [];
        if (cur.length >= want) continue;
        const chosen = vars
          .filter((v) => (!f.numeric || v.measure === "scale") && !used.has(v.name))
          .slice(0, want)
          .map((v) => v.name);
        if (chosen.length) {
          params[f.name] = chosen;
          chosen.forEach((c) => used.add(c));
        }
        continue;
      }
      if (params[f.name]) continue;
      if (!f.required) continue;

      const isGroup = f.name === "group" || /group/.test(f.name);
      let cand: VariableInfo | undefined;
      if (isGroup) {
        cand =
          pick((v) => v.measure === "nominal" || v.measure === "ordinal") ??
          pick((v) => v.measure !== "scale");
      } else if (f.numeric) {
        cand = pick((v) => v.measure === "scale") ?? pick((v) => isNumericType(v.type));
      } else {
        cand =
          pick((v) => v.measure === "nominal" || v.measure === "ordinal") ??
          pick(() => true);
      }
      if (cand) {
        used.add(cand.name);
        await onRoleChange(f, cand.name);
      }
    }
  }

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

  function varsFor(f: SpecField): VariableInfo[] {
    if (f.numeric)
      return (meta?.variables ?? []).filter((v) => isNumericType(v.type));
    return meta?.variables ?? [];
  }

  async function onRoleChange(f: SpecField, value: string) {
    params[f.name] = value || undefined;
    const linked = spec.levels.filter((lf) => lf.from === f.name);
    for (const lf of linked) {
      if (lf.from === f.name) {
        levelOptions[lf.name] = [];
        params[lf.name] = null;
        lostLevels = lostLevels.filter((name) => name !== lf.name);
        if (value) {
          try {
            const res = await getLevels(datasetId, value);
            levelOptions[lf.name] = res.levels;
            // Group 1 gets the first level, group 2 the second, so the
            // default comparison is never a level against itself.
            const i = Math.min(linked.indexOf(lf), res.levels.length - 1);
            params[lf.name] = res.levels[Math.max(i, 0)] ?? null;
          } catch (e) {
            error = String(e);
          }
        }
      }
    }
  }

  // Variable groups (Wide to Long): the first problem with them, or "".
  const groupsError = $derived.by(() => {
    const cols = (meta?.variables ?? []).map((v) => v.name);
    for (const f of allFields) {
      if (f.kind !== "variable_groups") continue;
      const msg = validateGroups((params[f.name] as VariableGroup[]) ?? [], cols);
      if (msg) return msg;
    }
    return "";
  });

  function hidden(f: SpecField): boolean {
    return fieldHidden(allFields, f, params) || (!!onParams && savesToDataset(f));
  }

  const lostLevel = $derived(
    spec.levels.find((lf) => lostLevels.includes(lf.name) && (params[lf.name] ?? null) === null),
  );

  function canRun(): boolean {
    if (groupsError || lostLevel) return false;
    if (mrSetIssue(allFields, params, mrSets)) return false;
    if (unmetRequirement(spec.roles, spec.options, params, allFields)) return false;
    return rangeOk();
  }

  function rangeOk(): boolean {
    for (const f of allFields) {
      if (f.kind !== "number") continue;
      const v = params[f.name];
      if (typeof v !== "number") continue;
      if (f.min !== undefined && v < f.min) return false;
      if (f.max !== undefined && v > f.max) return false;
    }
    return true;
  }

  // First unsatisfied requirement, surfaced as an inline hint instead of a
  // silently disabled Run button.
  const runHint = $derived.by(() => {
    if (groupsError) return groupsError;
    const setIssue = mrSetIssue(allFields, params, mrSets);
    if (setIssue) return setIssue;
    const unmet = unmetRequirement(spec.roles, spec.options, params, allFields);
    if (unmet) return unmet;
    if (lostLevel) return `Choose “${lostLevel.label}” again: the saved one is gone.`;
    for (const f of allFields) {
      if (f.kind !== "number") continue;
      const v = params[f.name];
      if (typeof v !== "number") continue;
      if (f.min !== undefined && v < f.min) {
        return `“${f.label}” must be at least ${f.min}.`;
      }
      if (f.max !== undefined && v > f.max) {
        return `“${f.label}” must be at most ${f.max}.`;
      }
    }
    return "";
  });

  function labelFor(f: SpecField): string {
    return f.required ? `${f.label} *` : f.label;
  }

  function toggleVariable(f: SpecField, name: string, checked: boolean) {
    const cur = (params[f.name] as string[]) ?? [];
    if (checked && !cur.includes(name)) {
      params[f.name] = [...cur, name];
    } else if (!checked && cur.includes(name)) {
      params[f.name] = cur.filter((x) => x !== name);
    }
  }

  function filterVariable(f: SpecField, name: string): boolean {
    const q = (varSearch[f.name] ?? "").trim().toLowerCase();
    return q ? name.toLowerCase().includes(q) : true;
  }

  function selectAll(f: SpecField) {
    params[f.name] = varsFor(f)
      .filter((v) => filterVariable(f, v.name))
      .map((v) => v.name);
  }

  function selectNone(f: SpecField) {
    params[f.name] = [];
  }

  // The variables a "terms" field builds from: [factors, covariates].
  function termRoles(f: SpecField): [string[], string[]] {
    const [a, b] = (f.from as string[]) ?? [];
    return [(params[a] as string[]) ?? [], (params[b] as string[]) ?? []];
  }

  function collectParams(): Record<string, unknown> {
    // Clear stale level values (e.g. left over from a different dataset or
    // test) so the engine auto-picks instead of erroring.
    for (const lf of spec.levels) {
      const opts = levelOptions[lf.name] ?? [];
      const v = params[lf.name];
      if (v != null && opts.length > 0 && !opts.includes(v)) {
        params[lf.name] = null;
      }
    }
    const clean: Record<string, unknown> = {};
    const skip = new Set(allFields.filter(hidden).map((f) => f.name));
    for (const [k, v] of Object.entries(params)) {
      if (skip.has(k)) continue;
      if (v !== undefined && v !== null && v !== "") clean[k] = v;
    }
    return clean;
  }

  async function doPreview() {
    previewing = true;
    previewError = "";
    preview = null;
    try {
      const p = await previewPrep({
        test_id: test.id,
        dataset_id: datasetId,
        params: collectParams(),
      });
      preview = p;
      if (!p.ok) previewError = p.error ?? "Preview failed.";
    } catch (e) {
      previewError = String(e);
    } finally {
      previewing = false;
    }
  }

  function cancelPreview() {
    preview = null;
    previewError = "";
  }

  function submitParams() {
    if (!ready || !canRun()) return;
    onParams?.($state.snapshot(collectParams()));
  }

  async function run() {
    if (onParams) return submitParams();
    running = true;
    cancelled = false;
    elapsed = 0;
    error = "";
    elapsedTimer = setInterval(() => (elapsed += 1), 1000);
    try {
      const clean = collectParams();
      const { job_id } = await submitJob({
        test_id: test.id,
        dataset_id: datasetId,
        params: clean,
      });
      jobId = job_id;
      if (cancelled) cancelJob(job_id).catch(() => {}); // Cancel pressed while submitting
      let result;
      // No client-side time limit: long analyses (multiple imputation,
      // simulation-based power) are legitimate, and Cancel stops the job.
      for (;;) {
        if (cancelled) return; // stay on the dialog
        await new Promise((r) => setTimeout(r, 500));
        const job = await getJob(job_id);
        queued = job.status === "queued";
        if (job.status === "done") {
          result = job.result!;
          break;
        }
        if (job.status === "cancelled") return;
        if (job.status === "error") {
          throw new Error(job.error ?? "Analysis failed.");
        }
      }
      const decision = get(finderContext);
      const finderDecision =
        decision && decision.test_id === test.id ? decision : undefined;
      if (captureTarget === "report") {
        const n = addResultTablesToReport(result, {
          kind: "analysis", label: test.name, testId: test.id, datasetId, params: clean,
        });
        if (n === 0) {
          error = "This analysis produced no tables to add to the report.";
        } else {
          currentPage.set("reporting");
        }
      } else {
        runs.update((r) => [
          ...r,
          {
            id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
            ts: Date.now(),
            title: result.title,
            datasetId,
            testId: test.id,
            params: clean,
            result,
            ...(finderDecision ? { finder: finderDecision } : {}),
          },
        ]);
        currentPage.set("output");
      }
      if (finderDecision) finderContext.set(null);
      if ((isPrep || result.dataset_changed) && onPrepApplied) onPrepApplied();
    } catch (e) {
      if (!cancelled) error = String(e);
    } finally {
      if (elapsedTimer) clearInterval(elapsedTimer);
      elapsedTimer = null;
      running = false;
      cancelled = false;
      queued = false;
      jobId = null;
    }
  }

  function cancelRun() {
    cancelled = true;
    // Stop the job in the engine too (kills its R work); the dialog stays open.
    if (jobId) cancelJob(jobId).catch(() => {});
  }

  // MedCalc-style summary run: the engine computes the step-by-step derivation
  // from summary statistics and we append the result entry to the Output page.
  async function runSummary() {
    const def = summaryDef;
    if (!def || summaryRunning) return;
    error = "";
    summaryRunning = true;
    try {
      const values: Record<string, number | string> = {};
      for (const f of def.fields) {
        const v = summaryValues[f.key];
        values[f.key] =
          f.kind && f.kind !== "number"
            ? String(v ?? "")
            : typeof v === "number" && Number.isFinite(v)
              ? v
              : Number(v);
      }
      const invalid = def.validate?.(values);
      if (invalid) throw new Error(invalid);
      const { error: engineError, ...engineResult } = await summaryCompute(
        def.testId,
        def.toEngineParams(values),
      );
      if (engineError) throw new Error(engineError);
      const result = { ...engineResult, title: `${test.name} — summary input` };
      if (captureTarget === "report") {
        const n = addResultTablesToReport(result, { kind: "analysis", label: `${test.name} (summary input)`, testId: test.id });
        if (n === 0) {
          error = "This analysis produced no tables to add to the report.";
        } else {
          currentPage.set("reporting");
        }
      } else {
        runs.update((r) => [
          ...r,
          {
            id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
            ts: Date.now(),
            title: result.title,
            datasetId: "(summary statistics)",
            testId: test.id,
            params: values,
            result,
          },
        ]);
        currentPage.set("output");
      }
    } catch (e) {
      error = String(e);
    } finally {
      summaryRunning = false;
    }
  }
</script>

<div class="card">
  <div class="dialog-title">
    <h3>{test.name} <ValidationBadge validation={test.validation} /></h3>
    {#if !onParams}
      <button class="ghost small" onclick={() => openDatasetPicker(test.id)} title="Choose a dataset (recommended examples shown first)">
        Choose dataset
      </button>
    {/if}
  </div>
  {#if error}
    <div class="sec sec-error">{error}</div>
  {/if}
  {#if savedNotice}
    <div class="sec sec-amber" role="status">{savedNotice}</div>
  {/if}

  {#if summaryDef && !isPrep && !onParams}
    <div class="tabs">
      <button class:active={tab === "data"} onclick={() => (tab = "data")}
        >Dataset</button
      >
      <button class:active={tab === "summary"} onclick={() => (tab = "summary")}
        >Summary statistics</button
      >
    </div>
  {/if}

  {#if !summaryDef || tab === "data"}
  <div class="dialog-grid">
    {#each allFields as f (f.name)}
      {#if hidden(f)}
        <!-- ignored by the engine while groups are (not) defined -->
      {:else if f.kind === "variable_groups"}
        <div class="groups-field">
          <label for={`vg-${f.name}-name-0`}><InlineText text={labelFor(f)} /></label>
          <VariableGroupsInput
            idPrefix={`vg-${f.name}`}
            value={(params[f.name] as VariableGroup[]) ?? []}
            columns={(meta?.variables ?? []).map((v) => v.name)}
            onchange={(v) => (params[f.name] = v)}
          />
          {#if f.help}<p class="field-help">{f.help}</p>{/if}
        </div>
      {:else if f.kind === "mr_set"}
        <div>
          <label for={`f-${f.name}`}><InlineText text={labelFor(f)} /></label>
          <select
            id={`f-${f.name}`}
            bind:value={params[f.name]}
            disabled={!mrSets?.length}
            aria-describedby={mrSetsError || mrSets?.length === 0 ? `h-${f.name}` : undefined}
          >
            <option value={undefined}>Select…</option>
            {#each mrSets ?? [] as s (s.name)}
              <option value={s.name}
                >{s.label && s.label !== s.name ? `${s.label} (${s.name})` : s.name}{s.problem
                  ? " (needs fixing)"
                  : ""}</option
              >
            {/each}
          </select>
          {#if mrSetsError}
            <p class="field-help" id={`h-${f.name}`}>The sets could not be read: {mrSetsError}</p>
          {:else if mrSets?.length === 0}
            <p class="field-help" id={`h-${f.name}`}>{NO_MR_SETS}</p>
          {/if}
        </div>
      {:else if f.kind === "number"}
        <div>
          <label for={`f-${f.name}`}><InlineText text={labelFor(f)} /></label>
          <input
            id={`f-${f.name}`}
            type="number"
            min={f.min}
            max={f.max}
            step={f.step ?? "any"}
            bind:value={params[f.name]}
          />
        </div>
      {:else if f.kind === "select"}
        <div>
          <label for={`f-${f.name}`}><InlineText text={labelFor(f)} /></label>
          <select id={`f-${f.name}`} bind:value={params[f.name]}>
            {#each f.options ?? [] as o (o.value)}
              <option value={o.value}>{o.label}</option>
            {/each}
          </select>
        </div>
      {:else if f.kind === "variables" || f.kind === "variables_multi"}
        <div>
          <label><InlineText text={labelFor(f)} /></label>
          <div class="var-checks">
            {#if varsFor(f).length > 8}
              <div class="var-tools">
                <input
                  type="search"
                  placeholder="Search variables…"
                  bind:value={varSearch[f.name]}
                  aria-label="Search variables"
                />
                <button class="tiny" onclick={() => selectAll(f)}>All</button>
                <button class="tiny" onclick={() => selectNone(f)}>None</button>
              </div>
            {/if}
            {#each varsFor(f).filter( (v) => filterVariable(f, v.name) ) as v (v.name)}
              <label class="var-check">
                <input
                  type="checkbox"
                  checked={((params[f.name] as string[]) ?? []).includes(
                    v.name,
                  )}
                  onchange={(e) =>
                    toggleVariable(
                      f,
                      v.name,
                      (e.target as HTMLInputElement).checked,
                    )}
                />
                <span>{v.label || v.name}</span>
              </label>
            {/each}
          </div>
        </div>
      {:else if f.kind === "text"}
        <div>
          <label for={`f-${f.name}`}><InlineText text={labelFor(f)} /></label>
          {#if f.multiline}
            <textarea
              id={`f-${f.name}`}
              rows={f.rows ?? 3}
              placeholder={f.placeholder ?? ""}
              bind:value={params[f.name] as string}
            ></textarea>
          {:else}
            <input
              id={`f-${f.name}`}
              type="text"
              placeholder={f.placeholder ?? ""}
              bind:value={params[f.name] as string}
            />
          {/if}
          {#if f.help}<p class="field-help">{f.help}</p>{/if}
          {#if f.functions?.length}
            <details class="function-library">
              <summary>Function library ({f.functions.length})</summary>
              {#each [...new Set(f.functions.map((fn) => fn.group))] as group}
                <div class="fn-group">{group}</div>
                {#each f.functions.filter((fn) => fn.group === group) as fn}
                  <button type="button" class="fn-item" title={fn.desc}
                    onclick={() => (params[f.name] = `${params[f.name] ? params[f.name] + " " : ""}${fn.example}`)}>
                    <code>{fn.example}</code><span>{fn.desc}</span>
                  </button>
                {/each}
              {/each}
            </details>
          {/if}
        </div>
      {:else if f.kind === "terms"}
        <div class="terms-field">
          <label for={`f-${f.name}`}><InlineText text={labelFor(f)} /></label>
          <input
            id={`f-${f.name}`}
            type="text"
            placeholder={f.placeholder ?? ""}
            bind:value={params[f.name] as string}
          />
          <div class="term-tools">
            <button class="tiny" type="button"
              onclick={() => (params[f.name] = fullFactorial(termRoles(f)[0], termRoles(f)[1]))}
              >Full factorial</button>
            <button class="tiny" type="button"
              onclick={() => (params[f.name] = mainEffects(termRoles(f)[0], termRoles(f)[1]))}
              >Main effects</button>
            {#each interactions([...termRoles(f)[0], ...termRoles(f)[1]]).slice(0, 24) as t (t)}
              <button class="tiny" type="button"
                class:on={hasTerm(String(params[f.name] ?? ""), t)}
                onclick={() => (params[f.name] = toggleTerm(String(params[f.name] ?? ""), t))}
                >{t}</button>
            {/each}
          </div>
        </div>
      {:else if f.kind === "checkbox"}
        <div>
          <label class="var-check" for={`f-${f.name}`}>
            <input
              id={`f-${f.name}`}
              type="checkbox"
              bind:checked={params[f.name] as boolean}
            />
            <span><InlineText text={labelFor(f)} /></span>
          </label>
        </div>
      {:else if f.kind === "radio"}
        <div>
          <label><InlineText text={labelFor(f)} /></label>
          <div class="radio-group">
            {#each f.options ?? [] as o (o.value)}
              <label class="var-check">
                <input
                  type="radio"
                  name={`f-${f.name}`}
                  value={o.value}
                  checked={params[f.name] === o.value}
                  onchange={() => (params[f.name] = o.value)}
                />
                <span>{o.label}</span>
              </label>
            {/each}
          </div>
        </div>
      {:else if f.kind === "levels"}
        <div>
          <label for={`f-${f.name}`}><InlineText text={labelFor(f)} /></label>
          <select id={`f-${f.name}`} bind:value={params[f.name]}>
            <option value={null}>Select…</option>
            {#each levelOptions[f.name] ?? [] as l (String(l))}
              <option value={l as string}>{String(l)}</option>
            {/each}
          </select>
        </div>
      {:else}
        <div>
          <label for={`f-${f.name}`}><InlineText text={labelFor(f)} /></label>
          <select
            id={`f-${f.name}`}
            value={String(params[f.name] ?? "")}
            onchange={(e) =>
              onRoleChange(f, (e.target as HTMLSelectElement).value)}
          >
            <option value="">Select…</option>
            {#each varsFor(f) as v (v.name)}
              <option value={v.name}>{v.label || v.name}</option>
            {/each}
          </select>
        </div>
      {/if}
    {/each}
  </div>
  {:else}
  {#if summaryDef?.note}
    <p class="hint" style="margin: 0 0 10px">⚠ {summaryDef.note}</p>
  {/if}
  <div class="dialog-grid">
    {#each summaryDef?.fields ?? [] as f (f.key)}
      <div>
        <label for={`s-${f.key}`}>{f.label}</label>
        {#if f.kind && f.kind !== "number"}
          <input id={`s-${f.key}`} type="text" bind:value={summaryValues[f.key]} />
        {:else}
          <input
            id={`s-${f.key}`}
            type="number"
            min={f.min}
            step={f.step ?? "any"}
            bind:value={summaryValues[f.key]}
          />
        {/if}
      </div>
    {/each}
  </div>
  {/if}

  {#if runHint && !running && (!summaryDef || tab === "data")}
    <p class="hint run-hint">⚠ {runHint}</p>
  {/if}

  {#if isPrep && previewError}
    <div class="sec sec-error" style="margin-top: 12px">{previewError}</div>
  {/if}

  {#if isPrep && preview && preview.ok}
    <div class="preview-panel">
      <div class="preview-delta">
        <strong>Preview</strong> — Rows: {preview.rows_before} → {preview.rows_after}
        · Columns: {preview.columns_before} → {preview.columns_after}
      </div>
      {#if preview.head}
        <div class="preview-table-wrap">
          <table class="preview-table">
            <thead>
              <tr>
                {#each preview.head.columns as c}
                  <th>{c}</th>
                {/each}
              </tr>
            </thead>
            <tbody>
              {#each preview.head.rows as row, i (i)}
                <tr>
                  {#each row as cell, j (j)}
                    <td>{String(cell ?? "")}</td>
                  {/each}
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
        <p class="preview-note">
          Showing first {preview.head.rows.length} of {preview.head.total} rows.
        </p>
      {/if}
    </div>
  {/if}

  <div style="margin-top: 16px">
    {#if onParams}
      <button onclick={submitParams} disabled={!ready || !canRun()}>
        {initialParams ? "Save changes" : "Add to table"}
      </button>
    {:else if isPrep && previewable !== false}
      {#if preview && preview.ok}
        <button onclick={run} disabled={running}>Apply changes</button>
        <button class="secondary" onclick={cancelPreview} disabled={running}
          >Cancel</button
        >
      {:else}
        <button onclick={doPreview} disabled={previewing || !canRun()}>
          {previewing ? "Previewing…" : "Preview changes…"}
        </button>
      {/if}
    {:else if isPrep}
      <p class="hint" style="margin-top: 4px">
        This step has no preview — it applies to the dataset.
      </p>
      <button onclick={run} disabled={running || !canRun()}>
        {running
          ? queued
            ? "Queued…"
            : elapsed < 2
              ? "Applying…"
              : `Applying… ${elapsed}s`
          : "Apply to dataset"}
      </button>
    {:else}
      {#if summaryDef && tab === "summary"}
        <button onclick={runSummary} disabled={summaryRunning}>
          {summaryRunning ? "Running…" : "Run analysis (summary statistics)"}
        </button>
      {:else}
        <button onclick={run} disabled={running || !canRun()}>
          {running
            ? queued
              ? "Queued…"
              : elapsed < 2
                ? "Running…"
                : `Running… ${elapsed}s`
            : "Run analysis"}
        </button>
        {#if running}
          <button class="secondary" onclick={cancelRun}>Cancel</button>
        {/if}
      {/if}
    {/if}
  </div>
</div>

<style>
  .tabs {
    display: flex;
    gap: 6px;
    margin: 4px 0 14px;
    border-bottom: 1px solid var(--border-soft);
  }

  .tabs button {
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    color: var(--muted);
    padding: 6px 12px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
  }

  .tabs button.active {
    color: var(--text);
    border-bottom-color: var(--accent);
  }

  .dialog-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 4px 18px;
  }

  .dialog-grid input[type="number"]:out-of-range {
    border-color: #ff4b4b;
  }

  .run-hint {
    color: #ff9a9a;
    font-size: 12.5px;
    margin: 10px 0 0;
  }

  .var-checks {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 14px;
    max-height: 200px;
    overflow-y: auto;
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 6px;
    padding: 6px 10px;
  }

  .var-tools {
    display: flex;
    align-items: center;
    gap: 6px;
    width: 100%;
    padding-bottom: 4px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    margin-bottom: 4px;
  }

  .var-tools input {
    flex: 1;
    min-width: 120px;
    font-size: 12.5px;
    padding: 4px 8px;
  }

  .var-tools .tiny {
    padding: 4px 10px;
    font-size: 12px;
    border-radius: 6px;
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid var(--border-soft);
    color: var(--text);
    cursor: pointer;
  }

  .var-tools .tiny:hover {
    background: rgba(255, 255, 255, 0.12);
  }

  .groups-field {
    grid-column: 1 / -1;
  }

  .terms-field {
    grid-column: 1 / -1;
  }

  .term-tools {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    margin-top: 4px;
  }

  .term-tools .tiny {
    padding: 3px 9px;
    font-size: 12px;
    border-radius: 6px;
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid var(--border-soft);
    color: var(--text);
    cursor: pointer;
  }

  .term-tools .tiny:hover {
    background: rgba(255, 255, 255, 0.12);
  }

  .term-tools .tiny.on {
    border-color: var(--accent);
    color: var(--accent);
  }

  .var-check {
    display: flex;
    align-items: center;
    gap: 5px;
    font-size: 13px;
    cursor: pointer;
  }

  .radio-group {
    display: flex;
    gap: 14px;
    flex-wrap: wrap;
    padding: 4px 0;
  }

  textarea {
    width: 100%;
    font-family: var(--font-mono);
    font-size: 13px;
    background: var(--panel2);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 6px 8px;
    resize: vertical;
  }

  .preview-panel {
    margin-top: 12px;
    border: 1px solid var(--border-soft);
    border-radius: 8px;
    padding: 10px 12px;
    background: rgba(20, 184, 166, 0.05);
  }

  .preview-delta {
    font-size: 13px;
    margin-bottom: 8px;
  }

  .preview-table-wrap {
    overflow-x: auto;
    max-height: 180px;
    overflow-y: auto;
  }

  .preview-table {
    border-collapse: collapse;
    font-size: 12px;
    width: 100%;
  }

  .preview-table th,
  .preview-table td {
    border-bottom: 1px solid var(--border-soft);
    padding: 4px 8px;
    text-align: left;
    white-space: nowrap;
  }

  .preview-table th {
    font-weight: 600;
    color: var(--text);
  }

  .preview-note {
    font-size: 12px;
    color: var(--muted);
    margin: 6px 0 0;
  }

  button.secondary {
    margin-left: 8px;
  }

  .dialog-title {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }
  .field-help { font-size: 0.8rem; opacity: 0.8; margin: 4px 0 0; }
  .function-library { margin-top: 6px; max-height: 18rem; overflow: auto; }
  .fn-group { font-weight: 600; margin: 8px 0 2px; font-size: 0.85rem; }
  .fn-item { display: grid; grid-template-columns: minmax(10rem, 45%) 1fr; gap: 8px; width: 100%; text-align: left;
    background: none; border: 0; padding: 2px 4px; cursor: pointer; font-size: 0.8rem; color: inherit; }
  .fn-item:hover { background: rgba(127, 127, 127, 0.15); }
</style>
