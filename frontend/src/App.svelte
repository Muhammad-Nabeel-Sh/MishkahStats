<script lang="ts">
  import { onMount } from "svelte";
  import { currentPage } from "./lib/stores";
  import type { Page } from "./lib/stores";
  import { engineOnline, probeEngine, startHealthPolling } from "./lib/health";
  import DataPage from "./lib/components/DataPage.svelte";
  import AnalyzePage from "./lib/components/AnalyzePage.svelte";
  import OutputPage from "./lib/components/OutputPage.svelte";
  import FinderPage from "./lib/components/FinderPage.svelte";
  import TestCatalogPage from "./lib/components/TestCatalogPage.svelte";
  import DistributionsPage from "./lib/components/DistributionsPage.svelte";
  import CalculatorPage from "./lib/components/CalculatorPage.svelte";
  import GlossaryPage from "./lib/components/GlossaryPage.svelte";
  import StudyDesignsPage from "./lib/components/StudyDesignsPage.svelte";
  import GraphBuilderPage from "./lib/components/GraphBuilderPage.svelte";
  import GraphExplorerPage from "./lib/components/GraphExplorerPage.svelte";
  import MetaAnalysisPage from "./lib/components/MetaAnalysisPage.svelte";
  import MixedModelsPage from "./lib/components/MixedModelsPage.svelte";
  import PsychometricsPage from "./lib/components/PsychometricsPage.svelte";
  import CausalInferencePage from "./lib/components/CausalInferencePage.svelte";
  import ReportingPage from "./lib/components/ReportingPage.svelte";
  import TabulationPage from "./lib/components/TabulationPage.svelte";
  import LatexModal from "./lib/components/LatexModal.svelte";

  const navGroups: { heading: string; items: { id: Page; label: string }[] }[] =
    [
      {
        heading: "Workflow",
        items: [
          { id: "data", label: "Data" },
          { id: "analyze", label: "Analyze" },
          { id: "output", label: "Output" },
        ],
      },
      {
        heading: "Calculators",
        items: [
          { id: "calculator", label: "Power & Sample Size" },
          { id: "distributions", label: "Distributions" },
        ],
      },
      {
        heading: "Reference",
        items: [
          { id: "finder", label: "Test finder" },
          { id: "test_catalog", label: "Test Catalog" },
          { id: "glossary", label: "Glossary" },
          { id: "study_designs", label: "Study designs" },
        ],
      },
      {
        heading: "Graphs",
        items: [
          { id: "graph_builder", label: "Graph Builder" },
          { id: "graph_explorer", label: "Graph Explorer" },
        ],
      },
      {
        heading: "Evidence Synthesis",
        items: [{ id: "meta_analysis", label: "Meta-Analysis" }],
      },
      {
        heading: "Advanced Models",
        items: [
          { id: "mixed_models", label: "Mixed Models" },
          { id: "psychometrics", label: "Psychometrics" },
          { id: "causal_inference", label: "Causal Inference" },
        ],
      },
      {
        heading: "Reporting",
        items: [{ id: "reporting", label: "Publication Tables" }],
      },
      {
        heading: "Tables",
        items: [{ id: "tabulation", label: "Tabulation" }],
      },
    ];

  const icons: Record<Page, string> = {
    data: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    analyze:
      '<path d="M5 3h6l4 12a4 4 0 0 0 4 0"/><path d="M7 3h2"/><path d="M13 21a4 4 0 0 0 4 0l-2-6"/>',
    output: '<path d="M3 3v18h18"/><path d="M7 15l4-5 4 3 5-7"/>',
    calculator:
      '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8 7h8"/><path d="M8 11h.01M12 11h.01M16 11h.01M8 15h.01M12 15h.01M16 15h.01M8 19h.01M12 19h.01M16 19h.01"/>',
    finder: '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/>',
    distributions:
      '<path d="M3 18c2 0 2-2 4-2s2 2 4 2 2-2 4-2 2 2 4 2"/><path d="M3 18v-4c2 0 2-2 4-2s2 2 4 2 2-2 4-2 2 2 4 2v4"/>',
    test_catalog:
      '<path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/>',
    glossary:
      '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>',
    study_designs:
      '<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>',
    graph_builder:
      '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><path d="M3 14h7v7H3z"/><path d="M14 14h7v7h-7z"/>',
    graph_explorer:
      '<path d="M3 3v18h18"/><path d="M7 15l4-5 4 3 5-7"/><circle cx="15" cy="6" r="1"/>',
    meta_analysis:
      '<path d="M12 3v18"/><path d="M6 7h12"/><path d="M9 12h6"/><path d="M10 17h4"/>',
    mixed_models:
      '<circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="12" cy="18" r="2.5"/><path d="M8 7l3 9M16 7l-3 9"/>',
    psychometrics:
      '<path d="M12 3a4 4 0 0 0-4 4v2a3 3 0 0 1-3 3 3 3 0 0 1 3 3v2a4 4 0 0 0 4 4"/><path d="M12 3a4 4 0 0 1 4 4v2a3 3 0 0 0 3 3 3 3 0 0 0-3 3v2a4 4 0 0 1-4 4"/>',
    causal_inference:
      '<path d="M4 6h6"/><path d="M14 6h6"/><path d="M7 6l5 12"/><path d="M17 6l-5 12"/><circle cx="12" cy="18" r="2"/>',
    reporting:
      '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M8 13h8"/><path d="M8 17h5"/>',
    tabulation:
      '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18"/><path d="M3 15h18"/><path d="M9 3v18"/>',
  };

  onMount(() => startHealthPolling());

  function retryEngine() {
    engineOnline.set(null);
    probeEngine();
  }
</script>

<div class="shell">
  <aside role="navigation" aria-label="Primary">
    <div class="brand">
      <span class="brand-mark">
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
          stroke-linejoin="round"
        >
          <path d="M5 3h6l4 12a4 4 0 0 0 4 0" /><path d="M7 3h2" /><path
            d="M13 21a4 4 0 0 0 4 0l-2-6"
          />
        </svg>
      </span>
      <span class="brand-text">Statistics<span>Desktop</span></span>
    </div>

    {#each navGroups as group (group.heading)}
      <div class="nav-heading">
        <span>{group.heading}</span>
      </div>
      <div class="nav-group">
        {#each group.items as item (item.id)}
          <button
            class:active={$currentPage === item.id}
            class="nav-btn"
            aria-current={$currentPage === item.id ? "page" : undefined}
            onclick={() => currentPage.set(item.id)}
          >
            <span class="nav-icon" aria-hidden="true"
              >{@html icons[item.id]}</span
            >
            <span class="nav-label">{item.label}</span>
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
      {$engineOnline === false
        ? "Engine offline"
        : $engineOnline === true
          ? "Local models · online"
          : "Local models · v0.1"}
    </div>
  </aside>
  <main>
    {#if $engineOnline === false}
      <div class="engine-banner" role="alert">
        <span>
          The local analysis engine is unreachable. Pages may show failed
          requests until it comes back.
        </span>
        <button class="ghost small" onclick={retryEngine}
          >Retry connection</button
        >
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
    {:else if $currentPage === "mixed_models"}
      <MixedModelsPage />
    {:else if $currentPage === "psychometrics"}
      <PsychometricsPage />
    {:else if $currentPage === "causal_inference"}
      <CausalInferencePage />
    {:else if $currentPage === "reporting"}
      <ReportingPage />
    {:else if $currentPage === "tabulation"}
      <TabulationPage />
    {:else}
      <OutputPage />
    {/if}
  </main>
</div>

<LatexModal />

<style>
  .shell {
    position: relative;
    z-index: 1;
    display: flex;
    width: 100%;
    height: 100%;
    overflow: hidden;
  }

  aside {
    width: 232px;
    background: rgba(30, 32, 42, 0.3);
    border-right: 1px solid rgba(255, 255, 255, 0.08);
    padding: 18px 12px 14px;
    display: flex;
    flex-direction: column;
    flex-shrink: 0;
    position: relative;
    overflow-y: auto;
    gap: 2px;
    box-shadow: inset -1px 0 0 rgba(255, 255, 255, 0.03);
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

  .brand {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 0 8px 18px;
    margin-bottom: 4px;
    position: relative;
  }

  .brand-mark {
    width: 34px;
    height: 34px;
    flex-shrink: 0;
    display: grid;
    place-items: center;
    color: #fff;
    border-radius: 9px;
    background: linear-gradient(135deg, #4da3ff, #7a6bff);
    box-shadow: 0 4px 14px rgba(77, 163, 255, 0.35);
  }

  .brand-mark svg {
    width: 19px;
    height: 19px;
  }

  .brand-text {
    font-size: 17px;
    font-weight: 700;
    letter-spacing: -0.01em;
    color: var(--text);
    line-height: 1.1;
  }

  .brand-text span {
    display: block;
    font-weight: 600;
    font-size: 12px;
    letter-spacing: 0.03em;
    color: var(--muted);
  }

  .nav-heading {
    position: relative;
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 16px 10px 6px;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.14em;
    color: var(--muted);
    opacity: 0.9;
  }

  .nav-heading span {
    white-space: nowrap;
  }

  .nav-heading::after {
    content: "";
    flex: 1;
    height: 1px;
    background: linear-gradient(90deg, var(--border-soft), transparent);
  }

  .nav-group {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .nav-btn {
    position: relative;
    display: flex;
    align-items: center;
    gap: 10px;
    background: transparent;
    text-align: left;
    border-radius: 9px;
    padding: 9px 10px;
    /* border: 1px solid transparent; */
    color: var(--muted);
    font-weight: 500;
    font-size: 14.5px;
    transition:
      background 0.16s ease,
      color 0.16s ease,
      border-color 0.16s ease;
  }

  .nav-btn:hover {
    background: rgba(255, 255, 255, 0.06);
    border-color: rgba(255, 255, 255, 0.08);
    -webkit-backdrop-filter: blur(6px);
    backdrop-filter: blur(6px);
    color: var(--text);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06);
  }

  .nav-icon {
    width: 17px;
    height: 17px;
    flex-shrink: 0;
    display: grid;
    place-items: center;
    color: var(--muted);
    opacity: 0.9;
    transition: color 0.16s ease;
  }

  .nav-icon :global(svg) {
    width: 17px;
    height: 17px;
    stroke-width: 1.8;
  }

  .nav-btn:hover .nav-icon {
    color: #4da3ff;
  }

  .nav-btn.active {
    background: rgba(77, 163, 255, 0.14);
    border-color: rgba(77, 163, 255, 0.3);
    color: var(--text);
    -webkit-backdrop-filter: blur(8px);
    backdrop-filter: blur(8px);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.1),
      0 4px 14px rgba(77, 163, 255, 0.18);
  }

  .nav-btn.active::before {
    content: "";
    position: absolute;
    left: -1px;
    top: 20%;
    bottom: 20%;
    width: 3px;
    border-radius: 3px;
    background: #4da3ff;
  }

  .nav-btn.active .nav-icon {
    color: #7aa8ff;
  }

  .nav-label {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .side-footer {
    margin-top: auto;
    padding: 14px 10px 0;
    display: flex;
    align-items: center;
    gap: 7px;
    font-size: 11.5px;
    color: var(--muted);
    opacity: 0.9;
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

  main {
    flex: 1;
    overflow-y: auto;
    padding: 26px 32px;
  }
</style>
