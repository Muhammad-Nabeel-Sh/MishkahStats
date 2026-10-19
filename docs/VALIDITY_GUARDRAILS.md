# Validity Guardrails, Readiness & Smart Defaults

> **Status (2026-10-14):** shipped. Engine: `guardrails.py`, `readiness.py`.
> Frontend: `ValidityCautions.svelte`, the Data View **Check data** scan, and
> smart role defaults in the analysis dialog.

Unlike the Test Catalog's general guidance, these features act on the **actual
data and fit** — they surface specific, actionable problems and, where possible,
a one-click fix.

---

## 1. Validity guardrails

After every (non-prep) analysis, `engine/guardrails.py` inspects the data and the
fit and attaches a `cautions` list to the result (see
`shared/result.schema.json`):

```json
"cautions": [{
  "severity": "high",              // high | medium | info
  "code": "ttest.unequal_variance",
  "title": "Unequal variances",
  "detail": "Variance ratio ≈ 7.1, n ratio ≈ 5.0, Levene p = .003.",
  "recommend": "Welch's t-test does not assume equal variances.",
  "action": {"kind": "rerun", "test_id": "welch_ttest",
             "params": {"dv": "v", "group": "g"}}
}]
```

The frontend renders a **Validity & assumptions** panel under each result. When a
caution carries an `action`, a **“Run <test>”** button re-runs the recommended
analysis with the same roles and appends it to the Output log (`open_test`
actions link to the Test Catalog instead).

Every check is wrapped so a guardrail can never break an analysis.

### Checks

| Family | Cautions (severity) |
|---|---|
| t-tests | unequal variances → Welch (high); non-normal + small n → Mann–Whitney (medium); influential outliers → Yuen (info) |
| ANOVA | Levene p<.05 → Welch (high); non-normal + small groups → Kruskal–Wallis (medium); severe imbalance (info) |
| χ² / 2×2 | expected < 1 or >20% < 5 → Fisher exact / F-F-H / Barnard (high) |
| correlation | \|r − ρ\| > .15 → Spearman (medium); outliers (info) |
| linear regression | heteroscedasticity → robust SE (medium); non-normal residuals (info); Cook's D > 1 (medium); VIF > 10 (medium); n/predictor < 10 (medium) |
| logistic | events-per-variable < 10 → penalised/Firth (medium); separation (high) |
| Poisson | deviance/df > 1.5 → negative binomial (medium) |
| proportions | small counts → exact binomial / Fisher |
| Cox | < 10 events (medium); proportional-hazards check → `r_cox_assumptions` (info) |
| general | used column > 5% missing (medium); constant variable (high); n < 10 (info) |

---

## 2. Analysis readiness (`GET /api/datasets/{id}/readiness`)

A **Check data** button on the Data View scans the active dataset and reports
issues *before* analysis, each with a hint:

- missingness per column (> 5%)
- single-value (constant) columns
- highly correlated numeric pairs (\|r\| ≥ 0.9) — collinearity
- categorical columns with categories under 5 rows — small cells
- extreme skew (skewness > 2)

Read-only and cheap; `engine/readiness.py`.

---

## 3. Smart role defaults

Opening an analysis dialog pre-selects the most likely variables for **required**
roles from the dataset's metadata (`measure` levels), so the user confirms rather
than maps every field:

- continuous roles → `scale` variables
- grouping roles → `nominal`/`ordinal` variables
- multi-variable roles → the first *n* `scale` variables

Everything remains editable, and optional roles are left empty for the user.

---

## 4. File map

**New (engine):** `guardrails.py`, `readiness.py`, `tests_auto/test_guardrails.py`.
**Edited (engine):** `analyzer.py` (attach cautions), `routers/datasets.py`
(readiness endpoint), `shared/result.schema.json` (Caution definition).
**New (frontend):** `ValidityCautions.svelte`.
**Edited (frontend):** `OutputPage.svelte` (render cautions),
`DataPage.svelte` (Check data modal), `dialogs/GenericDialog.svelte` (smart
defaults), `api.ts` (readiness), `types.ts` (Caution), `result-contract.ts`
(regenerated).

---

## 5. Testing

- `engine/tests_auto/test_guardrails.py` — each guardrail family on crafted data, the
  analyzer attaches cautions, and the readiness scan (direct + endpoint).
- Frontend: `npx vitest run` and `npm run build` pass; `svelte-check` may report
  pre-existing type warnings unrelated to this feature.
