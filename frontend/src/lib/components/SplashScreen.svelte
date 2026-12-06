<script lang="ts">
  // Start-up screen. The logo builds itself while the engine starts: the niche
  // appears, the bell curve draws, then the lamp at its peak is lit and its
  // light fills the room. The sequence fits inside the 1.1 s minimum display
  // time set in App.svelte; after that the flame only breathes until ready.
  export let status = "Starting…";
  export let offline = false;
  export let hidden = false;
  export let onSkip: (() => void) | null = null;
  export let name = "Mishkah Stats";
  export let tagline = "The open statistics workbench";

  const uid = Math.random().toString(36).slice(2, 8);
</script>

<!-- The background moves the window while the app starts (desktop app). -->
<div class="splash" class:gone={hidden} class:offline role="status" aria-live="polite" data-tauri-drag-region>
  <div class="room-light" aria-hidden="true"></div>

  <div class="stage">
    <svg class="mark" viewBox="0 0 128 128" fill="none" aria-hidden="true">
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

    <h1 class="wordmark">{name}</h1>
    <p class="tagline">{tagline}</p>

    <div class="loader">
      <div class="track"><div class="beam"></div></div>
      <p class="status">{status}</p>
    </div>

    {#if onSkip}
      <button class="skip" onclick={onSkip}>Continue anyway</button>
    {/if}
  </div>

  <p class="foot">Runs on this computer, with R and DuckDB built in</p>
</div>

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
    animation: room 1.4s ease-out 0.75s forwards;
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
    animation: fade 0.45s ease-out both;
  }

  /* 2. The bell curve draws itself, left to right. */
  .curve {
    stroke-dasharray: 100;
    stroke-dashoffset: 100;
    animation: draw 0.6s cubic-bezier(0.45, 0, 0.25, 1) 0.15s forwards;
  }
  .area {
    opacity: 0;
    animation: fade 0.4s ease-out 0.55s forwards;
  }
  .peak {
    opacity: 0;
    transform-origin: 64px 52px;
    animation: pop 0.25s ease-out 0.7s forwards;
  }

  /* 3. The lamp is lit and its light fills the niche. */
  .lamp {
    opacity: 0;
    transform-origin: 64px 50px;
    animation: ignite 0.4s cubic-bezier(0.2, 0.9, 0.3, 1.3) 0.8s forwards;
  }
  .lit {
    opacity: 0;
    animation: fade 0.6s ease-out 0.85s forwards;
  }

  /* 4. While the engine starts, the flame breathes. */
  .flame {
    transform-origin: 64px 47px;
    animation: breathe 2.6s ease-in-out 1.3s infinite;
  }
  .halo {
    transform-origin: 64px 42px;
    animation: breathe-halo 2.6s ease-in-out 1.3s infinite;
  }

  .wordmark {
    margin: 0;
    font-size: 2.2rem;
    font-weight: 700;
    letter-spacing: -0.02em;
    line-height: 1.1;
    color: var(--text);
    animation: rise 0.6s cubic-bezier(0.22, 1, 0.36, 1) 0.35s both;
  }

  .tagline {
    margin: 10px 0 30px;
    color: var(--muted);
    font-size: 15px;
    line-height: 1.5;
    animation: rise 0.6s cubic-bezier(0.22, 1, 0.36, 1) 0.45s both;
  }

  .loader {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px;
    animation: fade 0.4s ease-out 0.6s both;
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
    animation: beam 1.6s cubic-bezier(0.65, 0.05, 0.36, 1) infinite;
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
    .wordmark, .tagline, .loader, .beam {
      animation: none;
      opacity: 1;
    }
    .curve {
      animation: none;
      stroke-dashoffset: 0;
    }
  }
</style>
