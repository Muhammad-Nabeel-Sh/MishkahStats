<script lang="ts">
  import { getJob, getLevels, getMeta, previewPrep, submitJob } from "../../api";
  import type { PrepPreview } from "../../api";
  import { currentPage, runs } from "../../stores";
  import type {
    DatasetMeta,
    SpecField,
    TestInfo,
    VariableInfo,
  } from "../../types";

  let { test, datasetId, onPrepApplied }: {
    test: TestInfo;
    datasetId: string;
    onPrepApplied?: () => void;
  } = $props();

  let meta = $state<DatasetMeta | null>(null);
  let levelOptions = $state<Record<string, unknown[]>>({});
  let params = $state<Record<string, unknown>>({});
  let error = $state("");
  let running = $state(false);
  let elapsed = $state(0);
  let elapsedTimer: ReturnType<typeof setInterval> | null = null;

  // Preparation preview flow
  const isPrep = $derived(test.kind === "prep");
  const previewable = $derived(test.previewable ?? true);
  let previewing = $state(false);
  let preview = $state<PrepPreview | null>(null);
  let previewError = $state("");

  const spec = $derived(test.spec ?? { roles: [], levels: [], options: [] });
  const allFields = $derived<SpecField[]>([
    ...spec.roles,
    ...spec.levels,
    ...spec.options,
  ]);

  $effect(() => {
    const id = datasetId;
    meta = null;
    levelOptions = {};
    params = {};
    error = "";
    getMeta(id)
      .then((m) => {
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
      })
      .catch((e) => (error = String(e)));
  });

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
    for (const lf of spec.levels) {
      if (lf.from === f.name) {
        levelOptions[lf.name] = [];
        params[lf.name] = null;
        if (value) {
          try {
            const res = await getLevels(datasetId, value);
            levelOptions[lf.name] = res.levels;
            params[lf.name] = res.levels[0] ?? null;
          } catch (e) {
            error = String(e);
          }
        }
      }
    }
  }

  function canRun(): boolean {
    for (const f of spec.roles) {
      const v = params[f.name];
      if (f.kind === "variables" || f.kind === "variables_multi") {
        const min = f.min ?? (f.kind === "variables" ? 2 : 1);
        if (((v as string[]) ?? []).length < min) return false;
        continue;
      }
      if (f.required && (v === undefined || v === null || v === ""))
        return false;
    }
    for (const f of spec.options) {
      const v = params[f.name];
      if (f.required && (v === undefined || v === null || v === ""))
        return false;
    }
    return true;
  }

  function toggleVariable(f: SpecField, name: string, checked: boolean) {
    const cur = (params[f.name] as string[]) ?? [];
    if (checked && !cur.includes(name)) {
      params[f.name] = [...cur, name];
    } else if (!checked && cur.includes(name)) {
      params[f.name] = cur.filter((x) => x !== name);
    }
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
    for (const [k, v] of Object.entries(params)) {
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

  async function run() {
    running = true;
    elapsed = 0;
    error = "";
    elapsedTimer = setInterval(() => (elapsed += 1), 1000);
    try {
      const clean = collectParams();
      console.log("[dialog] analyze params:", clean);
      const { job_id } = await submitJob({
        test_id: test.id,
        dataset_id: datasetId,
        params: clean,
      });
      let result;
      for (;;) {
        await new Promise((r) => setTimeout(r, 500));
        const job = await getJob(job_id);
        if (job.status === "done") {
          result = job.result!;
          break;
        }
        if (job.status === "error") {
          throw new Error(job.error ?? "Analysis failed.");
        }
      }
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
        },
      ]);
      currentPage.set("output");
      if (isPrep && onPrepApplied) onPrepApplied();
    } catch (e) {
      error = String(e);
    } finally {
      if (elapsedTimer) clearInterval(elapsedTimer);
      elapsedTimer = null;
      running = false;
    }
  }
</script>

<div class="card">
  <h3>{test.name}</h3>
  {#if error}
    <div class="sec sec-error">{error}</div>
  {/if}

  <div class="dialog-grid">
    {#each allFields as f (f.name)}
      {#if f.kind === "number"}
        <div>
          <label for={`f-${f.name}`}>{f.label}</label>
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
          <label for={`f-${f.name}`}>{f.label}</label>
          <select id={`f-${f.name}`} bind:value={params[f.name]}>
            {#each f.options ?? [] as o (o.value)}
              <option value={o.value}>{o.label}</option>
            {/each}
          </select>
        </div>
      {:else if f.kind === "variables" || f.kind === "variables_multi"}
        <div>
          <label>{f.label}</label>
          <div class="var-checks">
            {#each varsFor(f) as v (v.name)}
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
                <span>{v.name}</span>
              </label>
            {/each}
          </div>
        </div>
      {:else if f.kind === "text"}
        <div>
          <label for={`f-${f.name}`}>{f.label}</label>
          {#if f.multiline}
            <textarea
              id={`f-${f.name}`}
              rows="3"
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
        </div>
      {:else if f.kind === "checkbox"}
        <div>
          <label class="var-check" for={`f-${f.name}`}>
            <input
              id={`f-${f.name}`}
              type="checkbox"
              bind:checked={params[f.name] as boolean}
            />
            <span>{f.label}</span>
          </label>
        </div>
      {:else if f.kind === "radio"}
        <div>
          <label>{f.label}</label>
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
          <label for={`f-${f.name}`}>{f.label}</label>
          <select id={`f-${f.name}`} bind:value={params[f.name]}>
            <option value={null}>Select…</option>
            {#each levelOptions[f.name] ?? [] as l (String(l))}
              <option value={l as string}>{String(l)}</option>
            {/each}
          </select>
        </div>
      {:else}
        <div>
          <label for={`f-${f.name}`}>{f.label}</label>
          <select
            id={`f-${f.name}`}
            value={String(params[f.name] ?? "")}
            onchange={(e) =>
              onRoleChange(f, (e.target as HTMLSelectElement).value)}
          >
            <option value="">Select…</option>
            {#each varsFor(f) as v (v.name)}
              <option value={v.name}>{v.name}</option>
            {/each}
          </select>
        </div>
      {/if}
    {/each}
  </div>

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
    {#if isPrep && previewable !== false}
      {#if preview && preview.ok}
        <button onclick={run} disabled={running}>Apply changes</button>
        <button class="secondary" onclick={cancelPreview} disabled={running}>Cancel</button>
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
          ? elapsed < 2
            ? "Applying…"
            : `Applying… ${elapsed}s`
          : "Apply to dataset"}
      </button>
    {:else}
      <button onclick={run} disabled={running || !canRun()}>
        {running
          ? elapsed < 2
            ? "Running…"
            : `Running… ${elapsed}s`
          : "Run analysis"}
      </button>
    {/if}
  </div>
</div>

<style>
  .dialog-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 4px 18px;
  }

  .var-checks {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 14px;
    max-height: 140px;
    overflow-y: auto;
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 6px;
    padding: 6px 10px;
    background: rgba(25, 45, 220, 0.5);
    -webkit-backdrop-filter: blur(8px);
    backdrop-filter: blur(8px);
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
</style>
