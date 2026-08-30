<script lang="ts">

  interface GlossaryEntry {
    term: string;
    definition: string;
  }

  interface GlossarySection {
    title: string;
    entries: GlossaryEntry[];
  }

  const SECTIONS: GlossarySection[] = [
    {
      title: "Variable Types",
      entries: [
        { term: "Binary / Dichotomous", definition: "Two mutually exclusive and exhaustive categories with no order or magnitude (e.g., Male/Female, Pass/Fail, Alive/Dead). Only frequencies, proportions, and mode are meaningful." },
        { term: "Categorical / Nominal", definition: "Categories without any inherent order or numerical meaning. Arithmetic operations are invalid; only frequency counts, proportions, and mode are appropriate (e.g., Eye color, Blood type, Department)." },
        { term: "Ordinal", definition: "Categories with a meaningful order but unequal or unknown intervals between them. The median and percentiles are appropriate; the mean is not (e.g., Likert scales, Pain severity, Education level)." },
        { term: "Discrete (Count)", definition: "Whole-number values representing countable quantities, often with a true zero. May follow a Poisson or negative binomial distribution (e.g., Number of teeth, Number of hospital visits)." },
        { term: "Continuous (Scale)", definition: "Values that can theoretically take any magnitude within a range, measured on a continuum. Parametric tests are appropriate when normally distributed (e.g., Height, Blood pressure, Serum cholesterol, Temperature)." },
        { term: "Dependent (Outcome)", definition: "The variable being measured, tested, or predicted \u2014 the \u201ceffect\u201d or \u201cresponse\u201d in a research question (Y variable in regression)." },
        { term: "Independent (Predictor)", definition: "The variable being manipulated, exposed, or used to predict \u2014 the \u201ccause\u201d or \u201cexposure\u201d (X variable in regression)." },
      ],
    },
    {
      title: "Descriptive Statistics",
      entries: [
        { term: "Mean", definition: "The arithmetic average (sum divided by n). Sensitive to outliers and skewness. Best used for symmetric, normally distributed data. In a normal distribution, mean \u2248 median." },
        { term: "Median", definition: "The 50th percentile \u2014 the middle value when data are sorted. Robust to outliers and skewness. Preferred measure of central tendency for ordinal or non-normal data." },
        { term: "Mode", definition: "The most frequently occurring value(s). The only measure of central tendency applicable to nominal/categorical data. A dataset may have multiple modes (bimodal, multimodal)." },
        { term: "Standard Deviation (SD)", definition: "The average distance of individual values from the mean, in the original units. In a normal distribution, ~68% of data falls within \u00b11 SD, ~95% within \u00b12 SD." },
        { term: "Variance", definition: "The average of squared deviations from the mean (SD\u00b2). Used in ANOVA and other methods because variances are additive, though the squared units make direct interpretation less intuitive." },
        { term: "Interquartile Range (IQR)", definition: "The range covering the middle 50% of values (Q3 \u2212 Q1). Robust to outliers. Typically paired with the median for non-normal data; visualized as the box in box plots." },
        { term: "Standard Error (SE)", definition: "The standard deviation of a sampling distribution (e.g., the SD of sample means). It measures the precision of an estimate and decreases as sample size increases (SE = SD/\u221an). Distinct from standard deviation, which measures dispersion in the sample itself." },
      ],
    },
    {
      title: "Data Visualization",
      entries: [
        { term: "Histogram", definition: "A bar plot showing the frequency distribution of a continuous variable by dividing its range into equal-width bins. The shape reveals skewness, modality, and outliers. Sensitive to bin width \u2014 too few bins obscure detail, too many create noise." },
        { term: "Box Plot (Box-and-Whisker)", definition: "Displays the median, first/third quartiles (box = IQR), and whiskers extending to the furthest points within 1.5\u00d7IQR of the hinges. Points beyond whiskers are plotted individually as potential outliers. Excellent for comparing distributions across groups." },
        { term: "Violin Plot", definition: "Combines a box plot with a rotated kernel density estimate on each side. Shows the full distribution shape (unlike a box plot alone) while still displaying quartiles and median. Useful for comparing distribution shapes and multimodality across groups." },
        { term: "Q-Q Plot (Quantile-Quantile)", definition: "Plots the quantiles of the sample against the quantiles of a theoretical distribution (usually normal). Points following the diagonal line indicate the sample matches the theoretical distribution. Systematic deviations reveal skewness (curvature), heavy tails (S-shape), or outliers." },
        { term: "Scatter Plot", definition: "Plots pairs of (X, Y) values as individual points. Reveals the form (linear, non-linear), direction (positive, negative), strength, and outliers of the relationship between two continuous variables. Often enhanced with a smoothing line (LOESS)." },
        { term: "Scatter Plot Matrix (SPLOM)", definition: "A grid of scatter plots for every pair of variables in a multivariate dataset. The diagonal often shows density plots or variable names. Useful for detecting pairwise patterns, collinearity, and outliers across many variables simultaneously." },
        { term: "Bar Chart", definition: "Displays aggregate values (counts, proportions, means) as rectangular bars. Grouped bar charts compare subgroups side by side; stacked bar charts show composition. Bars should start at zero to avoid misleading visual comparisons." },
        { term: "Forest Plot", definition: "A graphical display used in meta-analysis showing individual study effect sizes (squares proportional to weight) with 95% confidence intervals (horizontal lines), plus a pooled summary estimate (diamond). Heterogeneity stats (I\u00b2, Q) are typically displayed alongside." },
        { term: "Kaplan\u2013Meier Curve", definition: "A step-function plot of survival probability over time, accounting for censoring. Vertical drops occur at event times. Typically shown with a 95% confidence band and a risk table below. Groups are compared using the log-rank test." },
        { term: "Heatmap", definition: "A 2D grid colored by the value of a third variable (e.g., correlation matrix entries, gene expression levels). Paired with hierarchical dendrograms for clustering. Essential for visualizing high-dimensional patterns and correlation structures." },
        { term: "Receiver Operating Characteristic (ROC) Curve", definition: "Plots the true positive rate (sensitivity) against the false positive rate (1 \u2212 specificity) across all classification thresholds. The area under the curve (AUC) summarizes discriminative ability \u2014 0.5 = random, 1.0 = perfect." },
        { term: "Calibration Plot (Reliability Diagram)", definition: "Plots observed event proportions against predicted probabilities, binned by risk deciles. Points near the diagonal indicate well-calibrated predictions. Systematic deviations (over/under-confidence) signal poor model calibration even with good discrimination." },
      ],
    },
    {
      title: "Study Designs",
      entries: [
        { term: "Randomized Controlled Trial (RCT)", definition: "The gold standard for causal inference. Participants are randomly allocated to intervention or control groups, balancing known and unknown confounders. Provides the strongest evidence for treatment efficacy when properly blinded and analyzed by intention-to-treat." },
        { term: "Cohort Study", definition: "A longitudinal design that follows a group over time, comparing outcomes between exposed and unexposed individuals. Can establish temporality (cause precedes effect) but susceptible to loss to follow-up." },
        { term: "Case-Control Study", definition: "A retrospective design comparing individuals with a condition (cases) to those without (controls), looking back at past exposures. Efficient for rare diseases but prone to recall bias." },
        { term: "Cross-sectional Study", definition: "A \u201csnapshot\u201d measuring exposure and outcome simultaneously at one time point. Useful for estimating prevalence but cannot establish causality due to lack of temporality." },
        { term: "Crossover Trial", definition: "Each participant receives multiple treatments in a random sequence, serving as their own control. Advantages: eliminates between-subject variability, requires smaller sample size. Requirements: condition must be chronic and stable; adequate washout period needed to avoid carryover effects." },
        { term: "Factorial Design", definition: "Tests two or more interventions simultaneously by randomizing participants to all possible combinations (e.g., 2\u00d72 factorial: A alone, B alone, both, neither). Efficient for studying interactions between treatments. Requires analysis by factorial ANOVA or appropriate interaction model." },
        { term: "Cluster-RCT", definition: "Groups (clusters \u2014 clinics, schools, communities) are randomized rather than individuals. Used when contamination between individuals is likely or the intervention is delivered at the group level. Requires larger sample sizes due to the design effect (inflated by ICC \u00d7 cluster size)." },
        { term: "Stepped-Wedge Cluster Trial", definition: "A cluster-randomized design where all clusters start in the control condition and cross over to the intervention at randomly assigned time points. Useful when it is unethical or logistically infeasible to withhold the intervention from some clusters permanently." },
        { term: "N-of-1 Trial (Single-Case Design)", definition: "A within-participant design where an individual receives alternating periods of treatment and placebo in random order, with repeated outcome measurement. Provides evidence for personalized treatment efficacy. Meta-analysis of multiple N-of-1 trials can inform population-level decisions." },
        { term: "Adaptive Trial Design", definition: "A trial with pre-specified rules for modifying aspects (sample size, allocation ratio, treatment arms) based on interim data without compromising validity. Examples: group-sequential (early stopping), response-adaptive randomization, seamless Phase II/III designs." },
        { term: "Pragmatic Trial", definition: "A trial designed to test an intervention under real-world conditions rather than idealized settings (explanatory trials). Features: broad eligibility criteria, flexible protocols, usual-care comparators, and patient-centered outcomes. Results are more generalizable but often less precise." },
        { term: "Equivalence / Non-Inferiority Trial", definition: "A trial designed to show that a new treatment is neither worse (non-inferiority) nor meaningfully different (equivalence) compared to a reference treatment. Uses a pre-specified margin (\u0394). Requires a larger sample size than a superiority trial for the same power." },
        { term: "Case-Crossover Design", definition: "A within-subject design comparing exposure during a hazard period (just before an event) to exposure during control periods in the same individual. Controls for time-invariant confounders. Used for transient exposures with acute outcomes (e.g., triggers of myocardial infarction)." },
        { term: "Instrumental Variable (IV) Design", definition: "A method to estimate causal effects when unmeasured confounding exists. Uses an instrument (Z) that affects the treatment (X) only through the exposure and has no direct path to the outcome (Y). Common in econometrics and observational epidemiology." },
        { term: "Difference-in-Differences (DiD)", definition: "A quasi-experimental design comparing the change in outcome over time between an exposed group and an unexposed group. Removes bias from time-invariant confounders. Requires the parallel trends assumption: absent exposure, both groups would have followed the same trajectory." },
      ],
    },
    {
      title: "Sampling & Research Design",
      entries: [
        { term: "Random Sampling", definition: "Every member of the population has an equal and independent chance of selection. Minimizes selection bias and enables generalization to the target population." },
        { term: "Stratified Sampling", definition: "Dividing the population into relevant subgroups (strata), then sampling from each. Ensures adequate representation of all subgroups, especially small ones." },
        { term: "Blinding", definition: "Concealing group allocation to reduce bias. Single-blind: participants are unaware. Double-blind: both participants and investigators are unaware. Essential for minimizing performance and detection bias." },
        { term: "Randomization", definition: "Assigning participants to groups by a chance mechanism (e.g., random number generator). Balances known and unknown confounders between groups, enabling causal inference." },
        { term: "Placebo Effect", definition: "Improvement in symptoms due to the belief in receiving treatment rather than the treatment\u2019s pharmacological action. Controlled for by using a placebo arm in RCTs." },
        { term: "Intention-to-Treat (ITT)", definition: "Analyzing participants according to the group they were originally randomized to, regardless of whether they completed the treatment or crossed over. ITT preserves the benefits of randomization and estimates real-world treatment effectiveness." },
        { term: "Selection Bias / Information Bias / Publication Bias", definition: "Three major sources of systematic error in medical research. Selection bias occurs when study groups differ systematically (e.g., non-random allocation). Information bias occurs when measurement errors differ between groups. Publication bias occurs when studies with positive results are more likely to be published than null findings." },
        { term: "Confounding by Indication", definition: "A specific confounding in observational studies where the reason a treatment was prescribed (indication) is itself associated with the outcome. For example, sicker patients receive more aggressive treatment, making it appear harmful if disease severity is unmeasured." },
      ],
    },
    {
      title: "Hypothesis Testing",
      entries: [
        { term: "Null Hypothesis (H\u2080)", definition: "The default assumption of no effect, no difference, or no association. It is the hypothesis directly tested; rejecting H\u2080 provides evidence for the alternative." },
        { term: "Alternative Hypothesis (H\u2081)", definition: "The hypothesis that a real effect, difference, or association exists. It is supported only if sufficient evidence against H\u2080 is found." },
        { term: "Alpha (\u03b1)", definition: "The pre-specified significance threshold (conventionally 0.05). The maximum acceptable probability of a Type I error. If p < \u03b1, the result is declared statistically significant." },
        { term: "Type I Error (\u03b1)", definition: "Falsely rejecting a true null hypothesis \u2014 concluding an effect exists when it does not (a \u201cfalse positive\u201d). The risk is set by alpha." },
        { term: "Type II Error (\u03b2)", definition: "Failing to reject a false null hypothesis \u2014 concluding no effect when one exists (a \u201cfalse negative\u201d). Power (1 \u2212 \u03b2) is the probability of avoiding this error." },
        { term: "Confidence Interval (CI)", definition: "A range of values computed from the sample such that if the study were repeated many times, a given percentage (usually 95%) of such intervals would contain the true population parameter." },
        { term: "Degrees of Freedom (df)", definition: "The number of independent values in a calculation that are free to vary. In statistical tests, df determines which reference distribution (t, F, \u03c7\u00b2) is used to compute the p-value." },
        { term: "One-tailed vs Two-tailed Test", definition: "A one-tailed test specifies the direction of the effect (e.g., treatment increases outcome), allocating the entire alpha to one tail. A two-tailed test tests for any difference (increase or decrease), splitting alpha across both tails. Two-tailed tests are standard in medical research." },
        { term: "Multiple Comparison Correction", definition: "Adjustments to significance thresholds when testing multiple hypotheses to control inflated Type I error risk. Bonferroni divides \u03b1 by the number of tests (most conservative). False Discovery Rate (FDR) controls the expected proportion of false positives among rejected hypotheses (less conservative, more powerful)." },
      ],
    },
    {
      title: "Distribution & Assumptions",
      entries: [
        { term: "Parametric Tests", definition: "Tests that assume data follow a specific distribution (usually normal). Generally higher statistical power when assumptions are met, but require normality, independence, and often equal variances." },
        { term: "Non-parametric Tests", definition: "Distribution-free tests that rank data rather than using raw values. Do not assume normality. Less powerful when parametric assumptions hold, but more robust when they are violated. Appropriate for ordinal data." },
        { term: "Normality", definition: "The condition where data follows a symmetrical, bell-shaped distribution around the mean. Assessed via Q-Q plots, histograms, or tests (Shapiro-Wilk, Kolmogorov-Smirnov)." },
        { term: "Skewness", definition: "A measure of asymmetry. Positive (right) skew has a long tail on the right; negative (left) skew has a long tail on the left. Skewed data may require transformation or non-parametric tests." },
        { term: "Homogeneity of Variance", definition: "The assumption that compared groups have equal variances. Assessed using Levene\u2019s test. Violations inflate Type I error; Welch\u2019s correction or non-parametric alternatives may be needed." },
        { term: "Outlier", definition: "An extreme observation lying far from the main body of data (typically > 1.5 \u00d7 IQR beyond Q1/Q3 or > 3 SD from the mean). Should be investigated rather than automatically removed." },
        { term: "Central Limit Theorem (CLT)", definition: "The sampling distribution of the mean approaches a normal distribution as sample size increases, regardless of the population distribution\u2019s shape. This justifies parametric tests (t-tests, ANOVA) even with non-normal raw data when the sample is sufficiently large (typically n > 30)." },
        { term: "Sphericity", definition: "The assumption that the variances of the differences between all pairs of repeated measures are equal. Critical for repeated measures ANOVA; violation inflates the F-statistic. Corrected using Greenhouse-Geisser or Huynh-Feldt adjustments." },
      ],
    },
    {
      title: "Effect Size & Power",
      entries: [
        { term: "Effect Size", definition: "A standardized measure of the magnitude of a finding, independent of sample size. Essential for interpreting practical significance and for conducting power analyses. Unlike p-values, effect sizes are not inflated by large samples." },
        { term: "Statistical Power (1 \u2212 \u03b2)", definition: "The probability that a test will correctly reject a false null hypothesis (detect a true effect). Depends on effect size, sample size, alpha, and test type. Conventional target: 80% power." },
        { term: "Cohen\u2019s d", definition: "Standardized difference between two group means in pooled SD units. Benchmarks: 0.2 (small), 0.5 (medium), 0.8 (large). Commonly used for t-tests and meta-analysis." },
        { term: "Cohen\u2019s f", definition: "Effect size measure for ANOVA. Benchmarks: 0.10 (small), 0.25 (medium), 0.40 (large). Related to \u03b7\u00b2 by f = \u221a(\u03b7\u00b2/(1\u2212\u03b7\u00b2))." },
        { term: "Cohen\u2019s f\u00b2", definition: "Effect size for multiple regression. f\u00b2 = R\u00b2/(1\u2212R\u00b2). Benchmarks: 0.02 (small), 0.15 (medium), 0.35 (large)." },
        { term: "Cohen\u2019s w", definition: "Effect size for chi-square tests. Benchmarks: 0.10 (small), 0.30 (medium), 0.50 (large). Represents the discrepancy between observed and expected proportions." },
        { term: "Eta-squared (\u03b7\u00b2)", definition: "The proportion of total variance in the outcome attributable to a factor in ANOVA. Ranges from 0 to 1. Partial \u03b7\u00b2 is used when multiple factors are present." },
        { term: "Cramer\u2019s V", definition: "An association measure for two nominal variables, derived from the chi-square statistic. Ranges from 0 (no association) to 1 (perfect association), adjusted for table dimensions." },
        { term: "Sample Size Estimation", definition: "The process of determining the minimum number of participants needed to detect a meaningful effect with adequate power. Depends on \u03b1, power, effect size, and test type. Use the \u201cSample Size Estimation\u201d objective in this tool to compute required N for your study design." },
        { term: "Allocation Ratio", definition: "The ratio of sample sizes between two groups (n\u2082/n\u2081). An equal ratio (1.0) maximizes power for a given total N. Unequal ratios may be used when one group is easier or cheaper to recruit." },
        { term: "Sensitivity Analysis", definition: "Varying assumptions (effect size, alpha, power) to see how sample size changes. Helps researchers understand the robustness of their sample size estimate and plan for different scenarios." },
        { term: "Fisher\u2019s z-Transformation", definition: "A transformation used in sample size calculations for correlation: z = arctanh(r). Stabilizes the variance of the correlation coefficient, making it suitable for power analysis." },
      ],
    },
    {
      title: "Correlation & Regression",
      entries: [
        { term: "Correlation", definition: "Quantifies the strength and direction of association between two variables, ranging from \u22121 to +1. Does not imply causation." },
        { term: "Pearson\u2019s r", definition: "Measures the linear relationship between two continuous variables. Assumes normality and linearity. Benchmarks: \u00b10.1 (small), \u00b10.3 (medium), \u00b10.5 (large)." },
        { term: "Spearman\u2019s \u03c1", definition: "A rank-based measure of monotonic association. Does not assume linearity or normality. Appropriate for ordinal data or when Pearson assumptions are violated." },
        { term: "Regression", definition: "Models the relationship between a dependent variable and one or more predictors to estimate effects or make predictions. Includes linear, logistic, Poisson, and other generalized linear models." },
        { term: "R-squared (R\u00b2)", definition: "The coefficient of determination \u2014 the proportion of variance in the outcome explained by the predictors (0 to 1 or 0% to 100%)." },
        { term: "Adjusted R\u00b2", definition: "R\u00b2 penalized for the number of predictors, allowing fair comparison between models with different numbers of variables. Prevents overfitting by adding a penalty for each additional predictor." },
        { term: "Residuals", definition: "The differences between observed and model-predicted values. Analyzing residuals (vs. fitted plots, Q-Q plots) is essential for checking regression assumptions." },
      ],
    },
    {
      title: "Reliability & Validity",
      entries: [
        { term: "Reliability", definition: "The consistency or reproducibility of a measurement under consistent conditions. A necessary but not sufficient condition for validity \u2014 a measure can be reliable without being valid." },
        { term: "Validity", definition: "The degree to which a tool accurately measures what it claims to measure. A valid measurement must first be reliable." },
        { term: "Face Validity", definition: "The subjective judgment that a test \u201clooks like\u201d it measures the intended construct. The weakest form of validity but important for participant and stakeholder acceptance." },
        { term: "Content Validity", definition: "The extent to which a measurement covers all relevant facets of the construct. Assessed by expert judgment (e.g., a depression scale covering all DSM criteria)." },
        { term: "Construct Validity", definition: "Whether a test truly measures the theoretical construct it claims to. Established through convergent validity (agreement with related measures) and discriminant validity (distinction from unrelated measures)." },
        { term: "Criterion Validity", definition: "How well a measure predicts an outcome based on an established gold standard. Concurrent validity compares with an existing measure simultaneously; predictive validity forecasts future outcomes." },
        { term: "Cronbach\u2019s Alpha", definition: "A measure of internal consistency (0 to 1). Values \u2265 0.7 are generally acceptable for research instruments. Reflects the average inter-item correlation among scale items." },
        { term: "Intraclass Correlation (ICC)", definition: "A reliability coefficient for quantitative ratings, assessing how strongly measurements from the same group resemble each other. Used for test-retest, inter-rater, and intra-rater reliability." },
        { term: "Inter-rater Reliability", definition: "The degree of agreement between different raters or observers assessing the same phenomenon. Quantified using Cohen\u2019s Kappa (categorical data) or ICC (continuous data)." },
      ],
    },
    {
      title: "Clinical/Biostatistics",
      entries: [
        { term: "Sensitivity (True Positive Rate)", definition: "The proportion of individuals with the condition who correctly test positive. A highly sensitive test rules out disease when negative (mnemonic: SNout)." },
        { term: "Specificity (True Negative Rate)", definition: "The proportion of individuals without the condition who correctly test negative. A highly specific test rules in disease when positive (mnemonic: SPin)." },
        { term: "Positive Predictive Value (PPV)", definition: "The probability that a positive test truly indicates the condition. Depends on disease prevalence \u2014 the same test has lower PPV in low-prevalence populations." },
        { term: "Negative Predictive Value (NPV)", definition: "The probability that a negative test result correctly rules out the condition. Higher in low-prevalence populations." },
        { term: "Likelihood Ratio (LR+/LR\u2212)", definition: "The ratio of the probability of a given test result in a person with the condition to the probability in a person without. LR+ > 10 provides strong evidence to rule in disease; LR\u2212 < 0.1 provides strong evidence to rule out disease. Used with Bayes\u2019 theorem to update pre-test to post-test probability." },
        { term: "Odds Ratio (OR)", definition: "The ratio of the odds of an event in one group to the odds in another. Commonly used in case-control studies and logistic regression. OR > 1 indicates increased odds; OR < 1 indicates decreased odds." },
        { term: "Relative Risk (RR)", definition: "The ratio of the risk (cumulative incidence) in the exposed group to the risk in the unexposed group. Used in cohort studies and RCTs. RR > 1 indicates increased risk." },
        { term: "Number Needed to Treat (NNT)", definition: "The number of patients who must receive a treatment for one additional patient to benefit (avoid one adverse outcome). Calculated as 1/ARR. Lower NNT means more effective treatment." },
        { term: "Number Needed to Harm (NNH)", definition: "The number of patients who need to be treated for one additional patient to experience a harmful adverse outcome. Calculated as 1/ARI. Higher NNH means safer treatment." },
        { term: "Forest Plot", definition: "A graphical display in meta-analysis showing individual study effect sizes (squares) and confidence intervals (horizontal lines), along with a pooled summary estimate (diamond). The size of each square reflects the study\u2019s weight in the analysis." },
        { term: "Absolute Risk Reduction (ARR)", definition: "The absolute difference in event rates between control and treatment groups (CER \u2212 TER). Unlike RRR, ARR reflects the actual clinical benefit and is not inflated by low baseline risk." },
        { term: "Relative Risk Reduction (RRR)", definition: "The proportional reduction in risk between treatment and control (ARR/CER). RRR can be misleadingly large when the baseline risk is very low (e.g., reducing 0.01% to 0.005% is a 50% RRR but only 0.005% ARR)." },
        { term: "Standardized Mean Difference (SMD)", definition: "An effect size expressing the difference between two group means in standard deviation units. Used in meta-analyses when studies measure the same outcome using different scales. Cohen\u2019s d and Hedges\u2019 g are common variants." },
      ],
    },
    {
      title: "Survival Analysis",
      entries: [
        { term: "Censoring", definition: "Occurs when the exact survival time is unknown \u2014 typically because the event (e.g., death) has not occurred by study end (right-censoring), the subject withdrew, or was lost to follow-up. A defining feature of survival analysis." },
        { term: "Kaplan-Meier Curve", definition: "A non-parametric estimator of the survival function, plotting the probability of surviving past successive time points. Accounts for censored data. The curve steps down at each event time." },
        { term: "Hazard Ratio (HR)", definition: "The ratio of the instantaneous risk (hazard) of the event in one group to another at any given time. Under the Cox proportional hazards model, HR is assumed constant over time. HR = 2 means the event rate is twice as high." },
      ],
    },
    {
      title: "Bayesian Statistics",
      entries: [
        { term: "Prior Distribution", definition: "The initial probability distribution representing uncertainty about a parameter before observing any data. May be informed (based on previous studies or expert opinion) or uninformative/vague (e.g., flat or weakly regularizing priors). In Bayesian analysis, the prior is updated with observed data to produce the posterior." },
        { term: "Posterior Distribution", definition: "The updated probability distribution of a parameter after combining the prior with observed data via Bayes\u2019 theorem. Represents all current knowledge about the parameter, with uncertainty quantified directly by its spread (e.g., credible intervals)." },
        { term: "Bayes Factor (BF)", definition: "The ratio of the marginal likelihood under the alternative hypothesis to that under the null hypothesis. BF\u2081\u2080 > 1 supports H\u2081; BF\u2081\u2080 < 1 supports H\u2080. Benchmarks (Jeffreys): BF 1\u20133 (anecdotal), 3\u201310 (moderate), 10\u201330 (strong), > 100 (decisive). Unlike p-values, Bayes factors can provide evidence *for* the null." },
        { term: "Credible Interval (CrI)", definition: "The Bayesian analogue of a confidence interval. A 95% credible interval contains the true parameter value with 95% posterior probability \u2014 a direct probability statement that frequentist CIs do not provide. Calculated as the highest posterior density (HPD) or equal-tailed interval." },
        { term: "Markov Chain Monte Carlo (MCMC)", definition: "A computational method for drawing samples from the posterior distribution when it cannot be derived analytically. Algorithms include Metropolis-Hastings, Gibbs sampling, and Hamiltonian Monte Carlo (HMC, used by Stan). Convergence is assessed using trace plots and the R-hat statistic (< 1.01 indicates convergence)." },
        { term: "Highest Posterior Density (HPD) Interval", definition: "The narrowest interval containing a given posterior probability (e.g., 95%). Every point inside the HPD has higher density than every point outside. For symmetric unimodal posteriors, the HPD equals the equal-tailed interval; for skewed posteriors, the HPD is narrower." },
        { term: "Informative vs Weakly Informative Prior", definition: "An informative prior substantially concentrates mass in a specific region based on prior evidence (e.g., an odds ratio prior centered on 1 with narrow spread). A weakly informative prior provides mild regularization without dominating the data \u2014 it keeps estimates in a plausible range while allowing the likelihood to drive inference." },
        { term: "Conjugate Prior", definition: "A prior distribution that, when combined with a given likelihood, yields a posterior in the same distribution family. Simplifies computation (closed-form updates). Common examples: Beta prior for Binomial likelihood (Beta posterior), Normal prior for Normal likelihood (Normal posterior)." },
        { term: "Posterior Predictive Check", definition: "A Bayesian model diagnosis where data simulated from the posterior predictive distribution are compared to the observed data. Systematic discrepancies suggest model misfit (e.g., the model cannot reproduce key features of the data)." },
      ],
    },
    {
      title: "Missing Data",
      entries: [
        { term: "MCAR (Missing Completely at Random)", definition: "Missingness is independent of both observed and unobserved data \u2014 the missing values are a simple random subsample of the full data. The strictest assumption; rarely plausible in practice. Under MCAR, complete-case analysis yields unbiased but less precise estimates." },
        { term: "MAR (Missing at Random)", definition: "Missingness depends only on observed variables, not on the missing values themselves after conditioning on what is observed. The default assumption for most modern missing data methods (e.g., multiple imputation, FIML). More plausible than MCAR in most real-world settings." },
        { term: "MNAR (Missing Not at Random)", definition: "Missingness depends on the missing values themselves, even after accounting for observed data. Also called non-ignorable missingness. Cannot be verified from the data alone \u2014 requires sensitivity analysis or external information (e.g., pattern-mixture models, selection models)." },
        { term: "Complete-Case Analysis (Listwise Deletion)", definition: "Excluding any observation with one or more missing values. Simple but wasteful \u2014 reduces sample size and introduces bias unless data are MCAR. Should generally be avoided except when missingness is minimal (< 5%) and known to be MCAR." },
        { term: "Available-Case Analysis (Pairwise Deletion)", definition: "Using all available non-missing values for each calculation (e.g., computing each correlation from all pairs with complete data). Preserves more information than listwise deletion but can produce inconsistent sample sizes and non-positive-definite covariance matrices." },
        { term: "Multiple Imputation (MI)", definition: "Creating M complete datasets by imputing missing values from a predictive model that incorporates uncertainty (e.g., MICE), analyzing each separately, and pooling results using Rubin\u2019s rules. The pooled variance accounts for both within-imputation and between-imputation variability. Produces valid inference under MAR. Standard practice: M = 20\u2013100." },
        { term: "MICE (Multiple Imputation by Chained Equations)", definition: "A flexible MI approach that specifies a separate conditional model for each variable with missing values (e.g., logistic for binary, linear for continuous). Imputations are generated iteratively, cycling through each variable until convergence. Handles mixed variable types naturally." },
        { term: "Full Information Maximum Likelihood (FIML)", definition: "A model-based approach that uses all available data to estimate parameters by maximizing the likelihood for each observation using its observed variables only. More efficient and less biased than ad-hoc methods under MAR. Built into SEM software (lavaan, Mplus) and mixed-effects models." },
        { term: "Single Imputation (Mean/Mode/Regression)", definition: "Filling each missing value once with a predicted value. Convenient but artificially reduces standard errors, narrows confidence intervals, and inflates Type I error rates. Regression imputation adds bias toward the imputing model. Not recommended except for exploratory work." },
        { term: "Sensitivity Analysis for Missing Data", definition: "A systematic exploration of how conclusions change under different assumptions about the missingness mechanism (e.g., tipping-point analysis, delta-adjustment). Essential when MNAR cannot be ruled out \u2014 shows how far results must deviate from MAR before the substantive conclusion changes." },
      ],
    },
  ];

  let query = $state("");
  let searchInput = $state("");

  let trimmedQuery = $derived(searchInput.trim().toLowerCase());
  let isSearching = $derived(trimmedQuery.length > 0);

  let totalTermCount = $derived(
    SECTIONS.reduce((sum, s) => sum + s.entries.length, 0),
  );

  function escapeRegex(s: string): string {
    return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  function highlightText(text: string, q: string): string {
    if (!q) return escapeHtml(text);
    const escaped = escapeHtml(text);
    const pattern = new RegExp(`(${escapeRegex(q)})`, "gi");
    return escaped.replace(pattern, '<mark class="hl">$1</mark>');
  }

  function escapeHtml(s: string): string {
    return s
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  let searchResults = $derived.by(() => {
    if (!trimmedQuery) return [];
    const results: {
      section: string;
      term: string;
      definition: string;
      termHtml: string;
      defHtml: string;
    }[] = [];
    for (const section of SECTIONS) {
      for (const entry of section.entries) {
        if (
          entry.term.toLowerCase().includes(trimmedQuery) ||
          entry.definition.toLowerCase().includes(trimmedQuery)
        ) {
          results.push({
            section: section.title,
            term: entry.term,
            definition: entry.definition,
            termHtml: highlightText(entry.term, trimmedQuery),
            defHtml: highlightText(entry.definition, trimmedQuery),
          });
        }
      }
    }
    return results;
  });
</script>

<h2>Statistical Glossary</h2>
<p class="hint">
  Browse {totalTermCount} statistical terms across {SECTIONS.length} categories,
  or search for specific definitions.
</p>

<div class="glossary-search">
  <input
    type="text"
    placeholder="Search terms..."
    bind:value={searchInput}
    class="search-input"
  />
  {#if searchInput}
    <button class="search-clear" onclick={() => (searchInput = "")}>
      &times;
    </button>
  {/if}
</div>

{#if isSearching}
  {@const results = searchResults}
  <div class="search-header">
    Search results for <strong>&ldquo;{searchInput}&rdquo;</strong>
  </div>
  {#if results.length === 0}
    <div class="sec sec-slate">
      No glossary entries found matching &ldquo;{escapeHtml(searchInput)}&rdquo;.
    </div>
  {:else}
    <div class="sec sec-blue" style="margin-bottom:16px">
      Found {results.length} {results.length === 1 ? "entry" : "entries"} matching &ldquo;{escapeHtml(searchInput)}&rdquo;.
    </div>
    <div class="search-results">
      {#each results as r (r.term)}
        <div class="sec sec-orange">
          <p class="glossary-section-label">{r.section}</p>
          <p class="glossary-term">
            {@html r.termHtml}
          </p>
          <p class="glossary-defn">
            {@html r.defHtml}
          </p>
        </div>
      {/each}
    </div>
  {/if}
{:else}
  <div class="sections-list">
    {#each SECTIONS as section (section.title)}
      <details class="sec section-details">
        <summary class="section-summary">
          <span class="section-title">{section.title}</span>
          <span class="section-count">{section.entries.length} terms</span>
        </summary>
        <div class="section-body">
          {#each section.entries as entry (entry.term)}
            <div class="glossary-entry">
              <p class="glossary-term">
                <strong style="color:var(--accent)">{entry.term}</strong>
              </p>
              <p class="glossary-defn">{entry.definition}</p>
            </div>
          {/each}
        </div>
      </details>
    {/each}
  </div>
{/if}

<div class="glossary-footer">
  {#if isSearching}
    {searchResults.length} result{searchResults.length !== 1 ? "s" : ""} found
  {:else}
    {totalTermCount} terms in {SECTIONS.length} sections
  {/if}
</div>

<style>
  .hint {
    color: var(--muted);
    font-size: 14px;
    margin-top: 4px;
  }

  .glossary-search {
    position: relative;
    margin: 16px 0;
  }

  .search-input {
    width: 100%;
    padding: 10px 40px 10px 14px !important;
    font-size: 15px;
    background: rgba(38, 39, 48, 0.5);
    -webkit-backdrop-filter: blur(8px);
    backdrop-filter: blur(8px);
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: var(--radius);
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

  .search-header {
    color: var(--muted);
    font-size: 14px;
    margin-bottom: 12px;
  }

  .search-results {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .sections-list {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .section-details {
    margin-bottom: 0;
    background: rgba(38, 39, 48, 0.35);
    -webkit-backdrop-filter: blur(16px) saturate(140%);
    backdrop-filter: blur(16px) saturate(140%);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: calc(var(--radius) + 3px);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
    overflow: hidden;
  }

  .section-summary {
    padding: 12px 16px;
    cursor: pointer;
    list-style: none;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    font-weight: 600;
    color: var(--text);
    user-select: none;
    transition: background 0.15s;
  }

  .section-summary:hover {
    background: rgba(255, 255, 255, 0.03);
  }

  .section-summary::-webkit-details-marker {
    display: none;
  }

  .section-summary::before {
    content: "\25B6";
    font-size: 10px;
    color: var(--accent);
    transition: transform 0.2s;
    flex-shrink: 0;
  }

  .section-details[open] > .section-summary::before {
    transform: rotate(90deg);
  }

  .section-title {
    flex: 1;
    font-size: 15px;
  }

  .section-count {
    font-size: 12px;
    color: var(--muted);
    font-weight: 400;
  }

  .section-body {
    padding: 0 16px 14px;
  }

  .glossary-entry {
    padding: 10px 0;
    border-bottom: 1px solid rgba(255, 255, 255, 0.05);
  }

  .glossary-entry:last-child {
    border-bottom: none;
  }

  .glossary-term {
    margin: 0 0 4px;
    font-size: 15px;
  }

  .glossary-defn {
    margin: 0;
    color: var(--muted);
    font-size: 14px;
    line-height: 1.5;
  }

  .glossary-section-label {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--blue);
    margin: 0 0 6px;
    font-weight: 600;
  }

  :global(.hl) {
    background: rgba(255, 164, 33, 0.3);
    color: var(--text);
    border-radius: 3px;
    padding: 0 2px;
  }

  .glossary-footer {
    margin-top: 20px;
    padding: 10px 0;
    text-align: center;
    color: var(--muted);
    font-size: 13px;
    border-top: 1px solid rgba(255, 255, 255, 0.06);
  }
</style>
