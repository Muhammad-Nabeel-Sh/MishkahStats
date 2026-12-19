# Packaging and installing a module

> **Level:** Advanced · **Time:** 10 min ·
> **Datasets:** `clinical_example` ·
> **Manual links:** [Extending with modules](../../manual/25-extending-with-modules.md) · [Reference pages — Modules](../../manual/07-reference-pages.md)

## Goal

Package the bundled weighted-kappa example as a `.zip`, install it on the **Modules** page, run it in Analyze, then remove the installed copy.

## Steps

1. In the root of the source checkout, create a zip containing `module.json` and `analysis.py` from `engine\modules\weighted_kappa\` (PowerShell, one line):

   ```powershell
   Compress-Archive -Path engine\modules\weighted_kappa\module.json, engine\modules\weighted_kappa\analysis.py -DestinationPath weighted_kappa.zip
   ```

2. Open **Modules** (Reference group). Read the bundled row: Module **Weighted Kappa (example module)**, Version **1.0.0**, Author **Mishkah Stats**, License **AGPL-3.0-or-later**, Source **bundled** (no Remove button).
3. Press **Install a module (.zip)** and choose `weighted_kappa.zip`. Read the confirmation message; check the row **Source** becomes **installed** and a **Remove** button appears.
4. Open **Analyze**, search **Weighted Kappa (example module)** (Modules category; test id `mod_weighted_kappa`). Run on `clinical_example` with **Rater 1** = `rater1`, **Rater 2** = `rater2`, **Weights** = **Linear**. Read the table (κw, Categories, Pairs), citation and module metadata.
5. Return to **Modules** and press **Remove**; read the message and confirm the row returns to Source **bundled** with no Remove button.

## What you should see

- Install message: **“Installed Weighted Kappa (example module).”** Source becomes `installed`; Remove appears. Because the id `weighted_kappa` matches the bundled module, installing a copy makes the installed version load first; removing it restores the bundled example (Source `bundled`).
- **Remove** message: **“Removed weighted_kappa.”**
- Run result on `clinical_example` (Linear): **κw = 0.8890**, **Categories = 3.0**, **Pairs = 240.0**; **Quadratic** gives **κw = 0.8914**. Output includes citation **Cohen J. Weighted kappa. Psychological Bulletin. 1968;70(4):213-220.**, module metadata (`id: weighted_kappa`, `version: 1.0.0`, `author: Mishkah Stats`), validation tier **Experimental**, and a step formula. **Copy code** generates generic `TEST_REGISTRY["mod_weighted_kappa"]` dispatcher code that requires the module to be installed/loaded.
- Invalid packages are rejected cleanly (e.g., bad `id` → lower-case letters/digits/underscore error; bad `entry` → must be `file.py:function` inside folder; zip with `../escape.py` → unsafe path error; corrupt `module.json` → a JSON parsing error). A failed install shows **Not installed:** followed by the reason. Modules run with the app's permissions (not sandboxed): install only trusted modules.

## Common pitfalls

- Zipping the parent folder with extra files or `__pycache__`, or placing `module.json` in a nested/ambiguous structure: keep `module.json` at zip root or inside one single top-level folder.
- Forgetting `module.json` must pass manifest validation (`id`, `name`, `version`, `entry`, `roles`) and `entry` must point inside the module folder.
- Treating module results as validated or embedded in `.mishkah` projects: they are Experimental and recipients must install the module to reproduce them.

## Next steps

- [Module authoring workshop](../../course/lab30-module-authoring.md)
- [Command-line batch runs](cli-batch-runs.md)
