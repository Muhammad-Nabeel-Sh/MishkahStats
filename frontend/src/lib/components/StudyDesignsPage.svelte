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
        `/api/study-designs/detail?name=${encodeURIComponent(d.name)}`,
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
          "\\text{RR} = \\dfrac{\\left(\\dfrac{a}{a+b}\\right)}{\\left(\\dfrac{c}{c+d}\\right)}",
          "\\text{RD} = \\dfrac{a}{a+b} - \\dfrac{c}{c+d}",
          "\\text{NNT} = \\dfrac{1}{\\left|\\text{RD}\\right|}",
        ],
        description:
          "For a binary outcome, the effect is summarized by the risk ratio (RR), the absolute risk difference (RD), and the number needed to treat (NNT).",
        params:
          "- $a$: number exposed with the event (treatment group with outcome)\n- $b$: number exposed without the event\n- $c$: number unexposed with the event (control group with outcome)\n- $d$: number unexposed without the event\n- $a+b$: total treatment group size\n- $c+d$: total control group size\n- $RR$: ratio of event risks between treatment and control\n- $RD$: arithmetic difference in event risk\n- $NNT$: number of patients that must be treated to prevent one additional event",
        widget: "binary_2x2",
        defaults: { a: 40, b: 60, c: 20, d: 80 },
      },
      "Prospective Cohort Study": {
        title: "Cumulative Incidence & Relative Risk",
        formulas: [
          "\\text{CI}_e = \\dfrac{a}{a+b}",
          "\\text{CI}_u = \\dfrac{c}{c+d}",
          "\\text{RR} = \\dfrac{\\text{CI}_e}{\\text{CI}_u}",
          "\\text{AR} = \\text{CI}_e - \\text{CI}_u",
        ],
        description:
          "Cumulative incidence in the exposed group versus the unexposed group, the relative risk (RR), and the attributable risk (AR).",
        params:
          "- $a$: exposed participants who develop the outcome\n- $b$: exposed participants who remain free of the outcome\n- $c$: unexposed participants who develop the outcome\n- $d$: unexposed participants who remain free of the outcome\n- $CI_e$: cumulative incidence (risk) in the exposed group\n- $CI_u$: cumulative incidence (risk) in the unexposed group\n- $RR$: relative risk, the ratio of the two incidences (RR > 1 implies increased risk in the exposed)\n- $AR$: attributable risk, the difference giving the excess risk attributable to exposure",
        widget: "binary_2x2",
        defaults: { a: 40, b: 60, c: 20, d: 80 },
      },
      "Retrospective Cohort Study": {
        title: "Relative Risk & Odds Ratio",
        formulas: [
          "\\text{RR} = \\dfrac{\\left(\\dfrac{a}{a+b}\\right)}{\\left(\\dfrac{c}{c+d}\\right)}",
          "\\text{OR} = \\dfrac{a/c}{b/d} = \\dfrac{ad}{bc}",
        ],
        description:
          "Both the relative risk (RR) and the odds ratio (OR) can be estimated in a retrospective cohort study when the sampling frame and full denominators are known.",
        params:
          "- $a$: exposed with the outcome\n- $b$: exposed without the outcome\n- $c$: unexposed with the outcome\n- $d$: unexposed without the outcome\n- $a+b$, $c+d$: full group denominators used by the relative risk\n- $RR$: relative risk, using the full group denominators\n- $OR$: odds ratio, expressing the odds of the outcome in each exposure group as a ratio",
        widget: "binary_2x2",
        defaults: { a: 40, b: 60, c: 20, d: 80 },
      },
      "Case-Control Study": {
        title: "Odds Ratio",
        formulas: [
          "\\text{OR} = \\dfrac{a/c}{b/d} = \\dfrac{ad}{bc}",
        ],
        description:
          "In a case-control study, the odds ratio (OR) is the only valid measure of association because cases and controls are sampled separately, so risks cannot be estimated.",
        params:
          "- $a$: cases exposed\n- $b$: controls exposed\n- $c$: cases unexposed\n- $d$: controls unexposed\n- $OR$: odds ratio, which approximates the relative risk when the outcome is rare; $OR > 1$ indicates the exposure is associated with a higher odds of being a case",
        widget: "binary_or",
        defaults: { a: 30, b: 10, c: 20, d: 40 },
      },
      "Nested Case-Control Study": {
        title: "Conditional Odds Ratio",
        formulas: [
          "\\text{OR}_{\\text{MLE}} = \\dfrac{ad}{bc}",
          "\\text{OR}_{\\text{MH}} = \\dfrac{\\sum_i \\dfrac{a_i d_i}{N_i}}{\\sum_i \\dfrac{b_i c_i}{N_i}}",
        ],
        description:
          "The odds ratio is estimated from matched sets drawn within a cohort. The Mantel-Haenszel estimator pools information across matched strata.",
        params:
          "- $a_i$: exposed cases within stratum/match set $i$\n- $b_i$: exposed controls within stratum $i$\n- $c_i$: unexposed cases within stratum $i$\n- $d_i$: unexposed controls within stratum $i$\n- $N_i = a_i + b_i + c_i + d_i$: total observations in stratum $i$\n- $OR_{MLE}$: conditional maximum-likelihood estimate of the odds ratio\n- $OR_{MH}$: Mantel-Haenszel estimate pooling across strata, each weighted by its total $N_i$",
        widget: "binary_or",
        defaults: { a: 30, b: 10, c: 20, d: 40 },
      },
      "Cross-Sectional Study": {
        title: "Prevalence & Prevalence Ratio",
        formulas: [
          "P = \\dfrac{\\text{cases}}{N}",
          "\\text{PR} = \\dfrac{P_{e}}{P_{u}}",
          "\\text{OR} = \\dfrac{ad}{bc}",
        ],
        description:
          "Prevalence (P), prevalence ratio (PR), and odds ratio (OR) are the typical association measures in a cross-sectional design.",
        params:
          "- $P$: point prevalence, the proportion of cases in the total surveyed population $N$\n- $N$: total surveyed population\n- $P_e$: prevalence among exposed participants\n- $P_u$: prevalence among unexposed participants\n- $a, b, c, d$: standard cell counts used for the odds ratio $ad/bc$",
        widget: "binary_2x2",
        defaults: { a: 40, b: 60, c: 20, d: 80 },
      },
      "Case Series / Case Report": {
        title: "Proportion & Confidence Interval",
        formulas: [
          "p = \\dfrac{k}{n}",
          "\\text{CI}_{\\text{Wilson}} = \\dfrac{p + \\dfrac{z^2}{2n} \\pm z\\sqrt{\\dfrac{p(1-p)}{n} + \\dfrac{z^2}{4n^2}}}{1 + \\dfrac{z^2}{n}}",
        ],
        description:
          "A case series reports the proportion of participants with a given outcome, accompanied by a Wilson confidence interval suitable for binomial proportions.",
        params:
          "- $k$: number of participants experiencing the outcome\n- $n$: total number of participants\n- $p = k/n$: observed proportion\n- $z$: standard normal critical value (e.g., 1.96 for a 95% confidence interval)\n- $CI_{Wilson}$: Wilson confidence interval, preferred over the normal approximation for small samples or proportions near 0 or 1",
        widget: "single_proportion",
        defaults: { n: 100, k: 30 },
      },
      "Crossover Trial": {
        title: "Mean Difference (Paired)",
        formulas: [
          "\\bar{d} = \\dfrac{1}{n}\\sum_{i=1}^{n}\\left(X_{i,A} - X_{i,B}\\right)",
          "t = \\dfrac{\\bar{d}}{s_d / \\sqrt{n}}",
          "d_z = \\dfrac{\\bar{d}}{s_d}",
        ],
        description:
          "Each participant serves as their own control. The paired t-test evaluates whether the mean within-person difference differs from zero.",
        params:
          "- $X_{i,A}$: outcome measurement for participant $i$ under treatment A\n- $X_{i,B}$: outcome measurement for participant $i$ under treatment B\n- $n$: number of participants\n- $\\bar{d}$: mean of the within-person differences\n- $s_d$: standard deviation of the within-person differences\n- $t$: the paired t-statistic\n- $d_z$: standardized mean difference (Cohen's $d_z$) for paired data",
        widget: "paired_continuous",
        defaults: { mean_diff: 5.0, sd_diff: 15.0, n: 30 },
      },
      "Factorial Design": {
        title: "Main Effects & Interaction",
        formulas: [
          "A_{\\text{effect}} = \\dfrac{1}{2}\\left(\\bar{Y}_{A+} - \\bar{Y}_{A-}\\right)",
          "AB_{\\text{int}} = \\dfrac{1}{2}\\left(\\bar{Y}_{A+B+} - \\bar{Y}_{A+B-} - \\bar{Y}_{A-B+} + \\bar{Y}_{A-B-}\\right)",
        ],
        description:
          "Factorial designs estimate the main effect of each factor and their interaction using the differences between cell means.",
        params:
          "- $\\bar{Y}_{A+}$: mean outcome when factor A is present (averaged over B)\n- $\\bar{Y}_{A-}$: mean outcome when factor A is absent (averaged over B)\n- $\\bar{Y}_{A+B+}$, $\\bar{Y}_{A+B-}$, $\\bar{Y}_{A-B+}$, $\\bar{Y}_{A-B-}$: means of the four factor-level combinations\n- $A_{effect}$: main effect of factor A\n- $AB_{int}$: interaction, measuring how the effect of A depends on the level of B",
        widget: "factorial_2x2",
        defaults: { y11: 65, y10: 55, y01: 50, y00: 45 },
      },
      "Diagnostic Accuracy Study": {
        title: "Sensitivity & Specificity",
        formulas: [
          "\\text{Se} = \\dfrac{TP}{TP + FN} \\qquad \\text{Sp} = \\dfrac{TN}{TN + FP}",
          "\\text{PPV} = \\dfrac{TP}{TP + FP} \\qquad \\text{NPV} = \\dfrac{TN}{TN + FN}",
          "\\text{LR}{+} = \\dfrac{\\text{Se}}{1 - \\text{Sp}} \\qquad \\text{LR}{-} = \\dfrac{1 - \\text{Se}}{\\text{Sp}}",
        ],
        description:
          "Sensitivity and specificity measure intrinsic test accuracy; PPV and NPV depend on disease prevalence; likelihood ratios combine both dimensions.",
        params:
          "- $TP$: true positives (diseased and test positive)\n- $TN$: true negatives (non-diseased and test negative)\n- $FP$: false positives\n- $FN$: false negatives\n- $\\text{Se}$: sensitivity, probability of a positive test among the diseased\n- $\\text{Sp}$: specificity\n- $\\text{PPV}$: positive predictive value\n- $\\text{NPV}$: negative predictive value\n- $\\text{LR+}$, $\\text{LR-}$: positive and negative likelihood ratios",
        widget: "diagnostic",
        defaults: { tp: 80, fp: 20, fn: 10, tn: 90 },
      },
      "Non-inferiority / Equivalence Trial": {
        title: "Non-inferiority Margin & CI",
        formulas: [
          "\\Delta = p_{\\text{new}} - p_{\\text{control}}",
          "H_0:\\; \\Delta \\leq -\\delta \\qquad H_1:\\; \\Delta > -\\delta",
        ],
        description:
          "Non-inferiority is declared when the lower bound of the confidence interval for the treatment difference exceeds the pre-specified margin. Equivalence requires the entire confidence interval to lie within $\\pm\\delta$.",
        params:
          "- $p_{\\text{new}}$: event proportion in the new treatment arm\n- $p_{\\text{control}}$: event proportion in the control arm\n- $\\Delta$: observed difference between the two arms\n- $\\delta$: the pre-specified non-inferiority margin (the largest difference considered clinically acceptable)\n- $H_0$: null hypothesis (new treatment is worse by more than the margin)\n- $H_1$: alternative hypothesis (new treatment is not worse than the margin)",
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
        formulas: [
          "p = \\dfrac{r}{n}",
          "\\text{CI}_{\\text{Wilson}} = \\dfrac{p + \\dfrac{z^2}{2n} \\pm z\\sqrt{\\dfrac{p(1-p)}{n} + \\dfrac{z^2}{4n^2}}}{1 + \\dfrac{z^2}{n}}",
        ],
        description:
          "The primary endpoint is typically the proportion of patients achieving a pre-defined response, reported with a Wilson confidence interval.",
        params:
          "- $r$: number of responders (patients meeting the pre-defined response criteria)\n- $n$: total number of patients treated\n- $p = r/n$: observed response rate\n- $z$: the standard normal critical value (1.96 for 95% confidence)",
        widget: "single_proportion",
        defaults: { n: 100, k: 30 },
      },
      "Cluster Randomized Trial (CRT)": {
        title: "Intracluster Correlation & Design Effect",
        formulas: [
          "\\text{ICC} = \\dfrac{\\sigma_b^2}{\\sigma_b^2 + \\sigma_w^2}",
          "\\text{DE} = 1 + (m - 1) \\cdot \\text{ICC}",
          "n_{\\text{eff}} = \\dfrac{n}{\\text{DE}}",
        ],
        description:
          "The intracluster correlation coefficient (ICC) measures within-cluster similarity; the design effect (DE) inflates the sample size required to account for clustering.",
        params:
          "- $\\sigma_b^2$: between-cluster variance\n- $\\sigma_w^2$: within-cluster variance\n- $\\text{ICC}$: intracluster correlation coefficient — the ratio of between-cluster to total variance\n- $m$: average cluster size\n- $\\text{DE}$: design effect, which inflates the required sample size to account for clustering\n- $n$: nominal sample size assuming independence\n- $n_{\\text{eff}}$: effective sample size after accounting for clustering",
        widget: "icc_calculator",
        defaults: { icc: 0.05, m: 20, n: 400 },
      },
      "Stepped Wedge Design": {
        title: "Time-Adjusted Treatment Effect",
        formulas: [
          "\\log\\left(\\dfrac{p_{ij}}{1 - p_{ij}}\\right) = \\beta_0 + \\beta_1 X_{ij} + \\theta_t + u_i",
        ],
        description:
          "In a stepped wedge design, the treatment effect is estimated from a mixed-effects logistic model that adjusts for calendar time and cluster random effects.",
        params:
          "- $p_{ij}$: probability of the outcome for individual $j$ in cluster $i$\n- $X_{ij}$: indicator of whether cluster $i$ has received the intervention by that period\n- $\\beta_1$: the (log-odds) treatment effect\n- $\\beta_0$: the intercept\n- $\\theta_t$: a fixed effect for calendar period $t$\n- $u_i$: a random intercept capturing between-cluster heterogeneity",
        widget: "binary_2x2",
        defaults: { a: 40, b: 60, c: 20, d: 80 },
      },
      "Systematic Review": {
        title: "Summary Effect Size",
        formulas: [
          "\\bar{\\theta} = \\dfrac{\\sum_i w_i \\, \\theta_i}{\\sum_i w_i}",
          "w_i = \\dfrac{1}{v_i + \\tau^2}",
        ],
        description:
          "Individual study effects are weighted by precision. Under a random-effects model, the between-study variance $\\tau^2$ accounts for heterogeneity.",
        params:
          "- $\\theta_i$: effect-size estimate (e.g., standardized mean difference, log odds ratio) from study $i$\n- $v_i$: within-study sampling variance of study $i$\n- $w_i$: the study weight\n- $\\tau^2$: between-study variance (random-effects model; $\\tau^2 = 0$ under fixed effects)\n- $\\bar{\\theta}$: the overall pooled summary effect",
        widget: "meta_forest",
        defaults: {},
      },
      "Meta-Analysis": {
        title: "Pooled Effect & Heterogeneity",
        formulas: [
          "\\bar{\\theta}_{\\text{FE}} = \\dfrac{\\sum_i w_i \\, \\theta_i}{\\sum_i w_i}, \\quad w_i = \\dfrac{1}{v_i}",
          "\\bar{\\theta}_{\\text{RE}} = \\dfrac{\\sum_i w_i^* \\, \\theta_i}{\\sum_i w_i^*}, \\quad w_i^* = \\dfrac{1}{v_i + \\hat{\\tau}^2}",
          "I^2 = \\dfrac{Q - (k - 1)}{Q} \\times 100\\%",
        ],
        description:
          "Fixed-effect (FE) and random-effects (RE) pooled estimates with weights defined by inverse variance; $I^2$ quantifies the proportion of variation due to heterogeneity.",
        params:
          "- $\\theta_i$: effect estimate from study $i$\n- $v_i$: within-study variance\n- $w_i$: fixed-effect inverse-variance weight\n- $w_i^*$: random-effects inverse-variance weight\n- $\\hat{\\tau}^2$: estimated between-study variance\n- $Q$: Cochran's heterogeneity statistic\n- $k$: number of studies\n- $I^2$: proportion of total variation due to heterogeneity, ranging from 0% (none) to 100% (all variation due to between-study differences)",
        widget: "meta_forest",
        defaults: {},
      },
      "Narrative Review": {
        title: "Narrative Synthesis",
        formulas: [],
        description: "A narrative review synthesizes findings qualitatively.",
        params:
          "Because a narrative review integrates evidence thematically rather than quantitatively, no single statistical formula applies. Synthesis is described narratively, and any reported effect sizes are taken directly from the original studies.",
        widget: "descriptive_only",
        defaults: {},
      },
      "Scoping Review": {
        title: "Evidence Mapping",
        formulas: [],
        description:
          "Scoping reviews map the literature without quantitative synthesis.",
        params:
          "Scoping reviews report counts of studies, thematic summaries, and knowledge gaps rather than pooled effect sizes, so no single formula applies.",
        widget: "descriptive_only",
        defaults: {},
      },
      "Pilot / Feasibility Study": {
        title: "Feasibility Metrics",
        formulas: [
          "\\text{Recruitment Rate} = \\dfrac{\\text{enrolled}}{\\text{eligible} \\times \\text{time}}",
          "\\text{Retention Rate} = \\dfrac{\\text{completed}}{\\text{enrolled}}",
          "\\text{Fidelity} = \\dfrac{\\text{sessions delivered}}{\\text{sessions planned}}",
        ],
        description:
          "Pilot studies estimate feasibility parameters — recruitment, retention, and protocol fidelity — to inform the design of a definitive trial.",
        params:
          "- **enrolled**: number of participants actually enrolled\n- **eligible**: number of eligible participants approached\n- **time**: the recruitment period in the chosen time units\n- **completed**: number of participants who complete follow-up\n- **fidelity**: delivery of planned vs actual protocol components",
        widget: "pilot_metrics",
        defaults: { eligible: 100, enrolled: 60, completed: 45 },
      },
      "Ecological Study": {
        title: "Standardized Mortality/Morbidity Ratio",
        formulas: [
          "\\text{SMR} = \\dfrac{O}{E}",
          "\\text{CI}_{\\text{Byar}} = \\left(O\\left(1 - \\dfrac{1}{9O} - \\dfrac{z}{3\\sqrt{O}}\\right)^3,\\; (O+1)\\left(1 - \\dfrac{1}{9(O+1)} + \\dfrac{z}{3\\sqrt{O+1}}\\right)^3\\right)",
        ],
        description:
          "The standardized mortality (or morbidity) ratio compares observed events (O) to expected events (E) derived from a reference population's rates.",
        params:
          "- $O$: observed number of events in the study population\n- $E$: expected number of events were the reference rates applied to the same person-time\n- $z$: the standard normal critical value (1.96 for 95% confidence)\n- $\\text{SMR} = O/E$: standardized mortality ratio; a value above 1 indicates more events than expected\n- $CI_{Byar}$: an exact Poisson-based confidence interval for the SMR",
        widget: "ecological_smr",
        defaults: { observed: 120, expected: 100 },
      },
      "Critical Review": {
        title: "Critical Appraisal",
        formulas: [],
        description:
          "Critical reviews evaluate the quality and strength of existing evidence.",
        params:
          "Critical appraisals assess individual studies for bias, relevance, and methodological rigor rather than pooling results, so no single formula applies.",
        widget: "descriptive_only",
        defaults: {},
      },
      "State-of-the-Art Review": {
        title: "Current State Synthesis",
        formulas: [],
        description:
          "State-of-the-art reviews summarize the current knowledge landscape.",
        params:
          "These reviews highlight trends, controversies, and future directions rather than pooling quantitative outcomes, so no single formula applies.",
        widget: "descriptive_only",
        defaults: {},
      },
      "Screening Program Study": {
        title: "Predictive Values, Detection & False Positives",
        formulas: [
          "\\text{PPV} = \\dfrac{\\text{Se} \\times P}{(\\text{Se} \\times P) + (1-\\text{Sp})(1-P)}",
          "\\text{NPV} = \\dfrac{\\text{Sp} \\times (1-P)}{(\\text{Sp} \\times (1-P)) + (1-\\text{Se})P}",
          "\\text{False Positive Rate} = (1-\\text{Sp})(1-P)",
          "\\text{Detection Rate} = \\text{Se} \\times P",
        ],
        description:
          "In a screening context the positive predictive value (PPV) is computed from the test's sensitivity and specificity together with the disease prevalence P. Because prevalence is typically low, even highly specific tests generate many false positives.",
        params:
          "- $\\text{Se}$: sensitivity, probability a diseased person tests positive\n- $\\text{Sp}$: specificity, probability a non-diseased person tests negative\n- $P$: prevalence of the condition in the screened population\n- $\\text{PPV}$: proportion of positive results that are true positives (depends on prevalence)\n- $\\text{NPV}$: proportion of negative results that are true negatives\n- $1-\\text{Sp}$: false-positive rate of the test among non-diseased people",
        widget: "screening",
        defaults: { se: 0.85, sp: 0.95, prev: 0.05 },
      },
      "Economic Evaluation (Health Economics)": {
        title: "Incremental Cost-Effectiveness & Net Monetary Benefit",
        formulas: [
          "\\text{ICER} = \\dfrac{C_{\\text{new}} - C_{\\text{control}}}{Q_{\\text{new}} - Q_{\\text{control}}}",
          "\\text{NMB} = (Q_{\\text{new}} - Q_{\\text{control}}) \\times \\lambda - (C_{\\text{new}} - C_{\\text{control}})",
        ],
        description:
          "The incremental cost-effectiveness ratio (ICER) compares the additional cost against the additional health gain (QALYs). Net monetary benefit (NMB) translates the gain into monetary terms using the willingness-to-pay threshold lambda.",
        params:
          "- $C_{\\text{new}}$: total cost of the new intervention (thousands)\n- $C_{\\text{control}}$: total cost of the comparator (thousands)\n- $Q_{\\text{new}}$: health gain (e.g., QALYs) of the new intervention\n- $Q_{\\text{control}}$: health gain of the comparator\n- $\\lambda$: willingness-to-pay threshold per unit of health gain (cost per QALY, thousands)\n- $\\text{ICER}$: incremental cost per QALY gained; below the threshold the intervention is cost-effective\n- $\\text{NMB}$: net monetary benefit; positive values favour the new intervention",
        widget: "economic_evaluation",
        defaults: {
          cost_new: 120,
          cost_ctrl: 60,
          qaly_new: 8.5,
          qaly_ctrl: 6,
          lambda: 50,
        },
      },
      "N-of-1 Trial": {
        title: "Within-Patient Mean Difference (Paired)",
        formulas: [
          "\\bar{d} = \\dfrac{1}{k}\\sum_{j=1}^{k}(X_{j,\\text{active}} - X_{j,\\text{placebo}})",
          "t = \\dfrac{\\bar{d}}{s_d / \\sqrt{k}}",
        ],
        description:
          "An N-of-1 trial records repeated crossovers within a single patient. Each pair contributes a within-patient difference, and the paired test evaluates whether the mean benefit of the active treatment exceeds placebo for that individual.",
        params:
          "- $k$: number of paired (crossover) observations for the single patient\n- $X_{j,\\text{active}}$: outcome under the active treatment in pair $j$\n- $X_{j,\\text{placebo}}$: outcome under placebo in pair $j$\n- $\\bar{d}$: mean within-patient difference\n- $s_d$: standard deviation of the differences\n- $t$: the paired t-statistic assessing the active treatment in this patient",
        widget: "paired_continuous",
        defaults: { mean_diff: 1.5, sd_diff: 2.1, n: 10 },
      },
      "Case-Crossover Study": {
        title: "Conditional Odds Ratio (Discordant Pairs)",
        formulas: [
          "\\text{OR} = \\dfrac{b}{c}",
          "\\text{SE}(\\ln \\text{OR}) = \\sqrt{\\dfrac{1}{b} + \\dfrac{1}{c}}",
        ],
        description:
          "In a case-crossover design, each case serves as their own control across time. Exposure is compared between the hazard period (just before the event) and control periods, yielding a matched-pairs (McNemar-type) odds ratio.",
        params:
          "- $b$: number of pairs where the case was exposed only during the hazard period\n- $c$: number of pairs where the case was exposed only during a control period\n- $\\text{OR} = b/c$: conditional odds ratio; $\\text{OR} > 1$ indicates the transient exposure raises the odds of the event\n- $\\text{SE}(\\ln\\text{OR})$: standard error of the log odds ratio used to build the 95% confidence interval",
        widget: "case_crossover",
        defaults: { b: 40, c: 20 },
      },
      "Network Meta-Analysis": {
        title: "Indirect (Bucher) Comparison",
        formulas: [
          "\\ln \\text{OR}_{AB} = \\ln \\text{OR}_{AC} - \\ln \\text{OR}_{BC}",
          "\\text{SE}(\\ln \\text{OR}_{AB}) = \\sqrt{SE_{AC}^2 + SE_{BC}^2}",
        ],
        description:
          "A network meta-analysis pools direct and indirect evidence across multiple treatments. When two treatments A and B each have trials against a common comparator C, the Bucher method derives an indirect comparison with adjusted variance.",
        params:
          "- $\\text{OR}_{AC}$: effect (odds ratio) of A against the common comparator C\n- $\\text{OR}_{BC}$: effect (odds ratio) of B against C\n- $SE_{AC}$, $SE_{BC}$: standard errors of the log odds ratios\n- $\\text{OR}_{AB} = \\text{OR}_{AC}/\\text{OR}_{BC}$: derived indirect effect of A relative to B\n- $\\text{SE}(\\ln \\text{OR}_{AB})$: adjusted standard error of the indirect comparison",
        widget: "indirect_comparison",
        defaults: { or_ac: 1.5, or_bc: 0.8, se_ac: 0.25, se_bc: 0.25 },
      },
      "Difference-in-Differences (Natural Experiment)": {
        title: "Difference-in-Differences Estimator",
        formulas: [
          "\\hat{\\delta}_{DiD} = (\\bar{Y}_{T,\\text{post}} - \\bar{Y}_{T,\\text{pre}}) - (\\bar{Y}_{C,\\text{post}} - \\bar{Y}_{C,\\text{pre}})",
        ],
        description:
          "The difference-in-differences (DiD) estimator compares the change in outcome over time in the exposed/treated group with the concurrent change in an untreated comparison group, removing any parallel time trend shared by both groups.",
        params:
          "- $\\bar{Y}_{T,\\text{pre}}$, $\\bar{Y}_{T,\\text{post}}$: treated-group mean outcome before and after the policy\n- $\\bar{Y}_{C,\\text{pre}}$, $\\bar{Y}_{C,\\text{post}}$: comparison-group mean outcome before and after\n- $\\hat{\\delta}_{DiD}$: the causal effect estimate of the intervention",
        widget: "diff_in_diff",
        defaults: { y_treat_pre: 50, y_treat_post: 62, y_ctrl_pre: 52, y_ctrl_post: 54 },
      },
      "Decision-Analytic (Markov) Modeling": {
        title: "Three-State Cohort Markov Model",
        formulas: [
          "\\text{QALYs} = \\sum_{t=1}^{T} (\\text{utility}_{t} \\times \\text{alive}_{t})",
          "\\text{Cost} = \\sum_{t=1}^{T} (\\text{cost}_{t} \\times \\text{alive}_{t})",
        ],
        description:
          "A Markov (state-transition) model tracks a hypothetical cohort across mutually exclusive health states over successive cycles, accumulating utilities (QALYs) and costs. It is the standard framework for cost-effectiveness and health-technology assessment.",
        params:
          "- $\\text{Alive}_t$: proportion of the cohort alive at the start of cycle $t$\n- $p_{Well \\to Diseased}$: annual transition probability into the diseased state\n- $p_{Well \\to Dead}$: background annual mortality from the well state\n- $p_{Diseased \\to Dead}$: annual mortality while diseased\n- utility, cost: per-cycle quality-of-life weight and cost in each state\n- $T$: model time horizon in cycles",
        widget: "markov_model",
        defaults: {
          p_well_dis: 0.1,
          p_well_dead: 0.02,
          p_dis_well: 0.15,
          p_dis_dead: 0.05,
          util_well: 0.9,
          util_dis: 0.6,
          cost_well: 5,
          cost_dis: 20,
          cycles: 20,
        },
      },
      "Adaptive / Platform Trial": {
        title: "Adaptive Trial Design (no single outcome formula)",
        formulas: [],
        description:
          "Adaptive and platform trials modify design features (allocation ratio, arms, sample size) in response to accumulating data under pre-specified rules, while preserving type-I error. Because designs are tailored to each trial, there is no single outcome formula; interim analyses use group-sequential or Bayesian methods.",
        params:
          "There is no single formula: analyses are bespoke to the adaptation (group-sequential boundaries, alpha spending, Bayesian posterior rules, response-adaptive randomization), with operating characteristics established by simulation.",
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
                                        : key === "se" ||
                                            key === "sp" ||
                                            key === "prev" ||
                                            key === "se_ac" ||
                                            key === "se_bc" ||
                                            key === "util_well" ||
                                            key === "util_dis" ||
                                            key === "p_well_dis" ||
                                            key === "p_well_dead" ||
                                            key === "p_dis_well" ||
                                            key === "p_dis_dead"
                                          ? 1
                                          : key === "or_ac" || key === "or_bc"
                                            ? 3
                                            : key === "cycles"
                                              ? 100
                                              : key === "lambda"
                                                ? 200
                                                : key === "qaly_new" ||
                                                    key === "qaly_ctrl"
                                                  ? 50
                                                  : key === "mean_diff" ||
                                                      key === "sd_diff" ||
                                                      key === "cost_well" ||
                                                      key === "cost_dis"
                                                    ? 50
                                                    : key === "y11" ||
                                                        key === "y10" ||
                                                        key === "y01" ||
                                                        key === "y00" ||
                                                        key === "y_treat_pre" ||
                                                        key === "y_treat_post" ||
                                                        key === "y_ctrl_pre" ||
                                                        key === "y_ctrl_post"
                                                      ? 100
                                                      : 200}
                        step={key === "icc" ||
                        key === "margin" ||
                        key === "p_new" ||
                        key === "p_ctrl" ||
                        key === "se" ||
                        key === "sp" ||
                        key === "prev" ||
                        key === "se_ac" ||
                        key === "se_bc" ||
                        key === "or_ac" ||
                        key === "or_bc" ||
                        key === "util_well" ||
                        key === "util_dis" ||
                        key === "p_well_dis" ||
                        key === "p_well_dead" ||
                        key === "p_dis_well" ||
                        key === "p_dis_dead"
                          ? 0.01
                          : key === "cost_well" || key === "cost_dis"
                            ? 0.5
                            : key === "qaly_new" || key === "qaly_ctrl"
                              ? 0.1
                              : key === "mean_diff" ||
                                  key === "sd_diff" ||
                                  key === "y11" ||
                                  key === "y10" ||
                                  key === "y01" ||
                                  key === "y00" ||
                                  key === "y_treat_pre" ||
                                  key === "y_treat_post" ||
                                  key === "y_ctrl_pre" ||
                                  key === "y_ctrl_post"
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
