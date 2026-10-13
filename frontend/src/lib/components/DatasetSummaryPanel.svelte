<script lang="ts">
  import type { DatasetSummary, VariableInfo, VariableSummary } from "../types";

  let {
    summary,
    variables = [],
    loading = false,
  }: {
    summary: DatasetSummary | null;
    variables?: VariableInfo[];
    loading?: boolean;
  } = $props();

  type Row = VariableSummary & { label: string; measure: string };

  let sortKey = $state<keyof Row>("name");
  let sortDir = $state<"asc" | "desc">("asc");

  const rows = $derived.by(() => {
    if (!summary) return [] as Row[];
    const meta = new Map(variables.map((v) => [v.name, v]));
    const merged: Row[] = summary.variables.map((v) => ({
      ...v,
      label: meta.get(v.name)?.label ?? v.name,
      measure: meta.get(v.name)?.measure ?? "",
    }));
    const dir = sortDir === "asc" ? 1 : -1;
    return merged.sort((a, b) => {
      const av = (a[sortKey] ?? "") as string | number;
      const bv = (b[sortKey] ?? "") as string | number;
      if (typeof av === "number" && typeof bv === "number") {
        return (av - bv) * dir;
      }
      return String(av).localeCompare(String(bv)) * dir;
    });
  });

  function toggleSort(key: keyof Row) {
    if (sortKey === key) sortDir = sortDir === "asc" ? "desc" : "asc";
    else {
      sortKey = key;
      sortDir = "asc";
    }
  }

  function arrow(key: keyof Row): string {
    return sortKey === key ? (sortDir === "asc" ? " ▲" : " ▼") : "";
  }

  function fmtPct(v: number | null): string {
    return v == null ? "—" : `${v.toFixed(1)}%`;
  }

  function fmt(v: string | number | null): string {
    return v === null || v === "" ? "—" : String(v);
  }

  const headers: { key: keyof Row; label: string }[] = [
    { key: "label", label: "Variable" },
    { key: "type", label: "Type" },
    { key: "measure", label: "Measure" },
    { key: "null_pct", label: "Missing" },
    { key: "distinct", label: "Distinct" },
    { key: "min", label: "Min" },
    { key: "max", label: "Max" },
    { key: "mean", label: "Mean" },
    { key: "std", label: "Std" },
    { key: "q25", label: "Q25" },
    { key: "median", label: "Median" },
    { key: "q75", label: "Q75" },
  ];
</script>

<div class="summary">
  <div class="summary-head">
    <!-- <h3>Column summary</h3> -->
    {#if summary}
      <span class="muted"
        >{summary.n.toLocaleString()} rows · {summary.variables.length} columns</span
      >
    {/if}
  </div>

  {#if loading}
    <p class="muted">Computing column statistics…</p>
  {:else if !summary || rows.length === 0}
    <p class="muted">No columns to summarise.</p>
  {:else}
    <div class="table-wrap">
      <table class="block-table">
        <thead>
          <tr>
            {#each headers as h (h.key)}
              <th
                scope="col"
                class:num={h.key !== "label" &&
                  h.key !== "type" &&
                  h.key !== "measure"}
                role="button"
                tabindex="0"
                onclick={() => toggleSort(h.key)}
                onkeydown={(e) =>
                  (e.key === "Enter" || e.key === " ") && toggleSort(h.key)}
              >
                {h.label}{arrow(h.key)}
              </th>
            {/each}
          </tr>
        </thead>
        <tbody>
          {#each rows as r (r.name)}
            <tr>
              <td>
                <strong>{r.label}</strong>
                {#if r.label !== r.name}
                  <span class="muted small"> ({r.name})</span>
                {/if}
              </td>
              <td>{r.type}</td>
              <td class="muted">{r.measure || "—"}</td>
              <td class="num">{fmtPct(r.null_pct)}</td>
              <td class="num">{fmt(r.distinct)}</td>
              <td class="num">{fmt(r.min)}</td>
              <td class="num">{fmt(r.max)}</td>
              <td class="num">{fmt(r.mean)}</td>
              <td class="num">{fmt(r.std)}</td>
              <td class="num">{fmt(r.q25)}</td>
              <td class="num">{fmt(r.median)}</td>
              <td class="num">{fmt(r.q75)}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {/if}
</div>

<style>
  .summary-head {
    display: flex;
    align-items: baseline;
    gap: 10px;
    flex-wrap: wrap;
  }
  .summary-head h3 {
    margin: 0;
  }
  .muted {
    color: var(--muted);
    font-size: 12.5px;
  }
  .small {
    font-size: 11.5px;
  }
  .table-wrap {
    overflow: auto;
    margin-top: 10px;
  }
  th[role="button"] {
    cursor: pointer;
    user-select: none;
    white-space: nowrap;
  }
  th[role="button"]:hover {
    color: var(--text);
  }
  .num {
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
  td.num {
    white-space: nowrap;
  }
</style>
