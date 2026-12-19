# 19. Quality control and design of experiments

Mishkah Stats includes a full statistical process control (SPC), measurement
systems analysis (MSA), design of experiments (DOE) and response-surface
toolkit. This article covers how to choose and run those analyses.

Most SPC and DOE analyses live in **Analyze → Quality & SPC**. The design
*generators* live on the dedicated **Design of Experiments** page in the
**Design** group of the navigation rail.

## Control charts

Open **Analyze** and expand **Quality & SPC**. The charts sit under the
categories **Control Charts**, **Process Capability**, **Measurement
Systems**, **Design & Analysis** and **Defect Analysis**.

| Chart / analysis | Data roles | Use it when |
|---|---|---|
| **X̄-R Control Chart** | **Measurement**, optional **Subgroup column**; **Subgroup size (n)** 2–10 | Subgroups of 2–10 measurements; monitors mean and range |
| **X̄-S Control Chart** | **Measurement**, optional **Subgroup column**; **Subgroup size (n)** 2–10 | Larger subgroups; monitors mean and standard deviation |
| **Individuals & Moving Range (I-MR) Chart** | **Measurement** (rows are taken in data order) | One measurement per time point (individuals and moving range) |
| **Zone Chart** | **Measurement**, optional **Subgroup column** | Zone-based run rules for subgroup means |
| **Pre-Control Chart** | **Measurement**; **Lower spec limit (LSL)**, **Upper spec limit (USL)** | Simple visual ± specification zones for a characteristic |
| **Short-Run Z-MR Chart** | **Measurement**, **Part / product column**; **Sigma estimate** By part or Pooled | Many short production runs with different parts |
| **p-Chart (Proportion Defective)** | **Defective count**, optional **Subgroup size column** (or a constant subgroup size) | Proportion defective per subgroup, constant or varying n |
| **np-Chart (Number Defective)** | **Defective count**; constant subgroup size | Number defective per subgroup of constant n |
| **c-Chart (Defect Count)** | **Defect count per unit** | Count of defects per inspection unit (constant area/unit) |
| **u-Chart (Defects per Unit)** | **Defect count per unit**, optional **Subgroup size column** (or a constant size) | Defects per unit with constant or varying unit sizes |
| **EWMA Control Chart** | **Measurement**; **Smoothing λ** (default 0.2) and **Control width L** (default 3.0) | Small, persistent shifts in a process mean |
| **CUSUM Control Chart** | **Measurement**; **Slack k (σ/2)** (default 0.5) and **Decision interval h** (default 5.0) | Small sustained shifts; tabular CUSUM up and down |
| **Hotelling T² Control Chart** | **Measured variables (2+)**; optional **Baseline observations (m)** and **Alpha** | Multivariate mean shift (several measures at once) |
| **Multivariate EWMA (MEWMA) Chart** | **Measured variables (2+)**; **Smoothing λ** (default 0.1) and **Alpha** | Multivariate small shifts |

For the X̄-R and X̄-S charts, set **Subgroup size (n)** (default 5) if you do
not supply a subgroup column. The X̄-R, X̄-S and I-MR dialogs also take
**Lower spec limit (LSL)**, **Upper spec limit (USL)** and **Target**. The
**Apply run rules (WE + Nelson)** checkbox, which flags Western Electric and
Nelson rule violations, is ticked by default on the X̄-R, X̄-S, I-MR, Short-Run,
p, np, c and u charts. The EWMA chart has no run rules: its values are
correlated, so it signals only beyond its own limits at the chosen L. When points violate a rule, the result lists them
with the rule labels.

**Reading a control chart:** first check the process is in-control (no rule
violations, no trends or shifts beyond the limits); only then estimate
capability. Control limits come from the process variation, not from the spec
limits.

A **Run Chart** (Graph Builder) is a quick median-line plot before computing
limits. A **Pareto Chart** (Analyze → Quality & SPC → Defect Analysis) ranks
defect categories with a cumulative percentage; give the **Categorical
variable** and an optional **Weight / count**.

## Process capability and tolerance intervals

- **Process Capability (Cp/Cpk/Pp/Ppk)** — roles: a measurement variable and
  optional subgroup column. Set **LSL**, **USL** and **Target** and choose the
  **Capability method**: **Normal**, **Box-Cox (non-normal)** or
  **Percentile (ISO, non-normal)**. Cp/Cpk use within-subgroup variation;
  Pp/Ppk use overall variation. Report the indices with their confidence
  intervals and note that capability is only meaningful for a stable process.
- **Tolerance Interval** — a measurement variable; choose **Coverage**
  (default 0.95) and **Confidence** (default 0.95), the interval
  (two-sided/lower/upper) and method **Normal (exact factors)** or
  **Distribution-free (order statistics)** with alpha. Use it to estimate the
  range that contains a stated share of the population with a given
  confidence.

## Measurement systems (MSA)

- **Gage R&R (Crossed ANOVA)** — roles: **Part / sample ID**,
  **Operator / appraiser** and **Measurement**. Options: **Tolerance**
  (optional) and **Study-variation multiplier k** (default 6, so 6σ
  study variation). Use the output to separate repeatability, reproducibility
  and part-to-part variation and read %study variation / %tolerance (when a
  tolerance is given).
- **Gage Linearity & Bias** — roles: **Reference / true value** and
  **Measured value**, plus alpha. Check whether bias changes across the
  measurement range.
- **Attribute Agreement Analysis** — roles: **Item / part ID**, two or more
  **Appraiser rating columns** and optional **Reference standard**, plus
  alpha. Reports agreement within and between appraisers and against the
  standard.

Quality-related measurement tools also include **Laboratory QC (Levey–Jennings,
Westgard Rules, Sigma Metric)** under **Advanced / Specialized**, and
**Attribute Agreement** for pass/fail ratings; see
[Clinical, diagnostic and survival analysis](14-clinical-and-diagnostic-analysis.md).

## Design & analysis in Analyze

- **Factorial Design Analysis** — a numeric response and 2+ numeric factor
  columns; model **Main effects**, **Main + 2-way interactions** or
  **Quadratic** (alpha option). Use it on the dataset created from a factorial
  design once you have added the measured response.
- **Response Surface Analysis** — a numeric response and 2–3 numeric factors;
  fits a quadratic response-surface model, reports its ANOVA and coefficients,
  gives a contour plot and the stationary point.
- **Taguchi Analysis (S/N Ratios)** — factor columns and response replicate
  columns (one per noise condition); choose the signal-to-noise goal **Larger
  is better**, **Smaller is better** or **Nominal is best**.
- **Desirability Optimisation (several responses)** — numeric factors and
  responses; enter **Goals, one per response** on one line, separated by
  semicolons, using the syntax in the placeholder:

  ```text
  yield: max 70 90; cost: min 10 20; ph: target 7 6.5 7.5 weight 2
  ```

  `max L U` scores 0 at or below L and 1 at or above U; `min L U` scores 1 at
  or below L and 0 at or above U; `target T L U` scores 1 at T and 0 at L and
  U; `weight w` sets the importance. Every response needs a goal.

  and choose the model for each response (**Main effects**, **Main effects +
  2-way interactions**, or **Response surface (quadratic)**). The result finds
  factor settings balancing all responses.
- **Pareto Chart** — **Categorical variable** and optional **Weight / count**
  (listed above under Defect Analysis).
- **Acceptance Sampling Plan (AQL / LTPD)** is in **Power & Sample Size**
  (not Analyze): it solves for the smallest single-sampling plan (n, c) meeting
  producer and consumer risks at the AQL and LTPD, and reports the probability
  of acceptance.

## The Design of Experiments page

**Design of Experiments** in the **Design** group generates a run sheet. It
does not analyse your data by itself; after creating the design dataset and
running the experiment, you analyse the result with the Quality & SPC
analyses above.

1. Choose the **Method** (below). Its parameters appear in the **Design**
   panel.
2. Enter the factors and options, then press **Generate design**.
3. The **Design** panel on the right shows a design summary, the run sheet
   table and a note. From there:
   - **Add to report** — keep the tables for the report;
   - **Download CSV** — save the run sheet as a CSV file named
     `doe_<method>.csv`;
   - **Create dataset** — import the run sheet as a new dataset, make it the
     active dataset and open **Analyze**. Add the response column to it in
     **Data** (Spreadsheet) once you have measured it.

### Design methods

| Method | Key inputs |
|---|---|
| **Full factorial (2^k / 3^k)** | Factor names (comma-separated), levels per factor (2 or 3) |
| **Fractional factorial 2^(k−p)** | Factor names, generators p (1–4) |
| **Plackett–Burman (12-run)** | Factor names (up to 11 factors) |
| **Box–Behnken (3–4 factors)** | Factor names |
| **Central composite (CCD)** | Factor names; axial distance α — **Rotatable** or **Face-centred** |
| **Optimal (D or I; constraints; augment)** | Factor names, **Model** (Main effects / 2-way interactions / Quadratic), **Criterion** D-optimal (estimate effects) or I-optimal (predict response), **Number of new runs**, optional **Constraints** on coded factors (for example `A + B <= 1`) and **Augment** existing runs (coded rows separated by `;`, for example `-1, -1, 0; 1, 1, 0`) |
| **Taguchi orthogonal array (L4–L27)** | Factor names, levels (2 or 3), **Array** (Smallest that fits, or L4, L8, L12, L16, L9, L27), replicates, randomise (off by default), seed |
| **Definitive screening design** | Factor names, randomise, seed |
| **Mixture (simplex-lattice / centroid)** | Component names, **Design** (Simplex-lattice or Simplex-centroid), lattice **degree** m (1–6), optional **Lower bounds**, randomise, seed |
| **Space filling (maximin Latin hypercube)** | Factor names, **Number of runs** (2–500), randomise (off by default), seed |

For the factorial, fractional, Plackett–Burman, Box–Behnken, central composite
and optimal designs the shared options are **Randomise run order** (default
on), **Centre points** (0–20) and **Replicates** (1–10). Every method has a
**Random seed** (default 20261009); keep the same seed to reproduce a run
sheet, and record the seed in your experimental notes.

Coded factor levels are shown as −1, 0, +1 (or the design's coded ranges).
Taguchi run sheets use the same −1 / 0 / +1 coding; the note under the table
says that Taguchi's 1/2/3 levels equal the coded value plus 2.

## A worked example: a 2³ factorial experiment

1. Open **Design of Experiments**, choose **Full factorial (2^k / 3^k)**, set
   factors to `Temperature, Pressure, Catalyst` and levels 2. Leave 1 replicate
   and centre points 0 unless you want them; press **Generate design**. Eight
   runs appear.
2. Press **Create dataset**; the run sheet is imported as a new dataset and
   the app opens **Analyze** with it selected. Open **Data**, switch to the
   **Spreadsheet**, and add a response column with the measured outcome for
   each run.
3. In **Analyze → Quality & SPC**, run **Factorial Design Analysis** with the
   response and the three factor columns; choose the model and read the
   effects, interactions and diagnostic plots.
4. For a response surface, add centre points (or use a CCD / Box–Behnken
   design), generate and create the dataset the same way, then run **Response
   Surface Analysis**.
5. Put the run sheet table and the analysis tables in the **Report**
   (**Add to report**), and save the project.

## A worked example: monitoring a process

1. Data has one row per subgroup: a measurement column and a subgroup id
   (or one measurement per time point for I-MR).
2. Run **X̄-R Control Chart** (small subgroups) or **X̄-S Control Chart**
   (larger), with **Apply run rules (WE + Nelson)** ticked (it is by default). Check which points violate rules.
3. If the process is stable, run **Process Capability (Cp/Cpk/Pp/Ppk)** with
   the LSL/USL/Target and a capability method that matches the distribution.
4. Use **Gage R&R (Crossed ANOVA)** first if you need to know how much of the
   variation comes from the measurement system; use **Tolerance Interval** when
   you need an interval for a population proportion rather than spec
   comparison.

## Cautions

- Do not compute capability indices from an unstable process; fix assignable
  cause variation first.
- Control-chart limits assume independent, appropriately subgrouped
  observations. Subgroups that mix streams or unrelated times can mislead.
- Capability indices based on normal theory are distorted by skewness or
  outliers; use the Box-Cox or percentile methods (or report a non-normal
  analysis).
- Gage R&R crossed ANOVA needs repeated measurements of the same parts by
  several operators; with damaged or non-independent measurements the design
  is not valid.
- Randomise run order and use the seed if reproducibility matters.

Next article: [20. Publication tables and exports](20-publication-tables-and-exports.md).
