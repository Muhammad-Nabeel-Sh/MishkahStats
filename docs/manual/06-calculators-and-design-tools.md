# 6. Calculators and design tools

The **Calculators** and **Design** groups in the navigation rail hold the
tools that do not need a raw dataset: power and sample-size planning,
probability distributions, meta-analysis, trial-design and DOE calculators.

## Power & Sample Size

**Power & Sample Size** computes power, required sample size, detectable
effect and other planning quantities. It covers 46 calculators: 43 statistical
tests plus precision, survey sample size and pilot-study planners.

### Choosing a test

The left card lists **Test Type**. Each button has a status label when it is
not fully **Validated** — **Approx.**, **Exact option** or **Heuristic** —
and the chosen test's label appears above the form. The banner at the top
reminds you to check sample sizes and power against a trusted reference
before using them in a protocol or grant.

### Filling the form

1. Choose an **Analysis Mode** — the drop-down lists the kinds of analysis
   available for the test (for example *a priori*, *post-hoc*, *sensitivity*
   or *criterion*). The line under it states what the calculator is solving
   for.
2. Adjust the inputs. Sliders are used for **alpha** and **power**; other
   parameters are numbers or drop-downs. Each parameter has a short help
   text, and invalid entries are marked with a message.
3. **Calculate**. A **Cancel** button stops a long computation.
4. Optional helpers on the form:
   - **Observed effect from dataset…** — pick an outcome and group variable
     from the active dataset, press **Use observed effect**, then choose a
     candidate effect size to fill the form.
   - **Study Adjustments** — add design adjustments such as strata, clusters
     or dropout.
   - **Effect Size Converter** — convert between effect-size measures (for
     example *d*, *r*, odds ratio) by choosing a conversion and entering the
     known values.

### Reading the results

The **Results** panel shows the headline answer (for example the required
sample size or the achieved power) and the associated power table and power
curve figure. From there you can:

- **Copy protocol** — copy a text paragraph describing the computation for a
  protocol;
- **Summary CSV** or **All CSV** — download the summary and sensitivity
  tables;
- **Print / PDF** — print the result;
- **Add to report** — send the tables to the Report page;
- **Send to Output** — add the result to the Output log;
- **Save scenario** — store the current inputs and result under a name. Saved
  scenarios appear in a list, where they can be loaded or removed.

## Distributions

**Distributions** has eight sections in the left/top selector:

| Section | What it does |
|---|---|
| **Discrete Distributions** / **Continuous Distributions** | Browse the 26 interactive distributions. Choose a distribution to see its formula, parameters, plot, interpretation, applications and associated tests. A **Probability Calculator** computes probabilities or quantiles for the current distribution. |
| **Random Data Generator** | Generate one or more columns of random values from a chosen distribution with parameter settings, seed and optional constraints, then preview summary statistics and **Download as CSV**. This is useful for simulating data to try an analysis. |
| **Patterned Data** | Create patterned sequences (simple, arbitrary, text or random text) with formatting and seed controls; preview and download as CSV. |
| **CLT Simulator** | Simulate drawing samples from a population and see the sampling distribution approach normality; adjust controls such as sample size and number of samples, and turn on **Show Normal Fit**. |
| **Distribution Overlay** | Compare two distributions by setting each one's parameters and reading the interpretation. |
| **Sampling Simulator** | Draw samples from a chosen population and settings and see the result and interpretation. |
| **Distribution Fitting** | Choose a dataset, a numeric column and candidate distributions, press **Fit Distributions**, and compare fits with fitted parameters and probability plots. |

## Meta-Analysis

**Meta-Analysis** is the R-backed evidence-synthesis page (the header shows
whether the bundled R runtime is ready; if the runtime or packages are
missing, a warning gives the remedy). It runs on the bundled runtime, with no
system R install needed.

Workflow:

1. Choose the **Input mode** and **Effect measure** in the left panel. Read
   the hint under the mode: it explains what each study row needs.
2. Choose an **Analysis** and, where shown, the **Model** (fixed/random
   effects) and **Estimator**. Adjust the **Confidence level**, **Continuity
   correction** and the **Knapp–Hartung adjustment** checkbox as needed.
3. Optionally set **Extra columns** as a comma-separated list. Add `group`
   for subgroup analysis, or numeric columns for meta-regression (for example
   `group, year, dose`).
4. Enter the study data in the table:
   - **Load example (BCG)**, **Load demo data** or **Add study** fill or add
     rows; type values directly in the cells;
   - **Import RevMan** opens a box where you paste a RevMan 5 Data & Analyses
     CSV (Study / events / totals, or means / SD / totals, or Effect + SE)
     and **Import** it;
   - **Export RevMan** downloads the current studies in that CSV form.
5. Press **Run analysis**. The result shows its tables, figures (for example
   forest plot, funnel plot or network plot depending on the analysis),
   statistics and interpretation. It also offers:
   - a **Risk of bias** assessment selector (**RoB 2 (5 domains)**,
     **ROBINS-I (7 domains)**, **QUADAS-2 (4 domains)**) and a **Download
     robvis figure** button;
   - **Copy reproducible R script** and a **Reproducible R script** panel.

Available analyses include the fixed/random-effects meta-analysis, forest and
funnel plots, heterogeneity, subgroup and meta-regression, publication bias,
sensitivity analyses, network meta-analysis, bivariate diagnostic-accuracy
meta-analysis, dose–response, risk-of-bias and GRADE; the page's Analysis
drop-down is the authoritative list for your version.

## Trial Design

**Trial Design** computes design quantities with the bundled R packages
(`gsDesign`, `pmsampsize`, `pmvalsampsize`, `WebPower`). Choose a **Method**:

- **Group-sequential design**
- **Prediction-model sample size**
- **Prediction-model external validation**
- **Cluster-randomised trial**
- **Stepped-wedge cluster design**
- **Mixed-model simulation power**
- **SEM power (RMSEA)**
- **Mediation power**

Set the method's parameters, press **Run design**, and read the result in the
right card: tables, figures and text. Use **Add to report** to keep the tables
for the report. A description of the chosen method appears under the method
selector.

## Design of Experiments

**Design of Experiments** generates run sheets for standard experimental
designs. Choose a **Method**:

- Full factorial (2^k / 3^k)
- Fractional factorial 2^(k−p)
- Plackett–Burman (12-run)
- Box–Behnken (3–4 factors)
- Central composite (CCD)
- Optimal (D or I criteria; constraints; augment)
- Taguchi orthogonal array (L4–L27)
- Definitive screening design
- Mixture (simplex-lattice / centroid)
- Space filling (maximin Latin hypercube)

Fill the design parameters and press **Generate design**. The right card
shows the run sheet and any information tables or text. From there:

- **Add to report** — keep the tables for the report;
- **Download CSV** — save the run sheet as a CSV file;
- **Create dataset** — write the run sheet into a dataset you can open in
  **Data** and analyse (add a response column, then run your analysis).

## Where these tools fit

- Use **Power & Sample Size** before collecting data; use **Trial Design**
  for more specialised designs; use **Design of Experiments** to lay out an
  experiment.
- Use **Distributions** to learn a distribution or simulate data; use
  **Distribution Fitting** to check which distribution fits a variable.
- Use **Meta-Analysis** for an evidence synthesis; its R script can be saved
  for reproducibility.
- The **Test Finder** can send you straight to the Power calculator
  (**Plan sample size / power →**).

Next article: [7. Reference pages](07-reference-pages.md).
