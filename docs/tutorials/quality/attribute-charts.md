# p, np, c and u charts

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `spc_attribute`, `spc_defects` ·
> **Manual links:** [Quality control and design of experiments — Attribute charts](../../manual/19-quality-control-and-doe.md)

## Goal

Choose and read attribute control charts for defectives (p/np) and defects (c/u), using the bundled 20-batch and 25-unit examples.

## Steps

1. On **Data**, choose **spc_attribute** (20 batches; `defectives`, `size`=100 each). Open **Analyze → Quality & SPC → p-Chart**. Set **Defective count** = `defectives` and **Subgroup size column (optional)** = `size` (or leave the column blank and enter 100 in **Constant subgroup size (if no column)**). Run. Read the **p-chart** table (p̄, UCL, LCL) and the message.
2. Run **np-Chart** with **Defective count** = `defectives` and **Constant subgroup size (n)** = 100. Compare center/UCL with the p-chart (np = n × p).
3. On **Data**, choose **spc_defects** (25 units; `defects`, `size`=1). Run **c-Chart** with **Defect count per unit** = `defects`. Read center c̄, limits and message.
4. Run **u-Chart** with **Defect count per unit** = `defects` and **Subgroup size column (optional)** = `size` (or a constant size of 1) and compare with the c-chart.

## What you should see

- **p-chart** (`spc_attribute`, 20 subgroups, mean subgroup size 100): **p̄ (center) = .0415**, **UCL (avg n) = .10133**, **LCL (avg n) = 0**; message **“Process appears in control (no rule violations).”**
- **np-chart** (n=100): **center 4.15**, **UCL 10.1333**, LCL 0; same conclusion. np chart requires a constant/known subgroup size; p chart handles varying n.
- **c-chart** (`spc_defects`, 25 units, size 1): **c̄ = 4.6**, **UCL 11.0343**, LCL **0**; message in control (no rule violations).
- **u-chart**: **ū = 4.6**, **UCL 11.0343**, LCL 0 (same as c here because size=1 everywhere). Use u when unit sizes differ; c when each sample has the same opportunity area/size.
- The p-chart and u-chart tables report the UCL and LCL at the average subgroup size; when subgroup sizes differ, the limits drawn on the chart vary by subgroup. Here every size is the same, so the limits are flat. `spc_attribute` has `size` = 100 in every row, so the app may show a caution that `size` is constant; that is expected for this exercise.

## Common pitfalls

- Using a c-chart when units have different exposure/size (e.g., different batch sizes); use u-chart.
- Using np-chart with varying subgroup size; use p-chart.
- Interpreting LCL=0 as a problem: proportions/counts cannot be negative, so limit is truncated at 0.

## Next steps

- [Process capability Cp/Cpk/Pp/Ppk](capability.md)
- [SPC and process capability](../../course/lab26-spc-and-capability.md)
