# Writing an analysis module

A module adds an analysis without changing the app: a folder with `module.json` and a Python file, zipped
and installed from **Modules** (Reference section of the rail). The bundled example is
`engine/modules/weighted_kappa`.

```json
{
  "id": "weighted_kappa",
  "name": "Weighted Kappa",
  "version": "1.0.0",
  "author": "A. Author",
  "license": "MIT",
  "category": "Agreement",
  "entry": "analysis.py:run",
  "roles": [{"name": "rater1", "label": "Rater 1", "kind": "variable", "required": true},
            {"name": "rater2", "label": "Rater 2", "kind": "variable", "required": true}],
  "options": [{"name": "weights", "label": "Weights", "kind": "select", "default": "linear",
               "options": [{"value": "linear", "label": "Linear"}]}],
  "citations": ["Cohen J (1968). Weighted kappa. Psychological Bulletin 70, 213-220."]
}
```

The entry function receives the dataset as a pandas `DataFrame` and the dialog's values as keyword
arguments, and returns a result built with the app's helpers:

```python
from results import result, table, step

def run(df, dataset_id, rater1=None, rater2=None, weights="linear", **_):
    ...
    return result("mod_weighted_kappa", "Weighted Kappa", [table(...)], dataset_id=dataset_id, steps=[step(...)])
```

Roles are `variable` (one column) or `variables` (several); options are `checkbox`, `number`, `select` or
`text`. A module whose manifest is invalid is reported on the Modules page and not loaded. Modules run with
the app's permissions: install only modules you trust, and test yours the way the app tests its own
analyses: against an independent computation.
