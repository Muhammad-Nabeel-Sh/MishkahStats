<script lang="ts">
  // A small panel at the bottom right while an update is pending. It is a
  // status, not a dialog: it never takes focus and the app stays usable.
  // `inline` renders the same message and actions inside the About screen,
  // where they stay available after "Later".
  import {
    updateState,
    noticeVisible,
    dismissNotice,
    downloadUpdate,
    restartToUpdate,
  } from "../updates";
  import { externalLink } from "../openExternal";

  // Install kinds that can't replace themselves get the release page instead.
  const LINK_ONLY = ["msi", "dev"];

  let { inline = false }: { inline?: boolean } = $props();

  const s = $derived($updateState);
  const linkOnly = $derived(s.installKind !== undefined && LINK_ONLY.includes(s.installKind));
  const percent = $derived(
    s.total ? Math.min(100, Math.round(((s.received ?? 0) / s.total) * 100)) : undefined,
  );
  // An install that failed says to restart; only a failed download is retried here.
  const pending = $derived(
    s.phase === "available" || s.phase === "downloading" || s.phase === "ready" ||
      (s.phase === "error" && s.version !== undefined),
  );
  const shown = $derived(inline ? pending : $noticeVisible);
  const canRetry = $derived(
    s.phase === "error" && !linkOnly && !/restart/i.test(s.error ?? ""),
  );

  function update() {
    // The failure is shown through updateState; nothing more to do here.
    downloadUpdate().catch(() => {});
  }
</script>

{#if shown}
  <div class="notice" class:inline role={inline ? undefined : "status"}>
    {#if s.phase === "ready"}
      <p class="title">Mishkah Stats {s.version} is ready to install</p>
    {:else}
      <p class="title">Mishkah Stats {s.version} is available</p>
    {/if}

    {#if s.phase === "downloading"}
      <div
        class="track"
        role="progressbar"
        aria-label="Downloading the update"
        aria-valuemin="0"
        aria-valuemax="100"
        aria-valuenow={percent}
      >
        <div class="fill" class:indeterminate={percent === undefined} style:width={percent === undefined ? undefined : `${percent}%`}></div>
      </div>
      <p class="detail">{percent === undefined ? "Downloading…" : `Downloading… ${percent}%`}</p>
    {:else if s.phase === "error"}
      <p class="detail error">{s.error}</p>
    {/if}

    <div class="actions">
      {#if s.phase === "available" && linkOnly}
        <a class="btn primary" href={s.notesUrl} target="_blank" rel="noreferrer" onclick={externalLink}>Download page</a>
      {:else if s.phase === "available"}
        <button class="btn primary" onclick={update}>Update</button>
      {:else if s.phase === "ready"}
        <button class="btn primary" onclick={() => void restartToUpdate()}>Restart to update</button>
      {:else if canRetry}
        <button class="btn primary" onclick={update}>Update again</button>
      {/if}
      {#if s.notesUrl && !linkOnly}
        <a class="btn link" href={s.notesUrl} target="_blank" rel="noreferrer" onclick={externalLink}>What's new</a>
      {/if}
      {#if !inline}
        <button class="btn" onclick={dismissNotice}>Later</button>
      {/if}
    </div>
  </div>
{/if}

<style>
  .notice {
    position: fixed;
    right: 18px;
    bottom: 18px;
    z-index: 90;
    width: 300px;
    padding: 14px 16px 12px;
    border-radius: 12px;
    background: rgba(23, 25, 35, 0.92);
    -webkit-backdrop-filter: blur(14px);
    backdrop-filter: blur(14px);
    border: 1px solid rgba(255, 196, 92, 0.22);
    box-shadow: 0 18px 40px rgba(0, 0, 0, 0.45);
    font-family: var(--font-ui);
    color: var(--text);
    animation: rise 0.3s cubic-bezier(0.22, 1, 0.36, 1) both;
  }

  .notice.inline {
    position: static;
    width: auto;
    padding: 0;
    background: none;
    -webkit-backdrop-filter: none;
    backdrop-filter: none;
    border: none;
    box-shadow: none;
    animation: none;
  }

  .notice.inline .actions {
    justify-content: center;
  }

  .title {
    margin: 0 0 8px;
    font-size: 13.5px;
    font-weight: 600;
    line-height: 1.4;
  }

  .detail {
    margin: 6px 0 0;
    font-size: 12.5px;
    color: var(--muted);
    line-height: 1.45;
  }

  .detail.error {
    color: #ffb08a;
  }

  .track {
    height: 3px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.08);
    overflow: hidden;
  }

  .fill {
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, #ffc45c, #ffa421);
    transition: width 0.2s ease;
  }

  .fill.indeterminate {
    width: 36%;
    animation: beam 1.6s cubic-bezier(0.65, 0.05, 0.36, 1) infinite;
  }

  .actions {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 8px;
    margin-top: 12px;
  }

  .btn {
    background: rgba(38, 39, 48, 0.35);
    border: 1px solid rgba(255, 255, 255, 0.1);
    color: var(--text);
    border-radius: 10px;
    padding: 5px 14px;
    font: inherit;
    font-size: 12.5px;
    font-weight: 600;
    text-decoration: none;
    cursor: pointer;
  }

  .btn:hover {
    background: rgba(255, 255, 255, 0.08);
  }

  .btn.primary {
    background: rgba(255, 180, 80, 0.16);
    border-color: rgba(255, 196, 92, 0.45);
    color: #ffd58a;
  }

  .btn.primary:hover {
    background: rgba(255, 180, 80, 0.26);
  }

  .btn.link {
    border-color: transparent;
    background: transparent;
    color: var(--muted);
  }

  .btn:focus-visible {
    outline: 2px solid #ffc45c;
    outline-offset: 2px;
  }

  @keyframes rise {
    from { opacity: 0; transform: translateY(10px); }
    to { opacity: 1; transform: translateY(0); }
  }
  @keyframes beam {
    0% { transform: translateX(-120%); }
    100% { transform: translateX(300%); }
  }

  @media (prefers-reduced-motion: reduce) {
    .notice,
    .fill.indeterminate {
      animation: none;
    }
    .fill {
      transition: none;
    }
  }
</style>
