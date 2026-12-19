# Lab 26: SPC and process capability

> **Level:** Core · **Time:** 60–75 min · **Datasets:** `spc_subgroups`, `spc_individuals` ·
> **Prerequisites:** Lab 8 recommended
> **Manual links:** [Quality control and design of experiments](../manual/19-quality-control-and-doe.md) ·
> [Interpreting statistics](../manual/13-interpreting-statistics.md)

## Learning goals

By the end of this lab, students should be able to:

- construct X̄-R and I-MR control charts, read control limits and run-rule
  signals;
- compare EWMA with Shewhart charts for detecting small persistent shifts;
- compute and interpret process capability indices (Cp/Cpk, Pp/Ppk, Cpm) and
  identify when a process is not capable;
- explain why process stability must be established before capability
  assessment and why specification limits are not control limits.

## Before you start

Two quality datasets:

1. **SPC — X̄-R subgroups (25 × 5)** (`spc_subgroups`: 125 rows, variables
   `subgroup` 1–25 and `measurement`, five measurements per subgroup).
2. **SPC — individuals time series (60 obs)** (`spc_individuals`: 60 rows,
   `observation` 1–60 and `measurement`).

## Part 1 — X̄-R chart (`spc_subgroups`)

1. On **Data**, choose `spc_subgroups`. In **Data View → Summary**, note
   n = 125, 25 subgroups of 5; record the mean (50.135) and range (46.718 to 56.884) of `measurement`.
2. Open **Analyze → Quality & SPC → X̄-R Control Chart**.
   Set **Measurement** = `measurement`, **Subgroup column (optional)** =
   `subgroup`, **Subgroup size (n)** = 5, leave LSL/USL/Target empty, and
   keep **Apply run rules (WE + Nelson)** checked. Run.
3. Read the **X̄-R chart limits** table: center, UCL and LCL for X̄ and R;
   note the footnote (subgroup size n = 5, 25 subgroups, σ̂ = R̄/d₂ = ...) and
   the process summary message (any rule violations?).
4. If the figure is shown, locate any points near the limits; also read the
   table of any rule violations (if present).

**Questions.**

- Report the X̄ center, UCL and LCL, and the R center, UCL and LCL (3 decimal
  places).
- Report subgroup size, number of subgroups and estimated within-process σ̂.
- Does the chart flag any run-rule violations? What would a point above the
  X̄ UCL mean in process terms?
- Why are the control limits not the same as specification limits?

## Part 2 — I-MR and EWMA charts (`spc_individuals`)

1. On **Data**, choose `spc_individuals`. Confirm 60 observations in time
   order.
2. Run **Individuals & Moving Range (I-MR) Chart** with Measurement =
   `measurement` (rows are taken in dataset order; there is no order column
   role), rules checked. Record
   the Individuals and Moving range center/UCL/LCL, estimated σ̂ and whether
   any rule violations are flagged.
3. Run **EWMA Control Chart** with Measurement = `measurement`; **Smoothing
   λ** = 0.2 and **Control width L** = 3.0 (defaults); rules checked. Record
   μ₀, σ₀, final EWMA value, and the rule-violation warning/message.
4. (Optional) Try a different λ (e.g. 0.1 or 0.4) and note how sensitivity
   changes.

**Questions.**

- Report I-MR chart limits (Individuals center/UCL/LCL; Moving range
  center/UCL/LCL), n, σ̂ and whether any rule violation is flagged.
- Report EWMA μ₀, σ₀, final EWMA and whether any point is beyond the EWMA
  limits.
  Why can EWMA flag a process I-MR did not flag?
- What does the EWMA weighting λ correspond to? What is the trade-off of
  larger λ vs smaller λ?

## Part 3 — Process capability (`spc_individuals`)

1. With `spc_individuals` active, open **Analyze → Quality & SPC → Process
   Capability (Cp/Cpk/Pp/Ppk)**.
2. Set **Measurement** = `measurement`. Enter **Lower spec limit (LSL)** = 45,
   **Upper spec limit (USL)** = 55 and **Target** = 50 (these are chosen for
   this exercise; the file itself provides no specification limits). Choose
   **Capability method** = **Normal**. Run.
3. Record the capability table: Cp, Cpk, Pp, Ppk, Cpm, within σ, overall σ,
   Expected PPM and Shapiro–Wilk p. Read the footline and info message.
4. Discuss whether these specifications are reasonable for the process
   (mean ≈ 50.03, range ≈ 45.4–53.4). If you have time, try the **Box-Cox**
   capability method and compare.

**Questions.**

- Report Cp, Cpk, Pp, Ppk, Cpm, within σ, overall σ, Expected PPM and
  Shapiro–Wilk p. Is the process "capable"? What does the app's
  interpretation say?
- Compare Cp with Pp (and Cpk with Ppk). Why do within-subgroup and overall
  standard deviations differ here? Which one is used for each pair of
  indices?
- What is the difference between specification limits (LSL/USL) and control
  limits from Part 2? Could a process be in statistical control but not
  capable?
- What would you check before trusting these capability indices (stability,
  distribution, measurement system, sample size)? Which checks in this lab
  support or challenge that trust?

## Discussion questions

- A production manager says "the control chart is in control, so the process
  meets specifications." Explain why that conclusion does not follow.
- The `spc_subgroups` description mentions a small process shift near the
  end. Does your X̄-R chart flag it under default rules? What does this say
  about the power of Shewhart charts for small shifts, and which chart in
  Part 2 is designed for that?
- How would you set specification limits if you had no engineering
  specification? (Discuss using a tolerance interval vs capability against
  external requirements.)

## Instructor notes and answers

**Answers.**

- **`spc_subgroups` X̄-R** (25 subgroups, n = 5, 125 rows): X̄ center
  **50.1354**, UCL **52.2733**, LCL **47.9975**; R center **3.70524**, UCL
  **7.8329**, LCL 0; σ̂ = **1.5930** (R̄/d₂); message **"Process appears in
  control (no rule violations)."** This dataset was constructed with a small
  shift near the end, but under the configured Western Electric/Nelson rules
  and limits no rule is flagged; Shewhart charts have limited sensitivity to
  small shifts—this is a discussion point.
- **`spc_individuals` I-MR** (n = 60): Individuals center **50.0257**, UCL
  **54.9837**, LCL **45.0677**; Moving range center **1.8642**, UCL
  **6.0904**, LCL 0; σ̂ = **1.6527**; message **"Process appears in control
  (no rule violations)."**
- **EWMA** on `spc_individuals` (λ = .2, L = 3): μ₀ = **50.0257**, σ₀ =
  **1.6527**, final EWMA = **50.4836**; **"No points beyond the EWMA
  limits."** (EWMA applies no run rules: its values are correlated.) EWMA weights recent observations more heavily and can detect
  small persistent deviations that point-level Shewhart/IMR rules miss.
  Smaller λ smooths more and targets smaller shifts but responds more slowly;
  larger λ reacts faster but is noisier. EWMA limits depend on λ and time
  index.
- **Process capability** (`spc_individuals`, LSL 45, USL 55, Target 50,
  Normal): **Cp = 1.0085**, **Cpk = 1.0033**, **Pp = 1.0642**, **Ppk =
  1.0587**, **Cpm = 1.0641**; **Within σ = 1.6527**, **Overall σ = 1.5661**;
  **Expected PPM = 1412.1**; Shapiro–Wilk p = **.849**; footprint "Method:
  normal. Spec: LSL=45, USL=55, target=50." Info: **"Cpk = 1.00 — marginally
  capable."** Cp/Cpk use the within σ (from the average moving range, since there are no subgroups here); Pp/Ppk use
  overall sample SD. Here within σ (1.653, from the average moving range) is slightly
  larger than the overall sample SD (1.566), so Cp/Cpk come out slightly
  lower than Pp/Ppk. The difference is small and is just sampling noise: in
  a process that drifts, the overall σ would usually be the larger one. A Cpk near 1.00 is only marginally capable; many
  industries expect ≥1.33 (or higher for safety-critical). Specification
  limits are customer/engineering requirements; control limits are derived
  from process variability (mean ± 3σ); a process can be in control but
  produce out-of-spec output if limits are wider than specs.
- Before trusting capability: process stability (rule flags; I-MR/EWMA
  results), normality (Shapiro–Wilk p = .849 here is reassuring), measurement
  system (Gage R&R), and random/representative sampling. Capability indices
  have sampling uncertainty (CIs not shown in this table; use caution). 
- Tolerance interval is an alternative population-coverage statement; see
  the manual. If no specs, capability indices are undefined (the app errors
  without at least one spec limit).

**Teaching notes.** Cover the distinction between control limits and
specification limits explicitly—students often conflate them. The lack of a
flag on `spc_subgroups` despite the description is an opportunity to discuss
power and chart choice (run rules, EWMA/CUSUM). Make students read the
footnotes: σ estimates and definitions differ between charts. For the
capability run, emphasize LSL/USL/Target are user-entered and not embedded in
the dataset; any conclusions depend on whether those specs are meaningful.
Ask students to try alternative capability method (Box-Cox / percentile) if
time.

**Extension.** On `spc_individuals`, run **EWMA** with λ = 0.1 vs 0.4 and L
= 2.5 vs 3; compare rule flags. Run **Tolerance Interval** on `measurement`
with coverage .95 and confidence .95 to contrast with capability. Use
`spc_attribute` with **p-Chart** and **np-Chart**, or `spc_defects` with
**u-Chart**/**c-Chart**, if time (a constant `size` column is fine for a
p-chart and raises no caution).

**Checklist for marking.**

- [ ] Correct X̄-R limits, σ̂ and in-control conclusion.
- [ ] Correct I-MR limits, EWMA values and no EWMA signal; explains
      chart sensitivity.
- [ ] Capability indices, PPM, within vs overall σ, interpretation and
      stability/spec-limit caveats correct.
