# 18. Meta-analysis in depth

**Meta-Analysis** (in the **Calculators** group) is the R-backed evidence
synthesis workspace. It supports pairwise meta-analysis,
subgroup/meta-regression, publication bias, sensitivity analyses, network
meta-analysis, diagnostic accuracy, dose–response, risk of bias and GRADE —
with a reproducible R script.

## Inputs and study data

### Choosing the input mode and effect measure

The left panel starts with **Input mode**. Changing it changes the **Effect
measure** choices, resets the study table to that mode's demo data, and selects
the mode's default analysis. The available input modes are:

| Input mode | What each row holds | Effect measures |
|---|---|---|
| **Effect + 95% CI (HR / OR / RR)** | Labelled ratio effect with its 95% confidence interval (columns `label`, `effect`, `ci_low`, `ci_high`) | HR, OR, RR |
| **Events + total (two groups)** | Events and group sizes for intervention (`ai`, `n1i`) and control (`ci`, `n2i`) | OR, RR, RD |
| **Mean ± SD (two groups)** | Mean, SD and n per arm (`m1i`, `sd1i`, `n1i`, `m2i`, `sd2i`, `n2i`) | SMD, MD |
| **Mean ± SD (one group)** | Single-arm mean, SD and n (`mi`, `sdi`, `ni`) | MN (raw mean) |
| **Proportion (events / total)** | Events and total per study (`xi`, `ni`) | PROP, PLO (logit) |
| **Single-arm incidence rate** | Events and person-time (`xi`, `ti`) | IR |
| **Comparative incidence rate** | Two arms' events and person-time (`x1i`, `t1i`, `x2i`, `t2i`) | IRR, IRD |
| **Generic (yi + SE)** | A pre-computed effect `yi` and its standard error `se` on the analysis scale | GEN |
| **Network: treatment contrasts (TE + SE)** | One comparison per row: treatments `treat1`, `treat2`, contrast `TE` and `seTE` (log scale for ratio measures) | OR, RR, HR, MD, SMD |
| **Diagnostic 2×2 (TP / FP / FN / TN)** | Per-study true/false positives/negatives (`tp`, `fp`, `fn`, `tn`) | DTA (bivariate) |
| **Dose-response (dose + effect + SE)** | One row per dose level: `dose`, `yi`, `se` (log scale for ratios) | GEN |
| **Risk of bias (per-domain judgements)** | One row per study, domains `d1`, `d2`, … with values `Low`, `Some concerns`, `High`, `No information` | RoB |
| **GRADE summary of findings (one row per outcome)** | One row per outcome in `label`, `effect`, `ci`, `k` and `certainty` (`High`/`Moderate`/`Low`/`Very low`) | GRADE |

Read the short description under the mode selector. It states what each row
must contain and the default analysis for that mode. Meta-analysis needs at
least two studies.

### Model and options

- **Analysis** — the meta-analytic question. The list is the same for every
  input mode: *Pooled effect + forest plot*, *Heterogeneity*, *Subgroup
  analysis*, *Meta-regression*, *Publication bias (funnel / Egger / Begg /
  trim-fill)*, *Sensitivity (leave-one-out, cumulative)*, *Trial sequential
  analysis (Z-score)*, *Baujat plot + influence diagnostics*, *Robust variance
  estimation (multilevel / clustered)*, *Network meta-analysis (P-scores,
  network graph)*, *Diagnostic accuracy (bivariate Reitsma / SROC)*,
  *Dose-response (restricted cubic spline)*, *Risk of bias (traffic light +
  summary)* and *GRADE summary of findings*. The last five need their own input
  mode, so choosing one of them switches **Input mode** for you (and loads that
  mode's demo data).
- **Model** — **Random effects** (usual for clinical heterogeneity) or
  **Fixed effect**.
- **Estimator** — **REML** (restricted maximum likelihood), **DL**
  (DerSimonian–Laird), **PM** (Paule–Mandel), **SJ** (Sidik–Jonkman), **ML**,
  **EB** (empirical Bayes), **MH** (Mantel–Haenszel; binary data only) or
  **PETO** (odds ratio only).
- **Confidence level** — for the pooled interval.
- **Continuity correction** — added to zero cells for ratio measures.
- **Knapp–Hartung adjustment** — widens the random-effects interval to
  account for uncertainty in the heterogeneity estimate (recommended for few
  studies; produces a t-based interval).
- **Extra columns (comma separated)** — columns to add to the study table, for
  example `group, year, dose`. Add `group` for **Subgroup analysis** (choosing
  that analysis adds it for you); one or more numeric columns for
  **Meta-regression**; `cluster` for **Robust variance estimation** (also added
  for you). **Trial sequential analysis** uses an optional `n` column
  (sample size per study) if the table has one.

### The study table

The right panel holds the editable study table with one row per study. Use:

- **Load example (BCG)** (top right of the page) — load the BCG vaccine trials
  as events and totals, odds ratio; or **Load demo data** — fill the table with
  a ready-made example suited to the current input mode; or
- **Add study** — add an empty row and type the values; or
- **Import RevMan** — opens a box where you paste a RevMan 5 *Data & Analyses*
  CSV (for example columns `Study, Experimental events, Experimental total,
  Control events, Control total`; or mean/SD/totals; or effect + SE), then
  press **Import**. The rows are imported into the table. **Export RevMan**
  downloads the current studies in the same CSV form, which you can paste back
  into RevMan.

The table headers are the mode's column names (plus the study `label` and any
extra columns), so check the description under **Input mode** to see what is
expected. Every cell must be filled in; remove incomplete rows with the **×**
button at the end of the row.

### Running and reading the result

Press **Run analysis**. The result appears below the inputs: tables,
forest/funnel/network plots, heterogeneity statistics (Q, I², τ², prediction
intervals where applicable) and interpretation text, using the same block
types as the rest of the app. The result also has:

- **Copy reproducible R script** — copies a reproducible R script for the
  analysis and shows it in a **Reproducible R script** panel under the result,
  where you can read it, save it or adapt it;
- for risk-of-bias work, a selector (**RoB 2 (5 domains)**, **ROBINS-I (7
  domains)**, **QUADAS-2 (4 domains)**) and a **Download robvis figure**
  button;
- a **Step-by-step explanation** panel where the analysis provides one, and a
  **References** list.

## The analyses in detail

- **Pooled effect + forest plot** — the main random/fixed-effects summary,
  forest plot, weights and heterogeneity for the chosen effect measure.
- **Heterogeneity** — reports the Q statistic, I², τ² and related measures
  with their interpretation; use it to decide whether pooling makes sense
  regardless of the chosen model.
- **Subgroup analysis** — add a `group` extra column and fill it per study.
  Tests the pooled effect within each subgroup and their difference.
- **Meta-regression** — add one or more numeric extra columns (for example
  `year`, `dose`) and select the analysis; estimates how the effect changes
  with the covariate.
- **Publication bias (funnel / Egger / Begg / trim-fill)** — funnel plot,
  Egger's regression and Begg's rank test, and trim-and-fill. With fewer than
  about ten studies these tests have little power; interpret cautiously.
- **Sensitivity (leave-one-out, cumulative)** — re-pools omitting each study
  in turn and with studies added cumulatively, to see which study drives the
  result.
- **Trial sequential analysis (Z-score)** — the Z-curve against information
  size; use for the TSA monitoring boundary interpretation.
- **Baujat plot + influence diagnostics** — shows which studies increase
  heterogeneity and which move the pooled estimate (the x/y contributions are
  in the plot and tables).
- **Robust variance estimation (multilevel / clustered)** — for dependent effect sizes
  (multiple outcomes or comparisons from one study); requires the effect
  size/SE and cluster or study information as laid out by the mode.
- **Network meta-analysis** — choose the **Network meta-analysis (P-scores,
  network graph)** analysis (the input mode switches to **Network: treatment
  contrasts (TE + SE)**), and fill `treat1`, `treat2`, `TE`, `seTE` (log scale
  for ratios). Outputs include league
  or comparisons tables, rankings and a network graph (P-scores).
- **Diagnostic accuracy** — choose the **Diagnostic accuracy (bivariate
  Reitsma / SROC)** analysis (input mode **Diagnostic 2×2 (TP / FP / FN /
  TN)**) for pooled sensitivity, specificity, summary ROC and heterogeneity.
- **Dose–response** — choose **Dose-response (restricted cubic spline)** (input
  mode **Dose-response (dose + effect + SE)**) and fill `dose`, `yi`, `se` per
  study dose.
- **Risk of bias** — choose **Risk of bias (traffic light + summary)** (input
  mode **Risk of bias (per-domain judgements)**), fill one row per study with
  domain judgements, and pick the RoB 2, ROBINS-I or QUADAS-2 layout in the
  selector above the result.
- **GRADE summary of findings** — choose **GRADE summary of findings** (input
  mode **GRADE summary of findings (one row per outcome)**), with one row per
  outcome: effect, CI, number of studies and certainty rating.

## Worked examples

### Pairwise odds ratio from events

1. **Input mode: Events + total (two groups)**; **Effect measure: OR**.
2. Leave **Extra columns** blank; click **Load demo data** (or **Load example
   (BCG)**) to see the layout, or add each study's events and totals.
3. **Model: Random effects**; **Estimator: REML**; tick **Knapp–Hartung** if
   few studies.
4. Click **Run analysis**. Read the forest plot, I² and τ², the pooled OR
   with its interval, and the interpretation blocks.
5. For publication bias choose **Publication bias (funnel / Egger / Begg /
   trim-fill)** and run again.

### Pre-computed ratios (HR / OR / RR)

1. **Input mode: Effect + 95% CI (HR / OR / RR)**, choose the measure (for
   example **HR**). Feed `label`, `effect`, `ci_low`, `ci_high` — ratio
   effects and their intervals are on the ratio scale (the engine pools on
   the log scale).
2. Run **Pooled effect + forest plot**.
3. Use **Sensitivity (leave-one-out, cumulative)** to check that one study
   does not drive the result.

### Network meta-analysis

1. Choose the analysis **Network meta-analysis (P-scores, network graph)**; the
   input mode becomes **Network: treatment contrasts (TE + SE)**. Effect
   measure OR (or another ratio).
2. Fill one row per study comparison (`treat1`, `treat2`, `TE`, `seTE`; log
   scale for ratios).
3. **Model: Random effects**.
4. Run. Read the network graph, relative-effect table, rankings (P-scores)
   and heterogeneity/inconsistency output.

### Diagnostic accuracy meta-analysis

1. **Input mode: Diagnostic 2×2 (TP / FP / FN / TN)**; one row per study.
2. Analysis **Diagnostic accuracy (bivariate Reitsma / SROC)**.
3. Run. Read the pooled sensitivity and specificity with confidence regions,
   the SROC curve and heterogeneity.

## Practical guidance

- **R is required.** Meta-analysis runs in the bundled R runtime (`metafor`,
  `meta`, `netmeta`, `mada` and others). The chip at the top right reads
  **R <version> ready** when the runtime works. If it reads **R runtime
  unavailable**, **Run analysis** is disabled and a banner lists the missing
  packages or the error.
- **Know the scale of your input.** Ratios (OR, RR, HR, IRR) are entered on
  the ratio scale with 95% CIs; network `TE`/`seTE` and generic `yi`/`se` are
  on the analysis scale (log for ratios). The description under **Input mode** states which.
- **A forest plot is not enough.** Always report heterogeneity (I², τ², Q),
  the model and estimator, and check sensitivity/influence when few studies
  drive the result.
- **Fixed or random?** The fixed-effect model assumes one common true effect;
  random effects allows the effect to vary between studies and is the usual
  choice when clinical or methodological diversity exists. Choosing the
  model after seeing the result is not good practice.
- **Publication bias tests** need enough studies (usually ≥10); a symmetric
  funnel does not prove the absence of bias.
- **Save the R script.** The **Copy reproducible R script** button and the
  **Reproducible R script** panel let co-authors rerun the exact model in R.
- **Report according to guidance** (PRISMA-style items), including search,
  selection, effect measure, model, heterogeneity and risk of bias.

See the [test catalog](07-reference-pages.md) for method pages and the
[Reading results](04-reading-results.md) article for interpreting the output.

Next article: [19. Quality control and design of experiments](19-quality-control-and-doe.md).
