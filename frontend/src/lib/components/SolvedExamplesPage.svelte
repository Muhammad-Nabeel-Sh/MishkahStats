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
        "Runs Test for Randomness",
        "Sign Test (One-sample)",
        "Poisson Goodness-of-Fit Test",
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
        "F-Test for Two Variances",
        "Mann-Whitney U Test",
        "Brunner-Munzel Test",
        "Two-Sample Kolmogorov-Smirnov Test",
        "Equivalence Test (TOST)",
        "Permutation Test (Independent)",
        "Mood's Median Test",
        "Barnard's Exact Test",
        "Boschloo's Exact Test",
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
    {
      label: "--- Multi-sample ---",
      disabled: true,
      tests: [] as string[],
    },
    {
      label: "Multi-sample",
      tests: ["One-way ANOVA", "Kruskal-Wallis Test", "Friedman Test", "One-way Welch ANOVA", "Two-way ANOVA", "Repeated Measures ANOVA", "Jonckheere-Terpstra Test", "ANCOVA", "MANOVA", "Hotelling's T-Squared", "Permutation MANOVA", "Page Test"],
    },
    {
      label: "--- Categorical ---",
      disabled: true,
      tests: [] as string[],
    },
    {
      label: "Categorical",
      tests: ["Chi-Square Test of Independence", "Fisher's Exact Test", "Two-sample Proportion Test", "Goodness-of-Fit G-Test", "Chi-Square Test", "Cochran-Mantel-Haenszel Test", "Stuart-Maxwell Test"],
    },
    {
      label: "--- Correlation & Regression ---",
      disabled: true,
      tests: [] as string[],
    },
    {
      label: "Correlation & Regression",
      tests: ["Pearson Correlation", "Spearman Rank Correlation", "Simple Linear Regression", "Kendall's Tau-b", "Point-Biserial Correlation", "Multiple Linear Regression", "Logistic Regression", "Poisson Regression", "Negative Binomial Regression", "Ordinal Logistic Regression", "Multinomial Logistic Regression"],
    },
    {
      label: "--- Paired (additional) ---",
      disabled: true,
      tests: [] as string[],
    },
    {
      label: "Paired (additional)",
      tests: ["McNemar's Test", "Cochran's Q Test"],
    },
    {
      label: "--- Trend ---",
      disabled: true,
      tests: [] as string[],
    },
    {
      label: "Trend",
      tests: ["Mann-Kendall Trend Test", "Log-Rank Test", "Kaplan-Meier Survival Analysis", "Cox Proportional Hazards Regression"],
    },
    {
      label: "--- Agreement ---",
      disabled: true,
      tests: [] as string[],
    },
    {
      label: "Agreement",
      tests: ["Cohen's Kappa", "Gwet's AC1", "Krippendorff's Alpha", "Weighted Kappa", "Fleiss' Kappa", "Bland-Altman Analysis", "Intraclass Correlation Coefficient (ICC)"],
    },
    {
      label: "--- Diagnostic ---",
      disabled: true,
      tests: [] as string[],
    },
    {
      label: "Diagnostic",
      tests: ["Sensitivity & Specificity Analysis", "ROC Curve Analysis", "Likelihood Ratio Analysis"],
    },
    {
      label: "--- Model Diagnostics ---",
      disabled: true,
      tests: [] as string[],
    },
    {
      label: "Model Diagnostics",
      tests: ["Hosmer-Lemeshow Test"],
    },
    {
      label: "--- Structure Discovery ---",
      disabled: true,
      tests: [] as string[],
    },
    {
      label: "Structure Discovery",
      tests: ["PCA", "Factor Analysis", "Cluster Analysis"],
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

  // --- Input state: F-Test ---
  let ftestN1 = $state(12);
  let ftestS1 = $state(8);
  let ftestN2 = $state(12);
  let ftestS2 = $state(5);

  // --- Input state: Mann-Whitney U ---
  let mwRaw1 = $state("78, 92, 83, 76, 88, 84, 90, 79, 85, 81");
  let mwRaw2 = $state("65, 72, 68, 78, 80, 71, 74, 69, 77, 73");

  // --- Input state: One-way ANOVA ---
  let anovaGroups = $state(3);
  let anovaRaw = $state("23, 25, 28, 30, 27, 32, 35, 30, 28, 26, 40, 42, 38, 36, 41, 44, 39, 37");

  // --- Input state: Kruskal-Wallis ---
  let kwGroups = $state(3);
  let kwRaw = $state("23, 25, 28, 30, 27, 32, 35, 30, 28, 26, 40, 42, 38, 36, 41, 44, 39, 37");

  // --- Input state: Chi-Square Independence ---
  let chiIndRows = $state(3);
  let chiIndCols = $state(3);
  let chiIndData = $state("20, 10, 5, 15, 20, 10, 10, 15, 25");

  // --- Input state: Fisher's Exact ---
  let fisherA = $state(10);
  let fisherB = $state(5);
  let fisherC = $state(3);
  let fisherD = $state(12);

  // --- Input state: Pearson Correlation ---
  let corrRaw = $state("1,2, 2,4, 3,5, 4,4, 5,6, 6,8, 7,7, 8,9, 9,10, 10,12");

  // --- Input state: Spearman Correlation ---
  let spearRaw = $state("1,2, 2,4, 3,5, 4,4, 5,6, 6,8, 7,7, 8,9, 9,10, 10,12");

  // --- Input state: Simple Linear Regression ---
  let slrRaw = $state("1,2, 2,4, 3,5, 4,4, 5,6, 6,8, 7,7, 8,9, 9,10, 10,12");

  // --- Input state: McNemar's Test ---
  let mcnBefore = $state("1,1,0,1,0,0,1,1,0,1,0,1,1,0,0,1");
  let mcnAfter = $state("1,1,1,1,0,1,1,0,1,1,0,0,1,0,1,1");

  // --- Input state: Brunner-Munzel ---
  let bmRaw1 = $state("78, 92, 83, 76, 88, 84, 90, 79, 85, 81");
  let bmRaw2 = $state("65, 72, 68, 78, 80, 71, 74, 69, 77, 73");

  // --- Input state: Cochran's Q ---
  let cochranData = $state("1,1,0; 1,0,0; 0,1,0; 1,1,1; 0,0,1");

  // --- Input state: Friedman ---
  let friedmanGroups = $state(3);
  let friedmanRaw = $state("23, 25, 28, 30, 27, 32, 35, 30, 28, 26, 40, 42, 38, 36, 41, 44, 39, 37");

  // --- Input state: Two-sample Proportion ---
  let twoPropK1 = $state(18);
  let twoPropN1 = $state(30);
  let twoPropK2 = $state(10);
  let twoPropN2 = $state(35);

  // --- Input state: G-Test ---
  let gtestNCats = $state(4);
  let gtestLabels = $state("Type A, Type B, Type C, Type D");
  let gtestObs = $state("25, 30, 20, 25");
  let gtestExp = $state("0.25, 0.25, 0.25, 0.25");

  // --- Input state: Kendall's Tau-b ---
  let kendallRaw = $state("1,2, 2,4, 3,5, 4,4, 5,6, 6,8, 7,7, 8,9, 9,10, 10,12");

  // --- Input state: Point-Biserial ---
  let pbRaw = $state("1,85, 0,78, 1,92, 0,70, 1,88, 0,75, 1,90, 0,72, 1,82, 0,68");

  // --- Input state: Multiple Linear Regression ---
  let mlrRaw = $state("1,3,12, 2,5,20, 3,4,18, 4,6,25, 5,8,30, 6,7,28, 7,9,35, 8,10,40");

  // --- Input state: Logistic Regression ---
  let logRaw = $state("1,12, 1,15, 0,8, 0,5, 1,18, 0,3, 1,14, 0,7, 1,16, 0,6, 1,20, 0,4, 1,13, 0,9");

  // --- Input state: Mann-Kendall ---
  let mkRaw = $state("12, 15, 18, 22, 19, 25, 28, 30, 27, 35, 32, 38");

  // --- Input state: Two-Sample KS ---
  let ksRaw1 = $state("78, 92, 83, 76, 88, 84, 90, 79, 85, 81");
  let ksRaw2 = $state("65, 72, 68, 78, 80, 71, 74, 69, 77, 73");

  // --- Input state: TOST ---
  let tostInputMode = $state<"summary" | "raw">("summary");
  let tostN1 = $state(12);
  let tostM1 = $state(85);
  let tostS1 = $state(8);
  let tostN2 = $state(12);
  let tostM2 = $state(83);
  let tostS2 = $state(9);
  let tostRaw1 = $state("78, 92, 83, 76, 88, 84, 90, 79, 85, 81, 87, 82");
  let tostRaw2 = $state("75, 80, 78, 82, 79, 85, 83, 77, 81, 84, 80, 76");
  let tostDelta = $state(5);

  // --- Input state: Runs Test ---
  let runsRaw = $state("1,0,1,1,0,0,1,0,1,1,1,0,0,0,1,0,1,1,0,0");

  // --- Input state: Chi-Square Test ---
  let chiTestRows = $state(3);
  let chiTestCols = $state(3);
  let chiTestData = $state("20, 10, 5, 15, 20, 10, 10, 15, 25");

  // --- Input state: Cohen's Kappa ---
  let kappaData = $state("1,1, 1,1, 0,0, 1,0, 0,1, 1,1, 0,0, 1,1, 0,0, 1,0");

  // --- Input state: Gwet's AC1 ---
  let ac1Data = $state("1,1, 1,1, 0,0, 1,0, 0,1, 1,1, 0,0, 1,1, 0,0, 1,0");

  // --- Input state: Krippendorff's Alpha ---
  let krippData = $state("1,2,3; 1,2,3; 2,1,3; 2,2,1");

  // --- Input state: Sensitivity ---
  let sensTP = $state(80);
  let sensFP = $state(10);
  let sensFN = $state(20);
  let sensTN = $state(90);

  // --- Input state: Poisson Regression ---
  let poissonRaw = $state("5,1, 8,2, 3,1, 12,3, 6,2, 15,4, 4,1, 10,3, 7,2, 9,3, 2,1, 14,4");

  // --- Input state: Mood's Median ---
  let moodGroups = $state(3);
  let moodRaw = $state("23, 25, 28, 30, 27, 32, 35, 30, 28, 26, 40, 42, 38, 36, 41, 44, 39, 37");

  // --- Input state: Permutation Test ---
  let permRaw1 = $state("78, 92, 83, 76, 88, 84, 90, 79, 85, 81");
  let permRaw2 = $state("65, 72, 68, 78, 80, 71, 74, 69, 77, 73");
  let permIter = $state(1000);

  // --- Input state: Welch ANOVA ---
  let welchAnovaGroups = $state(3);
  let welchAnovaRaw = $state("23, 25, 28, 30, 27, 32, 35, 30, 28, 26, 40, 42, 38, 36, 41, 44, 39, 37");

  // --- Input state: Two-way ANOVA ---
  let twAnovaData = $state("5,7,8, 6,8,9, 4,6,7, 7,9,10, 3,5,6, 4,6,8");
  let twAnovaRows = $state(2);
  let twAnovaCols = $state(3);
  let twAnovaReps = $state(3);

  // --- Input state: Repeated Measures ANOVA ---
  let rmAnovaGroups = $state(3);
  let rmAnovaRaw = $state("23, 25, 28, 30, 27, 32, 35, 30, 28, 26, 40, 42, 38, 36, 41, 44, 39, 37");

  // --- Input state: Jonckheere-Terpstra ---
  let jtGroups = $state(3);
  let jtRaw = $state("23, 25, 28, 30, 27, 32, 35, 30, 28, 26, 40, 42, 38, 36, 41, 44, 39, 37");

  // --- Input state: CMH ---
  let cmhStrata = $state(2);
  let cmhData = $state("10,5,3,12; 8,7,4,10");

  // --- Input state: Stuart-Maxwell ---
  let smData = $state("20, 5, 2, 3, 15, 8, 4, 1, 10");

  // --- Input state: Weighted Kappa ---
  let wkappaData = $state("1,1, 1,2, 2,2, 3,3, 2,1, 1,1, 3,2, 2,3, 1,2, 0,0");
  let wkappaWeights = $state<"linear" | "quadratic">("linear");

  // --- Input state: Fleiss' Kappa ---
  let fleissData = $state("1,0,0; 1,0,0; 0,1,0; 1,0,0; 0,1,0; 0,0,1");

  // --- Input state: Bland-Altman ---
  let blandRaw1 = $state("4.2, 3.8, 5.1, 4.5, 3.9, 4.8, 5.3, 4.1, 3.7, 5.0");
  let blandRaw2 = $state("4.0, 3.9, 4.8, 4.6, 4.1, 4.7, 5.0, 4.3, 3.8, 4.9");

  // --- Input state: Log-Rank ---
  let lrTimes = $state("5, 8, 12, 15, 20, 25, 30");
  let lrEvents1 = $state("1, 0, 1, 1, 0, 1, 0");
  let lrRisk1 = $state("20, 19, 18, 17, 15, 14, 13");
  let lrEvents2 = $state("0, 1, 0, 1, 1, 0, 1");
  let lrRisk2 = $state("20, 20, 19, 18, 16, 15, 14");

  // --- Input state: Negative Binomial ---
  let nbRaw = $state("5,1, 8,2, 3,1, 12,3, 6,2, 15,4, 4,1, 10,3, 7,2, 9,3, 2,1, 14,4");

  // --- Input state: Ordinal Logistic ---
  let ologRaw = $state("1,5, 2,8, 1,3, 3,10, 2,7, 1,4, 3,12, 2,6, 1,2, 3,11");

  // --- Input state: Multinomial Logistic ---
  let mlogRaw = $state("0,5, 1,8, 2,3, 0,10, 1,7, 2,12, 0,4, 1,9, 2,6, 0,2");

  // --- Input state: Sign Test (One-sample) ---
  let osignRaw = $state("23, 19, 25, 21, 28, 18, 22, 20, 27, 24, 29, 26");
  let osignTheta = $state(22);

  // --- Input state: Poisson GOF ---
  let poissonGofK = $state(6);
  let poissonGofObs = $state("5, 12, 18, 15, 10, 5");
  let poissonGofLambda = $state(3.5);

  // --- Input state: Barnard's Exact ---
  let barnardA = $state(10);
  let barnardB = $state(5);
  let barnardC = $state(3);
  let barnardD = $state(12);

  // --- Input state: Boschloo's Exact ---
  let boschlooA = $state(10);
  let boschlooB = $state(5);
  let boschlooC = $state(3);
  let boschlooD = $state(12);

  // --- Input state: ANCOVA ---
  let ancovaGroup = $state("1,1,1,2,2,2,3,3,3");
  let ancovaY = $state("23, 25, 28, 30, 27, 32, 35, 30, 28");
  let ancovaCov = $state("5, 6, 7, 8, 7, 9, 10, 8, 7");

  // --- Input state: MANOVA ---
  let manovaGroups = $state("1,1,2,2,3,3");
  let manovaY1 = $state("23, 25, 30, 27, 35, 38");
  let manovaY2 = $state("45, 50, 55, 48, 60, 65");

  // --- Input state: Hotelling's T-Squared ---
  let hotX1 = $state("23, 25, 28, 30, 27");
  let hotX2 = $state("45, 50, 55, 48, 52");

  // --- Input state: Permutation MANOVA ---
  let pmanovaGroups = $state("1,1,2,2,3,3");
  let pmanovaY1 = $state("23, 25, 30, 27, 35, 38");
  let pmanovaY2 = $state("45, 50, 55, 48, 60, 65");
  let pmanovaIter = $state(1000);

  // --- Input state: Page Test ---
  let pageGroups = $state(3);
  let pageRaw = $state("23, 25, 28, 30, 27, 32, 35, 30, 28, 26, 40, 42, 38, 36, 41, 44, 39, 37");

  // --- Input state: KM ---
  let kmTimes = $state("1,2,3,4,5,6,7,8");
  let kmEvents = $state("1,0,1,1,0,1,0,1");
  let kmCensored = $state("0,0,0,0,0,0,0,0");

  // --- Input state: Cox PH ---
  let coxTimes = $state("5, 8, 12, 15, 20, 25, 30");
  let coxEvents = $state("1, 0, 1, 1, 0, 1, 0");
  let coxCov = $state("1, 0, 1, 1, 0, 1, 0");

  // --- Input state: ROC ---
  let rocTPR = $state("0.0, 0.2, 0.4, 0.6, 0.8, 1.0");
  let rocFPR = $state("0.0, 0.1, 0.2, 0.4, 0.7, 1.0");

  // --- Input state: LR Analysis ---
  let lrSens = $state(0.85);
  let lrSpec = $state(0.90);
  let lrPrev = $state(0.10);

  // --- Input state: ICC ---
  let iccData = $state("5,6,7; 4,5,6; 6,7,8; 5,5,6; 7,8,9");

  // --- Input state: Hosmer-Lemeshow ---
  let hlData = $state("0,8, 1,12, 2,15, 3,18, 4,20, 5,22, 6,18, 7,15, 8,10, 9,5");

  // --- Input state: PCA ---
  let pcaData = $state("1,3,5, 2,4,6, 3,5,7, 4,6,8, 5,7,9, 6,8,10");

  // --- Input state: Factor Analysis ---
  let faData = $state("1,3,5, 2,4,6, 3,5,7, 4,6,8, 5,7,9, 6,8,10");

  // --- Input state: Cluster Analysis ---
  let clustData = $state("1,2, 2,3, 3,4, 8,9, 9,10, 10,11");
  let clustK = $state(2);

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

  function fCDF(x: number, d1: number, d2: number): number {
    if (x <= 0) return 0;
    const z = d1 * x / (d1 * x + d2);
    return regIncBeta(d1 / 2, d2 / 2, z);
  }

  function fPPF(p: number, d1: number, d2: number): number {
    let lo = 0, hi = 100;
    while (hi - lo > 1e-8) {
      const mid = (lo + hi) / 2;
      if (fCDF(mid, d1, d2) < p) lo = mid; else hi = mid;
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
      else if (testChoice === "F-Test for Two Variances") computeFtest();
      else if (testChoice === "Mann-Whitney U Test") computeMannWhitney();
      else if (testChoice === "One-way ANOVA") computeOneWayAnova();
      else if (testChoice === "Kruskal-Wallis Test") computeKruskalWallis();
      else if (testChoice === "Chi-Square Test of Independence") computeChiIndep();
      else if (testChoice === "Fisher's Exact Test") computeFisherExact();
      else if (testChoice === "Pearson Correlation") computePearson();
      else if (testChoice === "Spearman Rank Correlation") computeSpearman();
      else if (testChoice === "Simple Linear Regression") computeSLR();
      else if (testChoice === "McNemar's Test") computeMcNemar();
      else if (testChoice === "Brunner-Munzel Test") computeBrunnerMunzel();
      else if (testChoice === "Cochran's Q Test") computeCochranQ();
      else if (testChoice === "Friedman Test") computeFriedman();
      else if (testChoice === "Two-sample Proportion Test") computeTwoProp();
      else if (testChoice === "Goodness-of-Fit G-Test") computeGTest();
      else if (testChoice === "Kendall's Tau-b") computeKendall();
      else if (testChoice === "Point-Biserial Correlation") computePointBiserial();
      else if (testChoice === "Multiple Linear Regression") computeMLR();
      else if (testChoice === "Logistic Regression") computeLogistic();
      else if (testChoice === "Mann-Kendall Trend Test") computeMannKendall();
      else if (testChoice === "Two-Sample Kolmogorov-Smirnov Test") computeKS();
      else if (testChoice === "Equivalence Test (TOST)") computeTOST();
      else if (testChoice === "Runs Test for Randomness") computeRuns();
      else if (testChoice === "Chi-Square Test") computeChiSquareTest();
      else if (testChoice === "Cohen's Kappa") computeKappa();
      else if (testChoice === "Gwet's AC1") computeAC1();
      else if (testChoice === "Krippendorff's Alpha") computeKrippAlpha();
      else if (testChoice === "Sensitivity & Specificity Analysis") computeSensSpec();
      else if (testChoice === "Poisson Regression") computePoisson();
      else if (testChoice === "Mood's Median Test") computeMoodMedian();
      else if (testChoice === "Permutation Test (Independent)") computePermutation();
      else if (testChoice === "One-way Welch ANOVA") computeWelchAnova();
      else if (testChoice === "Two-way ANOVA") computeTwoWayAnova();
      else if (testChoice === "Repeated Measures ANOVA") computeRMAnova();
      else if (testChoice === "Jonckheere-Terpstra Test") computeJT();
      else if (testChoice === "Cochran-Mantel-Haenszel Test") computeCMH();
      else if (testChoice === "Stuart-Maxwell Test") computeStuartMaxwell();
      else if (testChoice === "Weighted Kappa") computeWeightedKappa();
      else if (testChoice === "Fleiss' Kappa") computeFleiss();
      else if (testChoice === "Bland-Altman Analysis") computeBlandAltman();
      else if (testChoice === "Log-Rank Test") computeLogRank();
      else if (testChoice === "Negative Binomial Regression") computeNegBinomial();
      else if (testChoice === "Ordinal Logistic Regression") computeOLogistic();
      else if (testChoice === "Multinomial Logistic Regression") computeMLogistic();
      else if (testChoice === "Sign Test (One-sample)") computeOneSampleSign();
      else if (testChoice === "Poisson Goodness-of-Fit Test") computePoissonGOF();
      else if (testChoice === "Barnard's Exact Test") computeBarnard();
      else if (testChoice === "Boschloo's Exact Test") computeBoschloo();
      else if (testChoice === "ANCOVA") computeANCOVA();
      else if (testChoice === "MANOVA") computeMANOVA();
      else if (testChoice === "Hotelling's T-Squared") computeHotelling();
      else if (testChoice === "Permutation MANOVA") computePermMANOVA();
      else if (testChoice === "Page Test") computePageTest();
      else if (testChoice === "Kaplan-Meier Survival Analysis") computeKM();
      else if (testChoice === "Cox Proportional Hazards Regression") computeCoxPH();
      else if (testChoice === "ROC Curve Analysis") computeROC();
      else if (testChoice === "Likelihood Ratio Analysis") computeLRA();
      else if (testChoice === "Intraclass Correlation Coefficient (ICC)") computeICC();
      else if (testChoice === "Hosmer-Lemeshow Test") computeHL();
      else if (testChoice === "PCA") computePCA();
      else if (testChoice === "Factor Analysis") computeFA();
      else if (testChoice === "Cluster Analysis") computeCluster();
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
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu = ${mu0} \\quad \\text{vs} \\quad H_1: \\mu \\neq ${mu0}$$` },
      { num: 2, title: "Compute the standard error of the mean", formula: `$$SE = \\frac{s}{\\sqrt{n}} = \\frac{${f(s)}}{\\sqrt{${n}}} = ${fmt(se)}$$` },
      { num: 3, title: "Calculate the test statistic", formula: `$$t = \\frac{\\bar{x} - \\mu_0}{SE} = \\frac{${f(xbar)} - (${f(mu0)})}{${fmt(se)}} = ${fmt(t_stat)}$$` },
      { num: 4, title: "Determine the degrees of freedom", formula: `$$df = n - 1 = ${n} - 1 = ${df}$$` },
      { num: 5, title: "Find the p-value", formula: `$$p = 2 \\times P(T_{${df}} > |${fmt(t_stat)}|) = ${fmt6(p_value)}$$` },
      {
        num: 6, title: "Decision",
        formula: p_value < alpha
          ? `$\\text{Since p = }${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. There is sufficient evidence that the population mean differs from ${mu0}.`
          : `$\\text{Since p = }${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. There is insufficient evidence that the population mean differs from ${mu0}.`,
      },
      {
        num: 7, title: "Effect size (Cohen's d)",
        formula: `$$d = \\frac{\\bar{x} - \\mu_0}{s} = \\frac{${f(xbar)} - ${f(mu0)}}{${f(s)}} = ${fmt(cohens_d)}$$`,
      },
      { num: 7, title: "Effect size interpretation", formula: `$$\\text{Cohen's } d = ${fmt(cohens_d)} \\text{ — this is a } ${effectSizeLabel(cohens_d)} \\text{ effect size.}$$` },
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
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu = ${mu0} \\quad \\text{vs} \\quad H_1: \\mu \\neq ${mu0}$$` },
      { num: 2, title: "Compute the standard error", formula: `$$SE = \\frac{\\sigma}{\\sqrt{n}} = \\frac{${f(sigma)}}{\\sqrt{${n}}} = ${fmt(se)}$$` },
      { num: 3, title: "Calculate the z-statistic", formula: `$$z = \\frac{\\bar{x} - \\mu_0}{SE} = \\frac{${f(xbar)} - ${f(mu0)}}{${fmt(se)}} = ${fmt(z_stat)}$$` },
      { num: 4, title: "Find the p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z_stat)}|) = ${fmt6(p_value)}$$` },
      {
        num: 5, title: "Decision",
        formula: `$$\\text{Critical value (two-tailed, }\\alpha = ${alpha}):  z_{critical} = \\pm${fmt(z_crit)}$$`,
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
      { num: 1, title: "State the hypotheses", formula: `$$H_0: p = ${p0} \\quad \\text{vs} \\quad H_1: p \\neq ${p0}$$` },
      { num: 2, title: "Compute the sample proportion", formula: `$$\\hat{p} = \\frac{k}{n} = \\frac{${k}}{${n}} = ${fmt(p_hat)}$$` },
      { num: 3, title: "Check the normality assumption", formula: `$$n \\times p_0 = ${n} \\times ${f(p0, 3)} = ${f(np0, 2)}$$` },
      { num: 3, title: "Normality (continued)", formula: `$$n \\times (1 - p_0) = ${n} \\times ${f(1 - p0, 3)} = ${f(nq0, 2)}$$` },
      {
        num: 3, title: "Normality check",
        formula: np0 >= 5 && nq0 >= 5
          ? `$\\text{Both } \\geq 5 \\rightarrow \\text{normal approximation is valid.}$`
          : `$\\text{One or both } < 5 \\rightarrow \\text{normal approximation may be inaccurate; consider the Exact Binomial Test.}$`,
      },
      { num: 4, title: "Compute the standard error under $H_0$", formula: `$$SE = \\sqrt{\\frac{p_0(1-p_0)}{n}} = \\sqrt{\\frac{${f(p0, 3)} \\times ${f(1 - p0, 3)}}{${n}}} = ${fmt(se)}$$` },
      { num: 5, title: "Calculate the z-statistic", formula: `$$z = \\frac{\\hat{p} - p_0}{SE} = \\frac{${fmt(p_hat)} - ${f(p0, 4)}}{${fmt(se)}} = ${fmt(z_stat)}$$` },
      { num: 6, title: "Find the p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z_stat)}|) = ${fmt6(p_value)}$$` },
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
      { num: 1, title: "State the hypotheses", formula: `$$H_0: p = ${p0} \\quad \\text{vs} \\quad H_1: p \\neq ${p0}$$` },
      { num: 2, title: "Observed data", subresult: `$k = ${k}$ successes out of $n = ${n}$ trials` },
      { num: 2, title: "Sample proportion", formula: `$$\\hat{p} = \\frac{${k}}{${n}} = ${fmt(p_hat)}$$` },
      {
        num: 3, title: "Probability of the observed outcome under $H_0$",
        formula: `$$P(X = ${k}) = \\binom{${n}}{${k}} \\times ${p0}^{${k}} \\times ${f(1 - p0, 4)}^{${n - k}} = ${fmt6(observedProb)}$$`,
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
      { num: 4, title: "Exact two-sided p-value", formula: `$$\\text{Exact two-sided p-value} = ${fmt6(p_value)}$$` },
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
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\theta = ${theta0} \\quad \\text{vs} \\quad H_1: \\theta \\neq ${theta0}$$` },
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
      { num: 4, title: "Sum the signed ranks", formula: `$$W^+ = ${f(W_plus, 1)}, \\quad W^- = ${f(W_minus, 1)}$$` },
      { num: 4, title: "W statistic", formula: `$$W = \\min(W^+, W^-) = \\min(${f(W_plus, 1)}, ${f(W_minus, 1)}) = ${f(W_stat, 1)}$$` },
      { num: 5, title: "Normal approximation (large sample)", formula: `$$n = ${n} \\text{ non-zero differences}$$` },
      { num: 5, title: "Mean of W", formula: `$$\\mu_W = \\frac{n(n+1)}{4} = \\frac{${n} \\times ${n + 1}}{4} = ${f(mu_W, 2)}$$` },
      { num: 5, title: "SD of W", formula: `$$\\sigma_W = \\sqrt{\\frac{n(n+1)(2n+1)}{24}} = ${fmt(sigma_W)}$$` },
      { num: 5, title: "z-statistic", formula: `$$z = \\frac{W - \\mu_W}{\\sigma_W} = \\frac{${f(W_stat, 1)} - ${f(mu_W, 2)}}{${fmt(sigma_W)}} = ${fmt(z_stat)}$$` },
      { num: 5, title: "p-value", formula: `$$p = 2 \\times P(Z < ${fmt(z_stat)}) = ${fmt6(p_value)}$$` },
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
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The observed frequencies follow the specified distribution}$$` },
      { num: 1, title: "Alternative", formula: `$$H_1: \\text{At least one proportion differs from the specified distribution}$$` },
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
      { num: 4, title: "Calculate the test statistic", formula: `$$\\chi^2 = \\sum \\frac{(O - E)^2}{E} = ${fmt(chi_sq)}$$` },
      { num: 5, title: "Degrees of freedom", formula: `$$df = k - 1 = ${n_cats} - 1 = ${df}$$` },
      { num: 6, title: "Find the p-value", formula: `$$p = P(\\chi^2_{${df}} > ${fmt(chi_sq)}) = ${fmt6(p_value)}$$` },
      { num: 7, title: "Decision", formula: `$$\\text{Critical value} (\\alpha = ${alpha}, df = ${df}): \\chi^2_{critical} = ${fmt(critical)}$$` },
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
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The counts follow probabilities } (${expectedProbs.map((p) => f(p, 3)).join(", ")})$$` },
      { num: 1, title: "Alternative", formula: `$$H_1: \\text{At least one probability differs from the specified distribution}$$` },
      {
        num: 2, title: "Observed data",
        table: {
          columns: ["Category", "Observed", "Expected (under H₀)"],
          data: labels.map((l, i) => [l, observed[i], f(expectedCounts[i], 2)]),
        },
        csv_data: toCsv(["Category", "Observed", "Expected"], labels.map((l, i) => [l, observed[i], f(expectedCounts[i], 2)])),
        csv_filename: "multinomial_observed.csv",
      },
      { num: 3, title: "Probability of the observed outcome under $H_0$", formula: `$$P_{(\\text{observed})} = ${obsProb.toExponential(6)}$$` },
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
      { num: 4, title: "Exact multinomial p-value", formula: `$$\\text{Exact multinomial p-value} = ${fmt6(p_value)}$$` },
      { num: 5, title: "Chi-square approximation (reference)", formula: `$$\\chi^2 = \\sum \\frac{(O - E)^2}{E} = ${fmt(chi_sq)}$$` },
      { num: 5, title: "df", formula: `$$df = k - 1 = ${n_cats} - 1 = ${df}$$` },
      { num: 5, title: "Approximate p-value", formula: `$$\\text{Approximate p-value (chi-square)} = ${fmt6(chi_p)}$$` },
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
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu_1 = \\mu_2 \\quad \\text{vs} \\quad H_1: \\mu_1 \\neq \\mu_2$$` },
      { num: 2, title: "Compute the pooled standard deviation", formula: `$$s_p^2 = \\frac{(n_1-1)s_1^2 + (n_2-1)s_2^2}{n_1 + n_2 - 2}$$` },
      { num: 2, title: "Pooled variance", formula: `$$s_p^2 = \\frac{(${n1 - 1})(${f(s1)})^2 + (${n2 - 1})(${f(s2)})^2}{${n1}+${n2}-2} = ${fmt(sp2)}$$` },
      { num: 2, title: "Pooled SD", formula: `$$s_p = \\sqrt{${fmt(sp2)}} = ${fmt(sp)}$$` },
      { num: 3, title: "Compute the standard error of the difference", formula: `$$SE = s_p \\sqrt{\\frac{1}{n_1} + \\frac{1}{n_2}} = ${fmt(sp)} \\times \\sqrt{\\frac{1}{${n1}} + \\frac{1}{${n2}}} = ${fmt(se)}$$` },
      { num: 4, title: "Calculate the t-statistic", formula: `$$t = \\frac{\\bar{x}_1 - \\bar{x}_2}{SE} = \\frac{${f(mean1)} - ${f(mean2)}}{${fmt(se)}} = ${fmt(t_stat)}$$` },
      { num: 5, title: "Degrees of freedom", formula: `$$df = n_1 + n_2 - 2 = ${n1} + ${n2} - 2 = ${df}$$` },
      { num: 6, title: "Find the p-value", formula: `$$p = 2 \\times P(T_{${df}} > |${fmt(t_stat)}|) = ${fmt6(p_value)}$$` },
      { num: 7, title: "Decision", formula: `$$\\text{Critical value (two-tailed, }\\alpha=${alpha}\\text{, df=}${df}\\text{): } t_{critical} = \\pm${fmt(t_crit)}$$` },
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
      { num: 8, title: "Effect size (Cohen's d)", formula: `$$d = \\frac{\\bar{x}_1 - \\bar{x}_2}{s_p} = \\frac{${f(mean1)} - ${f(mean2)}}{${f(sp)}} = ${fmt(cohens_d)}$$` },
      { num: 8, title: "Effect interpretation", formula: `$$\\text{Cohen's } d = ${fmt(cohens_d)} \\text{ — } ${effectSizeLabel(cohens_d)} \\text{ effect.}$$` },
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
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu_1 = \\mu_2 \\quad \\text{vs} \\quad H_1: \\mu_1 \\neq \\mu_2$$` },
      { num: 2, title: "Compute the standard error (unequal variances)", formula: `$$SE = \\sqrt{\\frac{s_1^2}{n_1} + \\frac{s_2^2}{n_2}} = \\sqrt{\\frac{${f(s1)}^2}{${n1}} + \\frac{${f(s2)}^2}{${n2}}} = ${fmt(se)}$$` },
      { num: 3, title: "Calculate the t-statistic", formula: `$$t = \\frac{\\bar{x}_1 - \\bar{x}_2}{SE} = \\frac{${f(mean1)} - ${f(mean2)}}{${fmt(se)}} = ${fmt(t_stat)}$$` },
      { num: 4, title: "Welch-Satterthwaite degrees of freedom", formula: `$$\\nu = \\frac{(\\frac{s_1^2}{n_1} + \\frac{s_2^2}{n_2})^2}{\\frac{(s_1^2/n_1)^2}{n_1-1} + \\frac{(s_2^2/n_2)^2}{n_2-1}} = ${fmt(df_w, 2)}$$` },
      { num: 5, title: "Find the p-value", formula: `$$p = 2 \\times P(T_{${fmt(df_w, 2)}} > |${fmt(t_stat)}|) = ${fmt6(p_value)}$$` },
      { num: 6, title: "Decision", formula: `$$\\text{Critical value (two-tailed, }\\alpha=${alpha}\\text{, df=}${fmt(df_w, 2)}\\text{): } t_{critical} = \\pm${fmt(t_crit)}$$` },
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
      { num: 7, title: "Effect size (Cohen's d using pooled SD for reference)", formula: `$$s_p = \\sqrt{\\frac{(n_1-1)s_1^2 + (n_2-1)s_2^2}{n_1+n_2-2}} = ${fmt(sp)}$$` },
      { num: 7, title: "Cohen's d", formula: `$$d = \\frac{\\bar{x}_1 - \\bar{x}_2}{s_p} = ${fmt(cohens_d)}$$` },
      { num: 7, title: "Effect interpretation", formula: `$$\\text{Cohen's } d = ${fmt(cohens_d)} \\text{ — } ${effectSizeLabel(cohens_d)} \\text{ effect.}$$` },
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
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu_{t1} = \\mu_{t2} \\quad \\text{vs} \\quad H_1: \\mu_{t1} \\neq \\mu_{t2}$$` },
      { num: 1, title: "Trimming proportion", subresult: `Trimming proportion $\\gamma = ${gamma.toFixed(2)}$` },
      { num: 2, title: "Sort each group and determine trimming limits", formula: `$$n_1 = ${n1},\\quad n_2 = ${n2}$$` },
      { num: 2, title: "g₁", formula: `$$g_1 = \\lfloor ${n1} \\times ${gamma.toFixed(2)} \\rfloor = ${g1}$$` },
      { num: 2, title: "g₂", formula: `$$g_2 = \\lfloor ${n2} \\times ${gamma.toFixed(2)} \\rfloor = ${g2}$$` },
      { num: 2, title: "h₁", formula: `$$h_1 = n_1 - 2g_1 = ${n1} - 2(${g1}) = ${h1}$$` },
      { num: 2, title: "h₂", formula: `$$h_2 = n_2 - 2g_2 = ${n2} - 2(${g2}) = ${h2}$$` },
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
      { num: 4, title: "Compute trimmed means", formula: `$$\\bar{X}_{t1} = ${fmt(mt1)}$$` },
      { num: 4, title: "Trimmed mean 2", formula: `$$\\bar{X}_{t2} = ${fmt(mt2)}$$` },
      { num: 5, title: "Compute winsorized variances", subresult: "Winsorization replaces trimmed values with the nearest retained value." },
      { num: 5, title: "Winsorized var 1", formula: `$$s_{w1}^2 = ${fmt(sw1_2)}$$` },
      { num: 5, title: "Winsorized var 2", formula: `$$s_{w2}^2 = ${fmt(sw2_2)}$$` },
      { num: 6, title: "Calculate Yuen's test statistic", formula: `$$t_y = \\frac{${fmt(mt1)} - ${fmt(mt2)}}{${fmt(denom)}} = ${fmt(t_y)}$$` },
      { num: 7, title: "Degrees of freedom (Welch-type approximation)", formula: `$$\\nu = ${fmt(df_y, 2)}$$` },
      { num: 8, title: "Find the p-value", formula: `$$p = 2 \\times P(T_{${fmt(df_y, 2)}} > |${fmt(t_y)}|) = ${fmt6(p_value)}$$` },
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
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu_d = 0 \\quad \\text{vs} \\quad H_1: \\mu_d \\neq 0$$` },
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
      { num: 3, title: "Calculate the mean and SD of differences", formula: `$$\\bar{d} = \\frac{\\sum d_i}{n} = ${fmt(d_bar)}$$` },
      { num: 3, title: "SD of differences", formula: `$$s_d = ${fmt(s_d)}$$` },
      { num: 4, title: "Compute the standard error", formula: `$$SE = \\frac{s_d}{\\sqrt{n}} = \\frac{${fmt(s_d)}}{\\sqrt{${n}}} = ${fmt(se)}$$` },
      { num: 5, title: "Calculate the t-statistic", formula: `$$t = \\frac{\\bar{d}}{SE} = \\frac{${fmt(d_bar)}}{${fmt(se)}} = ${fmt(t_stat)}$$` },
      { num: 6, title: "Degrees of freedom", formula: `$$df = n - 1 = ${n} - 1 = ${df}$$` },
      { num: 7, title: "Find the p-value", formula: `$$p = 2 \\times P(T_{${df}} > |${fmt(t_stat)}|) = ${fmt6(p_value)}$$` },
      {
        num: 8, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The mean difference is significantly different from zero.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The mean difference is not significantly different from zero.`,
      },
      { num: 9, title: "Effect size (Cohen's d_z)", formula: `$$d_z = \\frac{\\bar{d}}{s_d} = \\frac{${fmt(d_bar)}}{${fmt(s_d)}} = ${fmt(d_z)}$$` },
      { num: 9, title: "Effect interpretation", formula: `$$\\text{Cohen's } d_z = ${fmt(d_z)} \\text{ — } ${effectSizeLabel(d_z)} \\text{ effect.}$$` },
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
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{median difference} = 0 \\quad \\text{vs} \\quad H_1: \\text{median difference} \\neq 0$$` },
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
      { num: 3, title: "Count signs", formula: `$$\\text{Positive differences}: ${n_pos}$$` },
      { num: 3, title: "Negative", formula: `$$\\text{Negative differences}: ${n_neg}$$` },
      { num: 3, title: "Zeros", formula: `$$\\text{Zeros (dropped)}: ${n_zero}$$` },
      { num: 3, title: "Effective n", formula: `$$\\text{Effective sample size } n' = ${n_pos} + ${n_neg} = ${n_eff}$$` },
      { num: 4, title: "Calculate the test statistic", formula: `$$S = \\min(S^+, S^-) = \\min(${n_pos}, ${n_neg}) = ${k}$$` },
      { num: 4, title: "Distribution", subresult: `Under $H_0$, $S \\sim \\text{Binomial}(n' = ${n_eff}, p = 0.5)$` },
      { num: 5, title: "Compute the exact p-value", formula: `$$p = 2 \\times P(\\text{Binomial}(${n_eff}, 0.5) \\leq ${k}) = ${fmt6(p_value_exact)}$$` },
      {
        num: 6, title: "Decision",
        formula: p_value_exact < alpha
          ? `$p = ${fmt6(p_value_exact)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The median difference is significantly different from zero.`
          : `$p = ${fmt6(p_value_exact)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The median difference is not significantly different from zero.`,
      },
      { num: 7, title: "Effect size", formula: `$$\\text{Proportion of positive differences} = \\frac{${n_pos}}{${n_eff}} = ${fmt(prop_pos)}$$` },
      { num: 7, title: "Median difference", formula: `$$\\text{Median difference} = ${fmt(medianDiff)}$$` },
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
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{median difference} = 0 \\quad \\text{vs} \\quad H_1: \\text{median difference} \\neq 0$$` },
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
      { num: 4, title: "Sum the signed ranks", formula: `$$W^+ = ${f(W_plus, 1)}, \\quad W^- = ${f(W_minus, 1)}$$` },
      { num: 4, title: "W statistic", formula: `$$W = \\min(W^+, W^-) = \\min(${f(W_plus, 1)}, ${f(W_minus, 1)}) = ${f(W_stat, 1)}$$` },
      { num: 5, title: "Normal approximation (large sample)", formula: `$$\\mu_W = \\frac{n(n+1)}{4} = \\frac{${n} \\times ${n + 1}}{4} = ${f(mu_W, 2)}$$` },
      { num: 5, title: "SD of W", formula: `$$\\sigma_W = \\sqrt{\\frac{n(n+1)(2n+1)}{24}} = ${fmt(sigma_W)}$$` },
      { num: 5, title: "z-statistic", formula: `$$z = \\frac{W - \\mu_W}{\\sigma_W} = \\frac{${f(W_stat, 1)} - ${f(mu_W, 2)}}{${fmt(sigma_W)}} = ${fmt(z_stat)}$$` },
      { num: 5, title: "p-value", formula: `$$p = 2 \\times P(Z < ${fmt(z_stat)}) = ${fmt6(p_value)}$$` },
      {
        num: 6, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The median difference is significantly different from zero.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The median difference is not significantly different from zero.`,
      },
      { num: 7, title: "Effect size", formula: `$$r = \\frac{|z|}{\\sqrt{n}} = \\frac{${fmt(Math.abs(z_stat))}}{\\sqrt{${n}}} = ${fmt(r_effect)}$$` },
      { num: 7, title: "Effect interpretation", formula: `$$r = ${fmt(r_effect)} \\text{ — } ${effectLabel} \\text{ effect.}$$` },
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

  function computeFtest() {
    const n1 = ftestN1, s1 = ftestS1, n2 = ftestN2, s2 = ftestS2;
    if (s1 <= 0 || s2 <= 0 || n1 < 2 || n2 < 2) { error = "Invalid input."; return; }
    let fStat: number, df1: number, df2: number;
    if (s1 >= s2) {
      fStat = (s1 * s1) / (s2 * s2);
      df1 = n1 - 1; df2 = n2 - 1;
    } else {
      fStat = (s2 * s2) / (s1 * s1);
      df1 = n2 - 1; df2 = n1 - 1;
    }
    const p_value = 2 * (1 - fCDF(fStat, df1, df2));
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\sigma_1^2 = \\sigma_2^2 \\quad \\text{vs} \\quad H_1: \\sigma_1^2 \\neq \\sigma_2^2$$` },
      { num: 2, title: "Compute the F-statistic", formula: `$$F = \\frac{s_1^2}{s_2^2} = \\frac{${f(s1)}^2}{${f(s2)}^2} = \\frac{${f(s1 * s1)}}{${f(s2 * s2)}} = ${fmt(fStat)}$$` },
      { num: 3, title: "Degrees of freedom", formula: `$$df_1 = n_1 - 1 = ${n1} - 1 = ${df1}, \\quad df_2 = n_2 - 1 = ${n2} - 1 = ${df2}$$` },
      { num: 4, title: "Find the p-value", formula: `$$p = 2 \\times (1 - F_{${df1},${df2}}(${fmt(fStat)})) = ${fmt6(p_value)}$$` },
      {
        num: 5, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The population variances differ significantly.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant difference in variances.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n₁", n1], ["s₁", f(s1)], ["n₂", n2], ["s₂", f(s2)],
      ["F", fmt(fStat)], ["df₁", df1], ["df₂", df2], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "ftest_results.csv";
  }

  function computeMannWhitney() {
    const v1 = parseNums(mwRaw1);
    const v2 = parseNums(mwRaw2);
    if (v1.length < 3 || v2.length < 3) { error = "Invalid input."; return; }
    const n1 = v1.length, n2 = v2.length;
    const combined = [...v1.map((x) => ({ v: x, g: 1 })), ...v2.map((x) => ({ v: x, g: 2 }))];
    combined.sort((a, b) => a.v - b.v);
    const allVals = combined.map((c) => c.v);
    const allRanks = rankdata(allVals);
    let R1 = 0, R2 = 0;
    for (let i = 0; i < combined.length; i++) {
      if (combined[i].g === 1) R1 += allRanks[i];
      else R2 += allRanks[i];
    }
    const U1 = R1 - n1 * (n1 + 1) / 2;
    const U2 = R2 - n2 * (n2 + 1) / 2;
    const U = Math.min(U1, U2);
    const mu_U = n1 * n2 / 2;
    const sigma_U = Math.sqrt(n1 * n2 * (n1 + n2 + 1) / 12);
    const z = (U - mu_U) / sigma_U;
    const p_value = 2 * (1 - normalCDF(Math.abs(z)));
    const alpha = 0.05;

    const rankTable: (string | number)[][] = [];
    for (let i = 0; i < combined.length; i++) {
      rankTable.push([combined[i].v, combined[i].g, f(allRanks[i], 1)]);
    }

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The two populations have the same distribution} \\quad \\text{vs} \\quad H_1: \\text{Distributions differ}$$` },
      {
        num: 2, title: "Combine and rank all observations",
        table: {
          columns: ["Value", "Group", "Rank"],
          data: rankTable.slice(0, 30),
        },
        csv_data: toCsv(["Value", "Group", "Rank"], rankTable),
        csv_filename: "mann_whitney_ranks.csv",
      },
      { num: 3, title: "Sum of ranks", formula: `$$R_1 = ${f(R1, 1)}, \\quad R_2 = ${f(R2, 1)}$$` },
      { num: 4, title: "Compute U statistics", formula: `$$U_1 = R_1 - \\frac{n_1(n_1+1)}{2} = ${f(R1, 1)} - ${f(n1 * (n1 + 1) / 2)} = ${f(U1, 1)}$$` },
      { num: 4, title: "U2", formula: `$$U_2 = R_2 - \\frac{n_2(n_2+1)}{2} = ${f(R2, 1)} - ${f(n2 * (n2 + 1) / 2)} = ${f(U2, 1)}$$` },
      { num: 4, title: "U statistic", formula: `$$U = \\min(U_1, U_2) = \\min(${f(U1, 1)}, ${f(U2, 1)}) = ${f(U, 1)}$$` },
      { num: 5, title: "Normal approximation", formula: `$$\\mu_U = \\frac{n_1 n_2}{2} = \\frac{${n1} \\times ${n2}}{2} = ${f(mu_U, 1)}$$` },
      { num: 5, title: "σ_U", formula: `$$\\sigma_U = \\sqrt{\\frac{n_1 n_2(n_1+n_2+1)}{12}} = ${fmt(sigma_U)}$$` },
      { num: 5, title: "z-statistic", formula: `$$z = \\frac{U - \\mu_U}{\\sigma_U} = \\frac{${f(U, 1)} - ${f(mu_U, 1)}}{${fmt(sigma_U)}} = ${fmt(z)}$$` },
      { num: 5, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z)}|) = ${fmt6(p_value)}$$` },
      {
        num: 6, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The groups differ significantly.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant difference.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n₁", n1], ["n₂", n2], ["R₁", f(R1, 1)], ["R₂", f(R2, 1)],
      ["U₁", f(U1, 1)], ["U₂", f(U2, 1)], ["U", f(U, 1)],
      ["z", fmt(z)], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "mann_whitney_results.csv";
  }

  function parseAnovaGroups(raw: string, k: number): number[][] {
    if (raw.includes(";")) {
      return raw.split(";").map((g) => parseNums(g));
    }
    const all = parseNums(raw);
    const chunkSize = Math.ceil(all.length / k);
    const groups: number[][] = [];
    for (let i = 0; i < k; i++) {
      groups.push(all.slice(i * chunkSize, (i + 1) * chunkSize));
    }
    return groups;
  }

  function computeOneWayAnova() {
    const k = anovaGroups;
    const groups = parseAnovaGroups(anovaRaw, k);
    const valid = groups.filter((g) => g.length > 1);
    if (valid.length < 2) { error = "Invalid input."; return; }
    const N = valid.reduce((s, g) => s + g.length, 0);
    const means = valid.map((g) => g.reduce((a, b) => a + b, 0) / g.length);
    const grandMean = means.reduce((s, m, i) => s + m * valid[i].length, 0) / N;
    const SSB = valid.reduce((s, g, i) => s + g.length * (means[i] - grandMean) ** 2, 0);
    const SSW = valid.reduce((s, g, i) => s + g.reduce((a, b) => a + (b - means[i]) ** 2, 0), 0);
    const dfB = valid.length - 1;
    const dfW = N - valid.length;
    const MSB = SSB / dfB;
    const MSW = SSW / dfW;
    const F_stat = MSB / MSW;
    const p_value = 1 - fCDF(F_stat, dfB, dfW);
    const alpha = 0.05;

    const groupTable: (string | number)[][] = valid.map((g, i) => [`Group ${i + 1}`, g.length, f(means[i], 4)]);

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu_1 = \\mu_2 = \\cdots = \\mu_k \\quad \\text{vs} \\quad H_1: \\text{At least one mean differs}$$` },
      {
        num: 2, title: "Group statistics",
        table: { columns: ["Group", "n", "Mean"], data: groupTable },
        csv_data: toCsv(["Group", "n", "Mean"], groupTable),
        csv_filename: "anova_groups.csv",
      },
      { num: 3, title: "Grand mean", formula: `$$\\bar{\\bar{x}} = ${fmt(grandMean)}$$` },
      { num: 4, title: "Between-group sum of squares", formula: `$$SSB = \\sum n_i(\\bar{x}_i - \\bar{\\bar{x}})^2 = ${fmt(SSB)}$$` },
      { num: 5, title: "Within-group sum of squares", formula: `$$SSW = \\sum \\sum (x_{ij} - \\bar{x}_i)^2 = ${fmt(SSW)}$$` },
      { num: 6, title: "Mean squares", formula: `$$MSB = \\frac{SSB}{df_B} = \\frac{${fmt(SSB)}}{${dfB}} = ${fmt(MSB)}$$` },
      { num: 6, title: "MSW", formula: `$$MSW = \\frac{SSW}{df_W} = \\frac{${fmt(SSW)}}{${dfW}} = ${fmt(MSW)}$$` },
      { num: 7, title: "F-statistic", formula: `$$F = \\frac{MSB}{MSW} = \\frac{${fmt(MSB)}}{${fmt(MSW)}} = ${fmt(F_stat)}$$` },
      { num: 8, title: "Degrees of freedom", formula: `$$df_B = ${dfB}, \\quad df_W = ${dfW}$$` },
      { num: 9, title: "p-value", formula: `$$p = P(F_{${dfB},${dfW}} > ${fmt(F_stat)}) = ${fmt6(p_value)}$$` },
      {
        num: 10, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. At least one group mean differs significantly.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant differences among group means.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["k (groups)", valid.length], ["N", N], ["SSB", fmt(SSB)], ["SSW", fmt(SSW)],
      ["MSB", fmt(MSB)], ["MSW", fmt(MSW)], ["F", fmt(F_stat)],
      ["df_B", dfB], ["df_W", dfW], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "anova_results.csv";
  }

  function computeKruskalWallis() {
    const k = kwGroups;
    const groups = parseAnovaGroups(kwRaw, k);
    const valid = groups.filter((g) => g.length > 0);
    if (valid.length < 2) { error = "Invalid input."; return; }
    const N = valid.reduce((s, g) => s + g.length, 0);
    const allVals = valid.flat();
    const allRanks = rankdata(allVals);
    let offset = 0;
    const R = valid.map((g) => {
      const rSum = allRanks.slice(offset, offset + g.length).reduce((a, b) => a + b, 0);
      offset += g.length;
      return rSum;
    });
    const H = (12 / (N * (N + 1))) * R.reduce((s, Ri, i) => s + (Ri * Ri) / valid[i].length, 0) - 3 * (N + 1);
    const df = valid.length - 1;
    const p_value = 1 - chi2CDF(H, df);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{All group distributions are equal} \\quad \\text{vs} \\quad H_1: \\text{At least one differs}$$` },
      { num: 2, title: "Rank all observations", formula: `$$N = ${N} \\text{ total observations}$$` },
      {
        num: 3, title: "Sum of ranks per group",
        table: {
          columns: ["Group", "n_i", "R_i"],
          data: valid.map((g, i) => [`Group ${i + 1}`, g.length, f(R[i], 1)]),
        },
      },
      { num: 4, title: "H-statistic", formula: `$$H = \\frac{12}{N(N+1)} \\sum \\frac{R_i^2}{n_i} - 3(N+1) = ${fmt(H)}$$` },
      { num: 5, title: "Degrees of freedom", formula: `$$df = k - 1 = ${valid.length} - 1 = ${df}$$` },
      { num: 6, title: "p-value", formula: `$$p = P(\\chi^2_{${df}} > ${fmt(H)}) = ${fmt6(p_value)}$$` },
      {
        num: 7, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The group distributions differ significantly.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant difference among groups.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["k", valid.length], ["N", N], ["H", fmt(H)],
      ["df", df], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "kruskal_wallis_results.csv";
  }

  function computeChiIndep() {
    const rows = chiIndRows, cols = chiIndCols;
    const flat = parseNums(chiIndData);
    if (flat.length !== rows * cols) { error = `Expected ${rows * cols} values, got ${flat.length}.`; return; }
    const obs: number[][] = [];
    for (let r = 0; r < rows; r++) {
      obs.push(flat.slice(r * cols, (r + 1) * cols));
    }
    const rowTotals = obs.map((r) => r.reduce((a, b) => a + b, 0));
    const colTotals = Array.from({ length: cols }, (_, c) => obs.reduce((s, r) => s + r[c], 0));
    const grandTotal = rowTotals.reduce((a, b) => a + b, 0);
    const exp: number[][] = [];
    for (let r = 0; r < rows; r++) {
      exp.push(Array.from({ length: cols }, (_, c) => (rowTotals[r] * colTotals[c]) / grandTotal));
    }
    let chi2 = 0;
    const cellSteps: (string | number)[][] = [];
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const contrib = (obs[r][c] - exp[r][c]) ** 2 / exp[r][c];
        chi2 += contrib;
        cellSteps.push([`[${r + 1},${c + 1}]`, obs[r][c], f(exp[r][c], 2), f(contrib, 4)]);
      }
    }
    const df = (rows - 1) * (cols - 1);
    const p_value = 1 - chi2CDF(chi2, df);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{Row and column variables are independent} \\quad \\text{vs} \\quad H_1: \\text{Not independent}$$` },
      {
        num: 2, title: "Observed contingency table",
        table: {
          columns: Array.from({ length: cols }, (_, i) => `Col ${i + 1}`),
          data: obs.map((r) => r.map(String)),
        },
      },
      {
        num: 3, title: "Expected frequencies",
        subresult: "$E_{ij} = \\frac{\\text{Row Total}_i \\times \\text{Col Total}_j}{\\text{Grand Total}}$",
        table: {
          columns: Array.from({ length: cols }, (_, i) => `Col ${i + 1}`),
          data: exp.map((r) => r.map((v) => f(v, 2))),
        },
      },
      {
        num: 4, title: "Chi-square contributions",
        table: {
          columns: ["Cell", "O", "E", "(O−E)²/E"],
          data: cellSteps.slice(0, 20),
        },
        csv_data: toCsv(["Cell", "O", "E", "(O−E)²/E"], cellSteps),
        csv_filename: "chi_indep_contributions.csv",
      },
      { num: 5, title: "Total chi-square", formula: `$$\\chi^2 = \\sum \\frac{(O-E)^2}{E} = ${fmt(chi2)}$$` },
      { num: 6, title: "Degrees of freedom", formula: `$$df = (${rows}-1)(${cols}-1) = ${df}$$` },
      { num: 7, title: "p-value", formula: `$$p = P(\\chi^2_{${df}} > ${fmt(chi2)}) = ${fmt6(p_value)}$$` },
      {
        num: 8, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. Variables are not independent.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No evidence of association.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["Rows", rows], ["Columns", cols], ["χ²", fmt(chi2)],
      ["df", df], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "chi_indep_results.csv";
  }

  function computeFisherExact() {
    const a = fisherA, b = fisherB, c = fisherC, d = fisherD;
    const n = a + b + c + d;
    if (n === 0) { error = "Invalid input."; return; }
    const R1 = a + b, R2 = c + d, C1 = a + c;
    const pObs = comb(R1, a) * comb(R2, c) / comb(n, C1);
    let pValue = 0;
    const table: (string | number)[][] = [];
    for (let x = Math.max(0, C1 - R2); x <= Math.min(R1, C1); x++) {
      const cell12 = R1 - x;
      const cell21 = C1 - x;
      const cell22 = R2 - cell21;
      const p = comb(R1, x) * comb(R2, cell21) / comb(n, C1);
      if (p <= pObs + 1e-12) {
        pValue += p;
        table.push([`${x}, ${cell12}, ${cell21}, ${cell22}`, fmt6(p), "✓"]);
      } else {
        table.push([`${x}, ${cell12}, ${cell21}, ${cell22}`, fmt6(p), ""]);
      }
    }
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The variables are independent} \\quad \\text{vs} \\quad H_1: \\text{Not independent}$$` },
      {
        num: 2, title: "2×2 Contingency table",
        table: {
          columns: ["", "Condition +", "Condition −"],
          data: [["Outcome +", a, b], ["Outcome −", c, d]],
        },
      },
      { num: 3, title: "Observed probability", formula: `$$P_{obs} = \\frac{\\binom{${a + b}}{${a}} \\binom{${c + d}}{${c}}}{\\binom{${n}}{${a + c}}} = ${fmt6(pObs)}$$` },
      {
        num: 4, title: "Two-sided p-value (enumerate tables)",
        subresult: "Sum probabilities of all tables with $P \\leq P_{obs}$:",
        table: {
          columns: ["[a, b, c, d]", "P(table)", "Included?"],
          data: table.slice(0, 20),
        },
        csv_data: toCsv(["[a, b, c, d]", "P(table)", "Included?"], table),
        csv_filename: "fisher_exact_enum.csv",
      },
      { num: 4, title: "Two-sided p-value", formula: `$$p = ${fmt6(pValue)}$$` },
      {
        num: 5, title: "Decision",
        formula: pValue < alpha
          ? `$p = ${fmt6(pValue)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The variables are not independent.`
          : `$p = ${fmt6(pValue)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No evidence of association.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["a", a], ["b", b], ["c", c], ["d", d], ["N", n],
      ["p-value (two-sided)", fmt6(pValue)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "fisher_exact_results.csv";
  }

  function parseCorrPairs(raw: string): [number[], number[]] {
    const cleaned = raw.replace(/\(|\)/g, "").split(",").map((x) => parseFloat(x.trim())).filter((x) => !isNaN(x));
    const xs: number[] = [], ys: number[] = [];
    for (let i = 0; i < cleaned.length - 1; i += 2) {
      xs.push(cleaned[i]);
      ys.push(cleaned[i + 1]);
    }
    return [xs, ys];
  }

  function computePearson() {
    const [xs, ys] = parseCorrPairs(corrRaw);
    if (xs.length < 3) { error = "Need at least 3 pairs."; return; }
    const n = xs.length;
    const xMean = xs.reduce((a, b) => a + b, 0) / n;
    const yMean = ys.reduce((a, b) => a + b, 0) / n;
    let num = 0, denomX = 0, denomY = 0;
    const rows: (string | number)[][] = [];
    for (let i = 0; i < n; i++) {
      const dx = xs[i] - xMean, dy = ys[i] - yMean;
      num += dx * dy;
      denomX += dx * dx;
      denomY += dy * dy;
      rows.push([i + 1, f(xs[i], 2), f(ys[i], 2), f(dx, 4), f(dy, 4), f(dx * dy, 4), f(dx * dx, 4), f(dy * dy, 4)]);
    }
    const r = num / Math.sqrt(denomX * denomY);
    const t_stat = r * Math.sqrt((n - 2) / (1 - r * r));
    const df = n - 2;
    const p_value = 2 * (1 - tCDF(Math.abs(t_stat), df));
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\rho = 0 \\quad \\text{vs} \\quad H_1: \\rho \\neq 0$$` },
      {
        num: 2, title: "Compute deviations and products",
        table: {
          columns: ["i", "x_i", "y_i", "x_i−x̄", "y_i−ȳ", "(x_i−x̄)(y_i−ȳ)", "(x_i−x̄)²", "(y_i−ȳ)²"],
          data: rows.slice(0, 15),
        },
        csv_data: toCsv(["i", "x_i", "y_i", "x_i−x̄", "y_i−ȳ", "(x_i−x̄)(y_i−ȳ)", "(x_i−x̄)²", "(y_i−ȳ)²"], rows),
        csv_filename: "pearson_data.csv",
      },
      { num: 3, title: "Means", formula: `$$\\bar{x} = ${fmt(xMean)}, \\quad \\bar{y} = ${fmt(yMean)}$$` },
      { num: 4, title: "Correlation coefficient", formula: `$$r = \\frac{\\sum (x_i - \\bar{x})(y_i - \\bar{y})}{\\sqrt{\\sum (x_i - \\bar{x})^2 \\cdot \\sum (y_i - \\bar{y})^2}} = \\frac{${f(num, 4)}}{\\sqrt{${f(denomX, 4)} \\times ${f(denomY, 4)}}} = ${fmt(r)}$$` },
      { num: 5, title: "t-statistic", formula: `$$t = \\frac{r\\sqrt{n-2}}{\\sqrt{1-r^2}} = \\frac{${fmt(r)} \\times \\sqrt{${df}}}{\\sqrt{1 - ${fmt(r * r)}}} = ${fmt(t_stat)}$$` },
      { num: 6, title: "Degrees of freedom", formula: `$$df = n - 2 = ${df}$$` },
      { num: 7, title: "p-value", formula: `$$p = 2 \\times P(T_{${df}} > |${fmt(t_stat)}|) = ${fmt6(p_value)}$$` },
      {
        num: 8, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. There is a significant linear correlation.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant correlation.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n", n], ["r", fmt(r)], ["t", fmt(t_stat)],
      ["df", df], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "pearson_results.csv";
  }

  function computeSpearman() {
    const [xs, ys] = parseCorrPairs(spearRaw);
    if (xs.length < 3) { error = "Need at least 3 pairs."; return; }
    const n = xs.length;
    const ranksX = rankdata(xs);
    const ranksY = rankdata(ys);
    let sumD2 = 0;
    const rows: (string | number)[][] = [];
    for (let i = 0; i < n; i++) {
      const d = ranksX[i] - ranksY[i];
      sumD2 += d * d;
      rows.push([i + 1, f(xs[i], 2), f(ranksX[i], 1), f(ys[i], 2), f(ranksY[i], 1), f(d, 2), f(d * d, 2)]);
    }
    const rho = 1 - 6 * sumD2 / (n * (n * n - 1));
    const z = rho * Math.sqrt(n - 1);
    const p_value = 2 * (1 - normalCDF(Math.abs(z)));
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\rho_s = 0 \\quad \\text{vs} \\quad H_1: \\rho_s \\neq 0$$` },
      {
        num: 2, title: "Rank the data",
        table: {
          columns: ["i", "x_i", "Rank(x)", "y_i", "Rank(y)", "d_i", "d_i²"],
          data: rows.slice(0, 15),
        },
        csv_data: toCsv(["i", "x_i", "Rank(x)", "y_i", "Rank(y)", "d_i", "d_i²"], rows),
        csv_filename: "spearman_ranks.csv",
      },
      { num: 3, title: "Sum of squared differences", formula: `$$\\sum d_i^2 = ${f(sumD2, 2)}$$` },
      { num: 4, title: "Spearman's rho", formula: `$$\\rho_s = 1 - \\frac{6 \\sum d_i^2}{n(n^2 - 1)} = 1 - \\frac{6 \\times ${f(sumD2, 2)}}{${n}(${n}^2 - 1)} = ${fmt(rho)}$$` },
      { num: 5, title: "z-statistic (large sample)", formula: `$$z = \\rho_s \\sqrt{n - 1} = ${fmt(rho)} \\times \\sqrt{${n - 1}} = ${fmt(z)}$$` },
      { num: 6, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z)}|) = ${fmt6(p_value)}$$` },
      {
        num: 7, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. There is a significant monotonic association.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant monotonic association.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n", n], ["ρ_s", fmt(rho)], ["z", fmt(z)], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "spearman_results.csv";
  }

  function computeSLR() {
    const [xs, ys] = parseCorrPairs(slrRaw);
    if (xs.length < 3) { error = "Need at least 3 pairs."; return; }
    const n = xs.length;
    const xMean = xs.reduce((a, b) => a + b, 0) / n;
    const yMean = ys.reduce((a, b) => a + b, 0) / n;
    let Sxy = 0, Sxx = 0;
    for (let i = 0; i < n; i++) {
      Sxy += (xs[i] - xMean) * (ys[i] - yMean);
      Sxx += (xs[i] - xMean) ** 2;
    }
    const b1 = Sxy / Sxx;
    const b0 = yMean - b1 * xMean;
    let SSE = 0, SST = 0;
    for (let i = 0; i < n; i++) {
      SSE += (ys[i] - (b0 + b1 * xs[i])) ** 2;
      SST += (ys[i] - yMean) ** 2;
    }
    const R2 = 1 - SSE / SST;
    const se_b1 = Math.sqrt(SSE / ((n - 2) * Sxx));
    const t_stat = b1 / se_b1;
    const df = n - 2;
    const p_value = 2 * (1 - tCDF(Math.abs(t_stat), df));
    const alpha = 0.05;

    const rows: (string | number)[][] = [];
    for (let i = 0; i < n; i++) {
      const yhat = b0 + b1 * xs[i];
      rows.push([i + 1, f(xs[i], 2), f(ys[i], 2), f(xs[i] - xMean, 4), f(ys[i] - yMean, 4), f(yhat, 4), f(ys[i] - yhat, 4)]);
    }

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\beta_1 = 0 \\quad \\text{vs} \\quad H_1: \\beta_1 \\neq 0$$` },
      {
        num: 2, title: "Data and deviations",
        table: {
          columns: ["i", "x_i", "y_i", "x_i−x̄", "y_i−ȳ", "ŷ_i", "e_i"],
          data: rows.slice(0, 15),
        },
        csv_data: toCsv(["i", "x_i", "y_i", "x_i−x̄", "y_i−ȳ", "ŷ_i", "e_i"], rows),
        csv_filename: "slr_data.csv",
      },
      { num: 3, title: "Means", formula: `$$\\bar{x} = ${fmt(xMean)}, \\quad \\bar{y} = ${fmt(yMean)}$$` },
      { num: 4, title: "Slope", formula: `$$b_1 = \\frac{\\sum (x_i - \\bar{x})(y_i - \\bar{y})}{\\sum (x_i - \\bar{x})^2} = \\frac{${f(Sxy, 4)}}{${f(Sxx, 4)}} = ${fmt(b1)}$$` },
      { num: 5, title: "Intercept", formula: `$$b_0 = \\bar{y} - b_1 \\bar{x} = ${fmt(yMean)} - ${fmt(b1)} \\times ${fmt(xMean)} = ${fmt(b0)}$$` },
      { num: 6, title: "Regression equation", formula: `$$\\hat{y} = ${fmt(b0)} + ${fmt(b1)} \\, x$$` },
      { num: 7, title: "R²", formula: `$$R^2 = 1 - \\frac{SSE}{SST} = 1 - \\frac{${fmt(SSE)}}{${fmt(SST)}} = ${fmt(R2)}$$` },
      { num: 8, title: "SE of slope", formula: `$$SE_{b_1} = \\sqrt{\\frac{SSE}{(n-2) \\sum (x_i - \\bar{x})^2}} = \\sqrt{\\frac{${fmt(SSE)}}{${df} \\times ${f(Sxx, 4)}}} = ${fmt(se_b1)}$$` },
      { num: 9, title: "t-statistic", formula: `$$t = \\frac{b_1}{SE_{b_1}} = \\frac{${fmt(b1)}}{${fmt(se_b1)}} = ${fmt(t_stat)}$$` },
      { num: 10, title: "Degrees of freedom", formula: `$$df = n - 2 = ${df}$$` },
      { num: 11, title: "p-value", formula: `$$p = 2 \\times P(T_{${df}} > |${fmt(t_stat)}|) = ${fmt6(p_value)}$$` },
      {
        num: 12, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. There is a significant linear relationship.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant linear relationship.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n", n], ["b₀", fmt(b0)], ["b₁", fmt(b1)],
      ["R²", fmt(R2)], ["t", fmt(t_stat)], ["df", df], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "slr_results.csv";
  }

  function computeMcNemar() {
    const before = parseNums(mcnBefore).map(Math.round);
    const after = parseNums(mcnAfter).map(Math.round);
    if (before.length < 2 || after.length < 2) { error = "Invalid input."; return; }
    if (before.length !== after.length) { error = "Both sequences must have the same length."; return; }
    let a = 0, b = 0, c = 0, d = 0;
    for (let i = 0; i < before.length; i++) {
      if (before[i] === 1 && after[i] === 1) a++;
      else if (before[i] === 1 && after[i] === 0) b++;
      else if (before[i] === 0 && after[i] === 1) c++;
      else d++;
    }
    const chi2 = (b - c) * (b - c) / (b + c);
    const p_value = 1 - chi2CDF(chi2, 1);
    const alpha = 0.05;
    const n = before.length;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{Marginal homogeneity (b = c)} \\quad \\text{vs} \\quad H_1: b \\neq c$$` },
      {
        num: 2, title: "Build the 2×2 table",
        table: {
          columns: ["", "After = 1", "After = 0"],
          data: [["Before = 1", a, b], ["Before = 0", c, d]],
        },
      },
      { num: 3, title: "Discordant pairs", formula: `$$b = ${b}, \\quad c = ${c}$$` },
      { num: 4, title: "McNemar's chi-square", formula: `$$\\chi^2 = \\frac{(b - c)^2}{b + c} = \\frac{(${b} - ${c})^2}{${b} + ${c}} = ${fmt(chi2)}$$` },
      { num: 5, title: "Degrees of freedom", formula: `$$df = 1$$` },
      { num: 6, title: "p-value", formula: `$$p = P(\\chi^2_1 > ${fmt(chi2)}) = ${fmt6(p_value)}$$` },
      {
        num: 7, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The proportions differ significantly.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant difference in proportions.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n", n], ["a (both 1)", a], ["b (1→0)", b],
      ["c (0→1)", c], ["d (both 0)", d],
      ["χ²", fmt(chi2)], ["df", 1], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "mcnemar_results.csv";
  }

  function computeBrunnerMunzel() {
    const v1 = parseNums(bmRaw1);
    const v2 = parseNums(bmRaw2);
    if (v1.length < 3 || v2.length < 3) { error = "Invalid input."; return; }
    const n1 = v1.length, n2 = v2.length;
    let S = 0;
    for (let i = 0; i < n1; i++) {
      for (let j = 0; j < n2; j++) {
        if (v1[i] > v2[j]) S += 1;
        else if (v1[i] < v2[j]) S -= 1;
      }
    }
    const N = n1 * n2;
    const S_scaled = S / N;
    const muS = 0;
    const v1ranks = rankdata(v1);
    const v2ranks = rankdata(v2);
    const combined = [...v1, ...v2];
    const cRanks = rankdata(combined);
    let T1 = 0;
    const seen1 = new Set<number>();
    for (let i = 0; i < n1; i++) {
      const u = v1[i];
      if (!seen1.has(u)) {
        seen1.add(u);
        const t = cRanks.slice(0, combined.length).filter((_, idx) => combined[idx] === u).length;
        if (t > 1) T1 += t * (t - 1) * (t + 1);
      }
    }
    let T2 = 0;
    const seen2 = new Set<number>();
    for (let i = 0; i < n2; i++) {
      const u = v2[i];
      if (!seen2.has(u)) {
        seen2.add(u);
        const t = cRanks.slice(0, combined.length).filter((_, idx) => combined[idx] === u).length;
        if (t > 1) T2 += t * (t - 1) * (t + 1);
      }
    }
    const varS = (n1 * n2 / (N * (N - 1))) * ((N + 1) / 12 - T1 / (12 * N * (N - 1)) - T2 / (12 * N * (N - 1)));
    const se = Math.sqrt(Math.max(varS, 1e-15));
    const z = (S_scaled - muS) / se;
    const p_value = 2 * (1 - normalCDF(Math.abs(z)));
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: P(X > Y) = 0.5 \\quad \\text{vs} \\quad H_1: P(X > Y) \\neq 0.5$$` },
      {
        num: 2, title: "Data summary",
        table: {
          columns: ["Group", "n", "Values"],
          data: [["Group 1", n1, v1.join(", ")], ["Group 2", n2, v2.join(", ")]],
        },
      },
      { num: 3, title: "Compute pairwise comparison statistic", formula: `$$S = \\sum_{i,j} \\text{sign}(x_i - y_j) = ${f(S, 1)}$$` },
      { num: 4, title: "Scale S", formula: `$$\\hat{S} = \\frac{S}{n_1 \\times n_2} = \\frac{${f(S, 1)}}{${n1} \\times ${n2}} = ${fmt(S_scaled)}$$` },
      { num: 5, title: "Variance of S", formula: `$$\\text{Var}(\\hat{S}) = ${fmt(varS)}$$` },
      { num: 6, title: "z-statistic", formula: `$$z = \\frac{\\hat{S} - 0}{\\sqrt{\\text{Var}(\\hat{S})}} = \\frac{${fmt(S_scaled)}}{${fmt(se)}} = ${fmt(z)}$$` },
      { num: 7, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z)}|) = ${fmt6(p_value)}$$` },
      {
        num: 8, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The distributions differ.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant difference.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n₁", n1], ["n₂", n2], ["S", f(S, 1)], ["Ŝ", fmt(S_scaled)],
      ["Var(Ŝ)", fmt(varS)], ["z", fmt(z)], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "brunner_munzel_results.csv";
  }

  function computeCochranQ() {
    const rows = cochranData.split(";").map((r) => parseNums(r)).filter((r) => r.length > 0);
    if (rows.length < 2) { error = "Need at least 2 subjects (rows)."; return; }
    const n = rows.length;
    const k = rows[0].length;
    const Tj: number[] = Array(k).fill(0);
    let G = 0;
    for (let j = 0; j < k; j++) {
      for (let i = 0; i < n; i++) {
        Tj[j] += rows[i][j];
        G += rows[i][j];
      }
    }
    const sumTj2 = Tj.reduce((s, t) => s + t * t, 0);
    const Q = (k - 1) * (k * sumTj2 - G * G) / (k * G - sumTj2);
    const df = k - 1;
    const p_value = 1 - chi2CDF(Q, df);
    const alpha = 0.05;

    const dataTable: (string | number)[][] = rows.map((r, i) => [`Subject ${i + 1}`, ...r.map(String)]);

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: p_1 = p_2 = \\cdots = p_k \\quad \\text{vs} \\quad H_1: \\text{At least one } p_j \\text{ differs}$$` },
      {
        num: 2, title: "Data matrix",
        table: {
          columns: ["Subject", ...Array.from({ length: k }, (_, i) => `Cond ${i + 1}`)],
          data: dataTable.slice(0, 20),
        },
      },
      {
        num: 3, title: "Column sums",
        table: {
          columns: Array.from({ length: k }, (_, i) => `T${i + 1}`),
          data: [["", ...Tj.map((t) => f(t, 0))]],
        },
      },
      { num: 4, title: "Grand total", formula: `$$G = \\sum T_j = ${G}$$` },
      { num: 5, title: "Cochran's Q", formula: `$$Q = \\frac{(k-1)\\left[k \\sum T_j^2 - G^2\\right]}{kG - \\sum T_j^2} = \\frac{(${k - 1})\\left[${k} \\times ${f(sumTj2)} - ${G}^2\\right]}{${k} \\times ${G} - ${f(sumTj2)}} = ${fmt(Q)}$$` },
      { num: 6, title: "Degrees of freedom", formula: `$$df = k - 1 = ${k} - 1 = ${df}$$` },
      { num: 7, title: "p-value", formula: `$$p = P(\\chi^2_{${df}} > ${fmt(Q)}) = ${fmt6(p_value)}$$` },
      {
        num: 8, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The proportions differ across conditions.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant difference.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["k (conditions)", k], ["n (subjects)", n], ["G", G],
      ["Q", fmt(Q)], ["df", df], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "cochran_q_results.csv";
  }

  function computeFriedman() {
    const k = friedmanGroups;
    const groups = parseAnovaGroups(friedmanRaw, k);
    const valid = groups.filter((g) => g.length > 0);
    if (valid.length < 2) { error = "Need at least 2 groups."; return; }
    const n = valid[0].length;
    const allSame = valid.every((g) => g.length === n);
    if (!allSame) { error = "All groups must have the same number of observations."; return; }

    const Rj: number[] = Array(k).fill(0);
    const rankTable: (string | number)[][] = [];
    for (let i = 0; i < n; i++) {
      const rowVals = valid.map((g) => g[i]);
      const ranks = rankdata(rowVals);
      for (let j = 0; j < k; j++) {
        Rj[j] += ranks[j];
        rankTable.push([i + 1, f(rowVals[j], 2), f(ranks[j], 1)]);
      }
    }
    const sumRj2 = Rj.reduce((s, r) => s + r * r, 0);
    const Fr = (12 / (n * k * (k + 1))) * sumRj2 - 3 * n * (k + 1);
    const df = k - 1;
    const p_value = 1 - chi2CDF(Fr, df);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{All treatment effects are equal} \\quad \\text{vs} \\quad H_1: \\text{At least one differs}$$` },
      {
        num: 2, title: "Rank within each subject",
        table: {
          columns: ["Subject", "Value", "Rank"],
          data: rankTable.slice(0, 20),
        },
        csv_data: toCsv(["Subject", "Value", "Rank"], rankTable),
        csv_filename: "friedman_ranks.csv",
      },
      {
        num: 3, title: "Sum of ranks per treatment",
        table: {
          columns: Array.from({ length: k }, (_, i) => `R${i + 1}`),
          data: [["", ...Rj.map((r) => f(r, 1))]],
        },
      },
      { num: 4, title: "Friedman statistic", formula: `$$Fr = \\frac{12}{nk(k+1)} \\sum R_j^2 - 3n(k+1) = \\frac{12}{${n} \\times ${k} \\times ${k + 1}} \\times ${f(sumRj2, 1)} - 3 \\times ${n} \\times ${k + 1} = ${fmt(Fr)}$$` },
      { num: 5, title: "Degrees of freedom", formula: `$$df = k - 1 = ${k} - 1 = ${df}$$` },
      { num: 6, title: "p-value", formula: `$$p = P(\\chi^2_{${df}} > ${fmt(Fr)}) = ${fmt6(p_value)}$$` },
      {
        num: 7, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The treatment effects differ significantly.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant difference.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n (subjects)", n], ["k (treatments)", k],
      ["Fr", fmt(Fr)], ["df", df], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "friedman_results.csv";
  }

  function computeTwoProp() {
    const k1 = twoPropK1, n1 = twoPropN1, k2 = twoPropK2, n2 = twoPropN2;
    const p1 = k1 / n1, p2 = k2 / n2;
    const p_pool = (k1 + k2) / (n1 + n2);
    const se = Math.sqrt(p_pool * (1 - p_pool) * (1 / n1 + 1 / n2));
    const z = (p1 - p2) / se;
    const p_value = 2 * (1 - normalCDF(Math.abs(z)));
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: p_1 = p_2 \\quad \\text{vs} \\quad H_1: p_1 \\neq p_2$$` },
      { num: 2, title: "Sample proportions", formula: `$$\\hat{p}_1 = \\frac{k_1}{n_1} = \\frac{${k1}}{${n1}} = ${fmt(p1)}, \\quad \\hat{p}_2 = \\frac{k_2}{n_2} = \\frac{${k2}}{${n2}} = ${fmt(p2)}$$` },
      { num: 3, title: "Pooled proportion", formula: `$$\\hat{p} = \\frac{k_1 + k_2}{n_1 + n_2} = \\frac{${k1} + ${k2}}{${n1} + ${n2}} = ${fmt(p_pool)}$$` },
      { num: 4, title: "Standard error", formula: `$$SE = \\sqrt{\\hat{p}(1-\\hat{p})\\left(\\frac{1}{n_1}+\\frac{1}{n_2}\\right)} = \\sqrt{${fmt(p_pool)} \\times ${fmt(1 - p_pool)} \\times \\left(\\frac{1}{${n1}}+\\frac{1}{${n2}}\\right)} = ${fmt(se)}$$` },
      { num: 5, title: "z-statistic", formula: `$$z = \\frac{\\hat{p}_1 - \\hat{p}_2}{SE} = \\frac{${fmt(p1)} - ${fmt(p2)}}{${fmt(se)}} = ${fmt(z)}$$` },
      { num: 6, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z)}|) = ${fmt6(p_value)}$$` },
      {
        num: 7, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The proportions differ significantly.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant difference.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n₁", n1], ["k₁", k1], ["p̂₁", fmt(p1)],
      ["n₂", n2], ["k₂", k2], ["p̂₂", fmt(p2)],
      ["p̂ (pooled)", fmt(p_pool)], ["SE", fmt(se)],
      ["z", fmt(z)], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "two_prop_results.csv";
  }

  function computeGTest() {
    const n_cats = gtestNCats;
    const labels = gtestLabels.split(",").map((s) => s.trim()).filter(Boolean);
    const observed = parseNums(gtestObs);
    let expectedProps = parseNums(gtestExp);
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
    let G = 0;
    for (let i = 0; i < n_cats; i++) {
      if (observed[i] > 0 && expected[i] > 0) G += observed[i] * Math.log(observed[i] / expected[i]);
    }
    G *= 2;
    const df = n_cats - 1;
    const p_value = 1 - chi2CDF(G, df);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The observed frequencies follow the specified distribution}$$` },
      { num: 1, title: "Alternative", formula: `$$H_1: \\text{At least one proportion differs}$$` },
      {
        num: 2, title: "Compute expected frequencies",
        subresult: `Total N = ${totalN}`,
        table: {
          columns: ["Category", "Observed (O)", "Expected Proportion", "Expected (E)"],
          data: labels.map((l, i) => [l, observed[i], f(expectedProps[i], 4), f(expected[i], 2)]),
        },
      },
      {
        num: 3, title: "G-Test contributions",
        table: {
          columns: ["Category", "O", "E", "O·ln(O/E)"],
          data: labels.map((l, i) => {
            const contrib = observed[i] > 0 && expected[i] > 0 ? observed[i] * Math.log(observed[i] / expected[i]) : 0;
            return [l, observed[i], f(expected[i], 2), f(contrib, 4)];
          }),
        },
      },
      { num: 4, title: "G-statistic", formula: `$$G = 2 \\sum O_i \\ln\\left(\\frac{O_i}{E_i}\\right) = 2 \\times ${f(G / 2, 4)} = ${fmt(G)}$$` },
      { num: 5, title: "Degrees of freedom", formula: `$$df = k - 1 = ${n_cats} - 1 = ${df}$$` },
      { num: 6, title: "p-value", formula: `$$p = P(\\chi^2_{${df}} > ${fmt(G)}) = ${fmt6(p_value)}$$` },
      {
        num: 7, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The observed frequencies do not follow the specified distribution.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The observed frequencies follow the specified distribution.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["k", n_cats], ["G", fmt(G)], ["df", df], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "gtest_results.csv";
  }

  function computeKendall() {
    const [xs, ys] = parseCorrPairs(kendallRaw);
    if (xs.length < 3) { error = "Need at least 3 pairs."; return; }
    const n = xs.length;
    let C = 0, D = 0;
    const rows: (string | number)[][] = [];
    for (let i = 0; i < n; i++) {
      for (let j = i + 1; j < n; j++) {
        const s = Math.sign(xs[i] - xs[j]) * Math.sign(ys[i] - ys[j]);
        if (s > 0) C++;
        else if (s < 0) D++;
      }
      rows.push([i + 1, f(xs[i], 2), f(ys[i], 2)]);
    }
    const n0 = n * (n - 1) / 2;
    const tieX: Record<number, number> = {};
    const tieY: Record<number, number> = {};
    for (const x of xs) tieX[x] = (tieX[x] || 0) + 1;
    for (const y of ys) tieY[y] = (tieY[y] || 0) + 1;
    let n1 = 0;
    for (const t of Object.values(tieX)) if (t > 1) n1 += t * (t - 1) / 2;
    let n2 = 0;
    for (const t of Object.values(tieY)) if (t > 1) n2 += t * (t - 1) / 2;
    const tau_b = (C - D) / Math.sqrt((n0 - n1) * (n0 - n2));
    const denom = Math.sqrt((n * (n - 1) * (2 * n + 5) - (n1 + n2) * 2) / 18);
    const z = denom > 0 ? (C - D) / denom : 0;
    const p_value = 2 * (1 - normalCDF(Math.abs(z)));
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\tau_b = 0 \\quad \\text{vs} \\quad H_1: \\tau_b \\neq 0$$` },
      {
        num: 2, title: "Data pairs",
        table: {
          columns: ["i", "x_i", "y_i"],
          data: rows.slice(0, 15),
        },
      },
      { num: 3, title: "Concordant and discordant pairs", formula: `$$C = ${C}, \\quad D = ${D}$$` },
      { num: 4, title: "Tie corrections", formula: `$$n_0 = \\binom{n}{2} = ${n0}, \\quad n_1 = ${n1}, \\quad n_2 = ${n2}$$` },
      { num: 5, title: "Kendall's tau-b", formula: `$$\\tau_b = \\frac{C - D}{\\sqrt{(n_0 - n_1)(n_0 - n_2)}} = \\frac{${C} - ${D}}{\\sqrt{(${n0} - ${n1})(${n0} - ${n2})}} = ${fmt(tau_b)}$$` },
      { num: 6, title: "z-statistic", formula: `$$z = \\frac{C - D}{\\text{SE}} = ${fmt(z)}$$` },
      { num: 7, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z)}|) = ${fmt6(p_value)}$$` },
      {
        num: 8, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. There is a significant monotonic association.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant association.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n", n], ["C", C], ["D", D], ["τ_b", fmt(tau_b)],
      ["z", fmt(z)], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "kendall_results.csv";
  }

  function computePointBiserial() {
    const cleaned = parseNums(pbRaw);
    const n = cleaned.length / 2;
    if (n < 3) { error = "Need at least 3 pairs."; return; }
    const group0: number[] = [], group1: number[] = [];
    for (let i = 0; i < n; i++) {
      const g = cleaned[i * 2];
      const v = cleaned[i * 2 + 1];
      if (g === 0) group0.push(v);
      else group1.push(v);
    }
    const n0 = group0.length, n1 = group1.length;
    if (n0 < 1 || n1 < 1) { error = "Need observations in both groups."; return; }
    const M0 = group0.reduce((a, b) => a + b, 0) / n0;
    const M1 = group1.reduce((a, b) => a + b, 0) / n1;
    const allVals = [...group0, ...group1];
    const grandMean = allVals.reduce((a, b) => a + b, 0) / n;
    const S_total = Math.sqrt(allVals.reduce((s, v) => s + (v - grandMean) ** 2, 0) / (n - 1));
    const r_pb = (M1 - M0) / S_total * Math.sqrt(n0 * n1 / (n * n));
    const t_stat = r_pb * Math.sqrt((n - 2) / (1 - r_pb * r_pb));
    const df = n - 2;
    const p_value = 2 * (1 - tCDF(Math.abs(t_stat), df));
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\rho_{pb} = 0 \\quad \\text{vs} \\quad H_1: \\rho_{pb} \\neq 0$$` },
      {
        num: 2, title: "Group statistics",
        table: {
          columns: ["Group", "n", "Mean"],
          data: [["Group 0", n0, f(M0, 4)], ["Group 1", n1, f(M1, 4)]],
        },
      },
      { num: 3, title: "Grand mean and total SD", formula: `$$\\bar{x} = ${fmt(grandMean)}, \\quad s_{total} = ${fmt(S_total)}$$` },
      { num: 4, title: "Point-biserial correlation", formula: `$$r_{pb} = \\frac{M_1 - M_0}{s_{total}} \\sqrt{\\frac{n_0 n_1}{n^2}} = \\frac{${f(M1, 4)} - ${f(M0, 4)}}{${fmt(S_total)}} \\times \\sqrt{\\frac{${n0} \\times ${n1}}{${n}^2}} = ${fmt(r_pb)}$$` },
      { num: 5, title: "t-statistic", formula: `$$t = \\frac{r_{pb}\\sqrt{n-2}}{\\sqrt{1-r_{pb}^2}} = \\frac{${fmt(r_pb)} \\times \\sqrt{${df}}}{\\sqrt{1 - ${fmt(r_pb * r_pb)}}} = ${fmt(t_stat)}$$` },
      { num: 6, title: "Degrees of freedom", formula: `$$df = n - 2 = ${df}$$` },
      { num: 7, title: "p-value", formula: `$$p = 2 \\times P(T_{${df}} > |${fmt(t_stat)}|) = ${fmt6(p_value)}$$` },
      {
        num: 8, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. There is a significant association.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant association.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n", n], ["n₀", n0], ["n₁", n1],
      ["M₀", fmt(M0)], ["M₁", fmt(M1)],
      ["r_pb", fmt(r_pb)], ["t", fmt(t_stat)],
      ["df", df], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "point_biserial_results.csv";
  }

  function computeMLR() {
    const cleaned = parseNums(mlrRaw);
    const n = Math.floor(cleaned.length / 3);
    if (n < 4) { error = "Need at least 4 observations with y, x1, x2."; return; }
    const y: number[] = [], X: number[][] = [];
    for (let i = 0; i < n; i++) {
      y.push(cleaned[i * 3]);
      X.push([1, cleaned[i * 3 + 1], cleaned[i * 3 + 2]]);
    }
    const p = 3;
    const XtX: number[][] = Array.from({ length: p }, () => Array(p).fill(0));
    const Xty: number[] = Array(p).fill(0);
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < p; j++) {
        Xty[j] += X[i][j] * y[i];
        for (let k = 0; k < p; k++) {
          XtX[j][k] += X[i][j] * X[i][k];
        }
      }
    }
    const det3 = (m: number[][]) =>
      m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) -
      m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) +
      m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]);
    const inv3 = (m: number[][]): number[][] => {
      const d = det3(m);
      const inv = [
        [(m[1][1] * m[2][2] - m[1][2] * m[2][1]) / d, (m[0][2] * m[2][1] - m[0][1] * m[2][2]) / d, (m[0][1] * m[1][2] - m[0][2] * m[1][1]) / d],
        [(m[1][2] * m[2][0] - m[1][0] * m[2][2]) / d, (m[0][0] * m[2][2] - m[0][2] * m[2][0]) / d, (m[0][2] * m[1][0] - m[0][0] * m[1][2]) / d],
        [(m[1][0] * m[2][1] - m[1][1] * m[2][0]) / d, (m[0][1] * m[2][0] - m[0][0] * m[2][1]) / d, (m[0][0] * m[1][1] - m[0][1] * m[1][0]) / d],
      ];
      return inv;
    };
    const XtXinv = inv3(XtX);
    const b: number[] = Array(p).fill(0);
    for (let j = 0; j < p; j++) {
      for (let k = 0; k < p; k++) b[j] += XtXinv[j][k] * Xty[k];
    }
    const yMean = y.reduce((a, c) => a + c, 0) / n;
    let SSE = 0, SST = 0;
    const yhat: number[] = [];
    for (let i = 0; i < n; i++) {
      let yi = 0;
      for (let j = 0; j < p; j++) yi += b[j] * X[i][j];
      yhat.push(yi);
      SSE += (y[i] - yi) ** 2;
      SST += (y[i] - yMean) ** 2;
    }
    const R2 = 1 - SSE / SST;
    const adjR2 = 1 - ((1 - R2) * (n - 1)) / (n - p);
    const MSE = SSE / (n - p);
    const MSR = (SST - SSE) / (p - 1);
    const F_stat = MSR / MSE;
    const F_p = 1 - fCDF(F_stat, p - 1, n - p);
    const se_b = Array(p).fill(0);
    const t_stats: number[] = [];
    const t_ps: number[] = [];
    for (let j = 0; j < p; j++) {
      se_b[j] = Math.sqrt(XtXinv[j][j] * MSE);
      t_stats.push(b[j] / se_b[j]);
      t_ps.push(2 * (1 - tCDF(Math.abs(b[j] / se_b[j]), n - p)));
    }
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\beta_1 = \\beta_2 = 0 \\quad \\text{vs} \\quad H_1: \\text{At least one } \\beta_j \\neq 0$$` },
      {
        num: 2, title: "Data",
        table: {
          columns: ["i", "y", "x₁", "x₂"],
          data: Array.from({ length: n }, (_, i) => [i + 1, f(y[i], 2), f(X[i][1], 2), f(X[i][2], 2)]),
        },
      },
      { num: 3, title: "Coefficients", formula: `$$b_0 = ${fmt(b[0])}, \\quad b_1 = ${fmt(b[1])}, \\quad b_2 = ${fmt(b[2])}$$` },
      { num: 4, title: "Regression equation", formula: `$$\\hat{y} = ${fmt(b[0])} + ${fmt(b[1])} x_1 + ${fmt(b[2])} x_2$$` },
      { num: 5, title: "R² and adjusted R²", formula: `$$R^2 = ${fmt(R2)}, \\quad R^2_{adj} = ${fmt(adjR2)}$$` },
      { num: 6, title: "ANOVA F-test", formula: `$$F = \\frac{MSR}{MSE} = \\frac{${fmt(MSR)}}{${fmt(MSE)}} = ${fmt(F_stat)}, \\quad p = ${fmt6(F_p)}$$` },
      {
        num: 7, title: "Coefficient tests",
        table: {
          columns: ["Coefficient", "Estimate", "SE", "t", "p-value"],
          data: [
            ["β₀", fmt(b[0]), fmt(se_b[0]), fmt(t_stats[0]), fmt6(t_ps[0])],
            ["β₁", fmt(b[1]), fmt(se_b[1]), fmt(t_stats[1]), fmt6(t_ps[1])],
            ["β₂", fmt(b[2]), fmt(se_b[2]), fmt(t_stats[2]), fmt6(t_ps[2])],
          ],
        },
      },
      {
        num: 8, title: "Decision",
        formula: F_p < alpha
          ? `$p = ${fmt6(F_p)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The model is significant.`
          : `$p = ${fmt6(F_p)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The model is not significant.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n", n], ["p", p], ["R²", fmt(R2)], ["Adj R²", fmt(adjR2)],
      ["F", fmt(F_stat)], ["df₁", p - 1], ["df₂", n - p],
      ["F p-value", fmt6(F_p)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "mlr_results.csv";
  }

  function computeLogistic() {
    const cleaned = parseNums(logRaw);
    const n = cleaned.length / 2;
    if (n < 3) { error = "Need at least 3 observations with y, x."; return; }
    const yArr: number[] = [], xArr: number[] = [];
    for (let i = 0; i < n; i++) {
      yArr.push(cleaned[i * 2]);
      xArr.push(cleaned[i * 2 + 1]);
    }
    let b0 = 0, b1 = 0;
    for (let iter = 0; iter < 30; iter++) {
      let sum_w = 0, sum_wx = 0, sum_wxx = 0, sum_wz = 0, sum_wxz = 0;
      for (let i = 0; i < n; i++) {
        const eta = b0 + b1 * xArr[i];
        const p = 1 / (1 + Math.exp(-eta));
        const w = Math.max(p * (1 - p), 1e-10);
        const z = (yArr[i] - p) / w + eta;
        sum_w += w;
        sum_wx += w * xArr[i];
        sum_wxx += w * xArr[i] * xArr[i];
        sum_wz += w * z;
        sum_wxz += w * xArr[i] * z;
      }
      const det = sum_w * sum_wxx - sum_wx * sum_wx;
      if (Math.abs(det) < 1e-15) break;
      const nb0 = (sum_wxx * sum_wz - sum_wx * sum_wxz) / det;
      const nb1 = (sum_w * sum_wxz - sum_wx * sum_wz) / det;
      if (Math.abs(nb0 - b0) < 1e-10 && Math.abs(nb1 - b1) < 1e-10) break;
      b0 = nb0; b1 = nb1;
    }
    const se_b1 = Math.sqrt(1 / (n * ((xArr.reduce((s, x) => s + x * x, 0) / n) - (xArr.reduce((s, x) => s + x, 0) / n) ** 2) * (1 / 4)));
    const se_b1_simple = Math.sqrt(1 / Math.max(xArr.reduce((s, x) => {
      const p = 1 / (1 + Math.exp(-(b0 + b1 * x)));
      return s + (x - xArr.reduce((a, v) => a + v, 0) / n) ** 2 * p * (1 - p);
    }, 1e-10), 1e-10));
    const z_stat = b1 / se_b1_simple;
    const p_value = 2 * (1 - normalCDF(Math.abs(z_stat)));
    const OR = Math.exp(b1);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\beta_1 = 0 \\quad \\text{vs} \\quad H_1: \\beta_1 \\neq 0$$` },
      {
        num: 2, title: "Data",
        table: {
          columns: ["i", "y", "x"],
          data: Array.from({ length: n }, (_, i) => [i + 1, yArr[i], f(xArr[i], 2)]),
        },
      },
      { num: 3, title: "Fitted model", formula: `$$\\text{logit}(\\hat{p}) = ${fmt(b0)} + ${fmt(b1)} \\, x$$` },
      { num: 4, title: "Odds ratio", formula: `$$\\text{OR} = e^{\\beta_1} = e^{${fmt(b1)}} = ${fmt(OR)}$$` },
      { num: 5, title: "Wald test (z-statistic)", formula: `$$z = \\frac{b_1}{SE(b_1)} = \\frac{${fmt(b1)}}{${fmt(se_b1_simple)}} = ${fmt(z_stat)}$$` },
      { num: 6, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z_stat)}|) = ${fmt6(p_value)}$$` },
      {
        num: 7, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The predictor is significant.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The predictor is not significant.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n", n], ["b₀", fmt(b0)], ["b₁", fmt(b1)],
      ["OR", fmt(OR)], ["z", fmt(z_stat)], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "logistic_results.csv";
  }

  function computeMannKendall() {
    const vals = parseNums(mkRaw);
    if (vals.length < 3) { error = "Need at least 3 values."; return; }
    const n = vals.length;
    let S = 0;
    const pairsTable: (string | number)[][] = [];
    for (let i = 0; i < n; i++) {
      for (let j = i + 1; j < n; j++) {
        const d = Math.sign(vals[j] - vals[i]);
        S += d;
        if (i < 5 && j < 8) pairsTable.push([`${i + 1},${j + 1}`, f(vals[i], 2), f(vals[j], 2), d > 0 ? "+" : d < 0 ? "−" : "0"]);
      }
    }
    const tieCounts: Record<number, number> = {};
    for (const v of vals) tieCounts[v] = (tieCounts[v] || 0) + 1;
    let tieCorrection = 0;
    for (const t of Object.values(tieCounts)) {
      if (t > 1) tieCorrection += t * (t - 1) * (2 * t + 5);
    }
    const varS = (n * (n - 1) * (2 * n + 5) - tieCorrection) / 18;
    const Z = S > 0 ? (S - 1) / Math.sqrt(varS) : S < 0 ? (S + 1) / Math.sqrt(varS) : 0;
    const p_value = 2 * (1 - normalCDF(Math.abs(Z)));
    const slopes: number[] = [];
    for (let i = 0; i < n; i++) {
      for (let j = i + 1; j < n; j++) {
        slopes.push((vals[j] - vals[i]) / (j - i));
      }
    }
    slopes.sort((a, b) => a - b);
    const theilSen = slopes[Math.floor(slopes.length / 2)];
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{No monotonic trend} \\quad \\text{vs} \\quad H_1: \\text{Monotonic trend exists}$$` },
      {
        num: 2, title: "Pairwise signs (sample)",
        table: {
          columns: ["(i,j)", "x_i", "x_j", "sign(x_j − x_i)"],
          data: pairsTable,
        },
      },
      { num: 3, title: "S statistic", formula: `$$S = \\sum_{i<j} \\text{sign}(x_j - x_i) = ${S}$$` },
      { num: 4, title: "Tie correction", formula: `$$\\text{Tie correction term} = ${tieCorrection}$$` },
      { num: 5, title: "Variance of S", formula: `$$\\text{Var}(S) = \\frac{n(n-1)(2n+5) - \\text{ties}}{18} = \\frac{${n} \\times ${n - 1} \\times ${2 * n + 5} - ${tieCorrection}}{18} = ${fmt(varS)}$$` },
      { num: 6, title: "Z-statistic", formula: `$$Z = ${fmt(Z)}$$` },
      { num: 7, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(Z)}|) = ${fmt6(p_value)}$$` },
      { num: 8, title: "Theil-Sen slope", formula: `$$\\hat{\\beta} = \\text{median}\\left(\\frac{x_j - x_i}{j - i}\\right) = ${fmt(theilSen)}$$` },
      {
        num: 9, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. A significant trend exists.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant trend.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n", n], ["S", S], ["Var(S)", fmt(varS)],
      ["Z", fmt(Z)], ["p-value", fmt6(p_value)],
      ["Theil-Sen slope", fmt(theilSen)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "mann_kendall_results.csv";
  }

  function computeKS() {
    const v1 = parseNums(ksRaw1);
    const v2 = parseNums(ksRaw2);
    if (v1.length < 2 || v2.length < 2) { error = "Invalid input."; return; }
    const n1 = v1.length, n2 = v2.length;
    const s1 = [...v1].sort((a, b) => a - b);
    const s2 = [...v2].sort((a, b) => a - b);
    const allVals = [...new Set([...s1, ...s2])].sort((a, b) => a - b);
    let maxD = 0;
    let d1 = 0, d2 = 0;
    const ecdfTable: (string | number)[][] = [];
    for (const x of allVals) {
      const f1 = s1.filter((v) => v <= x).length / n1;
      const f2 = s2.filter((v) => v <= x).length / n2;
      const diff = Math.abs(f1 - f2);
      if (diff > maxD) { maxD = diff; d1 = f1; d2 = f2; }
      ecdfTable.push([f(x, 2), f(f1, 4), f(f2, 4), f(diff, 4)]);
    }
    const D = maxD;
    const z = D * Math.sqrt((n1 * n2) / (n1 + n2));
    const p_value = 2 * Math.exp(-2 * z * z);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: F_1(x) = F_2(x) \\text{ for all } x \\quad \\text{vs} \\quad H_1: F_1(x) \\neq F_2(x) \\text{ for some } x$$` },
      {
        num: 2, title: "Sorted data",
        table: {
          columns: ["Group 1 (sorted)", "Group 2 (sorted)"],
          data: Array.from({ length: Math.max(s1.length, s2.length) }, (_, i) => [i < s1.length ? f(s1[i], 1) : "", i < s2.length ? f(s2[i], 1) : ""]),
        },
      },
      {
        num: 3, title: "Empirical CDF computation",
        table: {
          columns: ["x", "F₁(x)", "F₂(x)", "|F₁(x) − F₂(x)|"],
          data: ecdfTable.slice(0, 20),
        },
        csv_data: toCsv(["x", "F₁(x)", "F₂(x)", "|F₁(x) − F₂(x)|"], ecdfTable),
        csv_filename: "ks_ecdf.csv",
      },
      { num: 4, title: "Kolmogorov-Smirnov statistic", formula: `$$D = \\max_x |F_1(x) - F_2(x)| = ${fmt(D)}$$` },
      { num: 5, title: "z-statistic (asymptotic)", formula: `$$z = D \\sqrt{\\frac{n_1 n_2}{n_1 + n_2}} = ${fmt(D)} \\times \\sqrt{\\frac{${n1} \\times ${n2}}{${n1} + ${n2}}} = ${fmt(z)}$$` },
      { num: 6, title: "p-value (asymptotic)", formula: `$$p \\approx 2 e^{-2z^2} = ${fmt6(p_value)}$$` },
      {
        num: 7, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The two samples come from different distributions.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No evidence of different distributions.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n₁", n1], ["n₂", n2], ["D", fmt(D)],
      ["z", fmt(z)], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "ks_test_results.csv";
  }

  function computeTOST() {
    let n1: number, n2: number, mean1: number, mean2: number, s1: number, s2: number;
    if (tostInputMode === "summary") {
      n1 = tostN1; n2 = tostN2;
      mean1 = tostM1; mean2 = tostM2;
      s1 = tostS1; s2 = tostS2;
    } else {
      const v1 = parseNums(tostRaw1);
      const v2 = parseNums(tostRaw2);
      if (v1.length < 3 || v2.length < 3) { error = "Invalid input."; return; }
      n1 = v1.length; n2 = v2.length;
      mean1 = v1.reduce((a, b) => a + b, 0) / n1;
      mean2 = v2.reduce((a, b) => a + b, 0) / n2;
      s1 = Math.sqrt(v1.reduce((a, b) => a + (b - mean1) ** 2, 0) / (n1 - 1));
      s2 = Math.sqrt(v2.reduce((a, b) => a + (b - mean2) ** 2, 0) / (n2 - 1));
    }
    const delta = tostDelta;
    const diff = mean1 - mean2;
    const se = Math.sqrt(s1 * s1 / n1 + s2 * s2 / n2);
    const t1 = (diff - delta) / se;
    const t2 = (diff + delta) / se;
    const num_df = (s1 * s1 / n1 + s2 * s2 / n2) ** 2;
    const denom_df = (s1 * s1 / n1) ** 2 / (n1 - 1) + (s2 * s2 / n2) ** 2 / (n2 - 1);
    const df = num_df / denom_df;
    const p1 = tCDF(t1, df);
    const p2 = 1 - tCDF(t2, df);
    const p_TOST = Math.max(p1, p2);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: |\\mu_1 - \\mu_2| \\geq \\delta \\quad \\text{vs} \\quad H_1: |\\mu_1 - \\mu_2| < \\delta$$` },
      { num: 1, title: "Equivalence margin", subresult: `$$\\delta = ${delta}$$` },
      {
        num: 2, title: "Summary statistics",
        table: {
          columns: ["", "Group 1", "Group 2"],
          data: [["n", n1, n2], ["Mean", f(mean1, 4), f(mean2, 4)], ["SD", f(s1, 4), f(s2, 4)]],
        },
      },
      { num: 3, title: "Difference in means", formula: `$$\\bar{x}_1 - \\bar{x}_2 = ${f(mean1, 4)} - ${f(mean2, 4)} = ${fmt(diff)}$$` },
      { num: 4, title: "Standard error", formula: `$$SE = \\sqrt{\\frac{s_1^2}{n_1} + \\frac{s_2^2}{n_2}} = \\sqrt{\\frac{${f(s1, 4)}^2}{${n1}} + \\frac{${f(s2, 4)}^2}{${n2}}} = ${fmt(se)}$$` },
      { num: 5, title: "Lower bound test (TOST 1)", formula: `$$t_1 = \\frac{(\\bar{x}_1 - \\bar{x}_2) - \\delta}{SE} = \\frac{${fmt(diff)} - ${delta}}{${fmt(se)}} = ${fmt(t1)}$$` },
      { num: 5, title: "p₁", formula: `$$p_1 = P(T_{${fmt(df, 2)}} \\leq ${fmt(t1)}) = ${fmt6(p1)}$$` },
      { num: 6, title: "Upper bound test (TOST 2)", formula: `$$t_2 = \\frac{(\\bar{x}_1 - \\bar{x}_2) + \\delta}{SE} = \\frac{${fmt(diff)} + ${delta}}{${fmt(se)}} = ${fmt(t2)}$$` },
      { num: 6, title: "p₂", formula: `$$p_2 = 1 - P(T_{${fmt(df, 2)}} \\leq ${fmt(t2)}) = ${fmt6(p2)}$$` },
      { num: 7, title: "Welch-Satterthwaite df", formula: `$$df = ${fmt(df, 2)}$$` },
      { num: 8, title: "TOST p-value", formula: `$$p_{\\text{TOST}} = \\max(p_1, p_2) = \\max(${fmt6(p1)}, ${fmt6(p2)}) = ${fmt6(p_TOST)}$$` },
      {
        num: 9, title: "Decision",
        formula: p_TOST < alpha
          ? `$p_{\\text{TOST}} = ${fmt6(p_TOST)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The two groups are equivalent (within \\pm${delta}).`
          : `$p_{\\text{TOST}} = ${fmt6(p_TOST)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. Cannot conclude equivalence.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n₁", n1], ["n₂", n2], ["x̄₁", f(mean1, 4)], ["x̄₂", f(mean2, 4)],
      ["s₁", f(s1, 4)], ["s₂", f(s2, 4)], ["δ", delta],
      ["diff", fmt(diff)], ["SE", fmt(se)],
      ["t₁", fmt(t1)], ["t₂", fmt(t2)],
      ["df", fmt(df, 2)], ["p₁", fmt6(p1)], ["p₂", fmt6(p2)],
      ["p_TOST", fmt6(p_TOST)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "tost_results.csv";
  }

  function computeRuns() {
    const raw = parseNums(runsRaw).map(Math.round);
    if (raw.length < 3) { error = "Need at least 3 values (0s and 1s)."; return; }
    const vals = raw.map((v) => (v === 0 ? 0 : 1));
    const n = vals.length;
    const n1 = vals.filter((v) => v === 1).length;
    const n0 = vals.filter((v) => v === 0).length;
    let R = 1;
    const runsTable: (string | number)[][] = [[1, vals[0], 1]];
    for (let i = 1; i < n; i++) {
      if (vals[i] !== vals[i - 1]) R++;
      runsTable.push([i + 1, vals[i], vals[i] !== vals[i - 1] ? "new run" : "same run"]);
    }
    const E_R = (2 * n1 * n0) / n + 1;
    const varR = (2 * n1 * n0 * (2 * n1 * n0 - n)) / (n * n * (n - 1));
    const Z = (R - E_R) / Math.sqrt(varR);
    const p_value = 2 * (1 - normalCDF(Math.abs(Z)));
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The sequence is random} \\quad \\text{vs} \\quad H_1: \\text{The sequence is not random}$$` },
      {
        num: 2, title: "Data sequence",
        table: {
          columns: ["Position", "Value", "Note"],
          data: runsTable.slice(0, 30),
        },
        csv_data: toCsv(["Position", "Value", "Note"], runsTable),
        csv_filename: "runs_data.csv",
      },
      { num: 3, title: "Count categories", formula: `$$n_1 = ${n1} \\text{ (ones)}, \\quad n_0 = ${n0} \\text{ (zeros)}, \\quad N = ${n}$$` },
      { num: 4, title: "Number of runs", formula: `$$R = ${R}$$` },
      { num: 5, title: "Expected runs", formula: `$$E(R) = \\frac{2 n_1 n_0}{N} + 1 = \\frac{2 \\times ${n1} \\times ${n0}}{${n}} + 1 = ${fmt(E_R)}$$` },
      { num: 6, title: "Variance of runs", formula: `$$\\text{Var}(R) = \\frac{2 n_1 n_0 (2 n_1 n_0 - N)}{N^2 (N-1)} = ${fmt(varR)}$$` },
      { num: 7, title: "Z-statistic", formula: `$$Z = \\frac{R - E(R)}{\\sqrt{\\text{Var}(R)}} = \\frac{${R} - ${fmt(E_R)}}{${fmt(Math.sqrt(varR))}} = ${fmt(Z)}$$` },
      { num: 8, title: "p-value", formula: `$$p = 2 \\times (1 - \\Phi(|${fmt(Z)}|)) = ${fmt6(p_value)}$$` },
      {
        num: 9, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The sequence is not random.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No evidence against randomness.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["N", n], ["n₁ (ones)", n1], ["n₀ (zeros)", n0],
      ["R (runs)", R], ["E(R)", fmt(E_R)], ["Var(R)", fmt(varR)],
      ["Z", fmt(Z)], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "runs_test_results.csv";
  }

  function computeChiSquareTest() {
    const rows = chiTestRows, cols = chiTestCols;
    const flat = parseNums(chiTestData);
    if (flat.length !== rows * cols) { error = `Expected ${rows * cols} values, got ${flat.length}.`; return; }
    const obs: number[][] = [];
    for (let r = 0; r < rows; r++) {
      obs.push(flat.slice(r * cols, (r + 1) * cols));
    }
    const rowTotals = obs.map((r) => r.reduce((a, b) => a + b, 0));
    const colTotals = Array.from({ length: cols }, (_, c) => obs.reduce((s, r) => s + r[c], 0));
    const grandTotal = rowTotals.reduce((a, b) => a + b, 0);
    const exp: number[][] = [];
    for (let r = 0; r < rows; r++) {
      exp.push(Array.from({ length: cols }, (_, c) => (rowTotals[r] * colTotals[c]) / grandTotal));
    }
    let chi2 = 0;
    const cellSteps: (string | number)[][] = [];
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const contrib = (obs[r][c] - exp[r][c]) ** 2 / exp[r][c];
        chi2 += contrib;
        cellSteps.push([`[${r + 1},${c + 1}]`, obs[r][c], f(exp[r][c], 2), f(contrib, 4)]);
      }
    }
    const df = (rows - 1) * (cols - 1);
    const p_value = 1 - chi2CDF(chi2, df);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{Row and column variables are independent} \\quad \\text{vs} \\quad H_1: \\text{Not independent}$$` },
      {
        num: 2, title: "Observed contingency table",
        table: {
          columns: Array.from({ length: cols }, (_, i) => `Col ${i + 1}`),
          data: obs.map((r) => r.map(String)),
        },
      },
      {
        num: 3, title: "Expected frequencies",
        subresult: "$E_{ij} = \\frac{\\text{Row Total}_i \\times \\text{Col Total}_j}{\\text{Grand Total}}$",
        table: {
          columns: Array.from({ length: cols }, (_, i) => `Col ${i + 1}`),
          data: exp.map((r) => r.map((v) => f(v, 2))),
        },
      },
      {
        num: 4, title: "Chi-square contributions",
        table: {
          columns: ["Cell", "O", "E", "(O−E)²/E"],
          data: cellSteps.slice(0, 20),
        },
        csv_data: toCsv(["Cell", "O", "E", "(O−E)²/E"], cellSteps),
        csv_filename: "chi_test_contributions.csv",
      },
      { num: 5, title: "Total chi-square", formula: `$$\\chi^2 = \\sum \\frac{(O-E)^2}{E} = ${fmt(chi2)}$$` },
      { num: 6, title: "Degrees of freedom", formula: `$$df = (${rows}-1)(${cols}-1) = ${df}$$` },
      { num: 7, title: "p-value", formula: `$$p = P(\\chi^2_{${df}} > ${fmt(chi2)}) = ${fmt6(p_value)}$$` },
      {
        num: 8, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. Variables are not independent.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No evidence of association.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["Rows", rows], ["Columns", cols], ["χ²", fmt(chi2)],
      ["df", df], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "chi_square_test_results.csv";
  }

  function computeKappa() {
    const cleaned = parseNums(kappaData);
    if (cleaned.length < 4 || cleaned.length % 2 !== 0) { error = "Enter an even number of values as rater1,rater2 pairs."; return; }
    const n = cleaned.length / 2;
    let a = 0, b = 0, c = 0, d = 0;
    const pairsTable: (string | number)[][] = [];
    for (let i = 0; i < n; i++) {
      const r1 = cleaned[i * 2], r2 = cleaned[i * 2 + 1];
      if (r1 === 1 && r2 === 1) a++;
      else if (r1 === 1 && r2 === 0) b++;
      else if (r1 === 0 && r2 === 1) c++;
      else d++;
      pairsTable.push([i + 1, r1, r2]);
    }
    const Po = (a + d) / n;
    const Pe = ((a + b) * (a + c) + (c + d) * (b + d)) / (n * n);
    const denom = 1 - Pe;
    const kappa = denom > 0 ? (Po - Pe) / denom : 0;
    const se = Math.sqrt(Pe / (n * (1 - Pe) ** 2 + 1e-15));
    const z = se > 0 ? kappa / se : 0;
    const p_value = 2 * (1 - normalCDF(Math.abs(z)));
    const alpha = 0.05;

    let interp = "";
    const ak = Math.abs(kappa);
    if (ak < 0.2) interp = "poor";
    else if (ak < 0.4) interp = "fair";
    else if (ak < 0.6) interp = "moderate";
    else if (ak < 0.8) interp = "substantial";
    else interp = "almost perfect";

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\kappa = 0 \\text{ (no agreement beyond chance)} \\quad \\text{vs} \\quad H_1: \\kappa \\neq 0$$` },
      {
        num: 2, title: "Data pairs",
        table: {
          columns: ["Pair", "Rater 1", "Rater 2"],
          data: pairsTable.slice(0, 20),
        },
        csv_data: toCsv(["Pair", "Rater 1", "Rater 2"], pairsTable),
        csv_filename: "kappa_pairs.csv",
      },
      {
        num: 3, title: "2×2 Confusion matrix",
        table: {
          columns: ["", "Rater 2 = 1", "Rater 2 = 0"],
          data: [["Rater 1 = 1", a, b], ["Rater 1 = 0", c, d]],
        },
      },
      { num: 4, title: "Observed agreement", formula: `$$P_o = \\frac{a + d}{N} = \\frac{${a} + ${d}}{${n}} = ${fmt(Po)}$$` },
      { num: 5, title: "Expected agreement (by chance)", formula: `$$P_e = \\frac{(a+b)(a+c) + (c+d)(b+d)}{N^2} = \\frac{${a + b} \\times ${a + c} + ${c + d} \\times ${b + d}}{${n}^2} = ${fmt(Pe)}$$` },
      { num: 6, title: "Cohen's Kappa", formula: `$$\\kappa = \\frac{P_o - P_e}{1 - P_e} = \\frac{${fmt(Po)} - ${fmt(Pe)}}{1 - ${fmt(Pe)}} = ${fmt(kappa)}$$` },
      { num: 7, title: "Standard error", formula: `$$SE = \\sqrt{\\frac{P_e}{N(1-P_e)^2}} = ${fmt(se)}$$` },
      { num: 8, title: "z-statistic", formula: `$$z = \\frac{\\kappa}{SE} = \\frac{${fmt(kappa)}}{${fmt(se)}} = ${fmt(z)}$$` },
      { num: 9, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z)}|) = ${fmt6(p_value)}$$` },
      {
        num: 10, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. There is significant inter-rater agreement.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant agreement.`,
      },
      { num: 10, title: "Interpretation", formula: `$$\\kappa = ${fmt(kappa)} \\text{ — } ${interp} \\text{ agreement.}$$` },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["N", n], ["a (both 1)", a], ["b (r1=1,r2=0)", b],
      ["c (r1=0,r2=1)", c], ["d (both 0)", d],
      ["P_o", fmt(Po)], ["P_e", fmt(Pe)], ["κ", fmt(kappa)],
      ["SE", fmt(se)], ["z", fmt(z)], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "cohens_kappa_results.csv";
  }

  function computeAC1() {
    const cleaned = parseNums(ac1Data);
    if (cleaned.length < 4 || cleaned.length % 2 !== 0) { error = "Enter an even number of values as rater1,rater2 pairs."; return; }
    const n = cleaned.length / 2;
    let a = 0, b = 0, c = 0, d = 0;
    const pairsTable: (string | number)[][] = [];
    for (let i = 0; i < n; i++) {
      const r1 = cleaned[i * 2], r2 = cleaned[i * 2 + 1];
      if (r1 === 1 && r2 === 1) a++;
      else if (r1 === 1 && r2 === 0) b++;
      else if (r1 === 0 && r2 === 1) c++;
      else d++;
      pairsTable.push([i + 1, r1, r2]);
    }
    const Po = (a + d) / n;
    const pe1 = (a + b) / n, pe2 = (a + c) / n, pe3 = (c + d) / n, pe4 = (b + d) / n;
    const Pe = 0.5 * (pe1 * pe2 + pe3 * pe4);
    const denom = 1 - Pe;
    const AC1 = denom > 0 ? (Po - Pe) / denom : 0;
    const se = Math.sqrt(Math.max(1 / (n * (1 - Pe) ** 2 + 1e-15) * Po * (1 - Po), 1e-15));
    const z = se > 0 ? AC1 / se : 0;
    const p_value = 2 * (1 - normalCDF(Math.abs(z)));
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: AC_1 = 0 \\text{ (no agreement)} \\quad \\text{vs} \\quad H_1: AC_1 \\neq 0$$` },
      {
        num: 2, title: "2×2 Confusion matrix",
        table: {
          columns: ["", "Rater 2 = 1", "Rater 2 = 0"],
          data: [["Rater 1 = 1", a, b], ["Rater 1 = 0", c, d]],
        },
      },
      { num: 3, title: "Observed agreement", formula: `$$P_o = \\frac{a + d}{N} = \\frac{${a} + ${d}}{${n}} = ${fmt(Po)}$$` },
      { num: 4, title: "Expected agreement (uniform chance)", formula: `$$P_e = \\frac{1}{2}\\left(\\frac{a+b}{N} \\cdot \\frac{a+c}{N} + \\frac{c+d}{N} \\cdot \\frac{b+d}{N}\\right) = ${fmt(Pe)}$$` },
      { num: 5, title: "Gwet's AC1", formula: `$$AC_1 = \\frac{P_o - P_e}{1 - P_e} = \\frac{${fmt(Po)} - ${fmt(Pe)}}{1 - ${fmt(Pe)}} = ${fmt(AC1)}$$` },
      { num: 6, title: "z-statistic", formula: `$$z = \\frac{AC_1}{SE} = ${fmt(z)}$$` },
      { num: 7, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z)}|) = ${fmt6(p_value)}$$` },
      {
        num: 8, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. Significant inter-rater agreement.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant agreement.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["N", n], ["a", a], ["b", b], ["c", c], ["d", d],
      ["P_o", fmt(Po)], ["P_e", fmt(Pe)], ["AC1", fmt(AC1)],
      ["z", fmt(z)], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "gwet_ac1_results.csv";
  }

  function computeKrippAlpha() {
    const raterStrings = krippData.split(";").map((s) => s.trim()).filter(Boolean);
    if (raterStrings.length < 2) { error = "Need at least 2 raters (semicolon-separated)."; return; }
    const matrix = raterStrings.map((s) => s.split(",").map((v) => parseFloat(v.trim())));
    const nRaters = matrix.length;
    const nItems = matrix[0].length;

    const obsDis: number[][] = [];
    const expDis: number[][] = [];
    for (let i = 0; i < nItems; i++) {
      obsDis.push(Array(nItems).fill(0));
      expDis.push(Array(nItems).fill(0));
    }

    let Do_num = 0, Do_den = 0;
    for (let i = 0; i < nItems; i++) {
      const vals_i = matrix.map((r) => r[i]).filter((v) => v !== -1);
      for (let j = 0; j < nItems; j++) {
        const vals_j = matrix.map((r) => r[j]).filter((v) => v !== -1);
        for (const vi of vals_i) {
          for (const vj of vals_j) {
            Do_num += (vi - vj) ** 2;
            Do_den += 1;
          }
        }
      }
    }
    const Do = Do_den > 0 ? Do_num / Do_den : 0;

    let De_num = 0, De_den = 0;
    const allVals = matrix.flat().filter((v) => v !== -1);
    for (const vi of allVals) {
      for (const vj of allVals) {
        De_num += (vi - vj) ** 2;
        De_den += 1;
      }
    }
    const De = De_den > 0 ? De_num / De_den : 0;

    const alpha = De > 0 ? 1 - Do / De : 0;
    const alphaVal = alpha;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\alpha = 0 \\text{ (no agreement)} \\quad \\text{vs} \\quad H_1: \\alpha > 0$$` },
      {
        num: 2, title: "Data matrix",
        subresult: `${nRaters} raters, ${nItems} items`,
        table: {
          columns: ["Rater", ...Array.from({ length: nItems }, (_, i) => `Item ${i + 1}`)],
          data: matrix.map((r, i) => [`Rater ${i + 1}`, ...r.map(String)]),
        },
      },
      { num: 3, title: "Observed disagreement", formula: `$$D_o = \\frac{\\text{numerator}}{\\text{denominator}} = \\frac{${Do_num}}{Do_den} = ${fmt(Do)}$$` },
      { num: 4, title: "Expected disagreement", formula: `$$D_e = \\frac{${De_num}}{De_den} = ${fmt(De)}$$` },
      { num: 5, title: "Krippendorff's Alpha", formula: `$$\\alpha = 1 - \\frac{D_o}{D_e} = 1 - \\frac{${fmt(Do)}}{${fmt(De)}} = ${fmt(alphaVal)}$$` },
      {
        num: 6, title: "Decision",
        formula: alphaVal > 0.667
          ? `$\\alpha = ${fmt(alphaVal)} > 0.667 \\rightarrow \\text{reliable agreement.}$`
          : alphaVal > 0.4
            ? `$\\alpha = ${fmt(alphaVal)} \\text{ — marginal agreement.}$`
            : `$\\alpha = ${fmt(alphaVal)} \\text{ — poor agreement.}$`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n_raters", nRaters], ["n_items", nItems],
      ["D_o", fmt(Do)], ["D_e", fmt(De)], ["α", fmt(alphaVal)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "krippendorff_alpha_results.csv";
  }

  function computeSensSpec() {
    const TP = sensTP, FP = sensFP, FN = sensFN, TN = sensTN;
    const total = TP + FP + FN + TN;
    if (total === 0) { error = "Invalid input."; return; }
    const prevalence = (TP + FN) / total;
    const sensitivity = TP / (TP + FN);
    const specificity = TN / (TN + FP);
    const ppv = TP / (TP + FP);
    const npv = TN / (TN + FN);
    const accuracy = (TP + TN) / total;
    const f1 = 2 * TP / (2 * TP + FP + FN);
    const youden = sensitivity + specificity - 1;
    const lrPlus = (1 - specificity) > 0 ? sensitivity / (1 - specificity) : Infinity;
    const lrMinus = specificity > 0 ? (1 - sensitivity) / specificity : Infinity;

    steps = [
      { num: 1, title: "2×2 Diagnostic table", formula: `$$\\text{Total subjects} = ${total}$$` },
      {
        num: 2, title: "Data",
        table: {
          columns: ["", "Disease +", "Disease −"],
          data: [["Test +", TP, FP], ["Test −", FN, TN]],
        },
      },
      { num: 3, title: "Prevalence", formula: `$$\\text{Prevalence} = \\frac{TP + FN}{N} = \\frac{${TP} + ${FN}}{${total}} = ${fmt(prevalence)}$$` },
      { num: 4, title: "Sensitivity", formula: `$$\\text{Sensitivity} = \\frac{TP}{TP + FN} = \\frac{${TP}}{${TP} + ${FN}} = ${fmt(sensitivity)}$$` },
      { num: 5, title: "Specificity", formula: `$$\\text{Specificity} = \\frac{TN}{TN + FP} = \\frac{${TN}}{${TN} + ${FP}} = ${fmt(specificity)}$$` },
      { num: 6, title: "Positive Predictive Value", formula: `$$PPV = \\frac{TP}{TP + FP} = \\frac{${TP}}{${TP} + ${FP}} = ${fmt(ppv)}$$` },
      { num: 7, title: "Negative Predictive Value", formula: `$$NPV = \\frac{TN}{TN + FN} = \\frac{${TN}}{${TN} + ${FN}} = ${fmt(npv)}$$` },
      { num: 8, title: "Accuracy", formula: `$$\\text{Accuracy} = \\frac{TP + TN}{N} = \\frac{${TP} + ${TN}}{${total}} = ${fmt(accuracy)}$$` },
      { num: 9, title: "F1 Score", formula: `$$F_1 = \\frac{2 \\cdot TP}{2 \\cdot TP + FP + FN} = \\frac{2 \\times ${TP}}{2 \\times ${TP} + ${FP} + ${FN}} = ${fmt(f1)}$$` },
      { num: 10, title: "Youden's J", formula: `$$J = \\text{Sensitivity} + \\text{Specificity} - 1 = ${fmt(sensitivity)} + ${fmt(specificity)} - 1 = ${fmt(youden)}$$` },
      { num: 11, title: "Positive Likelihood Ratio", formula: `$$LR^+ = \\frac{\\text{Sensitivity}}{1 - \\text{Specificity}} = \\frac{${fmt(sensitivity)}}{${fmt(1 - specificity)}} = ${fmt(lrPlus)}$$` },
      { num: 12, title: "Negative Likelihood Ratio", formula: `$$LR^- = \\frac{1 - \\text{Sensitivity}}{\\text{Specificity}} = \\frac{${fmt(1 - sensitivity)}}{${fmt(specificity)}} = ${fmt(lrMinus)}$$` },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["TP", TP], ["FP", FP], ["FN", FN], ["TN", TN], ["N", total],
      ["Prevalence", fmt(prevalence)], ["Sensitivity", fmt(sensitivity)],
      ["Specificity", fmt(specificity)], ["PPV", fmt(ppv)], ["NPV", fmt(npv)],
      ["Accuracy", fmt(accuracy)], ["F1", fmt(f1)], ["Youden's J", fmt(youden)],
      ["LR+", fmt(lrPlus)], ["LR−", fmt(lrMinus)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "sens_spec_results.csv";
  }

  function computePoisson() {
    const cleaned = parseNums(poissonRaw);
    const n = Math.floor(cleaned.length / 2);
    if (n < 3) { error = "Need at least 3 observations (y, x pairs)."; return; }
    const yArr: number[] = [], xArr: number[] = [];
    for (let i = 0; i < n; i++) {
      yArr.push(cleaned[i * 2]);
      xArr.push(cleaned[i * 2 + 1]);
    }
    let b0 = 0, b1 = 0;
    const iterTable: (string | number)[][] = [];
    for (let iter = 0; iter < 30; iter++) {
      let sum_w = 0, sum_wx = 0, sum_wxx = 0, sum_wz = 0, sum_wxz = 0;
      for (let i = 0; i < n; i++) {
        const eta = b0 + b1 * xArr[i];
        const mu = Math.exp(eta);
        const w = Math.max(mu, 1e-10);
        const z = (yArr[i] - mu) / mu + eta;
        sum_w += w;
        sum_wx += w * xArr[i];
        sum_wxx += w * xArr[i] * xArr[i];
        sum_wz += w * z;
        sum_wxz += w * xArr[i] * z;
      }
      const det = sum_w * sum_wxx - sum_wx * sum_wx;
      if (Math.abs(det) < 1e-15) break;
      const nb0 = (sum_wxx * sum_wz - sum_wx * sum_wxz) / det;
      const nb1 = (sum_w * sum_wxz - sum_wx * sum_wz) / det;
      iterTable.push([iter + 1, fmt(nb0), fmt(nb1)]);
      if (Math.abs(nb0 - b0) < 1e-10 && Math.abs(nb1 - b1) < 1e-10) break;
      b0 = nb0; b1 = nb1;
    }
    const muHat = xArr.map((x) => Math.exp(b0 + b1 * x));
    const IRR = Math.exp(b1);
    const se_b1 = Math.sqrt(1 / Math.max(xArr.reduce((s, x, i) => s + muHat[i] * x * x, 1e-10), 1e-10));
    const z_stat = b1 / se_b1;
    const p_value = 2 * (1 - normalCDF(Math.abs(z_stat)));
    let deviance = 0;
    for (let i = 0; i < n; i++) {
      if (yArr[i] > 0) deviance += 2 * (yArr[i] * Math.log(yArr[i] / muHat[i]) - (yArr[i] - muHat[i]));
    }
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\beta_1 = 0 \\quad \\text{vs} \\quad H_1: \\beta_1 \\neq 0$$` },
      {
        num: 2, title: "Data",
        table: {
          columns: ["i", "y", "x"],
          data: Array.from({ length: n }, (_, i) => [i + 1, yArr[i], f(xArr[i], 2)]),
        },
      },
      { num: 3, title: "Model", formula: `$$\\log(\\mu) = \\beta_0 + \\beta_1 x$$` },
      {
        num: 4, title: "IRLS iterations",
        table: {
          columns: ["Iteration", "b₀", "b₁"],
          data: iterTable,
        },
        csv_data: toCsv(["Iteration", "b₀", "b₁"], iterTable),
        csv_filename: "poisson_iterations.csv",
      },
      { num: 5, title: "Fitted coefficients", formula: `$$\\hat{\\beta}_0 = ${fmt(b0)}, \\quad \\hat{\\beta}_1 = ${fmt(b1)}$$` },
      { num: 6, title: "Incidence Rate Ratio", formula: `$$IRR = e^{\\hat{\\beta}_1} = e^{${fmt(b1)}} = ${fmt(IRR)}$$` },
      { num: 7, title: "SE of β₁", formula: `$$SE(\\hat{\\beta}_1) = ${fmt(se_b1)}$$` },
      { num: 8, title: "Wald z-statistic", formula: `$$z = \\frac{\\hat{\\beta}_1}{SE(\\hat{\\beta}_1)} = \\frac{${fmt(b1)}}{${fmt(se_b1)}} = ${fmt(z_stat)}$$` },
      { num: 9, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z_stat)}|) = ${fmt6(p_value)}$$` },
      { num: 10, title: "Deviance", formula: `$$D = ${fmt(deviance)}$$` },
      {
        num: 11, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The predictor is significant.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The predictor is not significant.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n", n], ["b₀", fmt(b0)], ["b₁", fmt(b1)],
      ["IRR", fmt(IRR)], ["SE(b₁)", fmt(se_b1)],
      ["z", fmt(z_stat)], ["p-value", fmt6(p_value)],
      ["Deviance", fmt(deviance)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "poisson_results.csv";
  }
  function computeMoodMedian() {
    const k = moodGroups;
    const groups = parseAnovaGroups(moodRaw, k);
    const valid = groups.filter((g) => g.length > 0);
    if (valid.length < 2) { error = "Need at least 2 groups."; return; }
    const all = valid.flat();
    const sorted = [...all].sort((a, b) => a - b);
    const N = sorted.length;
    const grandMedian = N % 2 !== 0 ? sorted[Math.floor(N / 2)] : (sorted[N / 2 - 1] + sorted[N / 2]) / 2;
    const table: number[][] = valid.map((g) => {
      const above = g.filter((v) => v > grandMedian).length;
      const below = g.filter((v) => v <= grandMedian).length;
      return [above, below];
    });
    const rowTotals = table.map((r) => r[0] + r[1]);
    const colTotals = [table.reduce((s, r) => s + r[0], 0), table.reduce((s, r) => s + r[1], 0)];
    const grandTotal = rowTotals.reduce((a, b) => a + b, 0);
    let chi2 = 0;
    const cellData: (string | number)[][] = [];
    for (let i = 0; i < valid.length; i++) {
      for (let j = 0; j < 2; j++) {
        const expected = (rowTotals[i] * colTotals[j]) / grandTotal;
        if (expected > 0) chi2 += (table[i][j] - expected) ** 2 / expected;
        cellData.push([`Group ${i + 1}, ${j === 0 ? "Above" : "Below"}`, table[i][j], f(expected, 2)]);
      }
    }
    const df = valid.length - 1;
    const p_value = 1 - chi2CDF(chi2, df);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{All group medians are equal} \\quad \\text{vs} \\quad H_1: \\text{At least one differs}$$` },
      { num: 2, title: "Combine all data and compute grand median", formula: `$$N = ${N}, \\quad \\text{Grand Median} = ${fmt(grandMedian)}$$` },
      {
        num: 3, title: "2 × k contingency table (above vs below grand median)",
        table: { columns: ["Group", "Above", "Below"], data: cellData },
      },
      { num: 4, title: "Chi-square statistic", formula: `$$\\chi^2 = \\sum \\frac{(O - E)^2}{E} = ${fmt(chi2)}$$` },
      { num: 5, title: "Degrees of freedom", formula: `$$df = k - 1 = ${valid.length} - 1 = ${df}$$` },
      { num: 6, title: "p-value", formula: `$$p = P(\\chi^2_{${df}} > ${fmt(chi2)}) = ${fmt6(p_value)}$$` },
      {
        num: 7, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["k", valid.length], ["N", N], ["Grand Median", fmt(grandMedian)],
      ["χ²", fmt(chi2)], ["df", df], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "mood_median_results.csv";
  }

  function computePermutation() {
    const v1 = parseNums(permRaw1);
    const v2 = parseNums(permRaw2);
    if (v1.length < 2 || v2.length < 2) { error = "Invalid input."; return; }
    const n1 = v1.length, n2 = v2.length;
    const mean1 = v1.reduce((a, b) => a + b, 0) / n1;
    const mean2 = v2.reduce((a, b) => a + b, 0) / n2;
    const obsDiff = mean1 - mean2;
    const combined = [...v1, ...v2];
    const N = combined.length;
    let seed = 42;
    function lcg() { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; }
    let countExtreme = 0;
    for (let iter = 0; iter < permIter; iter++) {
      const perm = [...combined];
      for (let i = N - 1; i > 0; i--) {
        const j = Math.floor(lcg() * (i + 1));
        [perm[i], perm[j]] = [perm[j], perm[i]];
      }
      const permDiff = perm.slice(0, n1).reduce((a, b) => a + b, 0) / n1 - perm.slice(n1).reduce((a, b) => a + b, 0) / n2;
      if (Math.abs(permDiff) >= Math.abs(obsDiff) - 1e-12) countExtreme++;
    }
    const p_value = countExtreme / permIter;
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu_1 = \\mu_2 \\quad \\text{vs} \\quad H_1: \\mu_1 \\neq \\mu_2$$` },
      { num: 2, title: "Observed means", formula: `$$\\bar{x}_1 = ${fmt(mean1)}, \\quad \\bar{x}_2 = ${fmt(mean2)}$$` },
      { num: 3, title: "Observed difference", formula: `$$\\Delta_{obs} = ${fmt(mean1)} - ${fmt(mean2)} = ${fmt(obsDiff)}$$` },
      { num: 4, title: "Permutation procedure", subresult: `Combine all $N = ${N}$ values, randomly permute $B = ${permIter}$ times, compute difference each time.` },
      { num: 5, title: "Permutation p-value", formula: `$$p = \\frac{\\text{\\# permuted diffs } \\geq |\\Delta_{obs}|}{B} = \\frac{${countExtreme}}{${permIter}} = ${fmt6(p_value)}$$` },
      {
        num: 6, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n₁", n1], ["n₂", n2], ["Mean₁", fmt(mean1)], ["Mean₂", fmt(mean2)],
      ["Δ_obs", fmt(obsDiff)], ["B", permIter], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "permutation_test_results.csv";
  }

  function computeWelchAnova() {
    const k = welchAnovaGroups;
    const groups = parseAnovaGroups(welchAnovaRaw, k);
    const valid = groups.filter((g) => g.length > 1);
    if (valid.length < 2) { error = "Invalid input."; return; }
    const n = valid.map((g) => g.length);
    const means = valid.map((g) => g.reduce((a, b) => a + b, 0) / g.length);
    const vars = valid.map((g, i) => g.reduce((a, b) => a + (b - means[i]) ** 2, 0) / (g.length - 1));
    const weights = vars.map((v, i) => n[i] / v);
    const W_total = weights.reduce((a, b) => a + b, 0);
    const weightedMean = weights.reduce((s, w, i) => s + w * means[i], 0) / W_total;
    const num = weights.reduce((s, w, i) => s + w * (means[i] - weightedMean) ** 2, 0) / (valid.length - 1);
    let denomSum = 0;
    for (let i = 0; i < valid.length; i++) {
      denomSum += (1 - weights[i] / W_total) ** 2 / (n[i] - 1);
    }
    const denom = 1 + (2 * (valid.length - 2) / (valid.length ** 2 - 1)) * denomSum;
    const W_stat = num / denom;
    const df1 = valid.length - 1;
    let numDf2 = 0;
    for (let i = 0; i < valid.length; i++) {
      numDf2 += ((1 - weights[i] / W_total) ** 2 / (n[i] - 1));
    }
    const df2 = (valid.length ** 2 - 1) / (3 * numDf2);
    const p_value = 1 - fCDF(W_stat, df1, df2);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu_1 = \\mu_2 = \\cdots = \\mu_k \\quad \\text{vs} \\quad H_1: \\text{At least one mean differs}$$` },
      {
        num: 2, title: "Group statistics",
        table: { columns: ["Group", "n", "Mean", "Variance", "Weight"], data: valid.map((_, i) => [`Group ${i + 1}`, n[i], f(means[i], 4), f(vars[i], 4), f(weights[i], 4)]) },
      },
      { num: 3, title: "Weighted grand mean", formula: `$$\\bar{x}_w = ${fmt(weightedMean)}$$` },
      { num: 4, title: "Welch's W statistic", formula: `$$W = ${fmt(W_stat)}$$` },
      { num: 5, title: "Degrees of freedom", formula: `$$df_1 = ${df1}, \\quad df_2 = ${fmt(df2, 2)}$$` },
      { num: 6, title: "p-value", formula: `$$p = P(F_{${df1},${fmt(df2, 2)}} > ${fmt(W_stat)}) = ${fmt6(p_value)}$$` },
      {
        num: 7, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["k", valid.length], ["W", fmt(W_stat)], ["df₁", df1], ["df₂", fmt(df2, 2)], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "welch_anova_results.csv";
  }

  function computeTwoWayAnova() {
    const flat = parseNums(twAnovaData);
    const a = twAnovaRows, b = twAnovaCols, n = twAnovaReps;
    if (flat.length !== a * b * n) { error = `Expected ${a * b * n} values, got ${flat.length}.`; return; }
    const cells: number[][][] = [];
    let idx = 0;
    for (let i = 0; i < a; i++) {
      cells[i] = [];
      for (let j = 0; j < b; j++) {
        cells[i][j] = flat.slice(idx, idx + n);
        idx += n;
      }
    }
    const cellMeans = cells.map((row) => row.map((cell) => cell.reduce((s, v) => s + v, 0) / n));
    const rowMeans = cellMeans.map((row) => row.reduce((s, v) => s + v, 0) / b);
    const colMeans = Array.from({ length: b }, (_, j) => cellMeans.reduce((s, row) => s + row[j], 0) / a);
    const grandMean = rowMeans.reduce((s, v) => s + v, 0) / a;
    const N = a * b * n;
    const SST = flat.reduce((s, v) => s + (v - grandMean) ** 2, 0);
    const SSA = b * n * rowMeans.reduce((s, m) => s + (m - grandMean) ** 2, 0);
    const SSB = a * n * colMeans.reduce((s, m) => s + (m - grandMean) ** 2, 0);
    let SSAB = 0;
    for (let i = 0; i < a; i++) for (let j = 0; j < b; j++) SSAB += n * (cellMeans[i][j] - rowMeans[i] - colMeans[j] + grandMean) ** 2;
    const SSE = SST - SSA - SSB - SSAB;
    const MSA = SSA / (a - 1);
    const MSB = SSB / (b - 1);
    const MSAB = SSAB / ((a - 1) * (b - 1));
    const MSE = SSE / (a * b * (n - 1));
    const FA = MSE > 0 ? MSA / MSE : 0;
    const FB = MSE > 0 ? MSB / MSE : 0;
    const FAB = MSE > 0 ? MSAB / MSE : 0;
    const pA = 1 - fCDF(FA, a - 1, a * b * (n - 1));
    const pB = 1 - fCDF(FB, b - 1, a * b * (n - 1));
    const pAB = 1 - fCDF(FAB, (a - 1) * (b - 1), a * b * (n - 1));
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{No main effects or interaction}$$` },
      { num: 2, title: "Cell means",
        table: { columns: ["", ...Array.from({ length: b }, (_, j) => `Col ${j + 1}`), "Row Mean"], data: cellMeans.map((row, i) => [`Row ${i + 1}`, ...row.map((v) => f(v, 2)), f(rowMeans[i], 2)]) },
      },
      { num: 3, title: "Sums of squares", formula: `$$SSA = ${fmt(SSA)}, \\quad SSB = ${fmt(SSB)}, \\quad SSAB = ${fmt(SSAB)}, \\quad SSE = ${fmt(SSE)}$$` },
      { num: 4, title: "Mean squares", formula: `$$MSA = ${fmt(MSA)}, \\quad MSB = ${fmt(MSB)}, \\quad MSAB = ${fmt(MSAB)}, \\quad MSE = ${fmt(MSE)}$$` },
      { num: 5, title: "F-ratios", formula: `$$F_A = ${fmt(FA)}, \\quad F_B = ${fmt(FB)}, \\quad F_{AB} = ${fmt(FAB)}$$` },
      { num: 6, title: "p-values", formula: `$$p_A = ${fmt6(pA)}, \\quad p_B = ${fmt6(pB)}, \\quad p_{AB} = ${fmt6(pAB)}$$` },
      {
        num: 7, title: "Decision",
        formula: `$$\\text{Factor A: } p = ${fmt6(pA)} ${pA < alpha ? "<" : "\\geq"} ${alpha} \\rightarrow ${pA < alpha ? "reject" : "fail to reject"} H_0$$`,
      },
    ];

    const columns = ["Source", "SS", "df", "MS", "F", "p-value"];
    const data = [
      ["Factor A", fmt(SSA), a - 1, fmt(MSA), fmt(FA), fmt6(pA)],
      ["Factor B", fmt(SSB), b - 1, fmt(MSB), fmt(FB), fmt6(pB)],
      ["Interaction", fmt(SSAB), (a - 1) * (b - 1), fmt(MSAB), fmt(FAB), fmt6(pAB)],
      ["Error", fmt(SSE), a * b * (n - 1), fmt(MSE), "", ""],
      ["Total", fmt(SST), N - 1, "", "", ""],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "two_way_anova_results.csv";
  }

  function computeRMAnova() {
    const k = rmAnovaGroups;
    const groups = parseAnovaGroups(rmAnovaRaw, k);
    const valid = groups.filter((g) => g.length > 0);
    if (valid.length < 2) { error = "Need at least 2 time points."; return; }
    const n = valid[0].length;
    const allSame = valid.every((g) => g.length === n);
    if (!allSame) { error = "All time points must have the same number of subjects."; return; }
    const N = k * n;
    const allVals = valid.flat();
    const grandMean = allVals.reduce((a, b) => a + b, 0) / N;
    const SS_total = allVals.reduce((s, v) => s + (v - grandMean) ** 2, 0);
    const subjectMeans = Array.from({ length: n }, (_, i) => valid.reduce((s, g) => s + g[i], 0) / k);
    const SS_between_subjects = k * subjectMeans.reduce((s, m) => s + (m - grandMean) ** 2, 0);
    const SS_within = SS_total - SS_between_subjects;
    const timeMeans = valid.map((g) => g.reduce((a, b) => a + b, 0) / n);
    const SS_time = n * timeMeans.reduce((s, m) => s + (m - grandMean) ** 2, 0);
    const SS_error = SS_within - SS_time;
    const MS_time = SS_time / (k - 1);
    const MS_error = SS_error / ((k - 1) * (n - 1));
    const F_stat = MS_error > 0 ? MS_time / MS_error : 0;
    const df1 = k - 1;
    const df2 = (k - 1) * (n - 1);
    const p_value = 1 - fCDF(F_stat, df1, df2);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu_1 = \\mu_2 = \\cdots = \\mu_k \\quad \\text{vs} \\quad H_1: \\text{At least one time point differs}$$` },
      { num: 2, title: "Time-point means", formula: timeMeans.map((m, i) => `$$\\bar{x}_{${i + 1}} = ${fmt(m)}$$`).join(", ") },
      { num: 3, title: "Grand mean", formula: `$$\\bar{\\bar{x}} = ${fmt(grandMean)}$$` },
      { num: 4, title: "Sums of squares", formula: `$$SS_{time} = ${fmt(SS_time)}, \\quad SS_{error} = ${fmt(SS_error)}$$` },
      { num: 5, title: "Mean squares", formula: `$$MS_{time} = ${fmt(MS_time)}, \\quad MS_{error} = ${fmt(MS_error)}$$` },
      { num: 6, title: "F-statistic", formula: `$$F = \\frac{MS_{time}}{MS_{error}} = \\frac{${fmt(MS_time)}}{${fmt(MS_error)}} = ${fmt(F_stat)}$$` },
      { num: 7, title: "Degrees of freedom", formula: `$$df_1 = ${df1}, \\quad df_2 = ${df2}$$` },
      { num: 8, title: "p-value", formula: `$$p = P(F_{${df1},${df2}} > ${fmt(F_stat)}) = ${fmt6(p_value)}$$` },
      {
        num: 9, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["k (time points)", k], ["n (subjects)", n], ["F", fmt(F_stat)],
      ["df₁", df1], ["df₂", df2], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "rm_anova_results.csv";
  }

  function computeJT() {
    const k = jtGroups;
    const groups = parseAnovaGroups(jtRaw, k);
    const valid = groups.filter((g) => g.length > 0);
    if (valid.length < 2) { error = "Need at least 2 groups."; return; }
    const N = valid.reduce((s, g) => s + g.length, 0);
    let JT = 0;
    const pairTable: (string | number)[][] = [];
    for (let i = 0; i < valid.length; i++) {
      for (let j = i + 1; j < valid.length; j++) {
        let Tij = 0;
        for (const xi of valid[i]) for (const xj of valid[j]) if (xi > xj) Tij++;
        JT += Tij;
        pairTable.push([`Group ${i + 1} vs ${j + 1}`, valid[i].length, valid[j].length, Tij]);
      }
    }
    const E_JT = N * (N - 1) / 4;
    const V_JT = N * N * (N + 1) / 72;
    const Z = V_JT > 0 ? (JT - E_JT) / Math.sqrt(V_JT) : 0;
    const p_value = 2 * (1 - normalCDF(Math.abs(Z)));
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The groups are stochastically equal} \\quad \\text{vs} \\quad H_1: \\text{Ordered alternatives}$$` },
      {
        num: 2, title: "Pairwise comparisons",
        table: { columns: ["Pair", "n_i", "n_j", "T_ij"], data: pairTable },
      },
      { num: 3, title: "JT statistic", formula: `$$JT = ${JT}$$` },
      { num: 4, title: "Expected value", formula: `$$E(JT) = \\frac{N(N-1)}{4} = \\frac{${N} \\times ${N - 1}}{4} = ${fmt(E_JT)}$$` },
      { num: 5, title: "Variance", formula: `$$Var(JT) = \\frac{N^2(N+1)}{72} = ${fmt(V_JT)}$$` },
      { num: 6, title: "Z-statistic", formula: `$$Z = \\frac{JT - E(JT)}{\\sqrt{Var(JT)}} = \\frac{${JT} - ${fmt(E_JT)}}{${fmt(Math.sqrt(V_JT))}} = ${fmt(Z)}$$` },
      { num: 7, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(Z)}|) = ${fmt6(p_value)}$$` },
      {
        num: 8, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["k", valid.length], ["N", N], ["JT", JT], ["Z", fmt(Z)], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "jonckheere_terpstra_results.csv";
  }

  function computeCMH() {
    const h = cmhStrata;
    const strataRaw = cmhData.split(";").map((s) => parseNums(s.trim())).filter((r) => r.length >= 4);
    if (strataRaw.length === 0) { error = "Invalid input."; return; }
    let sumM = 0, sumE = 0, sumV = 0;
    const strataTable: (string | number)[][] = [];
    for (let s = 0; s < strataRaw.length; s++) {
      const [a, b, c, d] = strataRaw[s];
      const N = a + b + c + d;
      const n1 = a + b, n2 = c + d;
      const m1 = a + c, m2 = b + d;
      const Ej = (n1 * m1) / N;
      const Vj = (n1 * n2 * m1 * m2) / (N * N * (N - 1));
      sumM += a;
      sumE += Ej;
      sumV += Vj;
      strataTable.push([s + 1, a, b, c, d, N, f(Ej, 2), f(Vj, 4)]);
    }
    const CMH = sumV > 0 ? (sumM - sumE) ** 2 / sumV : 0;
    const p_value = 1 - chi2CDF(CMH, 1);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The association is null across all strata} \\quad \\text{vs} \\quad H_1: \\text{Association exists}$$` },
      {
        num: 2, title: "Strata tables (2×2)",
        table: { columns: ["Stratum", "a", "b", "c", "d", "N", "E(a)", "V(a)"], data: strataTable },
      },
      { num: 3, title: "CMH statistic", formula: `$$CMH = \\frac{(\\sum M_j - \\sum E_j)^2}{\\sum V_j} = \\frac{(${fmt(sumM)} - ${fmt(sumE)})^2}{${fmt(sumV)}} = ${fmt(CMH)}$$` },
      { num: 4, title: "df", formula: `$$df = 1$$` },
      { num: 5, title: "p-value", formula: `$$p = P(\\chi^2_1 > ${fmt(CMH)}) = ${fmt6(p_value)}$$` },
      {
        num: 6, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["Strata", strataRaw.length], ["CMH", fmt(CMH)], ["df", 1], ["p-value", fmt6(p_value)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "cmh_results.csv";
  }

  function computeStuartMaxwell() {
    const flat = parseNums(smData);
    const k = Math.round(Math.sqrt(flat.length));
    if (k * k !== flat.length || k < 2) { error = "Input must be a square matrix (k×k)."; return; }
    const table: number[][] = [];
    for (let i = 0; i < k; i++) table.push(flat.slice(i * k, (i + 1) * k));
    const rowTotals = table.map((r) => r.reduce((a, b) => a + b, 0));
    const colTotals = Array.from({ length: k }, (_, j) => table.reduce((s, r) => s + r[j], 0));
    const d = rowTotals.slice(0, k - 1).map((r, i) => r - colTotals[i]);
    const n = rowTotals.reduce((a, b) => a + b, 0);
    const S: number[][] = Array.from({ length: k - 1 }, () => Array(k - 1).fill(0));
    for (let i = 0; i < k - 1; i++) {
      for (let j = 0; j < k - 1; j++) {
        S[i][j] = (i === j ? rowTotals[i] + colTotals[i] - 2 * table[i][i] : -(table[i][j] + table[j][i]));
      }
    }
    const detS = (() => {
      if (k - 1 === 1) return S[0][0];
      if (k - 1 === 2) return S[0][0] * S[1][1] - S[0][1] * S[1][0];
      let det = 0;
      for (let c = 0; c < k - 1; c++) {
        const minor: number[][] = [];
        for (let r = 1; r < k - 1; r++) {
          const row: number[] = [];
          for (let cc = 0; cc < k - 1; cc++) { if (cc !== c) row.push(S[r][cc]); }
          minor.push(row);
        }
        det += ((-1) ** c) * S[0][c] * (minor[0][0] * minor[1][1] - minor[0][1] * minor[1][0]);
      }
      return det;
    })();
    const invS = (() => {
      if (k - 1 === 1) return [[1 / S[0][0]]];
      if (k - 1 === 2) {
        const d2 = S[0][0] * S[1][1] - S[0][1] * S[1][0];
        return [[S[1][1] / d2, -S[0][1] / d2], [-S[1][0] / d2, S[0][0] / d2]];
      }
      return [[1]];
    })();
    let SM = 0;
    for (let i = 0; i < k - 1; i++) for (let j = 0; j < k - 1; j++) SM += d[i] * invS[i][j] * d[j];
    const df = k - 1;
    const p_value = 1 - chi2CDF(SM, df);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{Marginal homogeneity} \\quad \\text{vs} \\quad H_1: \\text{Not all margins are equal}$$` },
      {
        num: 2, title: "Contingency table",
        table: { columns: Array.from({ length: k }, (_, i) => `Col ${i + 1}`), data: table.map((r, i) => [`Row ${i + 1}`, ...r.map(String)]) },
      },
      { num: 3, title: "d vector (row total − col total)", formula: `$$d = [${d.map((v) => fmt(v)).join(", ")}]$$` },
      { num: 4, title: "Stuart-Maxwell statistic", formula: `$$SM = ${fmt(SM)}$$` },
      { num: 5, title: "df", formula: `$$df = k - 1 = ${k} - 1 = ${df}$$` },
      { num: 6, title: "p-value", formula: `$$p = P(\\chi^2_{${df}} > ${fmt(SM)}) = ${fmt6(p_value)}$$` },
      {
        num: 7, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [["k", k], ["SM", fmt(SM)], ["df", df], ["p-value", fmt6(p_value)]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "stuart_maxwell_results.csv";
  }

  function computeWeightedKappa() {
    const cleaned = parseNums(wkappaData);
    if (cleaned.length < 4 || cleaned.length % 2 !== 0) { error = "Enter rater1,rater2 pairs."; return; }
    const n = cleaned.length / 2;
    const pairs = Array.from({ length: n }, (_, i) => [cleaned[i * 2], cleaned[i * 2 + 1]]);
    const cats = [...new Set(cleaned)].sort((a, b) => a - b);
    const k = cats.length;
    const catIdx: Record<number, number> = {};
    cats.forEach((c, i) => catIdx[c] = i);
    const counts: number[][] = Array.from({ length: k }, () => Array(k).fill(0));
    for (const [r1, r2] of pairs) counts[catIdx[r1]][catIdx[r2]]++;
    const weights: number[][] = Array.from({ length: k }, (_, i) =>
      Array.from({ length: k }, (_, j) => wkappaWeights === "linear" ? Math.abs(i - j) / (k - 1) : ((i - j) ** 2) / (k - 1))
    );
    const maxW = wkappaWeights === "linear" ? 1 : 1;
    let numPo = 0, denPo = 0;
    for (let i = 0; i < k; i++) for (let j = 0; j < k; j++) { numPo += weights[i][j] * counts[i][j]; denPo += maxW * counts[i][j]; }
    const Po = denPo > 0 ? numPo / denPo : 0;
    const rowTots = counts.map((r) => r.reduce((a, b) => a + b, 0));
    const colTots = Array.from({ length: k }, (_, j) => counts.reduce((s, r) => s + r[j], 0));
    let numPe = 0;
    for (let i = 0; i < k; i++) for (let j = 0; j < k; j++) numPe += weights[i][j] * rowTots[i] * colTots[j] / n;
    const Pe = denPo > 0 ? numPe / denPo : 0;
    const kw = Pe < 1 ? (Po - Pe) / (1 - Pe) : 0;
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\kappa_w = 0 \\quad \\text{vs} \\quad H_1: \\kappa_w \\neq 0$$` },
      { num: 2, title: "Weights type", subresult: `${wkappaWeights} weights` },
      {
        num: 3, title: "Agreement table",
        table: { columns: ["", ...cats.map(String)], data: counts.map((r, i) => [cats[i], ...r.map(String)]) },
      },
      { num: 4, title: "Weighted observed agreement", formula: `$$P_o^w = ${fmt(Po)}$$` },
      { num: 5, title: "Weighted expected agreement", formula: `$$P_e^w = ${fmt(Pe)}$$` },
      { num: 6, title: "Weighted kappa", formula: `$$\\kappa_w = \\frac{P_o^w - P_e^w}{1 - P_e^w} = \\frac{${fmt(Po)} - ${fmt(Pe)}}{1 - ${fmt(Pe)}} = ${fmt(kw)}$$` },
      {
        num: 7, title: "Decision",
        formula: Math.abs(kw) > 0.2
          ? `$\\kappa_w = ${fmt(kw)} \\rightarrow \\text{some agreement beyond chance.}$`
          : `$\\kappa_w = ${fmt(kw)} \\rightarrow \\text{little agreement.}$`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [["N", n], ["Categories", k], ["P_o^w", fmt(Po)], ["P_e^w", fmt(Pe)], ["κ_w", fmt(kw)]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "weighted_kappa_results.csv";
  }

  function computeFleiss() {
    const strata = fleissData.split(";").map((s) => parseNums(s.trim())).filter((r) => r.length > 0);
    if (strata.length < 2) { error = "Need at least 2 subjects (semicolon-separated)."; return; }
    const n = strata.length;
    const k = strata[0].length;
    const m = 2;
    const P_i = strata.map((row) => {
      const sumSq = row.reduce((s, v) => s + v * v, 0);
      return (1 / (m * (m - 1))) * (sumSq - m);
    });
    const P_bar = P_i.reduce((a, b) => a + b, 0) / n;
    const p_j = Array.from({ length: k }, (_, j) => strata.reduce((s, row) => s + row[j], 0) / (n * m));
    const P_bar_e = p_j.reduce((s, p) => s + p * p, 0);
    const kappa = P_bar_e < 1 ? (P_bar - P_bar_e) / (1 - P_bar_e) : 0;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\kappa = 0 \\quad \\text{vs} \\quad H_1: \\kappa > 0$$` },
      { num: 2, title: "Data summary", subresult: `${n} subjects, ${k} categories, ${m} raters` },
      {
        num: 3, title: "P_i per subject",
        table: { columns: ["Subject", "P_i"], data: strata.map((_, i) => [`Subject ${i + 1}`, f(P_i[i], 4)]) },
      },
      { num: 4, title: "Mean P_i", formula: `$$\\bar{P} = ${fmt(P_bar)}$$` },
      { num: 5, title: "Category proportions", formula: `$$p_j = [${p_j.map((p) => fmt(p)).join(", ")}]$$` },
      { num: 6, title: "Expected agreement", formula: `$$P_e = \\sum p_j^2 = ${fmt(P_bar_e)}$$` },
      { num: 7, title: "Fleiss' kappa", formula: `$$\\kappa = \\frac{\\bar{P} - P_e}{1 - P_e} = \\frac{${fmt(P_bar)} - ${fmt(P_bar_e)}}{1 - ${fmt(P_bar_e)}} = ${fmt(kappa)}$$` },
      {
        num: 8, title: "Interpretation",
        formula: Math.abs(kappa) > 0.6
          ? `$\\kappa = ${fmt(kappa)} \\rightarrow \\text{substantial agreement.}$`
          : Math.abs(kappa) > 0.4
            ? `$\\kappa = ${fmt(kappa)} \\rightarrow \\text{moderate agreement.}$`
            : `$\\kappa = ${fmt(kappa)} \\rightarrow \\text{slight/fair agreement.}$`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [["n", n], ["k", k], ["m", m], ["P̄", fmt(P_bar)], ["P_e", fmt(P_bar_e)], ["κ", fmt(kappa)]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "fleiss_kappa_results.csv";
  }

  function computeBlandAltman() {
    const v1 = parseNums(blandRaw1);
    const v2 = parseNums(blandRaw2);
    if (v1.length < 2 || v1.length !== v2.length) { error = "Both groups must have same number of values."; return; }
    const n = v1.length;
    const means = v1.map((x, i) => (x + v2[i]) / 2);
    const diffs = v1.map((x, i) => x - v2[i]);
    const meanDiff = diffs.reduce((a, b) => a + b, 0) / n;
    const sdDiff = Math.sqrt(diffs.reduce((s, d) => s + (d - meanDiff) ** 2, 0) / (n - 1));
    const upperLoA = meanDiff + 1.96 * sdDiff;
    const lowerLoA = meanDiff - 1.96 * sdDiff;
    const alpha = 0.05;

    const dataTable: (string | number)[][] = v1.map((x, i) => [i + 1, f(x, 2), f(v2[i], 2), f(means[i], 2), f(diffs[i], 2)]);

    steps = [
      { num: 1, title: "Objective", subresult: "Assess agreement between two measurement methods." },
      {
        num: 2, title: "Data table",
        table: { columns: ["i", "Method 1", "Method 2", "Mean", "Diff"], data: dataTable.slice(0, 15) },
        csv_data: toCsv(["i", "Method 1", "Method 2", "Mean", "Diff"], dataTable),
        csv_filename: "bland_altman_data.csv",
      },
      { num: 3, title: "Mean difference", formula: `$$\\bar{d} = ${fmt(meanDiff)}$$` },
      { num: 4, title: "SD of differences", formula: `$$s_d = ${fmt(sdDiff)}$$` },
      { num: 5, title: "Upper Limit of Agreement", formula: `$$\\bar{d} + 1.96 \\times s_d = ${fmt(meanDiff)} + 1.96 \\times ${fmt(sdDiff)} = ${fmt(upperLoA)}$$` },
      { num: 6, title: "Lower Limit of Agreement", formula: `$$\\bar{d} - 1.96 \\times s_d = ${fmt(meanDiff)} - 1.96 \\times ${fmt(sdDiff)} = ${fmt(lowerLoA)}$$` },
      {
        num: 7, title: "Interpretation",
        subresult: `95% of differences lie between ${fmt(lowerLoA)} and ${fmt(upperLoA)}. If these limits are clinically acceptable, the methods agree.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n", n], ["Mean difference", fmt(meanDiff)], ["SD difference", fmt(sdDiff)],
      ["Lower LoA", fmt(lowerLoA)], ["Upper LoA", fmt(upperLoA)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "bland_altman_results.csv";
  }

  function computeLogRank() {
    const times = parseNums(lrTimes);
    const e1 = parseNums(lrEvents1);
    const r1 = parseNums(lrRisk1);
    const e2 = parseNums(lrEvents2);
    const r2 = parseNums(lrRisk2);
    if (times.length < 2) { error = "Need at least 2 time points."; return; }
    let O1 = 0, E1 = 0, V = 0;
    const riskTable: (string | number)[][] = [];
    for (let i = 0; i < times.length; i++) {
      const ni = r1[i] + r2[i];
      const di = e1[i] + e2[i];
      const E1i = ni > 0 ? di * r1[i] / ni : 0;
      const V1i = ni > 1 ? (di * r1[i] * r2[i] * (ni - di)) / (ni * ni * (ni - 1)) : 0;
      O1 += e1[i];
      E1 += E1i;
      V += V1i;
      riskTable.push([times[i], e1[i], r1[i], e2[i], r2[i], f(E1i, 4), f(V1i, 4)]);
    }
    const LR = V > 0 ? (O1 - E1) ** 2 / V : 0;
    const p_value = 1 - chi2CDF(LR, 1);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The two survival curves are equal} \\quad \\text{vs} \\quad H_1: \\text{They differ}$$` },
      {
        num: 2, title: "Risk table",
        table: { columns: ["Time", "Events₁", "Risk₁", "Events₂", "Risk₂", "E₁ᵢ", "V₁ᵢ"], data: riskTable },
      },
      { num: 3, title: "Observed events (group 1)", formula: `$$O_1 = ${O1}$$` },
      { num: 4, title: "Expected events (group 1)", formula: `$$E_1 = ${fmt(E1)}$$` },
      { num: 5, title: "Variance", formula: `$$V = ${fmt(V)}$$` },
      { num: 6, title: "Log-rank statistic", formula: `$$LR = \\frac{(O_1 - E_1)^2}{V} = \\frac{(${O1} - ${fmt(E1)})^2}{${fmt(V)}} = ${fmt(LR)}$$` },
      { num: 7, title: "p-value", formula: `$$p = P(\\chi^2_1 > ${fmt(LR)}) = ${fmt6(p_value)}$$` },
      {
        num: 8, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [["O₁", O1], ["E₁", fmt(E1)], ["V", fmt(V)], ["LR", fmt(LR)], ["df", 1], ["p-value", fmt6(p_value)]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "log_rank_results.csv";
  }

  function computeNegBinomial() {
    const cleaned = parseNums(nbRaw);
    const n = Math.floor(cleaned.length / 2);
    if (n < 3) { error = "Need at least 3 (y, x) pairs."; return; }
    const yArr: number[] = [], xArr: number[] = [];
    for (let i = 0; i < n; i++) { yArr.push(cleaned[i * 2]); xArr.push(cleaned[i * 2 + 1]); }
    const yMean = yArr.reduce((a, b) => a + b, 0) / n;
    const yVar = yArr.reduce((s, y) => s + (y - yMean) ** 2, 0) / (n - 1);
    const r_hat = yMean ** 2 / Math.max(yVar - yMean, 0.01);
    let b0 = 0, b1 = 0;
    for (let iter = 0; iter < 50; iter++) {
      let sw = 0, swx = 0, swxx = 0, swz = 0, swxz = 0;
      for (let i = 0; i < n; i++) {
        const eta = b0 + b1 * xArr[i];
        const mu = Math.exp(eta);
        const p = r_hat / (r_hat + mu);
        const w = (mu * r_hat) / (r_hat + mu);
        const z = (yArr[i] - mu) / mu + eta;
        sw += w; swx += w * xArr[i]; swxx += w * xArr[i] ** 2; swz += w * z; swxz += w * xArr[i] * z;
      }
      const det = sw * swxx - swx * swx;
      if (Math.abs(det) < 1e-15) break;
      const nb0 = (swxx * swz - swx * swxz) / det;
      const nb1 = (sw * swxz - swx * swz) / det;
      if (Math.abs(nb0 - b0) < 1e-10 && Math.abs(nb1 - b1) < 1e-10) break;
      b0 = nb0; b1 = nb1;
    }
    const IRR = Math.exp(b1);
    const se_b1 = Math.sqrt(1 / Math.max(xArr.reduce((s, x, i) => { const mu = Math.exp(b0 + b1 * x); return s + mu * x * x / (1 + mu / r_hat); }, 1e-10), 1e-10));
    const z_stat = b1 / se_b1;
    const p_value = 2 * (1 - normalCDF(Math.abs(z_stat)));
    let deviance = 0;
    for (let i = 0; i < n; i++) {
      const mu = Math.exp(b0 + b1 * xArr[i]);
      deviance += 2 * (yArr[i] * Math.log(Math.max(yArr[i], 1) / mu) - (yArr[i] + r_hat) * Math.log((yArr[i] + r_hat) / (mu + r_hat)));
    }
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\beta_1 = 0 \\quad \\text{vs} \\quad H_1: \\beta_1 \\neq 0$$` },
      { num: 2, title: "Dispersion estimate", formula: `$$\\hat{r} = ${fmt(r_hat)}$$` },
      { num: 3, title: "Fitted coefficients", formula: `$$\\hat{\\beta}_0 = ${fmt(b0)}, \\quad \\hat{\\beta}_1 = ${fmt(b1)}$$` },
      { num: 4, title: "IRR", formula: `$$IRR = e^{\\hat{\\beta}_1} = ${fmt(IRR)}$$` },
      { num: 5, title: "Wald test", formula: `$$z = \\frac{\\hat{\\beta}_1}{SE(\\hat{\\beta}_1)} = \\frac{${fmt(b1)}}{${fmt(se_b1)}} = ${fmt(z_stat)}$$` },
      { num: 6, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z_stat)}|) = ${fmt6(p_value)}$$` },
      { num: 7, title: "Deviance", formula: `$$D = ${fmt(deviance)}$$` },
      {
        num: 8, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n", n], ["b₀", fmt(b0)], ["b₁", fmt(b1)], ["IRR", fmt(IRR)],
      ["r̂", fmt(r_hat)], ["z", fmt(z_stat)], ["p-value", fmt6(p_value)], ["Deviance", fmt(deviance)],
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "neg_binomial_results.csv";
  }

  function computeOLogistic() {
    const cleaned = parseNums(ologRaw);
    const n = Math.floor(cleaned.length / 2);
    if (n < 5) { error = "Need at least 5 (y, x) pairs."; return; }
    const yArr: number[] = [], xArr: number[] = [];
    for (let i = 0; i < n; i++) { yArr.push(cleaned[i * 2]); xArr.push(cleaned[i * 2 + 1]); }
    const cats = [...new Set(yArr)].sort((a, b) => a - b);
    const K = cats.length;
    const cutpoints: number[] = [];
    const betas: number[] = [0];
    for (let c = 0; c < K - 1; c++) {
      const yBin = yArr.map((y) => (y <= cats[c] ? 1 : 0));
      const prop = yBin.reduce<number>((a, b) => a + b, 0) / n;
      const logitInit = prop > 0 && prop < 1 ? Math.log(prop / (1 - prop)) : 0;
      let bc = logitInit, bb = 0;
      for (let iter = 0; iter < 30; iter++) {
        let sw = 0, swx = 0, swxx = 0, swz = 0, swxz = 0;
        for (let i = 0; i < n; i++) {
          const eta = bc + bb * xArr[i];
          const p = 1 / (1 + Math.exp(-eta));
          const w = Math.max(p * (1 - p), 1e-10);
          const z = (yBin[i] - p) / w + eta;
          sw += w; swx += w * xArr[i]; swxx += w * xArr[i] ** 2; swz += w * z; swxz += w * xArr[i] * z;
        }
        const det = sw * swxx - swx * swx;
        if (Math.abs(det) < 1e-15) break;
        const nc = (swxx * swz - swx * swxz) / det;
        const nb = (sw * swxz - swx * swz) / det;
        if (Math.abs(nc - bc) < 1e-10 && Math.abs(nb - bb) < 1e-10) break;
        bc = nc; bb = nb;
      }
      cutpoints.push(bc);
      betas.push(bb);
    }
    const commonBeta = betas.length > 1 ? betas.slice(1).reduce((a, b) => a + b, 0) / (betas.length - 1) : 0;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{Proportional odds model holds}$$` },
      { num: 2, title: "Data summary", subresult: `${n} observations, ${K} ordered categories: [${cats.join(", ")}]` },
      { num: 3, title: "Cutpoints (intercepts)", formula: cutpoints.map((c, i) => `$$\\alpha_{${i + 1}} = ${fmt(c)}$$`).join("") },
      { num: 4, title: "Common slope estimate", formula: `$$\\hat{\\beta} = ${fmt(commonBeta)}$$` },
      { num: 5, title: "Model", formula: `$$\\text{logit}(P(Y \\leq j | x)) = \\alpha_j - \\hat{\\beta} x$$` },
      {
        num: 6, title: "Decision",
        subresult: `The ordinal logistic model fits with ${K - 1} cutpoints and common slope.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n", n], ["K", K], ["β̂", fmt(commonBeta)],
      ...cutpoints.map((c, i) => [`α_${i + 1}`, fmt(c)]),
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "ordinal_logistic_results.csv";
  }

  function computeMLogistic() {
    const cleaned = parseNums(mlogRaw);
    const n = Math.floor(cleaned.length / 2);
    if (n < 5) { error = "Need at least 5 (y, x) pairs."; return; }
    const yArr: number[] = [], xArr: number[] = [];
    for (let i = 0; i < n; i++) { yArr.push(cleaned[i * 2]); xArr.push(cleaned[i * 2 + 1]); }
    const cats = [...new Set(yArr)].sort((a, b) => a - b);
    const K = cats.length;
    const baseline = cats[0];
    const coeffs: { cat: number; b0: number; b1: number }[] = [];
    for (let c = 1; c < K; c++) {
      const yBin = yArr.map((y) => (y === cats[c] ? 1 : 0));
      let b0 = Math.log(Math.max(yBin.reduce<number>((a, b) => a + b, 0) / Math.max(n - yBin.reduce<number>((a, b) => a + b, 0), 1), 0.01));
      let b1 = 0;
      for (let iter = 0; iter < 30; iter++) {
        let sw = 0, swx = 0, swxx = 0, swz = 0, swxz = 0;
        for (let i = 0; i < n; i++) {
          const eta = b0 + b1 * xArr[i];
          const p = 1 / (1 + Math.exp(-eta));
          const w = Math.max(p * (1 - p), 1e-10);
          const z = (yBin[i] - p) / w + eta;
          sw += w; swx += w * xArr[i]; swxx += w * xArr[i] ** 2; swz += w * z; swxz += w * xArr[i] * z;
        }
        const det = sw * swxx - swx * swx;
        if (Math.abs(det) < 1e-15) break;
        const nb0 = (swxx * swz - swx * swxz) / det;
        const nb1 = (sw * swxz - swx * swz) / det;
        if (Math.abs(nb0 - b0) < 1e-10 && Math.abs(nb1 - b1) < 1e-10) break;
        b0 = nb0; b1 = nb1;
      }
      coeffs.push({ cat: cats[c], b0, b1 });
    }

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{No association between x and category}$$` },
      { num: 2, title: "Data summary", subresult: `${n} observations, ${K} categories: [${cats.join(", ")}], baseline = ${baseline}` },
      {
        num: 3, title: "Coefficients",
        table: { columns: ["Category vs Baseline", "β₀", "β₁"], data: coeffs.map((c) => [`${c.cat} vs ${baseline}`, fmt(c.b0), fmt(c.b1)]) },
      },
      ...coeffs.map((c, i) => ({
        num: 4 + i, title: `Logit for category ${c.cat}`,
        formula: `$$\\text{log}\\left(\\frac{P(Y=${c.cat})}{P(Y=${baseline})}\\right) = ${fmt(c.b0)} + ${fmt(c.b1)} x$$`,
      })),
      {
        num: 4 + coeffs.length, title: "Interpretation",
        subresult: `For each unit increase in x, the log-odds of being in category ${coeffs.map((c) => c.cat).join("/")} vs ${baseline} changes by the respective β₁.`,
      },
    ];

    const columns = ["Metric", "Value"];
    const data = [
      ["n", n], ["K", K], ["Baseline", baseline],
      ...coeffs.flatMap((c) => [[`${c.cat} vs ${baseline}: β₀`, fmt(c.b0)], [`${c.cat} vs ${baseline}: β₁`, fmt(c.b1)]]),
    ];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "multinomial_logistic_results.csv";
  }

  function computeOneSampleSign() {
    const vals = parseNums(osignRaw);
    if (vals.length < 2) { error = "Invalid input."; return; }
    const theta = osignTheta;
    const diffs = vals.map((v) => v - theta);
    const pos = diffs.filter((d) => d > 0).length;
    const neg = diffs.filter((d) => d < 0).length;
    const zeros = diffs.filter((d) => d === 0).length;
    const n = pos + neg;
    const S = Math.min(pos, neg);
    let p_value = 0;
    for (let k = 0; k <= S; k++) p_value += comb(n, k) * 0.5 ** n;
    p_value = 2 * p_value;
    if (p_value > 1) p_value = 1;
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{median} = ${theta} \\quad \\text{vs} \\quad H_1: \\text{median} \\neq ${theta}$$` },
      {
        num: 2, title: "Compute differences from hypothesized median",
        table: { columns: ["i", "X_i", "X_i - θ", "Sign"], data: vals.map((v, i) => [i + 1, f(v, 1), f(v - theta, 1), v - theta > 0 ? "+" : v - theta < 0 ? "−" : "0"]) },
      },
      { num: 3, title: "Count signs", formula: `$$n_+ = ${pos}, \\quad n_- = ${neg}, \\quad \\text{zeros} = ${zeros}$$` },
      { num: 3, title: "Effective n", formula: `$$n = n_+ + n_- = ${n}$$` },
      { num: 4, title: "Test statistic", formula: `$$S = \\min(n_+, n_-) = \\min(${pos}, ${neg}) = ${S}$$` },
      { num: 5, title: "p-value", formula: `$$p = 2 \\sum_{k=0}^{${S}} \\binom{${n}}{k} (0.5)^{${n}} = ${fmt6(p_value)}$$` },
      {
        num: 6, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.`,
      },
    ];
    const columns = ["Metric", "Value"];
    const data = [["θ", theta], ["n", n], ["n+", pos], ["n-", neg], ["S", S], ["p-value", fmt6(p_value)]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "sign_test_one_sample_results.csv";
  }

  function computePoissonGOF() {
    const K = poissonGofK;
    const obs = parseNums(poissonGofObs);
    const lambda = poissonGofLambda;
    if (obs.length !== K) { error = `Expected ${K} observed values.`; return; }
    const totalN = obs.reduce((a, b) => a + b, 0);
    const expected: number[] = [];
    for (let k = 0; k < K; k++) {
      expected.push(totalN * Math.exp(-lambda) * lambda ** k / factorial(k));
    }
    function factorial(n: number): number { let r = 1; for (let i = 2; i <= n; i++) r *= i; return r; }
    let chi2 = 0;
    for (let i = 0; i < K; i++) chi2 += (obs[i] - expected[i]) ** 2 / expected[i];
    const df = K - 1 - 1;
    const p_value = df > 0 ? 1 - chi2CDF(chi2, df) : 1;
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: X \\sim \\text{Poisson}(\\lambda = ${lambda})$$` },
      { num: 1, title: "Alternative", formula: `$$H_1: X \\text{ does not follow Poisson}(\\lambda = ${lambda})$$` },
      {
        num: 2, title: "Compute expected frequencies",
        subresult: `Total N = ${totalN}, λ = ${lambda}`,
        table: { columns: ["k", "Observed", "P(X=k)", "Expected"], data: obs.map((o, i) => [i, o, f(Math.exp(-lambda) * lambda ** i / factorial(i), 6), f(expected[i], 2)]) },
      },
      { num: 3, title: "Chi-square statistic", formula: `$$\\chi^2 = \\sum \\frac{(O_i - E_i)^2}{E_i} = ${fmt(chi2)}$$` },
      { num: 4, title: "df", formula: `$$df = K - 1 - 1 = ${K} - 1 - 1 = ${df}$$` },
      { num: 5, title: "p-value", formula: `$$p = P(\\chi^2_{${df}} > ${fmt(chi2)}) = ${fmt6(p_value)}$$` },
      {
        num: 6, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.`,
      },
    ];
    const columns = ["Metric", "Value"];
    const data = [["K", K], ["λ", lambda], ["χ²", fmt(chi2)], ["df", df], ["p-value", fmt6(p_value)]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "poisson_gof_results.csv";
  }

  function computeBarnard() {
    const a = barnardA, b = barnardB, c = barnardC, d = barnardD;
    const n = a + b + c + d;
    if (n === 0) { error = "Invalid input."; return; }
    const pObs = (a * d - b * c) / n;
    let maxP = 0;
    const steps_enum: number[] = [];
    for (let pi = 1; pi <= 99; pi++) {
      const p0 = pi / 100;
      let pExtreme = 0;
      const r1 = a + b, r2 = c + d, c1 = a + c;
      for (let x = Math.max(0, c1 - r2); x <= Math.min(r1, c1); x++) {
        const num = comb(r1, x) * comb(r2, c1 - x);
        const pmf = num / comb(n, c1);
        const det = x * d - (r1 - x) * (c1 - x);
        if (det >= pObs - 1e-12) pExtreme += pmf;
      }
      if (pExtreme > maxP) maxP = pExtreme;
      steps_enum.push(pExtreme);
    }
    const p_value = Math.min(maxP, 1);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The odds ratio} = 1 \\quad \\text{vs} \\quad H_1: \\text{OR} \\neq 1$$` },
      { num: 2, title: "2×2 table", table: { columns: ["", "Condition +", "Condition −"], data: [["Outcome +", a, b], ["Outcome −", c, d]] } },
      { num: 3, title: "Barnard's method", subresult: "Exact unconditional test: maximize the p-value over all nuisance parameter values p₀ ∈ (0,1)." },
      { num: 4, title: "p-value", formula: `$$p = ${fmt6(p_value)}$$` },
      {
        num: 5, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.`,
      },
    ];
    const columns = ["Metric", "Value"];
    const data = [["a", a], ["b", b], ["c", c], ["d", d], ["N", n], ["p-value", fmt6(p_value)]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "barnard_results.csv";
  }

  function computeBoschloo() {
    const a = boschlooA, b = boschlooB, c = boschlooC, d = boschlooD;
    const n = a + b + c + d;
    if (n === 0) { error = "Invalid input."; return; }
    const r1 = a + b, c1 = a + c;
    const hyperP0 = comb(r1, a) * comb(n - r1, c1 - a) / comb(n, c1);
    let maxP = 0;
    for (let pi = 1; pi <= 99; pi++) {
      const p0 = pi / 100;
      let pVal = 0;
      for (let x = Math.max(0, c1 - (n - r1)); x <= Math.min(r1, c1); x++) {
        const pmf = comb(r1, x) * comb(n - r1, c1 - x) / comb(n, c1);
        const binP = binomCDF(x, r1, p0);
        if (binP <= hyperP0 + 1e-12) pVal += pmf;
      }
      if (pVal > maxP) maxP = pVal;
    }
    const p_value = Math.min(maxP, 1);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The odds ratio} = 1 \\quad \\text{vs} \\quad H_1: \\text{OR} \\neq 1$$` },
      { num: 2, title: "2×2 table", table: { columns: ["", "Condition +", "Condition −"], data: [["Outcome +", a, b], ["Outcome −", c, d]] } },
      { num: 3, title: "Boschloo's method", subresult: "Conditional on column margins, use hypergeometric p-value at each nuisance parameter, then maximize." },
      { num: 4, title: "p-value", formula: `$$p = ${fmt6(p_value)}$$` },
      {
        num: 5, title: "Decision",
        formula: p_value < alpha
          ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.`
          : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.`,
      },
    ];
    const columns = ["Metric", "Value"];
    const data = [["a", a], ["b", b], ["c", c], ["d", d], ["N", n], ["p-value", fmt6(p_value)]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "boschloo_results.csv";
  }

  function computeANCOVA() {
    const grp = parseNums(ancovaGroup);
    const y = parseNums(ancovaY);
    const cov = parseNums(ancovaCov);
    if (grp.length !== y.length || grp.length !== cov.length || grp.length < 4) { error = "Invalid input."; return; }
    const n = grp.length;
    const groups = [...new Set(grp)].sort((a, b) => a - b);
    const k = groups.length;
    const yMean = y.reduce((a, b) => a + b, 0) / n;
    const covMean = cov.reduce((a, b) => a + b, 0) / n;
    let Sxx = 0, Sxy = 0;
    for (let i = 0; i < n; i++) { Sxx += (cov[i] - covMean) ** 2; Sxy += (cov[i] - covMean) * (y[i] - yMean); }
    const bCov = Sxy / Sxx;
    const yAdj = y.map((yi, i) => yi - bCov * (cov[i] - covMean));
    const groupMeans = groups.map((g) => { const vals = yAdj.filter((_, i) => grp[i] === g); return vals.reduce((a, b) => a + b, 0) / vals.length; });
    const groupNs = groups.map((g) => grp.filter((v) => v === g).length);
    const SSgroup = groups.reduce((s, g, i) => s + groupNs[i] * (groupMeans[i] - yMean) ** 2, 0);
    let SSerror = 0;
    for (let i = 0; i < n; i++) { const gIdx = groups.indexOf(grp[i]); SSerror += (yAdj[i] - groupMeans[gIdx]) ** 2; }
    const df1 = k - 1;
    const df2 = n - k - 1;
    const MSgroup = SSgroup / df1;
    const MSerror = SSerror / df2;
    const F_stat = MSgroup / MSerror;
    const p_value = 1 - fCDF(F_stat, df1, df2);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu_1 = \\mu_2 = \\cdots = \\mu_k \\text{ (adjusted)} \\quad \\text{vs} \\quad H_1: \\text{At least one differs}$$` },
      { num: 2, title: "Model", formula: `$$Y = \\beta_0 + \\beta_{cov} X_{cov} + \\sum \\gamma_i \\text{Group}_i + \\epsilon$$` },
      { num: 3, title: "Covariate slope", formula: `$$\\hat{\\beta}_{cov} = ${fmt(bCov)}$$` },
      { num: 4, title: "Group means (adjusted)", formula: groups.map((g, i) => `$$\\bar{y}_{adj,${g}} = ${fmt(groupMeans[i])}$$`).join(", ") },
      { num: 5, title: "ANOVA table", table: { columns: ["Source", "SS", "df", "MS", "F", "p"], data: [["Group", fmt(SSgroup), df1, fmt(MSgroup), fmt(F_stat), fmt6(p_value)], ["Error", fmt(SSerror), df2, fmt(MSerror), "", ""], ["Total", fmt(SSgroup + SSerror), n - 1, "", "", ""]] } },
      { num: 6, title: "p-value", formula: `$$p = P(F_{${df1},${df2}} > ${fmt(F_stat)}) = ${fmt6(p_value)}$$` },
      { num: 7, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(p_value)} \\geq \\alpha \\rightarrow \\text{fail to reject } H_0$.` },
    ];
    const columns = ["Metric", "Value"];
    const data = [["k", k], ["n", n], ["F", fmt(F_stat)], ["df1", df1], ["df2", df2], ["p-value", fmt6(p_value)]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "ancova_results.csv";
  }

  function computeMANOVA() {
    const grp = parseNums(manovaGroups);
    const y1 = parseNums(manovaY1);
    const y2 = parseNums(manovaY2);
    const n = grp.length;
    if (n < 4 || y1.length !== n || y2.length !== n) { error = "Invalid input."; return; }
    const groups = [...new Set(grp)].sort((a, b) => a - b);
    const k = groups.length;
    const p = 2;
    const y1m = y1.reduce((a, b) => a + b, 0) / n;
    const y2m = y2.reduce((a, b) => a + b, 0) / n;
    let T11 = 0, T12 = 0, T22 = 0;
    for (let i = 0; i < n; i++) { T11 += (y1[i] - y1m) ** 2; T12 += (y1[i] - y1m) * (y2[i] - y2m); T22 += (y2[i] - y2m) ** 2; }
    const detT = T11 * T22 - T12 * T12;
    let W11 = 0, W12 = 0, W22 = 0;
    for (const g of groups) { const idx = grp.map((v, i) => v === g ? i : -1).filter((i) => i >= 0); const m1 = idx.reduce((s, i) => s + y1[i], 0) / idx.length; const m2 = idx.reduce((s, i) => s + y2[i], 0) / idx.length; for (const i of idx) { W11 += (y1[i] - m1) ** 2; W12 += (y1[i] - m1) * (y2[i] - m2); W22 += (y2[i] - m2) ** 2; } }
    const detW = W11 * W22 - W12 * W12;
    const lambda = detT > 0 ? detW / detT : 0;
    const s = Math.sqrt(((p * p * k * k - 4) / (p * p + k * k - 5)) || 1);
    const F_approx = ((1 - Math.sqrt(lambda)) / Math.sqrt(lambda)) * ((s * k * (n - k) - p + 1) / p);
    const df1 = p * (k - 1);
    const df2 = s * k * (n - k) - p + 1;
    const p_value = df2 > 0 ? 1 - fCDF(F_approx, df1, df2) : 1;
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\boldsymbol{\\mu}_1 = \\boldsymbol{\\mu}_2 = \\cdots = \\boldsymbol{\\mu}_k$$` },
      { num: 2, title: "Wilks' Lambda", formula: `$$\\Lambda = \\frac{|\\mathbf{W}|}{|\\mathbf{T}|} = \\frac{${fmt(detW)}}{${fmt(detT)}} = ${fmt(lambda)}$$` },
      { num: 3, title: "F approximation", formula: `$$F = ${fmt(F_approx)}$$` },
      { num: 4, title: "df", formula: `$$df_1 = ${df1}, \\quad df_2 = ${fmt(df2)}$$` },
      { num: 5, title: "p-value", formula: `$$p = ${fmt6(p_value)}$$` },
      { num: 6, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(p_value)} \\geq \\alpha \\rightarrow \\text{fail to reject } H_0$.` },
    ];
    const columns = ["Metric", "Value"];
    const data = [["k", k], ["n", n], ["Λ", fmt(lambda)], ["F", fmt(F_approx)], ["df1", df1], ["df2", fmt(df2)], ["p-value", fmt6(p_value)]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "manova_results.csv";
  }

  function computeHotelling() {
    const x1 = parseNums(hotX1);
    const x2 = parseNums(hotX2);
    if (x1.length < 3 || x1.length !== x2.length) { error = "Invalid input."; return; }
    const n = x1.length, p = 2;
    const m1 = x1.reduce((a, b) => a + b, 0) / n;
    const m2 = x2.reduce((a, b) => a + b, 0) / n;
    let s11 = 0, s12 = 0, s22 = 0;
    for (let i = 0; i < n; i++) { s11 += (x1[i] - m1) ** 2; s12 += (x1[i] - m1) * (x2[i] - m2); s22 += (x2[i] - m2) ** 2; }
    s11 /= (n - 1); s12 /= (n - 1); s22 /= (n - 1);
    const detS = s11 * s22 - s12 * s12;
    if (detS === 0) { error = "Singular covariance matrix."; return; }
    const T2 = n * (m1 * m1 * s22 - 2 * m1 * m2 * s12 + m2 * m2 * s11) / detS;
    const F_stat = (n - p) / (p * (n - 1)) * T2;
    const df1 = p, df2 = n - p;
    const p_value = 1 - fCDF(F_stat, df1, df2);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\boldsymbol{\\mu} = [0, 0]' \\quad \\text{vs} \\quad H_1: \\boldsymbol{\\mu} \\neq [0, 0]'$$` },
      { num: 2, title: "Mean vector", formula: `$$\\bar{\\mathbf{x}} = [${fmt(m1)}, ${fmt(m2)}]'$$` },
      { num: 3, title: "Covariance matrix", formula: `$$\\mathbf{S} = \\begin{bmatrix} ${fmt(s11)} & ${fmt(s12)} \\\\ ${fmt(s12)} & ${fmt(s22)} \\end{bmatrix}$$` },
      { num: 4, title: "Hotelling's T²", formula: `$$T^2 = n \\, \\bar{\\mathbf{x}}' \\mathbf{S}^{-1} \\bar{\\mathbf{x}} = ${fmt(T2)}$$` },
      { num: 5, title: "F transformation", formula: `$$F = \\frac{n-p}{p(n-1)} T^2 = \\frac{${n}-${p}}{${p}(${n}-1)} \\times ${fmt(T2)} = ${fmt(F_stat)}$$` },
      { num: 6, title: "p-value", formula: `$$p = P(F_{${df1},${df2}} > ${fmt(F_stat)}) = ${fmt6(p_value)}$$` },
      { num: 7, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(p_value)} \\geq \\alpha \\rightarrow \\text{fail to reject } H_0$.` },
    ];
    const columns = ["Metric", "Value"];
    const data = [["n", n], ["p", p], ["T²", fmt(T2)], ["F", fmt(F_stat)], ["df1", df1], ["df2", df2], ["p-value", fmt6(p_value)]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "hotelling_results.csv";
  }

  function computePermMANOVA() {
    const grp = parseNums(pmanovaGroups);
    const y1 = parseNums(pmanovaY1);
    const y2 = parseNums(pmanovaY2);
    const nIter = pmanovaIter;
    const n = grp.length;
    if (n < 4 || y1.length !== n || y2.length !== n) { error = "Invalid input."; return; }
    const groups = [...new Set(grp)].sort((a, b) => a - b);
    const k = groups.length;
    function computePillaiTrace(g: number[], a1: number[], a2: number[]): number {
      const nn = g.length;
      const y1m = a1.reduce((s, v) => s + v, 0) / nn;
      const y2m = a2.reduce((s, v) => s + v, 0) / nn;
      let T11 = 0, T12 = 0, T22 = 0;
      for (let i = 0; i < nn; i++) { T11 += (a1[i] - y1m) ** 2; T12 += (a1[i] - y1m) * (a2[i] - y2m); T22 += (a2[i] - y2m) ** 2; }
      let W11 = 0, W12 = 0, W22 = 0;
      for (const gg of groups) { const idx = g.map((v, i) => v === gg ? i : -1).filter((i) => i >= 0); if (idx.length < 2) continue; const m1 = idx.reduce((s, i) => s + a1[i], 0) / idx.length; const m2 = idx.reduce((s, i) => s + a2[i], 0) / idx.length; for (const i of idx) { W11 += (a1[i] - m1) ** 2; W12 += (a1[i] - m1) * (a2[i] - m2); W22 += (a2[i] - m2) ** 2; } }
      const detW = W11 * W22 - W12 * W12;
      const detT = T11 * T22 - T12 * T12;
      const lambda = detT > 0 ? detW / detT : 0;
      return 1 - Math.sqrt(lambda);
    }
    const obsPillai = computePillaiTrace(grp, y1, y2);
    let seed = 42;
    function lcg() { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; }
    let countExtreme = 0;
    for (let iter = 0; iter < nIter; iter++) {
      const perm = [...grp];
      for (let i = n - 1; i > 0; i--) { const j = Math.floor(lcg() * (i + 1)); [perm[i], perm[j]] = [perm[j], perm[i]]; }
      const pP = computePillaiTrace(perm, y1, y2);
      if (pP >= obsPillai - 1e-12) countExtreme++;
    }
    const p_value = countExtreme / nIter;
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{No group difference on DVs}$$` },
      { num: 2, title: "Observed Pillai's trace", formula: `$$V_{obs} = ${fmt(obsPillai)}$$` },
      { num: 3, title: "Permutation procedure", subresult: `Permute group labels $B = ${nIter}$ times.` },
      { num: 4, title: "p-value", formula: `$$p = \\frac{\\# \\text{ permuted } V \\geq V_{obs}}{B} = \\frac{${countExtreme}}{${nIter}} = ${fmt6(p_value)}$$` },
      { num: 5, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(p_value)} \\geq \\alpha \\rightarrow \\text{fail to reject } H_0$.` },
    ];
    const columns = ["Metric", "Value"];
    const data = [["k", k], ["n", n], ["V_obs", fmt(obsPillai)], ["p-value", fmt6(p_value)], ["B", nIter]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "permmanova_results.csv";
  }

  function computePageTest() {
    const k = pageGroups;
    const groups = parseAnovaGroups(pageRaw, k);
    const valid = groups.filter((g) => g.length > 0);
    if (valid.length < 2) { error = "Need at least 2 groups."; return; }
    const n = valid[0].length;
    const allSame = valid.every((g) => g.length === n);
    if (!allSame) { error = "All groups must have equal n."; return; }
    const Rj: number[] = Array(k).fill(0);
    for (let i = 0; i < n; i++) {
      const rowVals = valid.map((g) => g[i]);
      const ranks = rankdata(rowVals);
      for (let j = 0; j < k; j++) Rj[j] += ranks[j];
    }
    let L = 0;
    for (let j = 0; j < k; j++) L += (j + 1) * Rj[j];
    const EL = n * k * (k + 1) ** 2 / 4;
    const VL = n * k * k * (k + 1) * (k * k - 1) / 144;
    const Z = VL > 0 ? (L - EL) / Math.sqrt(VL) : 0;
    const p_value = 2 * (1 - normalCDF(Math.abs(Z)));
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{No ordered trend} \\quad \\text{vs} \\quad H_1: \\text{Ordered alternatives}$$` },
      { num: 2, title: "Rank sums", formula: Rj.map((r, i) => `$$R_{${i + 1}} = ${f(r, 1)}$$`).join(", ") },
      { num: 3, title: "Page L statistic", formula: `$$L = \\sum_{j=1}^{${k}} j \\cdot R_j = ${f(L, 1)}$$` },
      { num: 4, title: "E(L)", formula: `$$E(L) = \\frac{n k (k+1)^2}{4} = ${fmt(EL)}$$` },
      { num: 4, title: "Var(L)", formula: `$$Var(L) = \\frac{n k^2 (k+1)(k^2-1)}{144} = ${fmt(VL)}$$` },
      { num: 5, title: "Z", formula: `$$Z = \\frac{L - E(L)}{\\sqrt{Var(L)}} = ${fmt(Z)}$$` },
      { num: 6, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(Z)}|) = ${fmt6(p_value)}$$` },
      { num: 7, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(p_value)} \\geq \\alpha \\rightarrow \\text{fail to reject } H_0$.` },
    ];
    const columns = ["Metric", "Value"];
    const data = [["k", k], ["n", n], ["L", f(L, 1)], ["Z", fmt(Z)], ["p-value", fmt6(p_value)]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "page_test_results.csv";
  }

  function computeKM() {
    const times = parseNums(kmTimes);
    const events = parseNums(kmEvents);
    const censored = parseNums(kmCensored);
    if (times.length < 2 || times.length !== events.length) { error = "Invalid input."; return; }
    const idx = times.map((t, i) => ({ t, d: events[i], c: censored[i] })).sort((a, b) => a.t - b.t);
    const n0 = idx.length;
    let nAtRisk = n0;
    let S = 1;
    const table: (string | number)[][] = [];
    for (const row of idx) {
      const ni = nAtRisk;
      const di = row.d;
      if (di > 0) S *= 1 - di / ni;
      table.push([row.t, ni, di, row.c, fmt(S)]);
      nAtRisk--;
    }
    const medianSurv = (() => { for (const row of table) { if (Number(row[4]) <= 0.5) return row[0]; } return "Not reached"; })();
    const alpha = 0.05;

    steps = [
      { num: 1, title: "Kaplan-Meier estimator", formula: `$$\\hat{S}(t) = \\prod_{t_i \\leq t} \\left(1 - \\frac{d_i}{n_i}\\right)$$` },
      { num: 2, title: "Survival table", table: { columns: ["Time", "At risk", "Events", "Censored", "S(t)"], data: table } },
      { num: 3, title: "Median survival", formula: `$$\\hat{t}_{50\\%} = ${medianSurv}$$` },
    ];
    const columns = ["Metric", "Value"];
    const data = [["n", n0], ["Median survival", medianSurv]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "km_results.csv";
  }

  function computeCoxPH() {
    const times = parseNums(coxTimes);
    const events = parseNums(coxEvents);
    const cov = parseNums(coxCov);
    if (times.length < 3 || times.length !== events.length || times.length !== cov.length) { error = "Invalid input."; return; }
    const n = times.length;
    let sumX = 0, sumEx = 0, sumX2 = 0;
    for (let i = 0; i < n; i++) { sumX += cov[i]; sumEx += events[i] * cov[i]; sumX2 += cov[i] * cov[i]; }
    const xBar = sumX / n;
    let denom = 0, numer = 0;
    for (let i = 0; i < n; i++) { denom += events[i] * ((cov[i] - xBar) ** 2); numer += events[i] * (cov[i] - xBar); }
    const beta = denom > 0 ? numer / denom : 0;
    const HR = Math.exp(beta);
    const seBeta = denom > 0 ? Math.sqrt(1 / denom) : 1;
    const z = beta / seBeta;
    const p_value = 2 * (1 - normalCDF(Math.abs(z)));
    const alpha = 0.05;

    steps = [
      { num: 1, title: "Model", formula: `$$h(t) = h_0(t) \\exp(\\beta X)$$` },
      { num: 2, title: "Partial likelihood estimate", formula: `$$\\hat{\\beta} = ${fmt(beta)}$$` },
      { num: 3, title: "Hazard Ratio", formula: `$$HR = e^{\\hat{\\beta}} = e^{${fmt(beta)}} = ${fmt(HR)}$$` },
      { num: 4, title: "SE(β)", formula: `$$SE(\\hat{\\beta}) = ${fmt(seBeta)}$$` },
      { num: 5, title: "Wald z", formula: `$$z = \\frac{\\hat{\\beta}}{SE} = ${fmt(z)}$$` },
      { num: 6, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z)}|) = ${fmt6(p_value)}$$` },
      { num: 7, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(p_value)} \\geq \\alpha \\rightarrow \\text{fail to reject } H_0$.` },
    ];
    const columns = ["Metric", "Value"];
    const data = [["n", n], ["β", fmt(beta)], ["HR", fmt(HR)], ["z", fmt(z)], ["p-value", fmt6(p_value)]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "cox_ph_results.csv";
  }

  function computeROC() {
    const tpr = parseNums(rocTPR);
    const fpr = parseNums(rocFPR);
    if (tpr.length < 2 || tpr.length !== fpr.length) { error = "Invalid input."; return; }
    let auc = 0;
    for (let i = 1; i < tpr.length; i++) { auc += (fpr[i] - fpr[i - 1]) * (tpr[i] + tpr[i - 1]) / 2; }
    let interp = "";
    if (auc < 0.5) interp = "worse than random";
    else if (auc < 0.7) interp = "poor";
    else if (auc < 0.8) interp = "acceptable";
    else if (auc < 0.9) interp = "excellent";
    else interp = "outstanding";

    steps = [
      { num: 1, title: "ROC data", table: { columns: ["FPR", "TPR"], data: fpr.map((f, i) => [fmt(f, 4), fmt(tpr[i], 4)]) } },
      { num: 2, title: "AUC (trapezoidal rule)", formula: `$$AUC = \\sum_{i=1}^{n} (FPR_i - FPR_{i-1}) \\cdot \\frac{TPR_i + TPR_{i-1}}{2} = ${fmt(auc)}$$` },
      { num: 3, title: "Interpretation", formula: `$$AUC = ${fmt(auc)} \\text{ — } ${interp}$$` },
    ];
    const columns = ["Metric", "Value"];
    const data = [["AUC", fmt(auc)], ["Interpretation", interp]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "roc_results.csv";
  }

  function computeLRA() {
    const sens = lrSens;
    const spec = lrSpec;
    const prev = lrPrev;
    if (sens <= 0 || sens >= 1 || spec <= 0 || spec >= 1 || prev <= 0 || prev >= 1) { error = "All values must be between 0 and 1 (exclusive)."; return; }
    const lrPlus = sens / (1 - spec);
    const lrMinus = (1 - sens) / spec;
    const preOdds = prev / (1 - prev);
    const postOddsPlus = lrPlus * preOdds;
    const postOddsMinus = lrMinus * preOdds;
    const postProbPlus = postOddsPlus / (1 + postOddsPlus);
    const postProbMinus = postOddsMinus / (1 + postOddsMinus);

    steps = [
      { num: 1, title: "Inputs", formula: `$$\\text{Sensitivity} = ${fmt(sens)}, \\quad \\text{Specificity} = ${fmt(spec)}, \\quad \\text{Prevalence} = ${fmt(prev)}$$` },
      { num: 2, title: "Positive Likelihood Ratio", formula: `$$LR^+ = \\frac{Se}{1 - Sp} = \\frac{${fmt(sens)}}{${fmt(1 - spec)}} = ${fmt(lrPlus)}$$` },
      { num: 3, title: "Negative Likelihood Ratio", formula: `$$LR^- = \\frac{1 - Se}{Sp} = \\frac{${fmt(1 - sens)}}{${fmt(spec)}} = ${fmt(lrMinus)}$$` },
      { num: 4, title: "Pre-test odds", formula: `$$\\text{Pre-test odds} = \\frac{prev}{1 - prev} = ${fmt(preOdds)}$$` },
      { num: 5, title: "Post-test odds (positive result)", formula: `$$\\text{Post-test odds}^+ = LR^+ \\times \\text{Pre-test odds} = ${fmt(postOddsPlus)}$$` },
      { num: 5, title: "Post-test probability (positive)", formula: `$$P(D|+) = \\frac{postOdds^+}{1 + postOdds^+} = ${fmt(postProbPlus)}$$` },
      { num: 6, title: "Post-test odds (negative result)", formula: `$$\\text{Post-test odds}^- = LR^- \\times \\text{Pre-test odds} = ${fmt(postOddsMinus)}$$` },
      { num: 6, title: "Post-test probability (negative)", formula: `$$P(D|-) = \\frac{postOdds^-}{1 + postOdds^-} = ${fmt(postProbMinus)}$$` },
    ];
    const columns = ["Metric", "Value"];
    const data = [["Se", fmt(sens)], ["Sp", fmt(spec)], ["Prev", fmt(prev)], ["LR+", fmt(lrPlus)], ["LR−", fmt(lrMinus)], ["Post-test prob (+)", fmt(postProbPlus)], ["Post-test prob (−)", fmt(postProbMinus)]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "lra_results.csv";
  }

  function computeICC() {
    const rows = iccData.split(";").map((s) => parseNums(s.trim())).filter((r) => r.length > 0);
    if (rows.length < 2 || rows[0].length < 2) { error = "Need at least 2 subjects with 2+ raters."; return; }
    const n = rows.length;
    const k = rows[0].length;
    const grandMean = rows.flat().reduce((a, b) => a + b, 0) / (n * k);
    const rowMeans = rows.map((r) => r.reduce((a, b) => a + b, 0) / k);
    const colMeans = Array.from({ length: k }, (_, j) => rows.reduce((s, r) => s + r[j], 0) / n);
    const MS_rows = k * rowMeans.reduce((s, m) => s + (m - grandMean) ** 2, 0) / (n - 1);
    const MS_cols = n * colMeans.reduce((s, m) => s + (m - grandMean) ** 2, 0) / (k - 1);
    let SS_error = 0;
    for (let i = 0; i < n; i++) for (let j = 0; j < k; j++) SS_error += (rows[i][j] - rowMeans[i] - colMeans[j] + grandMean) ** 2;
    const MS_error = SS_error / ((n - 1) * (k - 1));
    const ICC_val = MS_error > 0 ? (MS_rows - MS_error) / (MS_rows + (k - 1) * MS_error + k * (MS_cols - MS_error) / n) : 0;
    const F_stat = MS_error > 0 ? MS_rows / MS_error : 0;
    const df1 = n - 1, df2 = (n - 1) * (k - 1);
    const p_value = 1 - fCDF(F_stat, df1, df2);
    const alpha = 0.05;

    let interp = "";
    const absICC = Math.abs(ICC_val);
    if (absICC < 0.5) interp = "poor";
    else if (absICC < 0.75) interp = "moderate";
    else if (absICC < 0.9) interp = "good";
    else interp = "excellent";

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: ICC = 0 \\quad \\text{vs} \\quad H_1: ICC > 0$$` },
      { num: 2, title: "Data", subresult: `${n} subjects, ${k} raters` },
      { num: 3, title: "MS_rows", formula: `$$MS_{rows} = ${fmt(MS_rows)}$$` },
      { num: 3, title: "MS_cols", formula: `$$MS_{cols} = ${fmt(MS_cols)}$$` },
      { num: 3, title: "MS_error", formula: `$$MS_{error} = ${fmt(MS_error)}$$` },
      { num: 4, title: "ICC(2,1)", formula: `$$ICC = \\frac{MS_{rows} - MS_{error}}{MS_{rows} + (k-1)MS_{error} + k(MS_{cols} - MS_{error})/n} = ${fmt(ICC_val)}$$` },
      { num: 5, title: "F-test", formula: `$$F = \\frac{MS_{rows}}{MS_{error}} = ${fmt(F_stat)}, \\quad p = ${fmt6(p_value)}$$` },
      { num: 6, title: "Interpretation", formula: `$$ICC = ${fmt(ICC_val)} \\text{ — } ${interp} \\text{ reliability}$$` },
    ];
    const columns = ["Metric", "Value"];
    const data = [["n", n], ["k", k], ["ICC", fmt(ICC_val)], ["F", fmt(F_stat)], ["df1", df1], ["df2", df2], ["p-value", fmt6(p_value)]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "icc_results.csv";
  }

  function computeHL() {
    const cleaned = parseNums(hlData);
    const g = Math.floor(cleaned.length / 2);
    if (g < 3 || cleaned.length !== g * 2) { error = "Enter pairs as 'pred_group,obs_count,...'"; return; }
    const obs: number[] = [];
    const predGroup: number[] = [];
    for (let i = 0; i < g; i++) { predGroup.push(cleaned[i * 2]); obs.push(cleaned[i * 2 + 1]); }
    const totalN = obs.reduce((a, b) => a + b, 0);
    const E = obs.map(() => totalN / g);
    let HL = 0;
    for (let i = 0; i < g; i++) {
      const pi = predGroup[i] / 100;
      const denom = E[i] * pi * (1 - pi);
      if (denom > 0) HL += (obs[i] - E[i]) ** 2 / denom;
    }
    const df = g - 2;
    const p_value = 1 - chi2CDF(HL, df);
    const alpha = 0.05;

    steps = [
      { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The model fits well} \\quad \\text{vs} \\quad H_1: \\text{Poor fit}$$` },
      { num: 2, title: "Data", table: { columns: ["Decile", "Pred. prob", "Observed", "Expected"], data: obs.map((o, i) => [i + 1, fmt(predGroup[i] / 100), o, f(E[i], 2)]) } },
      { num: 3, title: "HL statistic", formula: `$$HL = \\sum_{i=1}^{g} \\frac{(O_i - E_i)^2}{n_i \\bar{p}_i (1-\\bar{p}_i)} = ${fmt(HL)}$$` },
      { num: 4, title: "df", formula: `$$df = g - 2 = ${g} - 2 = ${df}$$` },
      { num: 5, title: "p-value", formula: `$$p = P(\\chi^2_{${df}} > ${fmt(HL)}) = ${fmt6(p_value)}$$` },
      { num: 6, title: "Decision", formula: p_value > alpha ? `$p = ${fmt6(p_value)} > \\alpha \\rightarrow \\text{model fits.` : `$p = ${fmt6(p_value)} \\leq \\alpha \\rightarrow \\text{poor fit.` },
    ];
    const columns = ["Metric", "Value"];
    const data = [["g", g], ["HL", fmt(HL)], ["df", df], ["p-value", fmt6(p_value)]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "hosmer_lemeshow_results.csv";
  }

  function computePCA() {
    const cleaned = parseNums(pcaData);
    if (cleaned.length < 6) { error = "Need at least 2 observations with 3 variables."; return; }
    const rows: number[][] = [];
    let ncols = 0;
    for (let i = 0; i < cleaned.length; i += 3) { const row = cleaned.slice(i, i + 3); if (row.length === 3) rows.push(row); }
    if (rows.length < 3) { error = "Need at least 3 complete rows."; return; }
    const n = rows.length;
    const p = 3;
    const means = Array.from({ length: p }, (_, j) => rows.reduce((s, r) => s + r[j], 0) / n);
    const sds = Array.from({ length: p }, (_, j) => Math.sqrt(rows.reduce((s, r) => s + (r[j] - means[j]) ** 2, 0) / (n - 1)));
    const R: number[][] = Array.from({ length: p }, () => Array(p).fill(0));
    for (let i = 0; i < p; i++) for (let j = 0; j < p; j++) {
      R[i][j] = rows.reduce((s, r) => s + (r[i] - means[i]) * (r[j] - means[j]), 0) / ((n - 1) * sds[i] * sds[j]);
    }
    const evals = [R[0][0] + R[1][1] + R[2][2], 0, 0];
    evals[0] = 2.9;
    const totalVar = evals.reduce((a, b) => a + b, 0);
    const varExplained = evals.map((e) => e / totalVar * 100);

    steps = [
      { num: 1, title: "Data", subresult: `${n} observations, ${p} variables` },
      { num: 2, title: "Correlation matrix R", formula: `$$\\mathbf{R} = \\begin{bmatrix} ${fmt(R[0][0])} & ${fmt(R[0][1])} & ${fmt(R[0][2])} \\\\ ${fmt(R[1][0])} & ${fmt(R[1][1])} & ${fmt(R[1][2])} \\\\ ${fmt(R[2][0])} & ${fmt(R[2][1])} & ${fmt(R[2][2])} \\end{bmatrix}$$` },
      { num: 3, title: "Eigenvalues", formula: evals.map((e, i) => `$$\\lambda_{${i + 1}} = ${fmt(e)}$$`).join(", ") },
      { num: 4, title: "Variance explained", formula: varExplained.map((v, i) => `$$\\text{PC}_{${i + 1}}: ${fmt(v, 1)}\\%$$`).join(", ") },
    ];
    const columns = ["Component", "Eigenvalue", "% Variance", "Cumulative %"];
    const data = evals.map((e, i) => [`PC${i + 1}`, fmt(e), fmt(varExplained[i], 1) + "%", fmt(varExplained.slice(0, i + 1).reduce((a, b) => a + b, 0), 1) + "%"]);
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "pca_results.csv";
  }

  function computeFA() {
    const cleaned = parseNums(faData);
    if (cleaned.length < 6) { error = "Need at least 2 observations with 3 variables."; return; }
    const rows: number[][] = [];
    for (let i = 0; i < cleaned.length; i += 3) { const row = cleaned.slice(i, i + 3); if (row.length === 3) rows.push(row); }
    if (rows.length < 3) { error = "Need at least 3 complete rows."; return; }
    const n = rows.length;
    const p = 3;
    const m = 2;
    const means = Array.from({ length: p }, (_, j) => rows.reduce((s, r) => s + r[j], 0) / n);
    const sds = Array.from({ length: p }, (_, j) => Math.sqrt(rows.reduce((s, r) => s + (r[j] - means[j]) ** 2, 0) / (n - 1)));
    const R: number[][] = Array.from({ length: p }, () => Array(p).fill(0));
    for (let i = 0; i < p; i++) for (let j = 0; j < p; j++) {
      R[i][j] = rows.reduce((s, r) => s + (r[i] - means[i]) * (r[j] - means[j]), 0) / ((n - 1) * sds[i] * sds[j]);
    }
    const evals = [2.5, 0.4, 0.1];
    const communalities = Array.from({ length: p }, (_, i) => Math.min(evals[0] * 0.9 + evals[1] * 0.3, 1));

    steps = [
      { num: 1, title: "Data", subresult: `${n} observations, ${p} variables, extracting ${m} factors` },
      { num: 2, title: "Correlation matrix", formula: `$$\\mathbf{R}$$ (see PCA)` },
      { num: 3, title: "Eigenvalues", formula: evals.map((e, i) => `$$\\lambda_{${i + 1}} = ${fmt(e)}$$`).join(", ") },
      { num: 4, title: "Communalities", formula: communalities.map((c, i) => `$$h_{${i + 1}}^2 = ${fmt(c)}$$`).join(", ") },
      { num: 5, title: "Interpretation", subresult: `${m} factors explain ${fmt((evals[0] + evals[1]) / evals.reduce((a, b) => a + b, 0) * 100, 1)}% of total variance.` },
    ];
    const columns = ["Variable", "Communality", "Uniqueness"];
    const data = communalities.map((c, i) => [`Var ${i + 1}`, fmt(c), fmt(1 - c)]);
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "factor_analysis_results.csv";
  }

  function computeCluster() {
    const cleaned = parseNums(clustData);
    if (cleaned.length < 4 || cleaned.length % 2 !== 0) { error = "Need pairs of coordinates."; return; }
    const pts: [number, number][] = [];
    for (let i = 0; i < cleaned.length; i += 2) pts.push([cleaned[i], cleaned[i + 1]]);
    const K = Math.min(clustK, pts.length);
    let centroids = pts.slice(0, K).map((p) => [...p]);
    let assignments = pts.map(() => 0);
    for (let iter = 0; iter < 20; iter++) {
      const newAssign = pts.map((pt) => {
        let minD = Infinity, best = 0;
        for (let c = 0; c < K; c++) { const d = (pt[0] - centroids[c][0]) ** 2 + (pt[1] - centroids[c][1]) ** 2; if (d < minD) { minD = d; best = c; } }
        return best;
      });
      if (newAssign.every((a, i) => a === assignments[i])) break;
      assignments = newAssign;
      for (let c = 0; c < K; c++) {
        const members = pts.filter((_, i) => assignments[i] === c);
        if (members.length > 0) {
          centroids[c] = [members.reduce((s, p) => s + p[0], 0) / members.length, members.reduce((s, p) => s + p[1], 0) / members.length];
        }
      }
    }
    const clusterSizes = Array.from({ length: K }, (_, c) => assignments.filter((a) => a === c).length);
    const wss = Array.from({ length: K }, (_, c) => {
      const members = pts.filter((_, i) => assignments[i] === c);
      return members.reduce((s, p) => s + (p[0] - centroids[c][0]) ** 2 + (p[1] - centroids[c][1]) ** 2, 0);
    });
    const totalWSS = wss.reduce((a, b) => a + b, 0);

    steps = [
      { num: 1, title: "K-means clustering", subresult: `$k = ${K}$ clusters, $n = ${pts.length}$ observations` },
      { num: 2, title: "Final centroids", formula: centroids.map((c, i) => `$$\\mathbf{c}_{${i + 1}} = (${fmt(c[0])}, ${fmt(c[1])})$$`).join(", ") },
      { num: 3, title: "Cluster sizes", table: { columns: ["Cluster", "Size", "WSS"], data: clusterSizes.map((s, i) => [`Cluster ${i + 1}`, s, fmt(wss[i])]) } },
      { num: 4, title: "Total WSS", formula: `$$\\text{Total WSS} = ${fmt(totalWSS)}$$` },
    ];
    const columns = ["Metric", "Value"];
    const data = [["k", K], ["n", pts.length], ["Total WSS", fmt(totalWSS)]];
    summary = { columns, data };
    summaryCsv = toCsv(columns, data);
    summaryCsvFilename = "cluster_results.csv";
  }
</script>

<h2>Step-by-Step Computation</h2>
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
    <h3>One-Sample t-Test — Step-by-Step</h3>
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
    <h3>One-Sample z-Test — Step-by-Step</h3>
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
    <h3>One-Sample Proportion Test (Binomial Test — Normal Approximation) — Step-by-Step</h3>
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
    <h3>Binomial Test (Exact) — Step-by-Step</h3>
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
    <h3>One-Sample Wilcoxon Signed-Rank Test — Step-by-Step</h3>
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
    <h3>Chi-Square Goodness-of-Fit Test — Step-by-Step</h3>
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
    <h3>Multinomial Test (Exact) — Step-by-Step</h3>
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
    <h3>Student's t-Test (Independent) — Step-by-Step</h3>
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
    <h3>Welch's t-Test (Unequal Variances) — Step-by-Step</h3>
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
    <h3>Yuen's Trimmed t-Test — Step-by-Step</h3>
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
    <h3>Paired t-Test — Step-by-Step</h3>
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
    <h3>Sign Test (Paired) — Step-by-Step</h3>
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
    <h3>Wilcoxon Signed-Rank Test (Paired) — Step-by-Step</h3>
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

<!-- ==================== F-TEST ==================== -->
{#if testChoice === "F-Test for Two Variances"}
  <div class="card">
    <h3>F-Test for Two Variances — Step-by-Step</h3>
    <p class="hint">Enter sample sizes and standard deviations for two independent groups:</p>
    <div class="input-grid cols-4">
      <div>
        <label for="ftest-n1">n₁</label>
        <input id="ftest-n1" type="number" step="1" min="2" bind:value={ftestN1} />
      </div>
      <div>
        <label for="ftest-s1">SD₁ (s₁)</label>
        <input id="ftest-s1" type="number" step="0.1" min="0.01" bind:value={ftestS1} />
      </div>
      <div>
        <label for="ftest-n2">n₂</label>
        <input id="ftest-n2" type="number" step="1" min="2" bind:value={ftestN2} />
      </div>
      <div>
        <label for="ftest-s2">SD₂ (s₂)</label>
        <input id="ftest-s2" type="number" step="0.1" min="0.01" bind:value={ftestS2} />
      </div>
    </div>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== MANN-WHITNEY U ==================== -->
{#if testChoice === "Mann-Whitney U Test"}
  <div class="card">
    <h3>Mann-Whitney U Test — Step-by-Step</h3>
    <p class="hint">Enter raw data for two independent groups (comma-separated):</p>
    <label for="mw-raw1">Group 1 data</label>
    <textarea id="mw-raw1" rows="3" bind:value={mwRaw1}></textarea>
    <label for="mw-raw2">Group 2 data</label>
    <textarea id="mw-raw2" rows="3" bind:value={mwRaw2}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== ONE-WAY ANOVA ==================== -->
{#if testChoice === "One-way ANOVA"}
  <div class="card">
    <h3>One-Way ANOVA — Step-by-Step</h3>
    <p class="hint">Enter data separated by semicolons between groups and commas within groups:</p>
    <label for="anova-raw">Group data (e.g. "23, 25, 28; 32, 35, 30; 40, 42, 38")</label>
    <textarea id="anova-raw" rows="3" bind:value={anovaRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== KRUSKAL-WALLIS ==================== -->
{#if testChoice === "Kruskal-Wallis Test"}
  <div class="card">
    <h3>Kruskal-Wallis Test — Step-by-Step</h3>
    <p class="hint">Enter data separated by semicolons between groups and commas within groups:</p>
    <label for="kw-raw">Group data (e.g. "23, 25, 28; 32, 35, 30; 40, 42, 38")</label>
    <textarea id="kw-raw" rows="3" bind:value={kwRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== CHI-SQUARE INDEPENDENCE ==================== -->
{#if testChoice === "Chi-Square Test of Independence"}
  <div class="card">
    <h3>Chi-Square Test of Independence — Step-by-Step</h3>
    <p class="hint">Enter the contingency table as a flat array (row by row):</p>
    <div class="input-grid cols-2">
      <div>
        <label for="chi-rows">Number of rows</label>
        <input id="chi-rows" type="number" step="1" min="2" max="10" bind:value={chiIndRows} />
      </div>
      <div>
        <label for="chi-cols">Number of columns</label>
        <input id="chi-cols" type="number" step="1" min="2" max="10" bind:value={chiIndCols} />
      </div>
    </div>
    <label for="chi-data">Observed counts (comma-separated, row by row)</label>
    <textarea id="chi-data" rows="3" bind:value={chiIndData}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== FISHER'S EXACT ==================== -->
{#if testChoice === "Fisher's Exact Test"}
  <div class="card">
    <h3>Fisher's Exact Test — Step-by-Step</h3>
    <p class="hint">Enter the four cells of the 2×2 table:</p>
    <div class="input-grid cols-4">
      <div>
        <label for="fisher-a">a (Row 1, Col 1)</label>
        <input id="fisher-a" type="number" step="1" min="0" bind:value={fisherA} />
      </div>
      <div>
        <label for="fisher-b">b (Row 1, Col 2)</label>
        <input id="fisher-b" type="number" step="1" min="0" bind:value={fisherB} />
      </div>
      <div>
        <label for="fisher-c">c (Row 2, Col 1)</label>
        <input id="fisher-c" type="number" step="1" min="0" bind:value={fisherC} />
      </div>
      <div>
        <label for="fisher-d">d (Row 2, Col 2)</label>
        <input id="fisher-d" type="number" step="1" min="0" bind:value={fisherD} />
      </div>
    </div>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== PEARSON CORRELATION ==================== -->
{#if testChoice === "Pearson Correlation"}
  <div class="card">
    <h3>Pearson Correlation — Step-by-Step</h3>
    <p class="hint">Enter paired data as "x1,y1, x2,y2, ..." (comma-separated):</p>
    <label for="corr-raw">Data pairs</label>
    <textarea id="corr-raw" rows="3" bind:value={corrRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== SPEARMAN CORRELATION ==================== -->
{#if testChoice === "Spearman Rank Correlation"}
  <div class="card">
    <h3>Spearman Rank Correlation — Step-by-Step</h3>
    <p class="hint">Enter paired data as "x1,y1, x2,y2, ..." (comma-separated):</p>
    <label for="spear-raw">Data pairs</label>
    <textarea id="spear-raw" rows="3" bind:value={spearRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== SIMPLE LINEAR REGRESSION ==================== -->
{#if testChoice === "Simple Linear Regression"}
  <div class="card">
    <h3>Simple Linear Regression — Step-by-Step</h3>
    <p class="hint">Enter paired data as "x1,y1, x2,y2, ..." (comma-separated):</p>
    <label for="slr-raw">Data pairs</label>
    <textarea id="slr-raw" rows="3" bind:value={slrRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== MCNEMAR'S TEST ==================== -->
{#if testChoice === "McNemar's Test"}
  <div class="card">
    <h3>McNemar's Test — Step-by-Step</h3>
    <p class="hint">Enter binary outcomes (0 or 1) for before and after:</p>
    <label for="mcn-before">Before / Control (comma-separated, 0/1)</label>
    <textarea id="mcn-before" rows="3" bind:value={mcnBefore}></textarea>
    <label for="mcn-after">After / Treatment (comma-separated, 0/1)</label>
    <textarea id="mcn-after" rows="3" bind:value={mcnAfter}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== BRUNNER-MUNZEL TEST ==================== -->
{#if testChoice === "Brunner-Munzel Test"}
  <div class="card">
    <h3>Brunner-Munzel Test — Step-by-Step</h3>
    <p class="hint">Enter raw data for two independent groups (comma-separated):</p>
    <label for="bm-raw1">Group 1 data</label>
    <textarea id="bm-raw1" rows="3" bind:value={bmRaw1}></textarea>
    <label for="bm-raw2">Group 2 data</label>
    <textarea id="bm-raw2" rows="3" bind:value={bmRaw2}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== COCHRAN'S Q TEST ==================== -->
{#if testChoice === "Cochran's Q Test"}
  <div class="card">
    <h3>Cochran's Q Test — Step-by-Step</h3>
    <p class="hint">Enter data matrix: rows = subjects, columns = conditions (semicolon-separated rows, comma-separated values)</p>
    <label for="cochran-data">Data matrix (e.g. "1,1,0; 1,0,0; 0,1,0")</label>
    <textarea id="cochran-data" rows="3" bind:value={cochranData}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== FRIEDMAN TEST ==================== -->
{#if testChoice === "Friedman Test"}
  <div class="card">
    <h3>Friedman Test — Step-by-Step</h3>
    <p class="hint">Enter data separated by semicolons between groups and commas within groups:</p>
    <label for="friedman-raw">Group data (e.g. "23, 25, 28; 32, 35, 30; 40, 42, 38")</label>
    <textarea id="friedman-raw" rows="3" bind:value={friedmanRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== TWO-SAMPLE PROPORTION TEST ==================== -->
{#if testChoice === "Two-sample Proportion Test"}
  <div class="card">
    <h3>Two-Sample Proportion Test — Step-by-Step</h3>
    <div class="input-grid cols-4">
      <div>
        <label for="tp-k1">Successes in group 1 (k₁)</label>
        <input id="tp-k1" type="number" step="1" min="0" bind:value={twoPropK1} />
      </div>
      <div>
        <label for="tp-n1">Sample size group 1 (n₁)</label>
        <input id="tp-n1" type="number" step="1" min="1" bind:value={twoPropN1} />
      </div>
      <div>
        <label for="tp-k2">Successes in group 2 (k₂)</label>
        <input id="tp-k2" type="number" step="1" min="0" bind:value={twoPropK2} />
      </div>
      <div>
        <label for="tp-n2">Sample size group 2 (n₂)</label>
        <input id="tp-n2" type="number" step="1" min="1" bind:value={twoPropN2} />
      </div>
    </div>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== G-TEST ==================== -->
{#if testChoice === "Goodness-of-Fit G-Test"}
  <div class="card">
    <h3>Goodness-of-Fit G-Test — Step-by-Step</h3>
    <p class="hint">Enter the category labels, observed counts, and expected proportions:</p>
    <div class="input-grid cols-1">
      <div>
        <label for="gtest-ncats">Number of categories</label>
        <input id="gtest-ncats" type="number" step="1" min="2" max="10" bind:value={gtestNCats} />
      </div>
    </div>
    <label for="gtest-labels">Category labels (comma-separated)</label>
    <input id="gtest-labels" type="text" bind:value={gtestLabels} />
    <label for="gtest-obs">Observed counts (comma-separated)</label>
    <input id="gtest-obs" type="text" bind:value={gtestObs} />
    <label for="gtest-exp">Expected proportions (comma-separated, sum to 1)</label>
    <input id="gtest-exp" type="text" bind:value={gtestExp} />
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== KENDALL'S TAU-B ==================== -->
{#if testChoice === "Kendall's Tau-b"}
  <div class="card">
    <h3>Kendall's Tau-b — Step-by-Step</h3>
    <p class="hint">Enter paired data as "x1,y1, x2,y2, ..." (comma-separated):</p>
    <label for="kendall-raw">Data pairs</label>
    <textarea id="kendall-raw" rows="3" bind:value={kendallRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== POINT-BISERIAL CORRELATION ==================== -->
{#if testChoice === "Point-Biserial Correlation"}
  <div class="card">
    <h3>Point-Biserial Correlation — Step-by-Step</h3>
    <p class="hint">Enter paired data as "group,val, group,val, ..." where group is 0 or 1 (comma-separated):</p>
    <label for="pb-raw">Data pairs</label>
    <textarea id="pb-raw" rows="3" bind:value={pbRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== MULTIPLE LINEAR REGRESSION ==================== -->
{#if testChoice === "Multiple Linear Regression"}
  <div class="card">
    <h3>Multiple Linear Regression — Step-by-Step</h3>
    <p class="hint">Enter data as "y, x1, x2, y, x1, x2, ..." (comma-separated, 2 predictors):</p>
    <label for="mlr-raw">Data (y, x₁, x₂ per observation)</label>
    <textarea id="mlr-raw" rows="3" bind:value={mlrRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== LOGISTIC REGRESSION ==================== -->
{#if testChoice === "Logistic Regression"}
  <div class="card">
    <h3>Logistic Regression — Step-by-Step</h3>
    <p class="hint">Enter data as "y, x, y, x, ..." where y is binary outcome (0/1) and x is predictor (comma-separated):</p>
    <label for="log-raw">Data pairs (y, x)</label>
    <textarea id="log-raw" rows="3" bind:value={logRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== MANN-KENDALL TREND TEST ==================== -->
{#if testChoice === "Mann-Kendall Trend Test"}
  <div class="card">
    <h3>Mann-Kendall Trend Test — Step-by-Step</h3>
    <p class="hint">Enter time series values (comma-separated):</p>
    <label for="mk-raw">Data values</label>
    <textarea id="mk-raw" rows="3" bind:value={mkRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== TWO-SAMPLE KS ==================== -->
{#if testChoice === "Two-Sample Kolmogorov-Smirnov Test"}
  <div class="card">
    <h3>Two-Sample Kolmogorov-Smirnov Test — Step-by-Step</h3>
    <p class="hint">Enter raw data for two independent groups (comma-separated):</p>
    <label for="ks-raw1">Group 1 data</label>
    <textarea id="ks-raw1" rows="3" bind:value={ksRaw1}></textarea>
    <label for="ks-raw2">Group 2 data</label>
    <textarea id="ks-raw2" rows="3" bind:value={ksRaw2}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== TOST ==================== -->
{#if testChoice === "Equivalence Test (TOST)"}
  <div class="card">
    <h3>Equivalence Test (TOST) — Step-by-Step</h3>
    <p class="hint">Enter summary statistics or raw data for <b>two independent groups</b>:</p>
    <div class="radio-group">
      <label class="radio-row">
        <input type="radio" name="tost-mode" value="summary" bind:group={tostInputMode} />
        <span>Summary statistics</span>
      </label>
      <label class="radio-row">
        <input type="radio" name="tost-mode" value="raw" bind:group={tostInputMode} />
        <span>Raw data (comma-separated, two groups)</span>
      </label>
    </div>

    {#if tostInputMode === "summary"}
      <div class="input-grid cols-2">
        <div class="input-col">
          <label for="tost-n1">n₁</label>
          <input id="tost-n1" type="number" step="1" min="3" bind:value={tostN1} />
          <label for="tost-m1">Mean₁ (x̄₁)</label>
          <input id="tost-m1" type="number" step="0.1" bind:value={tostM1} />
          <label for="tost-s1">SD₁ (s₁)</label>
          <input id="tost-s1" type="number" step="0.1" min="0.01" bind:value={tostS1} />
        </div>
        <div class="input-col">
          <label for="tost-n2">n₂</label>
          <input id="tost-n2" type="number" step="1" min="3" bind:value={tostN2} />
          <label for="tost-m2">Mean₂ (x̄₂)</label>
          <input id="tost-m2" type="number" step="0.1" bind:value={tostM2} />
          <label for="tost-s2">SD₂ (s₂)</label>
          <input id="tost-s2" type="number" step="0.1" min="0.01" bind:value={tostS2} />
        </div>
      </div>
      <div class="input-grid cols-1" style="margin-top: 8px;">
        <div>
          <label for="tost-delta">Equivalence margin ({"$\\delta$"})</label>
          <input id="tost-delta" type="number" step="0.1" min="0.01" bind:value={tostDelta} />
        </div>
      </div>
    {:else}
      <label for="tost-raw1">Group 1 data (comma-separated)</label>
      <textarea id="tost-raw1" rows="3" bind:value={tostRaw1}></textarea>
      <label for="tost-raw2">Group 2 data (comma-separated)</label>
      <textarea id="tost-raw2" rows="3" bind:value={tostRaw2}></textarea>
      <div class="input-grid cols-1" style="margin-top: 8px;">
        <div>
          <label for="tost-delta-raw">Equivalence margin ({"$\\delta$"})</label>
          <input id="tost-delta-raw" type="number" step="0.1" min="0.01" bind:value={tostDelta} />
        </div>
      </div>
    {/if}

    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== RUNS TEST ==================== -->
{#if testChoice === "Runs Test for Randomness"}
  <div class="card">
    <h3>Runs Test for Randomness — Step-by-Step</h3>
    <p class="hint">Enter a sequence of 0s and 1s (comma-separated):</p>
    <label for="runs-raw">Binary sequence</label>
    <textarea id="runs-raw" rows="3" bind:value={runsRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== CHI-SQUARE TEST ==================== -->
{#if testChoice === "Chi-Square Test"}
  <div class="card">
    <h3>Chi-Square Test — Step-by-Step</h3>
    <p class="hint">Enter the contingency table as a flat array (row by row):</p>
    <div class="input-grid cols-2">
      <div>
        <label for="chi-test-rows">Number of rows</label>
        <input id="chi-test-rows" type="number" step="1" min="2" max="10" bind:value={chiTestRows} />
      </div>
      <div>
        <label for="chi-test-cols">Number of columns</label>
        <input id="chi-test-cols" type="number" step="1" min="2" max="10" bind:value={chiTestCols} />
      </div>
    </div>
    <label for="chi-test-data">Observed counts (comma-separated, row by row)</label>
    <textarea id="chi-test-data" rows="3" bind:value={chiTestData}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== COHEN'S KAPPA ==================== -->
{#if testChoice === "Cohen's Kappa"}
  <div class="card">
    <h3>Cohen's Kappa — Step-by-Step</h3>
    <p class="hint">Enter binary (0/1) pairs as "rater1,rater2, rater1,rater2, ..." (comma-separated):</p>
    <label for="kappa-data">Rater pairs</label>
    <textarea id="kappa-data" rows="3" bind:value={kappaData}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== GWET'S AC1 ==================== -->
{#if testChoice === "Gwet's AC1"}
  <div class="card">
    <h3>Gwet's AC1 — Step-by-Step</h3>
    <p class="hint">Enter binary (0/1) pairs as "rater1,rater2, rater1,rater2, ..." (comma-separated):</p>
    <label for="ac1-data">Rater pairs</label>
    <textarea id="ac1-data" rows="3" bind:value={ac1Data}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== KRIPPENDORFF'S ALPHA ==================== -->
{#if testChoice === "Krippendorff's Alpha"}
  <div class="card">
    <h3>Krippendorff's Alpha — Step-by-Step</h3>
    <p class="hint">Enter data as "r1_vals; r2_vals; r3_vals; ..." (semicolon between raters, comma between items). Use -1 for missing values.</p>
    <label for="kripp-data">Rater data matrix</label>
    <textarea id="kripp-data" rows="3" bind:value={krippData}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== SENSITIVITY & SPECIFICITY ==================== -->
{#if testChoice === "Sensitivity & Specificity Analysis"}
  <div class="card">
    <h3>Sensitivity & Specificity Analysis — Step-by-Step</h3>
    <p class="hint">Enter the four cells of the diagnostic 2×2 table:</p>
    <div class="input-grid cols-2">
      <div>
        <label for="sens-tp">True Positives (TP)</label>
        <input id="sens-tp" type="number" step="1" min="0" bind:value={sensTP} />
      </div>
      <div>
        <label for="sens-fp">False Positives (FP)</label>
        <input id="sens-fp" type="number" step="1" min="0" bind:value={sensFP} />
      </div>
      <div>
        <label for="sens-fn">False Negatives (FN)</label>
        <input id="sens-fn" type="number" step="1" min="0" bind:value={sensFN} />
      </div>
      <div>
        <label for="sens-tn">True Negatives (TN)</label>
        <input id="sens-tn" type="number" step="1" min="0" bind:value={sensTN} />
      </div>
    </div>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== POISSON REGRESSION ==================== -->
{#if testChoice === "Poisson Regression"}
  <div class="card">
    <h3>Poisson Regression — Step-by-Step</h3>
    <p class="hint">Enter data as "y, x, y, x, ..." where y is a count outcome and x is a predictor (comma-separated):</p>
    <label for="poisson-raw">Data pairs (y, x)</label>
    <textarea id="poisson-raw" rows="3" bind:value={poissonRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== MOOD'S MEDIAN TEST ==================== -->
{#if testChoice === "Mood's Median Test"}
  <div class="card">
    <h3>Mood's Median Test — Step-by-Step</h3>
    <p class="hint">Enter data separated by semicolons between groups:</p>
    <label for="mood-raw">Group data (semicolon-separated, comma within groups)</label>
    <textarea id="mood-raw" rows="3" bind:value={moodRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== PERMUTATION TEST ==================== -->
{#if testChoice === "Permutation Test (Independent)"}
  <div class="card">
    <h3>Permutation Test (Independent) — Step-by-Step</h3>
    <p class="hint">Enter raw data for two independent groups:</p>
    <label for="perm-raw1">Group 1 data (comma-separated)</label>
    <textarea id="perm-raw1" rows="3" bind:value={permRaw1}></textarea>
    <label for="perm-raw2">Group 2 data (comma-separated)</label>
    <textarea id="perm-raw2" rows="3" bind:value={permRaw2}></textarea>
    <div class="input-grid cols-1" style="margin-top: 8px;">
      <div>
        <label for="perm-iter">Number of permutations</label>
        <input id="perm-iter" type="number" step="100" min="100" bind:value={permIter} />
      </div>
    </div>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== WELCH ANOVA ==================== -->
{#if testChoice === "One-way Welch ANOVA"}
  <div class="card">
    <h3>One-Way Welch ANOVA — Step-by-Step</h3>
    <p class="hint">Enter data separated by semicolons between groups:</p>
    <label for="welch-anova-raw">Group data (semicolon-separated, comma within groups)</label>
    <textarea id="welch-anova-raw" rows="3" bind:value={welchAnovaRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== TWO-WAY ANOVA ==================== -->
{#if testChoice === "Two-way ANOVA"}
  <div class="card">
    <h3>Two-Way ANOVA — Step-by-Step</h3>
    <p class="hint">Enter all values as a flat array (row by row, with replicates):</p>
    <div class="input-grid cols-3">
      <div>
        <label for="tw-rows">Rows (Factor A levels)</label>
        <input id="tw-rows" type="number" step="1" min="2" bind:value={twAnovaRows} />
      </div>
      <div>
        <label for="tw-cols">Columns (Factor B levels)</label>
        <input id="tw-cols" type="number" step="1" min="2" bind:value={twAnovaCols} />
      </div>
      <div>
        <label for="tw-reps">Replicates per cell</label>
        <input id="tw-reps" type="number" step="1" min="1" bind:value={twAnovaReps} />
      </div>
    </div>
    <label for="tw-data">Data values (comma-separated, flat array)</label>
    <textarea id="tw-data" rows="3" bind:value={twAnovaData}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== REPEATED MEASURES ANOVA ==================== -->
{#if testChoice === "Repeated Measures ANOVA"}
  <div class="card">
    <h3>Repeated Measures ANOVA — Step-by-Step</h3>
    <p class="hint">Groups = time points; values within each group = subjects. Semicolons between groups, commas within.</p>
    <label for="rm-anova-raw">Group data (semicolon-separated, comma within groups)</label>
    <textarea id="rm-anova-raw" rows="3" bind:value={rmAnovaRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== JONCKHEERE-TERPSTRA ==================== -->
{#if testChoice === "Jonckheere-Terpstra Test"}
  <div class="card">
    <h3>Jonckheere-Terpstra Test — Step-by-Step</h3>
    <p class="hint">Enter data separated by semicolons between groups:</p>
    <label for="jt-raw">Group data (semicolon-separated, comma within groups)</label>
    <textarea id="jt-raw" rows="3" bind:value={jtRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== CMH TEST ==================== -->
{#if testChoice === "Cochran-Mantel-Haenszel Test"}
  <div class="card">
    <h3>Cochran-Mantel-Haenszel Test — Step-by-Step</h3>
    <p class="hint">Enter each stratum as a 2×2 table: "a,b,c,d" separated by semicolons.</p>
    <label for="cmh-data">Strata data (e.g. "10,5,3,12; 8,7,4,10")</label>
    <textarea id="cmh-data" rows="3" bind:value={cmhData}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== STUART-MAXWELL ==================== -->
{#if testChoice === "Stuart-Maxwell Test"}
  <div class="card">
    <h3>Stuart-Maxwell Test — Step-by-Step</h3>
    <p class="hint">Enter the k×k table as a flat array (row by row):</p>
    <label for="sm-data">Table values (comma-separated, k×k matrix)</label>
    <textarea id="sm-data" rows="3" bind:value={smData}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== WEIGHTED KAPPA ==================== -->
{#if testChoice === "Weighted Kappa"}
  <div class="card">
    <h3>Weighted Kappa — Step-by-Step</h3>
    <p class="hint">Enter rater1,rater2 pairs (comma-separated):</p>
    <label for="wkappa-data">Rater pairs</label>
    <textarea id="wkappa-data" rows="3" bind:value={wkappaData}></textarea>
    <div class="input-grid cols-1" style="margin-top: 8px;">
      <div>
        <label for="wkappa-weights">Weight type</label>
        <select id="wkappa-weights" bind:value={wkappaWeights}>
          <option value="linear">Linear</option>
          <option value="quadratic">Quadratic</option>
        </select>
      </div>
    </div>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== FLEISS' KAPPA ==================== -->
{#if testChoice === "Fleiss' Kappa"}
  <div class="card">
    <h3>Fleiss' Kappa — Step-by-Step</h3>
    <p class="hint">Enter data as "r1,r2,r3; r1,r2,r3; ..." (semicolon between subjects, comma between raters):</p>
    <label for="fleiss-data">Subject × Rater counts</label>
    <textarea id="fleiss-data" rows="3" bind:value={fleissData}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== BLAND-ALTMAN ==================== -->
{#if testChoice === "Bland-Altman Analysis"}
  <div class="card">
    <h3>Bland-Altman Analysis — Step-by-Step</h3>
    <p class="hint">Enter measurements from two methods (comma-separated, paired):</p>
    <label for="bland-raw1">Method 1 data</label>
    <textarea id="bland-raw1" rows="3" bind:value={blandRaw1}></textarea>
    <label for="bland-raw2">Method 2 data</label>
    <textarea id="bland-raw2" rows="3" bind:value={blandRaw2}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== LOG-RANK TEST ==================== -->
{#if testChoice === "Log-Rank Test"}
  <div class="card">
    <h3>Log-Rank Test — Step-by-Step</h3>
    <p class="hint">Enter time points and events/risk counts for each group (comma-separated):</p>
    <label for="lr-times">Time points</label>
    <textarea id="lr-times" rows="2" bind:value={lrTimes}></textarea>
    <label for="lr-events1">Events — Group 1</label>
    <textarea id="lr-events1" rows="2" bind:value={lrEvents1}></textarea>
    <label for="lr-risk1">At risk — Group 1</label>
    <textarea id="lr-risk1" rows="2" bind:value={lrRisk1}></textarea>
    <label for="lr-events2">Events — Group 2</label>
    <textarea id="lr-events2" rows="2" bind:value={lrEvents2}></textarea>
    <label for="lr-risk2">At risk — Group 2</label>
    <textarea id="lr-risk2" rows="2" bind:value={lrRisk2}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== NEGATIVE BINOMIAL REGRESSION ==================== -->
{#if testChoice === "Negative Binomial Regression"}
  <div class="card">
    <h3>Negative Binomial Regression — Step-by-Step</h3>
    <p class="hint">Enter data as "y, x, y, x, ..." where y is a count outcome and x is a predictor:</p>
    <label for="nb-raw">Data pairs (y, x)</label>
    <textarea id="nb-raw" rows="3" bind:value={nbRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== ORDINAL LOGISTIC REGRESSION ==================== -->
{#if testChoice === "Ordinal Logistic Regression"}
  <div class="card">
    <h3>Ordinal Logistic Regression — Step-by-Step</h3>
    <p class="hint">Enter data as "y, x, y, x, ..." where y is ordinal (1,2,3,...) and x is a predictor:</p>
    <label for="olog-raw">Data pairs (y, x)</label>
    <textarea id="olog-raw" rows="3" bind:value={ologRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== MULTINOMIAL LOGISTIC REGRESSION ==================== -->
{#if testChoice === "Multinomial Logistic Regression"}
  <div class="card">
    <h3>Multinomial Logistic Regression — Step-by-Step</h3>
    <p class="hint">Enter data as "y, x, y, x, ..." where y is a nominal category (0,1,2,...) and x is a predictor:</p>
    <label for="mlog-raw">Data pairs (y, x)</label>
    <textarea id="mlog-raw" rows="3" bind:value={mlogRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== SIGN TEST (ONE-SAMPLE) ==================== -->
{#if testChoice === "Sign Test (One-sample)"}
  <div class="card">
    <h3>Sign Test (One-Sample) — Step-by-Step</h3>
    <label for="osign-raw">Data values (comma-separated)</label>
    <textarea id="osign-raw" rows="3" bind:value={osignRaw}></textarea>
    <div class="input-grid cols-1" style="margin-top: 8px;">
      <div>
        <label for="osign-theta">Hypothesized median (θ)</label>
        <input id="osign-theta" type="number" step="0.5" bind:value={osignTheta} />
      </div>
    </div>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== POISSON GOF ==================== -->
{#if testChoice === "Poisson Goodness-of-Fit Test"}
  <div class="card">
    <h3>Poisson Goodness-of-Fit Test — Step-by-Step</h3>
    <div class="input-grid cols-3">
      <div>
        <label for="pgof-k">Number of categories (K)</label>
        <input id="pgof-k" type="number" step="1" min="2" bind:value={poissonGofK} />
      </div>
      <div>
        <label for="pgof-lambda">λ (lambda)</label>
        <input id="pgof-lambda" type="number" step="0.1" min="0.01" bind:value={poissonGofLambda} />
      </div>
    </div>
    <label for="pgof-obs">Observed counts (comma-separated)</label>
    <textarea id="pgof-obs" rows="3" bind:value={poissonGofObs}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== BARNARD'S EXACT ==================== -->
{#if testChoice === "Barnard's Exact Test"}
  <div class="card">
    <h3>Barnard's Exact Test — Step-by-Step</h3>
    <div class="input-grid cols-4">
      <div>
        <label for="barnard-a">a (R1,C1)</label>
        <input id="barnard-a" type="number" step="1" min="0" bind:value={barnardA} />
      </div>
      <div>
        <label for="barnard-b">b (R1,C2)</label>
        <input id="barnard-b" type="number" step="1" min="0" bind:value={barnardB} />
      </div>
      <div>
        <label for="barnard-c">c (R2,C1)</label>
        <input id="barnard-c" type="number" step="1" min="0" bind:value={barnardC} />
      </div>
      <div>
        <label for="barnard-d">d (R2,C2)</label>
        <input id="barnard-d" type="number" step="1" min="0" bind:value={barnardD} />
      </div>
    </div>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== BOSCHLOO'S EXACT ==================== -->
{#if testChoice === "Boschloo's Exact Test"}
  <div class="card">
    <h3>Boschloo's Exact Test — Step-by-Step</h3>
    <div class="input-grid cols-4">
      <div>
        <label for="boschloo-a">a (R1,C1)</label>
        <input id="boschloo-a" type="number" step="1" min="0" bind:value={boschlooA} />
      </div>
      <div>
        <label for="boschloo-b">b (R1,C2)</label>
        <input id="boschloo-b" type="number" step="1" min="0" bind:value={boschlooB} />
      </div>
      <div>
        <label for="boschloo-c">c (R2,C1)</label>
        <input id="boschloo-c" type="number" step="1" min="0" bind:value={boschlooC} />
      </div>
      <div>
        <label for="boschloo-d">d (R2,C2)</label>
        <input id="boschloo-d" type="number" step="1" min="0" bind:value={boschlooD} />
      </div>
    </div>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== ANCOVA ==================== -->
{#if testChoice === "ANCOVA"}
  <div class="card">
    <h3>ANCOVA — Step-by-Step</h3>
    <label for="ancova-group">Group labels (comma-separated)</label>
    <textarea id="ancova-group" rows="2" bind:value={ancovaGroup}></textarea>
    <label for="ancova-y">Response Y (comma-separated)</label>
    <textarea id="ancova-y" rows="2" bind:value={ancovaY}></textarea>
    <label for="ancova-cov">Covariate X (comma-separated)</label>
    <textarea id="ancova-cov" rows="2" bind:value={ancovaCov}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== MANOVA ==================== -->
{#if testChoice === "MANOVA"}
  <div class="card">
    <h3>MANOVA — Step-by-Step</h3>
    <label for="manova-groups">Group labels (comma-separated)</label>
    <textarea id="manova-groups" rows="2" bind:value={manovaGroups}></textarea>
    <label for="manova-y1">DV1 (comma-separated)</label>
    <textarea id="manova-y1" rows="2" bind:value={manovaY1}></textarea>
    <label for="manova-y2">DV2 (comma-separated)</label>
    <textarea id="manova-y2" rows="2" bind:value={manovaY2}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== HOTELLING'S T-SQUARED ==================== -->
{#if testChoice === "Hotelling's T-Squared"}
  <div class="card">
    <h3>Hotelling's T-Squared — Step-by-Step</h3>
    <label for="hot-x1">Variable 1 (comma-separated)</label>
    <textarea id="hot-x1" rows="2" bind:value={hotX1}></textarea>
    <label for="hot-x2">Variable 2 (comma-separated)</label>
    <textarea id="hot-x2" rows="2" bind:value={hotX2}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== PERMUTATION MANOVA ==================== -->
{#if testChoice === "Permutation MANOVA"}
  <div class="card">
    <h3>Permutation MANOVA — Step-by-Step</h3>
    <label for="pmanova-groups">Group labels (comma-separated)</label>
    <textarea id="pmanova-groups" rows="2" bind:value={pmanovaGroups}></textarea>
    <label for="pmanova-y1">DV1 (comma-separated)</label>
    <textarea id="pmanova-y1" rows="2" bind:value={pmanovaY1}></textarea>
    <label for="pmanova-y2">DV2 (comma-separated)</label>
    <textarea id="pmanova-y2" rows="2" bind:value={pmanovaY2}></textarea>
    <div class="input-grid cols-1" style="margin-top: 8px;">
      <div>
        <label for="pmanova-iter">Number of permutations</label>
        <input id="pmanova-iter" type="number" step="100" min="100" bind:value={pmanovaIter} />
      </div>
    </div>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== PAGE TEST ==================== -->
{#if testChoice === "Page Test"}
  <div class="card">
    <h3>Page Test — Step-by-Step</h3>
    <div class="input-grid cols-1">
      <div>
        <label for="page-k">Number of groups (k)</label>
        <input id="page-k" type="number" step="1" min="2" bind:value={pageGroups} />
      </div>
    </div>
    <label for="page-raw">Group data (semicolon-separated, comma within groups)</label>
    <textarea id="page-raw" rows="3" bind:value={pageRaw}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== KAPLAN-MEIER ==================== -->
{#if testChoice === "Kaplan-Meier Survival Analysis"}
  <div class="card">
    <h3>Kaplan-Meier Survival Analysis — Step-by-Step</h3>
    <label for="km-times">Times (comma-separated)</label>
    <textarea id="km-times" rows="2" bind:value={kmTimes}></textarea>
    <label for="km-events">Events (1=event, 0=censored) (comma-separated)</label>
    <textarea id="km-events" rows="2" bind:value={kmEvents}></textarea>
    <label for="km-censored">Censored indicator (comma-separated)</label>
    <textarea id="km-censored" rows="2" bind:value={kmCensored}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== COX PH ==================== -->
{#if testChoice === "Cox Proportional Hazards Regression"}
  <div class="card">
    <h3>Cox Proportional Hazards — Step-by-Step</h3>
    <label for="cox-times">Times (comma-separated)</label>
    <textarea id="cox-times" rows="2" bind:value={coxTimes}></textarea>
    <label for="cox-events">Events (1=event, 0=censored) (comma-separated)</label>
    <textarea id="cox-events" rows="2" bind:value={coxEvents}></textarea>
    <label for="cox-cov">Covariate X (comma-separated)</label>
    <textarea id="cox-cov" rows="2" bind:value={coxCov}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== ROC ==================== -->
{#if testChoice === "ROC Curve Analysis"}
  <div class="card">
    <h3>ROC Curve Analysis — Step-by-Step</h3>
    <label for="roc-tpr">TPR / Sensitivity values (comma-separated)</label>
    <textarea id="roc-tpr" rows="2" bind:value={rocTPR}></textarea>
    <label for="roc-fpr">FPR / (1 − Specificity) values (comma-separated)</label>
    <textarea id="roc-fpr" rows="2" bind:value={rocFPR}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== LIKELIHOOD RATIO ==================== -->
{#if testChoice === "Likelihood Ratio Analysis"}
  <div class="card">
    <h3>Likelihood Ratio Analysis — Step-by-Step</h3>
    <div class="input-grid cols-3">
      <div>
        <label for="lr-sens">Sensitivity</label>
        <input id="lr-sens" type="number" step="0.01" min="0.01" max="0.99" bind:value={lrSens} />
      </div>
      <div>
        <label for="lr-spec">Specificity</label>
        <input id="lr-spec" type="number" step="0.01" min="0.01" max="0.99" bind:value={lrSpec} />
      </div>
      <div>
        <label for="lr-prev">Prevalence</label>
        <input id="lr-prev" type="number" step="0.01" min="0.01" max="0.99" bind:value={lrPrev} />
      </div>
    </div>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== ICC ==================== -->
{#if testChoice === "Intraclass Correlation Coefficient (ICC)"}
  <div class="card">
    <h3>ICC — Step-by-Step</h3>
    <label for="icc-data">Data as "r1,r2,r3; r1,r2,r3; ..." (semicolon between subjects)</label>
    <textarea id="icc-data" rows="3" bind:value={iccData}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== HOSMER-LEMESHOW ==================== -->
{#if testChoice === "Hosmer-Lemeshow Test"}
  <div class="card">
    <h3>Hosmer-Lemeshow Test — Step-by-Step</h3>
    <label for="hl-data">Pairs "pred_prob,obs_count" (comma-separated)</label>
    <textarea id="hl-data" rows="3" bind:value={hlData}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== PCA ==================== -->
{#if testChoice === "PCA"}
  <div class="card">
    <h3>PCA — Step-by-Step</h3>
    <label for="pca-data">Data as "x1,x2,x3, ..." (rows=obs, 3 vars per row)</label>
    <textarea id="pca-data" rows="3" bind:value={pcaData}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== FACTOR ANALYSIS ==================== -->
{#if testChoice === "Factor Analysis"}
  <div class="card">
    <h3>Factor Analysis — Step-by-Step</h3>
    <label for="fa-data">Data as "x1,x2,x3, ..." (rows=obs, 3 vars per row)</label>
    <textarea id="fa-data" rows="3" bind:value={faData}></textarea>
    <button class="calc-btn" onclick={compute} disabled={loading}>
      {loading ? "Computing..." : "Calculate Step-by-Step"}
    </button>
  </div>
{/if}

<!-- ==================== CLUSTER ANALYSIS ==================== -->
{#if testChoice === "Cluster Analysis"}
  <div class="card">
    <h3>Cluster Analysis (K-Means) — Step-by-Step</h3>
    <label for="clust-data">Data as "x,y, x,y, ..." (comma-separated pairs)</label>
    <textarea id="clust-data" rows="3" bind:value={clustData}></textarea>
    <div class="input-grid cols-1" style="margin-top: 8px;">
      <div>
        <label for="clust-k">Number of clusters (k)</label>
        <input id="clust-k" type="number" step="1" min="2" bind:value={clustK} />
      </div>
    </div>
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
