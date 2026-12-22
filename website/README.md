# Mishkah Stats — showcase website

A static site with no build step (`index.html`, `styles.css`, `app.js`, `logo.svg`, and
the `hero/` snapshots).

Maths is typeset with KaTeX 0.18.4 (MIT, in `vendor/katex/`, copied from the frontend's
`node_modules/katex`; woff2 fonts only). Write it as `\( … \)` inline or `\[ … \]` for display,
in the HTML or in strings that `app.js` inserts: a MutationObserver typesets new content.
SVG chart labels can't hold KaTeX, so keep them plain text.

Its look follows the app: the glass panels, colour glows, icon rail and per-section
colours come from `frontend/src/app.css`, `frontend/src/App.svelte` and
`frontend/src/lib/sectionColors.ts`.

The hero is the app itself: `hero/<page>.html` are snapshots of all 22 pages of the
running app (its own markup, engine output and Plotly charts, with the app's state
at the time) and `hero/app.css` is the CSS those pages use, including the styles
CodeMirror and Plotly inject at run time. `app.js` shows them at the app's 1280 × 800
size in a shadow root, scaled to fit, with the app's `@media` breakpoints turned into
`@container` queries so they follow the frame. The app's own sidebar switches pages;
a tour steps through them and stops when a visitor clicks or types in the frame.
The snapshots were taken from a clean engine (no personal data) with the bundled
example datasets: Welch's t-test of Outcome Score, B against A; the BCG meta-analysis;
a 2 × 2 table of Sex × Treatment Response; Table 1 by treatment group; a
group-sequential design; a 2³ factorial; the Clinical comparison pipeline.
They are pictures of the app, not a live copy: retake them when the app's look or
output changes. They were last taken from 1.0.0 with `scripts/capture_hero.js`, whose
first lines say how. Below the hero: the 21 test categories, validity guardrails, a Power
& Sample Size section, a Learn section (Test Finder, Test Catalog, study design and
epidemiology calculator, distributions) and an Automation section (scripts,
pipelines, scheduler, run history, CLI).

Where the page shows results outside the hero, they are real or computed live:

- The Automation scripts use the bundled Clinical Example dataset, restricted to
  ages 40 and over. Both example scripts (Python in the app's script runner, R with
  the bundled R) were run and agree: B − A = 11.76, 95% CI 8.61 to 14.92,
  t(71.6) = 7.43, n = 77.
- Test Finder answers are the top three from the engine's `finder.rank_matches`.
- Category examples are real entries of each category in `engine/catalog.py`;
  guardrail triggers and wording follow `engine/guardrails.py`.
- Power, distributions and the 2×2 epidemiology measures are computed in `app.js`
  with standard formulas, and were checked against R.

## View locally

```sh
python -m http.server 4173 --directory website
```

Then open http://localhost:4173. Serve it rather than opening `index.html` from disk:
the hero fetches its pages, which browsers block for `file://` pages.

## Publish

Vercel publishes the site from `main` (see Fonts and sharing). Any static host works, with
`website` as the folder to publish and no build command.

## Keeping numbers current

The counts on the page (analyses, preparation steps, categories and their bars, validation tiers,
catalog pages, and the dossier's NIST and published-example figures) are checked by
`engine/tests_auto/test_website_numbers.py`, which runs with the engine suite in CI. When a release
changes a number, that test fails and names the phrase to update in `index.html`, `app.js` or
`README.md`. Counts are for what ships with the app: add-on modules are not counted.

Numbers the test does not cover (46 power calculators, 123 R packages, 87 chart types, 26 distributions, 76 teaching graphs,
191 glossary terms, 28 epidemiology functions, the toolkit list) are kept by hand.

For each release, also update by hand in `index.html`: `softwareVersion`, `datePublished` and `downloadUrl`
in the JSON-LD block, the version above the headline and on its button, the download list (links and
sizes), the version DOI under "Who makes it", the dossier's version and date, and the footer.

## Fonts and sharing

All fonts are self-hosted from `fonts/` (SIL OFL 1.1, licences alongside), so the page makes no
third-party requests for fonts: Source Sans 3, Source Code Pro, Source Serif 4 (variable, with optical
sizes) and Amiri (its Arabic subset, for مشكاة). They come from the @fontsource packages.

The site is at https://mishkah-stats.vercel.app, a Vercel project with `website` as its root directory:
every push to `main` publishes it. `og-image.png` (1200×630) is the picture shown when the link is shared.
If the address changes, replace it in `index.html` (canonical link, `og:` and `twitter:` tags, JSON-LD) and
run `python scripts/build_learn.py`, which also writes `sitemap.xml` and `robots.txt`.

## Learn portal

`learn/` holds the Course (the user manual, `docs/manual`), Labs (`docs/course`) and Tutorials
(`docs/tutorials`, with `docs/cheat-sheets` as quick references) as static pages. Don't edit it by
hand: change the Markdown, then run `python scripts/build_learn.py`. `engine/tests_auto/test_learn_portal.py`
fails when `learn/` is out of date, when a link inside it is broken, or when the counts on `index.html`
no longer match. The pages carry their own CSS, script, logo and fonts under `learn/assets/`, so the app
bundles the same folder (`frontend/learn-portal.ts`) and opens it from the Course, Labs and Tutorials
buttons on its start-up and About screens.
