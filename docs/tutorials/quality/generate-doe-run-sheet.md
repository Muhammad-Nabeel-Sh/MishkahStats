# Generate a DOE run sheet and create a dataset

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** none (created in the tutorial) ·
> **Manual links:** [Design of Experiments page](../../manual/19-quality-control-and-doe.md) · [Calculators and design tools](../../manual/06-calculators-and-design-tools.md)

## Goal

Generate a randomized 2³ full-factorial run sheet in **Design of Experiments**, create a dataset from it, add a response column and prepare it for analysis.

## Steps

1. Open **Design of Experiments** (in the **Design** group of the sidebar). Choose **Method** = **Full factorial (2^k / 3^k)**.
2. Enter **Factor names (comma-separated)** = `Temperature, Pressure, Catalyst`; set **Levels per factor** = **2 levels (−1 / +1)** (it applies to every factor); leave **Replicates** = 1, **Centre points** = 0 and **Randomise run order** checked, and note the **Random seed** (default 20261009, or set e.g. `1`). Press **Generate design**.
3. Read the **Design summary** and **Run sheet** tables in the right-hand **Design** panel: 8 runs, with a **Run** column (the run number in the randomised order) and one column per factor holding the coded setting −1 or +1. Optional: press **Download CSV** and open it to confirm the columns.
4. Press **Create dataset**. The run sheet is imported as a new dataset (named after the method, `doe_full_factorial`) and the app switches to the **Analyze** page with it selected. Open **Data** and look at it in **Data View**.
5. In **Variable View**, type `response` as the new variable name, choose **Numeric** and press **Add variable**; then enter the measured responses for the 8 runs in **Data View**. Then open **Analyze → Quality & SPC → Factorial Design Analysis** with **Response** = `response` and **Factor columns (2+)** = `Temperature`, `Pressure`, `Catalyst` (not the `Run` column).

## What you should see

- **Run sheet** table with **8 runs** for the 2³ full factorial (2 × 2 × 2), a **Run** column, coded factor columns for Temperature, Pressure, Catalyst (values −1/+1) in a randomised order that depends on the seed. The **Design summary** table shows Design = Full factorial 2^3, Factors = 3, Runs = 8, and a message says “Generated 8 runs for 3 factors”. With replicates or centre points added, rows increase accordingly (centre points are coded 0).
- The footnote under the run sheet says the levels are coded (−1 / 0 / +1); the sheet does not store your real low and high settings, so keep that mapping in your experiment notes. **Download CSV** saves the sheet (as `doe_full_factorial.csv`); **Add to report** sends the tables to the Report page.
- **Create dataset** adds the run sheet as a dataset with the `Run` and factor columns. Add a numeric `response` and fill in all 8 runs before running **Factorial Design Analysis**: the analysis needs a numeric response for each run. Note that with only 8 runs and no replicates, the default model with all two-way interactions leaves only 1 residual degree of freedom, so its p-values are not trustworthy (choose **Main effects** or add replicates).
- Changing the seed changes run order but not the set of factorial combinations; record the seed and design details in experimental notes.

## Common pitfalls

- Running the experiment in a convenient order instead of the generated randomised order: the **Run** column is the order to follow, and you should record it.
- Adding a response column with text or wrong row alignment; keep numeric, one value per run.
- Forgetting to map coded −1/+1 back to real factor settings when running the experiment; decide the low and high values before you start and write them down.

## Next steps

- [Factorial design analysis](factorial-design-analysis.md)
- [Measurement systems and DOE](../../course/lab27-msa-and-doe.md)
