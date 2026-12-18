# Lab 30: Module authoring workshop

> **Level:** Advanced · **Time:** 60–75 min · **Datasets:** `clinical_example` ·
> **Prerequisites:** Labs 18 and 29 recommended
> **Manual links:** [Extending with modules](../manual/25-extending-with-modules.md) ·
> [Reference pages](../manual/07-reference-pages.md#modules)

## Learning goals

By the end of this lab, students should be able to:

- inspect and run a bundled analysis module from the **Modules** page and
  Analyze;
- read the `module.json` manifest and entry function of the weighted-kappa
  example;
- package a module as a `.zip`, install it, reinstall and remove it safely;
- recognise validation errors and the security model of modules (trusted code
  with app permissions);
- draft a minimal manifest/entry for a new module and know what tests to add.

## Before you start

Use the app plus the repository source folder
`engine/modules/weighted_kappa/` (ask your instructor if you only have the
installed app; they can show the files). The example module adds **Weighted
Kappa** for two raters, with linear or quadratic weights. Its source files
are `module.json` and `analysis.py`.

## Part 1 — Explore and run the bundled example module

1. Open **Modules** in the **Reference** group. Read the table row:
   **Module** = `Weighted Kappa (example module)` with description,
   **Version** = `1.0.0`, **Author** = `Mishkah Stats`, **License** =
   `AGPL-3.0-or-later`, **Source** = `bundled`. Is there a Remove button?
   Why not?
2. Open **Analyze** and find/search **Weighted Kappa (example module)**
   (under the **Modules** category). Run it with Dataset =
   `clinical_example`, **Rater 1** = `rater1`, **Rater 2** = `rater2`,
   **Weights** = **Linear**.
3. Read the output: the **Weighted Kappa** table with κw, Categories and
   Pairs; the footnote; the citation count/text and module metadata; and the
   step-by-step formula. (Optional: rerun with **Quadratic** and compare κw.)
   Also press **Copy code** on the Output card and note what generic code it
   generates (does it stand alone without the module?).

**Questions.**

- Report the module registry id/name/version/author/license/source, and
  the analysis id shown in Analyze (`mod_weighted_kappa`).
- For `clinical_example` (Rater 1 `rater1`, Rater 2 `rater2`, Linear),
  report κw, Categories and Pairs. What happens with Quadratic?
- Where do the citations and module provenance block in the result come
  from? Did the module add them explicitly, or does the app wrapper add
  them?
- Why is the module **Source** marked `bundled` and the Remove button
  absent? What must a module author provide for a module to appear?

## Part 2 — Read the manifest and entry function

1. Open `engine/modules/weighted_kappa/module.json` in an editor. Record:
   `id`, `name`, `version`, `author`, `license`, `description`, `category`,
   `entry`, the `roles` (names, labels, kind, required) and the `options`
   (name, label, kind, default, choices), and `citations`.
2. Open `engine/modules/weighted_kappa/analysis.py`. Identify:
   - the function signature and which arguments match role/option names;
   - how the dataset is received and missing values are dropped;
   - the result helpers imported from `results`;
   - how `result(...)`, `table(...)`, `step(...)` are used;
   - what `weights` values do.

**Questions.**

- What is the entry point (`entry` value) and how is it located on disk?
- What are the two role names and kinds? Why are both `required: true`?
- What options does the dialog offer, what is its default, and how does the
  code branch on it?
- Which functions from `results` are used, and what does the function
  return? What test id string is passed to `result(...)`?
- What does the app wrapper automatically add to the returned dictionary
  (look at `module_sdk.py` or the manual)? What does `**_` in the function
  signature absorb?

## Part 3 — Package, install, reinstall and remove

1. In the repository root terminal, create the zip with PowerShell:

   ```powershell
   Compress-Archive -Path engine\modules\weighted_kappa\module.json,
     engine\modules\weighted_kappa\analysis.py -DestinationPath weighted_kappa.zip
   ```

   (Use a line without the line break in PowerShell; on macOS/Linux use
   `zip -j weighted_kappa.zip engine/modules/weighted_kappa/module.json
   engine/modules/weighted_kappa/analysis.py`.)
2. On **Modules**, press **Install a module (.zip)** and choose
   `weighted_kappa.zip`. What message appears? Check the table: does Source
   now show `installed` and a **Remove** button appear?
3. Press **Remove**. Read the message and check the table returns to
   `bundled` (the shipped example) with no Remove button. Reinstall once
   more if you want to leave it installed, or remove it to leave the app as
   it was.
4. Notice that installing shows how `module.json` can be at the root of the
   zip (as here) or inside a single top-level folder. The module SDK rejects
   `..` unsafe paths and invalid manifests. Try (in a copy whose manifest `id`
   you have changed to something new such as `my_test`) editing the `id` to
   `Bad-ID` or the entry to `"../analysis.py:run"`, install it and read the
   error; nothing loads. An unsafe path (a zip entry named `../escape.py`)
   is rejected too, but needs a zip tool that lets you name an entry like
   that (Compress-Archive will not), so your instructor may demonstrate it.
   Afterwards check the Modules table and **Remove** any leftover test
   module (see the note in the instructor answers). Do not use real/unsafe
   zips.

**Questions.**

- What exact success message does the Modules page show after installing?
  And after removing?
- What is the difference in the Modules table between installing an existing
  bundled id and a new id? After removing the installed copy, why does the
  bundled module still exist?
- What error does an invalid `id` produce? What error does a path outside
  the module folder produce? Where are modules that fail to load reported?
- **Security:** modules are Python code that runs with the app's
  permissions. What does that mean for installing third-party modules?
  Is there a sandbox? What would you check before installing one?

## Part 4 — Design your own module (paper exercise)

1. Draft a `module.json` for a new simple analysis (for example `mean_ci`:
   mean and 95% confidence interval of one numeric variable). Include:
   unique id, name, version, author, license, description, category,
   `entry` = `analysis.py:run`, one role of kind `variable` (numeric,
   required), optional option(s), citations list.
2. Write a short `run(df, dataset_id, ...)` outline using `results.result`,
   `table`, `step`; drop missing values and validate n ≥ 2; return a result
   with `dataset_id`.
3. List the four things you would test before distributing:
   correctness against an independent reference/hand calculation; manifest
   validation (bad id/entry/kind); edge cases (missing/too few rows); and a
   clean install/uninstall round trip (including an unsafe zip rejection).
4. Explain why a module is not automatically **Validated** or included in
   `.mishkah` projects.

**Questions (answers to build into your draft).**

- Write one complete valid manifest for your proposed module. Which fields
  are required by the validator? Which are optional? What id pattern is
  accepted?
- What are the allowed role kinds and option kinds in this SDK? What extra
  requirement does a `select` option have? Can a role and option share a
  name?
- What happens to a result if the module's `run` raises an exception or if
  its manifest is invalid?
- Why are module results not in saved `.mishkah` projects? What does a
  recipient need to reproduce them?

## Discussion questions

- Why does the module system use a declarative `module.json` instead of
  letting authors modify the main registry in `analyzer.py` or the frontend?
- If a module uses a third-party Python package not installed in the engine
  environment, what happens? How does the bundled environment shape what
  modules can require?
- Suppose a module's result differs from R on some data edge case. What
  would you do before publishing it? Where should citations and validation
  evidence live?
- Modules can be installed from a zip without rebuilding the app. What
  trade-off does that convenience create for security and support?

## Instructor notes and answers

**Answers.**

- **Modules page row:** Module `Weighted Kappa (example module)`, Version
  `1.0.0`, Author `Mishkah Stats`, License `AGPL-3.0-or-later`, Source
  `bundled`; no Remove because only `installed` modules can be removed.
  Analyzer test id: **`mod_weighted_kappa`** (prefix `mod_` + manifest id
  `weighted_kappa`); category `Agreement` appears under Analyze → Modules.
- **Run on `clinical_example`:** rater1/rater2 with Linear weights gives
  **κw = 0.8890**, **Categories = 3.0**, **Pairs = 240.0**; Quadratic gives
  **κw = 0.8914** (same categories/pairs). Output table footnote: "Linear
  disagreement weights." (or Quadratic). The wrapper adds the module
  citations (`Cohen J. Weighted kappa. Psychological Bulletin.
  1968;70(4):213-220.`) and `module` metadata `{id:"weighted_kappa",
  version:"1.0.0", author:"Mishkah Stats"}`; the step formula is supplied by
  `analysis.py` via `step(1, ...)`. Module results are marked validation tier
  **Experimental** (not independently validated). **Copy code** produces a
  generic Python dispatcher that imports the engine, loads `data.csv`, and
  calls `TEST_REGISTRY["mod_weighted_kappa"]["run"](...)`, so it only works
  where the module is installed and loaded. (Test fixture data in the module test:
  a=[1,2,3,1,2,3,3,2], b=[1,2,3,2,2,3,1,2] gives linear κw = **0.5385**
  and quadratic **0.4444**, also verifiable by hand.)
- **Manifest:** keys from file:
  `id: weighted_kappa`, `name: "Weighted Kappa (example module)"`,
  `version: "1.0.0"`, `author: Mishkah Stats`, `license:
  AGPL-3.0-or-later`, description, `category: Agreement`,
  `entry: "analysis.py:run"`, roles `[rater1 (Rater 1, kind variable,
  required true), rater2 (Rater 2, variable, required true)]`, options
  `[weights (label Weights, kind select, default linear, options linear
  Linear / quadratic Quadratic)]`, citations [Cohen 1968].
  `entry` format `file.py:function` and file must resolve inside the module
  folder; `run(df, dataset_id, rater1=None, rater2=None, weights="linear",
  **_)` receives the pandas DataFrame and option values; drops NA pairs;
  reads `results` helpers `result, step, table`; builds table with κw/
  Categories/Pairs; returns `result("mod_weighted_kappa", "Weighted Kappa",
  [table(...)], dataset_id=dataset_id, steps=[step(...)])`. Wrapper adds
  citations and module metadata; `**_` absorbs any extra kwargs the engine
  passes (and option names not used).
- **Packaging/install:** both root-level module.json zip and single top
  folder accepted. Success message **"Installed Weighted Kappa (example
  module)."**; Source becomes `installed` and Remove appears. **Remove**
  message **"Removed weighted_kappa."**; installing the same id replaces
  target then `load_all`; removing the installed copy causes the bundled
  example to load again (verified: source `installed` → removal → source
  `bundled`). Invalid manifest/zip errors (the Modules page shows them as "Not
  installed: ..."): id "Bad-ID" → "invalid module.json: 'id' must be
  lower-case letters, digits and _ (2-41 characters), starting with a
  letter"; entry "../analysis.py:run" → "invalid module.json: 'entry' must be
  'file.py:function' inside the module folder"; role kind "nope" → "invalid
  module.json: role ...: needs a name and a kind (variable, variables,
  variables_multi)"; path `../escape.py` in zip → "unsafe path in the zip:
  ../escape.py". Known quirk: the unsafe-path check runs while the files are
  being written, so files listed before the bad entry (for example
  `module.json`) are already in the user's modules folder; the module can then
  show up as installed (and a same-id install is overwritten), so remove it
  afterwards. Modules that are already on disk but fail to load at startup
  are listed with their reason. Failed modules are listed
  under **Modules that did not load** with reasons or install response
  message "Not installed: ...". Modules run in the engine process with the
  app's permissions — **not sandboxed**; install only trusted modules (like
  R packages); review source/author/license; invalid manifests never
  half-load.
- **Design exercise:** the validator requires the manifest keys `id`, `name`,
  `version`, `entry` and `roles` (and `roles` may be an empty list if the
  analysis needs no role, as for a purely descriptive module). Optional fields
  include `author`, `license`, `description`, `category`, `options`,
  `citations` and `requires`. The `id` pattern is `^[a-z][a-z0-9_]{1,40}$`
  (lower-case letters, digits and underscore, starting with a letter, 2–41
  characters). Role kinds are `variable`, `variables` and `variables_multi`;
  option kinds are `checkbox`, `number`, `select`, `text` and `terms`. A
  `select` option needs a non-empty `options` list. A name may not be reused
  across roles and options (duplicate field error), and `entry` must resolve
  to a `.py` file inside the module folder. A manifest that fails validation
  is never loaded; a `run` exception appears as an analysis error/provenance
  issue and does not crash the app. Module results carry validation tier
  **Experimental** (not independently validated), and modules are not
  embedded in saved `.mishkah` projects; a recipient must have the same
  module installed and the data/code to reproduce them.
  Tests expected: independent reference/known result; invalid manifest
  fields; edge cases with missing values or too few rows; and clean zip
  install/uninstall plus unsafe-path rejection. Module results do get
  provenance metadata/citations, and `run` errors are reported.
- Third-party package missing from bundled Python env → import/load error
  and module fails to load/run; request maintainer/author to depend only on
  bundled packages. Module JSON declarative contract keeps app core stable
  and enables generated dialog/result/citation UI; dynamic zips let users
  extend without rebuilding but trust/security/support risks.

**Teaching notes.** If students lack repository files, show `module.json`
and `analysis.py` projected and use the Modules page/run; pair students so
they can design manifests together. Warn students never to install untrusted
modules—and in a shared classroom machine, do not test unsafe zips beyond
the controlled invalid manifest cases. The Weighted Kappa module is a
bundled example of the SDK, kept out of the built-in analysis catalogue; it
appears under Modules with the **Experimental** validation tier. Point out
that the manifest `entry` and role names must match the function signature;
the SDK passes values through without deep type validation, so the module
itself must check data types and raise useful errors. Its **Copy code**
button generates generic Python dispatcher code that calls
`TEST_REGISTRY["mod_weighted_kappa"]`, which only runs where the module is
installed/loaded.

**Extension.** Package your own `mean_ci` module (from Part 4) as a zip, test
against a hand calculation on `clinical_example` `score`, install/run/remove.
Or compare the bundled module's κ output on `clinical_example` with Lab 18's
kappa analyses. Or open `engine/tests_auto/test_module_sdk.py` and see how
the app tests manifest validation, install, run, uninstall and unsafe zips.

**Checklist for marking.**

- [ ] Module row fields/registry id and κw values (linear/quadratic) correct.
- [ ] Manifest fields/roles/options/entry and wrapper behaviour explained.
- [ ] Zip install/reinstall/remove messages and safety/invalid cases
      correct.
- [ ] Valid module draft and test plan complete; trust/validation/project
      limitations discussed.
