<script lang="ts">
  import RichText from "./RichText.svelte";

  const TEST_GROUPS = [
    {
      label: "--- One-sample tests ---",
      disabled: true,
      tests: [] as string[],
    },
    {
      label: "One-sample tests",
      tests: [
        "One-sample t-test",
        "One-sample z-test",
        "One-sample Proportion Test (Binomial Test)",
        "Binomial Test (Exact)",
        "One-sample Wilcoxon Signed-Rank Test",
        "Chi-Square Goodness-of-Fit Test",
        "Multinomial Test",
      ],
    },
    {
      label: "--- Two-sample (independent) ---",
      disabled: true,
      tests: [] as string[],
    },
    {
      label: "Two-sample (independent)",
      tests: [
        "Student's t-test (Independent)",
        "Welch's t-test (Independent, Unequal Variances)",
        "Yuen's Trimmed t-test",
      ],
    },
    {
      label: "--- Two-sample (paired/dependent) ---",
      disabled: true,
      tests: [] as string[],
    },
    {
      label: "Two-sample (paired/dependent)",
      tests: ["Paired t-test", "Sign Test (Paired)", "Wilcoxon Signed-Rank Test"],
    },
  ];

  const ALL_TESTS = TEST_GROUPS.flatMap((g) => g.tests);

  let testChoice = $state(ALL_TESTS[0]);
  let loading = $state(false);
  let error = $state("");
  let steps = $state<any[]>([]);
  let summary = $state<{ columns: string[]; data: (string | number)[][] } | null>(null);
  let summaryCsv = $state("");
  let summaryCsvFilename = $state("results.csv");

  // --- Input state for all tests ---
  let ttestInputMode = $state<"summary" | "raw">("summary");
  let ttestXbar = $state(52);
  let ttestMu0 = $state(50);
  let ttestS = $state(8);
  let ttestN = $state(25);
  let ttestRaw = $state("45, 52, 48, 55, 50, 53, 49, 51, 54, 47, 56, 46, 50, 52, 48, 53, 51, 49, 55, 50");
  let ttestMu0Raw = $state(50);

  let ztestXbar = $state(52);
  let ztestMu0 = $state(50);
  let ztestSigma = $state(10);
  let ztestN = $state(30);

  let propN = $state(30);
  let propK = $state(18);
  let propP0 = $state(0.5);

  let binomN = $state(20);
  let binomK = $state(15);
  let binomP0 = $state(0.5);

  let wilcoxRaw = $state("23, 19, 25, 21, 28, 18, 22, 20, 27, 24");
  let wilcoxTheta0 = $state(20);

  let gofNCats = $state(4);
  let gofLabels = $state("Type A, Type B, Type C, Type D");
  let gofObs = $state("25, 30, 20, 25");
  let gofExp = $state("0.25, 0.25, 0.25, 0.25");

  let multiNCats = $state(3);
  let multiLabels = $state("AA, Aa, aa");
  let multiObs = $state("8, 10, 2");
  let multiExp = $state("0.25, 0.50, 0.25");

  let sttInputMode = $state<"summary" | "raw">("summary");
  let sttN1 = $state(12);
  let sttM1 = $state(85);
  let sttS1 = $state(8);
  let sttN2 = $state(12);
  let sttM2 = $state(75);
  let sttS2 = $state(9);
  let sttRaw1 = $state("78, 92, 83, 76, 88, 84, 90, 79, 85, 81, 87, 82");
  let sttRaw2 = $state("65, 72, 68, 78, 80, 71, 74, 69, 77, 73, 70, 66");

  let welchInputMode = $state<"summary" | "raw">("summary");
  let welchN1 = $state(10);
  let welchM1 = $state(88);
  let welchS1 = $state(5);
  let welchN2 = $state(15);
  let welchM2 = $state(78);
  let welchS2 = $state(12);
  let welchRaw1 = $state("85, 92, 88, 90, 84, 91, 86, 89, 83, 87");
  let welchRaw2 = $state("65, 82, 72, 78, 95, 70, 74, 68, 80, 85, 79, 76, 71, 77, 69");

  let yuenGamma = $state(0.1);
  let yuenRaw1 = $state("23, 45, 38, 42, 36, 41, 155, 39, 44, 37, 40, 43");
  let yuenRaw2 = $state("30, 28, 25, 35, 22, 32, 27, 29, 31, 26, 33, 160");

  let pttInputMode = $state<"summary" | "raw">("summary");
  let pttDbar = $state(4.5);
  let pttSd = $state(6);
  let pttN = $state(15);
  let pttBefore = $state("78, 82, 75, 80, 77, 85, 79, 74, 81, 76, 83, 73, 84, 72, 78");
  let pttAfter = $state("85, 88, 80, 86, 82, 90, 84, 78, 87, 81, 89, 79, 91, 77, 83");

  let psignBefore = $state("23, 19, 25, 21, 28, 18, 22, 20, 27, 24, 29, 26");
  let psignAfter = $state("30, 22, 28, 25, 31, 20, 24, 19, 29, 27, 33, 30");

  let wilsignBefore = $state("23, 19, 25, 21, 28, 18, 22, 20, 27, 24");
  let wilsignAfter = $state("30, 22, 28, 25, 31, 20, 24, 19, 29, 27");

  // --- Helpers ---
  function parseNums(s: string): number[] {
    return s
      .split(",")
      .map((x) => parseFloat(x.trim()))
      .filter((x) => !isNaN(x));
  }

  function fmt(v: number, d = 4): string {
    return v.toFixed(d);
  }

  function fmt6(v: number): string {
    return v.toFixed(6);
  }

  function f(v: number, d = 3): string {
    return v.toFixed(d);
  }

  function toCsv(columns: string[], data: (string | number)[][]): string {
    const escape = (c: string | number) => {
      const s = String(c);
      return s.includes(",") || s.includes('"') || s.includes("\n")
        ? `"${s.replace(/"/g, '""')}"`
        : s;
    };
    return [columns.join(","), ...data.map((r) => r.map(escape).join(","))].join("\n");
  }

  function downloadCsv(csv: string, filename: string) {
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  }

  function effectSizeLabel(d: number): string {
    const a = Math.abs(d);
    if (a < 0.2) return "negligible";
    if (a < 0.5) return "small";
    if (a < 0.8) return "medium";
    return "large";
  }

  function rankdata(arr: number[]): number[] {
    const indexed = arr.map((v, i) => ({ v, i }));
    indexed.sort((a, b) => a.v - b.v);
    const ranks = new Array(arr.length);
    let i = 0;
    while (i < indexed.length) {
      let j = i;
      while (j < indexed.length && indexed[j].v === indexed[i].v) j++;
      const avgRank = (i + j + 1) / 2;
      for (let k = i; k < j; k++) ranks[indexed[k].i] = avgRank;
      i = j;
    }
    return ranks;
  }

  function comb(n: number, k: number): number {
    if (k < 0 || k > n) return 0;
    if (k === 0 || k === n) return 1;
    let result = 1;
    for (let i = 0; i < Math.min(k, n - k); i++) {
      result = (result * (n - i)) / (i + 1);
    }
    return result;
  }

  // Normal CDF using error function approximation
  function normalCDF(x: number): number {
    const a1 = 0.254829592;
    const a2 = -0.284496736;
    const a3 = 1.421413741;
    const a4 = -1.453152027;
    const a5 = 1.061405429;
    const p = 0.3275911;
    const sign = x < 0 ? -1 : 1;
    x = Math.abs(x) / Math.SQRT2;
    const t = 1 / (1 + p * x);
    const y = 1 - ((((a5 * t + a4) * t + a3) * t + a2) * t + a1) * t * Math.exp(-x * x);
    return 0.5 * (1 + sign * y);
  }

  function normalInvCDF(p: number): number {
    // Rational approximation for inverse normal
    if (p <= 0) return -Infinity;
    if (p >= 1) return Infinity;
    if (p < 0.5) return -normalInvCDF(1 - p);
    const a = [
      -3.969683028665376e1, 2.209460984245205e2, -2.759285104469687e2,
      1.38357751867269e2, -3.066479806614716e1, 2.506628277459239e0,
    ];
    const b = [
      -5.447609879822406e1, 1.615858368580409e2, -1.556989798598866e2,
      6.680131188771972e1, -1.328068155288572e1,
    ];
    const c = [
      -7.784894002430293e-3, -3.223964580411365e-1, -2.400758277161838e0,
      -2.549732539343734e0, 4.374664141464968e0, 2.938163982698783e0,
    ];
    const d = [
      7.784695709041462e-3, 3.224671290700398e-1, 2.445134137142996e0,
      3.754408661907416e0,
    ];
    const pLow = 0.02425;
    const pHigh = 1 - pLow;
    let q: number;
    let r: number;
    if (p < pLow) {
      q = Math.sqrt(-2 * Math.log(p));
      return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) /
        ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1);
    } else if (p <= pHigh) {
      q = p - 0.5;
      r = q * q;
      return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q /
        (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1);
    } else {
      q = Math.sqrt(-2 * Math.log(1 - p));
      return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) /
        ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1);
    }
  }

  // Regularized incomplete beta function (for t, F, chi2, binomial CDFs)
  function regIncBeta(a: number, b: number, x: number): number {
    if (x <= 0) return 0;
    if (x >= 1) return 1;
    const lnBeta = gammaln(a) + gammaln(b) - gammaln(a + b);
    const front = Math.exp(Math.log(x) * a + Math.log(1 - x) * b - lnBeta) / a;
    // Continued fraction (Lentz's method)
    let f = 1, c = 1, d = 0;
    for (let i = 0; i <= 200; i++) {
      let m = Math.floor(i / 2);
      let num: number;
      if (i === 0) {
        num = 1;
      } else if (i % 2 === 0) {
        num = (m * (b - m) * x) / ((a + 2 * m - 1) * (a + 2 * m));
      } else {
        num = -((a + m) * (a + b + m) * x) / ((a + 2 * m) * (a + 2 * m + 1));
      }
      d = 1 + num * d;
      if (Math.abs(d) < 1e-30) d = 1e-30;
      d = 1 / d;
      c = 1 + num / c;
      if (Math.abs(c) < 1e-30) c = 1e-30;
      f *= c * d;
      if (Math.abs(c * d - 1) < 1e-10) break;
    }
    return front * (f - 1);
  }

  function regIncGamma(a: number, x: number): number {
    if (x <= 0) return 0;
    if (x < a + 1) {
      // Series representation
      let sum = 1 / a;
      let term = 1 / a;
      for (let n = 1; n < 200; n++) {
        term *= x / (a + n);
        sum += term;
        if (Math.abs(term) < 1e-12) break;
      }
      return sum * Math.exp(-x + a * Math.log(x) - gammaln(a));
    } else {
      // Continued fraction
      let f = 1, b = x + 1 - a, c = 1e30, d = 1 / b;
      f = d;
      for (let i = 1; i < 200; i++) {
        const an = -i * (i - a);
        b += 2;
        d = an * d + b;
        if (Math.abs(d) < 1e-30) d = 1e-30;
        c = b + an / c;
        if (Math.abs(c) < 1e-30) c = 1e-30;
        d = 1 / d;
        const delta = d * c;
        f *= delta;
        if (Math.abs(delta - 1) < 1e-10) break;
      }
      return 1 - f * Math.exp(-x + a * Math.log(x) - gammaln(a));
    }
  }

  function chi2CDF(x: number, df: number): number {
    if (x <= 0) return 0;
    return regIncGamma(df / 2, x / 2);
  }

  function chi2PPF(p: number, df: number): number {
    // Bisection method
    let lo = 0;
    let hi = df * 5 + 20;
    while (hi - lo > 1e-8) {
      const mid = (lo + hi) / 2;
      if (chi2CDF(mid, df) < p) lo = mid;
      else hi = mid;
    }
    return (lo + hi) / 2;
  }

  function tCDF(t: number, df: number): number {
    const x = df / (df + t * t);
    const p = 0.5 * regIncBeta(df / 2, 0.5, x);
    return t >= 0 ? 1 - p : p;
  }

  function tPPF(p: number, df: number): number {
    // Bisection
    let lo = -15;
    let hi = 15;
    while (hi - lo > 1e-8) {
      const mid = (lo + hi) / 2;
      if (tCDF(mid, df) < p) lo = mid;
      else hi = mid;
    }
    return (lo + hi) / 2;
  }

  function binomCDF(k: number, n: number, p: number): number {
    if (k < 0) return 0;
    if (k >= n) return 1;
    // Regularized incomplete beta
    return k >= n * p
      ? 1 - regIncBeta(k + 1, n - k, p)
      : regIncBeta(n - k, k + 1, 1 - p);
  }

  function gammaln(x: number): number {
    const cof = [
      76.18009172947146, -86.50532032941677, 24.01409824083091,
      -1.231739572450155, 0.1208650973866179e-2, -0.5395239384953e-5,
    ];
    let y = x;
    let tmp = x + 5.5;
    tmp -= (x + 0.5) * Math.log(tmp);
    let ser = 1.000000000190015;
    for (let j = 0; j < 6; j++) ser += cof[j] / ++y;
    return -tmp + Math.log((2.5066282746310005 * ser) / x);
  }

  // --- Computation for each test ---
  async function compute() {
    loading = true;
    error = "";
    steps = [];
    summary = null;
    summaryCsv = "";

    try {
      await new Promise((r) => setTimeout(r, 30));

      if (testChoice === "One-sample t-test") computeTtest();
      else if (testChoice === "One-sample z-test") computeZtest();
      else if (testChoice === "One-sample Proportion Test (Binomial Test)") computeProportion();
      else if (testChoice === "Binomial Test (Exact)") computeBinomialExact();
      else if (testChoice === "One-sample Wilcoxon Signed-Rank Test") computeWilcoxon();
      else if (testChoice === "Chi-Square Goodness-of-Fit Test") computeChiSquareGOF();
      else if (testChoice === "Multinomial Test") computeMultinomial();
      else if (testChoice === "Student's t-test (Independent)") computeStudentsTtest();
      else if (testChoice === "Welch's t-test (Independent, Unequal Variances)") computeWelchTtest();
      else if (testChoice === "Yuen's Trimmed t-test") computeYuenTtest();
      else if (testChoice === "Paired t-test") computePairedTtest();
      else if (testChoice === "Sign Test (Paired)") computeSignTest();
      else if (testChoice === "Wilcoxon Signed-Rank Test") computeWilcoxonPaired();
    } catch (e) {
      error = String(e);
    } finally {
      loading = false;
    }
  }

  function computeTtest() {
    let xbar: number, mu0: number, s: number, n: number;
    if (ttestInputMode === "summary") {
      xbar = ttestXbar;
      mu0 = ttestMu0;
      s = ttestS;
      n = ttestN;
    } else {
      const vals = parseNums(ttestRaw);
      if (vals.length < 2) { error = "Invalid input."; return; }
      n = vals.length;
      xbar = vals.reduce((a, b) => a + b, 0) / n;
      s = Math.sqrt(vals.reduce((a, b) => a + (b - xbar) ** 2, 0) / (n - 1));
      mu0 = ttestMu0Raw;
    }
    const df = n - 1;
    const se = s / Math.sqrt(n);
    const t_stat = (xbar - mu0) / se;
    const p_value = 2 * (1 - tCDF(Math.abs(t_stat), df));
    const cohens_d = (xbar - mu0) / s;
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$H_0: \\mu = ${mu0} \\quad \\text{vs} \\quad H_1: \\mu \\neq ${mu0}$` },
      { num: 2, title: "Compute the standard error of the mean", formula: `$SE = \\frac{s}{\\sqrt{n}} = \\frac{${f(s)}}{\\sqrt{${n}}} = ${fmt(se)}` },
      { num: 3, title: "Calculate the test statistic", formula: `$t = \\frac{\\bar{x} - \\mu_0}{SE} = \\frac{${f(xbar)} - (${f(mu0)})}{${fmt(se)}} = ${fmt(t_stat)}` },
      { num: 4, title: "Determine the degrees of freedom", formula: `$df = n - 1 = ${n} - 1 = ${df}` },
      { num: 5, title: "Find the p-value", formula: `$p = 2 \\times P(T_{${df}} > |${fmt(t_stat)}|) = ${fmt6(p_value)}` },
      {
        num: 6, title: "Decision",
        formula: p_value < alpha
          ? `$\\text{Since p = }${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. There is sufficient evidence that the population mean differs from ${mu0}.`
          : `$\\text{Since p = }${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. There is insufficient evidence that the population mean differs from ${mu0}.`,
      },
      {
        num: 7, title: "Effect size (Cohen's d)",
        formula: `$d = \\frac{\\bar{x} - \\mu_0}{s} = \\frac{${f(xbar)} - ${f(mu0)}}{${f(s)}} = ${fmt(cohens_d)}$`,
      },
      { num: 7, title: "Effect size interpretation", formula: `$\\text{Cohen's } d = ${fmt(cohens_d)} \\text{ — this is a } ${effectSizeLabel(cohens_d)} \\text{ effect size.}$` },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["Sample mean", f(xbar)],
      ["Reference mean", f(mu0)],
      ["Sample SD", f(s)],
      ["n", n],
      ["SE", fmt(se)],
      ["t", fmt(t_stat)],
      ["df", df],
      ["p-value", fmt6(p_value)],
      ["Cohen's d", fmt(cohens_d)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "ttest_results.csv";
  }

  function computeZtest() {
    const xbar = ztestXbar;
    const mu0 = ztestMu0;
    const sigma = ztestSigma;
    const n = ztestN;
    const se = sigma / Math.sqrt(n);
    const z_stat = (xbar - mu0) / se;
    const p_value = 2 * (1 - normalCDF(Math.abs(z_stat)));
    const z_crit = normalInvCDF(0.975);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$H_0: \\mu = ${mu0} \\quad \\text{vs} \\quad H_1: \\mu \\neq ${mu0}$` },
      { num: 2, title: "Compute the standard error", formula: `$SE = \\frac{\\sigma}{\\sqrt{n}} = \\frac{${f(sigma)}}{\\sqrt{${n}}} = ${fmt(se)}` },
      { num: 3, title: "Calculate the z-statistic", formula: `$z = \\frac{\\bar{x} - \\mu_0}{SE} = \\frac{${f(xbar)} - ${f(mu0)}}{${fmt(se)}} = ${fmt(z_stat)}` },
      { num: 4, title: "Find the p-value", formula: `$p = 2 \\times P(Z > |${fmt(z_stat)}|) = ${fmt6(p_value)}` },
      {
        num: 5, title: "Decision",
        formula: `$\\text{Critical value (two-tailed, }\\alpha = ${alpha}):  z_{critical} = \\pm${fmt(z_crit)}$`,
      },
      {
        num: 5, title: "Decision (continued)",
        formula: Math.abs(z_stat) > z_crit
          ? `$|z| = ${fmt(Math.abs(z_stat))} > ${fmt(z_crit)} \\rightarrow \\text{reject } H_0.$`
          : `$|z| = ${fmt(Math.abs(z_stat))} \\leq ${fmt(z_crit)} \\rightarrow \\text{fail to reject } H_0.$`,
      },
      {
        num: 5, title: "Conclusion",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. There is sufficient evidence that the population mean differs from ${mu0}.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. There is insufficient evidence that the population mean differs from ${mu0}.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["Sample mean", f(xbar)],
      ["Population mean", f(mu0)],
      ["Population SD", f(sigma)],
      ["n", n],
      ["SE", fmt(se)],
      ["z", fmt(z_stat)],
      ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "ztest_results.csv";
  }

  function computeProportion() {
    const n = propN;
    const k = propK;
    const p0 = propP0;
    const p_hat = k / n;
    const se = Math.sqrt((p0 * (1 - p0)) / n);
    const z_stat = (p_hat - p0) / se;
    const p_value = 2 * (1 - normalCDF(Math.abs(z_stat)));
    const alpha = 0.05;
    const np0 = n * p0;
    const nq0 = n * (1 - p0);

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$H_0: p = ${p0} \\quad \\text{vs} \\quad H_1: p \\neq ${p0}$` },
      { num: 2, title: "Compute the sample proportion", formula: `$\\hat{p} = \\frac{k}{n} = \\frac{${k}}{${n}} = ${fmt(p_hat)}` },
      { num: 3, title: "Check the normality assumption", formula: `$n \\times p_0 = ${n} \\times ${f(p0, 3)} = ${f(np0, 2)}$` },
      { num: 3, title: "Normality (continued)", formula: `$n \\times (1 - p_0) = ${n} \\times ${f(1 - p0, 3)} = ${f(nq0, 2)}$` },
      {
        num: 3, title: "Normality check",
        formula: np0 >= 5 && nq0 >= 5
          ? `$\\text{Both } \\geq 5 \\rightarrow \\text{normal approximation is valid.}$`
          : `$\\text{One or both } < 5 \\rightarrow \\text{normal approximation may be inaccurate; consider the Exact Binomial Test.}$`,
      },
      { num: 4, title: "Compute the standard error under $H_0$", formula: `$SE = \\sqrt{\\frac{p_0(1-p_0)}{n}} = \\sqrt{\\frac{${f(p0, 3)} \\times ${f(1 - p0, 3)}}{${n}}} = ${fmt(se)}` },
      { num: 5, title: "Calculate the z-statistic", formula: `$z = \\frac{\\hat{p} - p_0}{SE} = \\frac{${fmt(p_hat)} - ${f(p0, 4)}}{${fmt(se)}} = ${fmt(z_stat)}` },
      { num: 6, title: "Find the p-value", formula: `$p = 2 \\times P(Z > |${fmt(z_stat)}|) = ${fmt6(p_value)}` },
      {
        num: 7, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The proportion differs significantly from ${p0}.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The proportion does not differ significantly from ${p0}.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n", n],
      ["Successes", k],
      ["Sample proportion", fmt(p_hat)],
      ["Hypothesized p₀", f(p0, 3)],
      ["SE", fmt(se)],
      ["z", fmt(z_stat)],
      ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "proportion_test_results.csv";
  }

  function computeBinomialExact() {
    const n = binomN;
    const k = binomK;
    const p0 = binomP0;
    const p_hat = k / n;

    // Exact two-sided p-value
    const kVals = Array.from({ length: n + 1 }, (_, i) => i);
    const probs = kVals.map((kv) => comb(n, kv) * p0 ** kv * (1 - p0) ** (n - kv));
    const observedProb = comb(n, k) * p0 ** k * (1 - p0) ** (n - k);
    const p_value = probs.reduce((sum, p) => (p <= observedProb + 1e-12 ? sum + p : sum), 0);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$H_0: p = ${p0} \\quad \\text{vs} \\quad H_1: p \\neq ${p0}$` },
      { num: 2, title: "Observed data", subresult: `$k = ${k}$ successes out of $n = ${n}$ trials` },
      { num: 2, title: "Sample proportion", formula: `$\\hat{p} = \\frac{${k}}{${n}} = ${fmt(p_hat)}` },
      {
        num: 3, title: "Probability of the observed outcome under $H_0$",
        formula: `$P(X = ${k}) = \\binom{${n}}{${k}} \\times ${p0}^{${k}} \\times ${f(1 - p0, 4)}^{${n - k}} = ${fmt6(observedProb)}$`,
      },
      { num: 4, title: "Compute the exact two-sided p-value", subresult: "Sum the probabilities of all outcomes with probability $\\leq$ P(observed):" },
      {
        num: 4, title: "Enumeration table",
        table: {
          columns: ["k", "P(X = k)", "Included?"],
          data: kVals.map((kv, i) => [kv, fmt6(probs[i]), probs[i] <= observedProb + 1e-12 ? "✓" : ""]),
        },
        csv_data: toCsv(["k", "P(X=k)", "Included?"], kVals.map((kv, i) => [kv, fmt6(probs[i]), probs[i] <= observedProb + 1e-12 ? "✓" : ""])),
        csv_filename: "binomial_enumeration.csv",
      },
      { num: 4, title: "Exact two-sided p-value", formula: `$\\text{Exact two-sided p-value} = ${fmt6(p_value)}$` },
      {
        num: 5, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The true probability differs significantly from ${p0}.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The true probability does not differ significantly from ${p0}.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n", n],
      ["Successes (k)", k],
      ["Sample proportion", fmt(p_hat)],
      ["Hypothesized p₀", f(p0, 3)],
      ["P(X = k) under H₀", fmt6(observedProb)],
      ["Exact p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "binomial_exact_results.csv";
  }

  function computeWilcoxon() {
    const vals = parseNums(wilcoxRaw);
    if (vals.length < 2) { error = "Invalid input."; return; }
    const theta0 = wilcoxTheta0;
    const diffs = vals.map((v) => v - theta0);
    const nonZero = diffs.filter((d) => d !== 0);
    const n = nonZero.length;
    const absDiffs = nonZero.map(Math.abs);
    const ranks = rankdata(absDiffs);
    const signedRanks = ranks.map((r, i) => r * Math.sign(nonZero[i]));
    const W_plus = signedRanks.reduce((s, r) => (r > 0 ? s + r : s), 0);
    const W_minus = Math.abs(signedRanks.reduce((s, r) => (r < 0 ? s + r : s), 0));
    const W_stat = Math.min(W_plus, W_minus);

    const mu_W = (n * (n + 1)) / 4;
    let sigma_W = Math.sqrt((n * (n + 1) * (2 * n + 1)) / 24);

    // Tie correction
    const uniqueAbs = [...new Set(absDiffs)].sort((a, b) => a - b);
    let tieCorrection = 0;
    for (const u of uniqueAbs) {
      const t = absDiffs.filter((d) => d === u).length;
      if (t > 1) tieCorrection += t * (t * t - 1);
    }
    if (tieCorrection > 0) {
      sigma_W = Math.sqrt((n * (n + 1) * (2 * n + 1) - tieCorrection / 2) / 24);
    }

    const z_stat = (W_stat - mu_W) / sigma_W;
    const p_value = 2 * normalCDF(z_stat);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$H_0: \\theta = ${theta0} \\quad \\text{vs} \\quad H_1: \\theta \\neq ${theta0}$` },
      {
        num: 2, title: "Compute deviations and absolute deviations",
        table: {
          columns: ["Observation", "Value", "dᵢ = Xᵢ − θ₀", "|dᵢ|"],
          data: vals.map((v, i) => [i + 1, f(v, 1), `${v - theta0 >= 0 ? "+" : ""}${f(v - theta0, 2)}`, f(Math.abs(v - theta0), 2)]),
        },
        csv_data: toCsv(["Observation", "Value", "dᵢ", "|dᵢ|"], vals.map((v, i) => [i + 1, f(v, 1), f(v - theta0, 2), f(Math.abs(v - theta0), 2)])),
        csv_filename: "wilcoxon_deviations.csv",
      },
      {
        num: 3, title: "Rank the absolute deviations (ignoring zeros)",
        table: {
          columns: ["|dᵢ|", "Rank", "Sign", "Signed Rank"],
          data: nonZero.map((_, i) => [
            f(absDiffs[i], 2),
            f(ranks[i], 1),
            signedRanks[i] > 0 ? "+ve" : "-ve",
            `${signedRanks[i] >= 0 ? "+" : ""}${f(signedRanks[i], 1)}`,
          ]),
        },
        csv_data: toCsv(["|dᵢ|", "Rank", "Sign", "Signed Rank"], nonZero.map((_, i) => [f(absDiffs[i], 2), f(ranks[i], 1), signedRanks[i] > 0 ? "+ve" : "-ve", f(signedRanks[i], 1)])),
        csv_filename: "wilcoxon_ranks.csv",
      },
      { num: 4, title: "Sum the signed ranks", formula: `$W^+ = ${f(W_plus, 1)}, \\quad W^- = ${f(W_minus, 1)}$` },
      { num: 4, title: "W statistic", formula: `$W = \\min(W^+, W^-) = \\min(${f(W_plus, 1)}, ${f(W_minus, 1)}) = ${f(W_stat, 1)}$` },
      { num: 5, title: "Normal approximation (large sample)", formula: `$n = ${n} \\text{ non-zero differences}$` },
      { num: 5, title: "Mean of W", formula: `$\\mu_W = \\frac{n(n+1)}{4} = \\frac{${n} \\times ${n + 1}}{4} = ${f(mu_W, 2)}$` },
      { num: 5, title: "SD of W", formula: `$\\sigma_W = \\sqrt{\\frac{n(n+1)(2n+1)}{24}} = ${fmt(sigma_W)}$` },
      { num: 5, title: "z-statistic", formula: `$z = \\frac{W - \\mu_W}{\\sigma_W} = \\frac{${f(W_stat, 1)} - ${f(mu_W, 2)}}{${fmt(sigma_W)}} = ${fmt(z_stat)}$` },
      { num: 5, title: "p-value", formula: `$p = 2 \\times P(Z < ${fmt(z_stat)}) = ${fmt6(p_value)}$` },
      {
        num: 6, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The median differs significantly from ${theta0}.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The median does not differ significantly from ${theta0}.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n (non-zero)", n],
      ["W⁺", f(W_plus, 1)],
      ["W⁻", f(W_minus, 1)],
      ["W", f(W_stat, 1)],
      ["μ_W", f(mu_W, 2)],
      ["σ_W", fmt(sigma_W)],
      ["z", fmt(z_stat)],
      ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "wilcoxon_results.csv";
  }

  function computeChiSquareGOF() {
    const n_cats = gofNCats;
    const labels = gofLabels.split(",").map((s) => s.trim()).filter(Boolean);
    const observed = parseNums(gofObs);
    let expectedProps = parseNums(gofExp);

    if (labels.length !== n_cats || observed.length !== n_cats || expectedProps.length !== n_cats) {
      error = `All three inputs must have exactly ${n_cats} entries.`;
      return;
    }

    if (Math.abs(expectedProps.reduce((a, b) => a + b, 0) - 1) > 0.001) {
      const sum = expectedProps.reduce((a, b) => a + b, 0);
      expectedProps = expectedProps.map((p) => p / sum);
    }

    const totalN = observed.reduce((a, b) => a + b, 0);
    const expected = expectedProps.map((p) => p * totalN);
    const chi_sq = observed.reduce((s, o, i) => s + (o - expected[i]) ** 2 / expected[i], 0);
    const df = n_cats - 1;
    const p_value = 1 - chi2CDF(chi_sq, df);
    const critical = chi2PPF(0.95, df);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$H_0: \\text{The observed frequencies follow the specified distribution}$` },
      { num: 1, title: "Alternative", formula: `$H_1: \\text{At least one proportion differs from the specified distribution}$` },
      {
        num: 2, title: "Compute expected frequencies",
        subresult: `Total N = ${totalN}`,
        table: {
          columns: ["Category", "Observed (O)", "Expected Proportion", "Expected (E)"],
          data: labels.map((l, i) => [l, observed[i], f(expectedProps[i], 4), f(expected[i], 2)]),
        },
        csv_data: toCsv(["Category", "Observed", "Expected Proportion", "Expected"], labels.map((l, i) => [l, observed[i], f(expectedProps[i], 4), f(expected[i], 2)])),
        csv_filename: "gof_expected.csv",
      },
      {
        num: 3, title: "Compute the chi-square contributions",
        table: {
          columns: ["Category", "O", "E", "O−E", "(O−E)²", "(O−E)²/E"],
          data: labels.map((l, i) => {
            const diff = observed[i] - expected[i];
            const contrib = (observed[i] - expected[i]) ** 2 / expected[i];
            return [l, observed[i], f(expected[i], 2), `${diff >= 0 ? "+" : ""}${f(diff, 2)}`, f(diff ** 2, 2), f(contrib, 4)];
          }),
        },
        csv_data: toCsv(["Category", "O", "E", "O-E", "(O-E)²", "(O-E)²/E"], labels.map((l, i) => {
          const diff = observed[i] - expected[i];
          const contrib = (observed[i] - expected[i]) ** 2 / expected[i];
          return [l, observed[i], f(expected[i], 2), f(diff, 2), f(diff ** 2, 2), f(contrib, 4)];
        })),
        csv_filename: "gof_contributions.csv",
      },
      { num: 4, title: "Calculate the test statistic", formula: `$\\chi^2 = \\sum \\frac{(O - E)^2}{E} = ${fmt(chi_sq)}` },
      { num: 5, title: "Degrees of freedom", formula: `$df = k - 1 = ${n_cats} - 1 = ${df}$` },
      { num: 6, title: "Find the p-value", formula: `$p = P(\\chi^2_{${df}} > ${fmt(chi_sq)}) = ${fmt6(p_value)}$` },
      { num: 7, title: "Decision", formula: `$\\text{Critical value} (\\alpha = ${alpha}, df = ${df}): \\chi^2_{critical} = ${fmt(critical)}$` },
      {
        num: 7, title: "Test decision",
        formula: chi_sq > critical
          ? `$\\chi^2 = ${fmt(chi_sq)} > ${fmt(critical)} \\rightarrow \\text{reject } H_0.$`
          : `$\\chi^2 = ${fmt(chi_sq)} \\leq ${fmt(critical)} \\rightarrow \\text{fail to reject } H_0.$`,
      },
      {
        num: 7, title: "Conclusion",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The observed frequencies do not follow the specified distribution.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The observed frequencies follow the specified distribution.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["χ²", fmt(chi_sq)],
      ["df", df],
      ["p-value", fmt6(p_value)],
      ["Critical value", fmt(critical)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "gof_results.csv";
  }

  function computeMultinomial() {
    const n_cats = multiNCats;
    const labels = multiLabels.split(",").map((s) => s.trim()).filter(Boolean);
    const observed = parseNums(multiObs).map(Math.round);
    let expectedProbs = parseNums(multiExp);

    if (labels.length !== n_cats || observed.length !== n_cats || expectedProbs.length !== n_cats) {
      error = `All three inputs must have exactly ${n_cats} entries.`;
      return;
    }

    if (Math.abs(expectedProbs.reduce((a, b) => a + b, 0) - 1) > 0.001) {
      const sum = expectedProbs.reduce((a, b) => a + b, 0);
      expectedProbs = expectedProbs.map((p) => p / sum);
    }

    const totalN = observed.reduce((a, b) => a + b, 0);
    const expectedCounts = expectedProbs.map((p) => p * totalN);

    function multinomialProb(counts: number[], probs: number[]): number {
      const nT = counts.reduce((a, b) => a + b, 0);
      let logProb = gammaln(nT + 1);
      for (const c of counts) logProb -= gammaln(c + 1);
      for (let i = 0; i < counts.length; i++) logProb += counts[i] * Math.log(probs[i]);
      return Math.exp(logProb);
    }

    const obsProb = multinomialProb(observed, expectedProbs);

    // Enumerate all possible count vectors that sum to totalN
    function enumerateCounts(n: number, k: number): number[][] {
      if (k === 1) return [[n]];
      const result: number[][] = [];
      for (let i = 0; i <= n; i++) {
        for (const rest of enumerateCounts(n - i, k - 1)) {
          result.push([i, ...rest]);
        }
      }
      return result;
    }

    const allCounts = enumerateCounts(totalN, n_cats);
    const allProbs = allCounts.map((c) => multinomialProb(c, expectedProbs));
    const p_value = allProbs.reduce((s, p) => (p <= obsProb + 1e-15 ? s + p : s), 0);

    // Chi-square approximation
    const chi_sq = observed.reduce((s, o, i) => s + (o - expectedCounts[i]) ** 2 / expectedCounts[i], 0);
    const df = n_cats - 1;
    const chi_p = 1 - chi2CDF(chi_sq, df);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$H_0: \\text{The counts follow probabilities } (${expectedProbs.map((p) => f(p, 3)).join(", ")})$` },
      { num: 1, title: "Alternative", formula: `$H_1: \\text{At least one probability differs from the specified distribution}$` },
      {
        num: 2, title: "Observed data",
        table: {
          columns: ["Category", "Observed", "Expected (under H₀)"],
          data: labels.map((l, i) => [l, observed[i], f(expectedCounts[i], 2)]),
        },
        csv_data: toCsv(["Category", "Observed", "Expected"], labels.map((l, i) => [l, observed[i], f(expectedCounts[i], 2)])),
        csv_filename: "multinomial_observed.csv",
      },
      { num: 3, title: "Probability of the observed outcome under $H_0$", formula: `$P_{(\\text{observed})} = ${obsProb.toExponential(6)}$` },
      {
        num: 4, title: "Enumerate all possible outcomes and compute p-value",
        subresult: `Total possible outcomes (compositions of ${totalN} into ${n_cats} parts): ${allCounts.length}`,
        table: {
          columns: ["Outcome", "Probability", "≤ Observed?"],
          data: allCounts.map((c, i) => [`[${c.join(", ")}]`, allProbs[i].toExponential(6), allProbs[i] <= obsProb + 1e-15 ? "✓" : ""]),
        },
        csv_data: toCsv(["Outcome", "Probability", "≤ Observed?"], allCounts.map((c, i) => [`[${c.join(", ")}]`, allProbs[i].toExponential(6), allProbs[i] <= obsProb + 1e-15 ? "✓" : ""])),
        csv_filename: "multinomial_enumeration.csv",
      },
      { num: 4, title: "Exact multinomial p-value", formula: `$\\text{Exact multinomial p-value} = ${fmt6(p_value)}$` },
      { num: 5, title: "Chi-square approximation (reference)", formula: `$\\chi^2 = \\sum \\frac{(O - E)^2}{E} = ${fmt(chi_sq)}$` },
      { num: 5, title: "df", formula: `$df = k - 1 = ${n_cats} - 1 = ${df}$` },
      { num: 5, title: "Approximate p-value", formula: `$\\text{Approximate p-value (chi-square)} = ${fmt6(chi_p)}$` },
      {
        num: 6, title: "Decision",
        formula: p_value < alpha
          ? `$\\text{Exact p} = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The observed distribution differs significantly from the hypothesized distribution.`
          : `$\\text{Exact p} = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The observed distribution does not differ significantly from the hypothesized distribution.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["P(observed)", obsProb.toExponential(6)],
      ["Exact p-value", fmt6(p_value)],
      ["χ² (approx)", fmt(chi_sq)],
      ["df", df],
      ["χ² p-value", fmt6(chi_p)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "multinomial_results.csv";
  }

  function computeStudentsTtest() {
    let n1: number, n2: number, mean1: number, mean2: number, s1: number, s2: number;
    if (sttInputMode === "summary") {
      n1 = sttN1; n2 = sttN2;
      mean1 = sttM1; mean2 = sttM2;
      s1 = sttS1; s2 = sttS2;
    } else {
      const v1 = parseNums(sttRaw1);
      const v2 = parseNums(sttRaw2);
      if (v1.length < 3 || v2.length < 3) { error = "Invalid input."; return; }
      n1 = v1.length; n2 = v2.length;
      mean1 = v1.reduce((a, b) => a + b, 0) / n1;
      mean2 = v2.reduce((a, b) => a + b, 0) / n2;
      s1 = Math.sqrt(v1.reduce((a, b) => a + (b - mean1) ** 2, 0) / (n1 - 1));
      s2 = Math.sqrt(v2.reduce((a, b) => a + (b - mean2) ** 2, 0) / (n2 - 1));
    }

    const df = n1 + n2 - 2;
    const sp2 = ((n1 - 1) * s1 ** 2 + (n2 - 1) * s2 ** 2) / df;
    const sp = Math.sqrt(sp2);
    const se = sp * Math.sqrt(1 / n1 + 1 / n2);
    const t_stat = (mean1 - mean2) / se;
    const p_value = 2 * (1 - tCDF(Math.abs(t_stat), df));
    const cohens_d = (mean1 - mean2) / sp;
    const t_crit = tPPF(0.975, df);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$H_0: \\mu_1 = \\mu_2 \\quad \\text{vs} \\quad H_1: \\mu_1 \\neq \\mu_2$` },
      { num: 2, title: "Compute the pooled standard deviation", formula: `$s_p^2 = \\frac{(n_1-1)s_1^2 + (n_2-1)s_2^2}{n_1 + n_2 - 2}$` },
      { num: 2, title: "Pooled variance", formula: `$s_p^2 = \\frac{(${n1 - 1})(${f(s1)})^2 + (${n2 - 1})(${f(s2)})^2}{${n1}+${n2}-2} = ${fmt(sp2)}` },
      { num: 2, title: "Pooled SD", formula: `$s_p = \\sqrt{${fmt(sp2)}} = ${fmt(sp)}` },
      { num: 3, title: "Compute the standard error of the difference", formula: `$SE = s_p \\sqrt{\\frac{1}{n_1} + \\frac{1}{n_2}} = ${fmt(sp)} \\times \\sqrt{\\frac{1}{${n1}} + \\frac{1}{${n2}}} = ${fmt(se)}` },
      { num: 4, title: "Calculate the t-statistic", formula: `$t = \\frac{\\bar{x}_1 - \\bar{x}_2}{SE} = \\frac{${f(mean1)} - ${f(mean2)}}{${fmt(se)}} = ${fmt(t_stat)}` },
      { num: 5, title: "Degrees of freedom", formula: `$df = n_1 + n_2 - 2 = ${n1} + ${n2} - 2 = ${df}$` },
      { num: 6, title: "Find the p-value", formula: `$p = 2 \\times P(T_{${df}} > |${fmt(t_stat)}|) = ${fmt6(p_value)}$` },
      { num: 7, title: "Decision", formula: `$\\text{Critical value (two-tailed, }\\alpha=${alpha}\\text{, df=}${df}\\text{): } t_{critical} = \\pm${fmt(t_crit)}` },
      {
        num: 7, title: "Test decision",
        formula: Math.abs(t_stat) > t_crit
          ? `$|t| = ${fmt(Math.abs(t_stat))} > ${fmt(t_crit)} \\rightarrow \\text{reject } H_0.$`
          : `$|t| = ${fmt(Math.abs(t_stat))} \\leq ${fmt(t_crit)} \\rightarrow \\text{fail to reject } H_0.$`,
      },
      {
        num: 7, title: "Conclusion",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The group means differ significantly.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The group means are not significantly different.`,
      },
      { num: 8, title: "Effect size (Cohen's d)", formula: `$d = \\frac{\\bar{x}_1 - \\bar{x}_2}{s_p} = \\frac{${f(mean1)} - ${f(mean2)}}{${f(sp)}} = ${fmt(cohens_d)}$` },
      { num: 8, title: "Effect interpretation", formula: `$\\text{Cohen's } d = ${fmt(cohens_d)} \\text{ — } ${effectSizeLabel(cohens_d)} \\text{ effect.}$` },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["x̄₁", f(mean1)], ["x̄₂", f(mean2)],
      ["s₁", f(s1)], ["s₂", f(s2)],
      ["n₁", n1], ["n₂", n2],
      ["s_p", fmt(sp)], ["SE", fmt(se)],
      ["t", fmt(t_stat)], ["df", df],
      ["p-value", fmt6(p_value)], ["Cohen's d", fmt(cohens_d)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "students_ttest_results.csv";
  }

  function computeWelchTtest() {
    let n1: number, n2: number, mean1: number, mean2: number, s1: number, s2: number;
    if (welchInputMode === "summary") {
      n1 = welchN1; n2 = welchN2;
      mean1 = welchM1; mean2 = welchM2;
      s1 = welchS1; s2 = welchS2;
    } else {
      const v1 = parseNums(welchRaw1);
      const v2 = parseNums(welchRaw2);
      if (v1.length < 3 || v2.length < 3) { error = "Invalid input."; return; }
      n1 = v1.length; n2 = v2.length;
      mean1 = v1.reduce((a, b) => a + b, 0) / n1;
      mean2 = v2.reduce((a, b) => a + b, 0) / n2;
      s1 = Math.sqrt(v1.reduce((a, b) => a + (b - mean1) ** 2, 0) / (n1 - 1));
      s2 = Math.sqrt(v2.reduce((a, b) => a + (b - mean2) ** 2, 0) / (n2 - 1));
    }

    const se = Math.sqrt(s1 ** 2 / n1 + s2 ** 2 / n2);
    const t_stat = (mean1 - mean2) / se;
    const num_df = (s1 ** 2 / n1 + s2 ** 2 / n2) ** 2;
    const denom_df = (s1 ** 2 / n1) ** 2 / (n1 - 1) + (s2 ** 2 / n2) ** 2 / (n2 - 1);
    const df_w = num_df / denom_df;
    const p_value = 2 * (1 - tCDF(Math.abs(t_stat), df_w));
    const t_crit = tPPF(0.975, df_w);
    const alpha = 0.05;

    // Cohen's d using pooled SD for reference
    const sp2 = ((n1 - 1) * s1 ** 2 + (n2 - 1) * s2 ** 2) / (n1 + n2 - 2);
    const sp = Math.sqrt(sp2);
    const cohens_d = (mean1 - mean2) / sp;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$H_0: \\mu_1 = \\mu_2 \\quad \\text{vs} \\quad H_1: \\mu_1 \\neq \\mu_2$` },
      { num: 2, title: "Compute the standard error (unequal variances)", formula: `$SE = \\sqrt{\\frac{s_1^2}{n_1} + \\frac{s_2^2}{n_2}} = \\sqrt{\\frac{${f(s1)}^2}{${n1}} + \\frac{${f(s2)}^2}{${n2}}} = ${fmt(se)}` },
      { num: 3, title: "Calculate the t-statistic", formula: `$t = \\frac{\\bar{x}_1 - \\bar{x}_2}{SE} = \\frac{${f(mean1)} - ${f(mean2)}}{${fmt(se)}} = ${fmt(t_stat)}` },
      { num: 4, title: "Welch-Satterthwaite degrees of freedom", formula: `$\\nu = \\frac{(\\frac{s_1^2}{n_1} + \\frac{s_2^2}{n_2})^2}{\\frac{(s_1^2/n_1)^2}{n_1-1} + \\frac{(s_2^2/n_2)^2}{n_2-1}} = ${fmt(df_w, 2)}$` },
      { num: 5, title: "Find the p-value", formula: `$p = 2 \\times P(T_{${fmt(df_w, 2)}} > |${fmt(t_stat)}|) = ${fmt6(p_value)}$` },
      { num: 6, title: "Decision", formula: `$\\text{Critical value (two-tailed, }\\alpha=${alpha}\\text{, df=}${fmt(df_w, 2)}\\text{): } t_{critical} = \\pm${fmt(t_crit)}` },
      {
        num: 6, title: "Test decision",
        formula: Math.abs(t_stat) > t_crit
          ? `$|t| = ${fmt(Math.abs(t_stat))} > ${fmt(t_crit)} \\rightarrow \\text{reject } H_0.$`
          : `$|t| = ${fmt(Math.abs(t_stat))} \\leq ${fmt(t_crit)} \\rightarrow \\text{fail to reject } H_0.$`,
      },
      {
        num: 6, title: "Conclusion",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The group means differ significantly.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The group means are not significantly different.`,
      },
      { num: 7, title: "Effect size (Cohen's d using pooled SD for reference)", formula: `$s_p = \\sqrt{\\frac{(n_1-1)s_1^2 + (n_2-1)s_2^2}{n_1+n_2-2}} = ${fmt(sp)}$` },
      { num: 7, title: "Cohen's d", formula: `$d = \\frac{\\bar{x}_1 - \\bar{x}_2}{s_p} = ${fmt(cohens_d)}$` },
      { num: 7, title: "Effect interpretation", formula: `$\\text{Cohen's } d = ${fmt(cohens_d)} \\text{ — } ${effectSizeLabel(cohens_d)} \\text{ effect.}$` },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["x̄₁", f(mean1)], ["x̄₂", f(mean2)],
      ["s₁", f(s1)], ["s₂", f(s2)],
      ["n₁", n1], ["n₂", n2],
      ["SE", fmt(se)], ["t", fmt(t_stat)],
      ["df (Welch)", fmt(df_w, 2)], ["p-value", fmt6(p_value)],
      ["Cohen's d", fmt(cohens_d)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "welch_ttest_results.csv";
  }

  function computeYuenTtest() {
    const gamma = yuenGamma;
    const v1 = parseNums(yuenRaw1).sort((a, b) => a - b);
    const v2 = parseNums(yuenRaw2).sort((a, b) => a - b);
    if (v1.length < 4 || v2.length < 4) { error = "Invalid input."; return; }

    const n1 = v1.length;
    const n2 = v2.length;
    const g1 = Math.floor(n1 * gamma);
    const g2 = Math.floor(n2 * gamma);
    const h1 = n1 - 2 * g1;
    const h2 = n2 - 2 * g2;

    // Trimmed means
    const trim1 = v1.slice(g1, n1 - g1);
    const trim2 = v2.slice(g2, n2 - g2);
    const mt1 = trim1.reduce((a, b) => a + b, 0) / trim1.length;
    const mt2 = trim2.reduce((a, b) => a + b, 0) / trim2.length;

    // Winsorized variances
    const w1 = [
      ...Array(g1).fill(v1[g1]),
      ...trim1,
      ...Array(g1).fill(v1[n1 - g1 - 1]),
    ];
    const w2 = [
      ...Array(g2).fill(v2[g2]),
      ...trim2,
      ...Array(g2).fill(v2[n2 - g2 - 1]),
    ];
    const meanW1 = w1.reduce((a, b) => a + b, 0) / w1.length;
    const meanW2 = w2.reduce((a, b) => a + b, 0) / w2.length;
    const sw1_2 = w1.reduce((a, b) => a + (b - meanW1) ** 2, 0) / (w1.length - 1);
    const sw2_2 = w2.reduce((a, b) => a + (b - meanW2) ** 2, 0) / (w2.length - 1);

    // Yuen's test statistic
    const denom = Math.sqrt(((n1 - 1) * sw1_2) / (h1 * (h1 - 1)) + ((n2 - 1) * sw2_2) / (h2 * (h2 - 1)));
    const t_y = (mt1 - mt2) / denom;

    // Welch-type df
    const num_df = (((n1 - 1) * sw1_2) / (h1 * (h1 - 1)) + ((n2 - 1) * sw2_2) / (h2 * (h2 - 1))) ** 2;
    const denom_df =
      (((n1 - 1) * sw1_2) / (h1 * (h1 - 1))) ** 2 / (h1 - 1) +
      (((n2 - 1) * sw2_2) / (h2 * (h2 - 1))) ** 2 / (h2 - 1);
    const df_y = num_df / denom_df;
    const p_value = 2 * (1 - tCDF(Math.abs(t_y), df_y));
    const alpha = 0.05;

    // Sorted data tables
    const makeTrimTable = (vals: number[], g: number, n: number) =>
      vals.map((x, i) => [i + 1, f(x, 2), i < g || i >= n - g ? "trimmed" : "kept"]);

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$H_0: \\mu_{t1} = \\mu_{t2} \\quad \\text{vs} \\quad H_1: \\mu_{t1} \\neq \\mu_{t2}$` },
      { num: 1, title: "Trimming proportion", subresult: `Trimming proportion $\\gamma = ${gamma.toFixed(2)}$` },
      { num: 2, title: "Sort each group and determine trimming limits", formula: `$n_1 = ${n1},\\quad n_2 = ${n2}$` },
      { num: 2, title: "g₁", formula: `$g_1 = \\lfloor ${n1} \\times ${gamma.toFixed(2)} \\rfloor = ${g1}$` },
      { num: 2, title: "g₂", formula: `$g_2 = \\lfloor ${n2} \\times ${gamma.toFixed(2)} \\rfloor = ${g2}$` },
      { num: 2, title: "h₁", formula: `$h_1 = n_1 - 2g_1 = ${n1} - 2(${g1}) = ${h1}$` },
      { num: 2, title: "h₂", formula: `$h_2 = n_2 - 2g_2 = ${n2} - 2(${g2}) = ${h2}$` },
      {
        num: 3, title: "Sorted data with trimming markers",
        subresult: `Observations to trim per tail: ${g1} from Group 1, ${g2} from Group 2`,
        table: {
          columns: ["Group 1 Rank", "Value", "Status"],
          data: makeTrimTable(v1, g1, n1),
        },
      },
      {
        num: 3, title: "Group 2 (sorted)",
        table: {
          columns: ["Group 2 Rank", "Value", "Status"],
          data: makeTrimTable(v2, g2, n2),
        },
      },
      { num: 4, title: "Compute trimmed means", formula: `$\\bar{X}_{t1} = ${fmt(mt1)}$` },
      { num: 4, title: "Trimmed mean 2", formula: `$\\bar{X}_{t2} = ${fmt(mt2)}$` },
      { num: 5, title: "Compute winsorized variances", subresult: "Winsorization replaces trimmed values with the nearest retained value." },
      { num: 5, title: "Winsorized var 1", formula: `$s_{w1}^2 = ${fmt(sw1_2)}$` },
      { num: 5, title: "Winsorized var 2", formula: `$s_{w2}^2 = ${fmt(sw2_2)}$` },
      { num: 6, title: "Calculate Yuen's test statistic", formula: `$t_y = \\frac{${fmt(mt1)} - ${fmt(mt2)}}{${fmt(denom)}} = ${fmt(t_y)}` },
      { num: 7, title: "Degrees of freedom (Welch-type approximation)", formula: `$\\nu = ${fmt(df_y, 2)}$` },
      { num: 8, title: "Find the p-value", formula: `$p = 2 \\times P(T_{${fmt(df_y, 2)}} > |${fmt(t_y)}|) = ${fmt6(p_value)}$` },
      {
        num: 9, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The trimmed group means differ significantly.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The trimmed group means are not significantly different.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n₁, n₂", `${n1}, ${n2}`],
      ["g₁, g₂", `${g1}, ${g2}`],
      ["h₁, h₂", `${h1}, ${h2}`],
      ["Trimmed mean₁", fmt(mt1)],
      ["Trimmed mean₂", fmt(mt2)],
      ["Winsorized var₁", fmt(sw1_2)],
      ["Winsorized var₂", fmt(sw2_2)],
      ["t_y", fmt(t_y)],
      ["df", fmt(df_y, 2)],
      ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "yuen_ttest_results.csv";
  }

  function computePairedTtest() {
    let d_bar: number, s_d: number, n: number;
    let before: number[] = [];
    let after: number[] = [];
    let diffs: number[] = [];

    if (pttInputMode === "summary") {
      d_bar = pttDbar;
      s_d = pttSd;
      n = pttN;
    } else {
      before = parseNums(pttBefore);
      after = parseNums(pttAfter);
      if (before.length < 2 || after.length < 2) { error = "Invalid input."; return; }
      if (before.length !== after.length) { error = "Both groups must have the same number of observations."; return; }
      diffs = after.map((a, i) => a - before[i]);
      n = diffs.length;
      d_bar = diffs.reduce((a, b) => a + b, 0) / n;
      s_d = Math.sqrt(diffs.reduce((a, b) => a + (b - d_bar) ** 2, 0) / (n - 1));
    }

    const se = s_d / Math.sqrt(n);
    const t_stat = d_bar / se;
    const df = n - 1;
    const p_value = 2 * (1 - tCDF(Math.abs(t_stat), df));
    const d_z = d_bar / s_d;
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$H_0: \\mu_d = 0 \\quad \\text{vs} \\quad H_1: \\mu_d \\neq 0$` },
      { num: 1, title: "Note", subresult: "Where $\\mu_d$ is the mean of the paired differences (After − Before)." },
    ];

    if (pttInputMode === "raw" && before.length > 0) {
      steps.push({
        num: 2, title: "Compute differences",
        table: {
          columns: ["Pair", "Before", "After", "d = After − Before"],
          data: before.map((b, i) => [i + 1, f(b, 2), f(after[i], 2), `${diffs[i] >= 0 ? "+" : ""}${f(diffs[i], 2)}`]),
        },
        csv_data: toCsv(["Pair", "Before", "After", "d"], before.map((b, i) => [i + 1, f(b, 2), f(after[i], 2), f(diffs[i], 2)])),
        csv_filename: "paired_diffs.csv",
      });
    }

    steps.push(
      { num: 3, title: "Calculate the mean and SD of differences", formula: `$\\bar{d} = \\frac{\\sum d_i}{n} = ${fmt(d_bar)}$` },
      { num: 3, title: "SD of differences", formula: `$s_d = ${fmt(s_d)}$` },
      { num: 4, title: "Compute the standard error", formula: `$SE = \\frac{s_d}{\\sqrt{n}} = \\frac{${fmt(s_d)}}{\\sqrt{${n}}} = ${fmt(se)}` },
      { num: 5, title: "Calculate the t-statistic", formula: `$t = \\frac{\\bar{d}}{SE} = \\frac{${fmt(d_bar)}}{${fmt(se)}} = ${fmt(t_stat)}` },
      { num: 6, title: "Degrees of freedom", formula: `$df = n - 1 = ${n} - 1 = ${df}$` },
      { num: 7, title: "Find the p-value", formula: `$p = 2 \\times P(T_{${df}} > |${fmt(t_stat)}|) = ${fmt6(p_value)}$` },
      {
        num: 8, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The mean difference is significantly different from zero.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The mean difference is not significantly different from zero.`,
      },
      { num: 9, title: "Effect size (Cohen's d_z)", formula: `$d_z = \\frac{\\bar{d}}{s_d} = \\frac{${fmt(d_bar)}}{${fmt(s_d)}} = ${fmt(d_z)}$` },
      { num: 9, title: "Effect interpretation", formula: `$\\text{Cohen's } d_z = ${fmt(d_z)} \\text{ — } ${effectSizeLabel(d_z)} \\text{ effect.}$` },
    );

    const columns = ["Metric", "Value"];
    const data = [
      ["d̄", fmt(d_bar)], ["s_d", fmt(s_d)], ["n", n],
      ["SE", fmt(se)], ["t", fmt(t_stat)], ["df", df],
      ["p-value", fmt6(p_value)], ["Cohen's d_z", fmt(d_z)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "paired_ttest_results.csv";
  }

  function computeSignTest() {
    const before = parseNums(psignBefore);
    const after = parseNums(psignAfter);
    if (before.length < 2 || after.length < 2) { error = "Invalid input."; return; }
    if (before.length !== after.length) { error = "Both groups must have the same number of observations."; return; }

    const diffs = after.map((a, i) => a - before[i]);
    const n_total = diffs.length;
    const signs = diffs.map((d) => (d > 0 ? 1 : d < 0 ? -1 : 0));
    const n_pos = signs.filter((s) => s === 1).length;
    const n_neg = signs.filter((s) => s === -1).length;
    const n_zero = signs.filter((s) => s === 0).length;
    const n_eff = n_pos + n_neg;
    const k = Math.min(n_pos, n_neg);

    // Exact binomial p-value (two-sided)
    let p_value_exact = 2 * Math.min(
      binomCDF(k, n_eff, 0.5),
      1 - binomCDF(k - 1, n_eff, 0.5),
    );
    p_value_exact = Math.min(p_value_exact, 1);
    const alpha = 0.05;
    const prop_pos = n_pos / n_eff;
    const medianDiff = (() => {
      const sorted = [...diffs].sort((a, b) => a - b);
      const mid = Math.floor(sorted.length / 2);
      return sorted.length % 2 !== 0 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
    })();

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$H_0: \\text{median difference} = 0 \\quad \\text{vs} \\quad H_1: \\text{median difference} \\neq 0$` },
      {
        num: 2, title: "Compute signs of differences",
        table: {
          columns: ["Pair", "Before", "After", "d", "Sign"],
          data: before.map((b, i) => {
            const d = diffs[i];
            return [i + 1, f(b, 2), f(after[i], 2), `${d >= 0 ? "+" : ""}${f(d, 2)}`, d > 0 ? "+" : d < 0 ? "−" : "0"];
          }),
        },
        csv_data: toCsv(["Pair", "Before", "After", "d", "Sign"], before.map((b, i) => {
          const d = diffs[i];
          return [i + 1, f(b, 2), f(after[i], 2), f(d, 2), d > 0 ? "+" : d < 0 ? "−" : "0"];
        })),
        csv_filename: "sign_test_diffs.csv",
      },
      { num: 3, title: "Count signs", formula: `$\\text{Positive differences}: ${n_pos}$` },
      { num: 3, title: "Negative", formula: `$\\text{Negative differences}: ${n_neg}$` },
      { num: 3, title: "Zeros", formula: `$\\text{Zeros (dropped)}: ${n_zero}$` },
      { num: 3, title: "Effective n", formula: `$\\text{Effective sample size } n' = ${n_pos} + ${n_neg} = ${n_eff}$` },
      { num: 4, title: "Calculate the test statistic", formula: `$S = \\min(S^+, S^-) = \\min(${n_pos}, ${n_neg}) = ${k}$` },
      { num: 4, title: "Distribution", subresult: `Under $H_0$, $S \\sim \\text{Binomial}(n' = ${n_eff}, p = 0.5)$` },
      { num: 5, title: "Compute the exact p-value", formula: `$p = 2 \\times P(\\text{Binomial}(${n_eff}, 0.5) \\leq ${k}) = ${fmt6(p_value_exact)}$` },
      {
        num: 6, title: "Decision",
        formula: p_value_exact < alpha
          ? `$p = ${fmt6(p_value_exact)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The median difference is significantly different from zero.`
          : `$p = ${fmt6(p_value_exact)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The median difference is not significantly different from zero.`,
      },
      { num: 7, title: "Effect size", formula: `$\\text{Proportion of positive differences} = \\frac{${n_pos}}{${n_eff}} = ${fmt(prop_pos)}$` },
      { num: 7, title: "Median difference", formula: `$\\text{Median difference} = ${fmt(medianDiff)}$` },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n_total", n_total], ["n' (non-zero)", n_eff],
      ["S⁺", n_pos], ["S⁻", n_neg], ["S", k],
      ["Exact p-value", fmt6(p_value_exact)], ["Prop. positive", fmt(prop_pos)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "sign_test_results.csv";
  }

  function computeWilcoxonPaired() {
    const before = parseNums(wilsignBefore);
    const after = parseNums(wilsignAfter);
    if (before.length < 2 || after.length < 2) { error = "Invalid input."; return; }
    if (before.length !== after.length) { error = "Both groups must have the same number of observations."; return; }

    const diffs = after.map((a, i) => a - before[i]);
    const n_total = diffs.length;
    const nonZero = diffs.filter((d) => d !== 0);
    const n = nonZero.length;
    const absDiffs = nonZero.map(Math.abs);
    const ranksArr = rankdata(absDiffs);
    const signedRanks = ranksArr.map((r, i) => r * Math.sign(nonZero[i]));
    const W_plus = signedRanks.reduce((s, r) => (r > 0 ? s + r : s), 0);
    const W_minus = Math.abs(signedRanks.reduce((s, r) => (r < 0 ? s + r : s), 0));
    const W_stat = Math.min(W_plus, W_minus);

    const mu_W = (n * (n + 1)) / 4;
    let sigma_W = Math.sqrt((n * (n + 1) * (2 * n + 1)) / 24);

    const uniqueAbs = [...new Set(absDiffs)].sort((a, b) => a - b);
    let tieCorrection = 0;
    for (const u of uniqueAbs) {
      const t = absDiffs.filter((d) => d === u).length;
      if (t > 1) tieCorrection += t * (t * t - 1);
    }
    if (tieCorrection > 0) {
      sigma_W = Math.sqrt((n * (n + 1) * (2 * n + 1) - tieCorrection / 2) / 24);
    }

    const z_stat = (W_stat - mu_W) / sigma_W;
    const p_value = 2 * normalCDF(z_stat);
    const r_effect = Math.abs(z_stat) / Math.sqrt(n);
    const alpha = 0.05;

    const effectLabel = (() => {
      if (r_effect < 0.1) return "negligible";
      if (r_effect < 0.3) return "small";
      if (r_effect < 0.5) return "medium";
      return "large";
    })();

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$H_0: \\text{median difference} = 0 \\quad \\text{vs} \\quad H_1: \\text{median difference} \\neq 0$` },
      {
        num: 2, title: "Compute differences and absolute differences",
        table: {
          columns: ["Pair", "Before", "After", "d", "|d|"],
          data: before.map((b, i) => [i + 1, f(b, 2), f(after[i], 2), `${diffs[i] >= 0 ? "+" : ""}${f(diffs[i], 2)}`, f(Math.abs(diffs[i]), 2)]),
        },
        csv_data: toCsv(["Pair", "Before", "After", "d", "|d|"], before.map((b, i) => [i + 1, f(b, 2), f(after[i], 2), f(diffs[i], 2), f(Math.abs(diffs[i]), 2)])),
        csv_filename: "wilcoxon_paired_diffs.csv",
      },
      {
        num: 3, title: "Rank absolute differences (exclude zeros)",
        subresult: `Non-zero differences: $n = ${n}$`,
        table: {
          columns: ["|d|", "Rank", "Sign", "Signed Rank"],
          data: nonZero.map((_, i) => [
            f(absDiffs[i], 2),
            f(ranksArr[i], 1),
            signedRanks[i] > 0 ? "+" : "−",
            `${signedRanks[i] >= 0 ? "+" : ""}${f(signedRanks[i], 1)}`,
          ]),
        },
        csv_data: toCsv(["|d|", "Rank", "Sign", "Signed Rank"], nonZero.map((_, i) => [f(absDiffs[i], 2), f(ranksArr[i], 1), signedRanks[i] > 0 ? "+" : "−", f(signedRanks[i], 1)])),
        csv_filename: "wilcoxon_paired_ranks.csv",
      },
      { num: 4, title: "Sum the signed ranks", formula: `$W^+ = ${f(W_plus, 1)}, \\quad W^- = ${f(W_minus, 1)}$` },
      { num: 4, title: "W statistic", formula: `$W = \\min(W^+, W^-) = \\min(${f(W_plus, 1)}, ${f(W_minus, 1)}) = ${f(W_stat, 1)}$` },
      { num: 5, title: "Normal approximation (large sample)", formula: `$\\mu_W = \\frac{n(n+1)}{4} = \\frac{${n} \\times ${n + 1}}{4} = ${f(mu_W, 2)}$` },
      { num: 5, title: "SD of W", formula: `$\\sigma_W = \\sqrt{\\frac{n(n+1)(2n+1)}{24}} = ${fmt(sigma_W)}$` },
      { num: 5, title: "z-statistic", formula: `$z = \\frac{W - \\mu_W}{\\sigma_W} = \\frac{${f(W_stat, 1)} - ${f(mu_W, 2)}}{${fmt(sigma_W)}} = ${fmt(z_stat)}$` },
      { num: 5, title: "p-value", formula: `$p = 2 \\times P(Z < ${fmt(z_stat)}) = ${fmt6(p_value)}$` },
      {
        num: 6, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The median difference is significantly different from zero.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The median difference is not significantly different from zero.`,
      },
      { num: 7, title: "Effect size", formula: `$r = \\frac{|z|}{\\sqrt{n}} = \\frac{${fmt(Math.abs(z_stat))}}{\\sqrt{${n}}} = ${fmt(r_effect)}$` },
      { num: 7, title: "Effect interpretation", formula: `$r = ${fmt(r_effect)} \\text{ — } ${effectLabel} \\text{ effect.}$` },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n (non-zero)", n], ["W⁺", f(W_plus, 1)], ["W⁻", f(W_minus, 1)],
      ["W", f(W_stat, 1)], ["μ_W", f(mu_W, 2)], ["σ_W", fmt(sigma_W)],
      ["z", fmt(z_stat)], ["p-value", fmt6(p_value)], ["Effect size r", fmt(r_effect)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "wilcoxon_paired_results.csv";
  }
</script>

<h2>Step-by-Step Solved Examples</h2>
<p class="hint">
  Enter your data below to see a complete step-by-step solution for each test.
</p>

{#if error}
  <div class="sec sec-error">{error}</div>
{/if}

<div class="card">
  <h3>Select a test</h3>
  <label for="test-select">Choose from the list below</label>
  <select id="test-select" bind:value={testChoice}>
    {#each TEST_GROUPS as group}
      {#if group.disabled}
        <option disabled>{group.label}</option>
      {:else}
        {#each group.tests as t (t)}
          <option value={t}>{t}</option>
        {/each}
      {/if}
    {/each}
  </select>
</div>

<!-- ==================== ONE-SAMPLE T-TEST ==================== -->
{#if testChoice === "One-sample t-test"}
  <div class="card">
    <h3>One-Sample t-Test — Solved Example</h3>
    <p class="hint">Enter your summary statistics or raw data:</p>
    <div class="radio-group">
      <label class="radio-row">
        <input type="radio" name="ttest-mode" value="summary" bind:group={ttestInputMode} />
        <span>Summary statistics</span>
      </label>
      <label class="radio-row">
        <input type="radio" name="ttest-mode" value="raw" bind:group={ttestInputMode} />
        <span>Raw data (comma-separated)</span>
      </label>
    </div>

    {#if ttestInputMode === "summary"}
      <div class="input-grid cols-4">
        <div>
          <label for="ttest-xbar">Sample mean ({"$\\bar{x}$"})</label>
          <input id="ttest-xbar" type="number" step="0.1" bind:value={ttestXbar} />
        </div>
        <div>
          <label for="ttest-mu0">Hypothesized mean ({"$\\mu_0$"})</label>
          <input id="ttest-mu0" type="number" step="0.1" bind:value={ttestMu0} />
        </div>
        <div>
          <label for="ttest-s">Sample SD ($s$)</label>
          <input id="ttest-s" type="number" step="0.1" min="0.01" bind:value={ttestS} />
        </div>
        <div>
          <label for="ttest-n">Sample size ($n$)</label>
          <input id="ttest-n" type="number" step="1" min="2" bind:value={ttestN} />
        </div>
      </div>
    {:else}
      <label for="ttest-raw">Enter data values (comma-separated)</label>
      <textarea id="ttest-raw" rows="3" bind:value={ttestRaw}></textarea>
      <div class="input-grid cols-1" style="margin-top: 8px;">
        <div>
          <label for="ttest-mu0-raw">Hypothesized mean ({"$\\mu_0$"})</label>
          <input id="ttest-mu0-raw" type="number" step="0.1" bind:value={ttestMu0Raw} />
        </div>
      </div>
    {/if}

    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== ONE-SAMPLE Z-TEST ==================== -->
{#if testChoice === "One-sample z-test"}
  <div class="card">
    <h3>One-Sample z-Test — Solved Example</h3>
    <div class="input-grid cols-4">
      <div>
        <label for="ztest-xbar">Sample mean ({"$\\bar{x}$"})</label>
        <input id="ztest-xbar" type="number" step="0.1" bind:value={ztestXbar} />
      </div>
      <div>
        <label for="ztest-mu0">Population mean ({"$\\mu_0$"})</label>
        <input id="ztest-mu0" type="number" step="0.1" bind:value={ztestMu0} />
      </div>
      <div>
        <label for="ztest-sigma">Population SD ({"$\\sigma$"})</label>
        <input id="ztest-sigma" type="number" step="0.1" min="0.01" bind:value={ztestSigma} />
      </div>
      <div>
        <label for="ztest-n">Sample size ($n$)</label>
        <input id="ztest-n" type="number" step="1" min="1" bind:value={ztestN} />
      </div>
    </div>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== PROPORTION TEST ==================== -->
{#if testChoice === "One-sample Proportion Test (Binomial Test)"}
  <div class="card">
    <h3>One-Sample Proportion Test (Binomial Test — Normal Approximation) — Solved Example</h3>
    <div class="input-grid cols-3">
      <div>
        <label for="prop-n">Total trials ($n$)</label>
        <input id="prop-n" type="number" step="1" min="1" bind:value={propN} />
      </div>
      <div>
        <label for="prop-k">Number of successes ($k$)</label>
        <input id="prop-k" type="number" step="1" min="0" bind:value={propK} />
      </div>
      <div>
        <label for="prop-p0">Hypothesized proportion ($p_0$)</label>
        <input id="prop-p0" type="number" step="0.01" min="0.001" max="0.999" bind:value={propP0} />
      </div>
    </div>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== BINOMIAL EXACT ==================== -->
{#if testChoice === "Binomial Test (Exact)"}
  <div class="card">
    <h3>Binomial Test (Exact) — Solved Example</h3>
    <div class="input-grid cols-3">
      <div>
        <label for="binom-n">Total trials ($n$)</label>
        <input id="binom-n" type="number" step="1" min="1" bind:value={binomN} />
      </div>
      <div>
        <label for="binom-k">Number of successes ($k$)</label>
        <input id="binom-k" type="number" step="1" min="0" bind:value={binomK} />
      </div>
      <div>
        <label for="binom-p0">Hypothesized probability ($p_0$)</label>
        <input id="binom-p0" type="number" step="0.01" min="0.001" max="0.999" bind:value={binomP0} />
      </div>
    </div>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== WILCOXON ONE-SAMPLE ==================== -->
{#if testChoice === "One-sample Wilcoxon Signed-Rank Test"}
  <div class="card">
    <h3>One-Sample Wilcoxon Signed-Rank Test — Solved Example</h3>
    <label for="wilcox-raw">Enter data values (comma-separated)</label>
    <textarea id="wilcox-raw" rows="3" bind:value={wilcoxRaw}></textarea>
    <div class="input-grid cols-1" style="margin-top: 8px;">
      <div>
        <label for="wilcox-theta">Hypothesized median ({"$\\theta_0$"})</label>
        <input id="wilcox-theta" type="number" step="0.5" bind:value={wilcoxTheta0} />
      </div>
    </div>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== CHI-SQUARE GOF ==================== -->
{#if testChoice === "Chi-Square Goodness-of-Fit Test"}
  <div class="card">
    <h3>Chi-Square Goodness-of-Fit Test — Solved Example</h3>
    <p class="hint">Enter the category labels, observed counts, and expected proportions:</p>
    <div class="input-grid cols-1">
      <div>
        <label for="gof-ncats">Number of categories</label>
        <input id="gof-ncats" type="number" step="1" min="2" max="10" bind:value={gofNCats} />
      </div>
    </div>
    <label for="gof-labels">Category labels (comma-separated)</label>
    <input id="gof-labels" type="text" bind:value={gofLabels} />
    <label for="gof-obs">Observed counts (comma-separated)</label>
    <input id="gof-obs" type="text" bind:value={gofObs} />
    <label for="gof-exp">Expected proportions (comma-separated, sum to 1)</label>
    <input id="gof-exp" type="text" bind:value={gofExp} />
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== MULTINOMIAL ==================== -->
{#if testChoice === "Multinomial Test"}
  <div class="card">
    <h3>Multinomial Test (Exact) — Solved Example</h3>
    <p class="hint">
      The exact multinomial test evaluates whether observed counts across multiple categories
      match a hypothesized probability distribution. The p-value is computed by summing the
      probabilities of all possible outcomes that are as extreme or more extreme than the observed.
    </p>
    <div class="input-grid cols-1">
      <div>
        <label for="multi-ncats">Number of categories</label>
        <input id="multi-ncats" type="number" step="1" min="2" max="6" bind:value={multiNCats} />
      </div>
    </div>
    <label for="multi-labels">Category labels (comma-separated)</label>
    <input id="multi-labels" type="text" bind:value={multiLabels} />
    <label for="multi-obs">Observed counts (comma-separated)</label>
    <input id="multi-obs" type="text" bind:value={multiObs} />
    <label for="multi-exp">Expected probabilities (comma-separated, sum to 1)</label>
    <input id="multi-exp" type="text" bind:value={multiExp} />
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== STUDENT'S T-TEST ==================== -->
{#if testChoice === "Student's t-test (Independent)"}
  <div class="card">
    <h3>Student's t-Test (Independent) — Solved Example</h3>
    <p class="hint">Enter summary statistics or raw data for <b>two independent groups</b>:</p>
    <div class="radio-group">
      <label class="radio-row">
        <input type="radio" name="stt-mode" value="summary" bind:group={sttInputMode} />
        <span>Summary statistics</span>
      </label>
      <label class="radio-row">
        <input type="radio" name="stt-mode" value="raw" bind:group={sttInputMode} />
        <span>Raw data (comma-separated, two groups)</span>
      </label>
    </div>

    {#if sttInputMode === "summary"}
      <div class="input-grid cols-2">
        <div class="input-col">
          <label for="stt-n1">n₁</label>
          <input id="stt-n1" type="number" step="1" min="3" bind:value={sttN1} />
          <label for="stt-m1">Mean₁ (x̄₁)</label>
          <input id="stt-m1" type="number" step="0.1" bind:value={sttM1} />
          <label for="stt-s1">SD₁ (s₁)</label>
          <input id="stt-s1" type="number" step="0.1" min="0.01" bind:value={sttS1} />
        </div>
        <div class="input-col">
          <label for="stt-n2">n₂</label>
          <input id="stt-n2" type="number" step="1" min="3" bind:value={sttN2} />
          <label for="stt-m2">Mean₂ (x̄₂)</label>
          <input id="stt-m2" type="number" step="0.1" bind:value={sttM2} />
          <label for="stt-s2">SD₂ (s₂)</label>
          <input id="stt-s2" type="number" step="0.1" min="0.01" bind:value={sttS2} />
        </div>
      </div>
    {:else}
      <label for="stt-raw1">Group 1 data (comma-separated)</label>
      <textarea id="stt-raw1" rows="3" bind:value={sttRaw1}></textarea>
      <label for="stt-raw2">Group 2 data (comma-separated)</label>
      <textarea id="stt-raw2" rows="3" bind:value={sttRaw2}></textarea>
    {/if}

    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== WELCH'S T-TEST ==================== -->
{#if testChoice === "Welch's t-test (Independent, Unequal Variances)"}
  <div class="card">
    <h3>Welch's t-Test (Unequal Variances) — Solved Example</h3>
    <p class="hint">Enter summary statistics or raw data for <b>two independent groups</b>:</p>
    <div class="radio-group">
      <label class="radio-row">
        <input type="radio" name="welch-mode" value="summary" bind:group={welchInputMode} />
        <span>Summary statistics</span>
      </label>
      <label class="radio-row">
        <input type="radio" name="welch-mode" value="raw" bind:group={welchInputMode} />
        <span>Raw data (comma-separated, two groups)</span>
      </label>
    </div>

    {#if welchInputMode === "summary"}
      <div class="input-grid cols-2">
        <div class="input-col">
          <label for="welch-n1">n₁</label>
          <input id="welch-n1" type="number" step="1" min="3" bind:value={welchN1} />
          <label for="welch-m1">Mean₁ (x̄₁)</label>
          <input id="welch-m1" type="number" step="0.1" bind:value={welchM1} />
          <label for="welch-s1">SD₁ (s₁)</label>
          <input id="welch-s1" type="number" step="0.1" min="0.01" bind:value={welchS1} />
        </div>
        <div class="input-col">
          <label for="welch-n2">n₂</label>
          <input id="welch-n2" type="number" step="1" min="3" bind:value={welchN2} />
          <label for="welch-m2">Mean₂ (x̄₂)</label>
          <input id="welch-m2" type="number" step="0.1" bind:value={welchM2} />
          <label for="welch-s2">SD₂ (s₂)</label>
          <input id="welch-s2" type="number" step="0.1" min="0.01" bind:value={welchS2} />
        </div>
      </div>
    {:else}
      <label for="welch-raw1">Group 1 data (comma-separated)</label>
      <textarea id="welch-raw1" rows="3" bind:value={welchRaw1}></textarea>
      <label for="welch-raw2">Group 2 data (comma-separated)</label>
      <textarea id="welch-raw2" rows="3" bind:value={welchRaw2}></textarea>
    {/if}

    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== YUEN'S T-TEST ==================== -->
{#if testChoice === "Yuen's Trimmed t-test"}
  <div class="card">
    <h3>Yuen's Trimmed t-Test — Solved Example</h3>
    <p class="hint">
      Yuen's test compares trimmed means of two independent groups.
      It trims a proportion <em>γ</em> of observations from each tail, reducing the influence of outliers.
    </p>
    <div class="slider-row">
      <label for="yuen-gamma">Trimming proportion (γ)</label>
      <input id="yuen-gamma" type="range" min="0.05" max="0.25" step="0.05" bind:value={yuenGamma} />
      <span class="slider-val">{yuenGamma.toFixed(2)}</span>
    </div>
    <label for="yuen-raw1">Group 1 data (comma-separated)</label>
    <textarea id="yuen-raw1" rows="3" bind:value={yuenRaw1}></textarea>
    <label for="yuen-raw2">Group 2 data (comma-separated)</label>
    <textarea id="yuen-raw2" rows="3" bind:value={yuenRaw2}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== PAIRED T-TEST ==================== -->
{#if testChoice === "Paired t-test"}
  <div class="card">
    <h3>Paired t-Test — Solved Example</h3>
    <p class="hint">Enter paired (before/after) data:</p>
    <div class="radio-group">
      <label class="radio-row">
        <input type="radio" name="ptt-mode" value="raw" bind:group={pttInputMode} />
        <span>Raw paired data (two columns)</span>
      </label>
      <label class="radio-row">
        <input type="radio" name="ptt-mode" value="summary" bind:group={pttInputMode} />
        <span>Summary of differences</span>
      </label>
    </div>

    {#if pttInputMode === "summary"}
      <div class="input-grid cols-3">
        <div>
          <label for="ptt-dbar">Mean difference (d̄)</label>
          <input id="ptt-dbar" type="number" step="0.1" bind:value={pttDbar} />
        </div>
        <div>
          <label for="ptt-sd">SD of differences (s_d)</label>
          <input id="ptt-sd" type="number" step="0.1" min="0.01" bind:value={pttSd} />
        </div>
        <div>
          <label for="ptt-n">Number of pairs (n)</label>
          <input id="ptt-n" type="number" step="1" min="2" bind:value={pttN} />
        </div>
      </div>
    {:else}
      <label for="ptt-before">Before / Control (comma-separated)</label>
      <textarea id="ptt-before" rows="3" bind:value={pttBefore}></textarea>
      <label for="ptt-after">After / Treatment (comma-separated)</label>
      <textarea id="ptt-after" rows="3" bind:value={pttAfter}></textarea>
    {/if}

    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== SIGN TEST ==================== -->
{#if testChoice === "Sign Test (Paired)"}
  <div class="card">
    <h3>Sign Test (Paired) — Solved Example</h3>
    <p class="hint">
      The Sign Test compares paired observations using only the <b>direction</b> (sign) of differences,
      ignoring magnitudes. It tests whether the median difference is zero.
    </p>
    <label for="psign-before">Before / Control (comma-separated)</label>
    <textarea id="psign-before" rows="3" bind:value={psignBefore}></textarea>
    <label for="psign-after">After / Treatment (comma-separated)</label>
    <textarea id="psign-after" rows="3" bind:value={psignAfter}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== WILCOXON PAIRED ==================== -->
{#if testChoice === "Wilcoxon Signed-Rank Test"}
  <div class="card">
    <h3>Wilcoxon Signed-Rank Test (Paired) — Solved Example</h3>
    <p class="hint">
      The Wilcoxon Signed-Rank Test compares paired observations using both the <b>direction</b> and
      <b>magnitude</b> of differences (via ranks). It is the non-parametric alternative to the paired t-test.
    </p>
    <label for="wilsign-before">Before / Control (comma-separated)</label>
    <textarea id="wilsign-before" rows="3" bind:value={wilsignBefore}></textarea>
    <label for="wilsign-after">After / Treatment (comma-separated)</label>
    <textarea id="wilsign-after" rows="3" bind:value={wilsignAfter}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== SOLUTION OUTPUT ==================== -->
{#if steps.length > 0}
  <div class="solution-section">
    <h3>Solution</h3>
    <hr class="split-hr" />

    {#each steps as step}
      <div class="step">
        <div class="step-header">
          <span class="step-num">Step {step.num}:</span>
          <span class="step-title">{step.title}</span>
        </div>
        {#if step.formula}
          <div class="step-formula">
            <RichText text={step.formula} />
          </div>
        {/if}
        {#if step.subresult}
          <div class="step-subresult">
            <RichText text={step.subresult} />
          </div>
        {/if}
        {#if step.table}
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  {#each step.table.columns as col}
                    <th>{col}</th>
                  {/each}
                </tr>
              </thead>
              <tbody>
                {#each step.table.data as row}
                  <tr>
                    {#each row as cell}
                      <td>{cell}</td>
                    {/each}
                  </tr>
                {/each}
              </tbody>
            </table>
            {#if step.csv_data}
              <button
                class="csv-btn"
                onclick={() => downloadCsv(step.csv_data!, step.csv_filename || "table.csv")}
              >
                Download as CSV
              </button>
            {/if}
          </div>
        {/if}
      </div>
    {/each}

    <hr class="split-hr" />

    {#if summary}
      <h3>Summary of Results</h3>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              {#each summary.columns as col}
                <th>{col}</th>
              {/each}
            </tr>
          </thead>
          <tbody>
            {#each summary.data as row}
              <tr>
                {#each row as cell}
                  <td>{cell}</td>
                {/each}
              </tr>
            {/each}
          </tbody>
        </table>
        {#if summaryCsv}
          <button
            class="csv-btn"
            onclick={() => downloadCsv(summaryCsv, summaryCsvFilename)}
          >
            Download as CSV
          </button>
        {/if}
      </div>
    {/if}
  </div>
{/if}

<style>
  .hint {
    color: var(--muted);
    font-size: 14px;
    margin-top: 4px;
  }

  label {
    display: block;
    font-size: 12px;
    color: var(--muted);
    margin: 10px 0 3px;
    text-transform: uppercase;
    letter-spacing: 0.03em;
  }

  select,
  input[type="text"] {
    width: 100%;
    box-sizing: border-box;
  }

  textarea {
    width: 100%;
    box-sizing: border-box;
    resize: vertical;
    font-family: var(--font-mono);
    font-size: 13px;
    padding: 8px 10px;
    border-radius: var(--radius);
    border: 1px solid var(--border-soft);
    background: rgba(255, 255, 255, 0.04);
    color: var(--text);
  }

  textarea:focus {
    outline: 1px solid var(--accent);
    border-color: var(--accent);
  }

  .input-grid {
    display: grid;
    gap: 8px;
    margin-bottom: 8px;
  }

  .input-grid.cols-4 {
    grid-template-columns: repeat(4, 1fr);
  }

  .input-grid.cols-3 {
    grid-template-columns: repeat(3, 1fr);
  }

  .input-grid.cols-2 {
    grid-template-columns: repeat(2, 1fr);
  }

  .input-grid.cols-1 {
    grid-template-columns: 1fr;
  }

  .input-col {
    display: flex;
    flex-direction: column;
  }

  .radio-group {
    display: flex;
    gap: 16px;
    margin: 8px 0;
  }

  .radio-row {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    font-size: 13px;
    text-transform: none;
    letter-spacing: 0;
    color: var(--text);
    margin: 6px 0;
  }

  .radio-row input {
    margin-top: 2px;
  }

  .calc-btn {
    margin-top: 14px;
    width: 100%;
  }

  .slider-row {
    display: flex;
    align-items: center;
    gap: 10px;
    margin: 10px 0;
  }

  .slider-row label {
    margin: 0;
    white-space: nowrap;
  }

  .slider-row input[type="range"] {
    flex: 1;
    min-width: 0;
    height: 6px;
    -webkit-appearance: none;
    appearance: none;
    background: var(--border-soft);
    border-radius: 3px;
    outline: none;
  }

  .slider-row input[type="range"]::-webkit-slider-thumb {
    -webkit-appearance: none;
    appearance: none;
    width: 16px;
    height: 16px;
    border-radius: 50%;
    background: var(--accent);
    cursor: pointer;
  }

  .slider-val {
    min-width: 40px;
    text-align: right;
    font-size: 13px;
    font-weight: 600;
    color: var(--accent);
    font-variant-numeric: tabular-nums;
  }

  .solution-section {
    margin-top: 18px;
  }

  .solution-section h3 {
    margin: 0 0 12px;
  }

  .split-hr {
    margin: 18px 0;
    border: none;
    border-top: 1px solid var(--border-soft);
  }

  .step {
    margin-bottom: 16px;
    padding: 12px 14px;
    border: 1px solid rgba(200, 200, 255, 0.12);
    border-radius: var(--radius);
    background: rgba(50, 50, 50, 0.03);
  }

  .step-header {
    margin-bottom: 6px;
  }

  .step-num {
    font-weight: 700;
    color: var(--accent);
    margin-right: 4px;
  }

  .step-title {
    font-weight: 600;
    color: var(--text);
  }

  .step-formula {
    margin: 6px 0;
  }

  .step-subresult {
    margin: 6px 0;
    color: var(--muted);
    font-size: 14px;
  }

  .step-subresult :global(blockquote) {
    margin: 4px 0;
    padding-left: 12px;
    border-left: 3px solid var(--accent);
    color: var(--text);
  }

  .table-wrap {
    overflow-x: auto;
    margin: 10px 0;
  }

  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 14px;
  }

  th {
    text-align: left;
    padding: 6px 10px;
    border-bottom: 2px solid var(--border-soft);
    font-weight: 600;
    color: var(--muted);
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }

  td {
    padding: 5px 10px;
    border-bottom: 1px solid var(--border-soft);
    color: var(--text);
    font-variant-numeric: tabular-nums;
  }

  .csv-btn {
    margin-top: 8px;
    font-size: 12px;
    padding: 5px 14px;
    border-radius: var(--radius);
    background: rgba(77, 163, 255, 0.12);
    color: var(--text);
    border: 1px solid rgba(77, 163, 255, 0.3);
  }

  .csv-btn:hover {
    background: rgba(77, 163, 255, 0.22);
  }

  h3 {
    margin: 0;
    font-size: 16px;
    color: var(--amber);
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }

  @media (max-width: 800px) {
    .input-grid.cols-4,
    .input-grid.cols-3,
    .input-grid.cols-2 {
      grid-template-columns: 1fr;
    }
  }
</style>
