## What this changes

<!-- What and why, in a few sentences. Link the issue it closes. -->

## How it is checked

- [ ] The full engine suite passes (`engine\.venv\Scripts\python.exe -m pytest engine\tests_auto -q`).
- [ ] The frontend checks pass (`npx svelte-check --threshold error`, `npm test`, `npm run build`).
- [ ] A changed or new analysis has a test comparing its numbers with an independent
      reference (R, scipy/statsmodels, or the published formula).
- [ ] `validation_tiers.json` and `release_defaults.json` are regenerated if analyses or
      defaults changed.

## Changed defaults

<!-- List any changed default, or write "None". Changed defaults also go in CHANGELOG.md. -->
