"""Embedded health-sciences study-design reference data for the desktop app.

The legacy 22 designs load from the WebApp's ``study_designs.json``. These
eight additional health-sciences designs are embedded here so the app is
self-contained regardless of that external file.

FORMATTING CONVENTIONS
----------------------
Fields rendered through ``{@html}`` on the detail page -- ``definition``,
``when_to_use``, ``causal_inference``, ``statistical_considerations``,
``software_notes`` and ``worked_example`` -- go through a *markdown-only*
converter (bold/lists/code).  Author them as plain Markdown:

* Separate paragraphs with a real newline (a blank line in the source), never
  with a visible ``\\n`` sequence.
* Use plain Unicode mathematics (x, -, =, /, superscripts like ², ≈, ≤, ±).
  Do NOT use LaTeX (no ``$…$``, ``\\frac``, ``\\times``): those fields do not
  render math.

Fields rendered through ``RichText`` (KaTeX) -- ``assumptions`` -- MAY use
inline LaTeX ``$…$``.
"""

from typing import Any, Dict, List


_EMBEDDED_DESIGNS: List[Dict[str, Any]] = [
    {
        "name": "Screening Program Study",
        "icon": "🔍",
        "aliases": ["Screening evaluation", "Early-detection program study"],
        "evidence_pyramid": 2,
        "sections": {
            "definition": (
                "A **screening program study** evaluates a test or intervention applied to an "
                "**asymptomatic or early-stage population** to detect disease before symptoms appear, "
                "with the goal of reducing morbidity and mortality through earlier treatment. Target "
                "measures quantify how often the screening result is correct (predictive values), how much "
                "disease is caught early (detection rate), and how many healthy people are wrongly flagged "
                "(false positives)."
            ),
            "when_to_use": (
                "- Disease is an **important public-health burden** with treatable or preventable consequences\n"
                "- A **natural pre-symptomatic phase** exists during which early detection changes management\n"
                "- A **valid, acceptable, affordable test** is available with high sensitivity and specificity\n"
                "- **Effective treatment** after early detection improves outcome, and benefits outweigh harms\n"
                "- You want to estimate **predictive values, detection rate, or false-positive burden** in the target population"
            ),
            "causal_inference": (
                "Screening itself is not directly causal of the outcome; its value depends on the **downstream "
                "effect of earlier treatment**. Evaluation is prone to three structural biases: **lead-time "
                "bias** (survival appears longer only because diagnosis is earlier), **length-time bias** "
                "(slower-growing, less aggressive lesions are over-represented because they spend longer in "
                "the screen-detectable phase), and **selection/self-selection bias** (screened individuals "
                "differ from the unscreened). Randomized trials of screening are the strongest evidence; "
                "observational programme evaluation sits lower in the hierarchy."
            ),
            "assumptions": [
                "Prevalence $P$ in the target population is known or estimated",
                "Sensitivity and specificity are **transportable** from validation studies to the screened population",
                "The condition has a detectable preclinical phase",
                "Treatment of screen-detected disease improves outcomes relative to clinically detected disease",
            ],
            "statistical_considerations": (
                "Predictive values are **prevalence-dependent**: PPV rises and the false-positive burden falls "
                "as prevalence increases. Evaluate the incremental detection rate against the added "
                "false-positive rate and cost. Interpret survival-type endpoints with lead-time, length-time "
                "and overdiagnosis in mind; use interval-cancer rates and population mortality (not "
                "stage-specific survival) as definitive endpoints."
            ),
            "software_notes": (
                "Represent screening counts in a 2x2 table (diseased/non-diseased vs positive/negative), then "
                "compute predictive values from sensitivity, specificity and prevalence. In R use "
                "`epiR::epi.tests`; in Python apply the same 2x2 formulas. Model programme evaluation with "
                "incidence, interval-cancer and mortality rates across screening rounds."
            ),
            "worked_example": (
                "A breast-screening programme reports **sensitivity 0.85**, **specificity 0.95**, and a "
                "population **prevalence of 0.05 (5%)**. "
                "\n\nPPV = (0.85 x 0.05) / ((0.85 x 0.05) + (1-0.95) x (1-0.05)) = 0.0425 / (0.0425 + 0.0475) "
                "= **0.47**. "
                "\n\nSo even with 95% specificity, only about **47% of screen positives are true cases** at 5% "
                "prevalence; the other 53% are false positives needing follow-up. NPV is near 99%."
            ),
            "pitfalls": [
                "Ignoring the effect of low prevalence on PPV — sensitivity/specificity alone are misleading for screening",
                "Treating detection rate as outcome benefit without adjusting for lead-time and length-time bias",
                "Applying validation-study Se/Sp to a population with a different case mix or disease spectrum",
                "Comparing screen-detected vs clinically detected survival without accounting for the three screening biases",
            ],
            "further_reading": [
                "Wilson JMG, Jungner G. *Principles and practice of screening for disease*. WHO, 1968",
                "UK National Screening Committee. *Criteria for appraising screening programmes*",
                "PRISMA-DTA for systematic reviews of diagnostic/screening test accuracy",
            ],
            "reporting_guideline": {
                "name": "STARD / UK NSC Criteria",
                "url": "https://www.equator-network.org/reporting-guidelines/stard/",
                "key_items": [
                    "Report the screening setting, target population, and prevalence",
                    "Report sensitivity, specificity, and crucially PPV and NPV at programme prevalence",
                    "Report detection rate, false-positive rate, and recall/follow-up burden",
                    "Disclose lead-time, length-time and overdiagnosis considerations when claiming survival benefit",
                ],
            },
            "bias_profile": {
                "selection_bias": {"risk": "High", "detail": "Screened and unscreened groups differ in health-seeking behaviour and risk (self-selection)."},
                "information_bias": {"risk": "Moderate", "detail": "Classification of screen results and disease can vary by assessor and follow-up intensity."},
                "confounding": {"risk": "High", "detail": "Screened individuals are healthier overall (healthy-user effect); comparison vs unscreened is confounded."},
                "performance_bias": {"risk": "Low", "detail": "Screening does not alter management beyond the result; largely standardised."},
                "detection_bias": {"risk": "High", "detail": "Screen-detected cases are diagnosed earlier (lead time) and include less aggressive disease (length time)."},
                "attrition_bias": {"risk": "Moderate", "detail": "Defaults, non-attendance and loss to follow-up differ by risk group."},
                "reporting_bias": {"risk": "Moderate", "detail": "Programme reports may emphasise detection over false-positive burden."},
                "lead_time_bias": {"risk": "Very High", "detail": "Apparent survival gains can be purely an artefact of earlier diagnosis."},
                "length_time_bias": {"risk": "Very High", "detail": "Slow-growing lesions are over-represented among screen-detected cancers."},
            },
        },
    },
    {
        "name": "Economic Evaluation (Health Economics)",
        "icon": "💰",
        "aliases": ["Cost-effectiveness analysis", "Cost-utility analysis"],
        "evidence_pyramid": 3,
        "sections": {
            "definition": (
                "An **economic evaluation** compares the costs and health consequences of two or more "
                "interventions to inform resource allocation. A **cost-utility analysis** expresses effects "
                "as quality-adjusted life years (QALYs) and compares alternatives using the **incremental "
                "cost-effectiveness ratio (ICER)** or **net monetary benefit (NMB)** against a "
                "willingness-to-pay threshold like λ."
            ),
            "when_to_use": (
                "- You must **allocate scarce resources** among competing interventions\n"
                "- Interventions differ in **both cost and health effect**\n"
                "- Effects are best measured in **QALYs** (length and quality of life)\n"
                "- Decision-makers require an explicit **threshold** (cost per QALY)\n"
                "- You need to judge whether added cost is justified by added benefit"
            ),
            "causal_inference": (
                "The causal component comes from the underlying **efficacy evidence** (e.g., an RCT). The "
                "economic evaluation itself does not estimate effect; it combines effect size with resource "
                "use and utility weights, usually within a decision-analytic model. Credibility depends on "
                "the quality of the effect estimates and the plausibility of the assumptions about costs, "
                "utilities, and long-term extrapolation."
            ),
            "assumptions": [
                "The **incremental effect** $\\Delta Q$ and **incremental cost** $\\Delta C$ are unbiased and applicable to the target population",
                "Utility weights are valued consistently (e.g., community preferences)",
                "The willingness-to-pay threshold $\\lambda$ reflects the decision-maker's opportunity cost per QALY",
                "A decision-analytic model or extrapolation beyond the trial is structurally sound",
            ],
            "statistical_considerations": (
                "The **ICER = ΔC / ΔQ** is a ratio and is reported with uncertainty (cost-effectiveness "
                "acceptability curves). **NMB = (ΔQ λ) − ΔC** is preferred for decision-making because a "
                "strategy with higher NMB is always preferred and avoids ratio pathologies. Discount future "
                "costs and QALYs, and conduct **probabilistic sensitivity analysis** over parameter "
                "uncertainty."
            ),
            "software_notes": (
                "Pair parameter distributions for probabilistic sensitivity analysis. In R use "
                "`hesim` or `dampack` for CEACs; in Python build the Markov model with NumPy and resample "
                "parameters. Conduct one-way and probabilistic sensitivity analysis and report results "
                "on the cost-effectiveness plane."
            ),
            "worked_example": (
                "A new drug costs **120k** and produces **8.5 QALYs**; the control costs **60k** and produces "
                "**6.0 QALYs**. "
                "\n\nICER = (120 − 60) / (8.5 − 6.0) = 60 / 2.5 = **24,000 per QALY**. "
                "\n\nAt a threshold of 50,000 per QALY, NMB = (2.5 x 50) − 60 = **+65k > 0**; the new drug is "
                "cost-effective because its ICER lies below the threshold."
            ),
            "pitfalls": [
                "Reporting ICER without its uncertainty (cost-effectiveness acceptability curve)",
                "Ignoring discounting of future costs and outcomes",
                "Using an arbitrary threshold without justification",
                "Double-counting costs or benefits, or omitting opportunity costs",
            ],
            "further_reading": [
                "Drummond MF, et al. *Methods for the Economic Evaluation of Health Care Programmes*",
                "CHEERS 2022 reporting guideline",
                "NICE reference case methods guide",
            ],
            "reporting_guideline": {
                "name": "CHEERS 2022",
                "url": "https://www.equator-network.org/reporting-guidelines/cheers/",
                "key_items": [
                    "Describe the study perspective, time horizon, and discount rate",
                    "Report the analytic model and all parameter sources with uncertainty",
                    "Report ICER and/or NMB with an acceptability curve",
                    "Conduct and report sensitivity analyses",
                ],
            },
            "bias_profile": {
                "selection_bias": {"risk": "Low", "detail": "Analytic cohorts are typically defined by the underlying trial or model population."},
                "information_bias": {"risk": "Moderate", "detail": "Cost and utility measurements can be incomplete or measured inconsistently."},
                "confounding": {"risk": "Moderate", "detail": "Effectiveness estimates carry the confounding of the underlying evidence base."},
                "performance_bias": {"risk": "Low", "detail": "Resource use assumptions can differ across settings and providers."},
                "detection_bias": {"risk": "Low", "detail": "Outcome measurement follows the underlying clinical evidence."},
                "attrition_bias": {"risk": "Moderate", "detail": "Missing cost/utility data and extrapolation beyond trial follow-up."},
                "reporting_bias": {"risk": "Moderate", "detail": "Selective results (e.g., base-case only) can obscure uncertainty."},
                "lead_time_bias": {"risk": "N/A", "detail": "Not typically applicable."},
                "length_time_bias": {"risk": "N/A", "detail": "Not typically applicable."},
            },
        },
    },
    {
        "name": "N-of-1 Trial",
        "icon": "1️⃣",
        "aliases": ["Single-patient trial", "Single-case experimental design"],
        "evidence_pyramid": 2,
        "sections": {
            "definition": (
                "An **N-of-1 trial** studies a **single patient** who undergoes randomized, repeated "
                "crossovers (usually blinded) between an active treatment and a placebo or comparator. "
                "Each crossover yields a within-patient outcome difference, and the paired results indicate "
                "whether the treatment works for that individual — making it the most rigorous way to "
                "personalize therapy."
            ),
            "when_to_use": (
                "- The condition is **chronic and stable** so that treatments can be switched repeatedly\n"
                "- The treatment has a **rapid onset and waning** so effects are seen within each block\n"
                "- A **measurable outcome** is available for each period\n"
                "- There is genuine **ambiguity about whether the treatment helps** this patient\n"
                "- Multiple alternatives need to be compared **within one person**"
            ),
            "causal_inference": (
                "Random allocation of block order within the individual, combined with blinding, supports a "
                "**within-person causal** conclusion. Because the same person serves as their own control, "
                "time-invariant confounders are automatically balanced. The main threat to validity is "
                "**carryover bias** (a washout period is needed) and **period effects** if the condition "
                "changes across the trial."
            ),
            "assumptions": [
                "There is **no substantial carryover** of treatment effect between periods, or adequate washout is used",
                "The condition is **stable** enough that period effects are small and adjustable",
                "Blinding of both the patient and the assessor is feasible",
                "The outcome is **repeatable and sensitive** to the treatment difference",
            ],
            "statistical_considerations": (
                "Each pair yields a within-patient difference; the **paired t-test** evaluates whether the "
                "mean difference differs from zero. Report the mean difference d-bar, its standard error, "
                "and a confidence interval rather than relying solely on a p-value. Pooling across several "
                "N-of-1 trials (as in aggregate N-of-1 studies) improves precision and external validity."
            ),
            "software_notes": (
                "Use a paired t-test on the within-patient differences: in R `t.test(diff)`; in Python "
                "`scipy.stats.ttest_rel` on the paired outcomes. For small k, consider a sign or "
                "randomization test, and report a within-patient effect size."
            ),
            "worked_example": (
                "A patient with chronic pain completes **10 pairs** comparing active treatment with placebo. "
                "Mean within-patient difference = **1.5** points; SD = **2.1**. "
                "\n\nSE = 2.1 / sqrt(10) = 0.66; t = 1.5 / 0.66 = **2.27**. "
                "\n\nWith 9 degrees of freedom the two-sided p-value is about **0.05**, providing modest "
                "evidence that this patient benefits from the active treatment."
            ),
            "pitfalls": [
                "Inadequate washout producing carryover that mimics a treatment effect",
                "Unblinded assessments biasing the reported differences",
                "Too few pairs to distinguish a real effect from within-patient variability",
                "Drawing general conclusions from a single patient's result",
            ],
            "further_reading": [
                "CONSORT extension for N-of-1 trials (CENT)",
                "Gabler NB, et al. N-of-1 trials in medical practice",
                "Lillie EO, et al. The N-of-1 clinical trial",
            ],
            "reporting_guideline": {
                "name": "CENT",
                "url": "https://www.equator-network.org/reporting-guidelines/consort-extension-for-n-of-1-trials-cent/",
                "key_items": [
                    "Describe the treatment, comparator, blinding, and washout",
                    "Report the number of crossovers/pairs and the planned analysis",
                    "Report the within-patient mean difference with CI",
                    "State whether the result is for the individual, not population",
                ],
            },
            "bias_profile": {
                "selection_bias": {"risk": "N/A", "detail": "No between-person sampling; single patient."},
                "information_bias": {"risk": "Moderate", "detail": "Blinding reduces bias, but subjective outcome measurement remains."},
                "confounding": {"risk": "Low", "detail": "Same person controls; only time-varying confounders remain."},
                "performance_bias": {"risk": "Moderate", "detail": "Co-interventions may change across periods if the patient is unblinded."},
                "detection_bias": {"risk": "Moderate", "detail": "Unblinded assessment biases outcome measurement."},
                "attrition_bias": {"risk": "Low", "detail": "Single patient; dropout ends the trial rather than creating imbalance."},
                "reporting_bias": {"risk": "Low", "detail": "Few outcomes; still, pre-specify the primary endpoint."},
                "lead_time_bias": {"risk": "N/A", "detail": "Not applicable."},
                "length_time_bias": {"risk": "N/A", "detail": "Not applicable."},
            },
        },
    },
    {
        "name": "Case-Crossover Study",
        "icon": "🔀",
        "aliases": ["Case-crossover design"],
        "evidence_pyramid": 3,
        "sections": {
            "definition": (
                "A **case-crossover study** is used to study the effect of a **transient exposure** on an "
                "**acute event**. Each person who experiences the event serves as their own control: their "
                "exposure in the **hazard period** just before the event is compared with their exposure in "
                "one or more **control periods**. Because comparison is within a person, time-invariant "
                "confounders are automatically controlled."
            ),
            "when_to_use": (
                "- The exposure is **transient and intermittent** (e.g., an activity, weather, drug dose)\n"
                "- The outcome is **acute and sudden** (e.g., myocardial infarction, seizure, injury)\n"
                "- Confounding by **person-level** characteristics is a concern\n"
                "- The exposure can be **measured retrospectively** in brief time windows\n"
                "- You do not need a separate control group of unaffected individuals"
            ),
            "causal_inference": (
                "Each case is its own control, so **stable personal characteristics** (genetics, sex, "
                "chronic disease) are perfectly balanced. Causal inference rests on the assumption that the "
                "exposure in the control periods reflects the person's baseline hazard-period exposure "
                "propensity. Threats include **recall bias** (coupled with event recall), **temporal "
                "trends** in exposure, and **not using** an appropriate control-window selection."
            ),
            "assumptions": [
                "The exposure is **transient** and does not persist across the control windows",
                "The exposure's effect is **immediate** (no delayed effect spilling into control periods)",
                "Control periods are chosen to represent the person's **typical exposure**",
                "Exposure can be recalled or recorded **accurately** for short windows",
            ],
            "statistical_considerations": (
                "Data are summarized in **discordant pairs**: count b (exposed only in the hazard period) and "
                "c (exposed only in a control period). The conditional **matched-pairs odds ratio is b/c**, "
                "and SE(ln OR) = sqrt(1/b + 1/c). With multiple control periods use conditional logistic "
                "regression or Mantel–Haenszel-type estimators."
            ),
            "software_notes": (
                "Enter the discordant-pair counts b and c. The OR = b/c and its log standard error "
                "sqrt(1/b + 1/c) give the 95% CI. For multiple control windows, use conditional logistic "
                "regression in R (`survival::clogit`) or Python (`statsmodels` discrete choice)."
            ),
            "worked_example": (
                "A study asks whether heavy physical exertion triggers myocardial infarction. Counts: **b = 40** "
                "cases exposed only during the hazard period and **c = 20** exposed only during a control period. "
                "\n\nOR = 40 / 20 = **2.0**. SE(ln OR) = sqrt(1/40 + 1/20) = 0.274. "
                "\n\n95% CI ≈ **e^(ln 2 ± 1.96 x 0.274) = (1.17, 3.42)**, indicating heavy exertion roughly "
                "doubles the odds of MI in the triggering window."
            ),
            "pitfalls": [
                "Carryover of the exposure into control periods, biasing the OR toward the null",
                "Recall bias where patients exaggerate exposure just before the event",
                "Ignoring temporal trends in exposure (e.g., seasonal patterns)",
                "Inappropriate control-window selection creating systematic exposure differences",
            ],
            "further_reading": [
                "Maclure M. The case-crossover design: a method for studying transient effects",
                "Mittleman MA, et al. Triggering of acute myocardial infarction by heavy exertion",
                "STROBE extension for case-crossover",
            ],
            "reporting_guideline": {
                "name": "STROBE",
                "url": "https://www.equator-network.org/reporting-guidelines/strobe/",
                "key_items": [
                    "Describe hazard and control period definitions",
                    "Report how exposure was measured/recalled in each window",
                    "Report discordant-pair counts and the matched OR with CI",
                    "State the within-person control design and its assumptions",
                ],
            },
            "bias_profile": {
                "selection_bias": {"risk": "Low", "detail": "All participants are cases; no external control group."},
                "information_bias": {"risk": "High", "detail": "Retrospective exposure recall is prone to recall bias."},
                "confounding": {"risk": "Low", "detail": "Within-person design controls stable personal confounders."},
                "performance_bias": {"risk": "N/A", "detail": "No intervention assigned."},
                "detection_bias": {"risk": "Low", "detail": "Outcome is the acute event defining case status."},
                "attrition_bias": {"risk": "Low", "detail": "Case-only, minimal follow-up."},
                "reporting_bias": {"risk": "Moderate", "detail": "Control-window selection and exposure windows can be selectively chosen."},
                "lead_time_bias": {"risk": "Low", "detail": "Relevant if event timing vs exposure window is mis-specified."},
                "length_time_bias": {"risk": "N/A", "detail": "Not applicable."},
            },
        },
    },
    {
        "name": "Network Meta-Analysis",
        "icon": "📡",
        "aliases": ["NMA", "Mixed treatment comparison"],
        "evidence_pyramid": 1,
        "sections": {
            "definition": (
                "A **network meta-analysis (NMA)** simultaneously compares three or more treatments using both "
                "**direct evidence** (trials comparing two treatments) and **indirect evidence** (comparing "
                "two treatments through a common comparator). When only pairwise comparisons against a common "
                "comparator C exist, the **Bucher method** derives an indirect A-vs-B comparison on the log "
                "scale with adjusted variance."
            ),
            "when_to_use": (
                "- You need to compare or **rank three or more competing treatments**\n"
                "- Several treatments share a **common comparator**, enabling indirect evidence\n"
                "- Head-to-head trials of all pairs are **absent or sparse**\n"
                "- You want to **pool direct and indirect evidence** and estimate relative rankings\n"
                "- The trials are similar enough across populations and outcomes to combine"
            ),
            "causal_inference": (
                "NMA preserves randomization **within each trial** and combines effects across trials, but "
                "causal interpretation of indirect comparisons assumes the **consistency of transitivity**: "
                "the A-vs-C and B-vs-C comparisons are clinically and methodologically similar so that "
                "A-vs-B can be validly derived. The strongest evidence comes from a coherent network with "
                "direct and indirect estimates in agreement."
            ),
            "assumptions": [
                "**Transitivity**: pairwise comparisons are clinically and methodologically similar",
                "**Consistency** between direct and indirect estimates",
                "Trials are comparable in population, interventions, and outcome definition",
                "No important **effect-modifying** differences across the comparisons",
            ],
            "statistical_considerations": (
                "The **Bucher (indirect) method** gives, on the log scale, ln OR(AB) = ln OR(AC) − ln OR(BC), "
                "with variance SE² = SE(AC)² + SE(BC)². A full NMA fits a single model across the whole "
                "network, allowing ranking (SUCRA) and handling of multi-arm trials; report the between-study "
                "heterogeneity and assess consistency."
            ),
            "software_notes": (
                "In R use `netmeta` (frequentist, including Bucher adjustment) or `gemtc` (Bayesian JAGS). "
                "In Python, Bayesian packages such as PyMC can fit a network model. Always report "
                "heterogeneity and inconsistency diagnostics."
            ),
            "worked_example": (
                "Treatment A vs C: ln OR = 0.405 (OR 1.5). Treatment B vs C: ln OR = −0.223 (OR 0.8). "
                "\n\nIndirect ln OR(A vs B) = 0.405 − (−0.223) = 0.628, so **OR(A vs B) = e^0.628 = 1.87**. "
                "\n\nA full network meta-analysis would also pool the direct estimates and assess consistency "
                "before using the indirect comparison."
            ),
            "pitfalls": [
                "Breaching transitivity/consistency and reporting biased indirect effects",
                "Ignoring between-study heterogeneity",
                "Over-interpreting SUCRA rankings as clinically meaningful effect sizes",
                "Omitting closed-loop (direct vs indirect) inconsistency checks",
            ],
            "further_reading": [
                "PRISMA-NMA extension",
                "Salanti G. Indirect and mixed-treatment comparison, network, or multiple-treatments meta-analysis",
                "Higgins JP, et al. Consistency and inconsistency in network meta-analysis",
            ],
            "reporting_guideline": {
                "name": "PRISMA-NMA",
                "url": "https://www.equator-network.org/reporting-guidelines/prisma-nma/",
                "key_items": [
                    "Present the network geometry and characteristics of included trials",
                    "Report direct, indirect, and network estimates",
                    "Assess and report consistency/transitivity",
                    "Report heterogeneity and treatment rankings with uncertainty",
                ],
            },
            "bias_profile": {
                "selection_bias": {"risk": "Moderate", "detail": "Depends on the selection/publication of constituent trials."},
                "information_bias": {"risk": "Low", "detail": "Aggregates trial-level (mostly blinded) outcome data."},
                "confounding": {"risk": "Low", "detail": "Inherits randomisation of constituent trials; confounding only from indirect comparison assumptions."},
                "performance_bias": {"risk": "Moderate", "detail": "Inherits any performance bias from included trials."},
                "detection_bias": {"risk": "Moderate", "detail": "Inherits any outcome-assessment bias from included trials."},
                "attrition_bias": {"risk": "Moderate", "detail": "Inherits differential dropout from constituent trials."},
                "reporting_bias": {"risk": "High", "detail": "Publication and selective-reporting bias can distort the network."},
                "lead_time_bias": {"risk": "N/A", "detail": "Not applicable."},
                "length_time_bias": {"risk": "N/A", "detail": "Not applicable."},
            },
        },
    },
    {
        "name": "Difference-in-Differences (Natural Experiment)",
        "icon": "📉",
        "aliases": ["DiD", "Difference in differences"],
        "evidence_pyramid": 2,
        "sections": {
            "definition": (
                "**Difference-in-differences (DiD)** is a quasi-experimental design used with **natural "
                "experiments** (policy changes, roll-outs, exogenous shocks). It compares the **change in "
                "outcome over time** in an exposed/treated group with the **concurrent change** in an "
                "unexposed comparison group. Differencing removes any time trend shared by both groups, "
                "isolating the intervention's effect."
            ),
            "when_to_use": (
                "- A **policy, law, or roll-out** changes exposure at clearly defined times\n"
                "- You cannot randomize but there is a **plausible comparison group**\n"
                "- Both groups share **parallel pre-treatment trends**\n"
                "- You have **pre- and post- outcome data** for both groups\n"
                "- You want to remove time-invariant differences between groups"
            ),
            "causal_inference": (
                "DiD estimates a causal effect by assuming the treated group would have followed the same "
                "path as the comparison group in the **absence** of the intervention (**parallel trends**). "
                "It removes time-invariant confounders but remains biased if the groups have **different "
                "trends** or the treatment is chosen based on outcome dynamics. The key validity check is "
                "pre-treatment trend parallelism."
            ),
            "assumptions": [
                "The **parallel-trends assumption** holds (trends would be parallel absent the intervention)",
                "No **confounding time-varying** changes coincide with the intervention in one group only",
                "The intervention is the **only** thing that changes differentially between groups",
                "Stable composition of the groups (no differential migration/attrition)",
            ],
            "statistical_considerations": (
                "The canonical estimator is δ = (Y-bar_T,post − Y-bar_T,pre) − (Y-bar_C,post − Y-bar_C,pre), "
                "obtained from an interaction term in a two-way fixed-effects (group × time) regression. Use "
                "**clustered standard errors** at the treatment-unit level and test parallel pre-trends; "
                "consider event-study plots and robustness to staggered adoption."
            ),
            "software_notes": (
                "Enter the pre/post means for the treated and comparison groups. DiD = change_treated − "
                "change_comparison. For inference use regression with group and time fixed effects and "
                "cluster-robust standard errors (R: `fixest`/`did`; Python: `linearmodels` or `statsmodels`)."
            ),
            "worked_example": (
                "A state raises the minimum wage. Mean outcome: treated pre = 50, treated post = 62; "
                "comparison pre = 50, comparison post = 52. "
                "\n\nChange in treated = +12; change in comparison = +2. "
                "\n\nDiD = 12 − 2 = **+10 percentage points**, the intervention's estimated effect after "
                "removing the common +2 trend."
            ),
            "pitfalls": [
                "Violating parallel pre-trends and attributing differential trends to the treatment",
                "Using default (non-clustered) standard errors",
                "Interpreting DiD causally when treatment timing is endogenous",
                "Ignoring staggered adoption and heterogeneous treatment effects",
            ],
            "further_reading": [
                "Card D, Krueger AB. Minimum wages and employment (classic DiD)",
                "Goodman-Bacon A. Difference-in-differences with variation in treatment timing",
                "Ortega FJ. Reflection on a recent causal-inference text",
            ],
            "reporting_guideline": {
                "name": "STROBE (adapted)",
                "url": "https://www.equator-network.org/reporting-guidelines/strobe/",
                "key_items": [
                    "Describe the natural experiment and assignment mechanism",
                    "Show pre-treatment trends and the parallel-trends test",
                    "Report the DiD estimate with clustered SEs and event-study plot",
                    "Discuss threats to parallel trends and robustness checks",
                ],
            },
            "bias_profile": {
                "selection_bias": {"risk": "Moderate", "detail": "Group membership is non-random; selection into treatment by policy."},
                "information_bias": {"risk": "Low", "detail": "Outcomes typically from administrative/survey data measured consistently."},
                "confounding": {"risk": "High", "detail": "Time-varying confounders coinciding with the policy threaten validity."},
                "performance_bias": {"risk": "Moderate", "detail": "Co-interventions may differ across groups over the study window."},
                "detection_bias": {"risk": "Low", "detail": "Outcome definitions usually stable across groups/time."},
                "attrition_bias": {"risk": "Moderate", "detail": "Differential migration or panel dropout across groups."},
                "reporting_bias": {"risk": "Moderate", "detail": "Specification search over pre-trends and controls."},
                "lead_time_bias": {"risk": "N/A", "detail": "Not typically applicable."},
                "length_time_bias": {"risk": "N/A", "detail": "Not typically applicable."},
            },
        },
    },
    {
        "name": "Decision-Analytic (Markov) Modeling",
        "icon": "📊",
        "aliases": ["State-transition model", "Markov cohort model"],
        "evidence_pyramid": 3,
        "sections": {
            "definition": (
                "A **decision-analytic (Markov) model** simulates the health and cost consequences of "
                "alternative strategies by tracking a hypothetical **cohort** through mutually exclusive "
                "**health states** across successive **cycles** (e.g., years). Each cycle multiplies the "
                "state vector by a transition matrix P and accumulates utilities (QALYs) and costs, "
                "producing total QALYs and cost for each strategy."
            ),
            "when_to_use": (
                "- The disease evolves through **discrete, mutually exclusive states** over time\n"
                "- Disease **recurs or progresses** and cannot be captured by one-time decision trees\n"
                "- You need **long-horizon** extrapolation of costs and QALYs\n"
                "- Evaluating **cost-effectiveness** of chronic-disease interventions (HTA)\n"
                "- You need **lifetime** outcomes from short-term trial data"
            ),
            "causal_inference": (
                "The model combines **efficacy parameters** from the best available evidence (e.g., RCTs) "
                "with **transition probabilities** estimated from observational data. Causal validity "
                "hinges on the credibility of the input effect estimates and on the structural assumptions "
                "of the model (state definitions, cycle length, memoryless property). Results are "
                "scenario-based projections, not direct causal estimates."
            ),
            "assumptions": [
                "States are **mutually exclusive and exhaustive**",
                "The process is **memoryless (Markov)**: transition probabilities depend only on current state",
                "A fixed **cycle length** with probabilities appropriately converted from rates",
                "Transition probabilities, utilities, and costs are **unbiased** and applicable",
                "The **time horizon** is long enough to capture all relevant costs and effects",
            ],
            "statistical_considerations": (
                "The state vector updates as newstate = oldstate × P, with total QALYs = Σ (utility × alive) "
                "and cost = Σ (cost × alive) over cycles. Discount future outcomes, convert rates to "
                "probabilities for the cycle length (p = 1 − e^(−rt)), and run **probabilistic sensitivity "
                "analysis** to propagate parameter uncertainty. Use half-cycle correction where appropriate."
            ),
            "software_notes": (
                "Implement as a matrix or microsimulation. In R use `heemod`/`hesim`; in Python use NumPy to "
                "iterate the state vector, then resample parameters for PSA. Report discounted QALYs, cost, "
                "and ICER with an acceptability curve."
            ),
            "worked_example": (
                "A cohort starts **100% well**. Each annual cycle: 10% of well become diseased and 2% die; "
                "of diseased, 15% recover to well and 5% die; utilities 1.0 (well) and 0.6 (diseased); costs "
                "5 and 20 per cycle. `cycles = 20`. "
                "\n\nThe widget iterates the state vector monthly-averaged per cycle and accumulates total "
                "QALYs, total cost, mean alive-per-cycle (survival), and the proportion dead. Run a "
                "probabilistic version for decision-making."
            ),
            "pitfalls": [
                "Using a cycle length inconsistent with the transition probabilities",
                "Forgetting discounting, inflating downstream costs/QALYs",
                "Assuming Markov memorylessness when history matters",
                "Treating model outputs as precise rather than uncertainty-laden projections",
            ],
            "further_reading": [
                "ISPOR-SMDM Modeling Good Research Practices",
                "Briggs A, Claxton K, Sculpher M. *Decision Modelling for Health Economic Evaluation*",
                "Sonnenberg FA, Beck JR. Markov models in medical decision making",
            ],
            "reporting_guideline": {
                "name": "ISPOR-SMDM / CHEERS",
                "url": "https://www.equator-network.org/reporting-guidelines/cheers/",
                "key_items": [
                    "Describe the model structure, states, and cycle length",
                    "Justify transition probabilities, utilities, and costs with sources",
                    "Report results with discounting and uncertainty (PSA)",
                    "Conduct and report structural and one-way sensitivity analyses",
                ],
            },
            "bias_profile": {
                "selection_bias": {"risk": "Low", "detail": "Simulated cohort; bias inherits from source evidence."},
                "information_bias": {"risk": "Moderate", "detail": "Transition/utility/cost parameter estimates can be biased by measurement."},
                "confounding": {"risk": "Moderate", "detail": "Parameter estimates often come from observational sources."},
                "performance_bias": {"risk": "Low", "detail": "Structural assumptions determine model behaviour."},
                "detection_bias": {"risk": "Low", "detail": "Outcomes follow modelled state definitions."},
                "attrition_bias": {"risk": "Low", "detail": "Simulated cohort has no attrition beyond modelled death."},
                "reporting_bias": {"risk": "Moderate", "detail": "Model structure and parameters are analyst choices; transparency required."},
                "lead_time_bias": {"risk": "N/A", "detail": "Not typically applicable."},
                "length_time_bias": {"risk": "N/A", "detail": "Not typically applicable."},
            },
        },
    },
    {
        "name": "Adaptive / Platform Trial",
        "icon": "🔄",
        "aliases": ["Adaptive design", "Platform trial", "Master protocol"],
        "evidence_pyramid": 1,
        "sections": {
            "definition": (
                "An **adaptive / platform trial** uses **pre-planned, data-driven modifications** to trial "
                "features in response to accumulating interim data while preserving statistical validity. "
                "Examples include **group-sequential stopping**, **alpha spending**, **dropping or adding "
                "arms** (platform/master protocols), **sample-size re-estimation**, and **response-adaptive "
                "randomization**. The adaptation rules are fixed in advance so type-I error is controlled."
            ),
            "when_to_use": (
                "- A **master protocol** tests multiple treatments (platform) against a common control\n"
                "- Early signals warrant **interim stopping** for efficacy or futility\n"
                "- The treatment landscape is **uncertain** and may justify sample-size re-estimation\n"
                "- **Response-adaptive randomization** toward promising arms is desirable\n"
                "- Ethical or practical reasons favor smaller trials or fewer patients on inferior arms"
            ),
            "causal_inference": (
                "Adaptive trials remain randomized, so the **within-trial causal** comparison is preserved. "
                "The complication is that the trial data are used both to adapt and to test, which can "
                "inflate type-I error if the adaptivity is not properly accounted for in the analysis "
                "(hence pre-specified alpha-spending functions). Results are interpreted as a family of "
                "adaptive decisions rather than a single fixed design."
            ),
            "assumptions": [
                "All adaptation rules are **pre-specified** in the protocol",
                "The analysis **accounts for** the adaptivity (alpha spending, group-sequential boundaries)",
                "Interim analyses are performed by an **independent** data monitoring committee",
                "The platform uses a **shared control** with pre-defined arm-selection rules",
            ],
            "statistical_considerations": (
                "Interim analyses use **group-sequential boundaries** or **error-spending functions** "
                "(e.g., O’Brien–Fleming, alpha spending) to preserve overall type-I error. Response-adaptive "
                "randomization changes allocation ratios toward promising arms and requires special "
                "estimators. Operating characteristics (power, error rates, bias) are established by "
                "**simulation** rather than a single closed-form formula."
            ),
            "software_notes": (
                "No single formula applies; use dedicated platforms. In R, `rpact` and `gsDesign` implement "
                "group-sequential designs; `adaptTest` and `escalation`/`pocrm` cover response-adaptive "
                "and phase I designs. Establish operating characteristics by Monte Carlo simulation."
            ),
            "worked_example": (
                "A platform trial enrolls a shared control and adds/drops experimental arms as data accrue. "
                "The primary analysis uses an **O’Brien–Fleming alpha-spending** boundary with 3 planned "
                "interim looks. Because stopping rules, allocation ratios, and arm set are all adaptive, "
                "the trial has **no single outcome formula** — its validity is established by simulating "
                "the whole adaptive procedure under the protocol's pre-specified rules."
            ),
            "pitfalls": [
                "Post-hoc (unplanned) adaptations that inflate type-I error",
                "Unadjusted analyses after response-adaptive randomization",
                "Overly complex designs that are impractical or poorly understood",
                "Ignoring the need for simulation-based operating characteristics",
            ],
            "further_reading": [
                "FDA. *Adaptive Designs for Clinical Trials of Drugs and Biologics* (2019)",
                "Bhatt DL, Mehta C. Adaptive designs in clinical trials",
                "Collignon O, et al. Current statistical considerations and regulatory perspectives",
            ],
            "reporting_guideline": {
                "name": "CONSORT (with adaptive extension)",
                "url": "https://www.equator-network.org/reporting-guidelines/consort/",
                "key_items": [
                    "Pre-specify all adaptation rules and the analysis plan",
                    "Report the alpha-spending/boundary used and any interim looks taken",
                    "Report all arms added/removed and the final recruitment by arm",
                    "Provide simulation-based operating characteristics",
                ],
            },
            "bias_profile": {
                "selection_bias": {"risk": "Low", "detail": "Randomization retained across adaptations; risk from interim alerts."},
                "information_bias": {"risk": "Low", "detail": "Standardized, often blinded data collection."},
                "confounding": {"risk": "Low", "detail": "Randomization within the master protocol."},
                "performance_bias": {"risk": "Moderate", "detail": "Changes in arms/allocation can alter co-interventions over time."},
                "detection_bias": {"risk": "Moderate", "detail": "Interim feedback may influence outcome assessment if unblinded."},
                "attrition_bias": {"risk": "Moderate", "detail": "Long-running platforms can accumulate differential dropout."},
                "reporting_bias": {"risk": "High", "detail": "Selective reporting of arms or interim results distorts the family of decisions."},
                "lead_time_bias": {"risk": "N/A", "detail": "Not typically applicable."},
                "length_time_bias": {"risk": "N/A", "detail": "Not typically applicable."},
            },
        },
    },
]
