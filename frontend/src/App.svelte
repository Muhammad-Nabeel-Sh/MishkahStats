<script lang="ts">
  import { onMount, tick } from "svelte";
  import { currentPage, dataFloatOpen } from "./lib/stores";
  import type { Page } from "./lib/stores";
  import { engineStartError } from "./lib/api";
  import { engineOnline, probeEngine, startHealthPolling } from "./lib/health";
  import { startOutputSync } from "./lib/outputSync";
  import { startReportSync } from "./lib/report/store";
  import SplashScreen from "./lib/components/SplashScreen.svelte";
  import LearnViewer from "./lib/components/LearnViewer.svelte";
  import { learnOpen } from "./lib/learn";
  import UpdateNotice from "./lib/components/UpdateNotice.svelte";
  import { updatePending, startAutoCheck } from "./lib/updates";
  import Logo from "./lib/components/Logo.svelte";
  import DataPage from "./lib/components/DataPage.svelte";
  import AnalyzePage from "./lib/components/AnalyzePage.svelte";
  import OutputPage from "./lib/components/OutputPage.svelte";
  import FinderPage from "./lib/components/FinderPage.svelte";
  import TestCatalogPage from "./lib/components/TestCatalogPage.svelte";
  import DistributionsPage from "./lib/components/DistributionsPage.svelte";
  import CalculatorPage from "./lib/components/CalculatorPage.svelte";
  import TrialDesignPage from "./lib/components/TrialDesignPage.svelte";
  import DoeDesignerPage from "./lib/components/DoeDesignerPage.svelte";
  import GlossaryPage from "./lib/components/GlossaryPage.svelte";
  import StudyDesignsPage from "./lib/components/StudyDesignsPage.svelte";
  import GraphBuilderPage from "./lib/components/GraphBuilderPage.svelte";
  import GraphExplorerPage from "./lib/components/GraphExplorerPage.svelte";
  import MetaAnalysisPage from "./lib/components/MetaAnalysisPage.svelte";
  import ReportingPage from "./lib/components/ReportingPage.svelte";
  import TablesPage from "./lib/components/TablesPage.svelte";
  import ModulesPage from "./lib/components/ModulesPage.svelte";
  import TabulationPage from "./lib/components/TabulationPage.svelte";
  import ScriptPage from "./lib/components/ScriptPage.svelte";
  import RunHistoryPage from "./lib/components/RunHistoryPage.svelte";
  import PipelinesPage from "./lib/components/PipelinesPage.svelte";
  import SchedulerPage from "./lib/components/SchedulerPage.svelte";
  import DataFloatWindow from "./lib/components/DataFloatWindow.svelte";
  import LatexModal from "./lib/components/LatexModal.svelte";
  import DatasetPickerModal from "./lib/components/DatasetPickerModal.svelte";
  import WindowControls from "./lib/components/WindowControls.svelte";
  import LaunchPrompt from "./lib/components/LaunchPrompt.svelte";
  import DefineVariablesModal from "./lib/components/DefineVariablesModal.svelte";
  import { launchStage } from "./lib/launch";
  import { watchOpenedProjects } from "./lib/openedProject";

  // Running inside the Tauri desktop shell (not a plain browser).
  const inDesktop = typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
  // The window controls sit in a 36px band across the top (.titlebar); full-window
  // views (dialogs, Maximize) cover the whole window but pad their content below
  // it, so the dim reaches the top and the controls never cover a dialog.
  if (inDesktop) document.documentElement.style.setProperty("--chrome-top", "36px");

  const navGroups: { heading: string; items: { id: Page; label: string }[] }[] = [
    {
      heading: "Workflow",
      items: [
        { id: "data", label: "Data" },
        { id: "tables", label: "Data Tables" },
        { id: "analyze", label: "Analyze" },
        { id: "output", label: "Output" },
      ],
    },
    {
      heading: "Calculators",
      items: [
        { id: "calculator", label: "Power & Sample Size" },
        { id: "distributions", label: "Distributions" },
        { id: "meta_analysis", label: "Meta-Analysis" },
      ],
    },
    {
      heading: "Design",
      items: [
        { id: "trial_design", label: "Trial Design" },
        { id: "doe", label: "Design of Experiments" },
      ],
    },
    {
      heading: "Reference",
      items: [
        { id: "finder", label: "Test finder" },
        { id: "test_catalog", label: "Test Catalog" },
        { id: "glossary", label: "Glossary" },
        { id: "study_designs", label: "Study designs" },
        { id: "modules", label: "Modules" },
      ],
    },
    {
      heading: "Reporting",
      items: [
        { id: "graph_builder", label: "Graph Builder" },
        { id: "graph_explorer", label: "Graph Explorer" },
        { id: "reporting", label: "Report" },
        { id: "tabulation", label: "Tabulation" },
      ],
    },
    {
      heading: "Automation",
      items: [
        { id: "script", label: "Script editor" },
        { id: "pipelines", label: "Pipelines" },
        { id: "run_history", label: "Run history" },
        { id: "scheduler", label: "Scheduler" },
      ],
    },
  ];

  const icons: Record<Page, string> = {
    // Database cylinder — manage/import data.
    data: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.66 3.58 3 8 3s8-1.34 8-3V5"/><path d="M4 12c0 1.66 3.58 3 8 3s8-1.34 8-3"/>',
    // A puzzle piece — analysis modules.
    modules: '<path d="M9 3h6v3a2 2 0 1 0 4 0V3h2v6h-3a2 2 0 1 0 0 4h3v8H3V3h6"/>',
    // A ruled table — typed data tables.
    tables: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18"/><path d="M9 4v16"/><path d="M15 4v16"/>',
    // Bar chart — run analyses.
    analyze:
      '<path d="M4 20V10"/><path d="M10 20V4"/><path d="M16 20v-7"/><path d="M2 20h20"/>',
    // Monitor with a prompt line — results/output log.
    output:
      '<rect x="2" y="4" width="20" height="14" rx="2"/><path d="M8 21h8"/><path d="M12 18v3"/><path d="M6 9l2.4 2.4L6 13.8"/><path d="M11 14h5"/>',
    calculator:
      '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8 7h8"/><path d="M8 11h.01M12 11h.01M16 11h.01M8 15h.01M12 15h.01M16 15h.01M8 19h.01M12 19h.01M16 19h.01"/>',
    // Sequenced checkpoints - group-sequential / adaptive trial design.
    trial_design:
      '<path d="M3 7l6-4 6 4 6-4v10l-6 4-6-4-6 4z"/><path d="M9 3v10"/><path d="M15 7v10"/>',
    // Grid of factor combinations - design of experiments.
    doe: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
    // Bell curve — probability distributions.
    finder: '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/>',
    distributions:
      '<path d="M3 20V9.5C3 7 5 5 7 7s2 6 4 6 2-6 4-6 2 2.5 2 5v7.5"/>',
    // Stacked layers — catalogue of tests.
    test_catalog:
      '<path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/>',
    // Book with bookmark — glossary.
    glossary:
      '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/><path d="M10 2v7l2-1.5L14 9V2"/>',
    // Connected nodes — study design flow.
    study_designs:
      '<rect x="3" y="3" width="6" height="6" rx="1.5"/><rect x="15" y="15" width="6" height="6" rx="1.5"/><path d="M9 6h4a2 2 0 0 1 2 2v7"/><path d="M12 15h3"/>',
    // Framed bars — build a graph.
    graph_builder:
      '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M8 17v-5"/><path d="M12 17V8"/><path d="M16 17v-3"/>',
    // Line chart with points — explore a graph.
    graph_explorer:
      '<path d="M4 4v16h16"/><path d="M6 15l4-4 3 3 5-6"/><circle cx="10" cy="11" r="1.3"/><circle cx="13" cy="14" r="1.3"/>',
    // Forest plot — meta-analysis.
    meta_analysis:
      '<path d="M12 3v18"/><path d="M5 8h14"/><path d="M8 13h8"/><path d="M10 17.5h4"/><circle cx="12" cy="8" r="1.6"/>',
    // Document with lines — report/tables.
    reporting:
      '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M8 13h8"/><path d="M8 17h5"/>',
    // Grid table — tabulation.
    tabulation:
      '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18"/><path d="M3 15h18"/><path d="M9 3v18"/>',
    // Terminal prompt — script editor.
    script:
      '<path d="M4 17l6-5-6-5"/><path d="M12 19h8"/>',
    // Clock with arrow — run history.
    run_history:
      '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    // Connected nodes in sequence — pipelines.
    pipelines:
      '<circle cx="5" cy="12" r="2.5"/><circle cx="12" cy="12" r="2.5"/><circle cx="19" cy="12" r="2.5"/><path d="M7.5 12h2M14.5 12h2"/>',
    // Calendar/clock — scheduler.
    scheduler:
      '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18"/><path d="M8 3v4M16 3v4"/><path d="M12 14v3l2 1"/>',
  };

  // Splash stays up until the engine has answered (or a timeout), with a
  // minimum display time so the boot animation is not a flash.
  let minElapsed = $state(false);
  let forceReady = $state(false);
  const ready = $derived(($engineOnline !== null && minElapsed) || forceReady);
  const startError = engineStartError();
  const splashStatus = $derived(
    $engineOnline === true
      ? "Ready — loading workspace…"
      : $engineOnline === false
        ? (startError ?? "Engine offline — you can continue and retry later.")
        : "Starting local analysis engine…",
  );

  // Fade the splash out once ready, then unmount it.
  let splashMounted = $state(true);
  let splashGone = $state(false);
  $effect(() => {
    if (ready) {
      splashGone = true;
      const t = setTimeout(() => (splashMounted = false), 480);
      return () => clearTimeout(t);
    }
  });

  // About screen, opened from the sidebar logo.
  let aboutOpen = $state(false);
  let brandBtn = $state<HTMLButtonElement>();

  async function closeAbout() {
    aboutOpen = false;
    await tick(); // the app behind is no longer inert
    brandBtn?.focus();
  }
  const updateDot = $derived($updatePending);

  // Check for updates once, shortly after the engine first answers.
  let autoCheckStarted = false;
  $effect(() => {
    if ($engineOnline && !autoCheckStarted) {
      autoCheckStarted = true;
      startAutoCheck();
    }
  });

  // Offer the launch prompt once per run, the first time the app is ready with
  // the engine answering. A plain flag, so setting it does not re-run the effect.
  let launchOffered = false;
  $effect(() => {
    if (!ready || launchOffered) return;
    launchOffered = true;
    if ($engineOnline === true) launchStage.set("prompt");
  });

  // Load the saved Output log and report once the engine answers, then keep them saved.
  $effect(() => {
    if ($engineOnline) {
      startOutputSync();
      startReportSync();
    }
  });

  onMount(() => {
    startHealthPolling();
    const minT = setTimeout(() => (minElapsed = true), 1100);
    const maxT = setTimeout(() => (forceReady = true), 9000);
    // A .mishkah file double-clicked to start the app, or while it runs.
    let unlistenProjects: (() => void) | null = null;
    let disposed = false;
    if (inDesktop) {
      watchOpenedProjects()
        .then((u) => (disposed ? u() : (unlistenProjects = u)))
        .catch((e) => console.error("Project file opening is unavailable:", e));
    }
    return () => {
      disposed = true;
      unlistenProjects?.();
      clearTimeout(minT);
      clearTimeout(maxT);
    };
  });

  // Per-item accent so the sidebar reads as a colourful icon rail.
  const ACCENTS: Record<Page, string> = {
    data: "#14b8a6",
    tables: "#0ea5e9",
    modules: "#a855f7",
    analyze: "#4da3ff",
    output: "#22c55e",
    calculator: "#f59e0b",
    trial_design: "#fb7185",
    doe: "#22d3ee",
    distributions: "#0ea5e9",
    finder: "#8b5cf6",
    test_catalog: "#6366f1",
    glossary: "#f43f5e",
    study_designs: "#06b6d4",
    graph_builder: "#f97316",
    graph_explorer: "#ec4899",
    meta_analysis: "#a855f7",
    reporting: "#eab308",
    tabulation: "#10b981",
    script: "#38bdf8",
    run_history: "#94a3b8",
    pipelines: "#2dd4bf",
    scheduler: "#f472b6",
  };

  function accentVars(id: Page): string {
    const hex = ACCENTS[id] ?? "#4da3ff";
    const h = hex.replace("#", "");
    const r = parseInt(h.slice(0, 2), 16);
    const g = parseInt(h.slice(2, 4), 16);
    const b = parseInt(h.slice(4, 6), 16);
    return `--accent: ${hex}; --accent-soft: rgba(${r},${g},${b},0.16); --accent-glow: rgba(${r},${g},${b},0.4);`;
  }

  // Floating per-item expansion shown next to the hovered/focused icon.
  let tip = $state<{
    label: string;
    top: number;
    hex: string;
    svg: string;
  } | null>(null);

  function showTip(e: Event, id: Page, label: string) {
    const el = e.currentTarget as HTMLElement;
    const r = el.getBoundingClientRect();
    tip = {
      label,
      top: r.top + r.height / 2,
      hex: ACCENTS[id] ?? "#4da3ff",
      svg: icons[id],
    };
  }

  function hideTip() {
    tip = null;
  }

  function retryEngine() {
    engineOnline.set(null);
    probeEngine();
  }
</script>

<WindowControls />
<!-- Desktop app: the strip beside the window controls always moves the window
     (double-click maximises), above dialogs and full-window views too. It
     starts right of the sidebar so the logo button stays clickable. -->
{#if inDesktop}
  <div class="drag-strip" data-tauri-drag-region aria-hidden="true"></div>
{/if}

{#if splashMounted}
  <SplashScreen
    hidden={splashGone}
    status={splashStatus}
    offline={$engineOnline === false}
    onSkip={$engineOnline === false ? () => (forceReady = true) : null}
  />
{/if}

{#if aboutOpen}
  <SplashScreen mode="about" onClose={closeAbout} />
{/if}

{#if $learnOpen}
  <LearnViewer section={$learnOpen} />
{/if}

{#if ready}
  <!-- Outside the inert shell so they stay interactive. -->
  {#if $launchStage === "prompt"}<LaunchPrompt />{/if}
  {#if $launchStage === "define"}<DefineVariablesModal />{/if}
  <!-- About shows the same update actions while it is open. -->
  {#if !aboutOpen}
    <UpdateNotice />
  {/if}
  <div class="shell" inert={aboutOpen}>
    <a class="skip-link" href="#main-content">Skip to main content</a>
    <!-- In the desktop app the sidebar's empty space also moves the window. -->
    <aside role="navigation" aria-label="Primary" data-tauri-drag-region>
      <button
        bind:this={brandBtn}
        class="brand"
        title={updateDot ? "About Mishkah Stats (update available)" : "About Mishkah Stats"}
        aria-label="About Mishkah Stats"
        aria-describedby={updateDot ? "update-dot-label" : undefined}
        onclick={() => (aboutOpen = true)}
      >
        <Logo size={34} />
        {#if updateDot}
          <span class="update-dot" aria-hidden="true"></span>
          <span id="update-dot-label" class="sr-only">An update is available</span>
        {/if}
      </button>
      {#each navGroups as group (group.heading)}
        <div class="nav-heading" data-tauri-drag-region>
          <span>{group.heading}</span>
        </div>
        <div class="nav-group" data-tauri-drag-region>
          {#each group.items as item (item.id)}
            <button
              class:active={$currentPage === item.id}
              class="nav-btn"
              style={accentVars(item.id)}
              aria-label={item.label}
              aria-current={$currentPage === item.id ? "page" : undefined}
              onmouseenter={(e) => showTip(e, item.id, item.label)}
              onmouseleave={hideTip}
              onfocus={(e) => showTip(e, item.id, item.label)}
              onblur={hideTip}
              onclick={() => currentPage.set(item.id)}
            >
              <span class="nav-icon" aria-hidden="true">
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="1.9"
                  stroke-linecap="round"
                  stroke-linejoin="round">{@html icons[item.id]}</svg
                >
              </span>
            </button>
          {/each}
        </div>
      {/each}

      <div class="side-footer">
        <span
          class="dot {$engineOnline === true
            ? 'on'
            : $engineOnline === false
              ? 'off'
              : ''}"
          title={$engineOnline === true
            ? "Engine online"
            : $engineOnline === false
              ? "Engine offline"
              : "Checking engine…"}
        ></span>
        <span class="footer-text"
          >{$engineOnline === false
            ? "Engine offline"
            : $engineOnline === true
              ? "Local models · online"
              : "Local models · v0.1"}</span
        >
      </div>
    </aside>
    {#if tip}
      <div
        class="nav-tip"
        role="tooltip"
        style="top: {tip.top}px; --accent: {tip.hex}; --accent-soft: {tip.hex}29; --accent-glow: {tip.hex}66;"
      >
        <span class="nav-icon tip-icon" aria-hidden="true">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.9"
            stroke-linecap="round"
            stroke-linejoin="round">{@html tip.svg}</svg
          >
        </span>
        <span class="tip-label">{tip.label}</span>
      </div>
    {/if}
    <div class="workspace">
      <!-- Desktop app: keeps the page below the window controls; .drag-strip
           above it is what moves the window. -->
      {#if inDesktop}
        <div class="titlebar" aria-hidden="true"></div>
      {/if}
      <main id="main-content" tabindex="-1" class:desktop={inDesktop}>
        {#if $engineOnline === false}
          <div class="engine-banner" role="alert">
            {#if startError}
              <span>{startError}</span>
            {:else}
              <span>The local analysis engine is unreachable. Pages may show failed requests until it comes back.</span>
              <button class="ghost small" onclick={retryEngine}>Retry connection</button>
            {/if}
          </div>
        {/if}
        {#if $currentPage === "data"}
          <DataPage />
        {:else if $currentPage === "analyze"}
          <AnalyzePage />
        {:else if $currentPage === "finder"}
          <FinderPage />
        {:else if $currentPage === "test_catalog"}
          <TestCatalogPage />
        {:else if $currentPage === "calculator"}
          <CalculatorPage />
        {:else if $currentPage === "trial_design"}
          <TrialDesignPage />
        {:else if $currentPage === "doe"}
          <DoeDesignerPage />
        {:else if $currentPage === "distributions"}
          <DistributionsPage />
        {:else if $currentPage === "glossary"}
          <GlossaryPage />
        {:else if $currentPage === "study_designs"}
          <StudyDesignsPage />
        {:else if $currentPage === "graph_builder"}
          <GraphBuilderPage />
        {:else if $currentPage === "graph_explorer"}
          <GraphExplorerPage />
        {:else if $currentPage === "meta_analysis"}
          <MetaAnalysisPage />
        {:else if $currentPage === "reporting"}
          <ReportingPage />
        {:else if $currentPage === "tables"}
          <TablesPage />
        {:else if $currentPage === "modules"}
          <ModulesPage />
        {:else if $currentPage === "tabulation"}
          <TabulationPage />
        {:else if $currentPage === "script"}
          <ScriptPage />
        {:else if $currentPage === "pipelines"}
          <PipelinesPage />
        {:else if $currentPage === "run_history"}
          <RunHistoryPage />
        {:else if $currentPage === "scheduler"}
          <SchedulerPage />
        {:else}
          <OutputPage />
        {/if}
      </main>
    </div>
  </div>
{/if}

{#if $dataFloatOpen}
  <DataFloatWindow />
{/if}
<LatexModal />
<DatasetPickerModal />

<style>
  .shell {
    position: relative;
    z-index: 1;
    display: flex;
    width: 100%;
    height: 100%;
    overflow: hidden;
  }

  /* No rubber-band bounce on the page itself (WebView2 and Chromium bounce on
     touchpads; the desktop app should feel native). Only html and body: set on
     every element, it also stopped the wheel at any box that clips its content
     (overflow: hidden makes it a scroll container), so the page under it would
     not scroll. */
  :global(html),
  :global(body) {
    overscroll-behavior: none;
  }

  aside {
    width: 74px;
    background: rgba(30, 32, 42, 0.3);
    border-right: 1px solid rgba(255, 255, 255, 0.08);
    padding: 18px 12px 14px;
    display: flex;
    flex-direction: column;
    flex-shrink: 0;
    position: relative;
    overflow-y: auto;
    overflow-x: hidden;
    gap: 2px;
    box-shadow: inset -1px 0 0 rgba(255, 255, 255, 0.03);
    -webkit-backdrop-filter: blur(14px) saturate(140%);
    backdrop-filter: blur(14px) saturate(140%);
    z-index: 5;
  }

  aside {
    scrollbar-width: none;
  }

  .brand {
    display: grid;
    place-items: center;
    width: 100%;
    padding: 6px 0 12px;
    margin-bottom: 6px;
    background: transparent;
    border: none;
    border-bottom: 1px solid rgba(255, 255, 255, 0.07);
    cursor: pointer;
    border-radius: 12px;
    position: relative;
  }

  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    margin: -1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
    white-space: nowrap;
  }

  /* An update is waiting: a small lamp-coloured dot on the logo. */
  .update-dot {
    position: absolute;
    top: 4px;
    right: calc(50% - 22px);
    width: 9px;
    height: 9px;
    border-radius: 50%;
    background: #ffb347;
    box-shadow: 0 0 0 2px rgba(13, 14, 19, 0.9), 0 0 8px rgba(255, 180, 80, 0.7);
  }

  .brand:hover {
    background: rgba(255, 255, 255, 0.04);
  }

  .brand :global(svg) {
    filter: drop-shadow(0 8px 16px rgba(0, 0, 0, 0.45));
    transition: transform 0.2s ease;
  }

  .brand:hover :global(svg) {
    transform: translateY(-1px) scale(1.04);
  }

  /* Colorful glow along the top edge. */
  aside::before {
    content: "";
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 120px;
    background: radial-gradient(
      120% 100% at 0% 0%,
      rgba(77, 163, 255, 0.16),
      transparent 70%
    );
    pointer-events: none;
  }

  aside::after {
    content: "";
    position: relative;
    inset: 0 0 auto 0;
    height: 1px;
    background: linear-gradient(
      90deg,
      rgba(77, 163, 255, 0.16) transparent 60%
    );
    pointer-events: none;
  }

  /* Section dividers — group names are surfaced as per-item tooltips. */
  .nav-heading {
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 6px 4px 5px;
  }

  .nav-heading span {
    display: none;
  }

  .nav-heading::after {
    content: "";
    width: 24px;
    height: 1px;
    background: linear-gradient(
      90deg,
      transparent,
      var(--border-soft),
      transparent
    );
  }

  .nav-group {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .nav-btn {
    position: relative;
    display: flex;
    align-items: center;
    justify-content: center;
    background: transparent;
    border-radius: 11px;
    padding: 8px 0;
    color: var(--muted);
    transition:
      background 0.16s ease,
      color 0.16s ease,
      box-shadow 0.16s ease;
  }

  .nav-btn:hover {
    background: rgba(255, 255, 255, 0.06);
    -webkit-backdrop-filter: blur(6px);
    backdrop-filter: blur(6px);
    color: var(--text);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06);
  }

  .nav-icon {
    width: 32px;
    height: 32px;
    flex-shrink: 0;
    display: grid;
    place-items: center;
    border-radius: 9px;
    color: var(--accent, var(--muted));
    background: var(--accent-soft, transparent);
    transition:
      color 0.16s ease,
      background 0.16s ease,
      box-shadow 0.16s ease,
      transform 0.16s ease;
  }

  .nav-btn:hover .nav-icon {
    color: #fff;
    background: var(--accent-strong);
    box-shadow: 0 0 16px var(--accent-glow);
    transform: translateX(2px);
  }

  .nav-icon :global(svg) {
    width: 18px;
    height: 18px;
    stroke-width: 1.9;
  }

  .nav-btn.active {
    background: var(--accent-soft);
    color: var(--text);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.1),
      0 4px 16px var(--accent-glow);
  }

  .nav-btn.active::before {
    content: "";
    position: absolute;
    left: -1px;
    top: 22%;
    bottom: 22%;
    width: 3px;
    border-radius: 3px;
    background: var(--accent-strong);
    box-shadow: 0 0 10px var(--accent-glow);
  }

  .nav-btn.active .nav-icon {
    color: var(--accent);
    background: var(--accent-soft);
    box-shadow: 0 0 14px var(--accent-glow);
  }

  /* ── Per-item expansion: the hovered/focused icon grows into a glass pill ── */
  .nav-tip {
    position: fixed;
    left: 66px;
    transform: translateY(-50%) translateX(-8px) scale(0.96);
    transform-origin: left center;
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 6px 16px 6px 7px;
    border-radius: 12px;
    background: rgba(30, 32, 42, 0.72);
    border: 1px solid rgba(255, 255, 255, 0.1);
    -webkit-backdrop-filter: blur(14px) saturate(150%);
    backdrop-filter: blur(14px) saturate(150%);
    box-shadow:
      0 12px 32px rgba(0, 0, 0, 0.45),
      inset 0 1px 0 rgba(255, 255, 255, 0.08);
    color: var(--text);
    font-weight: 600;
    font-size: 14px;
    pointer-events: none;
    z-index: 60;
    opacity: 0;
    animation: tip-in 0.16s ease forwards;
  }

  .tip-icon {
    color: #fff;
    background: var(--accent, #4da3ff);
    box-shadow: 0 0 14px var(--accent-glow);
  }

  .tip-label {
    white-space: nowrap;
  }

  @keyframes tip-in {
    to {
      opacity: 1;
      transform: translateY(-50%) translateX(0) scale(1);
    }
  }

  .skip-link {
    position: absolute;
    left: 8px;
    top: -48px;
    z-index: 1000;
    padding: 8px 12px;
    border-radius: 6px;
    background: var(--accent, #4da3ff);
    color: #000;
    font-weight: 600;
    text-decoration: none;
  }
  .skip-link:focus {
    top: 8px;
  }
  main:focus {
    outline: none;
  }
  .side-footer {
    margin-top: auto;
    padding: 14px 0 0;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 11.5px;
    color: var(--muted);
    opacity: 0.9;
  }

  .footer-text {
    display: none;
  }

  .side-footer .dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #f59e0b;
    flex-shrink: 0;
  }

  .side-footer .dot.on {
    background: #21c354;
    box-shadow: 0 0 8px rgba(33, 195, 84, 0.6);
  }

  .side-footer .dot.off {
    background: #ff4b4b;
    box-shadow: 0 0 8px rgba(255, 75, 75, 0.6);
  }

  .engine-banner {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
    margin-bottom: 18px;
    padding: 12px 16px;
    border: 1px solid rgba(255, 75, 75, 0.35);
    border-left: 4px solid #ff4b4b;
    background: rgba(255, 75, 75, 0.08);
    border-radius: var(--radius);
    font-size: 14px;
  }

  .engine-banner span {
    flex: 1;
    min-width: 240px;
  }

  .engine-banner button {
    padding: 5px 14px;
    font-size: 13px;
    border-radius: 7px;
    background: rgba(255, 75, 75, 0.12);
    border: 1px solid rgba(255, 75, 75, 0.4);
    color: #ff9a9a;
  }

  .engine-banner button:hover {
    background: rgba(255, 75, 75, 0.22);
  }

  .workspace {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
  }

  /* As tall as the window controls' corner, so page content starts where it
     did when this space was the page's top padding (36 + 4 = 40px). */
  .titlebar {
    flex: none;
    height: 36px;
  }

  .drag-strip {
    position: fixed;
    top: 0;
    left: 74px;
    right: 0;
    height: var(--chrome-top, 36px);
    z-index: 10000;
  }

  main {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    padding: 26px 32px;
  }

  main.desktop {
    padding-top: 4px;
  }
</style>
