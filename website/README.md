# Statistics Desktop — showcase website

A static site with no build step (`index.html`, `styles.css`, `app.js`, `logo.svg`).

Maths is typeset with KaTeX 0.18.4 (MIT, in `vendor/katex/`, copied from the frontend's
`node_modules/katex`; woff2 fonts only). Write it as `\( … \)` inline or `\[ … \]` for display,
in the HTML or in strings that `app.js` inserts: a MutationObserver typesets new content.
SVG chart labels can't hold KaTeX, so keep them plain text.

Its look follows the app: the glass panels, colour glows, icon rail and per-section
colours come from `frontend/src/app.css`, `frontend/src/App.svelte` and
`frontend/src/lib/sectionColors.ts`.

The hero is a working miniature of the app with all 22 modules in the sidebar's
order and groups. A tour steps through them and stops as soon as a visitor clicks
the rail. Below it: the 21 test categories, validity guardrails, a Power & Sample
Size section, a Learn section (Test Finder, Test Catalog, study design and
epidemiology calculator, distributions) and an Automation section (scripts,
pipelines, scheduler, run history, CLI).

Where the page shows results, they are real or computed live:

- Output and the Automation scripts use the bundled Clinical Example dataset. The
  Welch result is the engine's `welch_ttest` output. Both example scripts (Python
  in the app's script runner, R with the bundled R) were run and agree:
  B − A = 11.76, 95% CI 8.61 to 14.92, t(71.6) = 7.43, n = 77.
- Graph Explorer shows group A only (n = 73). Table 1 and the Exposure × Disease
  table are computed from the same data. Table 1 has no p-value column, following
  CONSORT for randomised groups.
- Test Finder answers are the top three from the engine's `finder.rank_matches`.
- Category examples are real entries of each category in `engine/catalog.py`;
  guardrail triggers and wording follow `engine/guardrails.py`.
- The Meta-Analysis pane pools the 13 BCG trials (metafor's `dat.bcg`, the app's
  example) by DerSimonian–Laird.
- Power, distributions, the 2×2 epidemiology measures and the Data Tables example
  (the app's Column template: Student's t and Mann-Whitney U, exact when there
  are no ties and n < 50) are computed in `app.js` with standard formulas, and
  were checked against R.

## View locally

```sh
python -m http.server 4173 --directory website
```

Then open http://localhost:4173. Opening `index.html` straight from disk also works
in most browsers.

## Publish

Any static host works, for example GitHub Pages (publish the `website/` folder) or
Netlify/Vercel with `website` as the output directory and no build command.

## Keeping numbers current

Counts on the page (347 analyses, 375 entries in 21 categories, tier split 33/299/15, 58 NIST
datasets, 913 checks) come from `README.md`, `docs/VALIDATION.md` and the app's
Analyze page as of 0.9.0-beta.1. Update them in `index.html` and the `CATS`
and toolkit lists in `app.js` when a release changes them.
