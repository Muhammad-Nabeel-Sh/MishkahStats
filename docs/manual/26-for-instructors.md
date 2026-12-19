# 26. For instructors

Mishkah Stats works offline on a single computer with the engine and R
runtime bundled, which makes it practical for teaching labs, flipped
classrooms and self-study. This article collects the classroom-ready
material built into the app.

## The course kit

`docs/course/` contains 30 labs of about one teaching hour each. They use only
the datasets bundled with the app (a few use small synthetic datasets that the
app generates itself), so there are no files to distribute. The full list, with
the dataset and level of each lab, is in the [course kit index](../course/README.md).
A sample:

| Lab | Topic | Dataset |
|---|---|---|
| [Lab 1: comparing two groups](../course/lab1-comparing-groups.md) | Student's vs Welch's t-test, confidence intervals, effect sizes, assumptions | `mtcars` (fuel economy by transmission) |
| [Lab 2: regression and its checks](../course/lab2-regression.md) | Multiple regression, interpreting coefficients, residual diagnostics | `mtcars` (`mpg` on weight and horsepower) |
| [Lab 3: survival analysis](../course/lab3-survival.md) | Kaplan–Meier curves, censoring, hazard ratios, proportional hazards | `lung` (NCCTG) |
| [Lab 8: one-way ANOVA](../course/lab08-one-way-anova.md) | ANOVA and post-hoc comparisons | `clinical_example` |
| [Lab 21: meta-analysis](../course/lab21-meta-analysis.md) | From question to forest plot | `bcg_meta` |
| [Lab 26: SPC and process capability](../course/lab26-spc-and-capability.md) | Control charts and capability indices | `spc_subgroups`, `spc_individuals` |

The other labs cover data quality, distributions, cleaning, categorical data,
ANOVA, correlation, regression models, mixed models, MMRM, competing risks,
diagnostic accuracy, agreement, psychometrics, IRT, Bayesian analysis, surveys,
Data Tables, validation, measurement systems and DOE, reporting, automation and
module authoring. The same material is also reachable inside the app: click
the logo to open **About**, which has **Course**, **Labs** and **Tutorials**
buttons.

Each lab states its learning goals, gives a step-by-step activity, asks
questions that require judgement (not just button pressing), and includes
answers computed with the app so an instructor can check students' numbers.

**Submitting and checking work.** Ask students to save the session as a
project (**Output → Save project…**, `.mishkah`) and hand it in. On the
instructor's copy, open the project and press **Verify: re-run every result**
on the Output page: the app reruns every analysis and reports which values are
identical, equal to 9 digits, different, failed or skipped. This checks
reproducibility directly rather than comparing screenshots.

## Bundled datasets

The app ships ready-made example datasets with metadata (domains,
descriptions, and the tests they suit):

- On first start, the launch prompt's **Use a built-in dataset** opens the
  dataset picker on **Example datasets**.
- On any page with a **Choose dataset** or **Dataset** picker (Analyze
  dialogs, Graph Builder, Data page, Report), switch to the bundled examples
  tab. Examples are sorted by domain (for example `mtcars`, `lung`, sample
  NHANES data and classroom datasets) and show tags and recommended tests.
- In the picker you can run a recommended test directly from the dataset
  card, or select the dataset and choose an analysis yourself.

Bundled datasets are ready-to-use examples: analyse them directly, and if you
change one, use **Reset to original** to restore it.

## Pages that work well in class

| Topic | Page / tool | Classroom use |
|---|---|---|
| Describing distributions | **Distributions** | Browse 26 interactive distributions; show density shapes, change parameters, use the probability calculator, **CLT Simulator**, **Distribution Overlay** and **Sampling Simulator** |
| Central limit theorem / sampling variability | **Distributions → CLT Simulator** | Set sample size and number of samples, turn on **Show Normal Fit**, and show the sampling distribution become normal as n grows |
| Visual intuition before a test | **Graph Explorer** | 76 interactive teaching graphs in 10 categories, each with controls and **Interpretation & Guidance** boxes (Interpretation, When to Use, Associated Tests, Common Mistake) |
| Choosing a test | **Test Finder** | Students answer the research objective and study characteristics; the ranked results explain reasons, caveats and guidance |
| Reading a method | **Test Catalog** and **Glossary** | Reference pages with assumptions, formulae, decision rules and interpretation; glossary definitions with formulas and cross-links |
| Study design / bias | **Study Designs** | Design Wizard, Bias Matrix, Bias Checklist and Epi Calculator |
| Power and sample size | **Power & Sample Size**, **Trial Design** | Power curves, sensitivity tables, and study-design calculators for planning exercises |
| Formula practice | **Data Tables** | Choose a layout (Column, Grouped, Contingency, Nested, Survival…), enter small datasets, and see the suggested analyses and results update as students type |
| Assumption checks | **Validity & assumptions** panel, **Assumptions & Diagnostics** | Ask students to predict which cautions appear and justify the alternative analysis |
| Reproducibility | **Output → Copy code**, **Step-by-step explanation**, **Verify** | Compare the app's derivation with a hand calculation; run the copied R/Python code; verify a submitted project |
| Scripting | **Script editor** | Teach Python or R with the SDK (`analyze()`, `sql()`, `table()`, `figure()`); 166 searchable examples are built in |
| Extending | **Modules** | Show how a packaged analysis (the weighted-kappa module) adds an analysis without changing the app |

Graph Explorer's 10 categories are **Distribution Plots**, **Comparison
Plots**, **Correlation Plots**, **Regression Plots**, **Diagnostic Accuracy
Plots**, **Agreement Plots**, **Multivariate Plots**, **Survival Analysis
Plots**, **Meta-Analysis Visualizations** and **Post-Hoc Plots**. Each graph
has its own controls and guidance boxes, so it can be projected and explored
live.

## Suggested lesson flows

**Sampling and the CLT (15 minutes).**
1. Open **Distributions → CLT Simulator**. Pick a skewed population, small
   sample size, a few samples; ask students to sketch the histogram of means.
2. Increase the number of samples, then vary sample size; turn on **Show
   Normal Fit**.
3. Compare with **Distributions → Distribution Overlay** and **Random Data
   Generator** for a follow-up activity.

**Choosing the right test (20 minutes).**
1. Ask students to bring a research question.
2. Use **Test Finder** in pairs; require them to explain the reasons and
   caveats shown for the top match, not just the name.
3. Open the matching **Test Catalog** page to check assumptions.
4. Debrief with the caution examples in
   [Choosing the right analysis](09-choosing-an-analysis.md).

**Assumptions in practice (Lab 1, 60 minutes).**
Use the course lab `mtcars` comparing automatic vs manual cars. Students run
the independent t-test, compare Student's and Welch's tests, read the effect
size, and tick **Bayesian** to see a Bayes factor alongside the p-value.

**Regression diagnostics (Lab 2, 60 minutes).**
Students fit `mpg` on `wt` and `hp` in **Linear Models**, interpret the
coefficients, inspect residual plots, and discuss what a normality test does
and does not tell them. The answer key includes the curvature finding and
**Copy code** for checking in R.

**Survival and censoring (Lab 3, 60 minutes).**
Students fit **Survival Models** on the `lung` data, compare Kaplan–Meier
medians by sex, read a hazard ratio, and check proportional hazards. The
discussion centres on censoring and why a median is preferable to a mean.

**Reproducible coursework (any lab).**
Students save `.mishkah` projects, include the report export and script, and
the instructor uses **Verify** to check that the saved numbers reproduce.
Encourage copying the **Step-by-step explanation** or **Copy code** into
submissions so the reasoning, not only the output, is visible.

## Practical notes for setting up a class

- **Offline and local.** Analyses run on the local engine and the bundled R
  runtime; no internet connection is needed after installation. The only
  online action is checking/downloading app updates (which can be turned off
  on the About screen).
- **No separate R or Python install.** The installed app includes what it
  needs; students only need the app.
- **Installers may warn.** Builds that are not code-signed can trigger
  Windows SmartScreen or macOS Gatekeeper warnings; follow your institution's
  software-install policy and verify the published installer checksum.
- **Data privacy.** No accounts or cloud; datasets and projects stay on the
  computer. If students use real human-subjects data, follow your ethics and
  data-governance rules; for exercises stick to bundled datasets or synthetic
  data created with **Distributions → Random Data Generator**.
- **Accessibility and language.** The interface is English only. Basic
  accessibility features (keyboard navigation, skip link, labelled controls,
  screen-reader data tables for figures) are present; a full screen-reader
  audit of every dialog is still pending. Plan alternative support where
  needed.
- **Updates change results?** Release notes record deliberate default changes
  (see [CHANGELOG.md](../../CHANGELOG.md) and
  [VALIDATION.md](../VALIDATION.md)). Tell students to record the version
  from **About** when submitting work; **Verify** will flag any changed
  numbers after an update.

## Discussion prompts that use the app's transparency

- Why does a **Validity & assumptions** caution recommend Welch's test when
  variances are unequal? Should the choice depend on a variance pre-test?
- Compare the **p-value** and **Bayes factor** for the same t-test: what does
  each tell you, and what does neither tell you?
- In a regression, why can a predictor be significant overall but have a
  confidence interval that includes zero? Look at the model tests versus the
  coefficient table.
- How does changing the **Reference** category in **Variable View** value
  labels change how a table reads, even when the p-value is identical?
- When would a **Bayesian** analysis support the null hypothesis whereas a
  p-value cannot?

## Course kit source

The labs are ordinary Markdown files under `docs/course/` (with this
manual's [Related reading](README.md#related-reading) linking the guides).
Instructors can copy or adapt them for their own course and version them
alongside the app.

Next article: [27. Bayesian analysis](27-bayesian-analysis.md).
