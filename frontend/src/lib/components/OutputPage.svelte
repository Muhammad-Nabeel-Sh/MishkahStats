<script lang="ts">
  import { saveBlob, saveText } from "../download";
  import ValidationBadge from "./ValidationBadge.svelte";
  import { currentPage, runs, numberStyle, pendingParams, pendingTestId, activeDatasetId } from "../stores";
  import { analysisCode, analyze, exportProject, getAutosave, getProjectContents, getProjectNotes, setAutosave,
    setProjectNotes, verifyProject, type UnusedDataset, type VerifyReport } from "../api";
  import { onMount } from "svelte";
  import {
    adoptOutput,
    discardEarlierOutput,
    earlierOutput,
    outputSyncError,
    restoreEarlierOutput,
  } from "../outputSync";
  import { adoptReports } from "../report/store";
  import { plotlyPngCache } from "../plotlyCache";
  import type { Block, RunEntry } from "../types";
  import { tableText } from "../tableUtils";
  import { tableBlock } from "../report/blocks";
  import type { SourceRef } from "../report/model";
  import AddToReportButton from "./AddToReportButton.svelte";
  import BlockRenderer from "./BlockRenderer.svelte";
  import InlineText from "./InlineText.svelte";
  import NumberStyleSelect from "./NumberStyleSelect.svelte";
  import StepByStepPanel from "./StepByStepPanel.svelte";
  import ValidityCautions from "./ValidityCautions.svelte";
  import ProfilerPanel from "./ProfilerPanel.svelte";
  import SaveProjectDialog from "./SaveProjectDialog.svelte";
  import { provenanceLine } from "../provenance";
  import { openProjectFile } from "../tableWorkspace";
  import { pendingProject } from "../openedProject";
  import { engineOnline } from "../health";
  import { settleTableSaves } from "../tableSaves";

  let collapsed = $state<Record<string, boolean>>({});

  // ── project files (.mishkah): the log, tables and reports, and the datasets they use ──
  let projectBusy = $state(false);
  // The store has something to save besides the results and notes on this page (data, tables, reports).
  let storeHasContent = $state(false);
  // The question about datasets that nothing uses, while it is open.
  let saveQuestion = $state<{ datasets: UnusedDataset[]; answer: (include: string[] | null) => void } | null>(null);
  let projectMessage = $state<{ kind: "ok" | "error"; text: string } | null>(null);
  let projectInput = $state<HTMLInputElement | null>(null);
  let confirmOpen = $state(false);
  let confirmOpenTimer: ReturnType<typeof setTimeout> | null = null;

  // Project notes, autosave file and the reproducibility check.
  let notes = $state("");
  let notesSaved = $state(true);
  let autosavePath = $state("");
  let autosaveActive = $state<string | null>(null);
  let verifying = $state(false);
  let report = $state<VerifyReport | null>(null);
  let notesTimer: ReturnType<typeof setTimeout> | null = null;

  async function refreshHasContent() {
    try {
      storeHasContent = !(await getProjectContents()).empty;
    } catch {
      /* the engine may still be starting */
    }
  }

  onMount(async () => {
    void refreshHasContent();
    try {
      notes = await getProjectNotes();
      autosaveActive = await getAutosave();
      autosavePath = autosaveActive ?? "";
    } catch {
      /* the engine may still be starting; the fields stay empty */
    }
  });

  function notesChanged() {
    notesSaved = false;
    if (notesTimer) clearTimeout(notesTimer);
    notesTimer = setTimeout(async () => {
      try {
        await setProjectNotes(notes);
        notesSaved = true;
      } catch (e) {
        projectMessage = { kind: "error", text: `Notes not saved: ${e}` };
      }
    }, 800);
  }

  // Results from earlier sessions, set aside at start-up.
  let earlierBusy = $state(false);
  let earlierConfirmDelete = $state(false);

  async function importEarlier() {
    earlierBusy = true;
    try {
      const n = await restoreEarlierOutput();
      autosaveActive = await getAutosave();
      autosavePath = autosaveActive ?? "";
      projectMessage = { kind: "ok", text: `Imported ${n} earlier result${n === 1 ? "" : "s"}.` };
    } catch (e) {
      projectMessage = { kind: "error", text: e instanceof Error ? e.message : String(e) };
    } finally {
      earlierBusy = false;
    }
  }

  async function deleteEarlier() {
    if (!earlierConfirmDelete) {
      earlierConfirmDelete = true;
      return;
    }
    earlierBusy = true;
    try {
      await discardEarlierOutput();
      projectMessage = { kind: "ok", text: "Earlier results deleted." };
    } catch (e) {
      projectMessage = { kind: "error", text: e instanceof Error ? e.message : String(e) };
    } finally {
      earlierBusy = false;
      earlierConfirmDelete = false;
    }
  }

  async function applyAutosave(off = false) {
    try {
      autosaveActive = await setAutosave(off ? null : autosavePath.trim() || null);
      const contents = autosaveActive ? await getProjectContents().catch(() => null) : null;
      const left = (contents?.unused ?? []).map((d) => d.label).join(", ");
      projectMessage = {
        kind: "ok",
        text: autosaveActive
          ? `Autosaving to ${autosaveActive}.${left ? ` Not in that file, because nothing uses them: ${left}.` : ""}`
          : "Autosave off.",
      };
    } catch (e) {
      projectMessage = { kind: "error", text: e instanceof Error ? e.message : String(e) };
    }
  }

  async function runVerify() {
    verifying = true;
    report = null;
    try {
      report = await verifyProject();
    } catch (e) {
      projectMessage = { kind: "error", text: e instanceof Error ? e.message : String(e) };
    } finally {
      verifying = false;
    }
  }

  async function saveProject() {
    projectBusy = true;
    projectMessage = null;
    try {
      // The file is written from what the engine holds.
      const missing = (await settleTableSaves(15000)).map((name) => `“${name}”`).join(", ");
      if (missing && !window.confirm(
        `The last changes to ${missing} could not be saved to the project store. Save the project without them?`,
      )) {
        projectMessage = { kind: "error", text: `Project not saved: the last changes to ${missing} are still being saved.` };
        return;
      }
      const { unused } = await getProjectContents();
      const include = unused.length
        ? await new Promise<string[] | null>((answer) => (saveQuestion = { datasets: unused, answer }))
        : [];
      saveQuestion = null;
      if (!include) return; // cancelled
      const left = unused.filter((d) => !include.includes(d.id)).map((d) => d.label).join(", ");
      const { blob, filename } = await exportProject(include);
      if (!(await saveBlob(blob, filename))) return; // save dialog cancelled
      const without = left ? ` Not included: ${left}.` : "";
      projectMessage = missing
        ? { kind: "error", text: `Saved ${filename} without the last changes to ${missing}.${without}` }
        : { kind: "ok", text: `Saved ${filename}.${without}` };
    } catch (e) {
      projectMessage = { kind: "error", text: e instanceof Error ? e.message : String(e) };
    } finally {
      projectBusy = false;
    }
  }

  // Opening replaces the Output log, so a non-empty log needs a second click.
  function requestOpenProject() {
    if ($runs.length > 0 && !confirmOpen) {
      confirmOpen = true;
      if (confirmOpenTimer) clearTimeout(confirmOpenTimer);
      confirmOpenTimer = setTimeout(() => (confirmOpen = false), 5000);
      return;
    }
    confirmOpen = false;
    projectInput?.click();
  }

  async function openProject(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = "";
    if (!file) return;
    await openProjectFrom(file);
  }

  // A project opened from the OS (double-click). With an empty Output it opens at
  // once; otherwise it waits for the user to confirm replacing the current output.
  let osProject = $state<File | null>(null);
  $effect(() => {
    const file = $pendingProject;
    if (!file || !$engineOnline || projectBusy) return;
    pendingProject.set(null);
    if ($runs.length === 0) void openProjectFrom(file);
    else osProject = file;
  });

  function confirmOsProject() {
    const file = osProject;
    osProject = null;
    if (file) void openProjectFrom(file);
  }

  async function openProjectFrom(file: File) {
    projectBusy = true;
    projectMessage = null;
    try {
      const res = await openProjectFile(file);
      adoptOutput(res.entries);
      adoptReports(res.reports);
      notes = res.notes ?? "";
      void refreshHasContent();
      const n = Object.keys(res.datasets).length;
      const missing = res.missing_builtin.length
        ? ` Missing bundled datasets: ${res.missing_builtin.join(", ")}.`
        : "";
      const warnings = (res.warnings ?? []).map((w) => ` ${w}`).join("");
      projectMessage = {
        kind: missing || warnings ? "error" : "ok",
        text: `Opened ${file.name}: ${res.entries.length} results, ${n} dataset${n === 1 ? "" : "s"}.${missing}${warnings}`,
      };
    } catch (e) {
      projectMessage = { kind: "error", text: e instanceof Error ? e.message : String(e) };
    } finally {
      projectBusy = false;
    }
  }

  function entryTime(ts: number): string {
    const d = new Date(ts);
    return d.toDateString() === new Date().toDateString()
      ? d.toLocaleTimeString()
      : d.toLocaleString();
  }

  // Two-step remove confirmation (second click within 5 s performs it).
  let confirmRemoveId = $state<string | null>(null);
  let confirmRemoveTimer: ReturnType<typeof setTimeout> | null = null;

  function requestRemove(entryId: string) {
    if (confirmRemoveId === entryId) {
      if (confirmRemoveTimer) clearTimeout(confirmRemoveTimer);
      confirmRemoveTimer = null;
      confirmRemoveId = null;
      runs.update((r) => r.filter((x) => x.id !== entryId));
      return;
    }
    confirmRemoveId = entryId;
    if (confirmRemoveTimer) clearTimeout(confirmRemoveTimer);
    confirmRemoveTimer = setTimeout(() => (confirmRemoveId = null), 5000);
  }

  function cancelConfirmRemove() {
    if (confirmRemoveTimer) clearTimeout(confirmRemoveTimer);
    confirmRemoveTimer = null;
    confirmRemoveId = null;
  }

  $effect(() => {
    if (confirmRemoveId) {
      const onKey = (e: KeyboardEvent) => {
        if (e.key === "Escape") cancelConfirmRemove();
      };
      window.addEventListener("keydown", onKey, true);
      return () => window.removeEventListener("keydown", onKey, true);
    }
  });

  function isCallout(b: Block): b is Extract<Block, { type: "text" | "info" | "success" | "warning" | "error" }> {
    return ["text", "info", "success", "warning", "error"].includes(b.type);
  }

  function isTable(b: Block): b is Extract<Block, { type: "table" }> {
    return b.type === "table";
  }

  function isFigure(b: Block): b is Extract<Block, { type: "figure" }> {
    return b.type === "figure";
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

  function scrollToRun(id: string) {
    document.getElementById(`run-${id}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function outputSource(entry: RunEntry, blockIndex: number): SourceRef {
    return {
      kind: "output", label: entry.title, outputEntryId: entry.id, testId: entry.testId,
      datasetId: entry.datasetId || null, params: entry.params, blockIndex,
    };
  }

  function runTableBlocks(entry: RunEntry) {
    const tables = entry.result.blocks.filter(isTable);
    return tables.map((b, i) =>
      tableBlock(b, outputSource(entry, i), { citations: entry.result.citations }),
    );
  }

  async function rerun(entry: RunEntry) {
    try {
      const result = await analyze({
        test_id: entry.testId,
        dataset_id: entry.datasetId,
        params: entry.params,
      });
      runs.update((r) =>
        r.map((e) => (e.id === entry.id ? { ...e, ts: Date.now(), result } : e))
      );
    } catch (e) {
      console.error("rerun failed", e);
    }
  }

  function exportHtml() {
    const parts: string[] = [
      "<!doctype html><html lang='en'><head><meta charset='utf-8'><style>",
      "body{font-family:sans-serif;background:#0e1117;color:#fafafa;padding:24px;font-size:14px}",
      "table{border-collapse:collapse;margin:10px 0 18px}",
      "th{text-align:left;border-bottom:2px solid #fafafa;padding:6px 14px 6px 0}",
      "td{border-bottom:1px solid #3c3f4a;padding:6px 14px 6px 0}",
      ".sec{border-left:4px solid #4da3ff;background:rgba(77,163,255,0.09);padding:14px 16px;border-radius:10px;margin:10px 0;font-size:15px;line-height:1.55}",
      ".sec-blue{border-left-color:#4da3ff}",
      ".sec-teal{border-left-color:#21c354;background:rgba(33,195,84,0.09)}",
      ".sec-amber{border-left-color:#ffa421;background:rgba(255,164,33,0.09)}",
      ".sec-error{border-left-color:#ff4b4b;background:rgba(255,75,75,0.09)}",
      ".head{font-size:17px;font-weight:600;margin:22px 0 4px}",
      ".muted{color:#a3a8b8;font-size:12px}",
      "</style></head><body>",
    ];
    for (const entry of $runs) {
      parts.push(
        `<div class="head">${escapeHtml(entry.result.title)}</div>`,
        `<div class="muted">${escapeHtml(entry.datasetId)} · ${new Date(entry.ts).toLocaleString()}${entry.result.cached ? " · cached" : ""}</div>`
      );
      if (entry.result.provenance) {
        parts.push(`<div class="muted">${escapeHtml(provenanceLine(entry.result.provenance))}</div>`);
      }
      for (const b of entry.result.blocks) {
        if (isCallout(b)) {
          // A fenced block (a script's show()) keeps its spacing and drops the fence.
          const fenced = /^```\n([\s\S]*)\n```$/.exec(b.content);
          parts.push(fenced
            ? `<pre>${escapeHtml(fenced[1])}</pre>`
            : `<div class="sec ${calloutSec(b.type)}">${escapeHtml(b.content).replace(/\n/g, "<br>")}</div>`);
        } else if (isTable(b)) {
          const [header, ...rows] = tableText(b, $numberStyle);
          parts.push(`<div class="head">${escapeHtml(b.title)}</div><table>`);
          parts.push("<tr>" + header.map((h) => `<th>${escapeHtml(h)}</th>`).join("") + "</tr>");
          for (const row of rows) {
            parts.push("<tr>" + row.map((cell) => `<td>${escapeHtml(cell)}</td>`).join("") + "</tr>");
          }
          parts.push("</table>");
        } else if (isFigure(b)) {
          const img = plotlyPngCache.get(entry.id + b.title);
          if (img) {
            parts.push(`<div class="head">${escapeHtml(b.title)}</div><img src="${escapeHtml(img)}" style="max-width:700px" alt="">`);
          } else {
            parts.push(`<div class="head">${escapeHtml(b.title)}</div><div class="muted">(figure not rendered)</div>`);
          }
        }
      }
    }
    parts.push("</body></html>");
    saveText("statistics-output.html", parts.join(""), "text/html")
      .catch((e) => console.error("HTML export failed", e));
  }

  function escapeHtml(s: string): string {
    return s
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }


  // The profiler refits the model, so it loads only when its panel is opened.
  let profilerOpen = $state<Record<string, boolean>>({});

  // "Copy code": R (or Python) that reproduces the analysis outside the app.
  let codeNote = $state<Record<string, string>>({});
  async function copyCode(entry: RunEntry) {
    try {
      const own = entry.result.syntax;
      const code = own?.code
        ? own.code
        : (await analysisCode({ test_id: entry.testId, dataset_id: entry.datasetId, params: entry.params })).code;
      await navigator.clipboard.writeText(code);
      codeNote[entry.id] = (own?.code ? own.language === "r" : code.startsWith("# R")) ? "R code copied" : "Python code copied";
    } catch (e) {
      codeNote[entry.id] = `Could not copy code: ${e}`;
    }
    setTimeout(() => delete codeNote[entry.id], 4000);
  }

  // "Open in model builder": the same model in the builder dialog, prefilled.
  function openInBuilder(entry: RunEntry) {
    const target = entry.result.open_in;
    if (!target) return;
    activeDatasetId.set(entry.datasetId);
    pendingParams.set({ testId: target.test_id, params: target.params });
    pendingTestId.set(target.test_id);
    currentPage.set("analyze");
  }
</script>

<h2>Output</h2>

{#if $earlierOutput.count > 0}
  <div class="earlier" role="status">
    <span>
      {$earlierOutput.count} result{$earlierOutput.count === 1 ? "" : "s"} from earlier sessions
      {$earlierOutput.count === 1 ? "is" : "are"} saved.
      {#if $earlierOutput.autosavePaused}
        Autosave to {$earlierOutput.autosavePaused} is paused until you import them.
      {/if}
    </span>
    <button class="secondary small" onclick={importEarlier} disabled={earlierBusy}>Import them</button>
    <button
      class="ghost small {earlierConfirmDelete ? 'danger' : ''}"
      onclick={deleteEarlier}
      onblur={() => (earlierConfirmDelete = false)}
      disabled={earlierBusy}
    >
      {earlierConfirmDelete ? "Delete for good?" : "Delete them"}
    </button>
  </div>
{/if}

<details class="project-extras">
  <summary>Project notes, autosave and reproducibility</summary>
  <label class="block">
    Notes (saved with the project{notesSaved ? "" : "; saving…"})
    <textarea rows="3" bind:value={notes} oninput={notesChanged}
      placeholder="Aims, decisions, what each analysis is for"></textarea>
  </label>
  <div class="row">
    <label>
      Autosave file
      <input type="text" bind:value={autosavePath} placeholder="C:\Users\me\Documents\study.mishkah" />
    </label>
    <button class="ghost small" onclick={() => applyAutosave()} disabled={!autosavePath.trim()}>Autosave here</button>
    {#if autosaveActive}
      <button class="ghost small" onclick={() => applyAutosave(true)}>Stop autosave</button>
    {/if}
  </div>
  <div class="row">
    <button class="ghost small" onclick={runVerify} disabled={verifying || $runs.length === 0}>
      {verifying ? "Re-running…" : "Verify: re-run every result"}
    </button>
    {#if report}
      <span>
        {report.counts.identical ?? 0} identical, {report.counts.same ?? 0} equal to 9 digits,
        {report.counts.differs ?? 0} differ, {report.counts.error ?? 0} failed, {report.counts.skipped ?? 0} skipped.
      </span>
    {/if}
  </div>
  {#if report}
    <ul class="verify">
      {#each report.entries.filter((e) => e.status === "differs" || e.status === "error") as e}
        <li class="sync-error">{e.title}: {e.status}{e.detail ? ` (${e.detail})` : ""}</li>
      {/each}
    </ul>
  {/if}
</details>

<div class="project-bar">
  <button
    class="ghost small"
    onclick={saveProject}
    disabled={projectBusy || !(storeHasContent || $runs.length > 0 || notes.trim())}
  >
    Save project…
  </button>
  <button
    class="ghost small {confirmOpen ? 'danger' : ''}"
    onclick={requestOpenProject}
    disabled={projectBusy}
  >
    {confirmOpen ? "Replace current output?" : "Open project…"}
  </button>
  <input
    bind:this={projectInput}
    type="file"
    accept=".mishkah,.sdproj"
    class="sr-only"
    tabindex="-1"
    onchange={openProject}
  />
  <span class="muted">
    {#if $outputSyncError}
      <span class="sync-error">Output not saved: {$outputSyncError}</span>
    {:else if projectMessage}
      <span class={projectMessage.kind === "error" ? "sync-error" : ""}>{projectMessage.text}</span>
    {:else}
      Results are saved automatically. Each launch starts with an empty page.
    {/if}
  </span>
  <span class="project-bar-end"><NumberStyleSelect /></span>
</div>

{#if osProject}
  <div class="project-bar os-project" role="alert">
    <span>Open <strong>{osProject.name}</strong>? It replaces the current output.</span>
    <button class="ghost small danger" onclick={confirmOsProject} disabled={projectBusy}>Open project</button>
    <button class="ghost small" onclick={() => (osProject = null)}>Cancel</button>
  </div>
{/if}

{#if saveQuestion}
  <SaveProjectDialog datasets={saveQuestion.datasets} onanswer={saveQuestion.answer} />
{/if}

{#if $runs.length === 0}
  <div class="sec sec-blue">No results yet. Run an analysis from the Analyze tab.</div>
{:else}
  <div class="output-layout">
    <div class="tree">
      <div class="tree-head">
        Runs ({$runs.length})
        <button class="ghost small" onclick={exportHtml}>Export HTML</button>
      </div>
      {#each $runs as entry (entry.id)}
        <button
          class="tree-item"
          onclick={() => scrollToRun(entry.id)}
          onfocus={() => scrollToRun(entry.id)}
        >
          <span class="tree-title"><InlineText text={entry.result.title} /></span>
          <span class="muted">
            {entry.datasetId} · {entryTime(entry.ts)}
            {entry.result.cached ? " · cached" : ""}
          </span>
        </button>
      {/each}
    </div>

    <div class="stream">
      {#each $runs as entry (entry.id)}
        <svelte:boundary>
          <div id={`run-${entry.id}`} class="run">
          <div class="result-head">
            <strong><InlineText text={entry.result.title} /></strong>
            <ValidationBadge validation={entry.result.validation} />
            {#if entry.result.cached}
              <span class="badge">cached</span>
            {/if}
            <span class="muted">
              {entry.datasetId} · {new Date(entry.ts).toLocaleString()}
            </span>
            <span class="spacer"></span>
            {#if entry.testId !== "graph"}
              <AddToReportButton build={() => runTableBlocks(entry)} />
            {/if}
            {#if entry.testId !== "graph"}
              <button class="ghost small" onclick={() => rerun(entry)}>Re-run</button>
            {/if}
            <button
              class="ghost small"
              onclick={() => (collapsed[entry.id] = !collapsed[entry.id])}
            >
              {collapsed[entry.id] ? "Expand" : "Collapse"}
            </button>
            <button
              class="ghost small {confirmRemoveId === entry.id ? 'danger' : ''}"
              onclick={() => requestRemove(entry.id)}
            >
              {confirmRemoveId === entry.id ? "Confirm remove?" : "Remove"}
            </button>
          </div>

          {#if !collapsed[entry.id]}
            <ValidityCautions cautions={entry.result.cautions ?? []} entry={entry} />

            <BlockRenderer blocks={entry.result.blocks} cacheKey={entry.id} />

            {#if entry.testId === "r_linear_model" || entry.testId === "r_generalized_linear_model"}
              <details class="checklist" ontoggle={(e) => (profilerOpen[entry.id] = e.currentTarget.open)}>
                <summary>Prediction profiler</summary>
                {#if profilerOpen[entry.id]}
                  <ProfilerPanel testId={entry.testId} datasetId={entry.datasetId} params={entry.params} />
                {/if}
              </details>
            {/if}

            {#if entry.result.checklist}
              <details class="checklist">
                <summary>{entry.result.checklist.title}</summary>
                <ul>
                  {#each entry.result.checklist.items as item}<li>{item}</li>{/each}
                </ul>
              </details>
            {/if}

            <div class="open-in">
              <button class="ghost small" onclick={() => copyCode(entry)}>
                {codeNote[entry.id] ?? "Copy code"}
              </button>
            </div>

            {#if entry.result.open_in}
              <div class="open-in">
                <button class="secondary small" onclick={() => openInBuilder(entry)}>
                  Open in model builder: {entry.result.open_in.name}
                </button>
              </div>
            {/if}

            {#if entry.result.steps?.length}
              <StepByStepPanel steps={entry.result.steps ?? null} />
            {/if}
            {#if entry.result.validation}
              <div class="validation-line"><ValidationBadge validation={entry.result.validation} evidence /></div>
            {/if}

            {#if entry.result.provenance}
              <div
                class="provenance muted"
                class:fallback={!!entry.result.provenance.fallback_reason}
              >
                {provenanceLine(entry.result.provenance)}
              </div>
            {/if}
          {/if}
          </div>

          {#snippet failed(error: unknown, reset: () => void)}
            <div class="run">
              <div class="result-head">
                <strong>Render error</strong>
                <span class="spacer"></span>
                <button class="ghost small" onclick={reset}>Retry render</button>
              </div>
              <div class="sec sec-error">This result contains a value that failed to render ({error instanceof Error ? error.message : String(error)}). Removing or re-running it clears the error.</div>
            </div>
          {/snippet}
        </svelte:boundary>
      {/each}
    </div>
  </div>
{/if}

<style>
  /* The run list and the results scroll separately; the pair fills the window
     once the page has scrolled past the notes and project bar above it. */
  .output-layout {
    display: flex;
    gap: 18px;
    align-items: stretch;
    position: sticky;
    top: 0;
    height: calc(100vh - 52px);
    min-height: 320px;
  }

  .tree {
    width: clamp(190px, 24%, 250px);
    flex-shrink: 0;
    display: flex;
    flex-direction: column;
    gap: 6px;
    overflow-y: auto;
    overscroll-behavior: contain;
    padding-right: 4px;
  }

  .tree-head {
    position: sticky;
    top: 0;
    z-index: 1;
    background: var(--bg);
    padding-bottom: 4px;
  }

  .tree-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-weight: 600;
    margin-bottom: 4px;
  }

  .tree-item {
    background: rgba(38, 39, 48, 0.5);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: var(--radius);
    padding: 8px 12px;
    text-align: left;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .tree-item:hover {
    border-color: var(--accent);
  }

  .tree-title {
    font-weight: 600;
    font-size: 13px;
  }

  .stream {
    flex: 1;
    min-width: 0;
    overflow-y: auto;
    overscroll-behavior: contain;
    padding-right: 6px;
  }

  @media (max-width: 760px) {
    .output-layout { flex-direction: column; height: auto; position: static; }
    .tree { width: auto; max-height: 30vh; }
    .stream { overflow: visible; }
  }

  .run {
    margin-bottom: 26px;
  }

  /* Title and meta first; the action buttons drop to their own line when the
     results column is narrow instead of squashing into two-line buttons. */
  .result-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 10px;
    margin: 6px 0 10px;
    font-size: 16px;
  }

  .result-head :global(button) {
    white-space: nowrap;
  }

  .badge {
    background: rgba(76, 120, 168, 0.25);
    color: #8fb8e8;
    border-radius: 20px;
    padding: 2px 10px;
    font-size: 11px;
  }

  .spacer {
    flex: 1;
  }

  .muted {
    color: var(--muted);
    font-size: 12px;
  }

  .project-bar {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
    margin: -4px 0 14px;
  }

  .project-bar-end {
    margin-left: auto;
  }

  .sync-error {
    color: var(--amber);
  }

  .earlier {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 12px;
    padding: 10px 14px;
    margin: 0 0 14px;
    border: 1px solid var(--border-soft);
    border-radius: 8px;
  }

  .earlier span {
    flex: 1 1 260px;
  }

  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
    white-space: nowrap;
  }

  .provenance {
    margin-top: 8px;
    padding-top: 6px;
    border-top: 1px solid var(--border);
  }

  .provenance.fallback {
    color: var(--amber);
  }

  .small {
    padding: 4px 10px;
    font-size: 12px;
  }

  pre {
    font-family: var(--font-mono);
    font-size: 13px;
    white-space: pre-wrap;
  }
  .open-in { margin: 0.5rem 0 0.75rem; }
  .project-extras { margin: 0.5rem 0 1rem; }
  .project-extras .row { display: flex; gap: 0.5rem; align-items: end; flex-wrap: wrap; margin-top: 0.5rem; }
  .project-extras textarea, .project-extras input[type="text"] { width: 100%; min-width: 18rem; }
  .project-extras .block { display: block; margin-top: 0.5rem; }
  .verify { margin: 0.25rem 0 0 1rem; }
  .checklist { margin: 0.5rem 0; font-size: 0.9rem; }
  .checklist summary { cursor: pointer; font-weight: 600; }
  .checklist ul { margin: 0.35rem 0 0 1.2rem; }
  .validation-line { margin: 0.5rem 0; }
</style>
