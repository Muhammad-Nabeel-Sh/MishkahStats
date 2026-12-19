# Xbar-R and I-MR control charts

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `spc_subgroups`, `spc_individuals` ·
> **Manual links:** [Quality control and design of experiments — Control charts](../../manual/19-quality-control-and-doe.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Build an X̄-R chart for subgrouped measurements and an I-MR chart for individual measurements, read center lines/limits and decide whether the process is in control.

## Steps

1. On **Data**, choose **spc_subgroups** (125 rows = 25 subgroups × 5 measurements; `subgroup`, `measurement`).
2. Open **Analyze → Quality & SPC → X̄-R Control Chart**. Set **Measurement** = `measurement`, **Subgroup column (optional)** = `subgroup`, **Subgroup size (n)** = 5, leave spec limits/target blank, keep **Apply run rules (WE + Nelson)** checked. Run.
3. Read the **X̄-R chart limits** table and its footnote (subgroup size, number of subgroups, σ̂ = R̄/d₂), then the process summary message under the charts.
4. On **Data**, choose **spc_individuals** (60 rows in time order; `observation`, `measurement`). Run **Individuals & Moving Range (I-MR) Chart** with **Measurement** = `measurement` and the run rules checked. The chart uses the rows in their stored (time) order, so there is no separate order field. Read limits, σ̂ and message.

## What you should see

- `spc_subgroups` X̄-R (n=5, 25 subgroups): **X̄ center 50.1354, UCL 52.2733, LCL 47.9975**; **R center 3.70524, UCL 7.8329, LCL 0**; σ̂ = R̄/d₂ = **1.5930**; message **“Process appears in control (no rule violations).”**
- `spc_individuals` I-MR (n=60): **Individuals center 50.0257, UCL 54.9837, LCL 45.0677**; **Moving range center 1.8642, UCL 6.0904, LCL 0**; σ̂ = **1.6527**; message **“Process appears in control (no rule violations).”**
- Control limits are derived from process variability (center ±3σ-type limits, R̄/d₂ etc.), not specification limits; a stable process can still produce out-of-spec values if its variation is wider than specs.
- The dataset description says `spc_subgroups` has a small process shift near the end. The default Shewhart limits and run rules do not flag it: these charts are slow to react to small shifts, which is what EWMA and CUSUM are for.

## Common pitfalls

- Treating control limits as specification limits; they answer different questions.
- Using subgroup size n incorrectly (e.g., entering 5 when rows are already subgroup means).
- Saying “in control” proves the process meets customer requirements; it only means no detected special-cause signal on this chart.

## Next steps

- [EWMA and CUSUM charts](ewma-cusum.md)
- [SPC and process capability](../../course/lab26-spc-and-capability.md)
