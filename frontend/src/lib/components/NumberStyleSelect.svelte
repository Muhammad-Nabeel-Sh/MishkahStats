<script lang="ts">
  import { numberStyle } from "../stores";
  import { NUMBER_STYLES } from "../tableUtils";

  const hint = $derived(NUMBER_STYLES.find((s) => s.value === $numberStyle)?.hint ?? "");
</script>

<label class="number-style" title={hint}>
  <span>Number style</span>
  <select bind:value={$numberStyle} aria-describedby="number-style-hint">
    {#each NUMBER_STYLES as s (s.value)}
      <option value={s.value}>{s.label}</option>
    {/each}
  </select>
  <span id="number-style-hint" class="sr-only">{hint}</span>
</label>

<style>
  .number-style {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    color: var(--muted);
  }
  select {
    font-size: 12px;
    padding: 3px 6px;
  }
  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
    white-space: nowrap;
  }
</style>
