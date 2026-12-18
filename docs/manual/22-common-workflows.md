# 22. Common study workflows

This article puts the manual's pieces together into start-to-finish recipes
for common study questions. Each recipe suggests a path; adjust it to your
protocol and pre-specified analysis plan.

For each workflow remember the recurring good practices:

1. **Import or type the data**, then set labels, types and missing-value codes
   in **Variable View**.
2. Press **Check data** to catch data-quality problems before analysis.
3. Run the **assumptions/diagnostics** that suit the method; read
   **Validity & assumptions** on every result.
4. Decide **missing-data handling** (drop vs multiple imputation) before
   fitting models.
5. Read effect sizes with confidence intervals, not only p-values.
6. Put your outputs in the **Report**; save a **`.mishkah` project** and use
   **Verify** when reopening.

## 1. Two independent groups, numeric outcome

*Question: does the outcome differ between two groups?*

1. Import data; check `group` is categorical (two levels) and `outcome` is
   numeric (**Variable View**).
2. Open **Analyze → Parametric → Student's t-test (Independent)**.
3. Enter the test variable and grouping variable. Run.
4. If **Validity & assumptions** flags unequal variances, run the suggested
   **Welch's t-test**; if small groups and non-normality are flagged, consider
   **Mann-Whitney U** from **Non-parametric**.
5. Add the result tables to the **Report** (or add **Table 1** from **Curated**
   to describe both groups).
6. Optional: **Graph Builder → Box Plot** or **Means Plot (CI)** for the
   figure; **Publication figure → Add to report**.

See [Choosing the right analysis](09-choosing-an-analysis.md) and
[Reading results](04-reading-results.md).

## 2. Three or more groups

1. Open **One-way ANOVA** (**Parametric**). Add the numeric outcome and
   categorical factor.
2. Check the caution panel: unequal variances → Welch ANOVA; non-normal
   distributions with small groups → **Kruskal-Wallis**.
3. Open the **post-hoc** comparisons in the result (Tukey HSD default;
   choose another adjustment if needed). Report the overall test and adjusted
   pairwise comparisons.
4. For a second factor, interactions or a covariate use **Linear Models** in
   the model builder: enter the response, factors, covariates and let it build
   terms (or type `A*B`). See
   [Building regression models](11-model-builder.md).
5. Plot means with CIs using **Means Plot (CI)** or **Interval Plot**.

## 3. Paired or repeated measurements

*Question: did the outcome change within the same subjects?*

1. For two time points: **Paired t-test** (or **Wilcoxon signed-rank** that
   does not assume normality).
2. For three or more repeated measures with complete balanced data: repeated
   measures ANOVA / mixed models. For missing visits, dropout or time-varying
   covariates, use **Mixed Models** in the model builder:
   - response: outcome;
   - factors/covariates: treatment, visit, baseline;
   - **Grouping variables**: subject id;
   - **Repeated measure**: visit/time;
   - choose a residual **covariance** structure if you are fitting an MMRM
     (for example unstructured or AR(1)).
3. Handle missing data via **Multiple imputation** in the model dialog when
   appropriate; the result pools estimates.
4. Check the repeated-measures assumptions and read the tests of fixed effects
   and estimated marginal means.
5. Plot group means with **Means Plot (CI)** or individual trajectories with
   **Paired (Before-After) Plot** / **Slope Chart**.

## 4. Regression and prediction models

*Question: which predictors are associated with an outcome, and how well does
the model predict?*

1. **Choose the dialog by outcome:**
   - continuous → **Linear Models**;
   - binary → **Generalized Linear Models** (binomial; logistic/probit);
   - count → **GLM** (Poisson or negative binomial, with an exposure offset if
     rates);
   - time-to-event → **Survival Models** (Cox);
   - clustered or repeated → **Mixed Models**, **Generalized Mixed Models** or
     **GEE**.
2. Fill roles (response, factors, covariates). Leave **Model terms** blank for
   all interactions plus covariates, or type your model formula (`A*B + age`).
   Use **Hierarchical blocks** if you want stepwise incremental models.
3. Set the options to match your protocol or reporting convention: Type III
   sums of squares is the common default; choose **Use the defaults of**
   SPSS/SAS/Stata/R if replicating one of those packages (read the result's
   note about conventions that cannot be matched).
4. Choose **Missing data**: listwise or **Multiple imputation** (pooled by
   Rubin's rules), set m/iterations/seed, optional MNAR sensitivity.
5. Run and read:
   - **Tests of model effects**, coefficient table with CI and p;
   - factor coding footnote;
   - **Estimated marginal means** / pairwise comparisons if requested;
   - model fit (AIC/BIC) and warnings;
   - for a predictive model, evaluate discrimination/calibration:
     **Calibration Assessment** or **Calibration Curve**, and **Decision Curve
     Analysis** for clinical utility.
6. Save predicted values/residuals if needed via the checkboxes.
7. Add tables to the report; use **Copy code** for the R script.

## 5. Categorical association and surveys

1. For two categorical variables: **Categorical → Chi-Square Test of
   Independence**, or **Fisher's Exact Test** / **Fisher–Freeman–Halton** if
   expected counts are small. Report counts and row/column percentages
   (**Tabulation → Cross-Tabulation** or **Explore & Describe**).
2. For **multiple-response** questions:
   - define the set in **Variable View → Multiple-response sets…**;
   - run **Multiple Response Frequencies** / **Crosstabs**.
   Remember both are unweighted; report **% of Responses** and **% of Cases**
   separately.
3. For a **survey**:
   - design and draw the sample (**Data Preparation → Draw a Sample (new
     dataset)**: simple, stratified, systematic or cluster; keep the seed);
   - if weights are needed, set **Weight Cases** on the Data Preparation
     dialog or use **Complex Samples** analyses with the generated
     `sample_weight` and design columns;
   - for planning, use the **Survey Sample Size** calculator in **Power &
     Sample Size**.
4. Check data/readiness and whether **Select Cases** or **Split File** are on
   before interpreting the results.

## 6. Diagnostic accuracy

1. Ensure the reference condition is binary (`0/1` or labelled categories)
   and the index test is binary or continuous as appropriate.
2. **Analyze → Prediction & Accuracy**:
   - binary test → **Sensitivity & Specificity Analysis**;
   - continuous score → **ROC Curve Analysis** (AUC and curve);
   - cut-offs → **Optimal ROC Cut-off** (Prediction & Accuracy) or **ROC
     Criterion Analysis** (Advanced / Specialized → Diagnostic Accuracy); set
     prevalence for predictive values.
3. For calibration/clinical utility, run **Calibration Assessment** (binary
   outcome + predictor), **Hosmer-Lemeshow Test** or **Decision Curve
   Analysis**.
4. Check spectrum bias and whether the cut-off was pre-specified; report
   sensitivity/specificity with CIs, predictive values at a stated prevalence,
   and likelihood ratios.
5. Add **Tabulation → Diagnostic Accuracy** or the analysis tables to the
   report.

See [Clinical, diagnostic and survival analysis](14-clinical-and-diagnostic-analysis.md).

## 7. Survival study

1. Data needs `time` (to event or censoring) and `event` (1 = event, 0 =
   censored), plus optional group/covariates.
2. Unadjusted: **Kaplan-Meier Survival Analysis** and **Log-Rank Test**.
3. Adjusted: **Analyze → Advanced / Specialized → Survival Models** (Cox):
   time, event status, event value if needed, factors/covariates, optional
   strata/cluster/subject id; choose tied-time method and enable the
   proportional-hazards check.
4. Check the events-per-variable caution (fewer than 10 events is fragile).
5. Plot **Kaplan-Meier Plot** (Graph Builder) or the result figure and add to
   the report.

## 8. Reliability and agreement

1. Define the question: consistency between raters/measurements (ICC, kappa)
   or agreement between two numeric methods (Bland–Altman, regression
   comparison).
2. From **Reliability & Agreement**:
   - categorical: **Cohen's Kappa**, **Weighted Kappa** or **Fleiss' Kappa**;
   - continuous: **ICC**, **Bland-Altman Analysis**;
   - method comparison: **Passing-Bablok Regression**, **Deming Regression**,
     or **Method Comparison Report (CLSI EP09: Bland–Altman, Passing–Bablok,
     Deming)** from **Advanced / Specialized**.
3. Report the estimate with CI and the underlying table; kappa/ICC depend on
   between-subject spread and prevalence.
4. Add the result and the corresponding **Tabulation → Agreement Tables** to
   the report.

## 9. Meta-analysis

1. Open **Meta-Analysis**; confirm the R runtime chip is ready.
2. Choose the **Input mode**, **Effect measure** and fill the study table (or
   import RevMan CSV).
3. Run **Pooled effect + forest plot**, **Heterogeneity**, and
   **Publication bias (funnel / Egger / Begg / trim-fill)** and **Sensitivity (leave-one-out, cumulative)** as appropriate.
4. For advanced questions choose **Subgroup analysis**, **Meta-regression**,
   **Network meta-analysis**, **Diagnostic accuracy**, **Dose–response**,
   **Risk of bias** or **GRADE**.
5. Save the **Reproducible R script**; add the forest plot and tables to the
   report.

## 10. Quality improvement / DOE

1. Monitoring: **X̄-R / X̄-S / I-MR** control charts with run rules; establish
   stability.
2. Capability: **Process Capability** after stability, with specification
   limits; **Gage R&R** to check measurement variation first if needed.
3. Experiment: generate the run sheet on **Design of Experiments**, **Create
   dataset**, run the experiment and record responses, then analyse with
   **Factorial Design Analysis**, **Response Surface Analysis** or **Taguchi
   Analysis**.
4. Add tables and **Capability Histogram** / **Control chart** figures to the
   report.

## 11. Quick exploration in Data Tables

For a small entered dataset (for example a classroom example or extracted
summary from a paper), use **Data Tables**: choose the layout (Column, XY,
Grouped, Contingency, Survival, Parts of whole, Multiple variables, Nested),
type the values, and read the analyses suggested by the layout as they update.
Use **Open in Data** when you need the full Analyze catalogue.

## 12. Planning a study

1. Choose the test/endpoint with **Test Finder**.
2. Plan sample size/power with **Power & Sample Size** (or **Trial Design**
   for group-sequential, cluster, stepped-wedge, prediction-model and
   simulation-based designs).
3. For epidemiology sample sizes use **Study Designs → Epi Calculator**.
4. Keep the chosen analysis and sample-size inputs in the project notes and
   report the software/version used.

## Final checklist for any workflow

- [ ] Data checked (**Check data**); labels and missing codes defined.
- [ ] Analysis matches the design and outcome type.
- [ ] Assumptions checked; cautions read and addressed.
- [ ] Effect size, confidence interval and p-value reported together.
- [ ] Multiple comparisons handled where relevant.
- [ ] Missing data handled and described.
- [ ] Figures and tables in **Report**, references added, file exported.
- [ ] `mishkah` project saved; **Verify** passes on reopening.
- [ ] Code copied or R script exported if the analysis must be reproducible
      elsewhere.

Next article: [23. Coming from SPSS, Stata, R or SAS](23-migrating-from-spss-stata-sas-r.md).
