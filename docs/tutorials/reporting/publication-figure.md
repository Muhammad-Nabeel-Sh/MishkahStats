# Making a publication figure

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `iris` ·
> **Manual links:** [Publication tables and exports — Publication figures](../../manual/20-publication-tables-and-exports.md) · [Reports and graphs](../../manual/05-reports-and-graphs.md)

## Goal

Format a Graph Builder figure for a journal with journal column size, 300 dpi, legible fonts and a title, then add it to the report with a caption.

## Steps

1. On **Data**, choose **iris**. In **Graph Builder**, render a **Means Plot (CI)** (**Factor (X)** = `Species`, **Outcome** = `Petal.Length`) or a **Box Plot** (**X variable** = `Species`, **Y variable** = `Petal.Length`).
2. Press **Publication figure** on the figure. Choose **Preset** = **Single column (85 × 65 mm)** (or **Double column (175 × 110 mm)** if wide); set **Resolution** = **300 dpi (print)** (or 600 dpi for line art), **Text size** = Auto (or 8 pt), **Typeface** = **Times New Roman (serif)**, and tick **Include the title** only if the caption will not carry it. Inspect the preview.
3. Press **Add to report** in the dialog (not only **Save PNG**) so the figure becomes a numbered figure block in the Report page. Optionally also press **Save PNG**, **Save SVG** or **JPEG** to download an image.
4. In the Report page, select the figure block: type the **Title** (the caption text, e.g., `Petal length by iris species (mean and 95% CI)`; the figure number is added for you), an optional **Note**, and **Width (in)** (e.g., 5.5 in). Check that the caption appears below the figure in APA 7.
5. Export/report preview to check legibility; save the project.

## What you should see

- Publication figure dialog controls: preset, width/height/unit, resolution (150/300/600/1200 dpi), text size (Auto or 6–24 pt), typeface (Times New Roman, Georgia, Palatino, Cambria, Arial/Helvetica) and include-title toggle. The preview shows the resized figure.
- **Save PNG**, **Save SVG** and **JPEG** download an image; **Add to report** inserts the figure block in the report. **Single column (85 × 65 mm)** at 300 dpi matches a typical journal column; vector SVG is best for line art.
- In the report, the figure gets an automatic number (Figure 1…) and caption; APA 7 prints **figure captions below figures**, table captions above tables. Width controls print size; the Word export embeds each figure as a 300-dpi PNG.
- The chart's `Petal.Length` group means (setosa 1.46, versicolor 4.26, virginica 5.55; the box plot medians are 1.50, 4.35 and 5.55) do not change with formatting; titles/captions should be descriptive, not decorative.

## Common pitfalls

- Pressing only **Save PNG** and pasting it manually, losing automatic numbering/caption/report tracking.
- Using tiny fonts or low dpi; check the exported PDF/Word at print size.
- Putting the figure caption above the figure in APA 7 (APA figures below; tables above).

## Next steps

- [Exporting Word, PDF, PowerPoint, HTML, LaTeX and Markdown](report-exports.md)
- [Adding references and managing numbering](references-numbering.md)
