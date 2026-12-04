<script lang="ts">
  // How well an analysis is checked: Validated / Cross-checked / Experimental
  // (engine/validation_tiers.py; docs/VALIDATION_TIERS.md lists the evidence).
  let { validation, evidence = false }: {
    validation?: { tier: string; label: string; meaning: string; evidence?: string[] } | null;
    evidence?: boolean;
  } = $props();
</script>

{#if validation}
  <span class="vbadge {validation.tier}" title={validation.meaning} aria-label={`${validation.label}: ${validation.meaning}`}>
    {validation.tier === "validated" ? "✓" : validation.tier === "cross-checked" ? "≈" : "!"} {validation.label}
  </span>
  {#if evidence && validation.evidence?.length}
    <details class="vevidence">
      <summary>Evidence ({validation.evidence.length})</summary>
      <ul>{#each validation.evidence as e}<li>{e}</li>{/each}</ul>
    </details>
  {:else if evidence && validation.tier === "experimental"}
    <span class="vnote">{validation.meaning}</span>
  {/if}
{/if}

<style>
  .vbadge {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 0.74rem;
    font-weight: 600;
    padding: 1px 8px;
    border-radius: 10px;
    border: 1px solid currentColor;
    white-space: nowrap;
    vertical-align: middle;
  }
  .validated { color: var(--green, #21c354); }
  .cross-checked { color: var(--blue, #4da3ff); }
  .experimental { color: var(--amber, #ffa421); }
  .vevidence { display: inline-block; margin-left: 8px; font-size: 0.8rem; }
  .vevidence ul { margin: 4px 0 0 18px; padding: 0; }
  .vnote { margin-left: 8px; font-size: 0.8rem; color: var(--muted); }
</style>
