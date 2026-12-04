# Test Finder Audit and Revamp Plan

**Date:** 2026-11-13  
**Scope:** `engine/finder.py`, `engine/finder_schema.py`, `engine/routers/tests.py`, `engine/schemas.py`, the finder tests, and `frontend/src/lib/components/FinderPage.svelte`.

---

## Verdict

Clean code, weak decision product. The registry/catalog integration is a real asset, and the matching kernel is readable and deterministic. But the finder is a hand-maintained six-field filter over only **184 of 296** catalog entries, with a second question layer that exists only in the browser, a large amount of stale or dead content, and tests that mostly assert “something came back” rather than “the right thing came back.”

I would keep `TEST_REGISTRY`, `REGISTRY_DETAILS`, and the catalog. I would revamp the finder’s knowledge model, matcher, and wizard.

> **Status note:** the findings below describe the pre-P0 state that motivated the work. P0–P4 have since been implemented; see the implementation logs below for what changed and the current acceptance results.

---

## What was reviewed

- `engine/finder.py`, `engine/finder_schema.py`, `engine/routers/tests.py`, `engine/schemas.py`
- `engine/registry_details.py` and the R/legacy detail modules it merges
- `engine/tests_auto/test_finder.py`, plus finder references in `test_api_app.py`, `test_catalog.py`, and `test_definitions_schema.py`
- `frontend/src/lib/components/FinderPage.svelte`, `TestCatalogPage.svelte`, `api.ts`, and `types.ts`
- The live data: 296 detail entries, 90 recommended-check mappings, 12 objectives, and 129 refinement tokens

The finder suite passes: **13 tests in ~40 seconds**. The green result is misleading.

---

## What is genuinely good

- Canonical `test_id` vocabulary across registry, catalog, finder, and Analyze.
- Small, pure matching functions with no hidden state or ML.
- Sensible normalization intent: descriptive legacy values are not allowed to poison matching.
- Explicit sentinel tests (`pca`, `factor_analysis`, `bootstrap_ci`, etc.) and a Finder → Analyze token-resolution test.
- Recommended assumption checks are integrated into result cards.
- Detail pages are rich and useful; the content exists.
- Deterministic, testable architecture — a good base to build on.

The problem is not code quality. It is the **knowledge model and decision semantics**.

---

## Two-minute reproductions

1. Open **Test Finder**, choose **Multilevel / Longitudinal**, leave the defaults, and click **Find My Test** → **0 results**.  
   Even a fully specified repeated-measures case (`Continuous`, `Categorical`, `2`, `Dependent`, `Normal`) returns **0 results**. Only 26 of 588 full answer combinations match for this objective.

2. Choose **Comparison**, `Continuous`, `Categorical`, `2`, `Independent`, `Non-normal` → **12 matches**. The finder auto-selects the first refinement option, so the result list shows only **2** tests. The other 10 cannot be displayed; there is no “show all matches” option.

3. Choose **Survival Analysis** with no predictor → **0 results**. Kaplan–Meier is unreachable for a single-arm survival study.

4. Choose **Association/Correlation** with a continuous outcome and a categorical predictor → **0 results**. The finder cannot express “compare means across categories” under association.

---

## Findings

### P0 — correctness and trust

#### 1. The final decision is made in the browser, not the engine

`FinderMatchRequest` has only the six wizard fields (`engine/schemas.py:67-73`). The `FinderPage.find()` call sends exactly those (`FinderPage.svelte:137-160`); the refinement answer is never sent back. `get_conditional()` returns a first question and an option-to-test mapping (`finder.py:235-265`), then the UI filters client-side via `shownTests` (`FinderPage.svelte:162-166`).

Consequences:

- The recommendation path is not reproducible through the API.
- There is no multi-step decision state, no audit trail, and no record of why a test was chosen.
- `/api/finder/match` cannot answer “what if I choose option B?” — only the UI can, and only locally.
- The API response and the UI result can diverge without any test noticing.

This is the central architectural flaw: a server-side matcher plus a client-side refinement engine with no shared contract for the final decision.

#### 2. The match list is auto-narrowed and the options do not cover it

`find()` auto-selects `conditional.options[0]` (`FinderPage.svelte:154-156`). `shownTests` then displays only that option’s tests, even though the user has not deliberately chosen a refinement (`FinderPage.svelte:162-166`). There is no “All matches” option and no way to clear the radio group.

Worse, `get_conditional()` intersects each option with the matched set but **does not require the union of options to cover the matches** (`finder.py:254-263`). Measured worst cases:

- Comparison, ordinal/non-normal, two independent groups: 12 matches, refinement shows 2, **10 dropped**.
- Survival with a continuous predictor: 11 matches, options cover 2, **9 dropped**.
- Trend: 10 matches, options cover 2, **8 dropped**.

The subset test (`test_refinement_options_are_a_subset_of_matches`) passes precisely because it only checks subset, never coverage.

There are also **17 configured refinement options that are dead for every fully specified UI path** — they never appear:

- Comparison: “Test equivalence within bounds — TOST”, “Permutation MANOVA”
- Association: “Point-Biserial”
- Diagnostic Accuracy: “Calibration”, “Hosmer–Lemeshow”
- Structure Discovery: “Scale reliability”, “Item analysis”
- Multilevel: 10 options across the model and diagnostic branches

The decision tree contains branches that cannot be reached and tests that cannot be shown.

#### 3. Common user journeys dead-end

After switching objective, `resetAnswers()` uses the global defaults `Continuous / None / 1 / Independent / Normal`. Those defaults produce:

| Objective | Default result |
|---|---|
| Association/Correlation | **0** |
| Diagnostic Accuracy | **0** |
| Survival Analysis | **0** |
| Structure Discovery | **0** |
| Multilevel / Longitudinal | **0** |
| Prediction | 1 (`bootstrap_ci`, a CI method, not a prediction model) |

Only Comparison, Agreement, Trend, Equivalence, Causal, and Missing produce anything defensible from defaults. Only one objective (Comparison) has hints for bad inputs (`finder_schema.py:561-571`). Every other dead end says “try adjusting your selections” with no guidance.

The Multilevel objective is effectively broken. Seven of its nine details require `independent_var: Multiple Continuous` and `relation: Independent`; `r_mmrm` requires “More than 2” groups (`registry_details_r.py:156-161`, `:322-327`). A two-group repeated-measures design — the canonical multilevel case — matches nothing. The tests pass because they query `{"objective": "Multilevel / Longitudinal"}` with missing fields, which the matcher treats as wildcards (`test_finder.py:159-173`).

#### 4. The six-field model cannot represent the questions the wizard asks

The criteria vocabulary is `dependent_var`, `independent_var`, `groups`, `relation`, and `distribution`. That is too thin for the decisions being made:

- **`groups`** means group count in Comparison, raters in Agreement, measurements in paired designs, and clusters in Multilevel. The label even says “Number of groups / raters.”
- **`relation`** conflates paired vs independent samples with clustered vs independent observations. The R mixed-model entries use `relation: Independent` for clustered data, which is semantically wrong.
- **`distribution`** means outcome distribution in some tests and residual distribution in others. The R entries use prose such as “Normal (residuals)” and “Binomial, Poisson, … given the random effects”; all of it is normalized to wildcard.
- There is no sample size, design type, covariate count, censoring, repeated-measures count, missingness mechanism, or preference for robust/exact methods. The refinements ask about sample size, variance equality, distribution shape, and outcome categories, but those answers never reach the engine.
- Categorical predictors are largely unsupported for regression. Prediction with a `Continuous` outcome and a `Categorical` predictor returns only `bootstrap_ci`. Association with a `Continuous` outcome and a `Categorical` predictor returns nothing.
- Single-arm survival returns nothing; Kaplan–Meier requires a predictor.
- The objectives mix **goals** (Comparison, Prediction), **designs** (Multilevel/Longitudinal), and **methods** (Causal Inference), which makes matching brittle and conceptually confused.

#### 5. Reachability and data drift

Of 296 detail pages:

- **184** have one of the 12 wizard objectives and are reachable in principle.
- **101** have no `objective` at all.
- **11** have an objective string outside the wizard vocabulary.

Some of the 101 are intentionally catalog-only (35 assumption diagnostics, 6 reporting tables). The other ~60 are real analyses the finder cannot recommend: Bayesian tests, SPC/quality charts, penalized/quantile/robust/Tobit/zero-inflated regression, partial/distance/canonical correlation, scale tests, ARIMA/seasonal decomposition, and more.

The 11 strays include important model builders:

`r_nonlinear_regression`, `r_linear_model`, `r_generalized_linear_model`, `r_mixed_model`, `r_generalized_mixed_model`, `r_gee_model`, `r_survival_model`.

Their objectives are prose strings (“Relationship”, “Time to event”, “Model a non-normal outcome with clustered or repeated observations”) and their criteria use prose values. `_normalize_rule_value()` silently drops those values to wildcards, so the data looks usable while the tests remain unreachable.

In total, **110 criteria are silently wildcarded**: 80 intentional `"any"` sentinels plus **30 prose criteria on those 7 R entries**. The engine never reports that it ignored an authored constraint.

---

### P1 — maintainability

#### 6. Three sources of truth, and several duplicate vocabularies

The finder claims to be the “single source of truth,” but the model is spread across:

- `finder_schema.py`: objective fields, options, refinements, hints
- `finder.py`: `_ENUM_VALUES` duplicates those options
- `FinderPage.svelte`: `FIELD_ORDER`, `FIELD_LABELS`, `FIELD_DEFAULTS`
- `registry_details*.py`: criteria written in five different vocabularies
- `finder.py`: `_LEGACY_ALIASES`, `_CHECK_TO_TEST_ID`
- `recommended_checks.json` plus the hand-maintained display-name mapping
- `finder_schema.py`: refinement token lists, which are yet another test-id list

There are also three independent implementations of guard matching:

- `matches_rule()` in Python
- `refinement_applies()` in Python
- `whenMatches()` in Svelte

They have subtly different wildcard and empty-string behavior. Adding one test requires edits in several places and can still silently fail to appear.

#### 7. The tests are green but weak

The suite reads like a changelog of past fixes, not a specification of correct behavior. Most assertions are non-emptiness, subset, or union:

- `test_every_objective_can_return_a_test` finds the one combination in 1,764 that works and stops. Multilevel can be 96% empty and still pass.
- `test_r_backed_tests_are_reachable_by_objective` queries only `{"objective": ...}`; missing fields become wildcards. It tests the API, not the UI.
- `test_refinement_options_are_a_subset_of_matches` skips empty options and never checks coverage, so 17 dead options pass.
- `test_no_orphan_wizard_tests` only considers the 184 in-vocabulary tests; the 101 no-objective and 11 stray entries are outside its universe.
- `test_finder_tokens_resolve_to_analyze` collects only tokens that are actually emitted after intersection; a typo in a never-emitted token is invisible.
- `test_api_app.py:216-220` sends a nonsense objective string and only asserts that the response contains a `"matches"` key. It passes with an empty list.
- There are no golden tests such as “two independent normal groups → Welch/Student t-test”, no tests for invalid input, fixed fields, empty objective, objective spelling, refinement answers reaching the server, or frontend behavior.
- The heaviest content tests validate the **archival** `test_definitions.json`, while the live `finder_schema.py` and `registry_details.py` criteria are only checked for non-emptiness.

Runtime is also avoidable: ~40 seconds, with 15.5 seconds in the token test and ~15 seconds in two endpoint tests that rebuild the FastAPI app. A cached match matrix and a session-scoped app fixture would bring this down to a few seconds.

#### 8. API contract gaps

- `FinderMatchRequest` has no required fields and no enum validation. `POST /api/finder/match` with `{}` returns **195 matches** — every test with an `objective` key. `{"objective": null}` does the same.
- Invalid values are accepted. `Comparison` + `distribution: "Bogus"` returns 6 results because rules with a concrete distribution simply do not match; the invalid input is not rejected.
- Fixed fields are not enforced. Survival Analysis’s DV is “fixed” in the schema, but the request can set it to `Continuous`, and the matcher returns 0 instead of rejecting or coercing.
- `finder.py:8-10` documents `GET /api/finder/definition`, but no such route exists.
- No response models; matches are bare IDs with no names, reasons, caveats, availability, or schema version.
- No request ID or revision, so the UI cannot safely discard out-of-order responses.

#### 9. Frontend and UX debt

- `FinderPage.svelte` is 546 lines and duplicates the entire detail-page renderer from `TestCatalogPage.svelte`.
- The catalog payload is **666 KB** (591 KB is `registry_details`). Both pages fetch it independently on mount; navigating away destroys the component and the next visit re-fetches and re-parses it (`App.svelte:362-365`, `FinderPage.svelte:103-111`, `TestCatalogPage.svelte:122-142`).
- Results are not cleared or marked stale when answers change. The user can change `distribution` and still see results from the previous query.
- No loading state, no request cancellation, no retry; raw `String(e)` errors.
- Fixed fields can still be edited. Survival’s `dependent_var` is in both `fields` and `fixed` (`finder_schema.py:583-585`), so the UI renders an editable DV select and then says it is fixed. The backend does not enforce it.
- No “show all matches”, no ranking, no “why this test”, no “not recommended because”, and no availability badge for R-backed tests.
- No deep links or URL state; refreshing loses the decision.
- Accessibility: results updates are not announced, errors lack `role="alert"`, and the results panel has no live region.

#### 10. Data hygiene

- 51 catalog entries have 64 detail fields that are **tuples rather than strings** (all single-element tuples). `FinderDefinition` in `types.ts` declares `string | null`; the API returns arrays. It happens to render because `RichText` coerces via `String(...)`, but the contract is wrong and will break other consumers or stricter renderers.
- 296 detail pages live in Python source. Content edits require code changes and inflate import time; a JSON/YAML content store with validation would be easier to review and localize.
- The catalog is a monolith: all details, checks, categories, and objectives in one payload. The UI only needs the wizard schema at first; details can be lazy-loaded.

---

## Scorecard

| Area | Rating | Comment |
|---|---|---|
| Decision correctness | 🔴 | Final answer is client-side; common paths dead-end; multilevel is mostly broken |
| Catalog coverage | 🟠 | 184/296 reachable; ~60 analyses invisible |
| Data quality | 🟠 | 30 prose criteria, 17 dead options, inconsistent vocabularies |
| Maintainability | 🟠 | Multiple hand-synced sources; adding a test is fragile |
| API robustness | 🔴 | Missing objective returns everything; invalid inputs accepted; fixed fields unenforced |
| UX | 🔴 | Default dead ends, auto-narrowing, stale results, no guidance/ranking |
| Test strength | 🟠 | Green but mostly non-emptiness; no golden recommendations |
| Backend performance | 🟢 | ~0.76 ms per match, ~5 ms catalog build |
| Frontend performance | 🟠 | 666 KB catalog re-fetched per mount |

---

# Revamp plan

My recommendation is a **staged revamp**, not a big-bang rewrite. The registry and detail pages are the valuable content; the finder’s decision layer is the liability.

## Principles

1. **One typed knowledge base** — criteria, questions, and refinements derive from it.
2. **Server-authoritative decisions** — the browser renders questions; it does not filter the answer set.
3. **Rank, don’t just filter** — return a primary recommendation, alternatives, and exclusions with reasons.
4. **Never dead-end silently** — if the answer is underspecified, return the next useful question or a ranked shortlist with caveats.
5. **Make uncertainty explicit** — “not sure” is a valid answer; show assumption warnings rather than forcing a false choice.
6. **Keep the registry IDs** — no parallel taxonomy.

## Target architecture

```
engine/finder/
  models.py        # Pydantic domain types: TestSpec, Question, AnswerState, Match
  knowledge.json   # per-test decision metadata (validated at import/CI)
  questions.py     # derive visible questions/options from the knowledge base
  engine.py        # hard constraints + scoring + explanations
  catalog.py       # small wizard schema; lazy detail lookup
  router.py        # /api/finder/v2/decide
```

Keep `engine/finder.py` as a compatibility shim re-exporting the old functions during migration.

### Knowledge model

Instead of “objective + five loose strings,” give each test structured decision metadata:

```json
{
  "id": "welch_ttest",
  "family": "comparison",
  "method": "parametric",
  "outcomes": ["continuous"],
  "designs": ["independent"],
  "groups": [2],
  "predictor_roles": ["group"],
  "assumptions": {
    "normality": "preferred",
    "equal_variance": "not_required"
  },
  "sample_size": { "min": 2, "asymptotic": 30 },
  "alternatives": ["student_ttest", "mann_whitney"],
  "availability": ["python"],
  "priority": 100
}
```

This is enough to derive the questions, validate the answers, rank the matches, and explain them.

### Matching

**Stage 1 — hard eligibility:** objective/family, outcome type, design, number of groups/measurements, required predictor roles, required data features (censoring, weights, repeated measures). Violations exclude a test with a reason.

**Stage 2 — score:** assumption fit, method preference (parametric vs robust/exact), sample-size suitability, availability, parsimony, and curated priority. Return top N plus “also appropriate” and “not recommended because.”

Example: two independent groups, continuous outcome, normal, equal variances unknown →

1. Welch’s t-test (default; robust to unequal variance)
2. Student’s t-test (if equal variances assumed)
3. Mann–Whitney U (sensitivity / non-normal alternative)

Every result carries `why`, `caveats`, `assumptions`, `requires_r`, and a link to Analyze.

### API

```http
POST /api/finder/v2/decide
{
  "answers": {
    "objective": "comparison",
    "outcome": "continuous",
    "design": "independent",
    "groups": 2,
    "distribution": "unknown"
  },
  "preferences": { "method": "auto" },
  "limit": 10
}
```

Response:

```json
{
  "schema_version": "2026-11-01",
  "questions": [
    {
      "id": "equal_variance",
      "prompt": "...",
      "options": ["yes", "no", "not_sure"]
    }
  ],
  "matches": [
    {
      "test_id": "welch_ttest",
      "name": "Welch's t-test",
      "score": 94,
      "why": ["Independent groups", "Continuous outcome", "Robust to unequal variances"],
      "caveats": ["Requires independent observations"],
      "availability": { "python": true, "r": false }
    }
  ],
  "excluded": [
    { "test_id": "student_ttest", "reason": "Equal variances not assumed" }
  ],
  "state": { "complete": true }
}
```

The old endpoint can remain for one release, but it should require `objective` and reject invalid enums immediately.

### Frontend

- Stepper with 3–5 conditional questions, rendered from the server schema. No hardcoded `FIELD_ORDER` or defaults.
- Every question supports **“Not sure”**; the engine returns a ranked shortlist and asks the highest-information next question.
- Results grouped into **Best match / Also appropriate / Not recommended**, each with why/caveats/assumptions and “Run in Analyze.”
- **No auto-selection.** Show all matches first; refinement is an explicit choice.
- Clear or mark results stale when answers change; debounce if live results are desired.
- Cache the small schema once in a Svelte store; lazy-load detail pages by test id.
- Extract a shared `TestDetail.svelte` used by Finder and Catalog.
- Add URL state (`#finder?...`) so decisions are shareable.
- Add loading, retry, `role="alert"`, and an `aria-live` results region.

### Content

- Classify all 296 detail pages as **findable** or **catalog-only** with an explicit reason. No accidental exclusions.
- Map the ~60 invisible analyses into new objectives: Regression/Modeling, Bayesian Inference, Quality/SPC, Time Series/Forecasting, Psychometrics/Scale, and possibly Mediation/SEM.
- Replace prose criteria on the seven R model builders with canonical dimensions.
- Fix Multilevel: separate `design=repeated/clustered`, `n_measurements`, `n_clusters`, and `predictor_role` instead of overloading `groups` and `relation`.
- Fix Survival: allow no-predictor Kaplan–Meier; separate time/event/censoring.
- Decide policy for diagnostics/reporting: catalog-only, with links from analyses, not finder recommendations.

### Tests

1. **Golden recommendation table** — ~20 canonical scenarios with expected top 3. This is the single most valuable test.
2. **Schema validation** — every objective, option, guard value, token, and test id is valid at import; fail CI on stray or prose criteria.
3. **Reachability** — every `findable` test is returned by at least one valid answer path; every configured refinement option is non-empty for at least one valid path; union coverage of options covers the parent matches.
4. **Property tests** — adding a constraint never increases the match set; refinement never introduces a test outside the parent set; no duplicate ids; all results satisfy declared hard constraints.
5. **API contract** — missing/invalid objective returns 422; fixed fields are enforced; refinement answers change the response; an empty body never returns the catalog.
6. **Frontend component tests** — defaults, zero-result guidance, refinement choice, stale-result clearing, loading/error, and keyboard accessibility.
7. **Performance** — match under 50 ms; catalog schema under 100 KB; a budget test catches payload growth.
8. **Fixtures** — compute the 1,764-combination matrix once per session; share the FastAPI test app. Target finder suite under 5 seconds.

### Phases

| Phase | Work | Acceptance | Effort |
|---|---|---|---|
| **P0 — stop the bleeding** | Require objective + enum validation; reject empty/invalid; enforce fixed; remove auto-select; add “show all”; fix or hide Multilevel; fix Survival field; remove dead options; add 10 golden tests | No default objective returns 0; invalid requests 422; no dead options; multilevel either fixed or hidden; finder suite under 10 s | 1–2 days |
| **P1 — single source of truth** | Introduce typed `TestSpec` knowledge; generate wizard schema; delete `_ENUM_VALUES` and frontend defaults duplication; classify all 296 details; canonical criteria validation | 100% of details classified; zero prose criteria; one schema source; all findable tests reachable | ~1 week |
| **P2 — decision engine + UX** | Hard filter + scoring + reasons/availability; server-side refinement state; multi-step stepper; ranked results; “not sure”; cache/lazy-load; shared detail component | 20 golden scenarios pass; every result has reasons/caveats; refinement answers reproducible via API; frontend tests | 2–3 weeks |
| **P3 — differentiation** | Dataset-aware prefill; sample-size/power link; estimation-first (effect size + CI); decision provenance in run history; shareable URLs; localization | Finder → Analyze round-trip with recorded rationale; effect-size guidance; accessibility audit | 1–2 weeks |

**Total:** roughly 4–6 focused weeks for the revamp, or 1–2 weeks for a solid upgrade in place (P0 + P1).

## What not to do

- **Do not add more hand-written refinements to `finder_schema.py`.** That is how the current drift happened.
- **Do not use an LLM as the primary classifier.** A curated, typed rule base is easier to validate, explain, and reproduce.
- **Do not rewrite `REGISTRY_DETAILS`.** Keep the content; migrate the decision metadata around it.
- **Do not keep the six-field model as the only input.** It cannot encode the questions the wizard already asks.
- **Do not trust non-empty/subset tests.** They are why the current failures are invisible.

## If you only have one week

Do P0 and the highest-value parts of P1:

1. Require `objective`; validate enums; return 422.
2. Stop auto-selecting refinements; show all matches; add “show all.”
3. Fix or hide Multilevel; fix Survival’s fixed field.
4. Delete dead refinement options; add a reachability test.
5. Add 10 golden scenarios, including two-group normal/non-normal, paired, three-plus groups, categorical predictor, survival, and repeated measures.
6. Cache the catalog in the frontend.

That alone will turn the finder from “green but misleading” into “honest and debuggable.”

---

# P0 implementation log

This section tracks the first stabilization pass.

## Backend

- [x] Require `objective` in `FinderMatchRequest`; validate all option values; return 422 for unknown objectives/options.
- [x] Apply and enforce `fixed` fields server-side.
- [x] Stop treating a missing/unknown objective as a wildcard in `find_matching_tests`.
- [x] Remove auto-selected dead ends by fixing the Multilevel criteria and removing dead refinement options.
- [x] Remove `dependent_var` from the Survival Analysis asked fields (it is fixed to Time-to-event).
- [x] Keep direct API response shape for now; add response models in P1.

## Frontend

- [x] Do not auto-select the first refinement.
- [x] Add an explicit "All matches" choice and show the full match set by default.
- [x] Clear stale results when a study-characteristic field changes.
- [x] Add a loading state and disable duplicate submissions.
- [x] Cache the catalog across Finder/Catalog mounts.
- [x] Add `role="alert"` and an `aria-live` result region.

## Tests

- [x] Add 10 golden scenarios with expected test IDs.
- [x] Require every `findable` detail to be reachable from its own criteria.
- [x] Resolve every configured refinement token directly.
- [x] Assert refinement options do not cross objective boundaries.
- [x] Add API tests for missing/invalid objective and fixed-field conflicts.
- [x] Reduce the finder suite from ~40 s to under 10 s by removing exhaustive 1,764-combination loops and sharing the FastAPI test app.

**Result:** 17 tests pass in ~7.1 s. A full sweep of all 1,764 fully specified answer combinations reports **0 dead refinement options**. The full engine suite passes, and the frontend build plus all 59 Vitest tests pass.

## Acceptance

- `POST /api/finder/match` with `{}` returns 422.
- `POST /api/finder/match` with an unknown objective returns 422.
- Survival Analysis with `dependent_var: Continuous` returns 422.
- Default answers for every objective produce at least one match or a clearly actionable next question.
- The frontend initially shows all matches, with refinement as an opt-in.
- No configured refinement option is dead for every fully specified UI path.
- Finder tests pass in under 10 seconds.

## P0 files changed

- `engine/schemas.py` — required/validated finder request; fixed-field conflicts rejected.
- `engine/finder.py` — unknown objectives return no matches; fixed fields applied; defaults serialized.
- `engine/finder_schema.py` — objective-specific defaults, Survival field cleanup, dead refinement options removed.
- `engine/registry_details_r.py` — Multilevel criteria corrected so repeated/clustered designs are reachable.
- `engine/routers/tests.py` — use the validated request payload.
- `engine/tests_auto/test_finder.py` — golden scenarios, reachability/token/API tests, faster fixtures.
- `engine/tests_auto/test_api_app.py` — invalid objective now expects 422.
- `frontend/src/lib/components/FinderPage.svelte` — all-matches default, stale-result clearing, loading state, ARIA.
- `frontend/src/lib/api.ts` — cached finder catalog.
- `frontend/src/lib/types.ts` — objective defaults in the schema contract.
- `docs/TEST_FINDER_AUDIT.md` — this document.

---

# P1 implementation log

P1 introduces the typed decision layer and removes the remaining hand-synced
wizard vocabulary.

## `finder_knowledge.py`

Every one of the **296** catalog detail pages is now classified exactly once:

| Status | Count | Meaning |
|---|---:|---|
| `findable` | **197** | Has a wizard objective and canonical criteria; eligible for recommendations |
| `catalog_only` | **99** | Intentionally absent from the wizard, with a reason |

The module exposes:

- `TestSpec` — test id, name, status, objective, canonical criteria, reason.
- `FINDABLE_SPECS` / `CATALOG_ONLY_SPECS` — the two disjoint decision sets.
- `FINDABLE_DETAILS` — canonical runtime metadata used by the matcher.
- `EFFECTIVE_DETAILS` — all details after overrides, used by the catalog.
- `validate()` — import-time content validation.

### Knowledge overrides

Thirteen entries whose legacy/R metadata used prose were given canonical
objectives and criteria:

- `r_nonlinear_regression`, `r_linear_model`, `r_generalized_linear_model` → Prediction
- `r_mixed_model`, `r_generalized_mixed_model`, `r_gee_model` → Multilevel / Longitudinal
- `r_survival_model`, `weighted_logrank`, `nelson_aalen`, `actuarial_life_table` → Survival Analysis
- `arima_forecast`, `exponential_smoothing`, `seasonal_decomposition` → Trend / Time Series

All other `catalog_only` entries carry one of these reasons:

- assumption/diagnostic check (run from analysis guardrails)
- reporting table (use Reporting/Tabulation)
- quality/SPC objective pending
- Bayesian objective pending
- specialist analysis awaiting a finder objective

### Validation at import

`finder_knowledge.validate()` raises with a readable list if:

- a catalog detail is unclassified,
- a `findable` entry has no wizard objective,
- a criterion is not in `FIELD_OPTIONS`,
- a `catalog_only` entry has no reason.

This is the content-drift firewall that was missing. Zero prose criteria remain
in the runtime-facing findable set.

## One schema vocabulary

- `finder_schema.FIELD_OPTIONS` is now public and is the only option list.
- `finder._ENUM_VALUES` is derived from `FIELD_OPTIONS`; the duplicate lists are gone.
- `FIELD_LABELS` lives in `finder_schema` and is returned by `/api/finder/catalog`.
- The frontend no longer hardcodes `FIELD_ORDER`, `FIELD_LABELS`, or `FIELD_DEFAULTS`:
  - field order comes from `schema.fields`,
  - labels come from `catalog.field_labels`,
  - defaults come from `schema.defaults`.
- Objective-specific defaults remain server-owned and serialized with each objective.

## Catalog transparency

The catalog payload now includes:

- `field_labels` — shared wizard labels;
- `finder_status` — `findable` or `catalog_only` for every test id;
- `finder_catalog_only` — the human-readable reason for every excluded test.

The catalog detail page displays “Test Finder: Not offered…” with the reason,
so users are no longer left wondering why a catalog entry cannot be found by
the wizard.

## Tests

- `engine/tests_auto/test_finder_metadata.py` — 7 contract tests for classification,
  canonical criteria, reasons, overrides, and effective catalog metadata.
- `engine/tests_auto/test_finder.py` — 17 behavioral/API tests; reachability now
  covers all 197 findable details, not only the original 184.
- Finder suite: **24 tests, ~6.9 s**.
- Full sweep of fully specified answer combinations: **0 dead refinement options**.

## P1 files changed

- `engine/finder_knowledge.py` (new) — typed TestSpec classification/validation.
- `engine/finder.py` — matcher uses `FINDABLE_DETAILS`; catalog uses `EFFECTIVE_DETAILS`; derived enums; field labels/status.
- `engine/finder_schema.py` — public `FIELD_OPTIONS`, `FIELD_LABELS`.
- `engine/tests_auto/test_finder.py` — reachability against effective findable metadata; shared field options.
- `engine/tests_auto/test_finder_metadata.py` (new) — knowledge-layer contract tests.
- `frontend/src/lib/components/FinderPage.svelte` — server-owned fields, labels, defaults.
- `frontend/src/lib/components/TestCatalogPage.svelte` — catalog-only reason badge.
- `frontend/src/lib/types.ts` — catalog status/reason/field-label contract.
- `docs/TEST_FINDER_AUDIT.md` — this document.

## Remaining after P1

- Ranked matches with reasons/caveats and R/Python availability.
- Server-authoritative refinement state (the browser still filters the first question).
- New finder objectives for Quality/SPC, Bayesian, and specialist regression methods; the remaining 99 catalog-only entries are now explicit backlog rather than accidental omissions.
- Split/lazy-load the catalog payload.
- Fix the 51 detail entries with tuple-valued fields.
- Frontend component tests for the wizard.

---

# P2 implementation log

P2 makes the recommendation a ranked, explained, server-authoritative result
rather than a list of matching ids.

## Ranking

`finder.rank_matches()` scores every eligible test with a deterministic,
interpretable formula:

```
score = 100 + (exact non-wildcard criteria × 10) + curated family preference
```

- Eligibility is decided first; the priority bonus can never introduce a test
  that failed the hard criteria.
- `finder_knowledge.TEST_PRIORITY` supplies a small curated preference bonus
  for everyday defaults (Welch, Mann–Whitney, Pearson, simple regression,
  Kaplan–Meier, MMRM, ...).
- The result is stable and sorted by rank, then test id.

Every result now carries:

- `test_id`, `name`, `rank`, `score`;
- `reasons` — objective and the criteria that matched;
- `caveats` — unconstrained dimensions, R runtime requirement, assumption check;
- `requires_r`.

## Server-authoritative refinement

`POST /api/finder/match` now accepts an optional `refinement` label. The
server:

1. computes the full eligible set;
2. returns ranked `results` and `all_matches`;
3. validates the requested refinement against the applicable question;
4. narrows `matches`/`results` to that option;
5. rejects unknown refinements with **422**.

The browser no longer filters the selected option locally. Selecting a radio
option re-requests the decision from the server, so the final recommendation is
reproducible outside the UI.

Response shape:

```json
{
  "matches": ["welch_ttest"],
  "results": [
    {
      "test_id": "welch_ttest",
      "name": "Welch's t-test",
      "rank": 1,
      "score": 190,
      "reasons": ["Objective: Comparison", "Dependent variable: Continuous"],
      "caveats": ["Verify the test's assumptions before running"],
      "requires_r": false
    }
  ],
  "all_matches": ["welch_ttest", "independent_ttest", "..."],
  "refinement": null,
  "conditional": { "question": "...", "options": [] }
}
```

## Frontend

- Results are rendered as ranked cards with reasons, caveats, and an `R` badge.
- Refinement radios call the server and display the narrowed set; “All matches”
  restores the full ranked list.
- The result header distinguishes the selected refinement from the full set.
- Screening-check buttons still follow the final ranked matches.
- Ranking and explanation remain visible without opening the detail page.

## Tests

- Added ranking golden assertions: every canonical journey has its expected
  test in the top three.
- Added deterministic ranking/explanation test.
- Added API tests for ranked results, reasons/caveats, server-side refinement,
  full-vs-narrowed sets, and invalid refinement → 422.
- Finder suite: **28 tests, ~7.2 s**.
- Frontend build passes; all **59 Vitest tests** pass.

## P2 files changed

- `engine/finder.py` — `rank_matches`, reasons/caveats, availability, derived scores.
- `engine/finder_knowledge.py` — `TEST_PRIORITY`, `requires_r`.
- `engine/schemas.py` — optional `refinement` request field.
- `engine/routers/tests.py` — ranked response, refinement validation/application.
- `engine/tests_auto/test_finder.py` — ranking, explanation, refinement, API tests.
- `frontend/src/lib/types.ts` — `FinderResult`, `all_matches`, `refinement`.
- `frontend/src/lib/api.ts` — refinement in the match request.
- `frontend/src/lib/components/FinderPage.svelte` — ranked result cards, reasons/caveats/R badge, server-side refinement.
- `docs/TEST_FINDER_AUDIT.md` — this document.

## Remaining after P2

- Multi-step questions and an explicit “Not sure” answer per question.
- New objectives for Quality/SPC, Bayesian, and specialist regression methods.
- Split/lazy-load the catalog payload and extract the shared detail renderer.
- Fix tuple-valued detail fields.
- Dataset-aware prefill and sample-size/power handoff.
- Estimation-first output (effect size + CI) and decision provenance in run history.
- Frontend component tests for the wizard.

---

# P3 implementation log

## Content coverage

Two new objectives were authored:

- **Quality / SPC** — control charts, capability, DOE, Gage R&R, Pareto,
  attribute agreement, multivariate charts.
- **Bayesian Inference** — t-tests, directional t-test, ANOVA, mixed model,
  regression/all-subsets, correlation, binomial proportion, contingency.

Specialist association/regression methods were mapped to existing objectives
rather than left invisible: partial/semi-partial/distance/canonical correlation,
effect sizes, exact association tests, nonlinear/dose-response, penalised,
quantile, robust, beta, zero-inflated, and Tobit regression, plus the five
two-sample scale tests.

Current classification:

| Status | Count |
|---|---:|
| Findable | **249** |
| Catalog-only | **47** |

The 47 catalog-only entries are now only:

- 38 assumption/diagnostic checks,
- 6 reporting tables,
- `q_values` (multiple-testing adjustment, not a test),
- `r_bayes_meta_ttest` (meta-analysis, owned by the Meta-Analysis page).

## “Unsure” distribution

`Distribution` now accepts **Unsure**. It behaves as an explicit wildcard in
matching and refinement guards, so uncertain users get the appropriate
parametric and non-parametric candidates instead of a forced guess. The
frontend hint evaluator treats it as a wildcard too.

## Lazy catalog and detail endpoint

The catalog payload no longer has to carry every detail page:

- `GET /api/finder/catalog?include_details=false` returns the wizard schema,
  titles, checks, labels, statuses, and reasons.
- `GET /api/finder/definition/{test_id}` returns one effective detail page,
  with 404 for unknown ids.
- Finder and Catalog load detail pages on demand and cache them client-side.

Measured catalog payload: **685 KB → 93 KB** (about 86% smaller).

## Detail data hygiene

`finder_knowledge` normalizes one-element tuple prose fields to strings before
they enter the effective catalog details, fixing the long-standing
`FinderDefinition` string contract mismatch.

## Estimation-first guidance

Every ranked result now carries a `guidance` field derived from the objective,
for example:

- Comparison: effect size (Cohen's d / Hedges' g / rank-biserial r) with 95% CI.
- Prediction: coefficients and R²/pseudo-R² with intervals.
- Survival: hazard ratio with 95% CI and number at risk.
- Bayesian: posterior estimate with credible interval plus Bayes factor/prior sensitivity.

This is shown in the result card next to the reasons and caveats.

## Tests and verification

- Finder/knowledge suite: **32 tests, ~7.1 s**.
- Catalog/API/finder suites: **57 tests pass**.
- Golden scenarios now include Quality and Bayesian journeys and assert the
  expected method is in the top three.
- API tests cover lazy catalog, lazy definitions, ranking, refinement, reasons,
  caveats, and guidance.
- Frontend build passes; all **59 Vitest tests** pass.

## P3 files changed

- `engine/finder_schema.py` — Quality/SPC and Bayesian objectives, `Unsure`.
- `engine/finder_knowledge.py` — quality/Bayesian/specialist overrides, priorities, tuple normalization.
- `engine/finder.py` — estimation guidance.
- `engine/routers/tests.py` — lazy catalog and definition endpoint.
- `engine/tests_auto/test_finder.py` — new objectives, ranking, lazy endpoint tests.
- `engine/tests_auto/test_finder_metadata.py` — coverage, tuple, lazy metadata tests.
- `frontend/src/lib/api.ts` — lazy catalog and cached definition loader.
- `frontend/src/lib/components/FinderPage.svelte` — lazy detail, guidance, “Unsure”.
- `frontend/src/lib/components/TestCatalogPage.svelte` — lazy detail loading.
- `frontend/src/lib/types.ts` — lazy detail/status/result contracts.
- `docs/TEST_FINDER_AUDIT.md` — this document.

## Remaining future work

- Shared `TestDetail` component to remove the remaining Finder/Catalog markup duplication.
- True multi-step branching questions (the current refinement is one server-authoritative step).
- Dataset-aware prefill and a sample-size/power handoff from results.
- Decision provenance saved with run history.
- Frontend component tests for the wizard interactions.
- Link Quality/Bayesian results into their dedicated workflows (SPC page, Bayesian examples).

---

# P4 implementation log

## Shared detail renderer

The duplicated Finder/Catalog detail markup is now a single
`TestDetail.svelte` component. It owns the narrative sections, recommended
assumption checks, catalog-only reason, and “Open in Analyze” action. Finder
and Catalog only render their headers and pass the effective detail.

## Dataset-aware type prefill

The wizard now has **Infer types from active dataset**:

- reads the active dataset’s variable measures through `/api/datasets/{id}/meta`;
- proposes the outcome type (scale → Continuous, nominal/ordinal → Categorical);
- proposes the predictor type and group count when the objective asks for them;
- sets distribution to **Unsure** so both parametric and non-parametric
  candidates remain visible;
- never overrides an objective’s fixed fields;
- tells the user it is a type inference, not an automatic test choice.

## Sample-size / power handoff

Results now include **Plan sample size / power →**, which opens the existing
Power & Sample Size calculator.

## Related-workflow links

Quality/SPC and Bayesian results link directly to the Test Catalog filtered to
their family (`Browse Quality / SPC tests`, `Browse Bayesian tests`). Dedicated
SPC/Bayesian workspaces do not exist yet.

## Decision provenance

`FinderDecision` is recorded when a result is opened in Analyze:

- objective and full answer set;
- selected refinement;
- chosen test id;
- schema version and timestamp.

`GenericDialog` attaches it to the Output log entry as `finder` when the run
matches that test id, so the decision path is saved with the analysis history.

## Frontend tests

Added `frontend/src/lib/finder.test.ts` covering:

- payload construction and empty-answer omission;
- refinement inclusion/omission;
- finder provenance shape and timestamp;
- empty-refinement normalization.

All **63 Vitest tests** pass (up from 59).

## P4 files changed

- `frontend/src/lib/components/TestDetail.svelte` (new) — shared renderer.
- `frontend/src/lib/components/FinderPage.svelte` — shared detail, dataset prefill, power/related links, decision context.
- `frontend/src/lib/components/TestCatalogPage.svelte` — shared detail.
- `frontend/src/lib/components/dialogs/GenericDialog.svelte` — attach finder provenance to run entries.
- `frontend/src/lib/stores.ts` — `finderContext`.
- `frontend/src/lib/types.ts` — `FinderDecision`, `RunEntry.finder`.
- `frontend/src/lib/finder.ts` (new) — payload/provenance helpers.
- `frontend/src/lib/finder.test.ts` (new) — helper tests.
- `docs/TEST_FINDER_AUDIT.md` — this document.

## Verification

- Finder/knowledge suite: **32 tests, ~7.1 s**.
- Catalog/API/finder suites: **57 tests pass**.
- Frontend build passes.
- **63 Vitest tests** pass.

## Still genuinely open

- True multi-step branching questions: the current UI has one server-authoritative
  refinement step. A second tier requires new authored dimensions and matching
  semantics, not just another widget.
- Dedicated SPC and Bayesian workspaces; current links go to the catalog.
- Full component-level interaction tests (the project has no Svelte testing
  library installed; helper tests cover the new wizard/provenance logic).
