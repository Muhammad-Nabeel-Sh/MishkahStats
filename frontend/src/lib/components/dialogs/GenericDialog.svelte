<script lang="ts">
  import { getJob, getLevels, getMeta, submitJob } from "../../api";
  import { currentPage, runs } from "../../stores";
  import type {
    DatasetMeta,
    SpecField,
    TestInfo,
    VariableInfo,
  } from "../../types";

  let { test, datasetId }: { test: TestInfo; datasetId: string } = $props();

  let meta = $state<DatasetMeta | null>(null);
  let levelOptions = $state<Record<string, unknown[]>>({});
  let params = $state<Record<string, unknown>>({});
  let error = $state("");
  let running = $state(false);
  let elapsed = $state(0);
  let elapsedTimer: ReturnType<typeof setInterval> | null = null;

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
          if (f.kind === "variables") {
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
      if (f.kind === "variables") {
        const min = f.min ?? 2;
        if (((v as string[]) ?? []).length < min) return false;
        continue;
      }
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

  async function run() {
    running = true;
    elapsed = 0;
    error = "";
    elapsedTimer = setInterval(() => (elapsed += 1), 1000);
    try {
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
      {:else if f.kind === "variables"}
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

  <div style="margin-top: 16px">
    <button onclick={run} disabled={running || !canRun()}>
      {running
        ? elapsed < 2
          ? "Running…"
          : `Running… ${elapsed}s`
        : "Run analysis"}
    </button>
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
</style>
