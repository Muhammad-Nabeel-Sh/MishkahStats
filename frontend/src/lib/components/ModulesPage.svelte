<script lang="ts">
  import { tt } from "../i18n";
  // Analysis modules (engine/module_sdk.py): list, install from a .zip, remove.
  import { onMount } from "svelte";
  import { engineBase, engineFetch } from "../api";

  type Mod = { test_id: string; id: string; name: string; version: string; author?: string; license?: string;
               description?: string; source: string };
  let modules = $state<Mod[]>([]);
  let problems = $state<Record<string, string>>({});
  let message = $state("");
  let input = $state<HTMLInputElement | null>(null);

  async function load() {
    const res = await engineFetch(`${engineBase()}/api/modules`);
    const out = await res.json();
    modules = out.modules;
    problems = out.problems;
  }

  async function install(e: Event) {
    const file = (e.currentTarget as HTMLInputElement).files?.[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    const res = await engineFetch(`${engineBase()}/api/modules/install`, { method: "POST", body: form });
    message = res.ok ? `Installed ${(await res.json()).name}.` : `Not installed: ${(await res.json()).detail}`;
    if (input) input.value = "";
    await load();
  }

  async function remove(id: string) {
    const res = await engineFetch(`${engineBase()}/api/modules/${encodeURIComponent(id)}`, { method: "DELETE" });
    message = res.ok ? `Removed ${id}.` : `Could not remove ${id}.`;
    await load();
  }

  onMount(load);
</script>

<h2>{$tt("Analysis Modules")}</h2>
<p class="muted">
  Modules add analyses to the app: a folder with a <code>module.json</code> manifest and a Python file, zipped.
  They appear in the Analyze page under <strong>Modules</strong>. A module runs with the app's permissions, like an
  R package: install only modules you trust.
</p>
<label class="install">Install a module (.zip)
  <input bind:this={input} type="file" accept=".zip" onchange={install} />
</label>
{#if message}<p>{message}</p>{/if}

<table class="block-table">
  <thead><tr><th>Module</th><th>Version</th><th>Author</th><th>License</th><th>Source</th><th></th></tr></thead>
  <tbody>
    {#each modules as m (m.test_id)}
      <tr>
        <td><strong>{m.name}</strong><br /><span class="muted">{m.description ?? ""}</span></td>
        <td>{m.version}</td><td>{m.author ?? ""}</td><td>{m.license ?? ""}</td><td>{m.source}</td>
        <td>{#if m.source === "installed"}<button class="ghost small" onclick={() => remove(m.id)}>Remove</button>{/if}</td>
      </tr>
    {/each}
  </tbody>
</table>

{#if Object.keys(problems).length}
  <h3>Modules that did not load</h3>
  <ul>{#each Object.entries(problems) as [name, why]}<li><code>{name}</code>: {why}</li>{/each}</ul>
{/if}

<style>
  .install { display: grid; gap: 4px; margin: 12px 0; max-width: 24rem; }
</style>
