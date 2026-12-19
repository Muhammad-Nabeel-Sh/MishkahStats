<script lang="ts">
  import { onMount } from "svelte";
  import RichText from "./RichText.svelte";
  import AddToReportButton from "./AddToReportButton.svelte";
  import { checklistBlock, designBlocks } from "../report/pageBlocks";
  import InlineText from "./InlineText.svelte";
  import FigureBlock from "./FigureBlock.svelte";
  import StepByStepPanel from "./StepByStepPanel.svelte";
  import { engineBase, engineFetch } from "../api";
  import { currentPage, pendingTestId, type Page } from "../stores";
  import type { FigureBlock as FigureBlockType } from "../types";
  import {
    designBlurb,
    designMatches,
    familyOf,
    familySize,
    type DesignFamily,
  } from "../studyDesignFamilies";

  // ── Shared display constants (served by /api/study-designs/meta) ────
  let meta = $state<any>({
    bias_labels: {},
    bias_descriptions: {},
    risk_colors: {},
    risk_order: [],
    bias_suggestions: {},
    level_labels: {},
    ev_colors: {},
    families: [] as DesignFamily[],
    wizard_goals: {} as Record<string, string>,
    wizard_trial_features: {} as Record<string, string>,
  });

  // ── Matrix presentation palette (opaque, tuned for the dark theme) ──
  const MATRIX_COLORS: Record<string, string> = {
    "Very High": "#a5222b",
    High: "#d64545",
    Moderate: "#c99a2e",
    Low: "#3a6ea8",
    "N/A": "#2b2d36",
  };
  const MATRIX_TEXT: Record<string, string> = {
    "Very High": "#ffffff",
    High: "#ffffff",
    Moderate: "#1c1a14",
    Low: "#ffffff",
    "N/A": "#8a8f9c",
  };

  // ── State ──────────────────────────────────────────────────────────
  type Section = "families" | "family" | "wizard" | "matrix" | "checklist" | "epi" | "detail";
  let section = $state<Section>("families");
  let designs = $state<any[]>([]);
  let selectedDesign = $state<any | null>(null);
  let error = $state("");
  let loading = $state(true);

  // Reference portal: the family being browsed and the search box.
  let familyKey = $state<string | null>(null);
  let searchQuery = $state("");
  const families = $derived<DesignFamily[]>(meta.families ?? []);
  const byId = $derived<Record<string, any>>(
    Object.fromEntries(designs.map((d) => [d.id, d])),
  );
  const currentFamily = $derived(families.find((f) => f.key === familyKey) ?? null);
  const tiers = $derived([...new Set(families.map((f) => f.tier))]);
  // One accent per family, shared by its portal card, sidebar entry and page.
  const FAMILY_COLORS: Record<string, string> = {
    trials: "#4da3ff",
    obs: "#2dd4bf",
    quasi: "#ffa421",
    dx: "#b18cff",
    synth: "#3ccf6e",
    other: "#fb7185",
  };
  const famColor = (key: string | null | undefined) =>
    FAMILY_COLORS[key ?? ""] ?? "var(--accent)";
  const searchHits = $derived(
    searchQuery.trim().length >= 2
      ? designs.filter((d) => designMatches(d, searchQuery))
      : [],
  );

  // Wizard
  let wizardGoal = $state("");
  let trialFeature = $state("");
  let hasIntervention = $state("");
  let randomization = $state("");
  let timeline = $state("");
  let comparison = $state("");
  let outcomeRarity = $state("");
  let clusterLevel = $state("");
  let wizardResults = $state<any[] | null>(null);
  let wizardMore = $state<any[]>([]);
  let showWizardMore = $state(false);

  // Bias matrix
  let matrixRows = $state<any[]>([]);

  // Epi calculator
  let epiSub = $state<string>("2x2");
  // Calculators grouped by what they answer; each line says what it returns.
  const EPI_GROUPS: {
    title: string;
    color: string;
    items: { id: string; label: string; desc: string }[];
  }[] = [
    {
      title: "Association",
      color: "#4da3ff",
      items: [
        { id: "2x2", label: "2×2 table", desc: "Risks, risk difference, relative risk, odds ratio, attributable risk, NNH, χ² and Fisher's exact test from a 2×2 table." },
        { id: "rateRatio", label: "Rate ratio (IRR)", desc: "Incidence rate ratio comparing events per person-time in two groups." },
        { id: "rateDiff", label: "Rate difference", desc: "Difference in incidence rates between two groups, per chosen multiplier." },
        { id: "por", label: "Prevalence odds ratio", desc: "Odds ratio of prevalent cases in a cross-sectional study." },
        { id: "prevRatio", label: "Prevalence ratio", desc: "Ratio of prevalences between exposed and unexposed groups." },
        { id: "nnh", label: "Number needed to harm", desc: "Risk difference and the number exposed for one extra case." },
      ],
    },
    {
      title: "Impact",
      color: "#3ccf6e",
      items: [
        { id: "af", label: "Attributable fractions", desc: "Attributable fraction in the exposed and in the population, from a 2×2 table." },
        { id: "impact", label: "Impact fraction", desc: "Cases that removing the exposure would prevent, and the impact fraction." },
      ],
    },
    {
      title: "Frequency and rates",
      color: "#2dd4bf",
      items: [
        { id: "prev", label: "Prevalence", desc: "Proportion of a population with the condition, with a confidence interval." },
        { id: "cumInc", label: "Cumulative incidence", desc: "Risk of new cases among those at risk over follow-up." },
        { id: "incRate", label: "Incidence rate", desc: "Events per person-time, scaled by a multiplier, with a confidence interval." },
        { id: "smr", label: "SMR / SIR", desc: "Observed over expected events (standardised mortality or incidence ratio)." },
        { id: "dsr", label: "Direct standardisation", desc: "Age- or stratum-standardised rate using a standard population." },
        { id: "isr", label: "Indirect standardisation", desc: "Expected counts from reference rates, and the standardised ratio." },
      ],
    },
    {
      title: "Tests and bias",
      color: "#b18cff",
      items: [
        { id: "diag", label: "Diagnostic test", desc: "Sensitivity, specificity, predictive values, likelihood ratios and post-test probabilities." },
        { id: "prevAdj", label: "Prevalence-adjusted values", desc: "Predictive values and post-test odds for a test at a given prevalence." },
        { id: "misclass", label: "Misclassification bias", desc: "Odds ratio corrected for imperfect exposure and outcome classification." },
        { id: "evalue", label: "E-value", desc: "How strong unmeasured confounding would need to be to explain away an estimate." },
      ],
    },
    {
      title: "Sample size",
      color: "#ffa421",
      items: [
        { id: "ssCohort", label: "Cohort study", desc: "Participants needed to detect a relative risk with the chosen power." },
        { id: "ssCC", label: "Case-control study", desc: "Cases and controls needed to detect an odds ratio with the chosen power." },
        { id: "ssPrev", label: "Prevalence survey", desc: "Participants needed to estimate a prevalence within a margin." },
      ],
    },
    {
      title: "Regression",
      color: "#fb7185",
      items: [
        { id: "poisson", label: "Poisson regression", desc: "Rate model for event counts with a person-time offset and one covariate." },
      ],
    },
  ];
  const epiCurrent = $derived(
    EPI_GROUPS.flatMap((g) => g.items.map((i) => ({ ...i, color: g.color }))).find(
      (i) => i.id === epiSub,
    ),
  );
  let epiResult = $state<any>(null);
  let epiBusy = $state(false);
  let epiA = $state(40);
  let epiB = $state(20);
  let epiC = $state(10);
  let epiD = $state(30);
  let epiAlpha = $state(0.05);
  // Diagnostic
  let diagTp = $state(85);
  let diagFp = $state(10);
  let diagFn = $state(15);
  let diagTn = $state(90);
  let diagPrev = $state(0.10);
  // Prevalence-adjusted
  let paSens = $state(0.85);
  let paSpec = $state(0.90);
  let paPrev = $state(0.02);
  let paPop = $state(10000);
  // Misclassification
  let mcOR = $state(2.0);
  let mcSensExp = $state(0.80);
  let mcSpecExp = $state(0.90);
  let mcSensOut = $state(0.85);
  let mcSpecOut = $state(0.95);
  // E-value
  let evEst = $state(2.5);
  let evIsRR = $state(true);
  let evLo = $state<number | null>(null);
  let evHi = $state<number | null>(null);
  let evRare = $state(false);
  let evP0 = $state<number | null>(null);
  // Sample size - cohort
  let ssRR = $state(2.0);
  let ssRiskU = $state(0.20);
  let ssAlpha = $state(0.05);
  let ssPower = $state(0.80);
  let ssRatio = $state(1.0);
  // Sample size - case-control
  let ssccOR = $state(2.0);
  let ssccP0 = $state(0.30);
  // Sample size - prevalence
  let sspPrev = $state(0.30);
  let sspMargin = $state(0.05);
  let sspDeff = $state(1.0);

  // ── New Epi Functions ──────────────────────────────────────────────
  // Cumulative Incidence
  let ciCases = $state(15);
  let ciPop = $state(500);
  let ciFU = $state(5);
  // Incidence Rate
  let irCases = $state(25);
  let irPT = $state(1000);
  let irMult = $state(1000);
  // NNH
  let nnhRE = $state(0.35);
  let nnhRU = $state(0.15);
  // SMR
  let smrObs = $state(45);
  let smrExp = $state(30);
  // DSR
  let dsrObs = $state("10,25,40");
  let dsrStudyPop = $state("20000,15000,10000");
  let dsrPop = $state("10000,8000,6000");
  // ISR
  let isrObs = $state("10,25,40");
  let isrRef = $state("0.001,0.002,0.003");
  let isrStudyPop = $state("10000,8000,6000");
  // Rate Ratio
  let rrCaseE = $state(20);
  let rrPTE = $state(800);
  let rrCaseU = $state(10);
  let rrPTU = $state(900);
  // Rate Difference
  let rdCaseE = $state(20);
  let rdPTE = $state(800);
  let rdCaseU = $state(10);
  let rdPTU = $state(900);
  let rdMult = $state(1000);
  // Prevalence
  let prevCases = $state(50);
  let prevPop = $state(200);
  // POR
  let porCasesE = $state(30);
  let porNonE = $state(70);
  let porCasesU = $state(15);
  let porNonU = $state(85);
  // Prevalence Ratio
  let prCasesE = $state(30);
  let prNE = $state(100);
  let prCasesU = $state(15);
  let prNU = $state(100);
  // Attributable Fractions
  let afA = $state(40);
  let afB = $state(20);
  let afC = $state(10);
  let afD = $state(30);
  // Impact Fraction
  let ifCases = $state(100);
  let ifRE = $state(0.3);
  let ifRU = $state(0.1);
  let ifPE = $state(0.4);
  // Poisson Regression
  let poisEvents = $state("10,20,15,25");
  let poisPT = $state("100,150,120,200");
  let poisCov = $state("1,2,1,3");

  // Bias checklist
  let checklistDesign = $state<string>("");
  let checklistBiases = $state<any[]>([]);
  let biasResponses = $state<Record<string, string>>({});

  // Outcome widget
  let outcomeParams = $state<Record<string, number>>({});
  let outcomeResult = $state<any | null>(null);
  let computing = $state(false);

  // ── API helpers ────────────────────────────────────────────────────
  async function apiGet<T>(path: string): Promise<T> {
    const res = await engineFetch(`${engineBase()}${path}`);
    if (!res.ok) throw new Error(`GET ${path} failed (${res.status})`);
    return res.json();
  }

  async function apiPost<T>(path: string, body: any): Promise<T> {
    const res = await engineFetch(`${engineBase()}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!res.ok) throw new Error(`POST ${path} failed (${res.status})`);
    return res.json();
  }

  // ── Load data ──────────────────────────────────────────────────────
  onMount(async () => {
    try {
      designs = await apiGet<any[]>("/api/study-designs");
      const rows = await apiGet<any[]>("/api/study-designs/bias-matrix");
      matrixRows = rows ?? [];
      const metaData = await apiGet<any>("/api/study-designs/meta");
      if (metaData) meta = { ...meta, ...metaData };
    } catch (e) {
      error = String(e);
    } finally {
      loading = false;
    }
  });

  // ── Wizard scoring (structured, server-side) ───────────────────────
  async function scoreWizard() {
    try {
      const data = await apiPost<any>("/api/study-designs/wizard", {
        goal: wizardGoal,
        trial_feature: hasIntervention.startsWith("Yes") ? trialFeature : "",
        has_intervention: hasIntervention,
        randomization,
        timeline,
        comparison,
        outcome_rarity: outcomeRarity,
        cluster: clusterLevel,
      });
      const toRec = (r: any) => ({
        id: r.id,
        name: r.name,
        icon: r.icon,
        evidence_pyramid: r.evidence_pyramid,
        aliases: r.aliases ?? [],
        matchScore: r.match_pct ?? 0,
      });
      wizardResults = (data.recommendations ?? []).map(toRec);
      wizardMore = (data.also_matching ?? []).map(toRec);
      showWizardMore = false;
    } catch (e) {
      error = String(e);
    }
  }

  function openAppLink(link: { test_id?: string; page?: string }) {
    if (link.test_id) {
      pendingTestId.set(link.test_id);
      currentPage.set("analyze");
    } else if (link.page) {
      currentPage.set(link.page as Page);
    }
  }

  async function openDesign(d: any) {
    try {
      const full = await apiGet<any>(
        `/api/study-designs/by-id/${encodeURIComponent(d.id)}`,
      );
      selectedDesign = full ?? d;
    } catch {
      selectedDesign = d;
    }
    familyKey = familyOf(families, d.id)?.family.key ?? familyKey;
    section = "detail";
    outcomeResult = null;
    outcomeParams = {};
  }

  // ── Outcome widget helpers ─────────────────────────────────────────


  async function computeOutcome() {
    if (!selectedDesign) return;
    computing = true;
    try {
      const result = await apiPost("/api/study-designs/compute", {
        design_id: selectedDesign.id,
        design_name: selectedDesign.name,
        params: outcomeParams,
      });
      outcomeResult = result;
    } catch (e) {
      outcomeResult = { error: String(e) };
    } finally {
      computing = false;
    }
  }

  // ── Bias checklist helpers ─────────────────────────────────────────
  async function loadChecklist() {
    if (!checklistDesign) return;
    try {
      const data = await apiPost<any>("/api/study-designs/bias-checklist", {
        design_id: checklistDesign,
      });
      checklistBiases = data.biases || [];
      biasResponses = {};
      for (const b of checklistBiases) {
        biasResponses[b.key] = "Not Addressed";
      }
    } catch (e) {
      error = String(e);
    }
  }

  $effect(() => {
    if (checklistDesign) loadChecklist();
  });

  const notAddressed = $derived(
    checklistBiases.filter((b) => biasResponses[b.key] === "Not Addressed"),
  );
  const partiallyAddressed = $derived(
    checklistBiases.filter((b) => biasResponses[b.key] === "Partially"),
  );
  const fullyAddressed = $derived(
    checklistBiases.filter((b) => biasResponses[b.key] === "Fully Addressed"),
  );

  // ── Bias matrix FigureBlock ────────────────────────────────────────
  // Built from the matrix data and rendered through <FigureBlock> so the
  // heatmap gets the fullscreen button / export menu like every other chart.
  const matrixBlock = $derived.by<FigureBlockType | null>(() => {
    if (!matrixRows.length) return null;
    const biasKeys = Object.values(meta.bias_labels) as string[];
    const designLabels = matrixRows.map((r: any) => r.Design);
    const riskValues: Record<string, number> = {
      "Very High": 0,
      High: 1,
      Moderate: 2,
      Low: 3,
      "N/A": 4,
    };
    const z = matrixRows.map((r: any) =>
      biasKeys.map((bk) => riskValues[r[bk]] ?? 4),
    );
    const text = matrixRows.map((r: any) =>
      biasKeys.map((bk) => r[bk] ?? "N/A"),
    );
    return {
      type: "figure",
      title: "Bias Vulnerability Matrix",
      plotly: {
        data: [
          {
            z,
            x: biasKeys,
            y: designLabels,
            text,
            texttemplate: "%{text}",
            textfont: { size: 10, color: "white" },
            type: "heatmap",
            colorscale: [
              [0, MATRIX_COLORS["Very High"]],
              [0.25, MATRIX_COLORS["High"]],
              [0.5, MATRIX_COLORS["Moderate"]],
              [0.75, MATRIX_COLORS["Low"]],
              [1, MATRIX_COLORS["N/A"]],
            ],
            zmin: 0,
            zmax: 4,
            showscale: false,
            hovertemplate: "<b>%{y}</b><br>%{x}: %{text}<extra></extra>",
          },
        ],
        layout: {
          template: "plotly_dark",
          font: { color: "#fafafa" },
          height: Math.max(420, 80 + 46 * designLabels.length),
          // Generous top/left margins plus automargin keep the rotated bias
          // labels and the design names from being clipped.
          margin: { l: 16, r: 14, t: 80, b: 14 },
          xaxis: {
            side: "top",
            tickangle: -30,
            automargin: true,
            gridcolor: "#2e303b",
            zeroline: false,
          },
          yaxis: {
            tickfont: { size: 11 },
            automargin: true,
            gridcolor: "#2e303b",
            zeroline: false,
          },
        },
      },
    } as FigureBlockType;
  });

  // ── Sub-view rendering helpers ─────────────────────────────────────
  function formatValue(v: any): string {
    if (typeof v === "number") {
      return v === Infinity || v === -Infinity
        ? "\u221e"
        : Number.isFinite(v)
          ? String(Math.round(v * 1000) / 1000)
          : "\u221e";
    }
    return String(v);
  }

  // ── Epi calculator ───────────────────────────────────────────────
  async function epiCompute() {
    epiBusy = true;
    epiResult = null;
    try {
      let res: any;
      if (epiSub === "2x2") {
        res = await apiPost<any>("/api/epi/2x2", { a: epiA, b: epiB, c: epiC, d: epiD, alpha: epiAlpha });
      } else if (epiSub === "diag") {
        res = await apiPost<any>("/api/epi/diagnostic", { tp: diagTp, fp: diagFp, fn: diagFn, tn: diagTn, prevalence: diagPrev || null });
      } else if (epiSub === "prevAdj") {
        res = await apiPost<any>("/api/epi/prevalence-adjusted", { sensitivity: paSens, specificity: paSpec, prevalence: paPrev, population: paPop });
      } else if (epiSub === "misclass") {
        res = await apiPost<any>("/api/epi/misclassification", { observed_or: mcOR, sens_exposure: mcSensExp, spec_exposure: mcSpecExp, sens_outcome: mcSensOut, spec_outcome: mcSpecOut });
      } else if (epiSub === "evalue") {
        res = await apiPost<any>("/api/epi/e-value", { estimate: evEst, is_rr: evIsRR, ci_lower: evLo ?? null, ci_upper: evHi ?? null, rare_outcome: evRare, baseline_risk: evIsRR ? null : (evP0 || null) });
      } else if (epiSub === "ssCohort") {
        res = await apiPost<any>("/api/epi/sample-size/cohort", { rr: ssRR, risk_unexposed: ssRiskU, alpha: ssAlpha, power: ssPower, ratio: ssRatio });
      } else if (epiSub === "ssCC") {
        res = await apiPost<any>("/api/epi/sample-size/case-control", { or_val: ssccOR, prob_exposed_control: ssccP0, alpha: ssAlpha, power: ssPower });
      } else if (epiSub === "ssPrev") {
        res = await apiPost<any>("/api/epi/sample-size/prevalence", { prevalence: sspPrev, margin: sspMargin, alpha: ssAlpha, design_effect: sspDeff });
      } else if (epiSub === "cumInc") {
        res = await apiPost<any>("/api/epi/cumulative-incidence", { cases: ciCases, population_at_risk: ciPop, follow_up_time: ciFU || null, alpha: epiAlpha });
      } else if (epiSub === "incRate") {
        res = await apiPost<any>("/api/epi/incidence-rate", { cases: irCases, person_time: irPT, multiplier: irMult, alpha: epiAlpha });
      } else if (epiSub === "nnh") {
        res = await apiPost<any>("/api/epi/nnh", { risk_exposed: nnhRE, risk_unexposed: nnhRU });
      } else if (epiSub === "smr") {
        res = await apiPost<any>("/api/epi/smr", { observed: smrObs, expected: smrExp, alpha: epiAlpha });
      } else if (epiSub === "dsr") {
        res = await apiPost<any>("/api/epi/dsr", { observed_counts: dsrObs.split(",").map(Number), study_pop: dsrStudyPop.split(",").map(Number), standard_pop: dsrPop.split(",").map(Number) });
      } else if (epiSub === "isr") {
        res = await apiPost<any>("/api/epi/isr", { observed_counts: isrObs.split(",").map(Number), reference_rates: isrRef.split(",").map(Number), study_pop: isrStudyPop.split(",").map(Number) });
      } else if (epiSub === "rateRatio") {
        res = await apiPost<any>("/api/epi/rate-ratio", { cases_e: rrCaseE, pt_e: rrPTE, cases_u: rrCaseU, pt_u: rrPTU, alpha: epiAlpha });
      } else if (epiSub === "rateDiff") {
        res = await apiPost<any>("/api/epi/rate-difference", { cases_e: rdCaseE, pt_e: rdPTE, cases_u: rdCaseU, pt_u: rdPTU, multiplier: rdMult, alpha: epiAlpha });
      } else if (epiSub === "prev") {
        res = await apiPost<any>("/api/epi/prevalence", { cases: prevCases, population: prevPop, alpha: epiAlpha });
      } else if (epiSub === "por") {
        res = await apiPost<any>("/api/epi/prevalence-odds-ratio", { cases_exp: porCasesE, non_cases_exp: porNonE, cases_unexp: porCasesU, non_cases_unexp: porNonU, alpha: epiAlpha });
      } else if (epiSub === "prevRatio") {
        res = await apiPost<any>("/api/epi/prevalence-ratio", { cases_exp: prCasesE, n_exp: prNE, cases_unexp: prCasesU, n_unexp: prNU, alpha: epiAlpha });
      } else if (epiSub === "af") {
        res = await apiPost<any>("/api/epi/attributable-fractions", { a: afA, b: afB, c: afC, d: afD });
      } else if (epiSub === "impact") {
        res = await apiPost<any>("/api/epi/impact-fraction", { cases_observed: ifCases, risk_exposed: ifRE, risk_unexposed: ifRU, prevalence_exposure: ifPE });
      } else if (epiSub === "poisson") {
        res = await apiPost<any>("/api/epi/poisson-regression", { events: poisEvents.split(",").map(Number), person_time: poisPT.split(",").map(Number), covariates: { x: poisCov.split(",").map(Number) }, alpha: epiAlpha });
      }
      epiResult = res;
    } catch (e) {
      epiResult = { blocks: [{ type: "error", content: String(e) }] };
    } finally {
      epiBusy = false;
    }
  }

  function setSection(s: Section) {
    section = s;
    if (s !== "detail") selectedDesign = null;
  }

  function openFamily(key: string) {
    familyKey = key;
    searchQuery = "";
    setSection("family");
  }

  function openFamilies() {
    familyKey = null;
    setSection("families");
  }
</script>

<div class="sd-page">
  <div class="sd-sidebar">
    <h3>Study Designs</h3>

    <div class="sidebar-tools">
      <button
        class={section === "wizard" ? "" : "secondary"}
        onclick={() => setSection("wizard")}
      >
        Design Wizard
      </button>
      <button
        class={section === "matrix" ? "" : "secondary"}
        onclick={() => setSection("matrix")}
      >
        Bias Matrix
      </button>
      <button
        class={section === "checklist" ? "" : "secondary"}
        onclick={() => setSection("checklist")}
      >
        Bias Checklist
      </button>
      <button
        class={section === "epi" ? "" : "secondary"}
        onclick={() => setSection("epi")}
      >
        Epi Calculator
      </button>
    </div>

    <hr class="sidebar-divider" />

    {#if loading}
      <p class="hint">Loading designs...</p>
    {:else if currentFamily && (section === "family" || section === "detail")}
      <button class="ghost side-back" onclick={openFamilies}>
        &lsaquo; All design families
      </button>
      <h4 class="side-family" style="--fam: {famColor(currentFamily.key)}">
        {currentFamily.name}
      </h4>
      {#each currentFamily.groups as g (g.name)}
        {#if currentFamily.groups.length > 1}
          <span class="side-group">{g.name}</span>
        {/if}
        {#each g.ids.filter((id) => byId[id]) as id (id)}
          <button
            class="design-btn {selectedDesign?.id === id ? '' : 'secondary'}"
            onclick={() => openDesign(byId[id])}
            title={byId[id].name}
          >
            {byId[id].icon}
            {byId[id].name}
          </button>
        {/each}
      {/each}
    {:else}
      <h4>Design families</h4>
      <button
        class="family-link {section === 'families' ? '' : 'secondary'}"
        onclick={openFamilies}
      >
        <span>All families</span>
        <span class="count">{designs.length}</span>
      </button>
      {#each families as f (f.key)}
        <button
          class="family-link secondary"
          style="--fam: {famColor(f.key)}"
          onclick={() => openFamily(f.key)}
        >
          <span class="fam-dot-name"><span class="fam-dot" aria-hidden="true"></span>{f.name}</span>
          <span class="count">{familySize(f)}</span>
        </button>
      {/each}
    {/if}
  </div>

  <div class="sd-main">
    {#if error}
      <div class="sec sec-error">{error}</div>
    {/if}

    {#if loading}
      <div class="sec sec-blue">Loading study designs...</div>
    {:else if section === "families"}
      <!-- ── DESIGN FAMILIES (portal) ──────────────────────────── -->
      <h2>Design reference</h2>
      <p class="portal-sub">
        Start with the kind of study you are planning or reading. Each family
        opens the designs that belong to it.
      </p>
      <div class="portal-search">
        <input
          type="search"
          bind:value={searchQuery}
          placeholder="Search all {designs.length} designs by name, alias or description"
          aria-label="Search study designs"
        />
        <button class="secondary" onclick={() => setSection("wizard")}>
          Not sure? Answer a few questions in the Design Wizard
        </button>
      </div>

      {#if searchQuery.trim().length >= 2}
        {#if searchHits.length}
          <p class="hint">
            {searchHits.length} design{searchHits.length === 1 ? "" : "s"} match
            &ldquo;{searchQuery.trim()}&rdquo;
          </p>
          <div class="design-cards">
            {#each searchHits as d (d.id)}
              {@const where = familyOf(families, d.id)}
              <button class="design-card" onclick={() => openDesign(d)}>
                <span class="card-head">
                  <span class="card-name">{d.icon} {d.name}</span>
                  <span class="level-badge" data-l={d.evidence_pyramid}
                    >Level {d.evidence_pyramid}</span
                  >
                </span>
                {#if where}
                  <span class="card-family">{where.family.name}: {where.group}</span>
                {/if}
                <span class="card-blurb">{designBlurb(d.sections?.definition)}</span>
              </button>
            {/each}
          </div>
        {:else}
          <div class="sec sec-amber">
            No design matches &ldquo;{searchQuery.trim()}&rdquo;. Try another
            name, or answer a few questions in the Design Wizard.
          </div>
        {/if}
      {:else}
        {#each tiers as tier (tier)}
          <h3 class="portal-tier">{tier}</h3>
          <div class="portal-grid">
            {#each families.filter((f) => f.tier === tier) as f (f.key)}
              <button
                class="portal-card"
                style="--fam: {famColor(f.key)}"
                onclick={() => openFamily(f.key)}
              >
                <span class="card-head">
                  <span class="portal-name">{f.name}</span>
                  <span class="portal-count">{familySize(f)} designs</span>
                </span>
                <span class="portal-lead">{f.lead}</span>
                {#if f.groups.length > 1}
                  <span class="portal-chips">
                    {#each f.groups as g (g.name)}<span class="chip">{g.name}</span>{/each}
                  </span>
                {/if}
                <span class="portal-eg">
                  For example {f.groups
                    .flatMap((g) => g.ids)
                    .slice(0, 3)
                    .map((id) => byId[id]?.name)
                    .filter(Boolean)
                    .join(", ")}
                </span>
              </button>
            {/each}
          </div>
        {/each}
      {/if}
    {:else if section === "family" && currentFamily}
      <!-- ── ONE FAMILY ──────────────────────────────────────────── -->
      <nav class="crumbs" aria-label="Breadcrumb">
        <button class="link-btn" onclick={openFamilies}>All design families</button>
        <span aria-hidden="true">&rsaquo;</span>
        <span>{currentFamily.name}</span>
      </nav>
      <h2 class="family-title" style="--fam: {famColor(currentFamily.key)}">
        {currentFamily.name}
      </h2>
      <p class="portal-sub">{currentFamily.lead}</p>
      {#each currentFamily.groups as g (g.name)}
        {#if currentFamily.groups.length > 1}
          <h3 class="group-title">{g.name}</h3>
        {/if}
        <div class="design-cards">
          {#each g.ids.filter((id) => byId[id]) as id (id)}
            {@const d = byId[id]}
            <button class="design-card" onclick={() => openDesign(d)}>
              <span class="card-head">
                <span class="card-name">{d.icon} {d.name}</span>
                <span class="level-badge" data-l={d.evidence_pyramid}
                  >Level {d.evidence_pyramid}</span
                >
              </span>
              <span class="card-blurb">{designBlurb(d.sections?.definition)}</span>
            </button>
          {/each}
        </div>
      {/each}
    {:else if section === "wizard"}
      <!-- ── WIZARD ─────────────────────────────────────────────── -->
      <h2>Interactive Study Design Wizard</h2>
      <div class="sec sec-blue">
        Answer a few questions to narrow down which study design is most
        appropriate for your research question. This tool is for guidance only —
        consult a biostatistician or epidemiologist for final design decisions.
      </div>

      <h3>Your Research Parameters</h3>
      <div class="wizard-grid">
        <div class="wizard-wide">
          <label for="wiz-goal">What is the study for?</label>
          <select id="wiz-goal" bind:value={wizardGoal}>
            <option value="">-- Select --</option>
            {#each Object.entries(meta.wizard_goals ?? {}) as [key, label] (key)}
              <option value={key}>{label}</option>
            {/each}
            <option value="">Not sure</option>
          </select>
        </div>
        <div>
          <label for="wiz-int">Do you assign an intervention?</label>
          <select id="wiz-int" bind:value={hasIntervention}>
            <option value="">-- Select --</option>
            <option value="Yes - I control the exposure"
              >Yes — I control the exposure</option
            >
            <option value="No - I observe exposures as they occur"
              >No — I observe exposures as they occur</option
            >
          </select>
        </div>
        <div>
          <label for="wiz-rand">Can you randomize?</label>
          <select id="wiz-rand" bind:value={randomization}>
            <option value="">-- Select --</option>
            <option value="Yes">Yes</option>
            <option value="No">No</option>
            <option value="Not applicable (no intervention)"
              >Not applicable (no intervention)</option
            >
          </select>
        </div>
        <div>
          <label for="wiz-time">When is the outcome measured?</label>
          <select id="wiz-time" bind:value={timeline}>
            <option value="">-- Select --</option>
            <option value="After the intervention (prospective)"
              >After the intervention (prospective)</option
            >
            <option value="Looking back (retrospective)"
              >Looking back (retrospective)</option
            >
            <option value="At the same time (cross-sectional)"
              >At the same time (cross-sectional)</option
            >
          </select>
        </div>
        <div>
          <label for="wiz-comp">Do you have a comparison group?</label>
          <select id="wiz-comp" bind:value={comparison}>
            <option value="">-- Select --</option>
            <option value="Yes - a separate control/comparison group"
              >Yes — a separate control/comparison group</option
            >
            <option value="No - all participants receive the same treatment"
              >No — all participants receive the same treatment</option
            >
            <option value="Each participant serves as their own control"
              >Each participant serves as their own control</option
            >
          </select>
        </div>
        <div>
          <label for="wiz-rare">Is the outcome rare?</label>
          <select id="wiz-rare" bind:value={outcomeRarity}>
            <option value="">-- Select --</option>
            <option value="No - common outcome (>10%)"
              >No — common outcome (&gt;10%)</option
            >
            <option value="Yes - rare outcome (<5%)"
              >Yes — rare outcome (&lt;5%)</option
            >
            <option value="Not sure">Not sure</option>
          </select>
        </div>
        <div>
          <label for="wiz-cluster">Is the intervention delivered at the group level?</label>
          <select id="wiz-cluster" bind:value={clusterLevel}>
            <option value="">-- Select --</option>
            <option value="No - individual level">No — individual level</option>
            <option value="Yes - group/school/clinic level"
              >Yes — group/school/clinic level</option
            >
          </select>
        </div>
        {#if hasIntervention.startsWith("Yes")}
          <div class="wizard-wide">
            <label for="wiz-feature">Is there anything special about the trial?</label>
            <select id="wiz-feature" bind:value={trialFeature}>
              <option value="">-- Select --</option>
              {#each Object.entries(meta.wizard_trial_features ?? {}) as [key, label] (key)}
                <option value={key}>{label}</option>
              {/each}
            </select>
          </div>
        {/if}
      </div>

      <button
        onclick={scoreWizard}
        disabled={!wizardGoal &&
          !hasIntervention &&
          !randomization &&
          !timeline &&
          !comparison &&
          !outcomeRarity &&
          !clusterLevel}
      >
        Find My Design
      </button>

      {#if wizardResults !== null}
        <hr class="section-divider" />
        <h3>Recommended Designs</h3>
        {#if wizardResults.length === 0}
          <div class="sec sec-amber">
            No designs closely match your answers. Change an answer, browse the
            design families, or consult a research methodologist.
          </div>
          <button class="secondary" onclick={openFamilies}>Browse design families</button>
        {:else}
          <p class="hint">
            Based on your answers, the following designs may be most
            appropriate:
          </p>
          <div class="wizard-results">
            {#each wizardResults as rec (rec.name)}
              <div class="rec-card">
                <div class="rec-icon">{rec.icon}</div>
                <div class="rec-body">
                  <strong>{rec.name}</strong>
                  <div class="rec-meta">
                    Evidence Level: <strong>{rec.evidence_pyramid}</strong>
                  </div>
                  <div class="rec-match">
                    Match: {Math.round(rec.matchScore * 100)}%
                  </div>
                  {#if rec.aliases?.length}
                    <div class="rec-aliases">
                      Also known as: {rec.aliases.slice(0, 3).join(", ")}
                    </div>
                  {/if}
                  <button class="view-btn" onclick={() => openDesign(rec)}>
                    View Details
                  </button>
                </div>
              </div>
            {/each}
          </div>
          {#if wizardMore.length}
            <p class="hint wizard-more">
              {wizardMore.length} more design{wizardMore.length === 1 ? "" : "s"}
              match{wizardMore.length === 1 ? "es" : ""} as well as the last one shown.
              <button class="link-btn" onclick={() => (showWizardMore = !showWizardMore)}>
                {showWizardMore ? "Hide them" : "Show them"}
              </button>
            </p>
            {#if showWizardMore}
              <div class="design-cards">
                {#each wizardMore as rec (rec.id)}
                  <button class="design-card" onclick={() => openDesign(rec)}>
                    <span class="card-head">
                      <span class="card-name">{rec.icon} {rec.name}</span>
                      <span class="level-badge" data-l={rec.evidence_pyramid}
                        >Level {rec.evidence_pyramid}</span
                      >
                    </span>
                    <span class="card-blurb"
                      >{designBlurb(byId[rec.id]?.sections?.definition)}</span
                    >
                  </button>
                {/each}
              </div>
            {/if}
          {/if}
        {/if}

        <hr class="section-divider" />
        <h4>Understanding Your Results</h4>
        <div class="sec sec-blue">
          The wizard scores designs based on <strong>matching criteria</strong>,
          not statistical validity. A high match score means the design fits
          your structural parameters, not that it is automatically the best
          choice. Consider:
          <br /><br />
          - <strong>Feasibility</strong>: Do you have the resources, time, and
          access to participants?<br />
          - <strong>Ethics</strong>: Is randomization ethical? Is withholding
          the intervention acceptable?<br />
          - <strong>Bias profile</strong>: What are the key vulnerabilities of
          the recommended design?<br />
          - <strong>Sample size</strong>: Do you have enough participants for
          adequate statistical power?
        </div>
      {/if}
    {:else if section === "matrix"}
      <!-- ── BIAS MATRIX ────────────────────────────────────────── -->
      <h2>Bias Vulnerability Matrix</h2>
      <div class="sec sec-blue">
        This matrix shows which biases pose the greatest threat to each study
        design. Darker red cells indicate higher vulnerability. Use this to
        identify which biases you need to address in your study design and
        analysis.
      </div>

      {#if matrixRows.length > 0}
        {#if matrixBlock}
          <!-- Below this width the matrix scrolls sideways instead of squeezing
               its cells: room for the design names plus ~56px per bias. -->
          <FigureBlock
            block={matrixBlock}
            cacheKey="bias-matrix"
            minPlotWidth={360 + 56 * Object.keys(meta.bias_labels).length}
          />
        {:else}
          <div class="sec sec-blue">Preparing bias matrix...</div>
        {/if}

        <hr class="section-divider" />
        <h3>Legend</h3>
        <div class="legend-row">
          {#each meta.risk_order as risk}
            <div
              class="legend-chip"
              style="background:{MATRIX_COLORS[risk] ??
                '#2b2d36'}; color:{MATRIX_TEXT[risk] ?? 'white'};"
            >
              {risk}
            </div>
          {/each}
        </div>

        <hr class="section-divider" />
        <details>
          <summary class="details-toggle">Bias Definitions</summary>
          <div class="definitions-box">
            {#each Object.entries(meta.bias_labels) as [key, label]}
              <div class="def-row">
                <span class="def-label">{label}</span>
                {meta.bias_descriptions[key] || ""}
              </div>
            {/each}
          </div>
        </details>
      {/if}
    {:else if section === "checklist"}
      <!-- ── BIAS CHECKLIST ──────────────────────────────────────── -->
      <h2>Bias Checklist Tool</h2>
      <div class="sec sec-blue">
        Select a study design and check which biases you have addressed. The
        tool will summarize your remaining vulnerabilities and suggest
        mitigation strategies.
      </div>

      <label>Select a study design</label>
      <select bind:value={checklistDesign}>
        <option value="">-- Choose a design --</option>
        {#each designs as d (d.id)}
          <option value={d.id}>{d.icon} {d.name}</option>
        {/each}
      </select>

      {#if checklistBiases.length > 0}
        {@const designObj = designs.find((d) => d.id === checklistDesign)}
        <h3>{designObj?.icon || ""} {designObj?.name || ""} — Bias Assessment</h3>
        <AddToReportButton
          disabled={checklistBiases.length === 0}
          build={() =>
            [checklistBlock(designObj?.name || checklistDesign, checklistBiases, biasResponses, (b) => b.key)]}
        />

        <p class="hint">
          For each bias, indicate whether you have addressed it in your study
          design:
        </p>

        <div class="checklist-items">
          {#each checklistBiases as bias (bias.key)}
            <div
              class="checklist-item"
              style="border-left:4px solid {meta.risk_colors[bias.risk] || 'gray'};"
            >
              <div class="checklist-item-header">
                <div>
                  <strong>{bias.label}</strong>
                  {#if bias.detail}
                    <span class="checklist-detail"><RichText text={bias.detail} /></span>
                  {/if}
                </div>
                <span
                  class="risk-badge"
                  style="background:{meta.risk_colors[bias.risk] || 'gray'};"
                >
                  {bias.risk}
                </span>
              </div>
              {#if bias.risk !== "N/A"}
                <select bind:value={biasResponses[bias.key]}>
                  <option value="Not Addressed">Not Addressed</option>
                  <option value="Partially">Partially</option>
                  <option value="Fully Addressed">Fully Addressed</option>
                  <option value="N/A for my study">N/A for my study</option>
                </select>
              {/if}
            </div>
          {/each}
        </div>

        <hr class="section-divider" />
        <div class="metrics-row">
          <div class="metric-card">
            <div class="metric-value">{fullyAddressed.length}</div>
            <div class="metric-label">Fully Addressed</div>
          </div>
          <div class="metric-card">
            <div class="metric-value">{partiallyAddressed.length}</div>
            <div class="metric-label">Partially Addressed</div>
          </div>
          <div class="metric-card">
            <div class="metric-value">{notAddressed.length}</div>
            <div class="metric-label">Not Addressed</div>
          </div>
        </div>

        {#if notAddressed.length > 0}
          <div class="sec sec-amber">
            <strong>Vulnerabilities to address</strong>:
            {notAddressed.map((b) => b.label).join(", ")}
          </div>
          <h4>Suggestions</h4>
          <div class="suggestions-list">
            {#each notAddressed as bias}
              {@const suggestion = meta.bias_suggestions[bias.label]}
              {#if suggestion}
                <div class="suggestion-item">
                  <strong>{bias.label}</strong>: {suggestion}
                </div>
              {/if}
            {/each}
          </div>
        {:else if notAddressed.length === 0 && partiallyAddressed.length === 0}
          <div class="sec sec-teal">
            All biases have been addressed. Your study design is robust against
            the identified threats to validity.
          </div>
        {:else}
          <div class="sec sec-blue">
            Most biases are addressed, but some need further attention. Review
            the suggestions above.
          </div>
        {/if}
      {/if}
    {:else if section === "epi"}
      <!-- ── EPIDEMIOLOGY CALCULATOR ───────────────────────────────── -->
      <h2>Epidemiology Calculator</h2>
      <p class="portal-sub">
        Standalone calculators for common epidemiological measures. Pick a
        calculator, enter your numbers and compute.
      </p>

      <div class="epi-layout">
        <nav class="epi-menu" aria-label="Epidemiology calculators">
          {#each EPI_GROUPS as g (g.title)}
            <div class="epi-menu-group" style="--grp: {g.color}">
              <span class="epi-menu-title">{g.title}</span>
              {#each g.items as item (item.id)}
                <button
                  class="epi-menu-item"
                  class:active={epiSub === item.id}
                  aria-current={epiSub === item.id ? "true" : undefined}
                  onclick={() => { epiSub = item.id; epiResult = null; }}
                >
                  {item.label}
                </button>
              {/each}
            </div>
          {/each}
        </nav>

        <div class="epi-main">
        <section class="epi-panel" style="--grp: {epiCurrent?.color ?? 'var(--accent)'}">
          <header class="epi-panel-head">
            <h3>{epiCurrent?.label}</h3>
            <p>{epiCurrent?.desc}</p>
          </header>

      {#if epiSub === "2x2"}
        <table class="epi-ct">
          <thead>
            <tr>
              <th></th>
              <th scope="col">Outcome +</th>
              <th scope="col">Outcome −</th>
              <th scope="col" class="tot">Total</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">Exposed</th>
              <td><input type="number" bind:value={epiA} min="0" aria-label="a: exposed with outcome" /></td>
              <td><input type="number" bind:value={epiB} min="0" aria-label="b: exposed without outcome" /></td>
              <td class="tot">{(epiA ?? 0) + (epiB ?? 0)}</td>
            </tr>
            <tr>
              <th scope="row">Unexposed</th>
              <td><input type="number" bind:value={epiC} min="0" aria-label="c: unexposed with outcome" /></td>
              <td><input type="number" bind:value={epiD} min="0" aria-label="d: unexposed without outcome" /></td>
              <td class="tot">{(epiC ?? 0) + (epiD ?? 0)}</td>
            </tr>
            <tr class="tot">
              <th scope="row">Total</th>
              <td>{(epiA ?? 0) + (epiC ?? 0)}</td>
              <td>{(epiB ?? 0) + (epiD ?? 0)}</td>
              <td>{(epiA ?? 0) + (epiB ?? 0) + (epiC ?? 0) + (epiD ?? 0)}</td>
            </tr>
          </tbody>
        </table>
        <div class="epi-grid">
          <div>
            <label for="epi-2x2-alpha">α</label>
            <input id="epi-2x2-alpha" type="number" bind:value={epiAlpha} min="0.001" max="0.5" step="0.01" />
          </div>
        </div>
      {:else if epiSub === "diag"}
        <div class="epi-grid">
          <div><label>True Positives (TP)</label><input type="number" bind:value={diagTp} min="0" /></div>
          <div><label>False Positives (FP)</label><input type="number" bind:value={diagFp} min="0" /></div>
          <div><label>False Negatives (FN)</label><input type="number" bind:value={diagFn} min="0" /></div>
          <div><label>True Negatives (TN)</label><input type="number" bind:value={diagTn} min="0" /></div>
          <div><label>Prevalence (optional)</label><input type="number" bind:value={diagPrev} min="0" max="1" step="0.01" /></div>
        </div>
      {:else if epiSub === "prevAdj"}
        <div class="epi-grid">
          <div><label>Sensitivity</label><input type="number" bind:value={paSens} min="0" max="1" step="0.01" /></div>
          <div><label>Specificity</label><input type="number" bind:value={paSpec} min="0" max="1" step="0.01" /></div>
          <div><label>Prevalence</label><input type="number" bind:value={paPrev} min="0" max="1" step="0.01" /></div>
          <div><label>Population</label><input type="number" bind:value={paPop} min="1" /></div>
        </div>
      {:else if epiSub === "misclass"}
        <div class="epi-grid">
          <div><label>Observed OR</label><input type="number" bind:value={mcOR} min="0" step="0.1" /></div>
          <div><label>Sensitivity (exposure)</label><input type="number" bind:value={mcSensExp} min="0" max="1" step="0.01" /></div>
          <div><label>Specificity (exposure)</label><input type="number" bind:value={mcSpecExp} min="0" max="1" step="0.01" /></div>
          <div><label>Sensitivity (outcome)</label><input type="number" bind:value={mcSensOut} min="0" max="1" step="0.01" /></div>
          <div><label>Specificity (outcome)</label><input type="number" bind:value={mcSpecOut} min="0" max="1" step="0.01" /></div>
        </div>
      {:else if epiSub === "evalue"}
        <div class="epi-grid">
          <div><label>Estimate (RR or OR)</label><input type="number" bind:value={evEst} min="0" step="0.1" /></div>
          <div>
            <label>Estimate type</label>
            <select bind:value={evIsRR}>
              <option value={true}>Relative Risk (RR)</option>
              <option value={false}>Odds Ratio (OR)</option>
            </select>
          </div>
          <div><label>CI lower (optional)</label><input type="number" bind:value={evLo} min="0" step="0.1" /></div>
          <div><label>CI upper (optional)</label><input type="number" bind:value={evHi} min="0" step="0.1" /></div>
          {#if !evIsRR}
            <div>
              <label>Outcome frequency</label>
              <select bind:value={evRare}>
                <option value={false}>Common (≥ 15%)</option>
                <option value={true}>Rare (&lt; 15%)</option>
              </select>
            </div>
            <div><label>Baseline risk p₀ (optional)</label><input type="number" bind:value={evP0} min="0" max="1" step="0.01" /></div>
          {/if}
        </div>
      {:else if epiSub === "ssCohort"}
        <div class="epi-grid">
          <div><label>Expected RR</label><input type="number" bind:value={ssRR} min="0" step="0.1" /></div>
          <div><label>Risk (unexposed)</label><input type="number" bind:value={ssRiskU} min="0" max="1" step="0.01" /></div>
          <div><label>α</label><input type="number" bind:value={ssAlpha} min="0.001" max="0.5" step="0.01" /></div>
          <div><label>Power</label><input type="number" bind:value={ssPower} min="0.5" max="1" step="0.01" /></div>
          <div><label>Allocation ratio</label><input type="number" bind:value={ssRatio} min="0.1" step="0.1" /></div>
        </div>
      {:else if epiSub === "ssCC"}
        <div class="epi-grid">
          <div><label>Expected OR</label><input type="number" bind:value={ssccOR} min="0" step="0.1" /></div>
          <div><label>P(exposed | controls)</label><input type="number" bind:value={ssccP0} min="0" max="1" step="0.01" /></div>
          <div><label>α</label><input type="number" bind:value={ssAlpha} min="0.001" max="0.5" step="0.01" /></div>
          <div><label>Power</label><input type="number" bind:value={ssPower} min="0.5" max="1" step="0.01" /></div>
        </div>
      {:else if epiSub === "ssPrev"}
        <div class="epi-grid">
          <div><label>Expected Prevalence</label><input type="number" bind:value={sspPrev} min="0" max="1" step="0.01" /></div>
          <div><label>Margin (±)</label><input type="number" bind:value={sspMargin} min="0.001" max="0.5" step="0.01" /></div>
          <div><label>α</label><input type="number" bind:value={ssAlpha} min="0.001" max="0.5" step="0.01" /></div>
          <div><label>Design Effect</label><input type="number" bind:value={sspDeff} min="1" step="0.1" /></div>
        </div>
      {:else if epiSub === "cumInc"}
        <div class="epi-grid">
          <div><label>New Cases</label><input type="number" bind:value={ciCases} min="0" /></div>
          <div><label>Population at Risk</label><input type="number" bind:value={ciPop} min="1" /></div>
          <div><label>Follow-up Time (optional)</label><input type="number" bind:value={ciFU} min="0" step="0.1" /></div>
          <div><label>α</label><input type="number" bind:value={epiAlpha} min="0.001" max="0.5" step="0.01" /></div>
        </div>
      {:else if epiSub === "incRate"}
        <div class="epi-grid">
          <div><label>Events</label><input type="number" bind:value={irCases} min="0" /></div>
          <div><label>Person-Time</label><input type="number" bind:value={irPT} min="0.01" step="10" /></div>
          <div><label>Multiplier (1000, 100000)</label><input type="number" bind:value={irMult} min="1" step="1000" /></div>
          <div><label>α</label><input type="number" bind:value={epiAlpha} min="0.001" max="0.5" step="0.01" /></div>
        </div>
      {:else if epiSub === "nnh"}
        <div class="epi-grid">
          <div><label>Risk (exposed)</label><input type="number" bind:value={nnhRE} min="0" max="1" step="0.01" /></div>
          <div><label>Risk (unexposed)</label><input type="number" bind:value={nnhRU} min="0" max="1" step="0.01" /></div>
        </div>
      {:else if epiSub === "smr"}
        <div class="epi-grid">
          <div><label>Observed Events</label><input type="number" bind:value={smrObs} min="0" /></div>
          <div><label>Expected Events</label><input type="number" bind:value={smrExp} min="0.01" step="0.1" /></div>
          <div><label>α</label><input type="number" bind:value={epiAlpha} min="0.001" max="0.5" step="0.01" /></div>
        </div>
      {:else if epiSub === "dsr"}
        <div class="epi-grid">
          <div><label>Observed cases per stratum (comma-sep)</label><input type="text" bind:value={dsrObs} /></div>
          <div><label>Study population per stratum (people or person-years)</label><input type="text" bind:value={dsrStudyPop} /></div>
          <div><label>Standard population per stratum</label><input type="text" bind:value={dsrPop} /></div>
        </div>
      {:else if epiSub === "isr"}
        <div class="epi-grid">
          <div><label>Observed Counts (comma-sep)</label><input type="text" bind:value={isrObs} /></div>
          <div><label>Reference Rates (comma-sep)</label><input type="text" bind:value={isrRef} /></div>
          <div><label>Study Pop (comma-sep)</label><input type="text" bind:value={isrStudyPop} /></div>
        </div>
      {:else if epiSub === "rateRatio"}
        <div class="epi-grid">
          <div><label>Events (exposed)</label><input type="number" bind:value={rrCaseE} min="0" /></div>
          <div><label>Person-Time (exposed)</label><input type="number" bind:value={rrPTE} min="0.01" /></div>
          <div><label>Events (unexposed)</label><input type="number" bind:value={rrCaseU} min="0" /></div>
          <div><label>Person-Time (unexposed)</label><input type="number" bind:value={rrPTU} min="0.01" /></div>
          <div><label>α</label><input type="number" bind:value={epiAlpha} min="0.001" max="0.5" step="0.01" /></div>
        </div>
      {:else if epiSub === "rateDiff"}
        <div class="epi-grid">
          <div><label>Events (exposed)</label><input type="number" bind:value={rdCaseE} min="0" /></div>
          <div><label>Person-Time (exposed)</label><input type="number" bind:value={rdPTE} min="0.01" /></div>
          <div><label>Events (unexposed)</label><input type="number" bind:value={rdCaseU} min="0" /></div>
          <div><label>Person-Time (unexposed)</label><input type="number" bind:value={rdPTU} min="0.01" /></div>
          <div><label>Multiplier</label><input type="number" bind:value={rdMult} min="1" step="1000" /></div>
          <div><label>α</label><input type="number" bind:value={epiAlpha} min="0.001" max="0.5" step="0.01" /></div>
        </div>
      {:else if epiSub === "prev"}
        <div class="epi-grid">
          <div><label>Cases</label><input type="number" bind:value={prevCases} min="0" /></div>
          <div><label>Population</label><input type="number" bind:value={prevPop} min="1" /></div>
          <div><label>α</label><input type="number" bind:value={epiAlpha} min="0.001" max="0.5" step="0.01" /></div>
        </div>
      {:else if epiSub === "por"}
        <div class="epi-grid">
          <div><label>Cases (exposed)</label><input type="number" bind:value={porCasesE} min="0" /></div>
          <div><label>Non-cases (exposed)</label><input type="number" bind:value={porNonE} min="0" /></div>
          <div><label>Cases (unexposed)</label><input type="number" bind:value={porCasesU} min="0" /></div>
          <div><label>Non-cases (unexposed)</label><input type="number" bind:value={porNonU} min="0" /></div>
          <div><label>α</label><input type="number" bind:value={epiAlpha} min="0.001" max="0.5" step="0.01" /></div>
        </div>
      {:else if epiSub === "prevRatio"}
        <div class="epi-grid">
          <div><label>Cases (exposed)</label><input type="number" bind:value={prCasesE} min="0" /></div>
          <div><label>N (exposed)</label><input type="number" bind:value={prNE} min="1" /></div>
          <div><label>Cases (unexposed)</label><input type="number" bind:value={prCasesU} min="0" /></div>
          <div><label>N (unexposed)</label><input type="number" bind:value={prNU} min="1" /></div>
          <div><label>α</label><input type="number" bind:value={epiAlpha} min="0.001" max="0.5" step="0.01" /></div>
        </div>
      {:else if epiSub === "af"}
        <div class="epi-grid">
          <div><label>a (exposed+, outcome+)</label><input type="number" bind:value={afA} min="0" /></div>
          <div><label>b (exposed+, outcome−)</label><input type="number" bind:value={afB} min="0" /></div>
          <div><label>c (exposed−, outcome+)</label><input type="number" bind:value={afC} min="0" /></div>
          <div><label>d (exposed−, outcome−)</label><input type="number" bind:value={afD} min="0" /></div>
        </div>
      {:else if epiSub === "impact"}
        <div class="epi-grid">
          <div><label>Total Cases</label><input type="number" bind:value={ifCases} min="0" /></div>
          <div><label>Risk (exposed)</label><input type="number" bind:value={ifRE} min="0" max="1" step="0.01" /></div>
          <div><label>Risk (unexposed)</label><input type="number" bind:value={ifRU} min="0" max="1" step="0.01" /></div>
          <div><label>Prevalence of Exposure</label><input type="number" bind:value={ifPE} min="0" max="1" step="0.01" /></div>
        </div>
      {:else if epiSub === "poisson"}
        <div class="epi-grid">
          <div><label>Events (comma-sep)</label><input type="text" bind:value={poisEvents} /></div>
          <div><label>Person-Time (comma-sep)</label><input type="text" bind:value={poisPT} /></div>
          <div><label>Covariate x (comma-sep)</label><input type="text" bind:value={poisCov} /></div>
          <div><label>α</label><input type="number" bind:value={epiAlpha} min="0.001" max="0.5" step="0.01" /></div>
        </div>
      {/if}

          <button class="epi-compute-btn" onclick={epiCompute} disabled={epiBusy}>
            {epiBusy ? "Computing…" : "Compute"}
          </button>
        </section>

      {#if epiResult}
        {#each epiResult.blocks ?? [] as block}
          {#if block.type === "text"}
            <div class="sec"><RichText text={block.content} /></div>
          {:else if block.type === "info"}
            <div class="sec sec-blue"><RichText text={block.content} /></div>
          {:else if block.type === "success"}
            <div class="sec sec-teal"><RichText text={block.content} /></div>
          {:else if block.type === "warning"}
            <div class="sec sec-amber"><RichText text={block.content} /></div>
          {:else if block.type === "error"}
            <div class="sec sec-error"><RichText text={block.content} /></div>
          {:else if block.type === "table"}
            <h4>{block.title}</h4>
            <table class="block-table">
              <thead>
                <tr>
                  {#each block.columns as col}
                    <th>{col.name}</th>
                  {/each}
                </tr>
              </thead>
              <tbody>
                {#each block.data as row}
                  <tr>
                    {#each row as cell}
                      <td>{cell}</td>
                    {/each}
                  </tr>
                {/each}
              </tbody>
            </table>
          {:else if block.type === "figure"}
            <FigureBlock block={block} cacheKey="epi-{epiSub}" />
          {/if}
        {/each}
        {#if epiResult.steps?.length}
          <StepByStepPanel steps={epiResult.steps} />
        {/if}
      {/if}
        </div>
      </div>
    {:else if section === "detail" && selectedDesign}
      <!-- ── DESIGN DETAIL ───────────────────────────────────────── -->
      {@const where = familyOf(families, selectedDesign.id)}
      <nav class="crumbs" aria-label="Breadcrumb">
        <button class="link-btn" onclick={openFamilies}>All design families</button>
        {#if where}
          <span aria-hidden="true">&rsaquo;</span>
          <button class="link-btn" onclick={() => openFamily(where.family.key)}
            >{where.family.name}</button
          >
          <span aria-hidden="true">&rsaquo;</span>
          <span>{where.group}</span>
        {/if}
      </nav>

      {@const s = selectedDesign.sections || {}}
      {@const om = selectedDesign.outcome_measures}

      <div class="detail-header">
        <span class="detail-icon">{selectedDesign.icon}</span>
        <span class="detail-name">{selectedDesign.name}</span>
        <AddToReportButton build={() => designBlocks(selectedDesign)} />
      </div>
      {#if selectedDesign.aliases?.length}
        <div class="detail-aliases">
          Also known as: {selectedDesign.aliases.join(", ")}
        </div>
      {/if}
      <div
        class="ev-badge"
        style="background:{meta.ev_colors[selectedDesign.evidence_pyramid] ||
          'gray'};"
      >
        Evidence Level {selectedDesign.evidence_pyramid}
      </div>

      <div class="detail-grid">
        <!-- LEFT COLUMN -->
        <div class="detail-col">
          <div class="sec sec-blue">
            <h4 class="sec-title">What Is This Design?</h4>
            <RichText text={s.definition || ""} />
          </div>

          <div class="sec sec-indigo">
            <h4 class="sec-title">When to Use</h4>
            <RichText text={s.when_to_use || ""} />
          </div>

          <div class="sec sec-violet">
            <h4 class="sec-title">Causal Inference & Evidence Strength</h4>
            <RichText text={s.causal_inference || ""} />
          </div>

          <div class="sec sec-amber">
            <h4 class="sec-title">Assumptions & Prerequisites</h4>
            {#if s.assumptions?.length}
              <ol class="assumption-list">
                {#each s.assumptions as assumption, i}
                  <li><RichText text={assumption} /></li>
                {/each}
              </ol>
            {/if}
          </div>

          {#if om}
            <div class="sec sec-teal">
              <h4 class="sec-title">Outcome Measures</h4>
              <div class="om-header">
                <strong><InlineText text={om.title} /></strong>
              </div>
              {#if om.formulas.length}
                <div class="om-formulas">
                  {#each om.formulas as f}
                    <RichText text="$${f}$$" />
                  {/each}
                </div>
              {/if}
              <p class="om-desc"><RichText text={om.description} /></p>
              {#if om.params}
                <div class="om-params">
                  <div class="om-params-label">Where the symbols represent:</div>
                  <RichText text={om.params} />
                </div>
              {/if}

              {#if om.widget !== "descriptive_only"}
                <div class="om-controls">
                  {#each om.param_specs as spec}
                    <div class="om-slider-row">
                      <label for="om-{selectedDesign.name}-{spec.key}"
                        >{spec.key.replace(/_/g, " ")}: {outcomeParams[spec.key] ??
                          spec.default}</label
                      >
                      <input
                        id="om-{selectedDesign.name}-{spec.key}"
                        type="range"
                        min={spec.min}
                        max={spec.max}
                        step={spec.step}
                        value={outcomeParams[spec.key] ?? spec.default}
                        oninput={(e) => {
                          outcomeParams = {
                            ...outcomeParams,
                            [spec.key]: parseFloat(
                              (e.target as HTMLInputElement).value,
                            ),
                          };
                        }}
                      />
                    </div>
                  {/each}
                  <button onclick={computeOutcome} disabled={computing}>
                    {computing ? "Computing..." : "Compute"}
                  </button>
                </div>

                {#if outcomeResult && !outcomeResult.error}
                  {#if outcomeResult.result?.heatmap}
                    <div
                      class="om-heatmap"
                      id="om-heatmap-{selectedDesign.name}"
                    ></div>
                    <script>
                      {
                        /* Render heatmap for outcome widget */
                      }
                    </script>
                  {/if}
                  {#if outcomeResult.result?.measures?.length}
                    <table class="block-table om-table">
                      <thead>
                        <tr>
                          <th>Measure</th>
                          <th>Value</th>
                        </tr>
                      </thead>
                      <tbody>
                        {#each outcomeResult.result.measures as m}
                          <tr>
                            <td>{m.label}</td>
                            <td>{formatValue(m.value)}</td>
                          </tr>
                        {/each}
                      </tbody>
                    </table>
                  {/if}
                {:else if outcomeResult?.error}
                  <div class="sec sec-error">{outcomeResult.error}</div>
                {/if}
              {:else}
                <div class="sec sec-slate">
                  No interactive calculator for this design type.
                </div>
              {/if}
            </div>
          {/if}

          <div class="sec sec-slate">
            <h4 class="sec-title">Statistical Considerations</h4>
            <RichText text={s.statistical_considerations || ""} />
          </div>

          {#if s.app_links?.length}
            <div class="sec sec-slate">
              <h4 class="sec-title">Analyses in This App</h4>
              <div class="app-links">
                {#each s.app_links as link}
                  <button
                    class="app-link"
                    title={link.note || ""}
                    onclick={() => openAppLink(link)}>{link.label}</button
                  >
                {/each}
              </div>
            </div>
          {/if}

          <details class="card">
            <summary>Software Notes & Data Structure</summary>
            <div style="padding:10px 0;">
              {#if typeof s.software_notes === "string"}
                <RichText text={s.software_notes} />
              {:else}
                {@const sn = s.software_notes ?? {}}
                {#if sn.overview}
                  <RichText text={sn.overview} />
                {/if}

                {#if sn.data_structure?.variables?.length}
                  <div class="sn-block">
                    <h4 class="sec-title">Data Structure</h4>
                    <p class="hint">
                      Unit of analysis: <strong>{sn.data_structure.unit}</strong>
                      {sn.data_structure.long_format
                        ? " (long format — one row per period)"
                        : " (one row per subject)"}
                    </p>
                    {#if sn.data_structure.long_format_note}
                      <p class="hint">{sn.data_structure.long_format_note}</p>
                    {/if}
                    <table class="block-table">
                      <thead>
                        <tr>
                          <th>Variable</th>
                          <th>Type</th>
                          <th>Role</th>
                          <th>Description</th>
                        </tr>
                      </thead>
                      <tbody>
                        {#each sn.data_structure.variables as v}
                          <tr>
                            <td><code>{v.name}</code></td>
                            <td>{v.type}</td>
                            <td>{v.role}</td>
                            <td><RichText text={v.description} /></td>
                          </tr>
                        {/each}
                      </tbody>
                    </table>
                  </div>
                {/if}

                {#if sn.tools?.length}
                  <div class="sn-block">
                    <h4 class="sec-title">Software</h4>
                    {#each sn.tools as t}
                      <div class="sn-tool">
                        <strong>{t.platform}</strong>
                        {#if t.packages?.length}: {t.packages.join(", ")}{/if}
                        {#if t.note}<span class="hint"> (<RichText text={t.note} />)</span>{/if}
                      </div>
                    {/each}
                  </div>
                {/if}

                {#if sn.code_examples?.length}
                  <div class="sn-block">
                    <h4 class="sec-title">Code Examples</h4>
                    {#each sn.code_examples as ex}
                      {#if ex.caption}
                        <div class="sn-caption"><strong>{ex.caption}</strong></div>
                      {/if}
                      <pre><code
                          class={ex.language ? `language-${ex.language}` : ""}
                        >{ex.code}</code
                        ></pre>
                    {/each}
                  </div>
                {/if}

                {#if sn.caveats?.length}
                  <div class="sn-block">
                    <h4 class="sec-title">Implementation Caveats</h4>
                    <ul>
                      {#each sn.caveats as caveat}
                        <li><RichText text={caveat} /></li>
                      {/each}
                    </ul>
                  </div>
                {/if}
              {/if}
            </div>
          </details>
        </div>

        <!-- RIGHT COLUMN -->
        <div class="detail-col">
          <details class="card" open>
            <summary>Worked Example</summary>
            <div style="padding:10px 0;">
              <RichText text={s.worked_example || ""} />
            </div>
          </details>

          <div class="sec sec-pink">
            <h4 class="sec-title">Reporting Guideline</h4>
            {#if s.reporting_guideline}
              {@const rg = s.reporting_guideline}
              <strong>{rg.name || ""}</strong>
              {#if rg.url}
                <a href={rg.url} target="_blank" rel="noopener">{rg.url}</a>
              {/if}
              {#if rg.key_items?.length}
                <p><strong>Key reporting items:</strong></p>
                <ul>
                  {#each rg.key_items as item}
                    <li><RichText text={item} /></li>
                  {/each}
                </ul>
              {/if}
            {/if}
          </div>

          <div class="sec sec-error">
            <h4 class="sec-title">Common Pitfalls</h4>
            {#if s.pitfalls?.length}
              {#each s.pitfalls as pitfall}
                <div class="pitfall-item">
                  <RichText text={"⚠ " + pitfall} />
                </div>
              {/each}
            {/if}
          </div>

          <div class="sec sec-cyan">
            <h4 class="sec-title">Further Reading</h4>
            {#if s.further_reading?.length}
              <ul>
                {#each s.further_reading as ref}
                  <li><RichText text={ref} /></li>
                {/each}
              </ul>
            {/if}
          </div>
        </div>
      </div>

      <!-- BOTTOM: Bias Profile -->
      <hr class="section-divider" />
      <h3>Bias Profile</h3>
      {#if s.bias_profile}
        <table class="block-table">
          <thead>
            <tr>
              <th>Bias</th>
              <th>Risk</th>
              <th>Detail</th>
            </tr>
          </thead>
          <tbody>
            {#each Object.entries(meta.bias_labels) as [bk, label]}
              {@const entry = s.bias_profile[bk] || { risk: "N/A", detail: "" }}
              <tr>
                <td>{label}</td>
                <td>
                  <span
                    class="risk-badge"
                    style="background:{meta.risk_colors[entry.risk] || 'gray'};"
                  >
                    {entry.risk}
                  </span>
                </td>
                <td>{entry.detail || ""}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      {/if}

      <hr class="section-divider" />
      <button onclick={() => setSection("wizard")} style="width:100%;">
        Back to Design Wizard
      </button>
    {/if}
  </div>
</div>

<style>
  /* ── Page layout ──────────────────────────────────────────────── */
  .sd-page {
    display: grid;
    grid-template-columns: 260px 1fr;
    gap: 20px;
    min-height: 100%;
  }

  .sd-sidebar {
    position: sticky;
    top: 0;
    max-height: 100vh;
    overflow-y: auto;
    padding: 16px 12px;
  }

  .sd-sidebar h3 {
    margin: 0 0 12px;
    font-size: 1.1rem;
  }

  .sd-sidebar h4 {
    margin: 12px 0 6px;
    font-size: 0.85rem;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: 0.05em;
  }

  .sidebar-tools {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .sidebar-tools button {
    text-align: left;
    font-size: 14px;
    padding: 6px 12px;
  }

  .sidebar-divider {
    border: none;
    border-top: 1px solid var(--border-soft);
    margin: 14px 0;
  }

  .family-link {
    display: flex;
    justify-content: space-between;
    gap: 8px;
    width: 100%;
    text-align: left;
    font-size: 14px;
    font-weight: 500;
    padding: 5px 10px;
    margin-bottom: 3px;
  }

  .family-link .count {
    color: var(--muted);
    font-size: 13px;
  }

  .family-link:not(.secondary) .count {
    color: #dbe9ff;
  }

  .side-back {
    font-size: 13px;
    padding: 4px 10px;
    margin-bottom: 4px;
  }

  .side-group {
    display: block;
    font-size: 12px;
    color: var(--muted);
    margin: 10px 0 4px 2px;
  }

  .design-btn {
    display: block;
    width: 100%;
    text-align: left;
    font-size: 13px;
    padding: 5px 10px;
    margin-bottom: 3px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .sd-main {
    container: sdmain / inline-size;
    min-width: 0;
    padding: 0 8px 40px;
  }

  /* ── Wizard ───────────────────────────────────────────────────── */
  .wizard-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 14px;
    margin: 14px 0;
  }

  .wizard-results {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
    gap: 14px;
    margin-top: 14px;
  }

  .rec-card {
    background: rgba(38, 39, 48, 0.35);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: calc(var(--radius) + 3px);
    padding: 16px;
    display: flex;
    gap: 12px;
    align-items: flex-start;
  }

  .rec-icon {
    font-size: 2rem;
    flex-shrink: 0;
  }

  .rec-body strong {
    font-size: 15px;
  }

  .rec-meta {
    font-size: 13px;
    color: var(--muted);
    margin-top: 4px;
  }

  .rec-match {
    font-size: 13px;
    color: var(--green);
    font-weight: 600;
    margin-top: 2px;
  }

  .rec-aliases {
    font-size: 12px;
    color: var(--muted);
    font-style: italic;
    margin-top: 4px;
  }

  .view-btn {
    margin-top: 8px;
    font-size: 13px;
    padding: 4px 14px;
  }

  /* ── Matrix ───────────────────────────────────────────────────── */
  .legend-row {
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
    margin: 8px 0;
  }

  .legend-chip {
    padding: 6px 14px;
    border-radius: 6px;
    font-weight: 600;
    color: white;
    font-size: 14px;
    text-align: center;
  }

  .details-toggle {
    cursor: pointer;
    font-weight: 600;
    font-size: 15px;
    color: var(--text);
    padding: 8px 0;
  }

  .definitions-box {
    padding: 12px 0;
  }

  .def-row {
    margin-bottom: 10px;
    font-size: 14px;
    line-height: 1.5;
  }

  .def-label {
    color: var(--amber);
    font-weight: 600;
    margin-right: 6px;
  }

  /* ── Checklist ────────────────────────────────────────────────── */
  .checklist-items {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin-top: 12px;
  }

  .checklist-item {
    padding: 10px 14px;
    background: rgba(38, 39, 48, 0.3);
    border-radius: var(--radius);
    border: 1px solid var(--border-soft);
  }

  .checklist-item-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
  }

  .checklist-detail {
    display: block;
    font-size: 12px;
    color: var(--muted);
    margin-top: 2px;
  }

  .risk-badge {
    padding: 2px 10px;
    border-radius: 4px;
    color: white;
    font-weight: 600;
    font-size: 12px;
    white-space: nowrap;
  }

  .checklist-item select {
    margin-top: 8px;
    width: 100%;
  }

  .metrics-row {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 14px;
    margin: 14px 0;
  }

  .metric-card {
    text-align: center;
    padding: 16px;
    background: rgba(38, 39, 48, 0.35);
    border-radius: var(--radius);
    border: 1px solid var(--border-soft);
  }

  .metric-value {
    font-size: 2rem;
    font-weight: 700;
    color: var(--text);
  }

  .metric-label {
    font-size: 13px;
    color: var(--muted);
    margin-top: 4px;
  }

  .suggestions-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin-top: 10px;
  }

  .suggestion-item {
    font-size: 14px;
    line-height: 1.5;
  }

  /* ── Detail ───────────────────────────────────────────────────── */
  .crumbs {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 6px;
    font-size: 13px;
    color: var(--muted);
    margin-bottom: 10px;
  }

  .link-btn,
  .link-btn:hover {
    background: none;
    border: none;
    box-shadow: none;
    filter: none;
    padding: 0;
    font: inherit;
    color: var(--accent);
  }

  .link-btn:hover {
    text-decoration: underline;
  }

  /* ── Reference portal ─────────────────────────────────────────── */
  .portal-sub {
    color: var(--muted);
    margin: 0 0 16px;
    max-width: 70ch;
  }

  .portal-search {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    margin-bottom: 22px;
  }

  .portal-search input {
    flex: 1 1 340px;
  }

  .portal-tier {
    font-size: 14px;
    color: var(--muted);
    font-weight: 600;
    margin: 6px 0 10px;
  }

  .portal-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
    gap: 14px;
    margin-bottom: 24px;
  }

  .portal-card,
  .design-card {
    display: grid;
    gap: 6px;
    align-content: start;
    text-align: left;
    font-weight: 400;
    color: var(--text);
    background: var(--panel);
    border: 1px solid var(--border-soft);
    box-shadow: none;
  }

  .portal-card {
    padding: 16px 18px 16px 20px;
    border-radius: 10px;
    border-left: 4px solid var(--fam);
    background: linear-gradient(
      135deg,
      color-mix(in srgb, var(--fam) 14%, var(--panel)) 0%,
      var(--panel) 65%
    );
  }

  .portal-card .portal-name {
    color: color-mix(in srgb, var(--fam) 70%, #ffffff);
  }

  .portal-card .chip {
    border-color: color-mix(in srgb, var(--fam) 35%, transparent);
    color: color-mix(in srgb, var(--fam) 45%, var(--muted));
  }

  .portal-card:hover {
    background: linear-gradient(
      135deg,
      color-mix(in srgb, var(--fam) 22%, var(--panel)) 0%,
      var(--panel) 70%
    );
    border-color: var(--fam);
    filter: none;
  }

  .fam-dot-name {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .fam-dot {
    flex: none;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--fam);
  }

  .side-family {
    color: var(--fam) !important;
  }

  .family-title {
    color: color-mix(in srgb, var(--fam) 70%, #ffffff);
  }

  .design-card {
    padding: 12px 14px;
    border-radius: var(--radius);
  }

  .design-card:hover {
    background: var(--panel);
    border-color: var(--accent);
    filter: none;
  }

  .card-head {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 10px;
  }

  .portal-name {
    font-size: 18px;
    font-weight: 600;
  }

  .portal-count {
    color: var(--muted);
    font-size: 13px;
    white-space: nowrap;
  }

  .portal-lead,
  .portal-eg,
  .card-blurb {
    color: var(--muted);
  }

  .portal-eg {
    font-size: 13px;
  }

  .portal-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .chip {
    font-size: 12px;
    color: var(--muted);
    border: 1px solid var(--border-soft);
    border-radius: 999px;
    padding: 1px 9px;
  }

  .group-title {
    font-size: 16px;
    margin: 22px 0 10px;
  }

  .design-cards {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
    gap: 10px;
  }

  .card-name {
    font-weight: 600;
  }

  .card-blurb {
    font-size: 13.5px;
    line-height: 1.45;
  }

  .card-family {
    font-size: 12px;
    color: var(--accent);
  }

  .level-badge {
    font-size: 12px;
    white-space: nowrap;
    border-radius: 4px;
    padding: 0 6px;
    border: 1px solid var(--border);
    color: var(--muted);
  }

  .level-badge[data-l="1"] {
    color: var(--green);
    border-color: #1f5b33;
  }

  .level-badge[data-l="2"] {
    color: #7fd6a0;
    border-color: #2c5a3d;
  }

  .level-badge[data-l="3"] {
    color: var(--amber);
    border-color: #6a4a18;
  }

  .level-badge[data-l="4"],
  .level-badge[data-l="5"] {
    color: #d6a3a3;
    border-color: #5a3434;
  }

  .wizard-wide {
    grid-column: 1 / -1;
  }

  .wizard-more {
    margin-top: 14px;
  }

  .detail-header {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-bottom: 4px;
  }

  .detail-icon {
    font-size: 2.5rem;
  }

  .detail-name {
    font-size: 1.8rem;
    font-weight: 700;
  }

  .detail-aliases {
    font-size: 13px;
    color: var(--muted);
    margin-bottom: 6px;
  }

  .ev-badge {
    display: inline-block;
    padding: 6px 14px;
    border-radius: 6px;
    font-weight: 600;
    font-size: 14px;
    color: white;
    margin-bottom: 16px;
  }

  .detail-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 20px;
  }

  .detail-col {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .assumption-list {
    margin: 6px 0;
    padding-left: 20px;
  }

  .assumption-list li {
    margin-bottom: 6px;
    font-size: 14px;
    line-height: 1.5;
  }

  /* ── Outcome measures ─────────────────────────────────────────── */
  .om-header {
    margin-bottom: 6px;
  }

  .om-formulas {
    margin: 6px 0;
  }

  .om-desc {
    font-size: 13px;
    color: var(--muted);
    margin-bottom: 12px;
    line-height: 1.5;
  }

  .om-params {
    margin: 6px 0 12px;
    padding: 10px 12px;
    border-left: 3px solid var(--blue);
    background: rgba(77, 163, 255, 0.08);
    border-radius: 0 6px 6px 0;
    font-size: 13px;
    line-height: 1.55;
  }

  .om-params-label {
    font-weight: 600;
    color: var(--blue);
    margin-bottom: 4px;
  }

  .om-controls {
    display: flex;
    flex-direction: column;
    gap: 10px;
    margin-top: 10px;
  }

  .om-slider-row {
    display: flex;
    flex-direction: column;
    gap: 3px;
  }

  .om-slider-row label {
    font-size: 13px;
    color: var(--text);
    margin: 0;
    text-transform: none;
    letter-spacing: 0;
  }

  .om-slider-row input[type="range"] {
    width: 100%;
    accent-color: var(--accent);
  }

  .om-table {
    margin-top: 12px;
  }

  .sn-block {
    margin-top: 14px;
  }

  .sn-block .sec-title {
    margin: 0 0 6px;
  }

  .sn-tool {
    margin: 3px 0;
  }

  .sn-caption {
    margin: 8px 0 2px;
  }

  .om-heatmap {
    width: 100%;
    height: 300px;
    margin: 10px 0;
    border-radius: var(--radius);
    overflow: hidden;
  }

  /* ── Shared ───────────────────────────────────────────────────── */
  .section-divider {
    border: none;
    border-top: 1px solid var(--border-soft);
    margin: 20px 0;
  }

  .app-links {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .app-link {
    font: inherit;
    font-size: 0.85rem;
    padding: 4px 10px;
    border: 1px solid var(--border);
    border-radius: 6px;
    background: transparent;
    color: var(--accent);
    cursor: pointer;
  }
  .app-link:hover {
    border-color: var(--accent);
  }
  .hint {
    color: var(--muted);
    font-size: 14px;
    margin-top: 4px;
  }

  .pitfall-item {
    padding: 4px 0;
    font-size: 14px;
    line-height: 1.5;
  }

  details {
    cursor: pointer;
  }

  details summary {
    font-weight: 600;
  }

  /* ── Epi Calculator ──────────────────────────────────────────── */
  .epi-layout {
    display: grid;
    grid-template-columns: 220px minmax(0, 1fr);
    gap: 18px;
    align-items: start;
    margin: 6px 0 20px;
  }

  .epi-main {
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .epi-menu {
    display: grid;
    align-content: start;
    gap: 14px;
    padding: 12px;
    background: rgba(38, 39, 48, 0.35);
    border: 1px solid var(--border-soft);
    border-radius: 10px;
  }

  .epi-menu-group {
    display: grid;
    gap: 2px;
    align-content: start;
  }

  .epi-menu-title {
    display: flex;
    align-items: center;
    gap: 7px;
    font-size: 12px;
    font-weight: 600;
    color: var(--muted);
    margin: 0 0 4px 2px;
  }

  .epi-menu-title::before {
    content: "";
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--grp);
  }

  .epi-menu-item,
  .epi-menu-item:hover {
    text-align: left;
    font-size: 13.5px;
    font-weight: 500;
    padding: 5px 10px;
    border-radius: 6px;
    border: 1px solid transparent;
    border-left: 3px solid transparent;
    background: transparent;
    color: var(--text);
    box-shadow: none;
    filter: none;
  }

  .epi-menu-item:hover {
    background: rgba(255, 255, 255, 0.05);
  }

  .epi-menu-item.active {
    background: color-mix(in srgb, var(--grp) 16%, transparent);
    border-left-color: var(--grp);
    color: #fff;
  }

  .epi-panel {
    min-width: 0;
    padding: 18px 20px 6px;
    background: var(--panel);
    border: 1px solid var(--border-soft);
    border-top: 3px solid var(--grp);
    border-radius: 10px;
  }

  .epi-panel-head h3 {
    margin: 0 0 4px;
    font-size: 18px;
    color: color-mix(in srgb, var(--grp) 65%, #ffffff);
  }

  .epi-panel-head p {
    margin: 0 0 10px;
    color: var(--muted);
    font-size: 14px;
    max-width: 70ch;
  }

  .epi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(190px, 1fr));
    gap: 12px 16px;
    margin: 14px 0;
  }

  .epi-grid label {
    display: block;
    font-size: 13px;
    color: var(--muted);
    margin-bottom: 4px;
  }

  .epi-grid input,
  .epi-grid select {
    width: 100%;
    padding: 8px 10px;
    border-radius: var(--radius);
    border: 1px solid var(--border-soft);
    background: rgba(17, 17, 17, 0.55);
    color: var(--text);
    font-size: 14px;
  }

  .epi-compute-btn {
    margin: 6px 0 16px;
    padding: 8px 26px;
    font-weight: 600;
  }

  .epi-ct {
    border-collapse: separate;
    border-spacing: 6px;
    margin: 8px -6px 0;
    font-size: 14px;
  }

  .epi-ct th {
    font-weight: 600;
    color: var(--muted);
    font-size: 13px;
    text-align: center;
    padding: 0 4px;
  }

  .epi-ct th[scope="row"] {
    text-align: left;
    color: var(--text);
    padding-right: 10px;
  }

  .epi-ct td {
    width: 112px;
    text-align: center;
    font-variant-numeric: tabular-nums;
  }

  .epi-ct input {
    width: 100%;
    padding: 9px 10px;
    border-radius: var(--radius);
    border: 1px solid var(--border-soft);
    background: rgba(17, 17, 17, 0.55);
    color: var(--text);
    font-size: 15px;
    text-align: center;
  }

  .epi-ct td.tot,
  .epi-ct tr.tot td {
    color: var(--muted);
  }

  .epi-ct tr.tot th,
  .epi-ct th.tot {
    color: var(--muted);
    font-weight: 500;
  }

  /* Narrow page: the menu sits above the calculator, each group a row of
     wrapping chips. */
  @container sdmain (max-width: 640px) {
    .epi-layout {
      grid-template-columns: minmax(0, 1fr);
    }
    .epi-menu {
      gap: 10px;
    }
    .epi-menu-group {
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
    }
    .epi-menu-title {
      flex-basis: 100%;
    }
    .epi-menu-item,
    .epi-menu-item:hover {
      font-size: 13px;
      padding: 3px 10px;
      border: 1px solid var(--border-soft);
      border-radius: 999px;
    }
    .epi-menu-item.active {
      border-color: var(--grp);
    }
  }

  .block-table {
    width: 100%;
    border-collapse: collapse;
    margin: 10px 0;
    font-size: 14px;
  }

  .block-table th,
  .block-table td {
    padding: 8px 12px;
    border: 1px solid var(--border-soft);
    text-align: left;
  }

  .block-table th {
    background: rgba(38, 39, 48, 0.4);
    font-weight: 600;
    color: var(--muted);
    font-size: 13px;
  }

  .block-table tr:nth-child(even) {
    background: rgba(38, 39, 48, 0.15);
  }
</style>
