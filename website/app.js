/* Statistics Desktop showcase — interactive parts. No dependencies.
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
  function betacf(a, b, x) {
    let qab = a + b, qap = a + 1, qam = a - 1, c = 1, d = 1 - qab * x / qap;
    if (Math.abs(d) < 1e-30) d = 1e-30;
    d = 1 / d; let h = d;
    for (let m = 1; m <= 200; m++) {
      const m2 = 2 * m;
      let aa = m * (b - m) * x / ((qam + m2) * (a + m2));
      d = 1 + aa * d; if (Math.abs(d) < 1e-30) d = 1e-30; c = 1 + aa / c; if (Math.abs(c) < 1e-30) c = 1e-30; d = 1 / d; h *= d * c;
      aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2));
      d = 1 + aa * d; if (Math.abs(d) < 1e-30) d = 1e-30; c = 1 + aa / c; if (Math.abs(c) < 1e-30) c = 1e-30; d = 1 / d;
      const del = d * c; h *= del; if (Math.abs(del - 1) < 3e-12) break;
    }
    return h;
  }
  function ibeta(x, a, b) {
    if (x <= 0) return 0; if (x >= 1) return 1;
    const bt = Math.exp(lgamma(a + b) - lgamma(a) - lgamma(b) + a * Math.log(x) + b * Math.log(1 - x));
    return x < (a + 1) / (a + b + 2) ? bt * betacf(a, b, x) / a : 1 - bt * betacf(b, a, 1 - x) / b;
  }
  const pt2 = (t, v) => ibeta(v / (v + t * t), v / 2, 0.5); // two-sided p for Student t
  const pchisq1 = (x) => 2 * (1 - pnorm(Math.sqrt(x)));      // upper tail, 1 df
  const qt975 = (v) => { // t quantile for a two-sided 95% interval, by bisection on pt2
    let lo = 1.9, hi = 13;
    for (let i = 0; i < 60; i++) { const m = (lo + hi) / 2; if (pt2(m, v) > 0.05) lo = m; else hi = m; }
    return (lo + hi) / 2;
  };
  // Mann-Whitney U, two-sided: exact when there are no ties and n1 + n2 < 50 (the app's rule,
  // which follows R), otherwise the continuity-corrected normal approximation with a tie correction.
  function mannWhitney(x, y) {
    const all = [...x.map((v) => [v, 0]), ...y.map((v) => [v, 1])].sort((a, b) => a[0] - b[0]);
    const ranks = new Array(all.length);
    let ties = false, tieTerm = 0;
    for (let i = 0; i < all.length;) {
      let j = i; while (j + 1 < all.length && all[j + 1][0] === all[i][0]) j++;
      const t = j - i + 1; if (t > 1) { ties = true; tieTerm += t ** 3 - t; }
      for (let k = i; k <= j; k++) ranks[k] = (i + j) / 2 + 1;
      i = j + 1;
    }
    const n1 = x.length, n2 = y.length, N = n1 + n2;
    const r1 = all.reduce((s, a, i) => s + (a[1] === 0 ? ranks[i] : 0), 0);
    const U = r1 - n1 * (n1 + 1) / 2, mu = n1 * n2 / 2;
    if (!ties && N < 50) {
      // Count arrangements by U with the standard recursion f(n1, n2, u).
      const memo = new Map();
      const f = (a, b, u) => {
        if (u < 0) return 0; if (a === 0 || b === 0) return u === 0 ? 1 : 0;
        const k = a + "," + b + "," + u; if (memo.has(k)) return memo.get(k);
        const v = f(a - 1, b, u - b) + f(a, b - 1, u); memo.set(k, v); return v;
      };
      const total = Math.exp(lchoose(N, n1));
      const lowU = Math.min(U, n1 * n2 - U);
      let cdf = 0; for (let u = 0; u <= Math.floor(lowU); u++) cdf += f(n1, n2, u);
      return { U, p: Math.min(1, 2 * cdf / total), exact: true };
    }
    const sigma = Math.sqrt(n1 * n2 / 12 * ((N + 1) - tieTerm / (N * (N - 1))));
    const z = (Math.abs(U - mu) - 0.5) / sigma;
    return { U, p: Math.min(1, 2 * (1 - pnorm(Math.max(0, z)))), exact: false };
  }
  const dnorm = (x, m = 0, s = 1) => Math.exp(-((x - m) ** 2) / (2 * s * s)) / (s * Math.sqrt(2 * Math.PI));
  const dt = (x, v) => Math.exp(lgamma((v + 1) / 2) - lgamma(v / 2)) / Math.sqrt(v * Math.PI) * Math.pow(1 + x * x / v, -(v + 1) / 2);
  const dchisq = (x, k) => x <= 0 ? 0 : Math.exp((k / 2 - 1) * Math.log(x) - x / 2 - (k / 2) * Math.log(2) - lgamma(k / 2));
  const lchoose = (n, k) => lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1);
  const dbinom = (k, n, p) => Math.exp(lchoose(n, k) + k * Math.log(p) + (n - k) * Math.log(1 - p));
  const dpois = (k, l) => Math.exp(k * Math.log(l) - l - lgamma(k + 1));
  const mean = (a) => a.reduce((s, x) => s + x, 0) / a.length;
  const sd = (a) => { const m = mean(a); return Math.sqrt(a.reduce((s, x) => s + (x - m) ** 2, 0) / (a.length - 1)); };
  const quant = (a, q) => { const s = [...a].sort((x, y) => x - y); const i = (s.length - 1) * q; const lo = Math.floor(i); return s[lo] + (s[Math.ceil(i)] - s[lo]) * (i - lo); };
  const fmtP = (p) => p < 0.001 ? "< .001" : p.toFixed(3).replace(/^0/, "");
  // p as a LaTeX relation: "p < .001" or "p = .023".
  const texP = (p) => { const f = fmtP(p); return f.startsWith("<") ? `p ${f}` : `p = ${f}`; };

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

  /* ================= Real data from the bundled Clinical Example ================= */
  const SCORE_B = [37.6, 44.47, 45.93, 41.35, 51.23, 43.7, 57.5, 46.42, 53.83, 47.13, 45.99, 43.63, 33.59, 38.65, 37.22, 39.87, 42.44, 47.12, 42.12, 45.71, 44.26, 36.47, 46.42, 28.68, 43.07, 37.12, 46.39, 31.37, 46.22, 20.54, 44.97, 48.42, 40.76, 45.38, 45.94, 46.36, 31.71, 36.24, 28.28, 39.58, 55.8, 50.31, 48.05, 43.4, 43.85, 37.62, 33.98, 55.25, 42.63, 48.16, 46.27, 31.55, 47.13, 39.63, 40.94, 36.86, 29.09];
  const SCORE_A = [22.67, 27.11, 39.14, 25.12, 25.21, 22.91, 34.8, 23.81, 29.31, 35.89, 20.77, 27.65, 23.35, 28.15, 30.97, 27.98, 27.76, 46.4, 26.23, 29.78, 26.32, 33.46, 21.22, 33, 33.02, 34.95, 39.6, 28.4, 32.58, 29.85, 22.96, 37.29, 24.99, 13.62, 32.62, 30.37, 26.61, 17.5, 37.38, 35.4, 36.41, 16.43, 30.49, 32.36, 21.01, 32.38, 32.69, 27.8, 29.87, 16.71, 33.92, 36.63, 21.62, 34.18, 36.6, 36.74, 39.07, 32.81, 30.37, 28.49, 36.5, 18.52, 30.54, 28.81, 41.81, 38.2, 23.11, 32.65, 36.62, 38.77, 17.94, 38.48, 39.61];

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
      ["analyze", "Analyze", "#4da3ff", "347 analyses and 28 preparation steps in 21 categories"],
      ["output", "Output", "#22c55e", "Results log with derivations, saved between sessions"],
    ]],
    ["Calculators", [
      ["power", "Power & Sample Size", "#f59e0b", "34 tests plus precision and pilot planners"],
      ["dist", "Distributions", "#0ea5e9", "26 distributions, CLT simulator, fitting"],
      ["meta", "Meta-Analysis", "#a855f7", "Forest and funnel plots, NMA, GRADE, RevMan import"],
    ]],
    ["Design", [
      ["trial", "Trial Design", "#fb7185", "Group-sequential, cluster, stepped-wedge, SEM power"],
      ["doe", "Design of Experiments", "#22d3ee", "Factorial to central composite run sheets"],
    ]],
    ["Reference", [
      ["finder", "Test finder", "#8b5cf6", "Describe your study, get ranked tests"],
      ["catalog", "Test Catalog", "#6366f1", "291 pages of formulas and decision rules"],
      ["glossary", "Glossary", "#f43f5e", "191 terms in 18 sections"],
      ["study", "Study designs", "#06b6d4", "Design wizard, bias tools, epi calculator"],
      ["modules", "Modules", "#a855f7", "Install add-on analyses as .zip modules"],
    ]],
    ["Reporting", [
      ["graph", "Graph Builder", "#f97316", "Over 50 chart types; PNG, SVG, JPEG, HTML, CSV"],
      ["explorer", "Graph Explorer", "#ec4899", "76 interactive teaching graphs"],
      ["pubtables", "Publication Tables", "#eab308", "Table 1 and regression tables for journals"],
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

  /* ================= App window ================= */
  const rail = $("#rail");
  GROUPS.forEach(([g, items], gi) => {
    if (gi) rail.insertAdjacentHTML("beforeend", '<span class="rail-sep" aria-hidden="true"></span>');
    for (const [id, label, c] of items) {
      const b = document.createElement("button");
      b.type = "button";
      b.dataset.page = id;
      b.style.setProperty("--c", c);
      b.setAttribute("aria-label", label);
      b.innerHTML = `<span class="ic">${svgIcon(id)}</span><span class="tip">${label}</span>`;
      b.addEventListener("click", () => { stopTour(); show(id); });
      rail.appendChild(b);
    }
  });

  const onShow = {};
  let current = null;
  function show(id) {
    if (id === current) return;
    current = id;
    const i = ORDER.findIndex((p) => p.id === id);
    const p = ORDER[i];
    $("#win-title").textContent = p.label;
    $("#win-count").textContent = `${p.group}, ${i + 1} of ${ORDER.length}`;
    $$("button", rail).forEach((b) => {
      if (b.dataset.page === id) {
        b.setAttribute("aria-current", "page");
        // Keep the active icon visible inside the rail without scrolling the page.
        const top = b.offsetTop - rail.clientHeight / 2 + b.clientHeight / 2;
        rail.scrollTo({ top, behavior: reduceMotion ? "auto" : "smooth" });
      } else b.removeAttribute("aria-current");
    });
    $$(".pane").forEach((el) => el.classList.toggle("on", el.dataset.pane === id));
    onShow[id]?.();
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
  $("#stage").addEventListener("input", stopTour);
  $("#stage").addEventListener("click", (e) => { if (e.target.closest("button")) stopTour(); });

  // Segmented controls: one active button per group.
  function seg(container, onChange) {
    $$(".seg-btn", container).forEach((b) => b.addEventListener("click", () => {
      $$(".seg-btn", container).forEach((x) => { x.classList.toggle("seg-on", x === b); x.setAttribute("aria-pressed", String(x === b)); });
      onChange(b.dataset.v);
    }));
    $$(".seg-btn", container).forEach((x) => x.setAttribute("aria-pressed", String(x.classList.contains("seg-on"))));
  }

  /* ---- Data ---- */
  const ROWS = [
    ["D", "F", "Clinic B", 49, 60.5, "Success", "Healthy", 15.38], ["B", "M", "Clinic A", 63, 37.6, "Fail", "Healthy", 9.25],
    ["D", "F", "Clinic C", 79, 68.06, "Success", "Healthy", 13.65], ["D", "F", "Clinic C", 64, 62.34, "Success", "Healthy", 18.24],
    ["A", "M", "Clinic B", 58, 22.67, "Fail", "Diseased", 29.84], ["D", "M", "Clinic B", 26, 81.59, "Success", "Healthy", 22.79],
    ["D", "F", "Clinic C", 34, 74.8, "Success", "Diseased", 29.07], ["B", "F", "Clinic C", 47, 44.47, "Success", "Healthy", 15.18],
    ["B", "F", "Clinic A", 77, 45.93, "Fail", "Diseased", 38.25], ["B", "M", "Clinic B", 53, 41.35, "Success", "Diseased", 26.6],
  ];
  $("#data-grid tbody").innerHTML = ROWS.map((r) =>
    `<tr>${r.map((v, i) => [3, 4, 7].includes(i) ? `<td class="num">${v.toFixed(2)}</td>` : `<td>${v}</td>`).join("")}</tr>`).join("");

  /* ---- Data Tables: live Welch t-test as you type ---- */
  const DT = [[4.1, 5.6], [3.9, 6.0], [4.4, 5.1], [4.0, 5.8]]; // the app's Column-table template
  $("#dt-grid tbody").innerHTML = DT.map((r, i) => `<tr><td class="muted">${i + 1}</td>${r.map((v, j) =>
    `<td><input type="number" step="0.1" value="${v}" aria-label="${j ? "Treated" : "Control"} row ${i + 1}"></td>`).join("")}</tr>`).join("");
  function dtCompute() {
    const cols = [[], []];
    $$("#dt-grid tbody tr").forEach((tr) => $$("input", tr).forEach((inp, j) => { const v = parseFloat(inp.value); if (Number.isFinite(v)) cols[j].push(v); }));
    const [x, y] = cols;
    if (x.length < 2 || y.length < 2) { $("#dt-out").innerHTML = '<p class="small">Enter at least two values per column.</p>'; return; }
    const n1 = x.length, n2 = y.length, mx = mean(x), my = mean(y);
    const sp2 = ((n1 - 1) * sd(x) ** 2 + (n2 - 1) * sd(y) ** 2) / (n1 + n2 - 2);
    const df = n1 + n2 - 2, se = Math.sqrt(sp2 * (1 / n1 + 1 / n2));
    const diff = my - mx, t = diff / se, p = sp2 > 0 ? pt2(t, df) : NaN, h = qt975(df) * se;
    const mw = mannWhitney(x, y);
    $("#dt-out").innerHTML = `
      <div class="kv"><span>Control, mean (SD), n</span><strong>${mx.toFixed(2)} (${sd(x).toFixed(2)}), ${n1}</strong></div>
      <div class="kv"><span>Treated, mean (SD), n</span><strong>${my.toFixed(2)} (${sd(y).toFixed(2)}), ${n2}</strong></div>
      <div class="kv"><span>Difference [95% CI]</span><strong>${diff.toFixed(2)} [${(diff - h).toFixed(2)}, ${(diff + h).toFixed(2)}]</strong></div>
      <div class="kv"><span>Student's \\(t(${df})\\), \\(p\\)</span><strong>${t.toFixed(2)}, ${fmtP(p)}</strong></div>
      <div class="kv"><span>Mann-Whitney \\(U\\), \\(p\\) (${mw.exact ? "exact" : "normal approx."})</span><strong>${mw.U.toFixed(1).replace(/\.0$/, "")}, ${fmtP(mw.p)}</strong></div>`;
  }
  $("#dt-grid").addEventListener("input", dtCompute);
  dtCompute();

  /* ---- 21 categories (counts as shown on the app's Analyze page) ---- */
  const CATS = [ // examples are real entries of each category (engine/catalog.py)
    ["Data Preparation", "#14b8a6", 29, "Filter, recode, compute, reshape and impute before analysis.", ["Filter Cases", "Recode Values", "Restructure: Wide → Long", "Multiple Imputation (new dataset)"]],
    ["Explore & Describe", "#22c55e", 14, "Summaries, distributions and relationships, before any test.", ["Summary Statistics", "Descriptives by Group", "Violin Plot", "Crosstabulation"]],
    ["Tabulation", "#0891b2", 17, "Frequency, contingency and summary tables.", ["Pivot Table", "2×2 Contingency Table", "Odds Ratio & Relative Risk", "Diagnostic Accuracy"]],
    ["Normality & Distribution", "#f59e0b", 9, "Normality, multivariate normality and sphericity checks.", ["Shapiro-Wilk Test", "Anderson-Darling Test", "Mardia's Test (Multivariate Normality)", "Mauchly's Test of Sphericity"]],
    ["Variance & Homogeneity", "#fb923c", 8, "Equal variances across groups, and constant variance of residuals.", ["Levene's Test", "Brown-Forsythe Test", "Bartlett's Test", "Breusch-Pagan Test"]],
    ["Independence & Collinearity", "#d97706", 13, "Autocorrelation, stationarity, specification and multicollinearity.", ["Durbin-Watson Test", "Ljung-Box Test", "Augmented Dickey-Fuller Test", "Variance Inflation Factor"]],
    ["Outliers & Influence", "#ef4444", 9, "Unusual observations, and points that drive a fitted model.", ["Cook's Distance", "Grubbs' Test", "Mahalanobis Distance", "Robust Outlier Detection (MCD)"]],
    ["Parametric", "#3b82f6", 20, "t-tests, the ANOVA family and multivariate comparisons of means.", ["Welch's t-test", "Repeated Measures ANOVA", "ANCOVA", "Equivalence Test (TOST)"]],
    ["Non-parametric", "#8b5cf6", 40, "Rank, permutation and bootstrap methods with weaker distributional assumptions.", ["Mann-Whitney U Test", "Kruskal-Wallis Test", "Friedman Test", "Brunner-Munzel Test"]],
    ["Categorical", "#2dd4bf", 20, "Proportions, contingency tables and paired categorical data.", ["Fisher's Exact Test", "McNemar's Test", "Cochran-Mantel-Haenszel Test", "Chi-Square Test of Independence"]],
    ["Association & Regression", "#10b981", 47, "Correlation measures and regression models for continuous, binary, count and ordinal outcomes.", ["Spearman Rank Correlation", "Multiple Linear Regression", "Logistic Regression", "Negative Binomial Regression"]],
    ["Reliability & Agreement", "#f43f5e", 17, "Agreement between raters or methods, and measurement error.", ["Intraclass Correlation Coefficient (ICC)", "Cohen's Kappa", "Bland-Altman Analysis", "Passing-Bablok Regression"]],
    ["Prediction & Accuracy", "#f97316", 12, "Discrimination, calibration and clinical usefulness of tests and models.", ["ROC Curve Analysis", "ROC Comparison (DeLong)", "Calibration Curve", "Decision Curve Analysis"]],
    ["Mixed Models", "#7c3aed", 14, "Repeated and clustered measurements.", ["Linear Mixed Model", "Generalized Linear Mixed Model", "Mixed Model for Repeated Measures", "Generalized Estimating Equations"]],
    ["Psychometrics", "#d946ef", 8, "Scale development, latent variables and item behaviour.", ["Exploratory Factor Analysis", "Confirmatory Factor Analysis", "Reliability (omega / alpha)", "Item Response Theory"]],
    ["Causal Inference", "#db2777", 6, "Effects from observational data, under stated assumptions.", ["Propensity-Score Matching", "Doubly-Robust AIPW", "Difference-in-Differences", "Causal DAG (adjustment sets)"]],
    ["Bayesian", "#a855f7", 11, "Bayes factors and posterior estimates.", ["Bayesian t-test", "Bayesian ANOVA", "Bayesian Linear Regression", "Bayesian Contingency Table"]],
    ["Reporting", "#eab308", 6, "Publication-ready summary tables.", ["Table 1 — Baseline Characteristics", "Regression Table", "Survival Summary Table"]],
    ["Dimension Reduction", "#0ea5e9", 5, "Fewer variables, groups of cases, or a classification rule.", ["PCA", "Cluster Analysis (K-Means)", "Hierarchical Clustering", "Linear Discriminant Analysis"]],
    ["Advanced / Specialized", "#6366f1", 46, "Survival analysis, time series and laboratory methods.", ["Kaplan-Meier Survival Analysis", "Cox Proportional Hazards Regression", "Fine-Gray Competing-Risks Regression", "ARIMA / SARIMA Forecast"]],
    ["Quality & SPC", "#84cc16", 24, "Control charts, capability and measurement-system analysis.", ["\\(\\bar{X}\\)-R Control Chart", "CUSUM Control Chart", "Gage R&R (Crossed ANOVA)", "Process Capability (Cp/Cpk/Pp/Ppk)"]],
  ];
  $("#wf-mini").innerHTML = CATS.map(([n, c, k], i) =>
    `<li style="--c:${c}"><span class="n">${i + 1}</span><span class="wf-name">${n}</span><span class="cnt">${k} tests</span></li>`).join("");

  const spectrum = $("#spectrum"), detail = $("#spectrum-detail");
  CATS.forEach(([name, c], i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.style.setProperty("--c", c);
    b.setAttribute("role", "listitem");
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
  function heroPower() {
    const d = +$("#h-d").value, pw = +$("#h-pw").value;
    $("#h-d-out").textContent = d.toFixed(2);
    $("#h-pw-out").textContent = pw.toFixed(2);
    const n = nT2(d, pw, 0.05);
    $("#h-n").textContent = n;
    curve($("#h-curve"), { W: 760, H: 190, nMax: Math.max(40, Math.ceil(n * 2 / 10) * 10), n, target: pw, powFn: (k) => powT2(k, d, 0.05), color: "#f59e0b" });
  }
  ["#h-d", "#h-pw"].forEach((s) => $(s).addEventListener("input", heroPower));
  heroPower();

  /* ---- Distributions (hero) ---- */
  function drawT() {
    const v = +$("#df-in").value;
    $("#df-out").textContent = v;
    const svg = $("#dist-plot"); svg.innerHTML = "";
    const W = 760, H = 250, B = 24, T = 10, xr = 4.5;
    const x = (z) => ((z + xr) / (2 * xr)) * W, y = (p) => T + (1 - p / 0.42) * (H - T - B);
    el("line", { x1: 0, x2: W, y1: y(0), y2: y(0), stroke: "rgba(255,255,255,.2)" }, svg);
    [-4, -2, 0, 2, 4].forEach((z) => el("text", { x: x(z), y: H - 6, "text-anchor": "middle" }, svg, z));
    const path = (f) => { let s = ""; for (let z = -xr; z <= xr + 1e-9; z += 0.05) s += `${s ? "L" : "M"}${x(z).toFixed(1)},${y(f(z)).toFixed(1)}`; return s; };
    for (const sg of [-1, 1]) {
      let s = `M${x(sg * 1.96)},${y(0)}`;
      for (let z = 1.96; z <= xr; z += 0.05) s += `L${x(sg * z).toFixed(1)},${y(dt(sg * z, v)).toFixed(1)}`;
      el("path", { d: s + `L${x(sg * xr)},${y(0)}Z`, fill: "rgba(14,165,233,.28)" }, svg);
    }
    el("path", { d: path((z) => dnorm(z)), fill: "none", stroke: "#a3a8b8", "stroke-width": 2, "stroke-dasharray": "5 4" }, svg);
    el("path", { d: path((z) => dt(z, v)), fill: "none", stroke: "#0ea5e9", "stroke-width": 2.5 }, svg);
    $("#tail-note").innerHTML = `Area beyond \\(\\pm 1.96\\): ${(pt2(1.96, v) * 100).toFixed(1)}% (normal: 5.0%)`;
  }
  $("#df-in").addEventListener("input", drawT);
  drawT();

  /* ---- Meta-analysis: the BCG trials (metafor's dat.bcg) ---- */
  const BCG = [ // author year, vaccinated TB+, TB-, control TB+, TB-
    ["Aronson 1948", 4, 119, 11, 128], ["Ferguson & Simes 1949", 6, 300, 29, 274], ["Rosenthal et al 1960", 3, 228, 11, 209],
    ["Hart & Sutherland 1977", 62, 13536, 248, 12619], ["Frimodt-Moller et al 1973", 33, 5036, 47, 5761], ["Stein & Aronson 1953", 180, 1361, 372, 1079],
    ["Vandiviere et al 1973", 8, 2537, 10, 619], ["TPT Madras 1980", 505, 87886, 499, 87892], ["Coetzee & Berjak 1968", 29, 7470, 45, 7232],
    ["Rosenthal et al 1961", 17, 1699, 65, 1600], ["Comstock et al 1974", 186, 50448, 141, 27197], ["Comstock & Webster 1969", 5, 2493, 3, 2338],
    ["Comstock et al 1976", 27, 16886, 29, 17825],
  ];
  (function forest() {
    const ys = BCG.map(([, a, b, c, d]) => Math.log((a / (a + b)) / (c / (c + d))));
    const vs = BCG.map(([, a, b, c, d]) => 1 / a - 1 / (a + b) + 1 / c - 1 / (c + d));
    const w = vs.map((v) => 1 / v), sw = w.reduce((s, x) => s + x, 0);
    const fe = ys.reduce((s, y, i) => s + w[i] * y, 0) / sw;
    const Q = ys.reduce((s, y, i) => s + w[i] * (y - fe) ** 2, 0), df = ys.length - 1;
    const tau2 = Math.max(0, (Q - df) / (sw - w.reduce((s, x) => s + x * x, 0) / sw));
    const wr = vs.map((v) => 1 / (v + tau2)), swr = wr.reduce((s, x) => s + x, 0);
    const re = ys.reduce((s, y, i) => s + wr[i] * y, 0) / swr, se = Math.sqrt(1 / swr);
    const I2 = Math.max(0, (Q - df) / Q) * 100;
    const svg = $("#forest");
    const rowH = 24, top = 14, xL = 200, xR = 470, lo = Math.log(0.05), hi = Math.log(4);
    const X = (v) => xL + ((Math.min(hi, Math.max(lo, v)) - lo) / (hi - lo)) * (xR - xL);
    const maxW = Math.max(...wr);
    BCG.forEach((s, i) => {
      const yy = top + i * rowH + 10, ci = 1.959964 * Math.sqrt(vs[i]);
      el("text", { x: 4, y: yy + 4 }, svg, s[0]);
      el("line", { x1: X(ys[i] - ci), x2: X(ys[i] + ci), y1: yy, y2: yy, stroke: "#cfd6ff", "stroke-width": 1.5 }, svg);
      const sz = 4 + 8 * Math.sqrt(wr[i] / maxW);
      el("rect", { x: X(ys[i]) - sz / 2, y: yy - sz / 2, width: sz, height: sz, fill: "#a855f7" }, svg);
      el("text", { x: xR + 14, y: yy + 4 }, svg, `${Math.exp(ys[i]).toFixed(2)} [${Math.exp(ys[i] - ci).toFixed(2)}, ${Math.exp(ys[i] + ci).toFixed(2)}]`);
    });
    const yP = top + BCG.length * rowH + 16, l = re - 1.959964 * se, u = re + 1.959964 * se;
    el("path", { d: `M${X(l)},${yP} L${X(re)},${yP - 8} L${X(u)},${yP} L${X(re)},${yP + 8}Z`, fill: "#f0abfc" }, svg);
    el("text", { x: 4, y: yP + 4, class: "strong" }, svg, "Random effects");
    el("text", { x: xR + 14, y: yP + 4, class: "strong" }, svg, `${Math.exp(re).toFixed(2)} [${Math.exp(l).toFixed(2)}, ${Math.exp(u).toFixed(2)}]`);
    el("line", { x1: X(0), x2: X(0), y1: 4, y2: yP + 16, stroke: "rgba(255,255,255,.35)" }, svg);
    const axY = yP + 30;
    el("line", { x1: xL, x2: xR, y1: axY - 10, y2: axY - 10, stroke: "rgba(255,255,255,.2)" }, svg);
    [0.1, 0.25, 0.5, 1, 2].forEach((v) => el("text", { x: X(Math.log(v)), y: axY + 4, "text-anchor": "middle" }, svg, v));
    el("text", { x: X(0) - 6, y: axY + 22, "text-anchor": "end" }, svg, "Favours vaccine");
    el("text", { x: X(0) + 6, y: axY + 22 }, svg, "Favours control");
    $("#het").innerHTML = `Heterogeneity: \\(\\tau^2 = ${tau2.toFixed(3)}\\), \\(I^2 = ${I2.toFixed(0)}\\%\\), \\(Q = ${Q.toFixed(1)}\\) on ${df} df`;
  })();

  /* ---- Trial design: group-sequential boundaries ---- */
  const GS_C = { obf: { 2: 1.977, 3: 2.004, 4: 2.024, 5: 2.040 }, pocock: { 2: 2.178, 3: 2.289, 4: 2.361, 5: 2.413 } };
  let gsFam = "obf";
  function drawGS() {
    const K = +$("#gs-k").value;
    $("#gs-k-out").textContent = K;
    const c = GS_C[gsFam][K];
    const zs = Array.from({ length: K }, (_, i) => (gsFam === "obf" ? c * Math.sqrt(K / (i + 1)) : c));
    const svg = $("#gs-plot"); svg.innerHTML = "";
    const W = 760, H = 260, L = 50, R = 30, T = 12, B = 30, zMax = 6;
    const x = (f) => L + f * (W - L - R), y = (z) => T + ((zMax - z) / (2 * zMax)) * (H - T - B);
    el("rect", { x: L, y: T, width: W - L - R, height: H - T - B, fill: "rgba(255,255,255,.02)" }, svg);
    el("line", { x1: L, x2: W - R, y1: y(0), y2: y(0), stroke: "rgba(255,255,255,.2)" }, svg);
    [-4, -2, 0, 2, 4].forEach((z) => el("text", { x: L - 8, y: y(z) + 4, "text-anchor": "end" }, svg, z));
    for (const sg of [1, -1]) {
      let d = "";
      zs.forEach((z, i) => { d += `${i ? "L" : "M"}${x((i + 1) / K)},${y(sg * Math.min(z, zMax))}`; });
      el("path", { d, fill: "none", stroke: "#fb7185", "stroke-width": 2.5 }, svg);
    }
    zs.forEach((z, i) => {
      const fx = x((i + 1) / K);
      for (const sg of [1, -1]) el("circle", { cx: fx, cy: y(sg * Math.min(z, zMax)), r: 5, fill: "#fff" }, svg);
      el("text", { x: fx, y: y(Math.min(z, zMax)) - 10, "text-anchor": "middle" }, svg, `±${z.toFixed(2)}`);
      el("text", { x: fx, y: H - 8, "text-anchor": "middle" }, svg, `${Math.round(((i + 1) / K) * 100)}% of information`);
    });
    el("text", { x: L + 6, y: y(5.3) }, svg, "Crossing: reject the null hypothesis, treatment better");
    el("text", { x: L + 6, y: y(-5.0) }, svg, "Crossing: reject the null hypothesis, treatment worse");
    el("text", { x: W - R, y: H - 8 + 0, "text-anchor": "end", class: "axis-note" }, svg, "");
    el("text", { x: 4, y: T + 10 }, svg, "z");
  }
  seg($("#gs-family"), (v) => { gsFam = v; drawGS(); });
  $("#gs-k").addEventListener("input", drawGS);
  drawGS();

  /* ---- DOE: 2^3 run sheet ---- */
  const DOE = Array.from({ length: 8 }, (_, i) => [i + 1, i & 1 ? 1 : -1, i & 2 ? 1 : -1, i & 4 ? 1 : -1]);
  function drawDOE(order) {
    $("#doe-grid tbody").innerHTML = order.map((r, i) =>
      `<tr><td>${i + 1}</td><td class="muted">${r[0]}</td>${r.slice(1).map((v) => `<td class="num lvl ${v > 0 ? "hi" : "lo"}">${v > 0 ? "+1" : "−1"}</td>`).join("")}</tr>`).join("");
  }
  $("#doe-shuffle").addEventListener("click", () => {
    const o = [...DOE];
    for (let i = o.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [o[i], o[j]] = [o[j], o[i]]; }
    drawDOE(o);
  });
  drawDOE(DOE);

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
  // Hero version.
  chipGroup($("#h-finder-chips"), FINDER.slice(0, 4).map((f) => f.q), (i) => {
    const f = FINDER[i];
    $("#h-finder-out").innerHTML = `<p class="small muted">${f.a.map(([k, v]) => `${k}: <strong>${v}</strong>`).join("; ")}</p>
      <ol class="ranked">${f.r.slice(0, 3).map((t) => `<li>${esc(t)}</li>`).join("")}</ol>`;
  });
  // Section version.
  const fq = $("#finder-q");
  fq.innerHTML = '<div class="chips" role="radiogroup" aria-label="Study scenario"></div><dl class="answers"></dl>';
  chipGroup($(".chips", fq), FINDER.map((f) => f.q), (i) => {
    const f = FINDER[i];
    $(".answers", fq).innerHTML = f.a.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join("");
    $("#finder-res").innerHTML = f.r.slice(0, 3).map((t, j) => `<li><span class="rank">${j + 1}</span>${esc(t)}${j === 0 ? '<span class="best">Best match</span>' : ""}</li>`).join("");
  });

  /* ---- Glossary ---- */
  const TERMS = [
    ["Mean", "Basic", "The sum of the values divided by how many there are.", "\\bar{x} = \\dfrac{\\sum x_i}{n}"],
    ["Median", "Basic", "The middle value once the data are sorted; half lie above it."],
    ["Standard Deviation (SD)", "Basic", "How spread out the values are around their mean.", "s = \\sqrt{\\dfrac{\\sum (x_i - \\bar{x})^2}{n - 1}}"],
    ["Standard Error (SE)", "Intermediate", "The standard deviation of an estimate across repeated samples. For a mean:", "\\mathrm{SE} = \\dfrac{s}{\\sqrt{n}}"],
    ["Forest Plot", "Advanced", "Each study's estimate and interval on one axis, with the pooled result below."],
  ];
  $("#terms").innerHTML = TERMS.map(([t, lvl, d, f]) => `<div class="term"><div><strong>${t}</strong><span class="lvl lvl-${lvl.toLowerCase()}">${lvl}</span></div><p>${d}</p>${f ? `<div class="eq">\\(${f}\\)</div>` : ""}</div>`).join("");

  /* ---- Graph Builder: real Outcome Score, groups A and B ---- */
  let gbType = "box";
  function drawGB() {
    const svg = $("#gb-plot"); svg.innerHTML = "";
    const W = 760, H = 290, L = 50, T = 14, B = 30, lo = 10, hi = 60;
    const y = (v) => T + ((hi - v) / (hi - lo)) * (H - T - B);
    [10, 20, 30, 40, 50, 60].forEach((v) => {
      el("line", { x1: L, x2: W - 20, y1: y(v), y2: y(v), stroke: "rgba(255,255,255,.07)" }, svg);
      el("text", { x: L - 8, y: y(v) + 4, "text-anchor": "end" }, svg, v);
    });
    const groups = [["A", SCORE_A, "#E45756", 260], ["B", SCORE_B, "#4C78A8", 520]];
    for (const [name, a, col, cx] of groups) {
      el("text", { x: cx, y: H - 8, "text-anchor": "middle" }, svg, `Group ${name} (n = ${a.length})`);
      if (gbType === "box") {
        const q1 = quant(a, 0.25), q2 = quant(a, 0.5), q3 = quant(a, 0.75), iqr = q3 - q1;
        const wl = Math.min(...a.filter((v) => v >= q1 - 1.5 * iqr)), wh = Math.max(...a.filter((v) => v <= q3 + 1.5 * iqr));
        el("line", { x1: cx, x2: cx, y1: y(wh), y2: y(wl), stroke: col, "stroke-width": 2 }, svg);
        el("rect", { x: cx - 50, y: y(q3), width: 100, height: y(q1) - y(q3), fill: col, "fill-opacity": 0.35, stroke: col, "stroke-width": 2, rx: 3 }, svg);
        el("line", { x1: cx - 50, x2: cx + 50, y1: y(q2), y2: y(q2), stroke: "#fff", "stroke-width": 2.5 }, svg);
        a.filter((v) => v < wl || v > wh).forEach((v) => el("circle", { cx, cy: y(v), r: 3.5, fill: "none", stroke: col, "stroke-width": 1.5 }, svg));
      } else if (gbType === "strip") {
        a.forEach((v, i) => el("circle", { cx: cx + (((i * 37) % 61) - 30) * 1.6, cy: y(v), r: 4, fill: col, "fill-opacity": 0.75 }, svg));
      } else {
        const m = mean(a), h = qt975(a.length - 1) * sd(a) / Math.sqrt(a.length);
        el("line", { x1: cx, x2: cx, y1: y(m + h), y2: y(m - h), stroke: col, "stroke-width": 2.5 }, svg);
        [m + h, m - h].forEach((v) => el("line", { x1: cx - 14, x2: cx + 14, y1: y(v), y2: y(v), stroke: col, "stroke-width": 2.5 }, svg));
        el("circle", { cx, cy: y(m), r: 7, fill: "#fff" }, svg);
        el("text", { x: cx + 22, y: y(m) + 4 }, svg, `${m.toFixed(2)} [${(m - h).toFixed(2)}, ${(m + h).toFixed(2)}]`);
      }
    }
  }
  seg($("#gb-type"), (v) => { gbType = v; drawGB(); });
  drawGB();

  /* ---- Graph Explorer: categories (real counts) + histogram ---- */
  $("#gx-cats").innerHTML = [["All", 76], ["Distribution", 15], ["Comparison", 13], ["Correlation", 6], ["Regression", 10], ["Diagnostic accuracy", 5], ["Agreement", 3], ["Multivariate", 6], ["Survival", 6], ["Meta-analysis", 5], ["Post-hoc", 7]]
    .map(([n, k], i) => `<span class="chip-static${i === 1 ? " on" : ""}">${n} (${k})</span>`).join("");
  function drawHist() {
    const bins = +$("#gx-bins").value;
    $("#gx-bins-out").textContent = bins;
    const all = SCORE_A, lo = 10, hi = 50, w = (hi - lo) / bins;
    const counts = Array(bins).fill(0);
    all.forEach((v) => counts[Math.min(bins - 1, Math.floor((v - lo) / w))]++);
    const svg = $("#gx-plot"); svg.innerHTML = "";
    const W = 760, H = 220, L = 34, B = 24, T = 8, cMax = Math.max(...counts);
    const x = (v) => L + ((v - lo) / (hi - lo)) * (W - L - 10), y = (c) => T + (1 - c / cMax) * (H - T - B);
    counts.forEach((c, i) => el("rect", { x: x(lo + i * w) + 1, y: y(c), width: Math.max(1, x(lo + w) - x(lo) - 2), height: y(0) - y(c), fill: "#ec4899", "fill-opacity": 0.75, rx: 2 }, svg));
    // Normal curve scaled to counts.
    const m = mean(all), s = sd(all);
    let d = ""; for (let v = lo; v <= hi; v += 0.5) d += `${d ? "L" : "M"}${x(v).toFixed(1)},${y(dnorm(v, m, s) * all.length * w).toFixed(1)}`;
    el("path", { d, fill: "none", stroke: "#fff", "stroke-width": 2 }, svg);
    [10, 20, 30, 40, 50].forEach((v) => el("text", { x: x(v), y: H - 6, "text-anchor": "middle" }, svg, v));
  }
  $("#gx-bins").addEventListener("input", drawHist);
  drawHist();

  /* ---- Publication Tables: real Table 1 by treatment group ---- */
  const T1 = { // computed from clinical_example
    n: [73, 57, 55, 55, 240],
    rows: [
      ["Age (years), mean (SD)", ["46.6 (18.4)", "46.3 (18.2)", "46.4 (19.1)", "52.6 (18.3)", "47.9 (18.6)"]],
      ["Female, n (%)", ["37 (50.7)", "22 (38.6)", "30 (54.5)", "34 (61.8)", "123 (51.3)"]],
      ["Systolic BP (mmHg), mean (SD)", ["122.9 (8.9)", "120.6 (11.1)", "122.0 (9.9)", "123.5 (10.0)", "122.3 (9.9)"]],
    ],
  };
  // No p-value column: CONSORT advises against significance tests of baseline differences between randomised groups.
  $("#pub-table").innerHTML = `<thead><tr><th>Characteristic</th>${["A", "B", "C", "D"].map((g, i) => `<th class="num">Group ${g}<br><span class="muted">n = ${T1.n[i]}</span></th>`).join("")}<th class="num">Overall<br><span class="muted">N = 240</span></th></tr></thead>
    <tbody>${T1.rows.map(([l, v]) => `<tr><td>${l}</td>${v.map((x) => `<td class="num">${x}</td>`).join("")}</tr>`).join("")}</tbody>`;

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
  let tabMode = "n";
  function drawTab() {
    const [a, b, c, d] = [52, 64, 19, 105];
    const cell = (v, row) => tabMode === "n" ? v : `${((v / row) * 100).toFixed(1)}%`;
    $("#tab-table").innerHTML = `<thead><tr><th></th><th class="num">Diseased</th><th class="num">Healthy</th><th class="num">Total</th></tr></thead><tbody>
      <tr><td>Exposed</td><td class="num">${cell(a, a + b)}</td><td class="num">${cell(b, a + b)}</td><td class="num">${tabMode === "n" ? a + b : "100%"}</td></tr>
      <tr><td>Unexposed</td><td class="num">${cell(c, c + d)}</td><td class="num">${cell(d, c + d)}</td><td class="num">${tabMode === "n" ? c + d : "100%"}</td></tr>
      <tr class="tot"><td>Total</td><td class="num">${a + c}</td><td class="num">${b + d}</td><td class="num">240</td></tr></tbody>`;
    const s = twoByTwo(a, b, c, d);
    $("#tab-stats").innerHTML = `Pearson \\(\\chi^2(1) = ${s.chi.toFixed(2)}\\), \\(${texP(s.p)}\\) &nbsp; Odds ratio ${s.or.toFixed(2)} [95% CI ${s.orL.toFixed(2)}, ${s.orU.toFixed(2)}] &nbsp; Risk ratio ${s.rr.toFixed(2)} [95% CI ${s.rrL.toFixed(2)}, ${s.rrU.toFixed(2)}]`;
  }
  seg($("#tab-mode"), (v) => { tabMode = v; drawTab(); });
  drawTab();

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
  const RUNLOG = {
    py: `<span class="ok">Finished</span> Welch's t-test added to Output: \\(B - A = 11.76\\) (95% CI 8.61 to 14.92), \\(t(71.6) = 7.43\\), \\(p < .001\\). Saved <code>clinical_40plus</code> (77 rows).`,
    r: `<span class="ok">Finished</span> Table added to Output: difference 11.76, CI 8.61 to 14.92, \\(t = 7.43\\), \\(\\text{df} = 71.6\\), \\(p < 0.001\\). Saved <code>clinical_40plus</code> (77 rows).`,
  };
  $("#h-code").innerHTML = `<code>${CODE.py}</code>`;
  $("#code").innerHTML = `<code>${CODE.py}</code>`;
  $("#h-runlog").innerHTML = RUNLOG.py;
  seg($("#h-lang"), (v) => { $("#h-code").innerHTML = `<code>${CODE[v]}</code>`; $("#h-runlog").innerHTML = RUNLOG[v]; });
  seg($("#lang"), (v) => { $("#code").innerHTML = `<code>${CODE[v]}</code>`; });

  /* ---- Pipelines (the "Descriptive report" preset) ---- */
  const PL = [["Analysis", "Summary"], ["Analysis", "Normality (Sepal.Length)"], ["Script", "Table"]];
  function drawPL(doneUpTo = -1, running = -1) {
    $("#pl-steps").innerHTML = PL.map(([k, n], i) =>
      `<li class="${i <= doneUpTo ? "done" : ""}${i === running ? " running" : ""}"><span class="kind">${k}</span><strong>${n}</strong><span class="st">${i <= doneUpTo ? "done" : i === running ? "running…" : "queued"}</span></li>`).join("");
  }
  let plTimer = null;
  function runPL() {
    clearTimeout(plTimer);
    let i = 0;
    const step = () => { drawPL(i - 1, i); if (i < PL.length) { i++; plTimer = setTimeout(step, reduceMotion ? 0 : 700); } else drawPL(PL.length - 1); };
    step();
  }
  $("#pl-run").addEventListener("click", runPL);
  drawPL();
  onShow.pipelines = () => { drawPL(); setTimeout(runPL, 500); };

  /* ---- Run history (rows as they appear in the app) ---- */
  $("#hist").innerHTML = `<thead><tr><th>Time</th><th>Kind</th><th>Run</th><th>Dataset</th><th>Status</th><th></th></tr></thead><tbody>${[
    ["9:25 PM", "Analysis", "Mann-Whitney U Test", "my_table", "done"],
    ["9:25 PM", "Analysis", "Student's t-test (Independent)", "my_table", "done"],
    ["9:25 PM", "Analysis", "Descriptives by Group", "my_table", "done"],
    ["11:40 PM", "Script", "Script · 1.13 s", "iris", "done"],
    ["11:39 PM", "Script", "Script · 1.15 s", "reference_interval_alt", "error"],
  ].map(([t, k, r, d, s]) => `<tr><td class="muted">${t}</td><td><span class="kind">${k}</span></td><td>${r}</td><td>${d}</td><td class="${s === "error" ? "err" : "okc"}">${s}</td><td class="small muted">Replay · Code · Recipe</td></tr>`).join("")}</tbody>`;

  /* ---- Scheduler countdown ---- */
  let left = 3599;
  setInterval(() => { left = left > 0 ? left - 1 : 3599; $("#sched-next").textContent = `${String(Math.floor(left / 60)).padStart(2, "0")}:${String(left % 60).padStart(2, "0")}`; }, 1000);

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
      ? `<label class="slider">Proportion, group 1 (\\(p_1\\)) <output id="e1-out">0.30</output><input type="range" id="e1" min="0.05" max="0.95" step="0.01" value="0.30"></label>
         <label class="slider">Proportion, group 2 (\\(p_2\\)) <output id="e2-out">0.50</output><input type="range" id="e2" min="0.05" max="0.95" step="0.01" value="0.50"></label>`
      : `<label class="slider">${cfg.label} <output id="e1-out">${cfg.v.toFixed(2)}</output><input type="range" id="e1" min="${cfg.min}" max="${cfg.max}" step="${cfg.step}" value="${cfg.v}"></label>`;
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
      if (Math.abs(e[0] - e[1]) < 0.01) { $("#n-out").textContent = "—"; $("#n-total").textContent = "The two proportions must differ."; $("#power-curve").innerHTML = ""; return; }
    }
    const n = cfg.n(e, pw, a);
    $("#n-out").textContent = n.toLocaleString();
    $("#n-unit").textContent = cfg.unit;
    $("#n-total").textContent = cfg.groups === 2 ? `${(2 * n).toLocaleString()} in total` : " ";
    curve($("#power-curve"), { W: 640, H: 220, nMax: Math.max(40, Math.ceil(n * 2 / 10) * 10), n, target: pw, powFn: (k) => cfg.pow(k, e, a), color: "#f59e0b" });
  }
  $("#pw-test").addEventListener("change", (ev) => { pwKey = ev.target.value; buildEffect(); drawPower(); });
  ["#pw-in", "#a-in"].forEach((s) => $(s).addEventListener("input", drawPower));
  buildEffect();
  drawPower();

  const CALCS = ["One-Sample t-Test", "Independent Two-Sample t-Test", "Paired-Samples t-Test", "One-Sample Proportion Test", "Two-Sample Proportion Test",
    "One-Way ANOVA", "Correlation (Pearson \\(r\\))", "Multiple Regression (\\(R^2\\))", "Logistic Regression (OR)|Approx.", "Chi-Square Goodness-of-Fit",
    "Mann-Whitney U Test", "Log-Rank Test (Survival)", "Cox Proportional Hazards", "Equivalence / TOST", "Repeated-Measures ANOVA|Approx.",
    "Two-Way ANOVA", "ROC / AUC Analysis", "ROC: Compare Two AUCs", "Acceptance Sampling Plan (AQL / LTPD)", "Cohen's Kappa (Agreement)|Approx.",
    "Cluster Randomised Trial|Approx.", "Sample Size for Precision (CI Width)|Heuristic", "Pilot / Feasibility Study|Heuristic", "Wilcoxon Signed-Rank Test",
    "Kruskal-Wallis Test", "Friedman Test|Approx.", "McNemar's Test", "Fisher's Exact Test|Exact option", "MANOVA|Approx.", "Binomial Exact Test",
    "Simulation-based Power (Monte Carlo)|Heuristic", "Non-Inferiority Test", "Mixed ANOVA (Between × Within)", "Polynomial Regression",
    "Parametric Survival Model", "General Permutation Test"];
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
      <p style="margin:18px 0 0">${c.rerun ? '<span class="runbtn">Run recommended test</span>' : '<span class="muted small">Advice only: run the suggested model from Analyze.</span>'}</p>`;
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
  (function heroEpi() {
    const s = twoByTwo(52, 64, 19, 105);
    $("#h-epi").innerHTML = `
      <div><dt>Risk, exposed (52 / 116)</dt><dd>${(s.r1 * 100).toFixed(1)}%</dd></div>
      <div><dt>Risk, unexposed (19 / 124)</dt><dd>${(s.r0 * 100).toFixed(1)}%</dd></div>
      <div><dt>Risk ratio [95% CI]</dt><dd>${s.rr.toFixed(2)} [${s.rrL.toFixed(2)}, ${s.rrU.toFixed(2)}]</dd></div>
      <div><dt>Odds ratio [95% CI]</dt><dd>${s.or.toFixed(2)} [${s.orL.toFixed(2)}, ${s.orU.toFixed(2)}]</dd></div>
      <div><dt>Risk difference [95% CI]</dt><dd>${(s.rd * 100).toFixed(1)}% [${(s.rdL * 100).toFixed(1)}, ${(s.rdU * 100).toFixed(1)}]</dd></div>`;
  })();
  $$(".epi input").forEach((i) => i.addEventListener("input", drawEpi));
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
  let dlKey = "normal";
  $("#dl-pick").innerHTML = Object.entries(DL).map(([k, d], i) => `<button type="button" class="seg-btn${i === 0 ? " seg-on" : ""}" data-v="${k}">${d.name}</button>`).join("");
  seg($("#dl-pick"), (v) => { dlKey = v; buildDL(); });
  function buildDL() {
    $("#dl-params").innerHTML = DL[dlKey].params.map(([n, mn, mx, st, v], i) =>
      `<label class="slider">\\(${n}\\) <output id="dlp${i}-out">${v}</output><input type="range" id="dlp${i}" min="${mn}" max="${mx}" step="${st}" value="${v}"></label>`).join("");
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

  /* ================= Rail tooltip (outside the scrolling rail, so it isn't clipped) ================= */
  const tip = document.createElement("span");
  tip.className = "rail-tip";
  tip.setAttribute("aria-hidden", "true");
  $(".win-body").appendChild(tip);
  const showTip = (b) => {
    const r = b.getBoundingClientRect(), base = $(".win-body").getBoundingClientRect();
    tip.textContent = b.getAttribute("aria-label");
    tip.style.top = `${r.top - base.top + r.height / 2}px`;
    tip.classList.add("on");
  };
  $$("button", rail).forEach((b) => {
    b.addEventListener("mouseenter", () => showTip(b));
    b.addEventListener("focus", () => showTip(b));
    b.addEventListener("mouseleave", () => tip.classList.remove("on"));
    b.addEventListener("blur", () => tip.classList.remove("on"));
  });
  rail.addEventListener("scroll", () => tip.classList.remove("on"));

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
