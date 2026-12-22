<script lang="ts">
  // Start-up screen. The logo builds itself while the engine starts: the niche
  // appears, the bell curve draws, then the lamp at its peak is lit and its
  // light fills the room. The sequence fits inside the 1.1 s minimum display
  // time set in App.svelte; after that the flame only breathes until ready.
  //
  // In the desktop app index.html plays the same sequence (#boot, src/boot.css)
  // while the engine starts. main.ts passes on how far it got as --boot-elapsed,
  // so this screen carries on from there. Keep the two in step.
  //
  // mode "about": the same mark, wordmark and tagline over the app, with the
  // versions, links and update controls in place of the loader (opened from
  // the sidebar logo; Esc or the backdrop closes it).
  import { onMount, tick } from "svelte";
  import { createFocusTrap } from "../focus-trap";
  import { getAbout, type About } from "../api";
  import { updateState, autoCheckEnabled, checkForUpdates } from "../updates";
  import UpdateNotice from "./UpdateNotice.svelte";
  import { externalLink } from "../openExternal";
  import { LEARN_SECTIONS, learnOpen, type LearnSection } from "../learn";

  export let mode: "startup" | "about" = "startup";
  export let onClose: (() => void) | undefined = undefined;
  export let status = "Starting…";
  export let offline = false;
  export let hidden = false;
  export let onSkip: (() => void) | null = null;
  export let name = "Mishkah Stats";
  export let tagline = "The open statistics workbench";

  const uid = Math.random().toString(36).slice(2, 8);

  const SOURCE_URL = "https://github.com/Muhammad-Nabeel-Sh/MishkahStats";
  const CITATION_URL = "https://github.com/Muhammad-Nabeel-Sh/MishkahStats/blob/main/CITATION.cff";
  const LICENCE_URL = "https://www.gnu.org/licenses/agpl-3.0.html";

  let root: HTMLDivElement;
  let about: About | null = null;
  let appVersion: string | null = null;
  let loaded = false; // versions asked for; missing ones then read "unknown"
  let checked = false; // a check was started from this screen

  async function loadVersions() {
    const [fromShell, fromEngine] = await Promise.allSettled([
      "__TAURI_INTERNALS__" in window
        ? import("@tauri-apps/api/app").then((m) => m.getVersion())
        : Promise.reject(new Error("not in the desktop app")),
      getAbout(),
    ]);
    if (fromEngine.status === "fulfilled") about = fromEngine.value;
    appVersion =
      fromShell.status === "fulfilled" ? fromShell.value : (about?.app_version ?? "unknown");
    loaded = true;
  }

  // The Learn buttons open the bundled course, labs and tutorials (LearnViewer, in App.svelte).
  function openLearn(section: LearnSection) {
    if (mode === "about") onClose?.();
    learnOpen.set(section);
  }

  function checkNow() {
    checked = true;
    void checkForUpdates({ userInitiated: true });
  }

  function onKey(e: KeyboardEvent) {
    if (mode === "about" && e.key === "Escape") {
      e.preventDefault();
      onClose?.();
    }
  }

  // Close on a click outside, only when the press also started there (so
  // releasing a text selection over the backdrop doesn't close it).
  let pressedOnBackdrop = false;
  function onPress(e: PointerEvent) {
    pressedOnBackdrop = e.target === e.currentTarget;
  }
  function onBackdrop(e: MouseEvent) {
    if (pressedOnBackdrop && e.target === e.currentTarget) onClose?.();
    pressedOnBackdrop = false;
  }

  onMount(() => {
    if (mode !== "about") return;
    void loadVersions();
    const trap = createFocusTrap(root);
    void tick().then(() => root?.focus());
    return () => trap.detach();
  });

  $: rVersion = !loaded ? "…" : about?.r_version
    ? about.r_snapshot
      ? `${about.r_version} (packages from ${about.r_snapshot})`
      : about.r_version
    : "unknown";
  $: phase = $updateState.phase;
</script>

<svelte:window onkeydown={onKey} />

{#snippet mark(cls: string)}
  <svg class="mark {cls}" viewBox="0 0 128 128" fill="none" aria-hidden="true">
    <defs>
      <linearGradient id={`wall-${uid}`} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#2a2e3c" />
        <stop offset="1" stop-color="#14161e" />
      </linearGradient>
      <radialGradient id={`glow-${uid}`} cx="64" cy="48" r="58" gradientUnits="userSpaceOnUse">
        <stop offset="0" stop-color="#ffc45c" stop-opacity="0.6" />
        <stop offset="0.45" stop-color="#ffa421" stop-opacity="0.16" />
        <stop offset="1" stop-color="#ffa421" stop-opacity="0" />
      </radialGradient>
      <linearGradient id={`curve-${uid}`} x1="0" y1="0" x2="1" y2="0">
        <stop offset="0" stop-color="#4da3ff" />
        <stop offset="0.5" stop-color="#8a7bff" />
        <stop offset="1" stop-color="#21c354" />
      </linearGradient>
      <linearGradient id={`area-${uid}`} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#7a7bff" stop-opacity="0.45" />
        <stop offset="1" stop-color="#4da3ff" stop-opacity="0" />
      </linearGradient>
      <radialGradient id={`flame-${uid}`} cx="0.5" cy="0.62" r="0.6">
        <stop offset="0" stop-color="#fff6dc" />
        <stop offset="0.55" stop-color="#ffc45c" />
        <stop offset="1" stop-color="#ff9a1f" />
      </radialGradient>
      <radialGradient id={`halo-${uid}`} cx="0.5" cy="0.5" r="0.5">
        <stop offset="0" stop-color="#ffb347" stop-opacity="0.55" />
        <stop offset="1" stop-color="#ffb347" stop-opacity="0" />
      </radialGradient>
    </defs>

    <g class="niche">
      <path d="M15 114 V64 A49 49 0 0 1 113 64 V114 Z" fill={`url(#wall-${uid})`}
            stroke="#ffc45c" stroke-opacity="0.35" stroke-width="1.2" />
      <rect x="7" y="113" width="114" height="9" rx="3" fill="#2f3442"
            stroke="#ffffff" stroke-opacity="0.12" stroke-width="0.8" />
    </g>
    <path class="lit" d="M15 114 V64 A49 49 0 0 1 113 64 V114 Z" fill={`url(#glow-${uid})`} />

    <g class="bars" fill="#ffffff" fill-opacity="0.13">
      <rect x="32" y="88" width="10" height="16" rx="4" />
      <rect x="48" y="79" width="10" height="25" rx="4" />
      <rect x="64" y="71" width="10" height="33" rx="4" />
      <rect x="80" y="83" width="10" height="21" rx="4" />
    </g>

    <path class="area" d="M26 104 C 44 104, 47 52, 64 52 C 81 52, 84 104, 102 104 Z" fill={`url(#area-${uid})`} />
    <path class="curve" d="M26 104 C 44 104, 47 52, 64 52 C 81 52, 84 104, 102 104"
          pathLength="100" stroke={`url(#curve-${uid})`} stroke-width="5" stroke-linecap="round" />

    <g class="lamp">
      <circle class="halo" cx="64" cy="42" r="15" fill={`url(#halo-${uid})`} />
      <path class="flame" d="M64 29 C 69 36, 71 41, 71 44 A 7 7 0 0 1 57 44 C 57 41, 59 36, 64 29 Z"
            fill={`url(#flame-${uid})`} />
    </g>
    <g class="peak">
      <circle cx="64" cy="52" r="4.5" fill={`url(#curve-${uid})`} />
      <circle cx="64" cy="52" r="1.8" fill="#ffffff" />
    </g>
  </svg>
{/snippet}

{#snippet learnButtons()}
  <nav class="learn-row" aria-label="Learn Mishkah Stats">
    {#each LEARN_SECTIONS as s (s.id)}
      <button class="learn-btn learn-{s.id}" onclick={() => openLearn(s.id)}>
        <span class="lb-name">{s.label}</span>
        <span class="lb-hint">{s.hint}</span>
      </button>
    {/each}
  </nav>
{/snippet}

<!-- About is a dialog: its backdrop closes it and does not move the window
     (the titlebar band and the sidebar do). The start-up screen's does. -->
{#if mode === "about"}
<!-- svelte-ignore a11y_click_events_have_key_events (Esc closes it) -->
<div
  class="splash about"
  role="dialog"
  aria-modal="true"
  aria-labelledby={`about-title-${uid}`}
  tabindex="-1"
  bind:this={root}
  onpointerdown={onPress}
  onclick={onBackdrop}
>
  <div class="room-light" aria-hidden="true"></div>

  <div class="stage">
    {@render mark("small")}
    <h1 class="wordmark" id={`about-title-${uid}`}>{name}</h1>
    <p class="tagline">{tagline}</p>

    <dl class="details">
      <dt>Version</dt>
      <dd>{appVersion ?? "…"}</dd>
      {#if about?.git_sha}
        <dt>Revision</dt>
        <dd class="mono">{about.git_sha.slice(0, 12)}</dd>
      {/if}
      <dt>R</dt>
      <dd>{rVersion}</dd>
      <dt>Python</dt>
      <dd>{loaded ? (about?.python_version ?? "unknown") : "…"}</dd>
      <dt>Licence</dt>
      <dd><a href={LICENCE_URL} target="_blank" rel="noreferrer" onclick={externalLink}>AGPL-3.0</a></dd>
      <dt>Links</dt>
      <dd class="links">
        <a href={SOURCE_URL} target="_blank" rel="noreferrer" onclick={externalLink}>Source code</a>
        <a href={CITATION_URL} target="_blank" rel="noreferrer" onclick={externalLink}>How to cite (CITATION.cff)</a>
      </dd>
    </dl>
    <p class="developer">Developed by Mohamed Nabil Shaesha</p>
    {@render learnButtons()}

    <div class="updates">
      <button class="skip" onclick={checkNow} disabled={phase === "checking"}>Check for updates</button>
      <div class="result" role="status">
        {#if phase === "checking"}
          <p>Checking for updates…</p>
        {:else if phase === "none" && checked}
          <p>You have the latest version.</p>
        {:else if phase === "error" && $updateState.version === undefined}
          <p class="bad">{$updateState.error}</p>
        {/if}
        <UpdateNotice inline />
      </div>
      <label class="switch">
        <input type="checkbox" role="switch" bind:checked={$autoCheckEnabled} />
        <span>Check for updates when the app starts</span>
      </label>
    </div>

    <p class="privacy">
      Mishkah Stats only goes online to check for and download updates. Your data never leaves this computer.
    </p>
  </div>
</div>
{:else}
<div class="splash" class:gone={hidden} class:offline role="status" aria-live="polite" data-tauri-drag-region>
  <div class="room-light" aria-hidden="true"></div>

  <div class="stage">
    {@render mark("")}

    <h1 class="wordmark">{name}</h1>
    <p class="tagline">{tagline}</p>

    <div class="loader">
      <div class="track"><div class="beam"></div></div>
      <p class="status">{status}</p>
    </div>

    {#if onSkip}
      <button class="skip" onclick={onSkip}>Continue anyway</button>
    {/if}
    {@render learnButtons()}
  </div>

  <p class="foot">Runs on this computer, with R and DuckDB built in</p>
</div>
{/if}

<style>
  .splash {
    position: fixed;
    inset: 0;
    z-index: 100;
    display: grid;
    place-items: center;
    background: radial-gradient(120% 110% at 50% 10%, #171923 0%, #0d0e13 62%, #090a0e 100%);
    overflow: hidden;
    font-family: var(--font-ui);
    opacity: 1;
    transition: opacity 0.45s ease;
  }

  .splash.gone {
    opacity: 0;
    pointer-events: none;
  }

  /* The lamp's light reaching the room once it is lit. */
  .room-light {
    position: absolute;
    left: 50%;
    top: 38%;
    width: 900px;
    height: 900px;
    margin: -450px 0 0 -450px;
    border-radius: 50%;
    background: radial-gradient(closest-side, rgba(255, 180, 80, 0.24), rgba(255, 164, 33, 0.08) 45%, transparent 72%);
    opacity: 0;
    animation: room 1.4s ease-out calc(0.75s - var(--boot-elapsed, 0s)) forwards;
    pointer-events: none;
  }

  .stage {
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    padding: 32px;
  }

  .mark {
    width: 200px;
    height: 200px;
    margin-bottom: 22px;
    overflow: visible;
    filter: drop-shadow(0 24px 40px rgba(0, 0, 0, 0.55));
  }

  /* 1. The niche appears. */
  .niche,
  .bars {
    animation: fade 0.45s ease-out calc(0s - var(--boot-elapsed, 0s)) both;
  }

  /* 2. The bell curve draws itself, left to right. */
  .curve {
    stroke-dasharray: 100;
    stroke-dashoffset: 100;
    animation: draw 0.6s cubic-bezier(0.45, 0, 0.25, 1) calc(0.15s - var(--boot-elapsed, 0s)) forwards;
  }
  .area {
    opacity: 0;
    animation: fade 0.4s ease-out calc(0.55s - var(--boot-elapsed, 0s)) forwards;
  }
  .peak {
    opacity: 0;
    transform-origin: 64px 52px;
    animation: pop 0.25s ease-out calc(0.7s - var(--boot-elapsed, 0s)) forwards;
  }

  /* 3. The lamp is lit and its light fills the niche. */
  .lamp {
    opacity: 0;
    transform-origin: 64px 50px;
    animation: ignite 0.4s cubic-bezier(0.2, 0.9, 0.3, 1.3) calc(0.8s - var(--boot-elapsed, 0s)) forwards;
  }
  .lit {
    opacity: 0;
    animation: fade 0.6s ease-out calc(0.85s - var(--boot-elapsed, 0s)) forwards;
  }

  /* 4. While the engine starts, the flame breathes. */
  .flame {
    transform-origin: 64px 47px;
    animation: breathe 2.6s ease-in-out calc(1.3s - var(--boot-elapsed, 0s)) infinite;
  }
  .halo {
    transform-origin: 64px 42px;
    animation: breathe-halo 2.6s ease-in-out calc(1.3s - var(--boot-elapsed, 0s)) infinite;
  }

  .wordmark {
    margin: 0;
    font-size: 2.2rem;
    font-weight: 700;
    letter-spacing: -0.02em;
    line-height: 1.1;
    color: var(--text);
    animation: rise 0.6s cubic-bezier(0.22, 1, 0.36, 1) calc(0.35s - var(--boot-elapsed, 0s)) both;
  }

  .tagline {
    margin: 10px 0 30px;
    color: var(--muted);
    font-size: 15px;
    line-height: 1.5;
    animation: rise 0.6s cubic-bezier(0.22, 1, 0.36, 1) calc(0.45s - var(--boot-elapsed, 0s)) both;
  }

  .loader {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px;
    animation: fade 0.4s ease-out calc(0.6s - var(--boot-elapsed, 0s)) both;
  }

  .track {
    width: 220px;
    height: 3px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.08);
    overflow: hidden;
  }

  .beam {
    width: 36%;
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, transparent, #ffc45c 40%, #ffa421 60%, transparent);
    animation: beam 1.6s cubic-bezier(0.65, 0.05, 0.36, 1) calc(0s - var(--boot-elapsed, 0s)) infinite;
  }

  .status {
    margin: 0;
    min-height: 1.2em;
    color: var(--muted);
    font-size: 13px;
  }

  /* Engine offline: the lamp dims and the bar stops. */
  .offline .beam {
    width: 100%;
    background: #ff7a45;
    animation: none;
  }
  .offline .lamp,
  .offline .lit,
  .offline .room-light {
    animation: none;
    opacity: 0.25;
  }
  .offline .status {
    color: #ffb08a;
  }

  .skip {
    margin-top: 18px;
    background: rgba(38, 39, 48, 0.35);
    -webkit-backdrop-filter: blur(10px);
    backdrop-filter: blur(10px);
    border: 1px solid rgba(255, 255, 255, 0.1);
    color: var(--text);
    border-radius: 10px;
    padding: 7px 18px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
  }

  .skip:hover {
    background: rgba(255, 255, 255, 0.08);
  }

  .foot {
    position: absolute;
    bottom: 22px;
    margin: 0;
    color: rgba(163, 168, 184, 0.7);
    font-size: 12.5px;
  }

  /* About: the same room, over the app, opened on demand. */
  .splash.about {
    z-index: 200;
    overflow-y: auto;
    animation: fade 0.2s ease-out both;
  }

  /* Opened on demand, so the mark is shown lit, without building itself. */
  .about .niche, .about .bars, .about .area, .about .peak, .about .lamp, .about .lit,
  .about .room-light, .about .wordmark, .about .tagline {
    animation: none;
    opacity: 1;
  }
  .about .curve {
    animation: none;
    stroke-dashoffset: 0;
  }

  .mark.small {
    width: 120px;
    height: 120px;
    margin-bottom: 14px;
  }

  .about .stage {
    margin: auto 0; /* centred, but scrolls from the top when the window is short */
    padding: 56px 32px 32px;
    max-width: 480px;
  }

  .about .tagline {
    margin-bottom: 22px;
  }

  .details {
    display: grid;
    grid-template-columns: max-content 1fr;
    gap: 6px 18px;
    margin: 0 0 12px;
    font-size: 13.5px;
    text-align: left;
  }

  .details dt {
    color: var(--muted);
  }

  .details dd {
    margin: 0;
    color: var(--text);
  }

  .details .mono {
    font-family: var(--font-mono, monospace);
    font-size: 12.5px;
  }

  .developer {
    margin: 0 0 22px;
    color: var(--muted);
    font-size: 13px;
  }

  .details .links {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 14px;
  }

  .about a {
    color: #ffd58a;
    text-decoration: none;
  }

  .about a:hover {
    text-decoration: underline;
  }

  .updates {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 10px;
  }

  .updates .skip {
    margin-top: 0;
  }

  .skip:disabled {
    opacity: 0.6;
    cursor: default;
  }

  .result {
    min-height: 1.2em;
    font-size: 13px;
    color: var(--muted);
  }

  .result p {
    margin: 0;
  }

  .result .bad {
    color: #ffb08a;
  }

  .switch {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 13px;
    color: var(--muted);
    cursor: pointer;
  }

  .switch input {
    accent-color: #ffa421;
  }

  .privacy {
    margin: 22px 0 0;
    max-width: 380px;
    color: rgba(163, 168, 184, 0.7);
    font-size: 12.5px;
    line-height: 1.5;
  }

  /* The dialog itself takes focus on open; it needs no ring. */
  .splash.about:focus {
    outline: none;
  }

  .about button:focus-visible,
  .about a:focus-visible,
  .about input:focus-visible {
    outline: 2px solid #ffc45c;
    outline-offset: 2px;
  }

  @keyframes fade {
    from { opacity: 0; }
    to { opacity: 1; }
  }
  @keyframes draw {
    to { stroke-dashoffset: 0; }
  }
  @keyframes pop {
    from { opacity: 0; transform: scale(0.3); }
    to { opacity: 1; transform: scale(1); }
  }
  @keyframes ignite {
    from { opacity: 0; transform: scale(0.2); }
    to { opacity: 1; transform: scale(1); }
  }
  @keyframes room {
    to { opacity: 1; }
  }
  @keyframes breathe {
    0%, 100% { transform: scale(1, 1); }
    50% { transform: scale(0.94, 1.06); }
  }
  @keyframes breathe-halo {
    0%, 100% { opacity: 1; transform: scale(1); }
    50% { opacity: 0.75; transform: scale(1.12); }
  }
  @keyframes beam {
    0% { transform: translateX(-120%); }
    100% { transform: translateX(300%); }
  }
  @keyframes rise {
    from { opacity: 0; transform: translateY(10px); }
    to { opacity: 1; transform: translateY(0); }
  }

  /* No motion: show the lit lamp straight away. */
  @media (prefers-reduced-motion: reduce) {
    .niche, .bars, .area, .peak, .lamp, .lit, .room-light, .flame, .halo,
    .wordmark, .tagline, .loader, .beam, .splash.about {
      animation: none;
      opacity: 1;
    }
    .curve {
      animation: none;
      stroke-dashoffset: 0;
    }
  }
  /* Learn: course, labs and tutorials (bundled pages, LearnViewer). */
  .learn-row {
    display: flex;
    gap: 10px;
    margin-top: 26px;
    opacity: 0;
    animation: fade 0.5s ease-out 1s forwards;
  }
  .about .learn-row {
    margin: 0 0 22px;
    animation: none;
    opacity: 1;
  }
  .learn-btn {
    --c: #4da3ff;
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 1px;
    width: 152px;
    padding: 9px 13px 10px;
    text-align: left;
    color: var(--text);
    font: inherit;
    background: linear-gradient(180deg, color-mix(in srgb, var(--c) 14%, rgba(38, 39, 48, 0.55)), rgba(38, 39, 48, 0.4));
    -webkit-backdrop-filter: blur(10px);
    backdrop-filter: blur(10px);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-top: 2px solid var(--c);
    border-radius: 10px;
    cursor: pointer;
  }
  .learn-btn:hover {
    border-color: color-mix(in srgb, var(--c) 65%, transparent);
  }
  .learn-btn:focus-visible {
    outline: 2px solid var(--c);
    outline-offset: 2px;
  }
  .learn-labs {
    --c: #9a8cff;
  }
  .learn-tutorials {
    --c: #2fd06a;
  }
  .lb-name {
    font-size: 14px;
    font-weight: 700;
    color: var(--c);
  }
  .lb-hint {
    font-size: 11.5px;
    color: var(--muted);
    line-height: 1.3;
  }
  @media (prefers-reduced-motion: reduce) {
    .learn-row {
      animation: none;
      opacity: 1;
    }
  }
</style>
