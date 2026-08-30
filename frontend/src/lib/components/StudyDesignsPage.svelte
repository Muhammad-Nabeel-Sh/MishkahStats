<script lang="ts">
  import { onMount } from "svelte";
  import RichText from "./RichText.svelte";

  // ── Constants ──────────────────────────────────────────────────────
  const BIAS_LABELS: Record<string, string> = {
    selection_bias: "Selection Bias",
    information_bias: "Information Bias",
    confounding: "Confounding",
    performance_bias: "Performance Bias",
    detection_bias: "Detection Bias",
    attrition_bias: "Attrition Bias",
    reporting_bias: "Reporting Bias",
    lead_time_bias: "Lead-Time Bias",
    length_time_bias: "Length-Time Bias",
  };

  const BIAS_DESCRIPTIONS: Record<string, string> = {
    selection_bias:
      "Systematic differences between comparison groups in who is selected or who participates",
    information_bias:
      "Systematic differences in how exposure or outcome information is collected",
    confounding:
      "A third variable associated with both exposure and outcome that distorts the true relationship",
    performance_bias:
      "Systematic differences in care, procedures, or co-interventions between groups",
    detection_bias:
      "Systematic differences in how outcomes are assessed between groups",
    attrition_bias:
      "Systematic differences in who drops out or is lost to follow-up between groups",
    reporting_bias:
      "Selective reporting of outcomes, analyses, or subgroups based on results",
    lead_time_bias:
      "Earlier detection creates artificial improvements in survival or outcomes",
    length_time_bias:
      "Overrepresentation of less aggressive, slower-progressing disease in screening-detected cases",
  };

  const RISK_COLORS: Record<string, string> = {
    "Very High": "rgba(228,87,86,0.85)",
    High: "rgba(228,87,86,0.55)",
    Moderate: "rgba(241,197,55,0.65)",
    Low: "rgba(76,120,168,0.55)",
    "N/A": "rgba(128,128,128,0.25)",
  };

  const RISK_ORDER = ["Very High", "High", "Moderate", "Low", "N/A"];

  const BIAS_SUGGESTIONS: Record<string, string> = {
    "Selection Bias":
      "Use random or consecutive sampling; clearly define eligibility criteria; compare participants vs non-participants.",
    "Information Bias":
      "Use validated measurement instruments; blind assessors; standardize data collection protocols.",
    Confounding:
      "Identify confounders via DAGs; use multivariable regression, propensity scores, or instrumental variables; consider matching.",
    "Performance Bias":
      "Standardize protocols across groups; blind participants and providers when possible; monitor co-interventions.",
    "Detection Bias":
      "Blind outcome assessors; use objective outcomes when possible; pre-specify outcome definitions.",
    "Attrition Bias":
      "Minimize loss to follow-up; track reasons for dropout; use multiple imputation or inverse probability weighting.",
    "Reporting Bias":
      "Pre-register your study; publish a protocol; report all pre-specified outcomes regardless of significance.",
    "Lead-Time Bias":
      "Use date of outcome (not date of diagnosis) as the endpoint; consider randomized designs for screening evaluation.",
    "Length-Time Bias":
      "Use incident (not prevalent) cases; avoid comparing screening-detected vs clinically detected cases without adjustment.",
  };

  const LEVEL_LABELS: Record<number, string> = {
    1: "I — RCT / Experimental",
    2: "II — Quasi-Experimental",
    3: "III — Observational (Analytic)",
    4: "IV — Observational (Descriptive)",
    5: "V — Case Reports / Expert Opinion",
  };

  const EV_COLORS: Record<number, string> = {
    1: "rgba(76,120,168,0.8)",
    2: "rgba(76,120,168,0.6)",
    3: "rgba(241,197,55,0.7)",
    4: "rgba(228,87,86,0.5)",
    5: "rgba(228,87,86,0.7)",
  };

  // ── State ──────────────────────────────────────────────────────────
  let section = $state<"wizard" | "matrix" | "checklist" | "detail">("wizard");
  let designs = $state<any[]>([]);
  let selectedDesign = $state<any | null>(null);
  let error = $state("");
  let loading = $state(true);

  // Wizard
  let hasIntervention = $state("");
  let randomization = $state("");
  let timeline = $state("");
  let comparison = $state("");
  let outcomeRarity = $state("");
  let clusterLevel = $state("");
  let wizardResults = $state<any[] | null>(null);

  // Bias matrix
  let matrixRows = $state<any[]>([]);

  // Bias checklist
  let checklistDesign = $state<string>("");
  let checklistBiases = $state<any[]>([]);
  let biasResponses = $state<Record<string, string>>({});

  // Outcome widget
  let outcomeParams = $state<Record<string, number>>({});
  let outcomeResult = $state<any | null>(null);
  let computing = $state(false);

  // ── API helpers ────────────────────────────────────────────────────
  function engineBase(): string {
    const injected = (window as any).__ENGINE__;
    if (injected?.baseUrl) return injected.baseUrl.replace(/\/$/, "");
    return "http://127.0.0.1:8765";
  }

  async function apiGet<T>(path: string): Promise<T> {
    const res = await fetch(`${engineBase()}${path}`);
    if (!res.ok) throw new Error(`GET ${path} failed (${res.status})`);
    return res.json();
  }

  async function apiPost<T>(path: string, body: any): Promise<T> {
    const res = await fetch(`${engineBase()}${path}`, {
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
    } catch (e) {
      error = String(e);
    } finally {
      loading = false;
    }
  });

  // ── Wizard scoring ─────────────────────────────────────────────────
  function scoreWizard() {
    const scored = designs.map((d: any) => {
      let score = 0;
      let nCriteria = 0;

      if (hasIntervention.startsWith("Yes")) {
        if (randomization === "Yes") {
          if (clusterLevel === "No - individual level") {
            if (timeline === "After the intervention (prospective)") {
              score += d.name.includes("RCT") ? 3 : 0;
            } else {
              score += d.name.includes("RCT") ? 1 : 0;
            }
          } else {
            score += d.name.includes("Cluster") ? 2 : 0;
          }
          nCriteria++;
        } else {
          if (
            d.name.includes("Case") ||
            d.name.includes("Cohort") ||
            d.name.includes("Stepped")
          ) {
            score += 1;
          }
          nCriteria++;
        }
      } else {
        if (comparison === "Yes - a separate control/comparison group") {
          if (timeline === "Looking back (retrospective)") {
            score += d.name.includes("Case-Control") ? 2 : 0;
          } else if (timeline === "After the intervention (prospective)") {
            score += d.name.includes("Cohort") ? 2 : 0;
          }
          nCriteria++;
        }
        if (outcomeRarity.startsWith("Yes")) {
          score += d.name.includes("Case-Control") ? 2 : 0;
          nCriteria++;
        } else if (outcomeRarity.startsWith("No")) {
          score +=
            d.name.includes("Cohort") || d.name.includes("Cross-Sectional")
              ? 2
              : 0;
          nCriteria++;
        }
        if (timeline === "At the same time (cross-sectional)") {
          score += d.name.includes("Cross-Sectional") ? 3 : 0;
          nCriteria++;
        }
      }

      if (comparison === "Each participant serves as their own control") {
        score += d.name.includes("Crossover") ? 3 : 0;
        nCriteria++;
      } else if (
        comparison === "No - all participants receive the same treatment"
      ) {
        score += d.name.includes("Single-Arm") ? 3 : 0;
        nCriteria++;
      }

      return {
        ...d,
        matchScore: score / Math.max(nCriteria, 1),
      };
    });

    scored.sort((a, b) => b.matchScore - a.matchScore);
    wizardResults = scored.filter((d) => d.matchScore > 0).slice(0, 4);
  }

  async function openDesign(d: any) {
    try {
      const full = await apiGet<any>(
        `/api/study-designs/${encodeURIComponent(d.name)}`,
      );
      selectedDesign = full ?? d;
    } catch {
      selectedDesign = d;
    }
    section = "detail";
    outcomeResult = null;
    outcomeParams = {};
  }

  // ── Outcome widget helpers ─────────────────────────────────────────
  function getOutcomeMeasures(name: string) {
    const measures: Record<string, any> = {
      "Randomized Controlled Trial (RCT)": {
        title: "Risk Ratio & Risk Difference",
        formulas: [
          "RR = \\dfrac{\\left(\\dfrac{a}{a+b}\\right)}{\\left(\\dfrac{c}{c+d}\\right)}",
          "RD = \\dfrac{a}{(a+b)} - \\dfrac{c}{(c+d)}",
          "NNT = \\dfrac{1}{|RD|}",
        ],
        description:
          "For a binary outcome, the effect is summarized as the risk ratio (RR), risk difference (RD), and number needed to treat (NNT).",
        widget: "binary_2x2",
        defaults: { a: 40, b: 60, c: 20, d: 80 },
      },
      "Prospective Cohort Study": {
        title: "Cumulative Incidence & Relative Risk",
        formulas: [
          "CI_e = a/(a+b)",
          "CI_u = c/(c+d)",
          "RR = CI_e / CI_u",
          "AR = CI_e - CI_u",
        ],
        description:
          "Cumulative incidence in exposed vs unexposed, relative risk (RR), and attributable risk (AR).",
        widget: "binary_2x2",
        defaults: { a: 40, b: 60, c: 20, d: 80 },
      },
      "Retrospective Cohort Study": {
        title: "Relative Risk & Odds Ratio",
        formulas: ["RR = a/(a+b) / c/(c+d)", "OR = ad/(bc)"],
        description:
          "Both RR and OR can be computed in a retrospective cohort when the sampling frame is known.",
        widget: "binary_2x2",
        defaults: { a: 40, b: 60, c: 20, d: 80 },
      },
      "Case-Control Study": {
        title: "Odds Ratio",
        formulas: ["OR = ad/(bc)"],
        description:
          "In a case-control study, the odds ratio is the only valid measure of association.",
        widget: "binary_or",
        defaults: { a: 30, b: 10, c: 20, d: 40 },
      },
      "Nested Case-Control Study": {
        title: "Conditional Odds Ratio",
        formulas: [
          "OR_MLE = ad/(bc)",
          "OR_MH = sum(a_i*d_i/N_i) / sum(b_i*c_i/N_i)",
        ],
        description: "Odds ratio estimated from matched sets within a cohort.",
        widget: "binary_or",
        defaults: { a: 30, b: 10, c: 20, d: 40 },
      },
      "Cross-Sectional Study": {
        title: "Prevalence & Prevalence Ratio",
        formulas: [
          "P = cases/total",
          "PR = P_exposed/P_unexposed",
          "OR = ad/(bc)",
        ],
        description:
          "Prevalence (P), prevalence ratio (PR), and odds ratio (OR) are the typical measures.",
        widget: "binary_2x2",
        defaults: { a: 40, b: 60, c: 20, d: 80 },
      },
      "Case Series / Case Report": {
        title: "Proportion & Confidence Interval",
        formulas: ["p = k/n", "CI_Wilson = ..."],
        description:
          "A case series reports the proportion of participants with a given outcome.",
        widget: "single_proportion",
        defaults: { n: 100, k: 30 },
      },
      "Crossover Trial": {
        title: "Mean Difference (Paired)",
        formulas: [
          "d_bar = (1/n) sum(X_A - X_B)",
          "t = d_bar / (s_d / sqrt(n))",
          "d_z = d_bar / s_d",
        ],
        description:
          "Each participant serves as their own control. The paired t-test evaluates whether the mean within-person difference differs from zero.",
        widget: "paired_continuous",
        defaults: { mean_diff: 5.0, sd_diff: 15.0, n: 30 },
      },
      "Factorial Design": {
        title: "Main Effects & Interaction",
        formulas: [
          "A_effect = 1/2 (Y_A+ - Y_A-)",
          "AB_interaction = 1/2 (Y_A+B+ - Y_A+B- - Y_A-B+ + Y_A-B-)",
        ],
        description:
          "Factorial designs estimate main effects of each factor and their interaction.",
        widget: "factorial_2x2",
        defaults: { y11: 65, y10: 55, y01: 50, y00: 45 },
      },
      "Diagnostic Accuracy Study": {
        title: "Sensitivity & Specificity",
        formulas: [
          "Se = TP/(TP+FN)",
          "Sp = TN/(TN+FP)",
          "PPV = TP/(TP+FP)",
          "NPV = TN/(TN+FN)",
          "LR+ = Se/(1-Sp)",
          "LR- = (1-Se)/Sp",
        ],
        description:
          "Sensitivity and specificity measure intrinsic test accuracy. PPV and NPV depend on disease prevalence.",
        widget: "diagnostic",
        defaults: { tp: 80, fp: 20, fn: 10, tn: 90 },
      },
      "Non-inferiority / Equivalence Trial": {
        title: "Non-inferiority Margin & CI",
        formulas: [
          "Delta = p_new - p_control",
          "H0: Delta <= -delta  H1: Delta > -delta",
        ],
        description:
          "Non-inferiority is declared when the lower bound of the CI for the difference exceeds the pre-specified margin.",
        widget: "non_inferiority",
        defaults: {
          p_new: 0.75,
          p_ctrl: 0.7,
          n_new: 200,
          n_ctrl: 200,
          margin: 0.1,
        },
      },
      "Single-Arm Trial": {
        title: "Response Rate",
        formulas: ["p = responders/n", "CI_Wilson = ..."],
        description:
          "The primary endpoint is typically the proportion of patients achieving a pre-defined response.",
        widget: "single_proportion",
        defaults: { n: 100, k: 30 },
      },
      "Cluster Randomized Trial (CRT)": {
        title: "Intracluster Correlation & Design Effect",
        formulas: [
          "ICC = sigma_b^2 / (sigma_b^2 + sigma_w^2)",
          "DE = 1 + (m-1)*ICC",
          "n_eff = n/DE",
        ],
        description:
          "The ICC measures within-cluster similarity. The design effect inflates the required sample size.",
        widget: "icc_calculator",
        defaults: { icc: 0.05, m: 20, n: 400 },
      },
      "Stepped Wedge Design": {
        title: "Time-Adjusted Treatment Effect",
        formulas: ["log(p_ij/(1-p_ij)) = beta0 + beta1*X_ij + theta_t + u_i"],
        description:
          "In a stepped wedge, the treatment effect is estimated from a mixed model adjusting for time period.",
        widget: "binary_2x2",
        defaults: { a: 40, b: 60, c: 20, d: 80 },
      },
      "Systematic Review": {
        title: "Summary Effect Size",
        formulas: [
          "theta_bar = sum(w_i * theta_i) / sum(w_i)",
          "w_i = 1/(v_i + tau^2)",
        ],
        description:
          "Individual study effects are weighted by precision. Under a random-effects model, tau-squared accounts for heterogeneity.",
        widget: "meta_forest",
        defaults: {},
      },
      "Meta-Analysis": {
        title: "Pooled Effect & Heterogeneity",
        formulas: [
          "theta_FE = sum(w_i * theta_i) / sum(w_i)",
          "w_i = 1/v_i",
          "I^2 = (Q-(k-1))/Q * 100%",
        ],
        description:
          "Fixed-effect and random-effects pooled estimates. I-squared quantifies the proportion of total variation due to heterogeneity.",
        widget: "meta_forest",
        defaults: {},
      },
      "Narrative Review": {
        title: "Narrative Synthesis",
        formulas: [],
        description: "A narrative review synthesizes findings qualitatively.",
        widget: "descriptive_only",
        defaults: {},
      },
      "Scoping Review": {
        title: "Evidence Mapping",
        formulas: [],
        description:
          "Scoping reviews map the literature without quantitative synthesis.",
        widget: "descriptive_only",
        defaults: {},
      },
      "Pilot / Feasibility Study": {
        title: "Feasibility Metrics",
        formulas: [
          "Recruitment Rate = enrolled/(eligible*time)",
          "Retention Rate = completed/enrolled",
        ],
        description:
          "Pilot studies estimate feasibility parameters to inform the design of a definitive trial.",
        widget: "pilot_metrics",
        defaults: { eligible: 100, enrolled: 60, completed: 45 },
      },
      "Ecological Study": {
        title: "Standardized Mortality/Morbidity Ratio",
        formulas: ["SMR = O/E", "CI_Byar = ..."],
        description:
          "The SMR compares observed events (O) to expected events (E) based on a reference population rate.",
        widget: "ecological_smr",
        defaults: { observed: 120, expected: 100 },
      },
      "Critical Review": {
        title: "Critical Appraisal",
        formulas: [],
        description:
          "Critical reviews evaluate the quality and strength of existing evidence.",
        widget: "descriptive_only",
        defaults: {},
      },
      "State-of-the-Art Review": {
        title: "Current State Synthesis",
        formulas: [],
        description:
          "State-of-the-art reviews summarize the current knowledge landscape.",
        widget: "descriptive_only",
        defaults: {},
      },
    };
    return measures[name] || null;
  }

  function initOutcomeParams(name: string) {
    const om = getOutcomeMeasures(name);
    if (!om) return;
    outcomeParams = { ...om.defaults };
  }

  async function computeOutcome() {
    if (!selectedDesign) return;
    computing = true;
    try {
      const result = await apiPost("/api/study-designs/compute", {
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
        design_name: checklistDesign,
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

  // ── Plotly heatmap ─────────────────────────────────────────────────
  let plotlyContainer = $state<HTMLDivElement | null>(null);
  let plotlyLoaded = $state(false);
  let plotlyFailed = $state(false);

  async function loadPlotly() {
    if ((window as any).Plotly) {
      plotlyLoaded = true;
      return;
    }
    try {
      await new Promise<void>((resolve, reject) => {
        const script = document.createElement("script");
        script.src = "https://cdn.plot.ly/plotly-2.27.0.min.js";
        script.onload = () => resolve();
        script.onerror = () => reject(new Error("Plotly CDN failed"));
        document.head.appendChild(script);
      });
      plotlyLoaded = true;
    } catch {
      plotlyFailed = true;
    }
  }

  onMount(() => {
    loadPlotly();
  });

  function renderMatrixPlot() {
    let container = plotlyContainer;
    if (!container) {
      container = document.querySelector(
        ".plotly-container",
      ) as HTMLDivElement | null;
    }
    if (!container || !plotlyLoaded || !matrixRows.length) return;
    const Plotly = (window as any).Plotly;
    if (!Plotly) return;

    const biasKeys = Object.values(BIAS_LABELS);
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

    const trace = {
      z,
      x: biasKeys,
      y: designLabels,
      text,
      texttemplate: "%{text}",
      textfont: { size: 10, color: "white" },
      type: "heatmap",
      colorscale: [
        [0, "rgba(228,87,86,0.85)"],
        [0.25, "rgba(228,87,86,0.55)"],
        [0.5, "rgba(241,197,55,0.65)"],
        [0.75, "rgba(76,120,168,0.55)"],
        [1, "rgba(128,128,128,0.25)"],
      ],
      zmin: 0,
      zmax: 4,
      hovertemplate: "<b>%{y}</b><br>%{x}: %{text}<extra></extra>",
    };

    const layout = {
      template: "plotly_dark",
      height: Math.max(400, 60 + 40 * designLabels.length),
      margin: { l: 10, r: 10, t: 30, b: 10 },
      xaxis: { side: "top", tickangle: -30 },
      yaxis: { tickfont: { size: 11 } },
    };

    Plotly.newPlot(container, [trace], layout, {
      responsive: true,
      displayModeBar: false,
    });
  }

  $effect(() => {
    if (section === "matrix" && plotlyLoaded && matrixRows.length) {
      setTimeout(renderMatrixPlot, 150);
    }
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

  function setSection(s: "wizard" | "matrix" | "checklist" | "detail") {
    section = s;
    if (s !== "detail") selectedDesign = null;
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
    </div>

    <hr class="sidebar-divider" />
    <h4>Design Reference</h4>

    {#if loading}
      <p class="hint">Loading designs...</p>
    {:else}
      {#each [1, 2, 3, 4, 5] as level}
        {@const levelDesigns = designs.filter(
          (d) => d.evidence_pyramid === level,
        )}
        {#if levelDesigns.length > 0}
          <div class="level-group">
            <span class="level-label">Level {LEVEL_LABELS[level]}</span>
            {#each levelDesigns as d (d.name)}
              <button
                class="design-btn {selectedDesign?.name === d.name
                  ? ''
                  : 'secondary'}"
                onclick={() => openDesign(d)}
              >
                {d.icon}
                {d.name}
              </button>
            {/each}
          </div>
        {/if}
      {/each}
    {/if}
  </div>

  <div class="sd-main">
    {#if error}
      <div class="sec sec-error">{error}</div>
    {/if}

    {#if loading}
      <div class="sec sec-blue">Loading study designs...</div>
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
        <div>
          <label>Do you assign an intervention?</label>
          <select bind:value={hasIntervention}>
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
          <label>Can you randomize?</label>
          <select bind:value={randomization}>
            <option value="">-- Select --</option>
            <option value="Yes">Yes</option>
            <option value="No">No</option>
            <option value="Not applicable (no intervention)"
              >Not applicable (no intervention)</option
            >
          </select>
        </div>
        <div>
          <label>When is the outcome measured?</label>
          <select bind:value={timeline}>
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
          <label>Do you have a comparison group?</label>
          <select bind:value={comparison}>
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
          <label>Is the outcome rare?</label>
          <select bind:value={outcomeRarity}>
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
          <label>Is the intervention delivered at the group level?</label>
          <select bind:value={clusterLevel}>
            <option value="">-- Select --</option>
            <option value="No - individual level">No — individual level</option>
            <option value="Yes - group/school/clinic level"
              >Yes — group/school/clinic level</option
            >
          </select>
        </div>
      </div>

      <button
        onclick={scoreWizard}
        disabled={!hasIntervention &&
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
            No designs closely match your parameters. Consider consulting a
            research methodologist.
          </div>
          <h4>All Available Designs</h4>
          {#each designs as d (d.name)}
            <div class="ref-item">
              {d.icon} <strong>{d.name}</strong> (Evidence Level {d.evidence_pyramid})
            </div>
          {/each}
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
        {#if plotlyLoaded}
          <div bind:this={plotlyContainer} class="plotly-container"></div>
        {:else if plotlyFailed}
          <div class="matrix-table-wrap">
            <table class="bias-matrix-table">
              <thead>
                <tr>
                  <th class="matrix-design-col">Design</th>
                  {#each Object.values(BIAS_LABELS) as bias}
                    <th>{bias.replace(" Bias", "")}</th>
                  {/each}
                </tr>
              </thead>
              <tbody>
                {#each matrixRows as row}
                  <tr>
                    <td class="matrix-design-col">{row.Design}</td>
                    {#each Object.values(BIAS_LABELS) as bias}
                      {@const risk = row[bias] ?? "N/A"}
                      <td
                        class="matrix-cell"
                        style="background:{RISK_COLORS[risk] ??
                          'rgba(128,128,128,0.25)'};"
                        title="{row.Design}: {bias} = {risk}"
                      >
                        {risk}
                      </td>
                    {/each}
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
        {:else}
          <div class="sec sec-blue">Loading Plotly heatmap...</div>
        {/if}

        <hr class="section-divider" />
        <h3>Legend</h3>
        <div class="legend-row">
          {#each RISK_ORDER as risk}
            <div class="legend-chip" style="background:{RISK_COLORS[risk]};">
              {risk}
            </div>
          {/each}
        </div>

        <hr class="section-divider" />
        <details>
          <summary class="details-toggle">Bias Definitions</summary>
          <div class="definitions-box">
            {#each Object.entries(BIAS_LABELS) as [key, label]}
              <div class="def-row">
                <span class="def-label">{label}</span>
                {BIAS_DESCRIPTIONS[key] || ""}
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
        {#each designs as d (d.name)}
          <option value={d.name}>{d.icon} {d.name}</option>
        {/each}
      </select>

      {#if checklistBiases.length > 0}
        {@const designObj = designs.find((d) => d.name === checklistDesign)}
        <h3>{designObj?.icon || ""} {checklistDesign} — Bias Assessment</h3>

        <p class="hint">
          For each bias, indicate whether you have addressed it in your study
          design:
        </p>

        <div class="checklist-items">
          {#each checklistBiases as bias (bias.key)}
            <div
              class="checklist-item"
              style="border-left:4px solid {RISK_COLORS[bias.risk] || 'gray'};"
            >
              <div class="checklist-item-header">
                <div>
                  <strong>{bias.label}</strong>
                  {#if bias.detail}
                    <span class="checklist-detail">{bias.detail}</span>
                  {/if}
                </div>
                <span
                  class="risk-badge"
                  style="background:{RISK_COLORS[bias.risk] || 'gray'};"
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
              {@const suggestion = BIAS_SUGGESTIONS[bias.label]}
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
    {:else if section === "detail" && selectedDesign}
      <!-- ── DESIGN DETAIL ───────────────────────────────────────── -->
      <button class="back-btn" onclick={() => setSection("wizard")}>
        &larr; Back
      </button>

      {@const s = selectedDesign.sections || {}}
      {@const om = getOutcomeMeasures(selectedDesign.name)}

      <div class="detail-header">
        <span class="detail-icon">{selectedDesign.icon}</span>
        <span class="detail-name">{selectedDesign.name}</span>
      </div>
      {#if selectedDesign.aliases?.length}
        <div class="detail-aliases">
          Also known as: {selectedDesign.aliases.join(", ")}
        </div>
      {/if}
      <div
        class="ev-badge"
        style="background:{EV_COLORS[selectedDesign.evidence_pyramid] ||
          'gray'};"
      >
        Evidence Level {selectedDesign.evidence_pyramid}
      </div>

      <div class="detail-grid">
        <!-- LEFT COLUMN -->
        <div class="detail-col">
          <div class="sec sec-blue">
            <h4 class="sec-title">What Is This Design?</h4>
            {@html s.definition || ""}
          </div>

          <div class="sec sec-indigo">
            <h4 class="sec-title">When to Use</h4>
            {@html s.when_to_use || ""}
          </div>

          <div class="sec sec-violet">
            <h4 class="sec-title">Causal Inference & Evidence Strength</h4>
            {@html s.causal_inference || ""}
          </div>

          <div class="sec sec-amber">
            <h4 class="sec-title">Assumptions & Prerequisites</h4>
            {#if s.assumptions?.length}
              <ol class="assumption-list">
                {#each s.assumptions as assumption, i}
                  <li>{assumption}</li>
                {/each}
              </ol>
            {/if}
          </div>

          {#if om}
            <div class="sec sec-teal">
              <h4 class="sec-title">Outcome Measures</h4>
              <div class="om-header">
                <strong>{om.title}</strong>
              </div>
              {#if om.formulas.length}
                <div class="om-formulas">
                  {#each om.formulas as f}
                    <RichText text="$${f}$$" />
                  {/each}
                </div>
              {/if}
              <p class="om-desc">{om.description}</p>

              {#if om.widget !== "descriptive_only"}
                <div class="om-controls">
                  {#each Object.entries(om.defaults) as [key, val]}
                    <div class="om-slider-row">
                      <label for="om-{selectedDesign.name}-{key}"
                        >{key.replace(/_/g, " ")}: {outcomeParams[key] ??
                          val}</label
                      >
                      <input
                        id="om-{selectedDesign.name}-{key}"
                        type="range"
                        min={key === "n" ||
                        key === "m" ||
                        key === "k" ||
                        key === "eligible" ||
                        key === "enrolled" ||
                        key === "completed" ||
                        key === "n_new" ||
                        key === "n_ctrl" ||
                        key === "observed" ||
                        key === "expected" ||
                        key === "tp" ||
                        key === "fp" ||
                        key === "fn" ||
                        key === "tn"
                          ? 0
                          : key === "icc"
                            ? 0
                            : key === "margin"
                              ? 0.01
                              : key === "p_new" || key === "p_ctrl"
                                ? 0
                                : key === "mean_diff" || key === "sd_diff"
                                  ? 0
                                  : 0}
                        max={key === "n" ||
                        key === "m" ||
                        key === "k" ||
                        key === "eligible"
                          ? 500
                          : key === "enrolled" || key === "completed"
                            ? 500
                            : key === "n_new" || key === "n_ctrl"
                              ? 500
                              : key === "observed" || key === "expected"
                                ? 500
                                : key === "tp" ||
                                    key === "fp" ||
                                    key === "fn" ||
                                    key === "tn"
                                  ? 200
                                  : key === "icc"
                                    ? 0.5
                                    : key === "margin"
                                      ? 0.2
                                      : key === "p_new" || key === "p_ctrl"
                                        ? 1
                                        : key === "mean_diff"
                                          ? 50
                                          : key === "sd_diff"
                                            ? 50
                                            : key === "y11" ||
                                                key === "y10" ||
                                                key === "y01" ||
                                                key === "y00"
                                              ? 100
                                              : 200}
                        step={key === "icc" ||
                        key === "margin" ||
                        key === "p_new" ||
                        key === "p_ctrl"
                          ? 0.01
                          : key === "mean_diff" ||
                              key === "sd_diff" ||
                              key === "y11" ||
                              key === "y10" ||
                              key === "y01" ||
                              key === "y00"
                            ? 0.5
                            : 1}
                        value={outcomeParams[key] ?? (val as number)}
                        oninput={(e) => {
                          outcomeParams = {
                            ...outcomeParams,
                            [key]: parseFloat(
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
            {@html s.statistical_considerations || ""}
          </div>

          <details class="card">
            <summary>Software Notes & Data Structure</summary>
            <div style="padding:10px 0;">
              {@html s.software_notes || ""}
            </div>
          </details>
        </div>

        <!-- RIGHT COLUMN -->
        <div class="detail-col">
          <details class="card" open>
            <summary>Worked Example</summary>
            <div style="padding:10px 0;">
              {@html s.worked_example || ""}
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
                    <li>{item}</li>
                  {/each}
                </ul>
              {/if}
            {/if}
          </div>

          <div class="sec sec-error">
            <h4 class="sec-title">Common Pitfalls</h4>
            {#if s.pitfalls?.length}
              {#each s.pitfalls as pitfall}
                <div class="pitfall-item">⚠ {pitfall}</div>
              {/each}
            {/if}
          </div>

          <div class="sec sec-cyan">
            <h4 class="sec-title">Further Reading</h4>
            {#if s.further_reading?.length}
              <ul>
                {#each s.further_reading as ref}
                  <li>{ref}</li>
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
            {#each Object.entries(BIAS_LABELS) as [bk, label]}
              {@const entry = s.bias_profile[bk] || { risk: "N/A", detail: "" }}
              <tr>
                <td>{label}</td>
                <td>
                  <span
                    class="risk-badge"
                    style="background:{RISK_COLORS[entry.risk] || 'gray'};"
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

  .level-group {
    margin-bottom: 12px;
  }

  .level-label {
    display: block;
    font-size: 12px;
    color: var(--amber);
    font-weight: 600;
    margin: 8px 0 4px;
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
    backdrop-filter: blur(16px) saturate(140%);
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
  .plotly-container {
    width: 100%;
    min-height: 400px;
    border-radius: var(--radius);
    overflow: hidden;
    margin: 10px 0;
  }

  .matrix-table-wrap {
    overflow-x: auto;
    margin: 10px 0;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--panel);
  }

  .bias-matrix-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }

  .bias-matrix-table th {
    padding: 8px 6px;
    text-align: center;
    font-weight: 600;
    color: var(--text);
    background: rgba(38, 39, 48, 0.8);
    border-bottom: 1px solid var(--border);
    white-space: nowrap;
    font-size: 12px;
  }

  .bias-matrix-table td {
    padding: 6px;
    text-align: center;
    border-bottom: 1px solid rgba(60, 63, 74, 0.4);
    font-size: 12px;
    font-weight: 600;
    color: white;
  }

  .bias-matrix-table tr:hover td {
    filter: brightness(1.15);
  }

  .matrix-design-col {
    text-align: left !important;
    white-space: nowrap;
    min-width: 180px;
    font-weight: 500 !important;
    color: var(--text) !important;
    background: rgba(38, 39, 48, 0.8) !important;
  }

  .matrix-cell {
    min-width: 60px;
  }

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
  .back-btn {
    margin-bottom: 12px;
    font-size: 14px;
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

  .ref-item {
    font-size: 14px;
    margin-bottom: 4px;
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
</style>
