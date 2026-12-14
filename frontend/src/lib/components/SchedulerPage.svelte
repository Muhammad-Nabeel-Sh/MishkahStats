<script lang="ts">
  import { onMount } from "svelte";
  import {
    getSchedules,
    createSchedule,
    updateSchedule,
    deleteSchedule,
    runSchedule,
    getScheduleResult,
    getPipelines,
    type Schedule,
    type Pipeline,
    type BatchResult,
    type BatchSummary,
  } from "../api";
  import BlockRenderer from "./BlockRenderer.svelte";
  import StepByStepPanel from "./StepByStepPanel.svelte";

  let schedules = $state<Schedule[]>([]);
  let pipelines = $state<Pipeline[]>([]);
  let loading = $state(false);
  let errorMsg = $state<string | null>(null);
  let status = $state<string | null>(null);

  let editingId = $state<string | null>(null);
  let fName = $state("");
  let fKind = $state<"pipeline" | "recipe">("pipeline");
  let fRef = $state<string>("");
  let fPayload = $state<string>(
    '{\n  "kind": "script",\n  "language": "python",\n  "source": "table(data.head(), title=\'Head\')"\n}',
  );
  let fInterval = $state(60);
  let fEnabled = $state(true);

  let viewing = $state<{
    name: string;
    results: BatchResult[];
    summary: BatchSummary;
  } | null>(null);

  onMount(async () => {
    await load();
  });

  async function load() {
    loading = true;
    try {
      [schedules, pipelines] = await Promise.all([
        getSchedules().then((r) => r.schedules),
        getPipelines().then((r) => r.pipelines),
      ]);
    } catch (e) {
      errorMsg = String(e);
    } finally {
      loading = false;
    }
  }

  function startNew() {
    editingId = null;
    fName = "New schedule";
    fKind = "pipeline";
    fRef = pipelines[0]?.id ?? "";
    fInterval = 60;
    fEnabled = true;
    status = null;
  }

  function startEdit(s: Schedule) {
    editingId = s.id;
    fName = s.name;
    fKind = s.kind;
    fRef = s.ref_id ?? "";
    fPayload = JSON.stringify(s.payload ?? {}, null, 2);
    fInterval = s.interval_minutes;
    fEnabled = s.enabled;
    status = null;
  }

  async function save() {
    errorMsg = null;
    let payload: Record<string, unknown> = {};
    if (fKind === "recipe") {
      try {
        payload = fPayload.trim() ? JSON.parse(fPayload) : {};
      } catch {
        errorMsg = "Recipe payload must be valid JSON.";
        return;
      }
    } else if (!fRef) {
      errorMsg = "Choose a pipeline.";
      return;
    }
    const body = {
      name: fName,
      kind: fKind,
      ref_id: fKind === "pipeline" ? fRef : null,
      payload: fKind === "recipe" ? payload : {},
      interval_minutes: fInterval,
      enabled: fEnabled,
    };
    try {
      if (editingId) {
        await updateSchedule(editingId, body);
      } else {
        const created = await createSchedule(body);
        editingId = created.id;
      }
      status = "Saved.";
      await load();
    } catch (e) {
      errorMsg = String(e);
    }
  }

  async function remove(s: Schedule) {
    await deleteSchedule(s.id).catch((e) => (errorMsg = String(e)));
    if (editingId === s.id) editingId = null;
    await load();
  }

  async function toggle(s: Schedule) {
    try {
      await updateSchedule(s.id, { ...s, enabled: !s.enabled });
      await load();
    } catch (e) {
      errorMsg = String(e);
    }
  }

  async function runNow(s: Schedule) {
    errorMsg = null;
    try {
      const res = await runSchedule(s.id);
      status = `Ran "${s.name}": ${res.status}`;
      await load();
    } catch (e) {
      errorMsg = String(e);
    }
  }

  async function viewOutput(s: Schedule) {
    errorMsg = null;
    try {
      const r = await getScheduleResult(s.id);
      if (!r.result) {
        status = "No stored output for this schedule yet — run it once.";
        return;
      }
      viewing = {
        name: s.name,
        results: r.result.results,
        summary: r.result.summary,
      };
    } catch (e) {
      errorMsg = String(e);
    }
  }

  function fmtTs(ts: string | null): string {
    if (!ts) return "never";
    const d = new Date(ts);
    return isNaN(d.getTime()) ? ts : d.toLocaleString();
  }

  function pipelineName(id: string | null): string {
    return pipelines.find((p) => p.id === id)?.name ?? id ?? "—";
  }
</script>

<h2>Scheduler</h2>
<p class="muted">
  Run a saved pipeline or an inline recipe on an interval while the app is open.
  Each run is logged in the run history.
</p>

{#if errorMsg}<div class="sec sec-error">{errorMsg}</div>{/if}
{#if status}<div class="sec sec-green">{status}</div>{/if}

<div class="sched-layout">
  <section>
    {#if schedules.length === 0 && !loading}
      <p class="muted">No schedules yet.</p>
    {:else}
      <table class="sched-table">
        <thead>
          <tr>
            <th>Name</th><th>Kind</th><th>Target</th><th>Every</th>
            <th>Enabled</th><th>Last run</th><th></th>
          </tr>
        </thead>
        <tbody>
          {#each schedules as s (s.id)}
            <tr>
              <td>{s.name}</td>
              <td><span class="kind">{s.kind}</span></td>
              <td
                >{s.kind === "pipeline"
                  ? pipelineName(s.ref_id)
                  : "inline recipe"}</td
              >
              <td>{s.interval_minutes} min</td>
              <td>
                <input
                  type="checkbox"
                  checked={s.enabled}
                  aria-label="Enabled"
                  onchange={() => toggle(s)}
                />
              </td>
              <td class="muted">
                {fmtTs(s.last_run_ts)}
                {#if s.last_status}
                  <span
                    class="status {s.last_status === 'done' ? 'done' : 'error'}"
                    >· {s.last_status}</span
                  >
                {/if}
              </td>
              <td class="actions">
                {#if s.last_run_ts}
                  <button class="ghost small" onclick={() => viewOutput(s)}
                    >Output</button
                  >
                {/if}
                <button class="ghost small" onclick={() => runNow(s)}
                  >Run now</button
                >
                <button class="ghost small" onclick={() => startEdit(s)}
                  >Edit</button
                >
                <button class="ghost small danger" onclick={() => remove(s)}
                  >Delete</button
                >
              </td>
            </tr>
          {/each}
        </tbody>
      </table>
    {/if}
  </section>

  <aside class="sched-form">
    <h3>{editingId ? "Edit schedule" : "New schedule"}</h3>
    <label>Name <input bind:value={fName} /></label>
    <label
      >Kind
      <select bind:value={fKind}>
        <option value="pipeline">Pipeline</option>
        <option value="recipe">Inline recipe</option>
      </select>
    </label>
    {#if fKind === "pipeline"}
      <label
        >Pipeline
        <select bind:value={fRef}>
          <option value="">— choose —</option>
          {#each pipelines as p (p.id)}
            <option value={p.id}>{p.name}</option>
          {/each}
        </select>
      </label>
    {:else}
      <label>Recipe (JSON)</label>
      <textarea class="code" rows="9" spellcheck="false" bind:value={fPayload}
      ></textarea>
    {/if}
    <label
      >Interval (minutes)
      <input type="number" min="1" bind:value={fInterval} />
    </label>
    <label class="inline">
      <input type="checkbox" bind:checked={fEnabled} /> Enabled
    </label>
    <div class="form-actions">
      <button onclick={save}>Save</button>
      <button class="secondary" onclick={startNew}>Reset</button>
    </div>
  </aside>
</div>

{#if viewing}
  <div class="panel">
    <div class="panel-head">
      <strong>Output: {viewing.name}</strong>
      <span class="muted">
        {viewing.summary.ok} ok · {viewing.summary.failed} failed
      </span>
      <button class="ghost small" onclick={() => (viewing = null)}>Close</button
      >
    </div>
    {#each viewing.results as env, i (i)}
      <details class="sched-result" open={viewing.results.length <= 3}>
        <summary>
          <span class="status {env.ok ? 'done' : 'error'}"
            >{env.ok ? "ok" : "failed"}</span
          >
          {env.recipe?.title || env.title || `Step ${i + 1}`}
        </summary>
        {#if !env.ok && env.error}<div class="sec sec-error">
            {env.error}
          </div>{/if}
        <BlockRenderer blocks={env.blocks} cacheKey={`sched-${i}`} />
        {#if env.steps?.length}<StepByStepPanel
            steps={env.steps ?? null}
          />{/if}
        {#if env.stdout}<pre class="code">{env.stdout}</pre>{/if}
      </details>
    {/each}
  </div>
{/if}

<style>
  .sched-layout,
  .sched-form {
    color-scheme: dark;
  }
  .sched-form select,
  .sched-form input,
  .sched-form textarea {
    color: var(--text);
    color-scheme: dark;
  }
  textarea.code {
    color: var(--text);
    background: rgba(0, 0, 0, 0.3);
    border: 1px solid rgba(255, 255, 255, 0.09);
  }
  .sched-layout {
    display: grid;
    grid-template-columns: 1fr 340px;
    /* Keeps the form next to the list on a wide screen, not at the far edge. */
    max-width: 1100px;
    gap: 18px;
    align-items: start;
    margin-top: 12px;
  }
  @media (max-width: 1000px) {
    .sched-layout {
      grid-template-columns: 1fr;
    }
  }
  .sched-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }
  .sched-table th {
    text-align: left;
    border-bottom: 2px solid rgba(255, 255, 255, 0.15);
    padding: 6px 10px 6px 0;
  }
  .sched-table td {
    border-bottom: 1px solid rgba(255, 255, 255, 0.07);
    padding: 6px 10px 6px 0;
  }
  .kind {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    background: rgba(76, 120, 168, 0.22);
    color: #9dc0ec;
    border-radius: 12px;
    padding: 2px 8px;
  }
  .status.done {
    color: #6dd58a;
  }
  .status.error {
    color: #ff8a8a;
  }
  .actions {
    white-space: nowrap;
    text-align: right;
  }
  .sched-form {
    background: rgba(38, 39, 48, 0.35);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: var(--radius);
    padding: 14px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .sched-form h3 {
    margin: 0;
    font-size: 14px;
  }
  .sched-form label {
    display: flex;
    flex-direction: column;
    gap: 3px;
    font-size: 12px;
    color: var(--muted);
  }
  .sched-form label.inline {
    flex-direction: row;
    align-items: center;
    gap: 6px;
  }
  .code {
    width: 100%;
    font-family: var(--font-mono, monospace);
    font-size: 12.5px;
    white-space: pre;
    background: rgba(0, 0, 0, 0.25);
    border-radius: 8px;
    padding: 8px;
  }
  .form-actions {
    display: flex;
    gap: 10px;
  }
  .panel {
    margin-top: 18px;
    background: rgba(38, 39, 48, 0.35);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: var(--radius);
    padding: 12px;
    color-scheme: dark;
  }
  .panel-head {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-bottom: 8px;
    flex-wrap: wrap;
  }
  .sched-result {
    border-top: 1px solid rgba(255, 255, 255, 0.06);
    padding: 8px 0;
  }
  .sched-result summary {
    cursor: pointer;
    display: flex;
    align-items: center;
    gap: 10px;
    font-weight: 600;
    font-size: 13px;
  }
  .small {
    padding: 4px 10px;
    font-size: 12px;
  }
</style>
