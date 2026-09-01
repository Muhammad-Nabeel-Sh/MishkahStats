<script lang="ts">
  import { onMount } from "svelte";
  import RichText from "./RichText.svelte";

  // ── Shared display constants (served by /api/study-designs/meta) ────
  let meta = $state<any>({
    bias_labels: {},
    bias_descriptions: {},
    risk_colors: {},
    risk_order: [],
    bias_suggestions: {},
    level_labels: {},
    ev_colors: {},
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
        has_intervention: hasIntervention,
        randomization,
        timeline,
        comparison,
        outcome_rarity: outcomeRarity,
        cluster: clusterLevel,
      });
      wizardResults = (data.recommendations ?? []).map((r: any) => ({
        name: r.name,
        icon: r.icon,
        evidence_pyramid: r.evidence_pyramid,
        aliases: r.aliases ?? [],
        matchScore: r.match_pct ?? 0,
      }));
    } catch (e) {
      error = String(e);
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

    const biasKeys = Object.values(meta.bias_labels);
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
    };

    const layout = {
      template: "plotly_dark",
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: "rgba(0,0,0,0)",
      font: { color: "#fafafa" },
      height: Math.max(400, 60 + 40 * designLabels.length),
      margin: { l: 10, r: 10, t: 30, b: 10 },
      xaxis: { side: "top", tickangle: -30, gridcolor: "#2e303b", zeroline: false },
      yaxis: { tickfont: { size: 11 }, gridcolor: "#2e303b", zeroline: false },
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
            <span class="level-label">Level {meta.level_labels[level]}</span>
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
                  {#each Object.values(meta.bias_labels) as bias}
                    <th>{bias.replace(" Bias", "")}</th>
                  {/each}
                </tr>
              </thead>
              <tbody>
                {#each matrixRows as row}
                  <tr>
                    <td class="matrix-design-col">{row.Design}</td>
                    {#each Object.values(meta.bias_labels) as bias}
                      {@const risk = row[bias] ?? "N/A"}
                      <td
                        class="matrix-cell"
                        style="background:{MATRIX_COLORS[risk] ??
                          '#2b2d36'}; color:{MATRIX_TEXT[risk] ?? 'white'};"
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
                    <span class="checklist-detail">{bias.detail}</span>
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
    {:else if section === "detail" && selectedDesign}
      <!-- ── DESIGN DETAIL ───────────────────────────────────────── -->
      <button class="back-btn" onclick={() => setSection("wizard")}>
        &larr; Back
      </button>

      {@const s = selectedDesign.sections || {}}
      {@const om = selectedDesign.outcome_measures}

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
                            <td>{v.description}</td>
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
                        {#if t.note}<span class="hint"> ({t.note})</span>{/if}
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
    background: var(--panel);
    border: 1px solid var(--border-soft);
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
