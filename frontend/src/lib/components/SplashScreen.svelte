<script lang="ts">
  import Logo from "./Logo.svelte";

  export let status = "Starting…";
  export let offline = false;
  export let hidden = false;
  export let onSkip: (() => void) | null = null;
</script>

<div class="splash" class:gone={hidden} role="status" aria-live="polite">
  <div class="aurora" aria-hidden="true"></div>
  <div class="stage">
    <div class="mark">
      <div class="mark-glow" aria-hidden="true"></div>
      <Logo size={104} />
    </div>
    <h1 class="wordmark">Statistics&nbsp;Desktop</h1>
    <p class="tagline">
      Analysis · Evidence synthesis · Study &amp; trial design — fully offline
    </p>

    <div class="loader">
      <div class="track"><div class="beam" class:offline></div></div>
      <p class="status">{status}</p>
    </div>

    {#if onSkip}
      <button class="skip" onclick={onSkip}>Continue anyway</button>
    {/if}
  </div>

  <p class="foot">Bundled R runtime · DuckDB · local-first</p>
</div>

<style>
  .splash {
    position: fixed;
    inset: 0;
    z-index: 100;
    display: grid;
    place-items: center;
    background: radial-gradient(
      120% 120% at 50% 0%,
      #14161f 0%,
      #0c0d12 60%,
      #090a0e 100%
    );
    overflow: hidden;
    font-family: var(--font-ui);
    opacity: 1;
    transition: opacity 0.45s ease;
  }

  .splash.gone {
    opacity: 0;
    pointer-events: none;
  }

  .aurora {
    position: absolute;
    inset: -25%;
    background:
      radial-gradient(
        38% 34% at 28% 24%,
        rgba(77, 163, 255, 0.28),
        transparent 68%
      ),
      radial-gradient(
        34% 32% at 76% 30%,
        rgba(138, 123, 255, 0.26),
        transparent 68%
      ),
      radial-gradient(
        32% 30% at 60% 82%,
        rgba(33, 195, 84, 0.18),
        transparent 68%
      ),
      radial-gradient(
        26% 26% at 18% 78%,
        rgba(255, 111, 190, 0.14),
        transparent 70%
      );
    filter: blur(30px);
    animation: drift 16s ease-in-out infinite alternate;
    pointer-events: none;
  }

  .stage {
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    padding: 32px;
    animation: rise 0.7s cubic-bezier(0.22, 1, 0.36, 1) both;
  }

  .mark {
    position: relative;
    display: grid;
    place-items: center;
    margin-bottom: 26px;
    animation: float 5.5s ease-in-out infinite;
    filter: drop-shadow(0 26px 46px rgba(0, 0, 0, 0.55));
  }

  .mark-glow {
    position: absolute;
    inset: -34px;
    border-radius: 44px;
    z-index: -1;
    background: radial-gradient(
      closest-side,
      rgba(138, 123, 255, 0.4),
      rgba(77, 163, 255, 0.16) 55%,
      transparent 76%
    );
    filter: blur(10px);
    animation: pulse 3.6s ease-in-out infinite;
  }

  .wordmark {
    margin: 0;
    font-size: 2.3rem;
    font-weight: 700;
    letter-spacing: -0.02em;
    line-height: 1.1;
    background: linear-gradient(92deg, #eef1ff 0%, #a7bcff 46%, #86e7ab 100%);
    -webkit-background-clip: text;
    background-clip: text;
    color: transparent;
  }

  .tagline {
    margin: 12px 0 30px;
    max-width: 380px;
    color: var(--muted);
    font-size: 14.5px;
    line-height: 1.5;
  }

  .loader {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px;
  }

  .track {
    width: 248px;
    height: 6px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.08);
    overflow: hidden;
    box-shadow: inset 0 1px 2px rgba(0, 0, 0, 0.45);
  }

  .beam {
    width: 38%;
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, #4da3ff, #8a7bff, #21c354);
    box-shadow: 0 0 16px rgba(122, 123, 255, 0.7);
    animation: beam 1.5s cubic-bezier(0.65, 0.05, 0.36, 1) infinite;
  }

  .beam.offline {
    width: 100%;
    background: linear-gradient(90deg, #ffa421, #ff7a45);
    animation: none;
  }

  .status {
    margin: 0;
    min-height: 1.2em;
    color: var(--muted);
    font-size: 13px;
    letter-spacing: 0.02em;
  }

  .skip {
    margin-top: 18px;
    background: rgba(38, 39, 48, 0.35);
    -webkit-backdrop-filter: blur(10px);
    backdrop-filter: blur(10px);
    border: 1px solid rgba(255, 255, 255, 0.1);
    color: var(--muted);
    border-radius: 10px;
    padding: 7px 18px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
  }

  .skip:hover {
    color: var(--text);
    background: rgba(255, 255, 255, 0.06);
  }

  .foot {
    position: absolute;
    bottom: 22px;
    margin: 0;
    color: rgba(163, 168, 184, 0.7);
    font-size: 12px;
    letter-spacing: 0.04em;
    text-transform: uppercase;
  }

  @keyframes float {
    0%,
    100% {
      transform: translateY(0);
    }
    50% {
      transform: translateY(-10px);
    }
  }

  @keyframes pulse {
    0%,
    100% {
      opacity: 0.75;
      transform: scale(1);
    }
    50% {
      opacity: 1;
      transform: scale(1.06);
    }
  }

  @keyframes beam {
    0% {
      transform: translateX(-120%);
    }
    100% {
      transform: translateX(320%);
    }
  }

  @keyframes drift {
    0% {
      transform: translate3d(-2%, -1%, 0) scale(1);
    }
    100% {
      transform: translate3d(2%, 2%, 0) scale(1.08);
    }
  }

  @keyframes rise {
    from {
      opacity: 0;
      transform: translateY(14px);
    }
    to {
      opacity: 1;
      transform: translateY(0);
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .mark,
    .mark-glow,
    .aurora,
    .beam {
      animation: none;
    }
  }
</style>
