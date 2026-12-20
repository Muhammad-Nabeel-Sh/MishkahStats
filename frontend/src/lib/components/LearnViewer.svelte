<script lang="ts">
  // The Learn portal (course, labs and tutorials) inside the app. The pages are the website's
  // own, bundled with the app (see learn-portal.ts), so they work offline. Links that leave the
  // portal are passed up from the frame and opened in the browser.
  import { onMount, tick } from "svelte";
  import { LEARN_SECTIONS, learnOpen, learnUrl, type LearnSection } from "../learn";
  import { openExternal } from "../openExternal";
  import { createFocusTrap } from "../focus-trap";

  export let section: LearnSection;

  let root: HTMLDivElement;
  let frame: HTMLIFrameElement;
  let src = learnUrl(section);
  let current: LearnSection | "" = section;

  function go(s: LearnSection) {
    learnOpen.set(s);
    src = learnUrl(s);
    current = s;
  }

  function close() {
    learnOpen.set(null);
  }

  function onMessage(e: MessageEvent) {
    if (e.origin !== window.location.origin || e.source !== frame?.contentWindow) return;
    const d = e.data as { type?: string; url?: string; path?: string };
    if (d?.type === "mishkah-learn:open-external" && typeof d.url === "string" && /^https?:\/\//.test(d.url)) {
      openExternal(d.url).catch(() => {});
    } else if (d?.type === "mishkah-learn:page" && typeof d.path === "string") {
      const m = /\/learn\/(course|labs|tutorials)\//.exec(d.path);
      current = (m?.[1] as LearnSection) ?? "";
    }
  }

  function onKey(e: KeyboardEvent) {
    if (e.key === "Escape") {
      e.preventDefault();
      close();
    }
  }

  onMount(() => {
    const trap = createFocusTrap(root);
    void tick().then(() => root?.focus());
    return () => trap.detach();
  });
</script>

<svelte:window onmessage={onMessage} />

<div
  class="learn"
  role="dialog"
  aria-modal="true"
  aria-label="Learn: course, labs and tutorials"
  tabindex="-1"
  bind:this={root}
  onkeydown={onKey}
>
  <header class="bar">
    <button class="home" onclick={() => { src = "/learn/index.html"; current = ""; }}>Learn</button>
    <nav aria-label="Learn sections">
      {#each LEARN_SECTIONS as s (s.id)}
        <button class="tab tab-{s.id}" class:on={current === s.id} aria-pressed={current === s.id} onclick={() => go(s.id)}>
          {s.label}
        </button>
      {/each}
    </nav>
    <button class="back" onclick={() => frame?.contentWindow?.history.back()} title="Back">Back</button>
    <button class="close" onclick={close} aria-label="Close Learn">Close</button>
  </header>
  <iframe bind:this={frame} {src} title="Learn: course, labs and tutorials"></iframe>
</div>

<style>
  .learn {
    position: fixed;
    inset: 0;
    z-index: 300;
    display: flex;
    flex-direction: column;
    background: #15171f;
    animation: fade 0.18s ease-out both;
    padding-top: var(--chrome-top, 0px);
  }
  .bar {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 8px 14px 8px 16px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.09);
    background: rgba(28, 31, 41, 0.96);
  }
  nav {
    display: flex;
    gap: 4px;
    margin-right: auto;
  }
  button {
    font: inherit;
    font-size: 13.5px;
    font-weight: 600;
    color: var(--text);
    background: transparent;
    border: 1px solid transparent;
    border-radius: 999px;
    padding: 5px 13px;
    cursor: pointer;
  }
  button:hover {
    background: rgba(255, 255, 255, 0.06);
  }
  .home {
    font-size: 14.5px;
    padding-left: 4px;
    margin-right: 10px;
  }
  .tab {
    --c: #4da3ff;
    color: var(--muted);
  }
  .tab-labs {
    --c: #9a8cff;
  }
  .tab-tutorials {
    --c: #2fd06a;
  }
  .tab.on {
    color: var(--text);
    border-color: color-mix(in srgb, var(--c) 55%, transparent);
    background: color-mix(in srgb, var(--c) 15%, transparent);
  }
  .back,
  .close {
    border-color: rgba(255, 255, 255, 0.14);
    border-radius: 8px;
  }
  iframe {
    flex: 1;
    width: 100%;
    border: 0;
    background: #15171f;
  }
  @keyframes fade {
    from {
      opacity: 0;
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .learn {
      animation: none;
    }
  }
</style>
