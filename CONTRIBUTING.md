# Contributing to Mishkah Stats

Thank you for helping. Mishkah Stats is a free, open-source statistics workbench
for research, so the most valuable contributions are the ones that make its results
more trustworthy: a report of a wrong number, a test that checks an analysis against an
independent reference, or a fix with that test attached.

## Reporting a wrong result

A wrong result is the most serious kind of bug we have. Please open an issue with the
**Wrong result** template and include:

- the analysis and its options (the *Reproduce* code under the result gives both);
- the data, or a small dataset that shows the problem;
- what you expected and where that number comes from (another package and its version,
  a textbook page, a hand calculation);
- the provenance line under the result (app, engine and package versions).

We answer these first. A confirmed wrong result gets a fix, a regression test that
compares with the independent reference, and an entry in the changelog.

## Reporting other bugs and asking for features

Use the **Bug** or **Feature request** templates. For a feature, say which analysis or
workflow you need and, if you can, which package or reference defines it.

Security problems go to [SECURITY.md](SECURITY.md), never to a public issue.

## Setting up

See [docs/DEVELOPER.md](docs/DEVELOPER.md#2-running-from-source) for the full instructions. In short (Windows paths;
use `.venv/bin/python` on macOS and Linux):

```sh
cd engine && python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt -r requirements-dev.txt
cd ../frontend && npm install
cd ../desktop && npm install
```

The bundled R runtime lives in `engine/r/<platform>/`; no system R is needed.

## Running the tests

```sh
# Engine: ~2,800 tests, about 30 minutes; the R-backed ones run when the bundled runtime is present
engine\.venv\Scripts\python.exe -m pytest engine\tests_auto -q

# One file while you work
engine\.venv\Scripts\python.exe -m pytest engine\tests_auto\test_cross_checks_common.py -q

# Frontend
cd frontend && npx svelte-check --threshold error && npm test && npm run build
```

Every pull request must keep the full engine suite and the frontend checks green.

## How the code is organised

- `engine/analyzer.py`: the registry of analyses (`TEST_REGISTRY`): each entry's
  roles, options, defaults and run function.
- `engine/tests/`: the Python implementations; `engine/r_scripts/`: the R ones, with
  their renderers in `engine/*_methods.py`.
- `engine/results.py`: the result contract (tables, figures, steps, citations).
- `engine/validation_tiers.py`: how each analysis's validation tier is derived from the
  tests.
- `frontend/`: the Svelte 5 interface; `desktop/`: the Tauri shell.

[docs/DEVELOPER.md](docs/DEVELOPER.md) explains the design in more detail.

## Adding or changing an analysis

1. Register it in `engine/analyzer.py` with its roles, options and defaults.
2. Return the shared result contract: tables, a step-by-step derivation (`step(...)`),
   citations, and plain-language cautions where an assumption matters.
3. Label what is computed precisely. If the method is a variant (a different
   correction, a different estimator), say so in the table or footnote.
4. Add a **cross-check test**: compare the numbers with an independent calculation (R,
   scipy or statsmodels, or the published formula written out in the test). This moves
   the analysis from *experimental* to *cross-checked*; a published worked example
   reproduced to the printed digits makes it *validated*. See
   `engine/tests_auto/test_cross_checks_*.py` for the pattern.
5. Regenerate the derived files and commit them:

   ```sh
   cd engine
   .venv\Scripts\python -m validation_tiers --write
   .venv\Scripts\python -m release_lock --write
   ```

   A test fails if they are out of date. A change to a default changes the release
   lock on purpose: say so in the pull request and the changelog.

R scripts are re-read on every call. Check that they parse before you run the suite:

```sh
engine\r\win-x64\bin\Rscript.exe -e "invisible(parse('engine/r_scripts/your_file.R'))"
```

## Style

- Python: follow the surrounding code; no new dependencies without discussion (they
  must be shipped in the bundle and listed in `THIRD_PARTY_NOTICES.md`).
- Interface text and result text: plain words, sentence case, short sentences. Say
  what a number is and how it was computed.
- Commit messages: a short summary line in the imperative ("Fix the Holm adjustment"),
  then what changed and why.

## Translations

The interface is in English only. An earlier version translated the navigation and
a few buttons into four languages, but left most of each page in English, so it was
removed in 0.9.0. If you would like to help with proper localisation, open an
issue first so the approach can be agreed.

## Licence of contributions

Mishkah Stats is licensed under the GNU Affero General Public License v3.0 or later.
By submitting a contribution you agree that it is licensed under the same terms
(inbound = outbound); there is no separate contributor agreement. Do not submit code you
cannot license this way, and keep the licences of anything you copy.

## Conduct

Everyone taking part agrees to the [Code of Conduct](CODE_OF_CONDUCT.md).
