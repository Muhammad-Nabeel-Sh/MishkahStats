/* Mishkah Stats showcase — interactive parts. No dependencies.
   Figures marked "real" come from the app itself (bundled Clinical Example
   dataset, the engine's test finder, the Power page's calculator list). */
(() => {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const NS = "http://www.w3.org/2000/svg";
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const el = (tag, attrs, parent, text) => {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (text != null) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  };

  /* ================= Mobile menu ================= */
  {
    const head = document.querySelector(".site-head"), btn = document.getElementById("menu-btn"), nav = document.getElementById("site-nav");
    const setOpen = (open, focusBtn) => {
      head.classList.toggle("open", open);
      btn.setAttribute("aria-expanded", String(open));
      if (open) nav.querySelector("a").focus();
      else if (focusBtn) btn.focus();
    };
    btn.addEventListener("click", () => setOpen(btn.getAttribute("aria-expanded") !== "true"));
    nav.addEventListener("click", (e) => { if (e.target.closest("a")) setOpen(false); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && head.classList.contains("open")) setOpen(false, true); });
    document.addEventListener("click", (e) => { if (head.classList.contains("open") && !head.contains(e.target)) setOpen(false); });
  }

  /* ================= Maths ================= */
  function qnorm(p) { // Acklam
    const a = [-39.69683028665376, 220.9460984245205, -275.9285104469687, 138.357751867269, -30.66479806614716, 2.506628277459239];
    const b = [-54.47609879822406, 161.5858368580409, -155.6989798598866, 66.80131188771972, -13.28068155288572];
    const c = [-0.007784894002430293, -0.3223964580411365, -2.400758277161838, -2.549732539343734, 4.374664141464968, 2.938163982698783];
    const d = [0.007784695709041462, 0.3224671290700398, 2.445134137142996, 3.754408661907416];
    let q, r;
    if (p < 0.02425) { q = Math.sqrt(-2 * Math.log(p)); return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1); }
    if (p <= 0.97575) { q = p - 0.5; r = q * q; return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1); }
    q = Math.sqrt(-2 * Math.log(1 - p));
    return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1);
  }
  function pnorm(x) {
    const t = 1 / (1 + 0.3275911 * Math.abs(x) / Math.SQRT2);
    const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x / 2);
    return x >= 0 ? (1 + y) / 2 : (1 - y) / 2;
  }
  function lgamma(x) {
    const g = [76.18009172947146, -86.50532032941677, 24.01409824083091, -1.231739572450155, 0.1208650973866179e-2, -0.5395239384953e-5];
    let y = x, tmp = x + 5.5, ser = 1.000000000190015;
    tmp -= (x + 0.5) * Math.log(tmp);
    for (const gj of g) ser += gj / ++y;
    return -tmp + Math.log(2.5066282746310005 * ser / x);
  }
  const pchisq1 = (x) => 2 * (1 - pnorm(Math.sqrt(x)));      // upper tail, 1 df
  const dnorm = (x, m = 0, s = 1) => Math.exp(-((x - m) ** 2) / (2 * s * s)) / (s * Math.sqrt(2 * Math.PI));
  const dt = (x, v) => Math.exp(lgamma((v + 1) / 2) - lgamma(v / 2)) / Math.sqrt(v * Math.PI) * Math.pow(1 + x * x / v, -(v + 1) / 2);
  const dchisq = (x, k) => x <= 0 ? 0 : Math.exp((k / 2 - 1) * Math.log(x) - x / 2 - (k / 2) * Math.log(2) - lgamma(k / 2));
  const lchoose = (n, k) => lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1);
  const dbinom = (k, n, p) => Math.exp(lchoose(n, k) + k * Math.log(p) + (n - k) * Math.log(1 - p));
  const dpois = (k, l) => Math.exp(k * Math.log(l) - l - lgamma(k + 1));
  const fmtP = (p) => p < 0.001 ? "< .001" : p.toFixed(3).replace(/^0/, "");

  /* ---- Maths: KaTeX renders \( … \) and \[ … \] wherever the page shows them,
     including text this script writes later (calculators, tables, sliders). ---- */
  const TEX_OPTS = {
    delimiters: [{ left: "\\[", right: "\\]", display: true }, { left: "\\(", right: "\\)", display: false }],
    ignoredTags: ["script", "noscript", "style", "textarea", "pre", "code", "option"],
    throwOnError: false,
  };
  const hasTex = (n) => !!n && /\\[([]/.test(n.textContent || "");
  const typeset = (root) => {
    if (window.renderMathInElement && root && !(root.closest && root.closest("svg"))) renderMathInElement(root, TEX_OPTS);
  };

  /* ================= Icons (from frontend/src/App.svelte) ================= */
  const ICON = {
    data: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.66 3.58 3 8 3s8-1.34 8-3V5"/><path d="M4 12c0 1.66 3.58 3 8 3s8-1.34 8-3"/>',
    tables: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18"/><path d="M9 4v16"/><path d="M15 4v16"/>',
    analyze: '<path d="M4 20V10"/><path d="M10 20V4"/><path d="M16 20v-7"/><path d="M2 20h20"/>',
    output: '<rect x="2" y="4" width="20" height="14" rx="2"/><path d="M8 21h8"/><path d="M12 18v3"/><path d="M6 9l2.4 2.4L6 13.8"/><path d="M11 14h5"/>',
    power: '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8 7h8"/><path d="M8 11h.01M12 11h.01M16 11h.01M8 15h.01M12 15h.01M16 15h.01M8 19h.01M12 19h.01M16 19h.01"/>',
    dist: '<path d="M3 20V9.5C3 7 5 5 7 7s2 6 4 6 2-6 4-6 2 2.5 2 5v7.5"/>',
    meta: '<path d="M12 3v18"/><path d="M5 8h14"/><path d="M8 13h8"/><path d="M10 17.5h4"/><circle cx="12" cy="8" r="1.6"/>',
    trial: '<path d="M3 7l6-4 6 4 6-4v10l-6 4-6-4-6 4z"/><path d="M9 3v10"/><path d="M15 7v10"/>',
    doe: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
    finder: '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/>',
    catalog: '<path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/>',
    glossary: '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/><path d="M10 2v7l2-1.5L14 9V2"/>',
    study: '<rect x="3" y="3" width="6" height="6" rx="1.5"/><rect x="15" y="15" width="6" height="6" rx="1.5"/><path d="M9 6h4a2 2 0 0 1 2 2v7"/><path d="M12 15h3"/>',
    modules: '<path d="M9 3h6v3a2 2 0 1 0 4 0V3h2v6h-3a2 2 0 1 0 0 4h3v8H3V3h6"/>',
    graph: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M8 17v-5"/><path d="M12 17V8"/><path d="M16 17v-3"/>',
    explorer: '<path d="M4 4v16h16"/><path d="M6 15l4-4 3 3 5-6"/><circle cx="10" cy="11" r="1.3"/><circle cx="13" cy="14" r="1.3"/>',
    pubtables: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M8 13h8"/><path d="M8 17h5"/>',
    tabulation: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M3 15h18M9 3v18"/>',
    script: '<path d="M4 17l6-5-6-5"/><path d="M12 19h8"/>',
    pipelines: '<circle cx="5" cy="12" r="2.5"/><circle cx="12" cy="12" r="2.5"/><circle cx="19" cy="12" r="2.5"/><path d="M7.5 12h2M14.5 12h2"/>',
    history: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    scheduler: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/><path d="M12 13v3l2 1"/>',
  };
  const svgIcon = (k) => `<svg viewBox="0 0 24 24" aria-hidden="true">${ICON[k]}</svg>`;

  /* ================= Modules, grouped as in the app sidebar ================= */
  const GROUPS = [
    ["Workflow", [
      ["data", "Data", "#14b8a6", "Import CSV, Excel, ODS, SPSS, Stata, SAS, R and Parquet; view, edit and profile"],
      ["tables", "Data Tables", "#0ea5e9", "Typed tables that rerun their analyses as you type"],
      ["analyze", "Analyze", "#4da3ff", "357 analyses and 29 preparation steps in 21 categories"],
      ["output", "Output", "#22c55e", "Results log with derivations, saved between sessions"],
    ]],
    ["Calculators", [
      ["power", "Power & Sample Size", "#f59e0b", "43 tests plus precision, survey and pilot planners"],
      ["dist", "Distributions", "#0ea5e9", "26 distributions, CLT simulator, fitting"],
      ["meta", "Meta-Analysis", "#a855f7", "Forest and funnel plots, NMA, GRADE, RevMan import"],
    ]],
    ["Design", [
      ["trial", "Trial Design", "#fb7185", "Group-sequential, cluster, stepped-wedge, SEM power"],
      ["doe", "Design of Experiments", "#22d3ee", "Factorial to central composite run sheets"],
    ]],
    ["Reference", [
      ["finder", "Test finder", "#8b5cf6", "Describe your study, get ranked tests"],
      ["catalog", "Test Catalog", "#6366f1", "357 pages of formulas and decision rules"],
      ["glossary", "Glossary", "#f43f5e", "191 terms in 18 sections"],
      ["study", "Study designs", "#06b6d4", "Design wizard, bias tools, epi calculator"],
      ["modules", "Modules", "#a855f7", "Install add-on analyses as .zip modules"],
    ]],
    ["Reporting", [
      ["graph", "Graph Builder", "#f97316", "87 chart types; PNG, SVG, JPEG, HTML, CSV"],
      ["explorer", "Graph Explorer", "#ec4899", "76 interactive teaching graphs"],
      ["pubtables", "Report", "#eab308", "Table 1, regression tables and results in one document"],
      ["tabulation", "Tabulation", "#10b981", "Frequencies, crosstabs, pivots"],
    ]],
    ["Automation", [
      ["script", "Script editor", "#38bdf8", "Python or R, 166 examples"],
      ["pipelines", "Pipelines", "#2dd4bf", "Saved step lists, 12 presets"],
      ["history", "Run history", "#94a3b8", "Replay, export code or recipes"],
      ["scheduler", "Scheduler", "#f472b6", "Rerun pipelines on an interval"],
    ]],
  ];
  const ORDER = GROUPS.flatMap(([g, items]) => items.map(([id, label, c]) => ({ id, label, c, group: g })));

  /* ================= App window: the real app, page by page =================
     hero/<page>.html are snapshots of the running app (its own markup, engine
     output and charts), and hero/app.css is the CSS those pages use. They are
     shown at the app's 1280 × 800 size inside a shadow root, scaled to fit. */
  const frame = $("#app-frame");
  const shadow = frame.attachShadow({ mode: "open" });
  const APP_W = 1280, APP_H = 800;
  const pageCache = new Map();
  const getPage = (id) => {
    if (!pageCache.has(id)) pageCache.set(id, fetch(`hero/${id}.html`).then((r) => r.ok ? r.text() : Promise.reject(r.status)));
    return pageCache.get(id);
  };
  const cssText = fetch("hero/app.css").then((r) => r.text()).then((css) =>
    // The app's breakpoints are for its own window, so they follow the frame, not the page.
    css.replace(/@media\s*([^{]*(?:max|min)-(?:width|height)[^{]*)\{/g, "@container $1{"));
  shadow.innerHTML = `<style>
    :host { display: block; position: relative; overflow: hidden; height: calc(var(--s, 1) * ${APP_H}px); }
    .sd-frame { position: absolute; inset: 0 auto auto 0; width: ${APP_W}px; height: ${APP_H}px; overflow: hidden;
      transform: scale(var(--s, 1)); transform-origin: 0 0; container-type: size; }
    .sd-root, .sd-body { width: 100%; height: 100%; margin: 0; }
    .modebar-container, .skip-link { display: none !important; }
    .loading { display: grid; place-items: center; height: 100%; color: #8b90a0; font: 16px "Source Sans 3", sans-serif; }
  </style><style id="app-css"></style><div class="sd-frame"><div class="sd-root"><div class="sd-body" id="page"></div></div></div>`;
  cssText.then((css) => { shadow.getElementById("app-css").textContent = css; });
  const pageEl = shadow.getElementById("page");
  const fit = () => frame.style.setProperty("--s", String(frame.clientWidth / APP_W));
  new ResizeObserver(fit).observe(frame);
  fit();

  const byLabel = Object.fromEntries(ORDER.map((p) => [p.label, p.id]));
  // The app's sidebar is part of every page: its buttons switch pages, as in the app.
  shadow.addEventListener("click", (e) => {
    const nav = e.target.closest("aside button[aria-label]");
    if (nav) {
      e.preventDefault();
      const id = nav.classList.contains("brand") ? "data" : byLabel[nav.getAttribute("aria-label")];
      if (id) { stopTour(); show(id); }
      return;
    }
    // Everything else is a picture of the app: links and forms go nowhere.
    if (e.target.closest("a, button, form")) e.preventDefault();
  });
  shadow.addEventListener("submit", (e) => e.preventDefault());

  let current = null, showSeq = 0;
  async function show(id) {
    if (id === current) return;
    current = id;
    const seq = ++showSeq;
    const i = ORDER.findIndex((p) => p.id === id);
    const p = ORDER[i];
    $("#win-title").textContent = p.label;
    $("#win-count").textContent = `${p.group}, ${i + 1} of ${ORDER.length}`;
    frame.setAttribute("aria-label", `Mishkah Stats, ${p.label} page`);
    let html;
    try { html = await getPage(id); } catch { html = `<div class="loading">This page could not be loaded.</div>`; }
    await cssText;
    if (seq !== showSeq) return;
    if (pageEl.setHTMLUnsafe) pageEl.setHTMLUnsafe(html); else pageEl.innerHTML = html;
    // Only the app's sidebar works in the preview, so only it stays in the tab order.
    const FOCUSABLE = "a[href], button, input, select, textarea, summary, [tabindex], [contenteditable]";
    const untab = (root) => root.querySelectorAll("*").forEach((el) => {
      if (el.matches(FOCUSABLE) && !el.closest("aside")) {
        el.setAttribute("tabindex", "-1");
        if (el.isContentEditable) el.setAttribute("contenteditable", "false");
      }
      if (el.shadowRoot) untab(el.shadowRoot);
    });
    untab(pageEl);
    // Scroll positions the snapshot recorded (scrollTop,scrollLeft).
    pageEl.querySelectorAll("[data-scroll]").forEach((el) => {
      const [t, l] = el.dataset.scroll.split(",").map(Number);
      el.scrollTop = t || 0; el.scrollLeft = l || 0;
    });
    // Fetch the next page ahead of the tour.
    getPage(ORDER[(i + 1) % ORDER.length].id).catch(() => {});
  }

  const tourBtn = $("#tour-toggle");
  let tourTimer = null;
  function startTour() {
    tourBtn.setAttribute("aria-pressed", "true");
    tourBtn.textContent = "Pause tour";
    clearInterval(tourTimer);
    tourTimer = setInterval(() => {
      const i = ORDER.findIndex((p) => p.id === current);
      show(ORDER[(i + 1) % ORDER.length].id);
    }, 4200);
  }
  function stopTour() {
    clearInterval(tourTimer);
    tourTimer = null;
    tourBtn.setAttribute("aria-pressed", "false");
    tourBtn.textContent = "Play tour";
  }
  tourBtn.addEventListener("click", () => (tourTimer ? stopTour() : startTour()));
  // Clicking or typing inside the app stops the tour, so it doesn't move away mid-read.
  ["pointerdown", "keydown"].forEach((ev) => frame.addEventListener(ev, stopTour, { passive: true }));

  // Segmented controls: one active button per group.
  function seg(container, onChange) {
    $$(".seg-btn", container).forEach((b) => b.addEventListener("click", () => {
      $$(".seg-btn", container).forEach((x) => { x.classList.toggle("seg-on", x === b); x.setAttribute("aria-pressed", String(x === b)); });
      onChange(b.dataset.v);
    }));
    $$(".seg-btn", container).forEach((x) => x.setAttribute("aria-pressed", String(x.classList.contains("seg-on"))));
  }

  /* ---- 21 categories (counts as shown on the app's Analyze page) ---- */
  const CATS = [ // examples are real entries of each category (engine/catalog.py)
    ["Data Preparation", "#14b8a6", 30, "Filter, recode, compute, reshape and impute before analysis.", ["Filter Cases", "Recode Values", "Restructure: Wide → Long", "Multiple Imputation (new dataset)"]],
    ["Explore & Describe", "#22c55e", 16, "Summaries, distributions and relationships, before any test.", ["Summary Statistics", "Descriptives by Group", "Violin Plot", "Crosstabulation"]],
    ["Tabulation", "#0891b2", 17, "Frequency, contingency and summary tables.", ["Pivot Table", "2×2 Contingency Table", "Odds Ratio & Relative Risk", "Diagnostic Accuracy"]],
    ["Normality & Distribution", "#f59e0b", 11, "Normality, multivariate normality and sphericity checks.", ["Shapiro-Wilk Test", "Anderson-Darling Test", "Mardia's Test (Multivariate Normality)", "Mauchly's Test of Sphericity"]],
    ["Variance & Homogeneity", "#fb923c", 8, "Equal variances across groups, and constant variance of residuals.", ["Levene's Test", "Brown-Forsythe Test", "Bartlett's Test", "Breusch-Pagan Test"]],
    ["Independence & Collinearity", "#d97706", 13, "Autocorrelation, stationarity, specification and multicollinearity.", ["Durbin-Watson Test", "Ljung-Box Test", "Augmented Dickey-Fuller Test", "Variance Inflation Factor"]],
    ["Outliers & Influence", "#ef4444", 9, "Unusual observations, and points that drive a fitted model.", ["Cook's Distance", "Grubbs' Test", "Mahalanobis Distance", "Robust Outlier Detection (MCD)"]],
    ["Parametric", "#3b82f6", 20, "t-tests, the ANOVA family and multivariate comparisons of means.", ["Welch's t-test", "Repeated Measures ANOVA", "ANCOVA", "Equivalence Test (TOST)"]],
    ["Non-parametric", "#8b5cf6", 40, "Rank, permutation and bootstrap methods with weaker distributional assumptions.", ["Mann-Whitney U Test", "Kruskal-Wallis Test", "Friedman Test", "Brunner-Munzel Test"]],
    ["Categorical", "#2dd4bf", 21, "Proportions, contingency tables and paired categorical data.", ["Fisher's Exact Test", "McNemar's Test", "Cochran-Mantel-Haenszel Test", "Chi-Square Test of Independence"]],
    ["Association & Regression", "#10b981", 47, "Correlation measures and regression models for continuous, binary, count and ordinal outcomes.", ["Spearman Rank Correlation", "Multiple Linear Regression", "Logistic Regression", "Negative Binomial Regression"]],
    ["Reliability & Agreement", "#f43f5e", 19, "Agreement between raters or methods, and measurement error.", ["Intraclass Correlation Coefficient (ICC)", "Cohen's Kappa", "Bland-Altman Analysis", "Passing-Bablok Regression"]],
    ["Prediction & Accuracy", "#f97316", 13, "Discrimination, calibration and clinical usefulness of tests and models.", ["ROC Curve Analysis", "ROC Comparison (DeLong)", "Calibration Curve", "Decision Curve Analysis"]],
    ["Mixed Models", "#7c3aed", 14, "Repeated and clustered measurements.", ["Linear Mixed Model", "Generalized Linear Mixed Model", "Mixed Model for Repeated Measures", "Generalized Estimating Equations"]],
    ["Psychometrics", "#d946ef", 8, "Scale development, latent variables and item behaviour.", ["Exploratory Factor Analysis", "Confirmatory Factor Analysis", "Reliability (omega / alpha)", "Item Response Theory"]],
    ["Causal Inference", "#db2777", 6, "Effects from observational data, under stated assumptions.", ["Propensity-Score Matching", "Doubly-Robust AIPW", "Difference-in-Differences", "Causal DAG (adjustment sets)"]],
    ["Bayesian", "#a855f7", 11, "Bayes factors and posterior estimates.", ["Bayesian t-test", "Bayesian ANOVA", "Bayesian Linear Regression", "Bayesian Contingency Table"]],
    ["Reporting", "#eab308", 6, "Publication-ready summary tables.", ["Table 1 — Baseline Characteristics", "Regression Table", "Survival Summary Table"]],
    ["Dimension Reduction", "#0ea5e9", 5, "Fewer variables, groups of cases, or a classification rule.", ["PCA", "Cluster Analysis (K-Means)", "Hierarchical Clustering", "Linear Discriminant Analysis"]],
    ["Advanced / Specialized", "#6366f1", 48, "Survival analysis, time series and laboratory methods.", ["Kaplan-Meier Survival Analysis", "Cox Proportional Hazards Regression", "Fine-Gray Competing-Risks Regression", "ARIMA / SARIMA Forecast"]],
    ["Quality & SPC", "#84cc16", 24, "Control charts, capability and measurement-system analysis.", ["\\(\\bar{X}\\)-R Control Chart", "CUSUM Control Chart", "Gage R&R (Crossed ANOVA)", "Process Capability (Cp/Cpk/Pp/Ppk)"]],
  ];

  const spectrum = $("#spectrum"), detail = $("#spectrum-detail");
  CATS.forEach(([name, c], i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.style.setProperty("--c", c);
    b.setAttribute("aria-label", `Category ${i + 1}: ${name}`);
    b.setAttribute("aria-pressed", "false");
    b.textContent = i + 1;
    ["click", "mouseenter", "focus"].forEach((ev) => b.addEventListener(ev, () => pickCat(i)));
    spectrum.appendChild(b);
  });
  function pickCat(i) {
    const [name, c, k, blurb, ex] = CATS[i];
    $$("button", spectrum).forEach((b, j) => b.setAttribute("aria-pressed", String(i === j)));
    detail.style.setProperty("--c", c);
    detail.innerHTML = `<div><h3>${name}</h3><span class="step">Category ${i + 1} of 21, ${k} entries</span></div>
      <p>${blurb}</p><ul>${ex.map((e) => `<li>${e}</li>`).join("")}</ul>`;
  }
  pickCat(10);

  /* ---- Power (hero mini) ---- */
  const nT2 = (d, pw, a) => { const za = qnorm(1 - a / 2), zb = qnorm(pw); return Math.ceil(2 * ((za + zb) / d) ** 2 + za * za / 4); };
  const powT2 = (n, d, a) => pnorm(d * Math.sqrt(n / 2) - qnorm(1 - a / 2));
  function curve(svg, { W, H, nMax, n, target, powFn, color }) {
    svg.innerHTML = "";
    const L = 34, B = 24, T = 8;
    const x = (v) => L + (v / nMax) * (W - L - 24), y = (p) => T + (1 - p) * (H - T - B);
    el("line", { x1: L, x2: W - 24, y1: y(0), y2: y(0), stroke: "rgba(255,255,255,.2)" }, svg);
    [0, 0.5, 1].forEach((p) => el("text", { x: 4, y: y(p) + 4 }, svg, p.toFixed(1)));
    [0, nMax / 2, nMax].forEach((v) => el("text", { x: x(v), y: H - 6, "text-anchor": "middle" }, svg, Math.round(v)));
    el("line", { x1: L, x2: W - 24, y1: y(target), y2: y(target), stroke: "rgba(255,164,33,.45)", "stroke-dasharray": "4 4" }, svg);
    let d = "";
    for (let i = 2; i <= nMax; i += Math.max(1, nMax / 200)) d += `${d ? "L" : "M"}${x(i).toFixed(1)},${y(powFn(i)).toFixed(1)}`;
    el("path", { d, fill: "none", stroke: color, "stroke-width": 2.5 }, svg);
    if (n <= nMax) {
      el("line", { x1: x(n), x2: x(n), y1: y(0), y2: y(powFn(n)), stroke: "rgba(255,255,255,.35)" }, svg);
      el("circle", { cx: x(n), cy: y(powFn(n)), r: 5, fill: "#fff" }, svg);
    }
  }
  /* ---- Test finder (real answers from the engine's finder) ---- */
  const FINDER = [
    { q: "Compare two groups", a: [["Goal", "Comparison"], ["Outcome", "Continuous"], ["Predictor", "Binary"], ["Groups", "2, independent"], ["Distribution", "Normal"]],
      r: ["Welch's t-test (Unequal Variances)", "Student's t-test (Independent)", "Yuen's Trimmed t-test", "F-Test for Two Variances"] },
    { q: "Compare 3+ groups, skewed", a: [["Goal", "Comparison"], ["Outcome", "Continuous"], ["Predictor", "Categorical"], ["Groups", "More than 2, independent"], ["Distribution", "Non-normal"]],
      r: ["Kruskal-Wallis Test", "Jonckheere-Terpstra Test", "Mood's Median Test", "Alexander–Govern Test"] },
    { q: "Before and after, yes/no", a: [["Goal", "Comparison"], ["Outcome", "Binary"], ["Predictor", "Binary"], ["Groups", "2, dependent"]],
      r: ["Exact McNemar Test", "McNemar's Test"] },
    { q: "Relate two measurements", a: [["Goal", "Association"], ["Outcome", "Continuous"], ["Predictor", "Continuous"], ["Distribution", "Non-normal"]],
      r: ["Spearman Rank Correlation", "Kendall's Tau-b", "Distance Correlation", "Partial Correlation"] },
    { q: "Do two raters agree?", a: [["Goal", "Agreement / reliability"], ["Outcome", "Ordinal"], ["Raters", "2, dependent"]],
      r: ["Weighted Kappa", "Krippendorff's Alpha", "Bangdiwala's B (Agreement Chart)", "Brennan–Prediger Coefficient"] },
    { q: "How good is a marker?", a: [["Goal", "Diagnostic accuracy"], ["Outcome", "Binary"], ["Predictor", "Continuous"]],
      r: ["ROC Curve Analysis", "Partial AUC (FPR range)", "Youden Index (optimal cutpoint)"] },
  ];
  function chipGroup(container, labels, onPick, initial = 0) {
    container.innerHTML = "";
    labels.forEach((l, i) => {
      const b = document.createElement("button");
      b.type = "button"; b.setAttribute("role", "radio"); b.textContent = l;
      b.addEventListener("click", () => pick(i));
      b.addEventListener("keydown", (e) => {
        const d = ["ArrowRight", "ArrowDown"].includes(e.key) ? 1 : ["ArrowLeft", "ArrowUp"].includes(e.key) ? -1 : 0;
        if (d) { e.preventDefault(); const n = (i + d + labels.length) % labels.length; pick(n); container.children[n].focus(); }
      });
      container.appendChild(b);
    });
    function pick(i) {
      [...container.children].forEach((b, j) => { b.setAttribute("aria-checked", String(i === j)); b.tabIndex = i === j ? 0 : -1; });
      onPick(i);
    }
    pick(initial);
  }
  // Section version.
  const fq = $("#finder-q");
  fq.innerHTML = '<div class="chips" role="radiogroup" aria-label="Study scenario"></div><dl class="answers"></dl>';
  chipGroup($(".chips", fq), FINDER.map((f) => f.q), (i) => {
    const f = FINDER[i];
    $(".answers", fq).innerHTML = f.a.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join("");
    $("#finder-res").innerHTML = f.r.slice(0, 3).map((t, j) => `<li><span class="rank">${j + 1}</span>${esc(t)}${j === 0 ? '<span class="best">Best match</span>' : ""}</li>`).join("");
  });

  /* ---- 2×2 statistics shared by Tabulation and the epidemiology calculator ---- */
  function twoByTwo(a, b, c, d) {
    const n1 = a + b, n0 = c + d, N = n1 + n0, r1 = a / n1, r0 = c / n0;
    const rr = r1 / r0, seRR = Math.sqrt(1 / a - 1 / n1 + 1 / c - 1 / n0);
    const or = (a * d) / (b * c), seOR = Math.sqrt(1 / a + 1 / b + 1 / c + 1 / d);
    const rd = r1 - r0, seRD = Math.sqrt(r1 * (1 - r1) / n1 + r0 * (1 - r0) / n0);
    const chi = (N * (a * d - b * c) ** 2) / (n1 * n0 * (a + c) * (b + d));
    const z = 1.959964;
    return { r1, r0, rr, rrL: rr * Math.exp(-z * seRR), rrU: rr * Math.exp(z * seRR), or, orL: or * Math.exp(-z * seOR), orU: or * Math.exp(z * seOR), rd, rdL: rd - z * seRD, rdU: rd + z * seRD, chi, p: pchisq1(chi) };
  }
  /* ---- Scripts (hero + automation section) ---- */
  // Both scripts were run against clinical_example (Python in the app's script runner,
  // R with the bundled R) and give the same answer: B − A = 11.76, 95% CI 8.61 to 14.92,
  // t = 7.43, df = 71.6, p < .001, n = 77.
  const CODE = {
    py: `<span class="c"># Welch's t-test of Outcome Score, group B vs A, in patients aged 40 or over.</span>
<span class="c"># analyze(), sql() and save_dataset() are provided by the app; no import needed.</span>
older = sql(<span class="s">"""
    SELECT * FROM data
    WHERE age &gt;= 40 AND "group" IN ('A', 'B')
"""</span>)
analyze(<span class="s">"welch_ttest"</span>, data=older, dv=<span class="s">"score"</span>, group=<span class="s">"group"</span>)
save_dataset(<span class="s">"clinical_40plus"</span>, older)`,
    r: `<span class="c"># The same analysis in R. t.test() is Welch's test by default.</span>
older &lt;- subset(data, age &gt;= 40 &amp; group %in% c(<span class="s">"A"</span>, <span class="s">"B"</span>))
older$group &lt;- factor(older$group, levels = c(<span class="s">"B"</span>, <span class="s">"A"</span>))  <span class="c"># difference = B - A</span>
fit &lt;- t.test(score ~ group, data = older)

sd_table(data.frame(
  difference = unname(fit$estimate[1] - fit$estimate[2]),
  ci_lower   = fit$conf.int[1],
  ci_upper   = fit$conf.int[2],
  t          = unname(fit$statistic),
  df         = unname(fit$parameter),
  p_value    = format.pval(fit$p.value, digits = 3, eps = 0.001)
), title = <span class="s">"Welch t-test, B minus A"</span>)
sd_save(<span class="s">"clinical_40plus"</span>, older)`,
  };
  $("#code").innerHTML = `<code>${CODE.py}</code>`;
  seg($("#lang"), (v) => { $("#code").innerHTML = `<code>${CODE[v]}</code>`; });

  /* ================= Power section ================= */
  const PW = {
    t2: { unit: "participants per group", groups: 2, eff: { label: "Effect size (Cohen\'s \\(d\\))", min: 0.2, max: 1.2, step: 0.01, v: 0.5 },
      n: (e, pw, a) => nT2(e, pw, a), pow: (n, e, a) => powT2(n, e, a) },
    t1: { unit: "pairs", groups: 1, eff: { label: "Effect size (Cohen\'s \\(d\\) of the differences)", min: 0.2, max: 1.2, step: 0.01, v: 0.5 },
      n: (e, pw, a) => { const za = qnorm(1 - a / 2), zb = qnorm(pw); return Math.ceil(((za + zb) / e) ** 2 + za * za / 2); },
      pow: (n, e, a) => pnorm(e * Math.sqrt(n) - qnorm(1 - a / 2)) },
    p2: { unit: "participants per group", groups: 2, eff: { label: "Proportions", pair: true },
      n: (e, pw, a) => { const [p1, p2] = e, pb = (p1 + p2) / 2, za = qnorm(1 - a / 2), zb = qnorm(pw);
        return Math.ceil((za * Math.sqrt(2 * pb * (1 - pb)) + zb * Math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2 / (p1 - p2) ** 2); },
      pow: (n, e, a) => { const [p1, p2] = e, pb = (p1 + p2) / 2, za = qnorm(1 - a / 2);
        return pnorm((Math.abs(p1 - p2) * Math.sqrt(n) - za * Math.sqrt(2 * pb * (1 - pb))) / Math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))); } },
    r: { unit: "participants", groups: 1, eff: { label: "Correlation (\\(r\\))", min: 0.1, max: 0.8, step: 0.01, v: 0.3 },
      n: (e, pw, a) => Math.ceil(((qnorm(1 - a / 2) + qnorm(pw)) / Math.atanh(e)) ** 2 + 3),
      pow: (n, e, a) => pnorm(Math.atanh(e) * Math.sqrt(Math.max(0, n - 3)) - qnorm(1 - a / 2)) },
  };
  let pwKey = "t2";
  function buildEffect() {
    const cfg = PW[pwKey].eff;
    $("#pw-effect").innerHTML = cfg.pair
      ? `<label class="slider"><span>Proportion, group 1 (\\(p_1\\))</span> <output id="e1-out">0.30</output><input type="range" id="e1" min="0.05" max="0.95" step="0.01" value="0.30"></label>
         <label class="slider"><span>Proportion, group 2 (\\(p_2\\))</span> <output id="e2-out">0.50</output><input type="range" id="e2" min="0.05" max="0.95" step="0.01" value="0.50"></label>`
      : `<label class="slider"><span>${cfg.label}</span> <output id="e1-out">${cfg.v.toFixed(2)}</output><input type="range" id="e1" min="${cfg.min}" max="${cfg.max}" step="${cfg.step}" value="${cfg.v}"></label>`;
    $$("#pw-effect input").forEach((i) => i.addEventListener("input", drawPower));
  }
  function drawPower() {
    const cfg = PW[pwKey], pw = +$("#pw-in").value, a = +$("#a-in").value;
    $("#pw-out").textContent = pw.toFixed(2);
    $("#a-out").textContent = a.toFixed(2);
    let e = +$("#e1").value;
    $("#e1-out").textContent = e.toFixed(2);
    if (cfg.eff.pair) {
      const e2 = +$("#e2").value;
      $("#e2-out").textContent = e2.toFixed(2);
      e = [e, e2];
      if (Math.abs(e[0] - e[1]) < 0.01) { $("#n-out").textContent = "—"; $("#n-total").textContent = "The two proportions must differ."; $("#pw-assume").textContent = ""; $("#power-curve").innerHTML = ""; return; }
    }
    const n = cfg.n(e, pw, a);
    $("#n-out").textContent = n.toLocaleString();
    $("#n-unit").textContent = cfg.unit;
    $("#n-total").textContent = cfg.groups === 2 ? `${(2 * n).toLocaleString()} in total` : " ";
    // The assumptions behind the number, next to it.
    const f2 = (x) => x.toFixed(2), common = `two-sided α = ${f2(a)}, power = ${f2(pw)}`;
    $("#pw-assume").textContent = "Assumes " + {
      t2: `Cohen's d = ${f2(e)}, ${common}, equal group sizes and a common standard deviation.`,
      t1: `Cohen's d of the differences = ${f2(e)}, ${common}.`,
      p2: `proportions ${Array.isArray(e) ? e.map(f2).join(" and ") : ""}, ${common}, equal group sizes, no continuity correction.`,
      r: `r = ${f2(e)}, ${common}, tested against r = 0 (Fisher's z).`,
    }[pwKey];
    curve($("#power-curve"), { W: 640, H: 220, nMax: Math.max(40, Math.ceil(n * 2 / 10) * 10), n, target: pw, powFn: (k) => cfg.pow(k, e, a), color: "#f59e0b" });
  }
  $("#pw-test").addEventListener("change", (ev) => { pwKey = ev.target.value; buildEffect(); drawPower(); });
  ["#pw-in", "#a-in"].forEach((s) => $(s).addEventListener("input", drawPower));
  buildEffect();
  drawPower();

  const CALCS = [
    "One-Sample t-Test", "Independent Two-Sample t-Test", "Paired-Samples t-Test", "One-Sample Proportion Test",
    "Two-Sample Proportion Test", "One-Way ANOVA", "Correlation (Pearson \\(r\\))", "Multiple Regression (\\(R^2\\))",
    "Logistic Regression (OR)|Approx.", "Chi-Square Goodness-of-Fit", "Mann-Whitney U Test", "Log-Rank Test (Survival)",
    "Cox Proportional Hazards", "Equivalence / TOST", "Repeated-Measures ANOVA|Approx.", "Two-Way ANOVA",
    "ROC / AUC Analysis", "ROC: Compare Two AUCs", "Acceptance Sampling Plan (AQL / LTPD)", "Cohen's Kappa (Agreement)|Approx.",
    "Cluster Randomised Trial|Approx.", "RMST Difference (Survival)", "GEE / Longitudinal (Two Groups)", "Sample Size for Precision (CI Width)|Heuristic",
    "Survey Sample Size (Margin of Error)", "Pilot / Feasibility Study|Heuristic", "Wilcoxon Signed-Rank Test", "Kruskal-Wallis Test",
    "Friedman Test|Approx.", "McNemar's Test", "Fisher's Exact Test|Exact option", "MANOVA|Approx.",
    "Binomial Exact Test", "Simulation-based Power (Monte Carlo)|Heuristic", "Non-Inferiority Test", "Mixed ANOVA (Between × Within)",
    "Polynomial Regression", "Parametric Survival Model", "General Permutation Test", "Survival Non-Inferiority / Equivalence (HR margin)",
    "Ordinal Outcome (Proportional Odds)", "Intraclass Correlation (ICC)", "Partial AUC (ROC)|Approx.", "Longitudinal Mixed Model (Slopes, 2- or 3-Level)",
    "Bayesian Assurance", "Network Meta-Analysis (A vs B)|Approx.",
  ];
  $("#calc-list").innerHTML = CALCS.map((c) => { const [n, tag] = c.split("|"); return `<li>${n}${tag ? ` <span class="tag">${tag}</span>` : ""}</li>`; }).join("");

  /* ================= Guardrails ================= */
  const CASES = [
    { chip: "Unequal variances", picked: "Student's t-test (Independent)", title: "Unequal variances",
      check: "Levene \\(p < .05\\), or a variance ratio above 4 with unequal group sizes",
      note: "Consider Welch's t-test, which does not assume equal variances (it is shown alongside). Choosing the test from a variance pre-test distorts the Type I error, so many recommend Welch's by default (Zimmerman 2004; Delacre et al. 2017).",
      rec: "Welch's t-test", rerun: true },
    { chip: "Small groups, not normal", picked: "Student's t-test (Independent)", title: "Non-normal with small groups",
      check: "Shapiro–Wilk \\(p < .05\\) in a group, and the smallest group has \\(n < 15\\)",
      note: "Consider a rank-based test, which avoids the normality assumption. Decide on the test before seeing the data where you can: switching after a normality pre-test inflates the Type I error (Rochon, Gondan & Kieser 2012).",
      rec: "Mann-Whitney U test", rerun: true },
    { chip: "Small expected counts", picked: "Chi-square test of independence", title: "Small expected counts",
      check: "Over 20% of cells have expected counts below 5, or one is below 1",
      note: "The \\(\\chi^2\\) approximation is unreliable.", rec: "Fisher's exact test", rerun: true },
    { chip: "Possible separation", picked: "Logistic regression", title: "Possible separation",
      check: "A predictor perfectly separates the outcome groups",
      note: "The standard maximum-likelihood estimates are unreliable.", rec: "Firth-penalised or exact logistic regression", rerun: false },
    { chip: "Overdispersion", picked: "Poisson regression", title: "Overdispersion",
      check: "\\(\\text{Deviance}/\\text{df} > 1.5\\)",
      note: "The Poisson variance assumption is violated. Negative-binomial regression or robust standard errors fit better.",
      rec: "Negative binomial regression", rerun: true },
  ];
  chipGroup($("#chips"), CASES.map((c) => c.chip), (i) => {
    const c = CASES[i];
    $("#guard").innerHTML = `
      <div class="row"><span>You ran</span><strong>${c.picked}</strong></div>
      <div class="row"><span>Triggered when</span><strong>${c.check}</strong></div>
      <div class="callout"><strong>${c.title}</strong><p>${c.note}</p></div>
      <div class="row"><span>Suggested</span><strong>${c.rec}</strong></div>
      <p style="margin:18px 0 0" id="guard-act">${c.rerun ? '<button type="button" class="runbtn" id="guard-run">Run recommended test</button>' : '<span class="muted small">Advice only: run the suggested model from Analyze.</span>'}</p>`;
    const run = $("#guard-run");
    if (run) run.addEventListener("click", () => {
      $("#guard-act").innerHTML = `<span class="rerun-done">Rerun as ${c.rec}</span><span class="muted small">In the app this runs ${c.rec} on the same dataset and variables, and checks the new result in the same way.</span>`;
    });
  });

  /* ================= Epidemiology calculator ================= */
  function drawEpi() {
    const v = ["a", "b", "c", "d"].map((k) => Math.max(0, Math.floor(+$("#epi-" + k).value || 0)));
    const [a, b, c, d] = v;
    if (v.some((x) => x === 0)) { $("#epi-out").innerHTML = '<div><dt>Enter a count above zero in every cell.</dt></div>'; return; }
    const s = twoByTwo(a, b, c, d);
    const nn = s.rd !== 0 ? Math.ceil(1 / Math.abs(s.rd)) : "—";
    $("#epi-out").innerHTML = `
      <div><dt>Risk, exposed</dt><dd>${(s.r1 * 100).toFixed(1)}%</dd></div>
      <div><dt>Risk, unexposed</dt><dd>${(s.r0 * 100).toFixed(1)}%</dd></div>
      <div><dt>Risk ratio [95% CI]</dt><dd>${s.rr.toFixed(2)} [${s.rrL.toFixed(2)}, ${s.rrU.toFixed(2)}]</dd></div>
      <div><dt>Odds ratio [95% CI]</dt><dd>${s.or.toFixed(2)} [${s.orL.toFixed(2)}, ${s.orU.toFixed(2)}]</dd></div>
      <div><dt>Risk difference [95% CI]</dt><dd>${(s.rd * 100).toFixed(1)}% [${(s.rdL * 100).toFixed(1)}, ${(s.rdU * 100).toFixed(1)}]</dd></div>
      <div><dt>${s.rd > 0 ? "Number needed to harm" : "Number needed to treat"} (1 / risk difference)</dt><dd>${nn}</dd></div>
      <div><dt>Pearson \\(\\chi^2(1)\\), \\(p\\)</dt><dd>${s.chi.toFixed(2)}, ${fmtP(s.p)}</dd></div>`;
    return s;
  }
  drawEpi();

  /* ================= Distribution lab ================= */
  const DL = {
    normal: { name: "Normal", params: [["\\mu", -3, 3, 0.1, 0], ["\\sigma", 0.3, 3, 0.1, 1]], cont: true, range: [-8, 8],
      f: (x, [m, s]) => dnorm(x, m, s), mom: ([m, s]) => [m, s * s] },
    t: { name: "Student's t", params: [["\\nu", 1, 40, 1, 4]], cont: true, range: [-6, 6],
      f: (x, [v]) => dt(x, v), mom: ([v]) => [v > 1 ? 0 : NaN, v > 2 ? v / (v - 2) : v > 1 ? Infinity : NaN] },
    chisq: { name: "Chi-square", params: [["k", 1, 20, 1, 4]], cont: true, range: [0, 40],
      f: (x, [k]) => dchisq(x, k), mom: ([k]) => [k, 2 * k] },
    binom: { name: "Binomial", params: [["n", 1, 40, 1, 20], ["p", 0.05, 0.95, 0.01, 0.3]], cont: false,
      range: ([n]) => [0, n], f: (k, [n, p]) => dbinom(k, n, p), mom: ([n, p]) => [n * p, n * p * (1 - p)] },
    pois: { name: "Poisson", params: [["\\lambda", 0.5, 20, 0.1, 4]], cont: false,
      range: ([l]) => [0, Math.ceil(l + 5 * Math.sqrt(l) + 3)], f: (k, [l]) => dpois(k, l), mom: ([l]) => [l, l] },
  };
  // Plain names for the sliders, since their visible labels are maths.
  const PNAME = { "\\mu": "mean (mu)", "\\sigma": "standard deviation (sigma)", "\\nu": "degrees of freedom (nu)",
    k: "degrees of freedom (k)", n: "number of trials (n)", p: "probability of success (p)", "\\lambda": "rate (lambda)" };
  let dlKey = "normal";
  $("#dl-pick").innerHTML = Object.entries(DL).map(([k, d], i) => `<button type="button" class="seg-btn${i === 0 ? " seg-on" : ""}" data-v="${k}">${d.name}</button>`).join("");
  seg($("#dl-pick"), (v) => { dlKey = v; buildDL(); });
  function buildDL() {
    $("#dl-params").innerHTML = DL[dlKey].params.map(([n, mn, mx, st, v], i) =>
      `<label class="slider"><span>\\(${n}\\)</span> <output id="dlp${i}-out">${v}</output><input type="range" id="dlp${i}" min="${mn}" max="${mx}" step="${st}" value="${v}" aria-label="${DL[dlKey].name}: ${PNAME[n] || n}"></label>`).join("");
    $$("#dl-params input").forEach((i) => i.addEventListener("input", drawDL));
    drawDL();
  }
  function drawDL() {
    const D = DL[dlKey];
    const ps = D.params.map((_, i) => +$("#dlp" + i).value);
    ps.forEach((v, i) => { $(`#dlp${i}-out`).textContent = Number.isInteger(v) ? v : v.toFixed(2); });
    const [lo, hi] = typeof D.range === "function" ? D.range(ps) : D.range;
    const svg = $("#dl-plot"); svg.innerHTML = "";
    const W = 640, H = 230, L = 10, B = 24, T = 10;
    const x = (v) => L + ((v - lo) / (hi - lo)) * (W - 2 * L);
    let ymax = 0;
    if (D.cont) for (let v = lo; v <= hi; v += (hi - lo) / 300) ymax = Math.max(ymax, D.f(v, ps)); else for (let k = lo; k <= hi; k++) ymax = Math.max(ymax, D.f(k, ps));
    ymax = Math.min(ymax, dlKey === "chisq" ? 0.5 : ymax) * 1.08;
    const y = (p) => T + (1 - Math.min(p, ymax) / ymax) * (H - T - B);
    el("line", { x1: L, x2: W - L, y1: y(0), y2: y(0), stroke: "rgba(255,255,255,.2)" }, svg);
    if (D.cont) {
      let d = `M${x(lo)},${y(0)}`;
      for (let v = lo; v <= hi + 1e-9; v += (hi - lo) / 300) d += `L${x(v).toFixed(1)},${y(D.f(v, ps)).toFixed(1)}`;
      el("path", { d: d + `L${x(hi)},${y(0)}Z`, fill: "rgba(14,165,233,.25)", stroke: "#0ea5e9", "stroke-width": 2.5 }, svg);
    } else {
      const bw = Math.max(2, (W - 2 * L) / (hi - lo + 1) * 0.7);
      for (let k = lo; k <= hi; k++) el("rect", { x: x(k) - bw / 2, y: y(D.f(k, ps)), width: bw, height: y(0) - y(D.f(k, ps)), fill: "#0ea5e9", rx: 2 }, svg);
    }
    const ticks = 5;
    for (let i = 0; i <= ticks; i++) { const v = lo + ((hi - lo) * i) / ticks; el("text", { x: x(v), y: H - 6, "text-anchor": "middle" }, svg, Math.round(v * 10) / 10); }
    const [m, v] = D.mom(ps);
    const f = (z) => Number.isFinite(z) ? z.toFixed(3).replace(/\.?0+$/, "") : Number.isNaN(z) ? "undefined" : "infinite";
    $("#dl-moments").innerHTML = `Mean <strong>${f(m)}</strong> &nbsp; Variance <strong>${f(v)}</strong>`;
  }
  buildDL();

  /* ================= All modules grid ================= */
  $("#tk").innerHTML = GROUPS.map(([g, items]) => `<div class="tk-group"><h3>${g}</h3>${items.map(([id, t, c, d]) =>
    `<button type="button" class="tk-item" data-go="${id}" style="--c:${c}"><span class="ic">${svgIcon(id)}</span><strong>${t}</strong><span>${d}</span></button>`).join("")}</div>`).join("");
  // Clicking a module opens it in the window at the top of the page.
  $("#tk").addEventListener("click", (e) => {
    const b = e.target.closest("[data-go]");
    if (!b) return;
    stopTour();
    show(b.dataset.go);
    $("#demo").scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "center" });
  });

  /* ================= Pipeline presets (the app's 12) ================= */
  const PRESETS = [
    ["Descriptive", "Descriptive report", "Summarise every variable, test normality, and show a table."],
    ["Descriptive", "Correlation report", "Pearson, Spearman, and a correlation matrix."],
    ["Comparison", "Compare groups", "ANOVA, its non-parametric alternative, and variance homogeneity."],
    ["Comparison", "Clinical comparison", "Group means, a categorical association, and a logistic model."],
    ["Regression", "Regression workflow", "Simple then multiple regression, with a scatter plot."],
    ["Regression", "Correlation & PCA", "Correlation matrix, principal components, and clustering."],
    ["Quality & SPC", "SPC control report", "X-bar/R chart, individuals chart, and process capability."],
    ["Quality & SPC", "Gage R&R study", "Measurement-system analysis on a part × operator design."],
    ["Design of experiments", "DOE: factorial analysis", "Main effects and interactions from a 2³ design."],
    ["Design of experiments", "DOE: response surface", "Quadratic surface fit and optimum location."],
    ["Survival", "Survival report", "Kaplan-Meier curves, log-rank test, and a Cox model."],
    ["Data prep", "Clean, then analyse", "Standardise on a copy, then run ANOVA (source untouched)."],
  ];
  $("#presets").innerHTML = PRESETS.map(([c, n, d]) => `<div class="preset"><em>${c}</em><strong>${n}</strong><span>${d}</span></div>`).join("");

  /* ================= Start ================= */
  show("data");
  if (!reduceMotion) {
    const io = new IntersectionObserver(([e]) => {
      if (e.isIntersecting && !tourTimer && tourBtn.getAttribute("aria-pressed") === "true") startTour();
      if (!e.isIntersecting && tourTimer) { clearInterval(tourTimer); tourTimer = null; }
    }, { threshold: 0.4 });
    io.observe($("#demo"));
  } else {
    tourBtn.setAttribute("aria-pressed", "false");
    tourBtn.textContent = "Play tour";
  }

  /* ================= Typeset all maths, now and whenever content changes ================= */
  typeset(document.body);
  new MutationObserver((muts) => {
    const roots = new Set();
    for (const m of muts) {
      const t = m.type === "characterData" ? m.target.parentElement : m.target;
      if (t && hasTex(t) && !(t.closest && (t.closest("svg") || t.closest(".katex")))) roots.add(t);
    }
    roots.forEach(typeset);
  }).observe(document.body, { childList: true, subtree: true, characterData: true });
})();
