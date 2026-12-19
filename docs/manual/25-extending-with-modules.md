# 25. Extending with modules

Analysis **modules** add new analyses to Mishkah Stats without changing the
app. A module is a small folder containing a `module.json` manifest and a
Python file. Once installed, its analysis appears in **Analyze** under the
**Modules** category and gets the same generated dialog, result blocks and
citations as built-in analyses.

This article is for users installing modules and for authors packaging one.
For the SDK's complete technical reference see
[Writing an analysis module](../guide/modules.md).

## Installing an existing module

1. Open **Modules** in the **Reference** group of the navigation rail (the
   page is titled **Analysis Modules**).
2. Press **Install a module (.zip)** and choose the module archive.
3. A message reports whether it installed. The module appears in the table
   with its **Module** name and description, **Version**, **Author**,
   **License** and **Source** (`installed`; bundled modules show `bundled`).

To remove an installed module, press **Remove** on its row. Bundled modules
cannot be removed.

**Trust warning.** Modules are Python code and **run with the app's
permissions, like an R package**. There is no sandbox: install only modules
from authors or sources you trust.

The table also lists **Modules that did not load** with the reason (for
example an invalid manifest or an import error). A broken or invalid module
is skipped as a whole; it never half-loads or breaks the app.

## How a module is structured

A module is a folder:

```text
my_module/
├── module.json
└── analysis.py
```

### The manifest (`module.json`)

The manifest declares the analysis using the same concepts as the built-in
analyses:

```json
{
  "id": "mean_sd_report",
  "name": "Mean and SD Report",
  "version": "1.0.0",
  "author": "Your Name",
  "license": "MIT",
  "description": "Mean, standard deviation and confidence interval for a numeric variable.",
  "category": "Modules",
  "entry": "analysis.py:run",
  "roles": [
    {
      "name": "value",
      "label": "Numeric variable",
      "kind": "variable",
      "required": true
    }
  ],
  "options": [
    {
      "name": "conf",
      "label": "Confidence level",
      "kind": "select",
      "default": "0.95",
      "options": [
        { "value": "0.95", "label": "95%" },
        { "value": "0.99", "label": "99%" }
      ]
    }
  ],
  "citations": [
    "Your method reference here."
  ]
}
```

Rules the manifest validator enforces:

- **Required keys:** `id`, `name`, `version`, `entry`, `roles`.
- **`id`** must be lower-case letters, digits and underscores only, starting
  with a letter, 2–41 characters long (regular expression
  `^[a-z][a-z0-9_]{1,40}$`). The analysis is registered as
  `mod_<id>` (so it may not collide with an existing analysis).
- **`entry`** must be `file.py:function`, with the file inside the module
  folder (path traversal is rejected).
- **`roles`** entries need a unique `name` and one of the kinds:
  - `variable` — one column;
  - `variables` — checklist of several columns;
  - `variables_multi` — multi-column checklist.
- **`options`** entries need a unique `name` (shared with role names too) and
  one of the kinds: `checkbox`, `number`, `select`, `text`, `terms`. A
  `select` must provide its `options` list.
- Optional metadata: `author`, `license`, `description`, `category` (default
  `Modules`), `citations`.

### The entry function (`analysis.py`)

The entry function receives the dataset as a **pandas `DataFrame`**, the
dataset id, and the dialog's options as keyword arguments:

```python
import numpy as np
from scipy import stats

from results import ci, num, result, step, table


def run(df, dataset_id, value=None, conf="0.95", **_):
    x = df[value].dropna().astype(float)
    n = len(x)
    if n < 2:
        raise ValueError("Need at least two non-missing values.")
    mean = float(x.mean())
    sd = float(x.std(ddof=1))
    se = sd / np.sqrt(n)
    level = float(conf)
    tcrit = stats.t.ppf(0.5 + level / 2, n - 1)
    low, high = mean - tcrit * se, mean + tcrit * se

    return result(
        "mod_mean_sd_report",
        "Mean and SD Report",
        [
            table(
                "Summary",
                [
                    {"name": "Quantity", "type": "str"},
                    {"name": "Value", "type": "str"},
                ],
                [
                    ["N", str(n)],
                    ["Mean", num(mean, ".4f")],
                    ["SD", num(sd, ".4f")],
                    [f"{int(round(level * 100))}% CI", ci(low, high, ".4f")],
                ],
                footnote="Confidence interval from the t distribution.",
            )
        ],
        dataset_id=dataset_id,
        steps=[
            step(1, "Sample mean", r"\bar{x} = \frac{1}{n}\sum x_i = " + num(mean, ".4f")),
            step(2, "Standard error", r"SE = s / \sqrt{n} = " + num(se, ".4f")),
        ],
    )
```

`**_` absorbs any extra keyword arguments the engine passes. The wrapper the
app installs around your function automatically:

- adds the manifest's **citations** to the result;
- attaches a `module` block with the module's **id**, **version** and
  **author**, so results are traceable to the module.

Use the helpers from `results` (`result`, `table`, `figure`, `text`/`info`/
`warning`/`error`, `step`, `num`, `ci`, …) so the module's output matches the
app's result contract.

## Packaging and installing your module

1. Test the module by putting its folder directly in the app's
   `<data-dir>/modules/` folder (or with the bundled example workflow) and
   restart/check the **Modules** page; no error should appear under
   **Modules that did not load**.
2. Zip the **module folder** so that `module.json` is either:
   - at the root of the zip (`module.json`, `analysis.py`, …), or
   - one folder down (`my_module/module.json`, `my_module/analysis.py`, … —
     a single top-level folder).
3. On **Modules**, use **Install a module (.zip)** and choose the zip. The
   archive is checked for an invalid manifest and unsafe paths (`../`);
   problems are reported and nothing is installed.
4. A reinstall of the same `id` replaces the installed copy and reloads the
   modules. Use **Remove** to uninstall.

The installed copy lives in the app data folder under `modules/<id>/`.

## Testing checklist for module authors

- **Correctness against an independent reference.** Run your analysis on a
  dataset and compare its numbers with an independent implementation, a
  published example or a hand calculation. The bundled example module
  `engine/modules/weighted_kappa` is cross-checked against a hand computation
  in the app's tests; follow that pattern.
- **Manifest validation.** Try an invalid id, a path outside the folder, a
  duplicate field name and an unknown role/option kind; all should be reported
  and the module skipped.
- **Dialog defaults.** Check that required roles and option defaults behave as
  expected and that options receive the types you expect (numbers vs strings;
  `select` values come as strings as written in `value`).
- **Missing values and edge cases.** Drop missing values for the columns you
  use, and raise a clear `ValueError` for impossible inputs (too few cases,
  constant data); the message is shown to the user.
- **Output contract.** Return one `result(...)` with `table`/`figure` blocks
  and optional `steps`. Avoid printing to stdout as a substitute for a result;
  console output is not saved with the result.
- **Citations.** Add references in the manifest's `citations` array; they are
  added automatically.

## Limits and notes

- Modules run with the app's permissions and are **not sandboxed**.
- Built-in result features such as validation tiers are assigned to the
  app's own analyses; a module's evidence depends on what its author documents
  and tests.
- Modules are not included in saved `.mishkah` projects; the recipient must
  install the module separately to re-run module results.
- The **Modules** page and the built-in example are described in
  [Reference pages](07-reference-pages.md#modules).

Next article: [26. For instructors](26-for-instructors.md).
