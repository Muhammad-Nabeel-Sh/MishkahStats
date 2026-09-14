<script lang="ts">
  import { onMount } from "svelte";
  import katex from "katex";
  import { latexModal } from "../latexModal.svelte";
  import RichText from "./RichText.svelte";

  // ── Types ───────────────────────────────────────────────────────────
  interface GlossaryEntry {
    term: string;
    definition: string;
    difficulty: "basic" | "intermediate" | "advanced";
    formula?: string;
    whenToUse?: string;
    commonMistakes?: string[];
    seeAlso?: string[];
    relatedCalculator?: { label: string; section: string; tab?: string };
  }

  interface GlossarySection {
    title: string;
    icon: string;
    color: string;
    entries: GlossaryEntry[];
  }

  // ── Section palette ─────────────────────────────────────────────────
  const SECTION_COLORS: Record<string, string> = {
    "Variable Types": "#6c8cff",
    "Descriptive Statistics": "#4ecdc4",
    "Data Visualization": "#a78bfa",
    "Study Designs": "#f59e0b",
    "Sampling & Research Design": "#f97316",
    "Hypothesis Testing": "#ef4444",
    "Distribution & Assumptions": "#ec4899",
    "Effect Size & Power": "#8b5cf6",
    "Correlation & Regression": "#06b6d4",
    "Reliability & Validity": "#10b981",
    "Clinical/Biostatistics": "#e11d48",
    "Survival Analysis": "#6366f1",
    "Bayesian Statistics": "#d946ef",
    "Missing Data": "#84cc16",
    "Epidemiology Measures": "#f43f5e",
    "Diagnostic Test Evaluation": "#0ea5e9",
    "Bias & Confounding": "#d97706",
    "Meta-Analysis Concepts": "#7c3aed",
  };

  // ── Glossary data ───────────────────────────────────────────────────
  const SECTIONS: GlossarySection[] = [
    {
      title: "Variable Types",
      icon: "📋",
      color: SECTION_COLORS["Variable Types"],
      entries: [
        {
          term: "Binary / Dichotomous",
          definition: "Two mutually exclusive and exhaustive categories with no order or magnitude (e.g., Male/Female, Pass/Fail, Alive/Dead). Only frequencies, proportions, and mode are meaningful.",
          difficulty: "basic",
          whenToUse: "When your outcome or predictor has exactly two categories.",
          commonMistakes: ["Treating binary variables as continuous for mean/SD calculations."],
          seeAlso: ["Categorical / Nominal", "Ordinal"],
        },
        {
          term: "Categorical / Nominal",
          definition: "Categories without any inherent order or numerical meaning. Arithmetic operations are invalid; only frequency counts, proportions, and mode are appropriate (e.g., Eye color, Blood type, Department).",
          difficulty: "basic",
          whenToUse: "When grouping observations into unordered categories.",
          seeAlso: ["Binary / Dichotomous", "Ordinal"],
        },
        {
          term: "Ordinal",
          definition: "Categories with a meaningful order but unequal or unknown intervals between them. The median and percentiles are appropriate; the mean is not (e.g., Likert scales, Pain severity, Education level).",
          difficulty: "basic",
          whenToUse: "When responses have a natural ranking but the spacing between ranks is unknown.",
          commonMistakes: ["Computing means on Likert-scale scores and treating the result as interval-level data."],
          seeAlso: ["Categorical / Nominal", "Continuous (Scale)"],
        },
        {
          term: "Discrete (Count)",
          definition: "Whole-number values representing countable quantities, often with a true zero. May follow a Poisson or negative binomial distribution (e.g., Number of teeth, Number of hospital visits).",
          difficulty: "basic",
          whenToUse: "When the outcome is a count of events or occurrences.",
          seeAlso: ["Continuous (Scale)", "Poisson Distribution"],
          relatedCalculator: { label: "Poisson Calculator", section: "distributions", tab: "poisson" },
        },
        {
          term: "Continuous (Scale)",
          definition: "Values that can theoretically take any magnitude within a range, measured on a continuum. Parametric tests are appropriate when normally distributed (e.g., Height, Blood pressure, Serum cholesterol, Temperature).",
          difficulty: "basic",
          whenToUse: "When measurements can take any value within a range, including decimals.",
          seeAlso: ["Discrete (Count)", "Normality"],
        },
        {
          term: "Dependent (Outcome)",
          definition: "The variable being measured, tested, or predicted — the \"effect\" or \"response\" in a research question (Y variable in regression).",
          difficulty: "basic",
          seeAlso: ["Independent (Predictor)", "Regression"],
        },
        {
          term: "Independent (Predictor)",
          definition: "The variable being manipulated, exposed, or used to predict — the \"cause\" or \"exposure\" (X variable in regression).",
          difficulty: "basic",
          seeAlso: ["Dependent (Outcome)", "Regression"],
        },
      ],
    },
    {
      title: "Descriptive Statistics",
      icon: "📊",
      color: SECTION_COLORS["Descriptive Statistics"],
      entries: [
        {
          term: "Mean",
          definition: "The arithmetic average (sum divided by n). Sensitive to outliers and skewness. Best used for symmetric, normally distributed data. In a normal distribution, mean ≈ median.",
          difficulty: "basic",
          formula: "\\bar{x} = \\frac{1}{n}\\sum_{i=1}^{n}x_i",
          whenToUse: "When data are symmetric and continuous with no extreme outliers.",
          commonMistakes: ["Using the mean for skewed distributions — prefer the median."],
          seeAlso: ["Median", "Mode", "Standard Deviation (SD)"],
        },
        {
          term: "Median",
          definition: "The 50th percentile — the middle value when data are sorted. Robust to outliers and skewness. Preferred measure of central tendency for ordinal or non-normal data.",
          difficulty: "basic",
          whenToUse: "When data are skewed, ordinal, or contain outliers.",
          seeAlso: ["Mean", "Interquartile Range (IQR)"],
        },
        {
          term: "Mode",
          definition: "The most frequently occurring value(s). The only measure of central tendency applicable to nominal/categorical data. A dataset may have multiple modes (bimodal, multimodal).",
          difficulty: "basic",
          seeAlso: ["Mean", "Median"],
        },
        {
          term: "Standard Deviation (SD)",
          definition: "The average distance of individual values from the mean, in the original units. In a normal distribution, ~68% of data falls within ±1 SD, ~95% within ±2 SD.",
          difficulty: "basic",
          formula: "s = \\sqrt{\\frac{1}{n-1}\\sum_{i=1}^{n}(x_i - \\bar{x})^2}",
          seeAlso: ["Variance", "Standard Error (SE)", "Normal Distribution"],
          relatedCalculator: { label: "Distributions", section: "distributions", tab: "normal" },
        },
        {
          term: "Variance",
          definition: "The average of squared deviations from the mean (SD²). Used in ANOVA and other methods because variances are additive, though the squared units make direct interpretation less intuitive.",
          difficulty: "basic",
          formula: "s^2 = \\frac{1}{n-1}\\sum_{i=1}^{n}(x_i - \\bar{x})^2",
          seeAlso: ["Standard Deviation (SD)", "Homogeneity of Variance"],
        },
        {
          term: "Interquartile Range (IQR)",
          definition: "The range covering the middle 50% of values (Q3 − Q1). Robust to outliers. Typically paired with the median for non-normal data; visualized as the box in box plots.",
          difficulty: "basic",
          formula: "\\text{IQR} = Q_3 - Q_1",
          seeAlso: ["Median", "Outlier", "Box Plot (Box-and-Whisker)"],
        },
        {
          term: "Standard Error (SE)",
          definition: "The standard deviation of a sampling distribution (e.g., the SD of sample means). It measures the precision of an estimate and decreases as sample size increases. Distinct from standard deviation, which measures dispersion in the sample itself.",
          difficulty: "intermediate",
          formula: "\\text{SE} = \\frac{s}{\\sqrt{n}}",
          commonMistakes: ["Confusing SE with SD — SE measures precision of an estimate, SD measures spread in the data."],
          seeAlso: ["Standard Deviation (SD)", "Confidence Interval (CI)"],
        },
      ],
    },
    {
      title: "Data Visualization",
      icon: "📈",
      color: SECTION_COLORS["Data Visualization"],
      entries: [
        {
          term: "Histogram",
          definition: "A bar plot showing the frequency distribution of a continuous variable by dividing its range into equal-width bins. The shape reveals skewness, modality, and outliers. Sensitive to bin width — too few bins obscure detail, too many create noise.",
          difficulty: "basic",
          whenToUse: "To assess the distribution shape of a single continuous variable.",
          seeAlso: ["Box Plot (Box-and-Whisker)", "Q-Q Plot (Quantile-Quantile)"],
          relatedCalculator: { label: "Distributions", section: "distributions" },
        },
        {
          term: "Box Plot (Box-and-Whisker)",
          definition: "Displays the median, first/third quartiles (box = IQR), and whiskers extending to the furthest points within 1.5×IQR of the hinges. Points beyond whiskers are plotted individually as potential outliers. Excellent for comparing distributions across groups.",
          difficulty: "basic",
          whenToUse: "To compare distributions across groups and identify outliers.",
          seeAlso: ["Interquartile Range (IQR)", "Outlier", "Violin Plot"],
        },
        {
          term: "Violin Plot",
          definition: "Combines a box plot with a rotated kernel density estimate on each side. Shows the full distribution shape (unlike a box plot alone) while still displaying quartiles and median. Useful for comparing distribution shapes and multimodality across groups.",
          difficulty: "intermediate",
          seeAlso: ["Box Plot (Box-and-Whisker)", "Scatter Plot"],
        },
        {
          term: "Q-Q Plot (Quantile-Quantile)",
          definition: "Plots the quantiles of the sample against the quantiles of a theoretical distribution (usually normal). Points following the diagonal line indicate the sample matches the theoretical distribution. Systematic deviations reveal skewness (curvature), heavy tails (S-shape), or outliers.",
          difficulty: "intermediate",
          whenToUse: "To visually assess whether data follow a particular distribution (usually normal).",
          seeAlso: ["Normality", "Histogram", "Skewness"],
        },
        {
          term: "Scatter Plot",
          definition: "Plots pairs of (X, Y) values as individual points. Reveals the form (linear, non-linear), direction (positive, negative), strength, and outliers of the relationship between two continuous variables.",
          difficulty: "basic",
          seeAlso: ["Correlation", "Pearson's r", "Scatter Plot Matrix (SPLOM)"],
          relatedCalculator: { label: "Graph Explorer", section: "graph-explorer" },
        },
        {
          term: "Scatter Plot Matrix (SPLOM)",
          definition: "A grid of scatter plots for every pair of variables in a multivariate dataset. The diagonal often shows density plots or variable names. Useful for detecting pairwise patterns, collinearity, and outliers across many variables simultaneously.",
          difficulty: "intermediate",
          seeAlso: ["Scatter Plot", "Correlation"],
        },
        {
          term: "Bar Chart",
          definition: "Displays aggregate values (counts, proportions, means) as rectangular bars. Grouped bar charts compare subgroups side by side; stacked bar charts show composition. Bars should start at zero to avoid misleading visual comparisons.",
          difficulty: "basic",
          seeAlso: ["Histogram", "Heatmap"],
        },
        {
          term: "Forest Plot",
          definition: "A graphical display used in meta-analysis showing individual study effect sizes (squares proportional to weight) with 95% confidence intervals (horizontal lines), plus a pooled summary estimate (diamond). Heterogeneity stats (I², Q) are typically displayed alongside.",
          difficulty: "advanced",
          whenToUse: "To display and compare effect sizes across multiple studies in a meta-analysis.",
          seeAlso: ["Heterogeneity (I²)", "Pooled Estimate", "Publication Bias"],
        },
        {
          term: "Kaplan–Meier Curve",
          definition: "A step-function plot of survival probability over time, accounting for censoring. Vertical drops occur at event times. Typically shown with a 95% confidence band and a risk table below. Groups are compared using the log-rank test.",
          difficulty: "intermediate",
          seeAlso: ["Censoring", "Hazard Ratio (HR)", "Log-Rank Test"],
          relatedCalculator: { label: "Survival Analysis", section: "tabulation", tab: "survival" },
        },
        {
          term: "Heatmap",
          definition: "A 2D grid colored by the value of a third variable (e.g., correlation matrix entries, gene expression levels). Paired with hierarchical dendrograms for clustering. Essential for visualizing high-dimensional patterns and correlation structures.",
          difficulty: "intermediate",
          seeAlso: ["Correlation", "Scatter Plot Matrix (SPLOM)"],
        },
        {
          term: "Receiver Operating Characteristic (ROC) Curve",
          definition: "Plots the true positive rate (sensitivity) against the false positive rate (1 − specificity) across all classification thresholds. The area under the curve (AUC) summarizes discriminative ability — 0.5 = random, 1.0 = perfect.",
          difficulty: "intermediate",
          formula: "\\text{AUC} = \\int_0^1 \\text{TPR}(t)\\,d\\text{FPR}(t)",
          whenToUse: "To evaluate and compare the discriminatory performance of diagnostic tests or prediction models.",
          seeAlso: ["Sensitivity (True Positive Rate)", "Specificity (True Negative Rate)", "AUC"],
          relatedCalculator: { label: "Diagnostic Tests", section: "epi" },
        },
        {
          term: "Calibration Plot (Reliability Diagram)",
          definition: "Plots observed event proportions against predicted probabilities, binned by risk deciles. Points near the diagonal indicate well-calibrated predictions. Systematic deviations (over/under-confidence) signal poor model calibration even with good discrimination.",
          difficulty: "advanced",
          seeAlso: ["Receiver Operating Characteristic (ROC) Curve", "Brier Score"],
        },
      ],
    },
    {
      title: "Study Designs",
      icon: "🔬",
      color: SECTION_COLORS["Study Designs"],
      entries: [
        {
          term: "Randomized Controlled Trial (RCT)",
          definition: "The gold standard for causal inference. Participants are randomly allocated to intervention or control groups, balancing known and unknown confounders. Provides the strongest evidence for treatment efficacy when properly blinded and analyzed by intention-to-treat.",
          difficulty: "basic",
          whenToUse: "When you can control assignment and want to establish causal effects.",
          seeAlso: ["Randomization", "Blinding", "Intention-to-Treat (ITT)", "Placebo Effect"],
          relatedCalculator: { label: "Study Designs", section: "study-designs" },
        },
        {
          term: "Cohort Study",
          definition: "A longitudinal design that follows a group over time, comparing outcomes between exposed and unexposed individuals. Can establish temporality (cause precedes effect) but susceptible to loss to follow-up.",
          difficulty: "basic",
          seeAlso: ["Case-Control Study", "Relative Risk (RR)", "Hazard Ratio (HR)"],
          relatedCalculator: { label: "Study Designs", section: "study-designs" },
        },
        {
          term: "Case-Control Study",
          definition: "A retrospective design comparing individuals with a condition (cases) to those without (controls), looking back at past exposures. Efficient for rare diseases but prone to recall bias.",
          difficulty: "basic",
          seeAlso: ["Cohort Study", "Odds Ratio (OR)", "Recall Bias"],
          relatedCalculator: { label: "Study Designs", section: "study-designs" },
        },
        {
          term: "Cross-sectional Study",
          definition: "A \"snapshot\" measuring exposure and outcome simultaneously at one time point. Useful for estimating prevalence but cannot establish causality due to lack of temporality.",
          difficulty: "basic",
          whenToUse: "To estimate prevalence or assess associations at a single time point.",
          seeAlso: ["Prevalence", "Cohort Study"],
          relatedCalculator: { label: "Study Designs", section: "study-designs" },
        },
        {
          term: "Crossover Trial",
          definition: "Each participant receives multiple treatments in a random sequence, serving as their own control. Advantages: eliminates between-subject variability, requires smaller sample size. Requirements: condition must be chronic and stable; adequate washout period needed to avoid carryover effects.",
          difficulty: "intermediate",
          seeAlso: ["Randomized Controlled Trial (RCT)", "Carryover Effect"],
        },
        {
          term: "Factorial Design",
          definition: "Tests two or more interventions simultaneously by randomizing participants to all possible combinations (e.g., 2×2 factorial: A alone, B alone, both, neither). Efficient for studying interactions between treatments.",
          difficulty: "intermediate",
          seeAlso: ["Randomized Controlled Trial (RCT)", "Interaction Effect"],
        },
        {
          term: "Cluster-RCT",
          definition: "Groups (clusters — clinics, schools, communities) are randomized rather than individuals. Used when contamination between individuals is likely or the intervention is delivered at the group level. Requires larger sample sizes due to the design effect.",
          difficulty: "intermediate",
          seeAlso: ["Randomized Controlled Trial (RCT)", "Design Effect", "Intraclass Correlation (ICC)"],
        },
        {
          term: "Stepped-Wedge Cluster Trial",
          definition: "A cluster-randomized design where all clusters start in the control condition and cross over to the intervention at randomly assigned time points. Useful when it is unethical or logistically infeasible to withhold the intervention from some clusters permanently.",
          difficulty: "advanced",
          seeAlso: ["Cluster-RCT", "Randomized Controlled Trial (RCT)"],
        },
        {
          term: "N-of-1 Trial (Single-Case Design)",
          definition: "A within-participant design where an individual receives alternating periods of treatment and placebo in random order, with repeated outcome measurement. Provides evidence for personalized treatment efficacy.",
          difficulty: "advanced",
          seeAlso: ["Randomized Controlled Trial (RCT)", "Crossover Trial"],
        },
        {
          term: "Adaptive Trial Design",
          definition: "A trial with pre-specified rules for modifying aspects (sample size, allocation ratio, treatment arms) based on interim data without compromising validity. Examples: group-sequential (early stopping), response-adaptive randomization.",
          difficulty: "advanced",
          seeAlso: ["Randomized Controlled Trial (RCT)", "Sample Size Estimation"],
        },
        {
          term: "Pragmatic Trial",
          definition: "A trial designed to test an intervention under real-world conditions rather than idealized settings. Features: broad eligibility criteria, flexible protocols, usual-care comparators, and patient-centered outcomes. Results are more generalizable but often less precise.",
          difficulty: "intermediate",
          seeAlso: ["Randomized Controlled Trial (RCT)"],
        },
        {
          term: "Equivalence / Non-Inferiority Trial",
          definition: "A trial designed to show that a new treatment is neither worse (non-inferiority) nor meaningfully different (equivalence) compared to a reference treatment. Uses a pre-specified margin (Δ). Requires a larger sample size than a superiority trial for the same power.",
          difficulty: "advanced",
          seeAlso: ["Randomized Controlled Trial (RCT)", "Sample Size Estimation", "Hypothesis Testing"],
        },
        {
          term: "Case-Crossover Design",
          definition: "A within-subject design comparing exposure during a hazard period (just before an event) to exposure during control periods in the same individual. Controls for time-invariant confounders. Used for transient exposures with acute outcomes.",
          difficulty: "advanced",
          seeAlso: ["Cohort Study", "Confounding"],
        },
        {
          term: "Instrumental Variable (IV) Design",
          definition: "A method to estimate causal effects when unmeasured confounding exists. Uses an instrument (Z) that affects the treatment (X) only through the exposure and has no direct path to the outcome (Y).",
          difficulty: "advanced",
          seeAlso: ["Confounding", "Cohort Study"],
        },
        {
          term: "Difference-in-Differences (DiD)",
          definition: "A quasi-experimental design comparing the change in outcome over time between an exposed group and an unexposed group. Removes bias from time-invariant confounders. Requires the parallel trends assumption.",
          difficulty: "advanced",
          seeAlso: ["Confounding", "Cohort Study"],
        },
      ],
    },
    {
      title: "Sampling & Research Design",
      icon: "🎯",
      color: SECTION_COLORS["Sampling & Research Design"],
      entries: [
        {
          term: "Random Sampling",
          definition: "Every member of the population has an equal and independent chance of selection. Minimizes selection bias and enables generalization to the target population.",
          difficulty: "basic",
          seeAlso: ["Stratified Sampling", "Selection Bias"],
        },
        {
          term: "Stratified Sampling",
          definition: "Dividing the population into relevant subgroups (strata), then sampling from each. Ensures adequate representation of all subgroups, especially small ones.",
          difficulty: "intermediate",
          seeAlso: ["Random Sampling", "Cluster-RCT"],
        },
        {
          term: "Blinding",
          definition: "Concealing group allocation to reduce bias. Single-blind: participants are unaware. Double-blind: both participants and investigators are unaware. Essential for minimizing performance and detection bias.",
          difficulty: "basic",
          seeAlso: ["Randomization", "Placebo Effect", "Randomized Controlled Trial (RCT)"],
        },
        {
          term: "Randomization",
          definition: "Assigning participants to groups by a chance mechanism (e.g., random number generator). Balances known and unknown confounders between groups, enabling causal inference.",
          difficulty: "basic",
          seeAlso: ["Blinding", "Randomized Controlled Trial (RCT)", "Confounding"],
        },
        {
          term: "Placebo Effect",
          definition: "Improvement in symptoms due to the belief in receiving treatment rather than the treatment's pharmacological action. Controlled for by using a placebo arm in RCTs.",
          difficulty: "basic",
          seeAlso: ["Blinding", "Randomized Controlled Trial (RCT)"],
        },
        {
          term: "Intention-to-Treat (ITT)",
          definition: "Analyzing participants according to the group they were originally randomized to, regardless of whether they completed the treatment or crossed over. ITT preserves the benefits of randomization and estimates real-world treatment effectiveness.",
          difficulty: "intermediate",
          commonMistakes: ["Using per-protocol analysis instead — this inflates apparent treatment effects by excluding non-compliers who may have dropped out due to side effects or lack of efficacy."],
          seeAlso: ["Randomization", "Randomized Controlled Trial (RCT)"],
        },
        {
          term: "Selection Bias / Information Bias / Publication Bias",
          definition: "Three major sources of systematic error in medical research. Selection bias: study groups differ systematically. Information bias: measurement errors differ between groups. Publication bias: positive results are more likely to be published.",
          difficulty: "intermediate",
          seeAlso: ["Confounding", "Recall Bias", "Publication Bias"],
        },
        {
          term: "Confounding by Indication",
          definition: "A specific confounding in observational studies where the reason a treatment was prescribed (indication) is itself associated with the outcome. For example, sicker patients receive more aggressive treatment, making it appear harmful if disease severity is unmeasured.",
          difficulty: "advanced",
          whenToUse: "When interpreting observational treatment effects — always consider whether the indication for treatment is a confounder.",
          commonMistakes: ["Assuming an observed association is causal without checking for confounding by indication."],
          seeAlso: ["Confounding", "Propensity Score Matching", "Instrumental Variable (IV) Design"],
        },
      ],
    },
    {
      title: "Hypothesis Testing",
      icon: "⚖️",
      color: SECTION_COLORS["Hypothesis Testing"],
      entries: [
        {
          term: "Null Hypothesis (H₀)",
          definition: "The default assumption of no effect, no difference, or no association. It is the hypothesis directly tested; rejecting H₀ provides evidence for the alternative.",
          difficulty: "basic",
          seeAlso: ["Alternative Hypothesis (H₁)", "Alpha (α)", "p-value"],
        },
        {
          term: "Alternative Hypothesis (H₁)",
          definition: "The hypothesis that a real effect, difference, or association exists. It is supported only if sufficient evidence against H₀ is found.",
          difficulty: "basic",
          seeAlso: ["Null Hypothesis (H₀)", "One-tailed vs Two-tailed Test"],
        },
        {
          term: "Alpha (α)",
          definition: "The pre-specified significance threshold (conventionally 0.05). The maximum acceptable probability of a Type I error. If p < α, the result is declared statistically significant.",
          difficulty: "basic",
          formula: "\\alpha = P(\\text{reject } H_0 \\mid H_0 \\text{ is true})",
          seeAlso: ["Type I Error (α)", "p-value", "Confidence Interval (CI)"],
        },
        {
          term: "Type I Error (α)",
          definition: "Falsely rejecting a true null hypothesis — concluding an effect exists when it does not (a \"false positive\"). The risk is set by alpha.",
          difficulty: "basic",
          commonMistakes: ["Confusing significance level with false positive rate in a single study — they are related but not identical."],
          seeAlso: ["Alpha (α)", "Type II Error (β)", "Multiple Comparison Correction"],
        },
        {
          term: "Type II Error (β)",
          definition: "Failing to reject a false null hypothesis — concluding no effect when one exists (a \"false negative\"). Power (1 − β) is the probability of avoiding this error.",
          difficulty: "basic",
          seeAlso: ["Statistical Power (1 − β)", "Type I Error (α)"],
        },
        {
          term: "p-value",
          definition: "The probability of observing a test statistic at least as extreme as the one obtained, assuming H₀ is true. A small p-value indicates the data are unlikely under H₀. It is NOT the probability that H₀ is true.",
          difficulty: "basic",
          commonMistakes: [
            "Interpreting p = 0.03 as a 97% chance the effect is real.",
            "Using p < 0.05 as the sole criterion for importance — effect size and clinical relevance matter more.",
            "Treating p > 0.05 as evidence that H₀ is true (absence of evidence ≠ evidence of absence).",
          ],
          seeAlso: ["Alpha (α)", "Confidence Interval (CI)", "Statistical Significance vs Clinical Significance"],
        },
        {
          term: "Confidence Interval (CI)",
          definition: "A range of values computed from the sample such that if the study were repeated many times, a given percentage (usually 95%) of such intervals would contain the true population parameter.",
          difficulty: "intermediate",
          formula: "\\text{CI} = \\hat{\\theta} \\pm z_{\\alpha/2} \\cdot \\text{SE}(\\hat{\\theta})",
          commonMistakes: [
            "Interpreting a 95% CI as \"there is a 95% probability the parameter is in this interval\" — the parameter is fixed, the interval is random.",
          ],
          seeAlso: ["Standard Error (SE)", "p-value", "Alpha (α)"],
        },
        {
          term: "Degrees of Freedom (df)",
          definition: "The number of independent values in a calculation that are free to vary. In statistical tests, df determines which reference distribution (t, F, χ²) is used to compute the p-value.",
          difficulty: "intermediate",
          seeAlso: ["p-value", "Normality"],
        },
        {
          term: "One-tailed vs Two-tailed Test",
          definition: "A one-tailed test specifies the direction of the effect (e.g., treatment increases outcome), allocating the entire alpha to one tail. A two-tailed test tests for any difference, splitting alpha across both tails. Two-tailed tests are standard in medical research.",
          difficulty: "intermediate",
          seeAlso: ["Alpha (α)", "Null Hypothesis (H₀)", "Alternative Hypothesis (H₁)"],
        },
        {
          term: "Multiple Comparison Correction",
          definition: "Adjustments to significance thresholds when testing multiple hypotheses to control inflated Type I error risk. Bonferroni divides α by the number of tests (most conservative). FDR controls the expected proportion of false positives (less conservative, more powerful).",
          difficulty: "intermediate",
          formula: "\\text{Bonferroni: } \\alpha' = \\frac{\\alpha}{m}",
          whenToUse: "Whenever you test more than one hypothesis simultaneously.",
          commonMistakes: ["Not correcting at all when performing multiple comparisons — this inflates the family-wise error rate."],
          seeAlso: ["Type I Error (α)", "False Discovery Rate (FDR)"],
        },
      ],
    },
    {
      title: "Distribution & Assumptions",
      icon: "🔔",
      color: SECTION_COLORS["Distribution & Assumptions"],
      entries: [
        {
          term: "Normal Distribution",
          definition: "A symmetrical, bell-shaped distribution defined by its mean (μ) and standard deviation (σ). Many statistical tests assume normality. The Central Limit Theorem explains why sample means approximate normality even when raw data are not normal.",
          difficulty: "basic",
          formula: "f(x) = \\frac{1}{\\sigma\\sqrt{2\\pi}}e^{-\\frac{(x-\\mu)^2}{2\\sigma^2}}",
          seeAlso: ["Central Limit Theorem (CLT)", "Normality", "Q-Q Plot (Quantile-Quantile)"],
          relatedCalculator: { label: "Normal Distribution", section: "distributions", tab: "normal" },
        },
        {
          term: "Parametric Tests",
          definition: "Tests that assume data follow a specific distribution (usually normal). Generally higher statistical power when assumptions are met, but require normality, independence, and often equal variances.",
          difficulty: "basic",
          seeAlso: ["Non-parametric Tests", "Normality", "Homogeneity of Variance"],
        },
        {
          term: "Non-parametric Tests",
          definition: "Distribution-free tests that rank data rather than using raw values. Do not assume normality. Less powerful when parametric assumptions hold, but more robust when they are violated. Appropriate for ordinal data.",
          difficulty: "basic",
          seeAlso: ["Parametric Tests", "Ordinal", "Spearman's ρ"],
        },
        {
          term: "Normality",
          definition: "The condition where data follows a symmetrical, bell-shaped distribution around the mean. Assessed via Q-Q plots, histograms, or tests (Shapiro-Wilk, Kolmogorov-Smirnov).",
          difficulty: "basic",
          whenToUse: "Before applying parametric tests (t-tests, ANOVA, linear regression).",
          seeAlso: ["Normal Distribution", "Q-Q Plot (Quantile-Quantile)", "Skewness", "Shapiro-Wilk Test"],
          relatedCalculator: { label: "Normality Check", section: "distributions" },
        },
        {
          term: "Skewness",
          definition: "A measure of asymmetry. Positive (right) skew has a long tail on the right; negative (left) skew has a long tail on the left. Skewed data may require transformation or non-parametric tests.",
          difficulty: "intermediate",
          formula: "\\text{Skewness} = \\frac{n}{(n-1)(n-2)}\\sum\\left(\\frac{x_i-\\bar{x}}{s}\\right)^3",
          seeAlso: ["Normality", "Kurtosis"],
        },
        {
          term: "Kurtosis",
          definition: "A measure of the heaviness of tails (tailedness) of a distribution. High kurtosis = heavy tails, more outliers. Low kurtosis = light tails, fewer outliers. Normal distribution has kurtosis = 3 (excess kurtosis = 0).",
          difficulty: "intermediate",
          seeAlso: ["Skewness", "Normality", "Outlier"],
        },
        {
          term: "Homogeneity of Variance",
          definition: "The assumption that compared groups have equal variances. Assessed using Levene's test. Violations inflate Type I error; Welch's correction or non-parametric alternatives may be needed.",
          difficulty: "intermediate",
          seeAlso: ["Variance", "Parametric Tests", "Welch's t-test"],
        },
        {
          term: "Outlier",
          definition: "An extreme observation lying far from the main body of data (typically > 1.5 × IQR beyond Q1/Q3 or > 3 SD from the mean). Should be investigated rather than automatically removed.",
          difficulty: "basic",
          commonMistakes: ["Automatically deleting outliers without investigating whether they represent real data or errors."],
          seeAlso: ["Interquartile Range (IQR)", "Standard Deviation (SD)", "Box Plot (Box-and-Whisker)"],
        },
        {
          term: "Central Limit Theorem (CLT)",
          definition: "The sampling distribution of the mean approaches a normal distribution as sample size increases, regardless of the population distribution's shape. This justifies parametric tests even with non-normal raw data when n is sufficiently large (typically n > 30).",
          difficulty: "intermediate",
          formula: "\\bar{X}_n \\xrightarrow{d} N\\left(\\mu, \\frac{\\sigma^2}{n}\\right) \\text{ as } n \\to \\infty",
          seeAlso: ["Normal Distribution", "Standard Error (SE)"],
        },
        {
          term: "Sphericity",
          definition: "The assumption that the variances of the differences between all pairs of repeated measures are equal. Critical for repeated measures ANOVA; violation inflates the F-statistic. Corrected using Greenhouse-Geisser or Huynh-Feldt adjustments.",
          difficulty: "advanced",
          seeAlso: ["Repeated Measures ANOVA", "Homogeneity of Variance"],
        },
      ],
    },
    {
      title: "Effect Size & Power",
      icon: "📏",
      color: SECTION_COLORS["Effect Size & Power"],
      entries: [
        {
          term: "Effect Size",
          definition: "A standardized measure of the magnitude of a finding, independent of sample size. Essential for interpreting practical significance and for conducting power analyses. Unlike p-values, effect sizes are not inflated by large samples.",
          difficulty: "basic",
          seeAlso: ["Cohen's d", "Cohen's f", "Statistical Power (1 − β)"],
          relatedCalculator: { label: "Power Calculator", section: "calculator" },
        },
        {
          term: "Statistical Power (1 − β)",
          definition: "The probability that a test will correctly reject a false null hypothesis (detect a true effect). Depends on effect size, sample size, alpha, and test type. Conventional target: 80% power.",
          difficulty: "intermediate",
          formula: "\\text{Power} = 1 - \\beta = P(\\text{reject } H_0 \\mid H_1 \\text{ is true})",
          whenToUse: "When planning a study — always conduct a power analysis before data collection.",
          seeAlso: ["Effect Size", "Sample Size Estimation", "Type II Error (β)"],
          relatedCalculator: { label: "Power Calculator", section: "calculator" },
        },
        {
          term: "Cohen's d",
          definition: "Standardized difference between two group means in pooled SD units. Benchmarks: 0.2 (small), 0.5 (medium), 0.8 (large). Commonly used for t-tests and meta-analysis.",
          difficulty: "intermediate",
          formula: "d = \\frac{\\bar{x}_1 - \\bar{x}_2}{s_p}, \\quad s_p = \\sqrt{\\frac{(n_1-1)s_1^2 + (n_2-1)s_2^2}{n_1+n_2-2}}",
          seeAlso: ["Effect Size", "Cohen's f", "Standardized Mean Difference (SMD)"],
        },
        {
          term: "Cohen's f",
          definition: "Effect size measure for ANOVA. Benchmarks: 0.10 (small), 0.25 (medium), 0.40 (large). Related to η² by f = √(η²/(1−η²)).",
          difficulty: "intermediate",
          formula: "f = \\sqrt{\\frac{\\eta^2}{1-\\eta^2}}",
          seeAlso: ["Cohen's d", "Eta-squared (η²)", "Effect Size"],
        },
        {
          term: "Cohen's f²",
          definition: "Effect size for multiple regression. f² = R²/(1−R²). Benchmarks: 0.02 (small), 0.15 (medium), 0.35 (large).",
          difficulty: "intermediate",
          formula: "f^2 = \\frac{R^2}{1-R^2}",
          seeAlso: ["R-squared (R²)", "Cohen's f"],
        },
        {
          term: "Cohen's w",
          definition: "Effect size for chi-square tests. Benchmarks: 0.10 (small), 0.30 (medium), 0.50 (large). Represents the discrepancy between observed and expected proportions.",
          difficulty: "intermediate",
          seeAlso: ["Cramer's V", "Chi-Square Test"],
        },
        {
          term: "Eta-squared (η²)",
          definition: "The proportion of total variance in the outcome attributable to a factor in ANOVA. Ranges from 0 to 1. Partial η² is used when multiple factors are present.",
          difficulty: "intermediate",
          formula: "\\eta^2 = \\frac{SS_{\\text{between}}}{SS_{\\text{total}}}",
          seeAlso: ["Cohen's f", "R-squared (R²)"],
        },
        {
          term: "Cramer's V",
          definition: "An association measure for two nominal variables, derived from the chi-square statistic. Ranges from 0 (no association) to 1 (perfect association), adjusted for table dimensions.",
          difficulty: "intermediate",
          seeAlso: ["Cohen's w", "Chi-Square Test", "Correlation"],
        },
        {
          term: "Sample Size Estimation",
          definition: "The process of determining the minimum number of participants needed to detect a meaningful effect with adequate power. Depends on α, power, effect size, and test type.",
          difficulty: "intermediate",
          whenToUse: "Always, before starting a study. Underpowered studies waste resources; overpowered studies expose too many participants.",
          seeAlso: ["Statistical Power (1 − β)", "Effect Size", "Allocation Ratio"],
          relatedCalculator: { label: "Power Calculator", section: "calculator" },
        },
        {
          term: "Allocation Ratio",
          definition: "The ratio of sample sizes between two groups (n₂/n₁). An equal ratio (1.0) maximizes power for a given total N. Unequal ratios may be used when one group is easier or cheaper to recruit.",
          difficulty: "intermediate",
          seeAlso: ["Sample Size Estimation", "Randomized Controlled Trial (RCT)"],
        },
        {
          term: "Sensitivity Analysis",
          definition: "Varying assumptions (effect size, alpha, power) to see how sample size changes. Helps researchers understand the robustness of their sample size estimate and plan for different scenarios.",
          difficulty: "intermediate",
          seeAlso: ["Sample Size Estimation", "Statistical Power (1 − β)"],
        },
      ],
    },
    {
      title: "Correlation & Regression",
      icon: "🔗",
      color: SECTION_COLORS["Correlation & Regression"],
      entries: [
        {
          term: "Correlation",
          definition: "Quantifies the strength and direction of association between two variables, ranging from −1 to +1. Does not imply causation.",
          difficulty: "basic",
          commonMistakes: ["Assuming correlation implies causation — it does not."],
          seeAlso: ["Pearson's r", "Spearman's ρ", "Regression"],
          relatedCalculator: { label: "Correlation", section: "calculator" },
        },
        {
          term: "Pearson's r",
          definition: "Measures the linear relationship between two continuous variables. Assumes normality and linearity. Benchmarks: ±0.1 (small), ±0.3 (medium), ±0.5 (large).",
          difficulty: "basic",
          formula: "r = \\frac{\\sum(x_i-\\bar{x})(y_i-\\bar{y})}{\\sqrt{\\sum(x_i-\\bar{x})^2 \\sum(y_i-\\bar{y})^2}}",
          seeAlso: ["Correlation", "Spearman's ρ", "R-squared (R²)"],
        },
        {
          term: "Spearman's ρ",
          definition: "A rank-based measure of monotonic association. Does not assume linearity or normality. Appropriate for ordinal data or when Pearson assumptions are violated.",
          difficulty: "intermediate",
          seeAlso: ["Correlation", "Pearson's r", "Ordinal"],
        },
        {
          term: "Regression",
          definition: "Models the relationship between a dependent variable and one or more predictors to estimate effects or make predictions. Includes linear, logistic, Poisson, and other generalized linear models.",
          difficulty: "basic",
          seeAlso: ["Pearson's r", "R-squared (Residuals", "Logistic Regression"],
          relatedCalculator: { label: "Regression", section: "calculator" },
        },
        {
          term: "R-squared (R²)",
          definition: "The coefficient of determination — the proportion of variance in the outcome explained by the predictors (0 to 1 or 0% to 100%).",
          difficulty: "intermediate",
          formula: "R^2 = 1 - \\frac{SS_{\\text{res}}}{SS_{\\text{tot}}}",
          seeAlso: ["Adjusted R²", "Regression", "Eta-squared (η²)"],
        },
        {
          term: "Adjusted R²",
          definition: "R² penalized for the number of predictors, allowing fair comparison between models with different numbers of variables. Prevents overfitting by adding a penalty for each additional predictor.",
          difficulty: "intermediate",
          formula: "\\bar{R}^2 = 1 - \\frac{(1-R^2)(n-1)}{n-p-1}",
          seeAlso: ["R-squared (R²)", "Overfitting"],
        },
        {
          term: "Residuals",
          definition: "The differences between observed and model-predicted values. Analyzing residuals (vs. fitted plots, Q-Q plots) is essential for checking regression assumptions.",
          difficulty: "intermediate",
          seeAlso: ["Regression", "Normality", "Homoscedasticity"],
        },
        {
          term: "Homoscedasticity",
          definition: "The assumption that the variance of residuals is constant across all levels of the predictor(s). Violation (heteroscedasticity) biases standard errors and affects inference.",
          difficulty: "intermediate",
          seeAlso: ["Residuals", "Homogeneity of Variance", "Regression"],
        },
        {
          term: "Multicollinearity",
          definition: "High correlation among predictor variables in regression, which inflates standard errors and makes coefficient estimates unstable. Detected via VIF (Variance Inflation Factor) > 5–10.",
          difficulty: "advanced",
          seeAlso: ["Regression", "Variance Inflation Factor (VIF)"],
        },
      ],
    },
    {
      title: "Reliability & Validity",
      icon: "✅",
      color: SECTION_COLORS["Reliability & Validity"],
      entries: [
        {
          term: "Reliability",
          definition: "The consistency or reproducibility of a measurement under consistent conditions. A necessary but not sufficient condition for validity — a measure can be reliable without being valid.",
          difficulty: "basic",
          seeAlso: ["Validity", "Cronbach's Alpha", "Intraclass Correlation (ICC)"],
        },
        {
          term: "Validity",
          definition: "The degree to which a tool accurately measures what it claims to measure. A valid measurement must first be reliable.",
          difficulty: "basic",
          seeAlso: ["Reliability", "Construct Validity", "Criterion Validity"],
        },
        {
          term: "Face Validity",
          definition: "The subjective judgment that a test \"looks like\" it measures the intended construct. The weakest form of validity but important for participant and stakeholder acceptance.",
          difficulty: "basic",
          seeAlso: ["Content Validity", "Construct Validity"],
        },
        {
          term: "Content Validity",
          definition: "The extent to which a measurement covers all relevant facets of the construct. Assessed by expert judgment (e.g., a depression scale covering all DSM criteria).",
          difficulty: "intermediate",
          seeAlso: ["Face Validity", "Construct Validity"],
        },
        {
          term: "Construct Validity",
          definition: "Whether a test truly measures the theoretical construct it claims to. Established through convergent validity (agreement with related measures) and discriminant validity (distinction from unrelated measures).",
          difficulty: "intermediate",
          seeAlso: ["Convergent Validity", "Discriminant Validity", "Criterion Validity"],
        },
        {
          term: "Criterion Validity",
          definition: "How well a measure predicts an outcome based on an established gold standard. Concurrent validity compares with an existing measure simultaneously; predictive validity forecasts future outcomes.",
          difficulty: "intermediate",
          seeAlso: ["Construct Validity", "Receiver Operating Characteristic (ROC) Curve"],
        },
        {
          term: "Cronbach's Alpha",
          definition: "A measure of internal consistency (0 to 1). Values ≥ 0.7 are generally acceptable for research instruments. Reflects the average inter-item correlation among scale items.",
          difficulty: "intermediate",
          formula: "\\alpha = \\frac{k}{k-1}\\left(1-\\frac{\\sum_{i=1}^{k}\\sigma_i^2}{\\sigma_T^2}\\right)",
          seeAlso: ["Reliability", "Intraclass Correlation (ICC)"],
        },
        {
          term: "Intraclass Correlation (ICC)",
          definition: "A reliability coefficient for quantitative ratings, assessing how strongly measurements from the same group resemble each other. Used for test-retest, inter-rater, and intra-rater reliability.",
          difficulty: "advanced",
          seeAlso: ["Reliability", "Cronbach's Alpha", "Inter-rater Reliability"],
        },
        {
          term: "Inter-rater Reliability",
          definition: "The degree of agreement between different raters or observers assessing the same phenomenon. Quantified using Cohen's Kappa (categorical data) or ICC (continuous data).",
          difficulty: "intermediate",
          seeAlso: ["Intraclass Correlation (ICC)", "Cohen's Kappa"],
        },
      ],
    },
    {
      title: "Clinical/Biostatistics",
      icon: "🏥",
      color: SECTION_COLORS["Clinical/Biostatistics"],
      entries: [
        {
          term: "Sensitivity (True Positive Rate)",
          definition: "The proportion of individuals with the condition who correctly test positive. A highly sensitive test rules out disease when negative (mnemonic: SNout).",
          difficulty: "basic",
          formula: "\\text{Sensitivity} = \\frac{TP}{TP+FN}",
          seeAlso: ["Specificity (True Negative Rate)", "Positive Predictive Value (PPV)", "Likelihood Ratio (LR+/LR−)"],
          relatedCalculator: { label: "Diagnostic Tests", section: "epi" },
        },
        {
          term: "Specificity (True Negative Rate)",
          definition: "The proportion of individuals without the condition who correctly test negative. A highly specific test rules in disease when positive (mnemonic: SPin).",
          difficulty: "basic",
          formula: "\\text{Specificity} = \\frac{TN}{TN+FP}",
          seeAlso: ["Sensitivity (True Positive Rate)", "Negative Predictive Value (NPV)"],
          relatedCalculator: { label: "Diagnostic Tests", section: "epi" },
        },
        {
          term: "Positive Predictive Value (PPV)",
          definition: "The probability that a positive test truly indicates the condition. Depends on disease prevalence — the same test has lower PPV in low-prevalence populations.",
          difficulty: "basic",
          formula: "\\text{PPV} = \\frac{TP}{TP+FP}",
          whenToUse: "When interpreting a positive test result in clinical practice — always consider the prevalence in your population.",
          seeAlso: ["Negative Predictive Value (NPV)", "Prevalence", "Sensitivity (True Positive Rate)"],
        },
        {
          term: "Negative Predictive Value (NPV)",
          definition: "The probability that a negative test result correctly rules out the condition. Higher in low-prevalence populations.",
          difficulty: "basic",
          formula: "\\text{NPV} = \\frac{TN}{TN+FN}",
          seeAlso: ["Positive Predictive Value (PPV)", "Sensitivity (True Positive Rate)"],
        },
        {
          term: "Likelihood Ratio (LR+/LR−)",
          definition: "The ratio of the probability of a given test result in a person with the condition to the probability in a person without. LR+ > 10 rules in disease; LR− < 0.1 rules out disease. Used with Bayes' theorem to update pre-test to post-test probability.",
          difficulty: "intermediate",
          formula: "\\text{LR}^+ = \\frac{\\text{Sensitivity}}{1-\\text{Specificity}}, \\quad \\text{LR}^- = \\frac{1-\\text{Sensitivity}}{\\text{Specificity}}",
          seeAlso: ["Sensitivity (True Positive Rate)", "Specificity (True Negative Rate)", "Bayes' Theorem"],
          relatedCalculator: { label: "Diagnostic Tests", section: "epi" },
        },
        {
          term: "Odds Ratio (OR)",
          definition: "The ratio of the odds of an event in one group to the odds in another. Commonly used in case-control studies and logistic regression. OR > 1 indicates increased odds; OR < 1 indicates decreased odds.",
          difficulty: "intermediate",
          formula: "\\text{OR} = \\frac{a \\cdot d}{b \\cdot c}",
          seeAlso: ["Relative Risk (RR)", "Prevalence Odds Ratio", "Logistic Regression"],
          relatedCalculator: { label: "2×2 Measures", section: "epi" },
        },
        {
          term: "Relative Risk (RR)",
          definition: "The ratio of the risk (cumulative incidence) in the exposed group to the risk in the unexposed group. Used in cohort studies and RCTs. RR > 1 indicates increased risk.",
          difficulty: "intermediate",
          formula: "\\text{RR} = \\frac{a/(a+b)}{c/(c+d)}",
          seeAlso: ["Odds Ratio (OR)", "Absolute Risk Reduction (ARR)", "Number Needed to Treat (NNT)"],
          relatedCalculator: { label: "2×2 Measures", section: "epi" },
        },
        {
          term: "Number Needed to Treat (NNT)",
          definition: "The number of patients who must receive a treatment for one additional patient to benefit. Calculated as 1/ARR. Lower NNT means more effective treatment.",
          difficulty: "intermediate",
          formula: "\\text{NNT} = \\frac{1}{\\text{ARR}} = \\frac{1}{|p_c - p_t|}",
          seeAlso: ["Number Needed to Harm (NNH)", "Absolute Risk Reduction (ARR)", "Relative Risk Reduction (RRR)"],
          relatedCalculator: { label: "2×2 Measures", section: "epi" },
        },
        {
          term: "Number Needed to Harm (NNH)",
          definition: "The number of patients who need to be treated for one additional patient to experience a harmful adverse outcome. Calculated as 1/ARI. Higher NNH means safer treatment.",
          difficulty: "intermediate",
          formula: "\\text{NNH} = \\frac{1}{\\text{ARI}}",
          seeAlso: ["Number Needed to Treat (NNT)", "Absolute Risk Reduction (ARR)"],
          relatedCalculator: { label: "NNH Calculator", section: "epi" },
        },
        {
          term: "Absolute Risk Reduction (ARR)",
          definition: "The absolute difference in event rates between control and treatment groups (CER − TER). Unlike RRR, ARR reflects the actual clinical benefit and is not inflated by low baseline risk.",
          difficulty: "intermediate",
          formula: "\\text{ARR} = CER - TER = p_c - p_t",
          seeAlso: ["Relative Risk Reduction (RRR)", "Number Needed to Treat (NNT)", "Relative Risk (RR)"],
        },
        {
          term: "Relative Risk Reduction (RRR)",
          definition: "The proportional reduction in risk between treatment and control (ARR/CER). RRR can be misleadingly large when the baseline risk is very low.",
          difficulty: "intermediate",
          formula: "\\text{RRR} = \\frac{CER - TER}{CER} = \\frac{\\text{ARR}}{CER}",
          commonMistakes: ["Using RRR alone without ARR — a 50% RRR sounds impressive but may represent a tiny absolute benefit."],
          seeAlso: ["Absolute Risk Reduction (ARR)", "Relative Risk (RR)"],
        },
        {
          term: "Standardized Mean Difference (SMD)",
          definition: "An effect size expressing the difference between two group means in standard deviation units. Used in meta-analyses when studies measure the same outcome using different scales. Cohen's d and Hedges' g are common variants.",
          difficulty: "advanced",
          formula: "\\text{SMD} = \\frac{\\bar{x}_1 - \\bar{x}_2}{s_{\\text{pooled}}}",
          seeAlso: ["Cohen's d", "Hedges' g", "Forest Plot"],
        },
      ],
    },
    {
      title: "Survival Analysis",
      icon: "⏱️",
      color: SECTION_COLORS["Survival Analysis"],
      entries: [
        {
          term: "Censoring",
          definition: "Occurs when the exact survival time is unknown — typically because the event has not occurred by study end (right-censoring), the subject withdrew, or was lost to follow-up. A defining feature of survival analysis.",
          difficulty: "intermediate",
          commonMistakes: ["Excluding censored observations instead of accounting for them — this biases survival estimates upward."],
          seeAlso: ["Kaplan-Meier Curve", "Hazard Ratio (HR)"],
        },
        {
          term: "Kaplan-Meier Estimator",
          definition: "A non-parametric estimator of the survival function, plotting the probability of surviving past successive time points. Accounts for censored data. The curve steps down at each event time.",
          difficulty: "intermediate",
          formula: "\\hat{S}(t) = \\prod_{t_i \\leq t}\\left(1-\\frac{d_i}{n_i}\\right)",
          seeAlso: ["Censoring", "Hazard Ratio (HR)", "Log-Rank Test"],
          relatedCalculator: { label: "Survival Analysis", section: "tabulation", tab: "survival" },
        },
        {
          term: "Hazard Ratio (HR)",
          definition: "The ratio of the instantaneous risk (hazard) of the event in one group to another at any given time. Under the Cox proportional hazards model, HR is assumed constant over time. HR = 2 means the event rate is twice as high.",
          difficulty: "advanced",
          formula: "h(t) = h_0(t)\\exp(\\beta_1 x_1 + \\cdots + \\beta_p x_p)",
          whenToUse: "To compare survival between groups while adjusting for covariates using Cox regression.",
          seeAlso: ["Kaplan-Meier Estimator", "Cox Proportional Hazards Model", "Censoring"],
        },
        {
          term: "Log-Rank Test",
          definition: "A non-parametric test comparing survival curves between two or more groups. Tests whether the probability of an event differs between groups at any point during follow-up. Sensitive to late differences.",
          difficulty: "intermediate",
          seeAlso: ["Kaplan-Meier Estimator", "Hazard Ratio (HR)"],
        },
        {
          term: "Cox Proportional Hazards Model",
          definition: "A semi-parametric regression model for survival data. Estimates hazard ratios for predictors while leaving the baseline hazard unspecified. The proportional hazards assumption (constant HR over time) must be checked.",
          difficulty: "advanced",
          seeAlso: ["Hazard Ratio (HR)", "Kaplan-Meier Estimator", "Proportional Hazards Assumption"],
        },
        {
          term: "Competing Risks",
          definition: "Events that prevent the event of interest from occurring (e.g., death from other causes when studying cancer recurrence). Standard survival analysis methods may overestimate the cumulative incidence when competing risks are present.",
          difficulty: "advanced",
          whenToUse: "When studying a specific event in the presence of other events that could prevent it.",
          seeAlso: ["Kaplan-Meier Estimator", "Cumulative Incidence Function", "Fine-Gray Model"],
          relatedCalculator: { label: "Competing Risks", section: "epi" },
        },
        {
          term: "Cumulative Incidence Function",
          definition: "The probability of experiencing an event by a given time in the presence of competing risks. Unlike the Kaplan-Meier estimator, the CIF accounts for competing events and does not overestimate incidence.",
          difficulty: "advanced",
          seeAlso: ["Competing Risks", "Kaplan-Meier Estimator", "Gray's Test"],
        },
      ],
    },
    {
      title: "Bayesian Statistics",
      icon: "🎲",
      color: SECTION_COLORS["Bayesian Statistics"],
      entries: [
        {
          term: "Prior Distribution",
          definition: "The initial probability distribution representing uncertainty about a parameter before observing any data. May be informed (based on previous studies) or uninformative/vague. Updated with observed data to produce the posterior.",
          difficulty: "intermediate",
          seeAlso: ["Posterior Distribution", "Bayes Factor (BF)", "Conjugate Prior"],
        },
        {
          term: "Posterior Distribution",
          definition: "The updated probability distribution of a parameter after combining the prior with observed data via Bayes' theorem. Represents all current knowledge about the parameter, with uncertainty quantified directly by its spread.",
          difficulty: "intermediate",
          formula: "p(\\theta \\mid y) = \\frac{p(y \\mid \\theta)\\,p(\\theta)}{p(y)}",
          seeAlso: ["Prior Distribution", "Bayes Factor (BF)", "Credible Interval (CrI)"],
        },
        {
          term: "Bayes Factor (BF)",
          definition: "The ratio of the marginal likelihood under the alternative hypothesis to that under the null. BF₁₀ > 1 supports H₁; BF₁₀ < 1 supports H₀. Unlike p-values, Bayes factors can provide evidence *for* the null.",
          difficulty: "advanced",
          whenToUse: "When you want to quantify evidence for or against a hypothesis rather than just reject/fail to reject.",
          commonMistakes: ["Interpreting BF = 3 as \"3 times more likely\" — the correct interpretation is that the data are 3 times more probable under H₁ than H₀."],
          seeAlso: ["Prior Distribution", "Posterior Distribution", "Credible Interval (CrI)"],
        },
        {
          term: "Credible Interval (CrI)",
          definition: "The Bayesian analogue of a confidence interval. A 95% CrI contains the true parameter value with 95% posterior probability — a direct probability statement that frequentist CIs do not provide.",
          difficulty: "advanced",
          seeAlso: ["Confidence Interval (CI)", "Posterior Distribution", "Highest Posterior Density (HPD) Interval"],
        },
        {
          term: "Markov Chain Monte Carlo (MCMC)",
          definition: "A computational method for drawing samples from the posterior distribution when it cannot be derived analytically. Algorithms include Metropolis-Hastings, Gibbs sampling, and HMC (used by Stan). Convergence assessed via trace plots and R-hat (< 1.01).",
          difficulty: "advanced",
          seeAlso: ["Posterior Distribution", "Convergence Diagnostic"],
        },
        {
          term: "Highest Posterior Density (HPD) Interval",
          definition: "The narrowest interval containing a given posterior probability (e.g., 95%). Every point inside the HPD has higher density than every point outside. For skewed posteriors, HPD is narrower than equal-tailed intervals.",
          difficulty: "advanced",
          seeAlso: ["Credible Interval (CrI)", "Posterior Distribution"],
        },
        {
          term: "Conjugate Prior",
          definition: "A prior distribution that, when combined with a given likelihood, yields a posterior in the same distribution family. Simplifies computation (closed-form updates). Examples: Beta-Binomial, Normal-Normal, Gamma-Poisson.",
          difficulty: "advanced",
          seeAlso: ["Prior Distribution", "Posterior Distribution"],
        },
      ],
    },
    {
      title: "Missing Data",
      icon: "❓",
      color: SECTION_COLORS["Missing Data"],
      entries: [
        {
          term: "MCAR (Missing Completely at Random)",
          definition: "Missingness is independent of both observed and unobserved data — the missing values are a simple random subsample. The strictest assumption; rarely plausible in practice. Under MCAR, complete-case analysis yields unbiased but less precise estimates.",
          difficulty: "intermediate",
          seeAlso: ["MAR (Missing at Random)", "MNAR (Missing Not at Random)", "Complete-Case Analysis (Listwise Deletion)"],
        },
        {
          term: "MAR (Missing at Random)",
          definition: "Missingness depends only on observed variables, not on the missing values themselves after conditioning on what is observed. The default assumption for most modern missing data methods (e.g., multiple imputation, FIML).",
          difficulty: "intermediate",
          seeAlso: ["MCAR (Missing Completely at Random)", "MNAR (Missing Not at Random)", "Multiple Imputation (MI)"],
        },
        {
          term: "MNAR (Missing Not at Random)",
          definition: "Missingness depends on the missing values themselves, even after accounting for observed data. Cannot be verified from the data alone — requires sensitivity analysis or external information.",
          difficulty: "advanced",
          whenToUse: "When you suspect the reason for missingness is related to the missing value itself (e.g., patients with severe symptoms dropping out).",
          seeAlso: ["MAR (Missing at Random)", "Sensitivity Analysis for Missing Data"],
        },
        {
          term: "Complete-Case Analysis (Listwise Deletion)",
          definition: "Excluding any observation with one or more missing values. Simple but wasteful — reduces sample size and introduces bias unless data are MCAR. Should generally be avoided except when missingness is minimal (< 5%).",
          difficulty: "intermediate",
          commonMistakes: ["Using listwise deletion when missingness is not MCAR — this introduces bias."],
          seeAlso: ["MCAR (Missing Completely at Random)", "Multiple Imputation (MI)", "Available-Case Analysis (Pairwise Deletion)"],
        },
        {
          term: "Available-Case Analysis (Pairwise Deletion)",
          definition: "Using all available non-missing values for each calculation. Preserves more information than listwise deletion but can produce inconsistent sample sizes and non-positive-definite covariance matrices.",
          difficulty: "intermediate",
          seeAlso: ["Complete-Case Analysis (Listwise Deletion)", "Multiple Imputation (MI)"],
        },
        {
          term: "Multiple Imputation (MI)",
          definition: "Creating M complete datasets by imputing missing values from a predictive model that incorporates uncertainty (e.g., MICE), analyzing each separately, and pooling results using Rubin's rules. Standard practice: M = 20–100.",
          difficulty: "advanced",
          whenToUse: "When data are MAR and you want valid inference that accounts for imputation uncertainty.",
          seeAlso: ["MAR (Missing at Random)", "MICE (Multiple Imputation by Chained Equations)", "Rubin's Rules"],
        },
        {
          term: "MICE (Multiple Imputation by Chained Equations)",
          definition: "A flexible MI approach that specifies a separate conditional model for each variable with missing values. Imputations are generated iteratively, cycling through each variable until convergence. Handles mixed variable types naturally.",
          difficulty: "advanced",
          seeAlso: ["Multiple Imputation (MI)", "MAR (Missing at Random)"],
        },
        {
          term: "Full Information Maximum Likelihood (FIML)",
          definition: "A model-based approach that uses all available data to estimate parameters by maximizing the likelihood for each observation using its observed variables only. More efficient than ad-hoc methods under MAR.",
          difficulty: "advanced",
          seeAlso: ["Multiple Imputation (MI)", "MAR (Missing at Random)"],
        },
        {
          term: "Sensitivity Analysis for Missing Data",
          definition: "A systematic exploration of how conclusions change under different assumptions about the missingness mechanism (e.g., tipping-point analysis). Essential when MNAR cannot be ruled out.",
          difficulty: "advanced",
          seeAlso: ["MNAR (Missing Not at Random)", "Multiple Imputation (MI)"],
        },
      ],
    },
    // ── NEW EPI/CLINICAL SECTIONS ──────────────────────────────────────
    {
      title: "Epidemiology Measures",
      icon: "🧬",
      color: SECTION_COLORS["Epidemiology Measures"],
      entries: [
        {
          term: "Incidence",
          definition: "The rate of new cases developing in a population over a specified time period. Can be expressed as cumulative incidence (risk) or incidence rate (density). Fundamental measure of disease occurrence.",
          difficulty: "basic",
          seeAlso: ["Cumulative Incidence", "Incidence Rate (Incidence Density)", "Prevalence"],
          relatedCalculator: { label: "Incidence Rate", section: "epi" },
        },
        {
          term: "Cumulative Incidence",
          definition: "The proportion of at-risk individuals who develop the disease over a specified time period. A dimensionless quantity between 0 and 1, equivalent to risk. Requires knowing the population at risk at the start.",
          difficulty: "intermediate",
          formula: "\\text{CI} = \\frac{\\text{new cases}}{\\text{population at risk at start}}",
          whenToUse: "When you have a defined cohort and want to estimate the probability of developing disease over a fixed period.",
          seeAlso: ["Incidence Rate (Incidence Density)", "Relative Risk (RR)", "Attributable Fraction"],
          relatedCalculator: { label: "Cumulative Incidence", section: "epi" },
        },
        {
          term: "Incidence Rate (Incidence Density)",
          definition: "The number of new cases per unit of person-time at risk. Unlike cumulative incidence, it accounts for varying follow-up times and can exceed 1. Units are 1/time (e.g., per 1,000 person-years).",
          difficulty: "intermediate",
          formula: "\\text{IR} = \\frac{\\text{new cases}}{\\text{total person-time at risk}}",
          seeAlso: ["Cumulative Incidence", "Person-Time", "Rate Ratio (IRR)"],
          relatedCalculator: { label: "Incidence Rate", section: "epi" },
        },
        {
          term: "Prevalence",
          definition: "The proportion of a population that has a condition at a specified point in time (point prevalence) or during a specified period (period prevalence). Reflects both incidence and disease duration.",
          difficulty: "basic",
          formula: "\\text{Prevalence} = \\frac{\\text{existing cases}}{\\text{total population}}",
          whenToUse: "To estimate the burden of disease in a population at a given time.",
          seeAlso: ["Incidence", "Prevalence Odds Ratio", "Prevalence Ratio"],
          relatedCalculator: { label: "Prevalence", section: "epi" },
        },
        {
          term: "Point Prevalence",
          definition: "The proportion of individuals with a disease at a specific point in time. A cross-sectional snapshot. Also called 'prevalence' when no time qualifier is specified.",
          difficulty: "basic",
          seeAlso: ["Prevalence", "Period Prevalence", "Cross-sectional Study"],
        },
        {
          term: "Period Prevalence",
          definition: "The proportion of individuals with a disease at any time during a specified period. Combines point prevalence with new cases arising during the period.",
          difficulty: "basic",
          seeAlso: ["Point Prevalence", "Incidence"],
        },
        {
          term: "Prevalence Ratio",
          definition: "The ratio of prevalence in the exposed group to prevalence in the unexposed group. Used in cross-sectional studies. More intuitive than prevalence odds ratio for communicating associations.",
          difficulty: "intermediate",
          formula: "\\text{PR} = \\frac{\\text{Prevalence}_{\\text{exposed}}}{\\text{Prevalence}_{\\text{unexposed}}}",
          whenToUse: "In cross-sectional studies when you want to compare disease frequency between groups.",
          seeAlso: ["Prevalence Odds Ratio", "Relative Risk (RR)", "Cross-sectional Study"],
          relatedCalculator: { label: "Prevalence Ratio", section: "epi" },
        },
        {
          term: "Prevalence Odds Ratio",
          definition: "The ratio of the odds of disease in the exposed group to the odds in the unexposed group, derived from cross-sectional data. Mathematically similar to the odds ratio from case-control studies.",
          difficulty: "intermediate",
          formula: "\\text{POR} = \\frac{a \\cdot d}{b \\cdot c}",
          seeAlso: ["Prevalence Ratio", "Odds Ratio (OR)", "Cross-sectional Study"],
          relatedCalculator: { label: "Prevalence Odds Ratio", section: "epi" },
        },
        {
          term: "Rate Ratio (Incidence Rate Ratio)",
          definition: "The ratio of two incidence rates. IRR = 2 means the event rate is twice as high in the exposed group. Used in cohort studies with person-time data.",
          difficulty: "intermediate",
          formula: "\\text{IRR} = \\frac{\\text{Rate}_{\\text{exposed}}}{\\text{Rate}_{\\text{unexposed}}} = \\frac{a/PT_e}{c/PT_u}",
          whenToUse: "When comparing disease rates between groups with varying follow-up times.",
          seeAlso: ["Incidence Rate (Incidence Density)", "Relative Risk (RR)", "Rate Difference"],
          relatedCalculator: { label: "Rate Ratio", section: "epi" },
        },
        {
          term: "Rate Difference (Attributable Rate)",
          definition: "The absolute difference between two incidence rates. Represents the excess rate in the exposed group attributable to the exposure. Inversely related to the Number Needed to Harm (NNH).",
          difficulty: "intermediate",
          formula: "\\text{RD} = \\text{Rate}_{\\text{exposed}} - \\text{Rate}_{\\text{unexposed}}",
          seeAlso: ["Rate Ratio (Incidence Rate Ratio)", "Attributable Fraction", "Number Needed to Harm (NNH)"],
          relatedCalculator: { label: "Rate Difference", section: "epi" },
        },
        {
          term: "Person-Time",
          definition: "The total time that all individuals in a study population are at risk of experiencing the event. Each individual contributes time from entry until event, censoring, or study end. Units: person-years, person-months, etc.",
          difficulty: "intermediate",
          seeAlso: ["Incidence Rate (Incidence Density)", "Censoring"],
        },
        {
          term: "Standardized Mortality/Morbidity Ratio (SMR)",
          definition: "The ratio of observed events to expected events (based on reference population rates). SMR > 1 indicates excess events. Used in occupational and environmental epidemiology.",
          difficulty: "intermediate",
          formula: "\\text{SMR} = \\frac{\\text{Observed}}{\\text{Expected}}",
          whenToUse: "To compare disease occurrence in a study population to a reference population, adjusting for age and sex.",
          seeAlso: ["Directly Standardized Rate", "Indirectly Standardized Rate"],
          relatedCalculator: { label: "SMR / SIR", section: "epi" },
        },
        {
          term: "Directly Standardized Rate",
          definition: "A summary rate adjusted for differences in age (or other) distributions between populations. Calculated by applying stratum-specific rates from the study population to a standard population. Allows fair comparison between populations.",
          difficulty: "advanced",
          whenToUse: "To compare rates between populations with different age structures.",
          seeAlso: ["Indirectly Standardized Rate", "Standardized Mortality/Morbidity Ratio (SMR)"],
          relatedCalculator: { label: "Direct Std Rate", section: "epi" },
        },
        {
          term: "Indirectly Standardized Rate",
          definition: "A summary rate adjusted by applying reference population rates to the study population structure, then computing an SMR. Used when stratum-specific rates in the study population are unreliable (small numbers).",
          difficulty: "advanced",
          seeAlso: ["Directly Standardized Rate", "Standardized Mortality/Morbidity Ratio (SMR)"],
          relatedCalculator: { label: "Indirect Std Rate", section: "epi" },
        },
        {
          term: "Life Table Method",
          definition: "A method for estimating survival probabilities by dividing follow-up into intervals and calculating the probability of surviving each interval. Historically used in demography; predecessor to the Kaplan-Meier method.",
          difficulty: "advanced",
          seeAlso: ["Kaplan-Meier Estimator", "Cumulative Incidence"],
        },
      ],
    },
    {
      title: "Diagnostic Test Evaluation",
      icon: "🩺",
      color: SECTION_COLORS["Diagnostic Test Evaluation"],
      entries: [
        {
          term: "Diagnostic Accuracy",
          definition: "The overall proportion of correct test results (both positive and negative). Limited as a single measure because it doesn't distinguish between sensitivity and specificity, and is affected by prevalence.",
          difficulty: "basic",
          formula: "\\text{Accuracy} = \\frac{TP+TN}{TP+TN+FP+FN}",
          commonMistakes: ["Relying on accuracy alone — a test can have high accuracy in a low-prevalence population by simply calling most results negative."],
          seeAlso: ["Sensitivity (True Positive Rate)", "Specificity (True Negative Rate)", "AUC"],
        },
        {
          term: "AUC (Area Under the ROC Curve)",
          definition: "A summary measure of a diagnostic test's discriminatory ability across all thresholds. 0.5 = no discrimination (random), 0.7–0.8 = acceptable, 0.8–0.9 = excellent, > 0.9 = outstanding.",
          difficulty: "intermediate",
          formula: "\\text{AUC} = \\int_0^1 \\text{TPR}(t)\\,d\\text{FPR}(t)",
          seeAlso: ["Receiver Operating Characteristic (ROC) Curve", "Sensitivity (True Positive Rate)", "Specificity (True Negative Rate)"],
        },
        {
          term: "Youden's J Statistic",
          definition: "A single summary of ROC performance: J = Sensitivity + Specificity − 1. The threshold that maximizes J is often chosen as the optimal cutoff. Ranges from 0 (no discrimination) to 1 (perfect).",
          difficulty: "intermediate",
          formula: "J = \\text{Sensitivity} + \\text{Specificity} - 1",
          seeAlso: ["Receiver Operating Characteristic (ROC) Curve", "AUC"],
        },
        {
          term: "Bayes' Theorem (Diagnostic Context)",
          definition: "The formula for updating pre-test probability to post-test probability using test characteristics (sensitivity, specificity). Post-test odds = Pre-test odds × LR+. Fundamental to evidence-based diagnosis.",
          difficulty: "intermediate",
          formula: "\\frac{P(D|+)}{P(\\neg D|+)} = \\frac{P(+|D)}{P(+|\\neg D)} \\times \\frac{P(D)}{P(\\neg D)}",
          whenToUse: "Every time you interpret a diagnostic test result — pre-test probability determines post-test probability.",
          seeAlso: ["Likelihood Ratio (LR+/LR−)", "Positive Predictive Value (PPV)"],
        },
        {
          term: "Pre-test Probability",
          definition: "The probability of disease before a diagnostic test is performed. Usually estimated from prevalence, risk factors, or clinical judgment. Determines the predictive value of any test result.",
          difficulty: "intermediate",
          seeAlso: ["Post-test Probability", "Bayes' Theorem (Diagnostic Context)", "Prevalence"],
        },
        {
          term: "Post-test Probability",
          definition: "The probability of disease after a test result is known. Calculated using Bayes' theorem with pre-test probability and the likelihood ratio of the test result.",
          difficulty: "intermediate",
          seeAlso: ["Pre-test Probability", "Bayes' Theorem (Diagnostic Context)", "Likelihood Ratio (LR+/LR−)"],
        },
        {
          term: "Two-by-Two Table",
          definition: "The fundamental display for diagnostic test evaluation, arranging test results (positive/negative) against true disease status (present/absent). All diagnostic metrics derive from the four cells: TP, FP, FN, TN.",
          difficulty: "basic",
          seeAlso: ["Sensitivity (True Positive Rate)", "Specificity (True Negative Rate)", "Positive Predictive Value (PPV)"],
          relatedCalculator: { label: "2×2 Measures", section: "epi" },
        },
        {
          term: "Diagnostic Odds Ratio (DOR)",
          definition: "The ratio of the odds of a positive test in diseased individuals to the odds of a positive test in non-diseased individuals. DOR = (TP×TN)/(FP×FN). Ranges from 0 to ∞; higher = better discrimination.",
          difficulty: "advanced",
          formula: "\\text{DOR} = \\frac{TP \\times TN}{FP \\times FN} = \\frac{\\text{LR}^+}{\\text{LR}^-}",
          seeAlso: ["Likelihood Ratio (LR+/LR−)", "Odds Ratio (OR)"],
        },
      ],
    },
    {
      title: "Bias & Confounding",
      icon: "⚠️",
      color: SECTION_COLORS["Bias & Confounding"],
      entries: [
        {
          term: "Confounding",
          definition: "A distortion of the association between exposure and outcome caused by a third variable (confounder) that is associated with both the exposure and the outcome, but is not on the causal pathway.",
          difficulty: "intermediate",
          whenToUse: "Always consider confounding in observational studies — randomization is the only method that controls for both known and unknown confounders.",
          commonMistakes: ["Ignoring confounding in observational studies — the crude association may be entirely due to confounders."],
          seeAlso: ["Confounding by Indication", "Randomization", "Propensity Score Matching", "Stratification"],
        },
        {
          term: "Confounder",
          definition: "A variable that is (1) associated with the exposure, (2) associated with the outcome, and (3) not on the causal pathway between exposure and outcome. If any condition is violated, it is not a true confounder.",
          difficulty: "intermediate",
          seeAlso: ["Confounding", "Collider Bias", "Mediator"],
        },
        {
          term: "Selection Bias",
          definition: "Systematic error arising from the way study participants are selected or lost to follow-up, leading to a sample that is not representative of the target population. Can distort observed associations.",
          difficulty: "intermediate",
          commonMistakes: ["Forgetting that loss to follow-up can introduce selection bias even in randomized trials."],
          seeAlso: ["Information Bias", "Attrition Bias", "Healthy Worker Effect"],
        },
        {
          term: "Information Bias",
          definition: "Systematic error in measuring exposure or outcome data. Includes misclassification, recall bias, and observer bias. Can be differential (differing between groups) or non-differential (affecting both groups equally).",
          difficulty: "intermediate",
          seeAlso: ["Selection Bias", "Recall Bias", "Misclassification Bias"],
        },
        {
          term: "Recall Bias",
          definition: "A type of information bias where cases remember exposures differently than controls (or vice versa). Particularly problematic in case-control studies where exposure assessment relies on memory.",
          difficulty: "intermediate",
          seeAlso: ["Information Bias", "Case-Control Study"],
        },
        {
          term: "Detection Bias",
          definition: "Systematic differences in the completeness or accuracy of outcome assessment between study groups. Occurs when the effort to detect outcomes differs between exposed and unexposed groups.",
          difficulty: "intermediate",
          seeAlso: ["Information Bias", "Blinding"],
        },
        {
          term: "Attrition Bias",
          definition: "Systematic differences between completers and non-completers of a study. When dropout rates or reasons differ between groups, the remaining sample may no longer be comparable.",
          difficulty: "intermediate",
          seeAlso: ["Selection Bias", "Intention-to-Treat (ITT)", "Loss to Follow-up"],
        },
        {
          term: "Misclassification Bias",
          definition: "Error in classifying individuals into categories of exposure or disease status. Non-differential misclassification (equal across groups) typically biases toward the null. Differential misclassification can bias in either direction.",
          difficulty: "advanced",
          formula: "\\text{Corrected OR} = \\frac{\\text{Observed OR}}{\\text{Bias Factor}}",
          whenToUse: "When you suspect exposure or outcome measurement is imperfect and want to quantify the bias.",
          seeAlso: ["Information Bias", "Sensitivity Analysis", "E-value"],
          relatedCalculator: { label: "Misclassification Bias", section: "epi" },
        },
        {
          term: "Collider Bias",
          definition: "Bias that occurs when conditioning on a variable that is jointly caused by the exposure and outcome (a collider). Can create spurious associations or mask true ones. Common in case-control studies matching on disease status.",
          difficulty: "advanced",
          seeAlso: ["Confounding", "Selection Bias", "DAG (Directed Acyclic Graph)"],
        },
        {
          term: "DAG (Directed Acyclic Graph)",
          definition: "A graphical representation of causal relationships between variables. Arrows indicate causal direction. DAGs help identify confounders, mediators, colliders, and the minimal set of variables to adjust for.",
          difficulty: "advanced",
          whenToUse: "When planning an analysis to determine which variables to adjust for and which to leave alone.",
          seeAlso: ["Confounding", "Collider Bias", "Mediator"],
        },
        {
          term: "Mediator",
          definition: "A variable on the causal pathway between exposure and outcome. The exposure causes the mediator, which in turn causes the outcome. Adjusting for a mediator blocks part of the causal effect and is usually inappropriate when estimating total effects.",
          difficulty: "advanced",
          seeAlso: ["Confounding", "DAG (Directed Acyclic Graph)", "Confounder"],
        },
        {
          term: "Effect Modification (Interaction)",
          definition: "When the effect of an exposure on the outcome differs across levels of another variable (the modifier). Unlike confounding, effect modification is a real biological phenomenon and should be reported, not controlled.",
          difficulty: "advanced",
          commonMistakes: ["Stratifying to 'control' effect modification — you should report the stratum-specific estimates, not pool them."],
          seeAlso: ["Confounding", "Interaction Effect", "Stratification"],
        },
        {
          term: "E-value",
          definition: "The minimum strength of association (on the risk ratio scale) that an unmeasured confounder would need to have with both the exposure and the outcome to explain away the observed exposure-outcome association. Larger E-value = more robust to unmeasured confounding.",
          difficulty: "advanced",
          formula: "\\text{E-value} = RR + \\sqrt{RR \\times (RR-1)}",
          whenToUse: "To assess how vulnerable your causal claim is to unmeasured confounding in observational studies.",
          seeAlso: ["Confounding", "Sensitivity Analysis", "Misclassification Bias"],
          relatedCalculator: { label: "E-value", section: "epi" },
        },
        {
          term: "Propensity Score Matching",
          definition: "A method to reduce confounding in observational studies by matching exposed and unexposed individuals on their probability (propensity) of receiving the exposure, estimated from observed covariates.",
          difficulty: "advanced",
          seeAlso: ["Confounding", "Confounding by Indication", "Instrumental Variable (IV) Design"],
        },
        {
          term: "Stratification",
          definition: "Analyzing associations within subgroups (strata) of a confounding variable. Within each stratum, the confounder is held constant, removing its confounding effect. Mantel-Haenszel methods combine stratum-specific estimates.",
          difficulty: "intermediate",
          seeAlso: ["Confounding", "Effect Modification (Interaction)", "Mantel-Haenszel Method"],
        },
        {
          term: "Mantel-Haenszel Method",
          definition: "A method for combining stratum-specific estimates (e.g., odds ratios) from a stratified analysis into a single weighted summary estimate. Controls for confounding while accounting for the stratification variable.",
          difficulty: "advanced",
          seeAlso: ["Stratification", "Confounding", "Odds Ratio (OR)"],
        },
        {
          term: "Internal Validity",
          definition: "The degree to which the results of a study are free from bias (i.e., the study was conducted properly). A prerequisite for external validity. Assessed using tools like the Cochrane Risk of Bias tool.",
          difficulty: "intermediate",
          seeAlso: ["External Validity", "Selection Bias", "Information Bias"],
        },
        {
          term: "External Validity (Generalizability)",
          definition: "The extent to which study findings can be generalized to other populations, settings, or times. Depends on how representative the study sample is of the target population.",
          difficulty: "intermediate",
          seeAlso: ["Internal Validity", "Pragmatic Trial"],
        },
        {
          term: "Attrition",
          definition: "Loss of participants during a study (dropouts, loss to follow-up, death). If differential between groups, can introduce attrition bias and compromise both internal and external validity.",
          difficulty: "intermediate",
          seeAlso: ["Attrition Bias", "Selection Bias", "Intention-to-Treat (ITT)"],
        },
      ],
    },
    {
      title: "Meta-Analysis Concepts",
      icon: "📐",
      color: SECTION_COLORS["Meta-Analysis Concepts"],
      entries: [
        {
          term: "Meta-Analysis",
          definition: "A statistical method that combines results from multiple independent studies to produce a single summary estimate. Increases statistical power and precision. Requires assessing heterogeneity between studies.",
          difficulty: "intermediate",
          whenToUse: "When multiple studies address the same question and you want a quantitative synthesis of the evidence.",
          seeAlso: ["Heterogeneity (I²)", "Forest Plot", "Publication Bias", "Fixed-Effect Model", "Random-Effects Model"],
        },
        {
          term: "Heterogeneity (I²)",
          definition: "The degree of variability in study results beyond what would be expected by chance alone. I² ranges from 0% (no heterogeneity) to 100% (maximal heterogeneity). Benchmarks: 25% low, 50% moderate, 75% high.",
          difficulty: "intermediate",
          formula: "I^2 = \\frac{Q - df}{Q} \\times 100\\%",
          whenToUse: "To assess whether studies are sufficiently similar to warrant pooling.",
          seeAlso: ["Meta-Analysis", "Forest Plot", "Cochran's Q"],
        },
        {
          term: "Fixed-Effect Model",
          definition: "A meta-analysis model assuming all studies share a single true effect size. Differences between study estimates are due solely to sampling error. Appropriate when studies are functionally identical.",
          difficulty: "intermediate",
          seeAlso: ["Random-Effects Model", "Meta-Analysis", "Heterogeneity (I²)"],
        },
        {
          term: "Random-Effects Model",
          definition: "A meta-analysis model allowing the true effect size to vary between studies. Incorporates between-study heterogeneity into the confidence interval. Generally produces wider (more conservative) CIs than fixed-effect models.",
          difficulty: "intermediate",
          whenToUse: "When studies differ in design, populations, or interventions — the most common choice in practice.",
          seeAlso: ["Fixed-Effect Model", "Meta-Analysis", "DerSimonian-Laird Method"],
        },
        {
          term: "DerSimonian-Laird Method",
          definition: "The most common method for estimating between-study variance (τ²) in random-effects meta-analysis. Uses a moment-based estimator. Widely implemented but can be biased with few studies.",
          difficulty: "advanced",
          seeAlso: ["Random-Effects Model", "Tau-squared (τ²)"],
        },
        {
          term: "Tau-squared (τ²)",
          definition: "The estimated between-study variance in a random-effects meta-analysis. τ² = 0 indicates no heterogeneity. τ is the standard deviation of true effects across studies.",
          difficulty: "advanced",
          formula: "\\tau^2 = \\frac{Q - df}{c}",
          seeAlso: ["Heterogeneity (I²)", "Random-Effects Model"],
        },
        {
          term: "Cochran's Q",
          definition: "A chi-square-based test for heterogeneity in meta-analysis. Tests whether the variability in effect sizes exceeds what would be expected from sampling error alone. Significant Q suggests heterogeneity.",
          difficulty: "intermediate",
          seeAlso: ["Heterogeneity (I²)", "Tau-squared (τ²)"],
        },
        {
          term: "Publication Bias",
          definition: "The systematic underrepresentation of studies with null or negative findings in the published literature. Can substantially bias meta-analysis results toward overestimating effects.",
          difficulty: "intermediate",
          whenToUse: "Always consider when conducting a meta-analysis — search for unpublished studies and assess funnel plot asymmetry.",
          commonMistakes: ["Ignoring publication bias — it is one of the greatest threats to meta-analysis validity."],
          seeAlso: ["Funnel Plot", "Egger's Test", "Trim and Fill Method", "Meta-Analysis"],
        },
        {
          term: "Funnel Plot",
          definition: "A scatter plot of effect sizes (x-axis) against a measure of study precision (y-axis, usually SE or sample size). Asymmetry suggests publication bias or small-study effects. Symmetric = no bias.",
          difficulty: "intermediate",
          seeAlso: ["Publication Bias", "Egger's Test", "Meta-Analysis"],
        },
        {
          term: "Egger's Test",
          definition: "A statistical test for funnel plot asymmetry in meta-analysis. Regresses the standardized effect size on precision (1/SE). A significant intercept suggests small-study effects or publication bias.",
          difficulty: "advanced",
          formula: "\\frac{\\hat{\\theta}}{\\text{SE}(\\hat{\\theta})} = \\alpha + \\beta \\cdot \\frac{1}{\\text{SE}}",
          seeAlso: ["Funnel Plot", "Publication Bias"],
        },
        {
          term: "Trim and Fill Method",
          definition: "A non-parametric method to estimate the number and results of missing studies due to publication bias, then 'fill' them in and recalculate the pooled estimate. Provides a bias-adjusted summary effect.",
          difficulty: "advanced",
          seeAlso: ["Publication Bias", "Funnel Plot", "Egger's Test"],
        },
        {
          term: "Pooled Estimate",
          definition: "The summary effect size obtained by combining individual study estimates in a meta-analysis. The weighted average of study-specific effects, with weights typically based on inverse variance.",
          difficulty: "intermediate",
          formula: "\\hat{\\theta}_{\\text{pooled}} = \\frac{\\sum w_i \\hat{\\theta}_i}{\\sum w_i}",
          seeAlso: ["Meta-Analysis", "Forest Plot", "Fixed-Effect Model", "Random-Effects Model"],
        },
        {
          term: "Weight (Meta-Analysis)",
          definition: "The contribution of each study to the pooled estimate. In inverse-variance weighting, studies with smaller variance (larger sample size, more events) receive more weight.",
          difficulty: "intermediate",
          formula: "w_i = \\frac{1}{\\text{Var}(\\hat{\\theta}_i)}",
          seeAlso: ["Pooled Estimate", "Forest Plot", "Inverse Variance Method"],
        },
        {
          term: "Subgroup Analysis",
          definition: "Analyzing treatment effects separately within predefined subgroups (e.g., by age, sex, disease severity) in a meta-analysis. Can explore heterogeneity but is prone to false positives if not pre-specified.",
          difficulty: "advanced",
          commonMistakes: ["Performing many post-hoc subgroup analyses without correction — this inflates false positive rates."],
          seeAlso: ["Meta-Analysis", "Heterogeneity (I²)", "Meta-Regression"],
        },
        {
          term: "Meta-Regression",
          definition: "A regression extension of meta-analysis where study-level covariates (e.g., mean age, dose, follow-up duration) are used to explain heterogeneity between studies. Requires a sufficient number of studies (typically ≥ 10).",
          difficulty: "advanced",
          seeAlso: ["Meta-Analysis", "Heterogeneity (I²)", "Subgroup Analysis"],
        },
        {
          term: "Dose-Response Meta-Analysis",
          definition: "A meta-analysis that examines how the effect size changes across different levels of exposure. Can be linear or non-linear. Requires multiple studies reporting effects at different exposure levels.",
          difficulty: "advanced",
          seeAlso: ["Meta-Analysis", "Non-linear Dose-Response"],
        },
      ],
    },
  ];

  // ── State ───────────────────────────────────────────────────────────
  let searchInput = $state("");
  let activeFilter = $state<"all" | "basic" | "intermediate" | "advanced">("all");
  let expandedTerms = $state<Set<string>>(new Set());
  let favorites = $state<Set<string>>(loadFavorites());
  let recentlyViewed = $state<string[]>(loadRecent());
  let focusedIndex = $state(-1);
  let searchInputEl: HTMLInputElement | undefined = $state(undefined);

  let trimmedQuery = $derived(searchInput.trim().toLowerCase());
  let isSearching = $derived(trimmedQuery.length > 0);

  let totalTermCount = $derived(
    SECTIONS.reduce((sum, s) => sum + s.entries.length, 0),
  );

  // ── All entries flat (for search + keyboard nav) ────────────────────
  let allEntries = $derived(
    SECTIONS.flatMap((s) =>
      s.entries.map((e) => ({ ...e, sectionTitle: s.title, sectionColor: s.color })),
    ),
  );

  // ── Search results ──────────────────────────────────────────────────
  let searchResults = $derived.by(() => {
    if (!trimmedQuery) return [];
    return allEntries.filter(
      (e) =>
        e.term.toLowerCase().includes(trimmedQuery) ||
        e.definition.toLowerCase().includes(trimmedQuery) ||
        (e.whenToUse && e.whenToUse.toLowerCase().includes(trimmedQuery)),
    );
  });

  // ── Filtered entries by section ─────────────────────────────────────
  let filteredSections = $derived.by(() => {
    if (isSearching) return [];
    return SECTIONS.map((s) => ({
      ...s,
      entries:
        activeFilter === "all"
          ? s.entries
          : s.entries.filter((e) => e.difficulty === activeFilter),
    })).filter((s) => s.entries.length > 0);
  });

  // ── Letter counts ───────────────────────────────────────────────────
  let letterCounts = $derived.by(() => {
    const counts: Record<string, number> = {};
    for (const e of allEntries) {
      const letter = e.term[0].toUpperCase();
      if (/[A-Z]/.test(letter)) {
        counts[letter] = (counts[letter] || 0) + 1;
      }
    }
    return counts;
  });

  let availableLetters = $derived(
    Object.keys(letterCounts).sort(),
  );

  // ── Persisted state ─────────────────────────────────────────────────
  function loadFavorites(): Set<string> {
    try {
      const raw = localStorage.getItem("glossary_favs");
      return raw ? new Set(JSON.parse(raw)) : new Set();
    } catch {
      return new Set();
    }
  }

  function saveFavorites() {
    localStorage.setItem("glossary_favs", JSON.stringify([...favorites]));
  }

  function loadRecent(): string[] {
    try {
      const raw = localStorage.getItem("glossary_recent");
      return raw ? JSON.parse(raw) : [];
    } catch {
      return [];
    }
  }

  function saveRecent() {
    localStorage.setItem("glossary_recent", JSON.stringify(recentlyViewed.slice(0, 20)));
  }

  function toggleFav(term: string) {
    if (favorites.has(term)) {
      favorites.delete(term);
    } else {
      favorites.add(term);
    }
    favorites = new Set(favorites);
    saveFavorites();
  }

  function trackRecent(term: string) {
    recentlyViewed = [term, ...recentlyViewed.filter((t) => t !== term)].slice(0, 20);
    saveRecent();
  }

  function toggleExpand(term: string) {
    if (expandedTerms.has(term)) {
      expandedTerms.delete(term);
    } else {
      expandedTerms.add(term);
      trackRecent(term);
    }
    expandedTerms = new Set(expandedTerms);
  }

  // ── KaTeX rendering ─────────────────────────────────────────────────
  function renderKatex(latex: string): string {
    try {
      return katex.renderToString(latex, {
        throwOnError: false,
        displayMode: false,
      });
    } catch {
      return latex;
    }
  }

  // ── Cross-reference rendering ───────────────────────────────────────
  function renderDefinitionWithRefs(
    definition: string,
    seeAlso: string[] | undefined,
    allTerms: string[],
  ): string {
    let html = escapeHtml(definition);
    // Linkify mentions of other glossary terms
    for (const term of allTerms) {
      if (term === "" || term.length < 3) continue;
      const escaped = term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      const pattern = new RegExp(`\\b(${escaped})\\b`, "gi");
      html = html.replace(
        pattern,
        `<a class="glossary-xref" href="#" onclick="event.preventDefault();document.dispatchEvent(new CustomEvent('glossary-navigate',{detail:'${escapeHtml(term)}'}))">$1</a>`,
      );
    }
    return html;
  }

  function escapeHtml(s: string): string {
    return s
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // ── Navigation ──────────────────────────────────────────────────────
  function scrollToLetter(letter: string) {
    const el = document.getElementById(`glossary-letter-${letter}`);
    if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function scrollToTerm(term: string) {
    const el = document.getElementById(`glossary-term-${CSS.escape(term)}`);
    if (el) el.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  // ── Keyboard shortcuts ──────────────────────────────────────────────
  function handleKeydown(e: KeyboardEvent) {
    if (e.key === "/" && !isSearching) {
      e.preventDefault();
      searchInputEl?.focus();
    }
    if (e.key === "Escape") {
      searchInput = "";
      searchInputEl?.blur();
    }
    if (isSearching && searchResults.length > 0) {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        focusedIndex = Math.min(focusedIndex + 1, searchResults.length - 1);
        scrollToTerm(searchResults[focusedIndex].term);
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        focusedIndex = Math.max(focusedIndex - 1, 0);
        scrollToTerm(searchResults[focusedIndex].term);
      }
    }
  }

  // ── Cross-ref navigation listener ───────────────────────────────────
  onMount(() => {
    const handler = (e: CustomEvent) => {
      const term = e.detail;
      searchInput = term;
      activeFilter = "all";
      // Expand the term after a tick
      setTimeout(() => {
        expandedTerms.add(term);
        expandedTerms = new Set(expandedTerms);
        trackRecent(term);
        scrollToTerm(term);
      }, 100);
    };
    document.addEventListener("glossary-navigate", handler as EventListener);
    return () =>
      document.removeEventListener("glossary-navigate", handler as EventListener);
  });

  // ── Difficulty badge config ─────────────────────────────────────────
  const DIFF_CONFIG = {
    basic: { label: "Basic", color: "#10b981" },
    intermediate: { label: "Intermediate", color: "#f59e0b" },
    advanced: { label: "Advanced", color: "#ef4444" },
  } as const;

  // ── All terms list for cross-ref ────────────────────────────────────
  let allTermNames = $derived(allEntries.map((e) => e.term));
</script>

<svelte:window on:keydown={handleKeydown} />

<div class="glossary-page">
  <!-- ── LEFT SIDEBAR ──────────────────────────────────────────────── -->
  <aside class="glossary-sidebar">
    <div class="sidebar-section">
      <h4 class="sidebar-heading">A–Z Index</h4>
      <div class="az-grid">
        {#each "ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("") as letter}
          {@const count = letterCounts[letter] || 0}
          <button
            class="az-btn"
            class:az-disabled={count === 0}
            onclick={() => scrollToLetter(letter)}
            disabled={count === 0}
            title="{count} term{count !== 1 ? 's' : ''}"
          >
            {letter}
          </button>
        {/each}
      </div>
    </div>

    <div class="sidebar-section">
      <h4 class="sidebar-heading">⭐ Favorites ({favorites.size})</h4>
      {#if favorites.size === 0}
        <p class="sidebar-hint">Click ★ on any term</p>
      {:else}
        <div class="sidebar-list">
          {#each [...favorites].slice(0, 10) as term}
            <button class="sidebar-link" onclick={() => { searchInput = term; scrollToTerm(term); }}>
              {term}
            </button>
          {/each}
        </div>
      {/if}
    </div>

    <div class="sidebar-section">
      <h4 class="sidebar-heading">🕐 Recently Viewed</h4>
      {#if recentlyViewed.length === 0}
        <p class="sidebar-hint">Open a term card to track it</p>
      {:else}
        <div class="sidebar-list">
          {#each recentlyViewed.slice(0, 8) as term}
            <button class="sidebar-link" onclick={() => { searchInput = term; scrollToTerm(term); }}>
              {term}
            </button>
          {/each}
        </div>
      {/if}
    </div>

    <div class="sidebar-section sidebar-stats">
      <div class="stat-row"><span>{totalTermCount}</span> terms</div>
      <div class="stat-row"><span>{SECTIONS.length}</span> sections</div>
    </div>
  </aside>

  <!-- ── MAIN CONTENT ──────────────────────────────────────────────── -->
  <main class="glossary-main">
    <div class="glossary-header">
      <h2>Statistical Glossary</h2>
      <p class="hint">
        {totalTermCount} terms across {SECTIONS.length} categories. Press <kbd>/</kbd> to search.
      </p>
    </div>

    <!-- Search -->
    <div class="glossary-search">
      <input
        type="text"
        placeholder="Search terms, definitions, or concepts..."
        bind:value={searchInput}
        bind:this={searchInputEl}
        class="search-input"
      />
      {#if searchInput}
        <button class="search-clear" onclick={() => (searchInput = "")}>&times;</button>
      {/if}
    </div>

    <!-- Filters -->
    {#if !isSearching}
      <div class="filter-bar">
        {#each [
          ["all", "All"],
          ["basic", "🟢 Basic"],
          ["intermediate", "🟡 Intermediate"],
          ["advanced", "🔴 Advanced"],
        ] as [key, label]}
          <button
            class="filter-btn"
            class:filter-active={activeFilter === key}
            onclick={() => (activeFilter = key)}
          >
            {label}
          </button>
        {/each}
      </div>
    {/if}

    <!-- Search results -->
    {#if isSearching}
      <div class="search-header">
        {searchResults.length} result{searchResults.length !== 1 ? "s" : ""} for
        <strong>"{searchInput}"</strong>
      </div>
      {#if searchResults.length === 0}
        <div class="empty-state">
          No terms found matching "<em>{escapeHtml(searchInput)}</em>". Try a different search.
        </div>
      {:else}
        <div class="entries-list">
          {#each searchResults as entry (entry.term)}
            <div
              class="term-card"
              id="glossary-term-{entry.term}"
              class:term-focused={focusedIndex === searchResults.indexOf(entry)}
            >
              <div class="term-card-header" onclick={() => toggleExpand(entry.term)} role="button" tabindex="0">
                <div class="term-card-title">
                  <button
                    class="fav-btn"
                    class:fav-active={favorites.has(entry.term)}
                          onclick={(e) => { e.stopPropagation(); toggleFav(entry.term); }}
                          title={favorites.has(entry.term) ? "Remove from favorites" : "Add to favorites"}
                        >{favorites.has(entry.term) ? "★" : "☆"}</button>
                        <span class="term-name">{entry.term}</span>
                        <span class="diff-badge" style="background:{DIFF_CONFIG[entry.difficulty].color}">
                          {DIFF_CONFIG[entry.difficulty].label}
                        </span>
                      </div>
                      <span class="section-tag" style="color:{entry.sectionColor}">{entry.sectionTitle}</span>
                    </div>
              {#if expandedTerms.has(entry.term)}
                <div class="term-card-body">
                  <p class="term-def"><RichText text={entry.definition} /></p>
                  {#if entry.formula}
                    <div
                      class="term-formula"
                      role="button"
                      tabindex="0"
                      title="Click to enlarge"
                      onclick={() => latexModal.open(entry.formula!)}
                      onkeydown={(e) => e.key === "Enter" && latexModal.open(entry.formula!)}
                    >
                      {@html renderKatex(entry.formula)}
                    </div>
                  {/if}
                  {#if entry.whenToUse}
                    <div class="callout callout-blue">
                      <strong>When to use:</strong> <RichText text={entry.whenToUse} />
                    </div>
                  {/if}
                  {#if entry.commonMistakes?.length}
                    <div class="callout callout-amber">
                      <strong>Common mistakes:</strong>
                      <ul>
                        {#each entry.commonMistakes as m}
                          <li><RichText text={m} /></li>
                        {/each}
                      </ul>
                    </div>
                  {/if}
                  {#if entry.seeAlso?.length}
                    <div class="see-also">
                      <strong>See also:</strong>
                      {#each entry.seeAlso as ref, i}
                        <a
                          class="xref-link"
                          href="#"
                          onclick={(e) => { e.preventDefault(); searchInput = ref; }}
                        >{ref}</a>{#if i < entry.seeAlso.length - 1}{"/ "}{/if}
                      {/each}
                    </div>
                  {/if}
                  {#if entry.relatedCalculator}
                    <div class="related-calc">
                      📊 Related: <a href="#{entry.relatedCalculator.section}">{entry.relatedCalculator.label}</a>
                    </div>
                  {/if}
                </div>
              {/if}
            </div>
          {/each}
        </div>
      {/if}

    {:else}
      <!-- Section browse -->
      <div class="sections-list">
        {#each filteredSections as section (section.title)}
          {@const letterGroups = Object.entries(
            section.entries.reduce((acc, e) => {
              const l = e.term[0].toUpperCase();
              (acc[l] ??= []).push(e);
              return acc;
            }, {} as Record<string, typeof section.entries>),
          ).sort(([a], [b]) => a.localeCompare(b))}

          <div class="section-block">
            <div class="section-header" style="border-left-color:{section.color}">
              <span class="section-icon">{section.icon}</span>
              <span class="section-title">{section.title}</span>
              <span class="section-count">{section.entries.length}</span>
            </div>

            {#each letterGroups as [letter, entries]}
              <div class="letter-group" id="glossary-letter-{letter}">
                <span class="letter-label" style="color:{section.color}">{letter}</span>
                {#each entries as entry (entry.term)}
                  <div class="term-card" id="glossary-term-{entry.term}">
                    <div class="term-card-header" onclick={() => toggleExpand(entry.term)} role="button" tabindex="0">
                      <div class="term-card-title">
                        <button
                          class="fav-btn"
                          class:fav-active={favorites.has(entry.term)}
                          onclick={(e) => { e.stopPropagation(); toggleFav(entry.term); }}
                          title={favorites.has(entry.term) ? "Remove from favorites" : "Add to favorites"}
                        >{favorites.has(entry.term) ? "★" : "☆"}</button>
                        <span class="term-name">{entry.term}</span>
                        <span class="diff-badge" style="background:{DIFF_CONFIG[entry.difficulty].color}">
                          {DIFF_CONFIG[entry.difficulty].label}
                        </span>
                      </div>
                    </div>
                    {#if expandedTerms.has(entry.term)}
                      <div class="term-card-body">
                        <p class="term-def"><RichText text={entry.definition} /></p>
                        {#if entry.formula}
                          <div
                            class="term-formula"
                            role="button"
                            tabindex="0"
                            title="Click to enlarge"
                            onclick={() => latexModal.open(entry.formula!)}
                            onkeydown={(e) => e.key === "Enter" && latexModal.open(entry.formula!)}
                          >
                            {@html renderKatex(entry.formula)}
                          </div>
                        {/if}
                        {#if entry.whenToUse}
                          <div class="callout callout-blue">
                            <strong>When to use:</strong> <RichText text={entry.whenToUse} />
                          </div>
                        {/if}
                        {#if entry.commonMistakes?.length}
                          <div class="callout callout-amber">
                            <strong>Common mistakes:</strong>
                            <ul>
                              {#each entry.commonMistakes as m}
                                <li><RichText text={m} /></li>
                              {/each}
                            </ul>
                          </div>
                        {/if}
                        {#if entry.seeAlso?.length}
                          <div class="see-also">
                            <strong>See also:</strong>
                            {#each entry.seeAlso as ref, i}
                              <a
                                class="xref-link"
                                href="#"
                                onclick={(e) => { e.preventDefault(); searchInput = ref; }}
                              >{ref}</a>{#if i < entry.seeAlso.length - 1}{"/ "}{/if}
                            {/each}
                          </div>
                        {/if}
                        {#if entry.relatedCalculator}
                          <div class="related-calc">
                            📊 Related: <a href="#{entry.relatedCalculator.section}">{entry.relatedCalculator.label}</a>
                          </div>
                        {/if}
                      </div>
                    {/if}
                  </div>
                {/each}
              </div>
            {/each}
          </div>
        {/each}
      </div>
    {/if}

    <div class="glossary-footer">
      {#if isSearching}
        {searchResults.length} result{searchResults.length !== 1 ? "s" : ""}
      {:else}
        {totalTermCount} terms in {SECTIONS.length} sections
      {/if}
    </div>
  </main>
</div>

<style>
  /* ── Layout ──────────────────────────────────────────────────────── */
  .glossary-page {
    display: grid;
    grid-template-columns: 220px 1fr;
    gap: 24px;
    min-height: 100%;
  }

  /* ── Sidebar ─────────────────────────────────────────────────────── */
  .glossary-sidebar {
    position: sticky;
    top: 0;
    max-height: 100vh;
    overflow-y: auto;
    padding: 16px 12px;
    display: flex;
    flex-direction: column;
    gap: 18px;
    border-right: 1px solid rgba(255, 255, 255, 0.06);
  }

  .sidebar-heading {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--muted);
    margin: 0 0 8px;
  }

  .az-grid {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 3px;
  }

  .az-btn {
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 4px;
    color: var(--text);
    font-size: 12px;
    font-weight: 600;
    padding: 4px 0;
    cursor: pointer;
    transition: all 0.15s;
  }

  .az-btn:hover:not(.az-disabled) {
    background: rgba(255, 255, 255, 0.12);
    border-color: var(--accent);
  }

  .az-disabled {
    opacity: 0.25;
    cursor: default;
  }

  .sidebar-list {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .sidebar-link {
    background: none;
    border: none;
    color: var(--muted);
    font-size: 12px;
    text-align: left;
    padding: 3px 6px;
    border-radius: 4px;
    cursor: pointer;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    transition: all 0.1s;
  }

  .sidebar-link:hover {
    background: rgba(255, 255, 255, 0.08);
    color: var(--text);
  }

  .sidebar-hint {
    font-size: 11px;
    color: var(--muted);
    opacity: 0.6;
    font-style: italic;
  }

  .sidebar-stats {
    border-top: 1px solid rgba(255, 255, 255, 0.06);
    padding-top: 12px;
  }

  .stat-row {
    font-size: 12px;
    color: var(--muted);
    margin-bottom: 4px;
  }

  .stat-row span {
    color: var(--accent);
    font-weight: 700;
  }

  /* ── Main ────────────────────────────────────────────────────────── */
  .glossary-main {
    min-width: 0;
  }

  .glossary-header h2 {
    margin: 0 0 4px;
  }

  .hint {
    color: var(--muted);
    font-size: 14px;
    margin-top: 0;
  }

  kbd {
    background: rgba(255, 255, 255, 0.1);
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 3px;
    padding: 1px 5px;
    font-size: 12px;
    font-family: monospace;
  }

  /* ── Search ──────────────────────────────────────────────────────── */
  .glossary-search {
    position: relative;
    margin: 16px 0 12px;
  }

  .search-input {
    width: 100%;
    padding: 10px 40px 10px 14px !important;
    font-size: 15px;
    background: rgba(38, 39, 48, 0.5);
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: var(--radius);
    transition: border-color 0.15s;
  }

  .search-input:focus {
    outline: none;
    border-color: var(--accent);
    box-shadow: 0 0 0 1px var(--accent);
  }

  .search-clear {
    position: absolute;
    right: 6px;
    top: 50%;
    transform: translateY(-50%);
    background: rgba(255, 255, 255, 0.1) !important;
    border: none !important;
    color: var(--muted);
    width: 28px;
    height: 28px;
    border-radius: 50%;
    padding: 0;
    font-size: 18px;
    line-height: 1;
    display: flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
  }

  .search-clear:hover {
    background: rgba(255, 255, 255, 0.18) !important;
    color: var(--text);
  }

  /* ── Filters ─────────────────────────────────────────────────────── */
  .filter-bar {
    display: flex;
    gap: 6px;
    margin-bottom: 16px;
    flex-wrap: wrap;
  }

  .filter-btn {
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 20px;
    color: var(--muted);
    font-size: 13px;
    padding: 5px 14px;
    cursor: pointer;
    transition: all 0.15s;
  }

  .filter-btn:hover {
    background: rgba(255, 255, 255, 0.1);
  }

  .filter-active {
    background: var(--accent);
    color: #fff;
    border-color: var(--accent);
  }

  /* ── Search header ───────────────────────────────────────────────── */
  .search-header {
    color: var(--muted);
    font-size: 14px;
    margin-bottom: 12px;
  }

  .empty-state {
    text-align: center;
    padding: 40px 20px;
    color: var(--muted);
    font-size: 15px;
  }

  /* ── Sections ────────────────────────────────────────────────────── */
  .sections-list {
    display: flex;
    flex-direction: column;
    gap: 20px;
  }

  .section-block {
    background: rgba(38, 39, 48, 0.3);
    border-radius: calc(var(--radius) + 2px);
    border: 1px solid rgba(255, 255, 255, 0.06);
    overflow: hidden;
  }

  .section-header {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 12px 16px;
    border-left: 3px solid;
    background: rgba(255, 255, 255, 0.02);
  }

  .section-icon {
    font-size: 18px;
  }

  .section-title {
    flex: 1;
    font-weight: 700;
    font-size: 15px;
  }

  .section-count {
    font-size: 12px;
    color: var(--muted);
    background: rgba(255, 255, 255, 0.06);
    padding: 2px 8px;
    border-radius: 10px;
  }

  .letter-group {
    padding: 4px 16px 8px;
  }

  .letter-label {
    display: inline-block;
    font-size: 13px;
    font-weight: 800;
    margin: 10px 0 4px;
    opacity: 0.7;
  }

  /* ── Term cards ──────────────────────────────────────────────────── */
  .entries-list {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .term-card {
    background: rgba(38, 39, 48, 0.35);
    border: 1px solid rgba(255, 255, 255, 0.06);
    border-radius: var(--radius);
    overflow: hidden;
    transition: border-color 0.15s;
  }

  .term-card:hover {
    border-color: rgba(255, 255, 255, 0.12);
  }

  .term-focused {
    border-color: var(--accent) !important;
    box-shadow: 0 0 0 1px var(--accent);
  }

  .term-card-header {
    padding: 10px 14px;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    user-select: none;
    transition: background 0.1s;
  }

  .term-card-header:hover {
    background: rgba(255, 255, 255, 0.03);
  }

  .term-card-title {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
  }

  .term-name {
    font-weight: 600;
    font-size: 14px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .diff-badge {
    font-size: 10px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    padding: 2px 7px;
    border-radius: 10px;
    color: #fff;
    white-space: nowrap;
    flex-shrink: 0;
  }

  .section-tag {
    font-size: 11px;
    white-space: nowrap;
    flex-shrink: 0;
    opacity: 0.8;
  }

  .fav-btn {
    background: none;
    border: none;
    color: var(--muted);
    font-size: 16px;
    cursor: pointer;
    padding: 0 2px;
    line-height: 1;
    flex-shrink: 0;
    transition: color 0.1s;
  }

  .fav-btn:hover {
    color: #f59e0b;
  }

  .fav-active {
    color: #f59e0b !important;
  }

  /* ── Card body ───────────────────────────────────────────────────── */
  .term-card-body {
    padding: 0 14px 14px;
    border-top: 1px solid rgba(255, 255, 255, 0.05);
  }

  .term-def {
    margin: 10px 0 8px;
    font-size: 14px;
    line-height: 1.6;
    color: var(--muted);
  }

  .term-formula {
    margin: 8px 0;
    padding: 10px 14px;
    background: rgba(0, 0, 0, 0.2);
    border-radius: 6px;
    font-size: 15px;
    overflow-x: auto;
    text-align: center;
    cursor: zoom-in;
    transition: background 0.12s ease;
  }

  .term-formula:hover {
    background: rgba(77, 163, 255, 0.07);
  }

  .term-formula:focus-visible {
    outline: 1px solid var(--blue);
  }

  :global(.term-formula .katex) {
    font-size: 1.05em;
  }

  /* ── Callouts ────────────────────────────────────────────────────── */
  .callout {
    margin: 8px 0;
    padding: 8px 12px;
    border-radius: 6px;
    font-size: 13px;
    line-height: 1.5;
  }

  .callout ul {
    margin: 4px 0 0;
    padding-left: 18px;
  }

  .callout li {
    margin-bottom: 2px;
  }

  .callout-blue {
    background: rgba(59, 130, 246, 0.1);
    border-left: 3px solid #3b82f6;
  }

  .callout-amber {
    background: rgba(245, 158, 11, 0.1);
    border-left: 3px solid #f59e0b;
  }

  .see-also {
    margin-top: 8px;
    font-size: 13px;
    color: var(--muted);
  }

  .xref-link {
    color: var(--accent);
    text-decoration: none;
    font-weight: 500;
  }

  .xref-link:hover {
    text-decoration: underline;
  }

  .related-calc {
    margin-top: 6px;
    font-size: 12px;
    color: var(--muted);
    opacity: 0.8;
  }

  .related-calc a {
    color: var(--accent);
    text-decoration: none;
  }

  .related-calc a:hover {
    text-decoration: underline;
  }

  /* ── Footer ──────────────────────────────────────────────────────── */
  .glossary-footer {
    margin-top: 24px;
    padding: 12px 0;
    text-align: center;
    color: var(--muted);
    font-size: 13px;
    border-top: 1px solid rgba(255, 255, 255, 0.06);
  }

  /* ── Responsive ──────────────────────────────────────────────────── */
  @media (max-width: 768px) {
    .glossary-page {
      grid-template-columns: 1fr;
    }

    .glossary-sidebar {
      position: static;
      max-height: none;
      border-right: none;
      border-bottom: 1px solid rgba(255, 255, 255, 0.06);
      flex-direction: row;
      flex-wrap: wrap;
      gap: 12px;
      padding: 12px;
    }

    .sidebar-section {
      flex: 1;
      min-width: 140px;
    }

    .az-grid {
      grid-template-columns: repeat(9, 1fr);
    }
  }
</style>
