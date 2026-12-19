# First R script with sd_table, sd_figure, sd_plot

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `mtcars` ·
> **Manual links:** [Scripting with R](../../manual/17-scripting-r.md) · [Projects and automation — Script editor](../../manual/08-projects-and-automation.md)

## Goal

Run an R script in the Script editor using `sd_table`, `sd_figure` (ggplot2) and `sd_plot` (base graphics), and save a summary dataset.

## Steps

1. On **Data**, choose **mtcars** (32 rows). Open **Automation → Script editor**; set **Language** = **R**, **Dataset** = `mtcars`, timeout 60.
2. Enter and run:

   ```r
   sd_table(data[1:5, c("mpg", "wt")], title = "First cars")
   sd_figure(
     ggplot2::ggplot(data, ggplot2::aes(x = wt, y = mpg)) +
       ggplot2::geom_point(),
     title = "MPG vs weight"
   )
   sd_plot({ plot(data$wt, data$mpg, main = "MPG vs weight") },
           title = "Base R plot")
   summary <- aggregate(mpg ~ am, data = data, FUN = mean)
   sd_table(summary, title = "MPG by transmission")
   sd_save("mtcars_summary_r", summary)
   ```

3. Read the **Result** panel (tables and PNG figure images), **Console** (R messages/errors), **Saved** (`mtcars_summary_r`). Confirm the footer shows completed and R version.
4. Optional: use `Examples…` to load an R example; press **Export** to download the script from the editor.

## What you should see

- **First cars** table: first 5 rows of `mpg`/`wt` (21 / 2.62, 21 / 2.875, 22.8 / 2.32, 21.4 / 3.215, 18.7 / 3.44).
- Two **image** blocks: “MPG vs weight” from ggplot2 and “Base R plot” from base graphics, rendered as PNG images (110 dpi) in Result.
- **MPG by transmission** table: 2 rows × 2 columns (`am`, `mpg`): mean **17.147** for am=0 and **24.392** for am=1; **Saved** `mtcars_summary_r` is **2 rows × 2 columns** (only mean because `aggregate` computed FUN=mean).
- `sd_table` renders tables, `sd_figure` renders ggplot objects, `sd_plot({...})` captures base graphics, `sd_save(name, df)` saves a dataset back to the app; R figure/table results appear in Result/Saved/Console.

## Common pitfalls

- Entering Python helper calls (`table()`, `figure()`, `analyze()`, `sql()`) in R: use the `sd_*` functions for R; `analyze`/`sql` are Python SDK features.
- Expecting ggplot objects to print automatically outside `sd_figure()`; wrap them in `sd_figure(...)`.
- Forgetting `data` is the R data.frame name (not `df`/`dataset`), and column names are case-sensitive (`mpg`, `am`, `wt`).

## Next steps

- [Building and running a pipeline](building-running-pipeline.md)
- [Scripting with R](../../manual/17-scripting-r.md)
