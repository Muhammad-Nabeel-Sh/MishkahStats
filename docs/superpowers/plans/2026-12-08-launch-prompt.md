# Launch Prompt Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** At start-up, ask "How would you like to start?" (built-in dataset, import, or enter data by hand), and let a user define variables and get an empty dataset ready to type into.

**Architecture:** One new engine call (`DatasetManager.create_dataset`, `POST /api/datasets/create`) builds a typed, zero-row table and stores its variable details through the existing `_sync_var_metadata` path. The frontend gets two pure modules (`defineVariables.ts` for the form's rules, `launch.ts` for the start-up flow as stores), two modals (`LaunchPrompt.svelte`, `DefineVariablesModal.svelte`) mounted by `App.svelte`, and small hooks in `DataPage.svelte`, `DatasetPickerModal.svelte` and `SpreadsheetView.svelte`.

**Tech Stack:** Python 3.14 / FastAPI / DuckDB / pytest (engine); Svelte 5 runes / TypeScript / vitest + jsdom + @testing-library/svelte (frontend).

**Spec:** `docs/superpowers/specs/2026-12-08-launch-prompt-design.md`

## Global Constraints

- Work on branch `launch-prompt`. Never commit `Tidy vs Wide/`. Do not touch the dev engine on port 8765 or `.devdata`.
- Types, exactly these eight, in this order: Nominal, Ordinal, Discrete, Continuous, Binary, Date, Text, ID.
- Storage: Nominal → BIGINT, measure nominal, ≥2 value labels; Ordinal → BIGINT, measure ordinal, ≥2 value labels in order; Discrete → BIGINT, scale; Continuous → DOUBLE, scale; Binary → BIGINT, nominal, exactly 2 value labels (start 0 = No, 1 = Yes); Date → DATE, measure left to the engine default for DATE; Text → VARCHAR, nominal; ID → VARCHAR, nominal.
- Value labels are stored as `{str(code): label}`, like the SPSS import does.
- The new dataset is stored with **zero rows**.
- Log entry: op `create`, syntax `* Created dataset <id> by hand (<k> variables)` (`1 variable` when k = 1).
- The new dataset is snapshotted as its original (`_snapshot_original`) and its version bumped (`_bump_version`).
- Copy, verbatim:
  - Prompt title "How would you like to start?", subtitle "You can switch data at any time from the Data page."
  - Cards: "Use a built-in dataset" / "<n> ready-made datasets for learning and trying out tests"; "Import your data" / "CSV, Excel, SPSS, Stata, SAS, R or Parquet"; "Enter data by hand" / "Define your variables, then type values into the spreadsheet".
  - Footer: "Last time: <label>" left, "Press Esc to keep it" right; omitted when there is no dataset to name.
  - Define modal title "Define your variables", subtitle "Add each thing you measured. You can change any of this later in Variable View."; field labels "Dataset name", "Name", "Label (optional)", "Type", "Categories"; buttons "+ Add variable", "+ Add", "Back", "Create and open spreadsheet"; count "<k> variable(s)".
- Modal widths: prompt about 560 px, define modal about 680 px. Colours only from the existing CSS variables (`--panel`, `--panel2`, `--border`, `--text`, `--muted`, `--accent`, `--accent-strong`, `--amber`, `--green`).
- Engine commands run from `engine/` with `.venv/Scripts/python -m pytest`; frontend commands run from `frontend/`.

## Review Focus

1. A variable name that differs only in case from another (`Age` and `age`): DuckDB treats them as the same column, so both the form and the engine must reject it, not crash on CREATE TABLE. Tested in Task 1 and Task 2.
2. A dataset name that is taken or that sanitises to something odd (`"2025 trial"`, `"My study"` twice): the id is de-duplicated and starts with a letter, and the list still shows the name the user typed. Tested in Task 1.
3. Reset on a hand-made dataset after the user changed a measure in Variable View: Reset must bring back the creation-time measures and value labels, not the type defaults (BIGINT would otherwise become scale). Tested in Task 1.
4. Typing into the empty spreadsheet: the first values typed into a zero-row table must be stored with the right types (a code into BIGINT, `2025-03-01` into DATE). Tested at engine level in Task 1; checked by hand in Task 6.
5. Cancelling half-way: closing the file chooser, cancelling the import options, or closing the picker without choosing must bring the prompt back, and Esc must leave the current dataset untouched. Tested in Task 2 (flow functions) and checked by hand in Task 6.

---

### Task 1: Engine: create an empty dataset from a variable list

**Files:**
- Modify: `engine/datasets.py` (new `create_dataset` near `register_project_dataset` ~line 694; `_label_for` ~629; `list_datasets` ~818; `reset` ~905; `delete_dataset` ~996)
- Modify: `engine/schemas.py` (new request models next to `AddColumnRequest`)
- Modify: `engine/routers/datasets.py` (new route next to `/api/datasets/import`)
- Test: `engine/tests_auto/test_create_dataset.py`

**Interfaces:**
- Produces: `DatasetManager.create_dataset(name: str, variables: list[dict]) -> dict` returning `self.meta(id)`. Each variable dict: `{"name": str, "label": str, "type": str, "categories": [{"code": int, "label": str}]}` with `type` one of `"nominal" | "ordinal" | "discrete" | "continuous" | "binary" | "date" | "text" | "id"` (lower case).
- Produces: `POST /api/datasets/create`, JSON body `{"name": str, "variables": [...]}` (same shape), returns the dataset meta; bad input → 400 with a readable `detail` (ValueError, via the app handler).
- Produces: every `list_datasets()` entry gains `"hand_made": bool` (true when the dataset has a `create` op).
- Produces: `_label_for(id)` returns the stored display name (dataset_state key `label`) for hand-made datasets.

- [ ] **Step 1: Write the failing tests** in `engine/tests_auto/test_create_dataset.py`, with a `manager` fixture `DatasetManager(data_dir=str(tmp_path / "data"))` and a `client` fixture like `test_about_endpoint.py` (`create_app(data_dir=...)`, `TestClient(app, base_url="http://127.0.0.1")`). A module constant `STUDY` holds eight variable dicts in this order: `patient_id` id, `age` continuous (label "Age (years)"), `group` nominal (categories 1 Drug, 2 Placebo), `pain` ordinal (1 Mild, 2 Moderate, 3 Severe), `smoker` binary (0 No, 1 Yes), `visit` date, `visits` discrete, `notes` text; categories are `{"code": int, "label": str}` dicts.

```python
def test_types_and_measures(manager):
    m = manager.create_dataset("My study", STUDY)
    v = {x["name"]: x for x in m["variables"]}
    assert [x["name"] for x in m["variables"]] == [s["name"] for s in STUDY]  # order kept
    assert (v["group"]["type"], v["group"]["measure"]) == ("BIGINT", "nominal")
    assert (v["pain"]["type"], v["pain"]["measure"]) == ("BIGINT", "ordinal")
    assert (v["visits"]["type"], v["visits"]["measure"]) == ("BIGINT", "scale")
    assert (v["age"]["type"], v["age"]["measure"]) == ("DOUBLE", "scale")
    assert (v["smoker"]["type"], v["smoker"]["measure"]) == ("BIGINT", "nominal")
    assert v["visit"]["type"] == "DATE" and v["visit"]["measure"] == "ordinal"
    assert (v["notes"]["type"], v["notes"]["measure"]) == ("VARCHAR", "nominal")
    assert (v["patient_id"]["type"], v["patient_id"]["measure"]) == ("VARCHAR", "nominal")
    assert v["age"]["label"] == "Age (years)" and v["notes"]["label"] == "notes"

def test_value_labels_keep_order(manager):
    v = {x["name"]: x for x in manager.create_dataset("s", STUDY)["variables"]}
    assert list(v["pain"]["value_labels"].items()) == [("1","Mild"),("2","Moderate"),("3","Severe")]
    assert v["smoker"]["value_labels"] == {"0": "No", "1": "Yes"}
    assert v["age"]["value_labels"] is None

def test_zero_rows_and_listed(manager):
    m = manager.create_dataset("My study", STUDY)
    assert m["n"] == 0 and m["id"] == "My_study" and m["label"] == "My study"
    entry = next(d for d in manager.list_datasets() if d["id"] == m["id"])
    assert entry["n"] == 0 and entry["hand_made"] is True and entry["source"] == "imported"
    assert all(d["hand_made"] is False for d in manager.list_datasets() if d["id"] != m["id"])

def test_create_log_and_snapshot(manager):
    ds = manager.create_dataset("s", STUDY)["id"]
    ops = manager.conn.execute("SELECT op, syntax FROM dataset_ops WHERE dataset_id = ?", [ds]).fetchall()
    assert ops == [("create", f"* Created dataset {ds} by hand (8 variables)")]
    one = manager.create_dataset("t", [{"name": "x", "type": "continuous"}])["id"]
    assert manager.conn.execute("SELECT syntax FROM dataset_ops WHERE dataset_id = ?", [one]).fetchone()[0].endswith("(1 variable)")
    assert manager.conn.execute(f'SELECT COUNT(*) FROM "__orig_{ds}"').fetchone()[0] == 0

def test_name_clash_gets_free_id(manager):
    a = manager.create_dataset("My study", STUDY)["id"]
    b = manager.create_dataset("my study", STUDY)["id"]
    c = manager.create_dataset("2025 trial", STUDY)["id"]
    assert (a, b, c) == ("My_study", "my_study_2", "ds_2025_trial")

def test_typing_into_the_empty_table(manager):
    ds = manager.create_dataset("s", STUDY)["id"]
    manager.transform(ds, [{"op": "insert_rows", "count": 1}])
    res = manager.update_cells(ds, [{"row": 1, "values": {"group": "2", "visit": "2025-03-01", "age": "41.5", "patient_id": "P001"}}])
    assert not res.get("errors")
    df = manager.get_df(ds)
    assert len(df) == 1 and df["group"].iloc[0] == 2 and str(df["visit"].iloc[0])[:10] == "2025-03-01"

def test_reset_restores_creation_metadata(manager):
    ds = manager.create_dataset("s", STUDY)["id"]
    manager.update_variables(ds, [{"name": "group", "measure": "scale"}])
    manager.transform(ds, [{"op": "insert_rows", "count": 2}])
    m = manager.reset(ds)
    g = next(x for x in m["variables"] if x["name"] == "group")
    assert m["n"] == 0 and g["measure"] == "nominal" and g["value_labels"] == {"1": "Drug", "2": "Placebo"}

def test_delete_forgets_label(manager):
    ds = manager.create_dataset("My study", STUDY)["id"]
    manager.delete_dataset(ds)
    assert manager.conn.execute("SELECT COUNT(*) FROM dataset_state WHERE dataset_id = ?", [ds]).fetchone()[0] == 0

@pytest.mark.parametrize("name,variables,message", [
    ("", [{"name": "x", "type": "continuous"}], "dataset name"),
    ("s", [], "at least one variable"),
    ("s", [{"name": "1x", "type": "continuous"}], "letters, digits and _"),
    ("s", [{"name": "a b", "type": "continuous"}], "letters, digits and _"),
    ("s", [{"name": "Age", "type": "continuous"}, {"name": "age", "type": "discrete"}], "more than once"),
    ("s", [{"name": "x", "type": "number"}], "unknown type"),
    ("s", [{"name": "g", "type": "nominal", "categories": [{"code": 1, "label": "A"}]}], "at least two categories"),
    ("s", [{"name": "g", "type": "binary", "categories": [{"code": 0, "label": "No"}]}], "exactly two categories"),
    ("s", [{"name": "g", "type": "nominal", "categories": [{"code": 1, "label": "A"}, {"code": 1, "label": "B"}]}], "used more than once"),
    ("s", [{"name": "g", "type": "nominal", "categories": [{"code": 1, "label": "A"}, {"code": 2, "label": " "}]}], "label"),
    ("s", [{"name": "p", "type": "ordinal", "categories": [{"code": 2, "label": "A"}, {"code": 1, "label": "B"}]}], "increase"),
])
def test_bad_input_is_rejected(manager, name, variables, message):
    with pytest.raises(ValueError, match=message):
        manager.create_dataset(name, variables)
    assert not any(d.get("hand_made") for d in manager.list_datasets())  # nothing half-made

def test_endpoint(client):
    r = client.post("/api/datasets/create", json={"name": "Api study", "variables": STUDY})
    assert r.status_code == 200 and r.json()["n"] == 0
    bad = client.post("/api/datasets/create", json={"name": "x", "variables": []})
    assert bad.status_code == 400 and "at least one variable" in bad.json()["detail"]
```

- [ ] **Step 2: Run them to see them fail**

Run: `cd engine; .venv/Scripts/python -m pytest tests_auto/test_create_dataset.py -q`
Expected: FAIL (`AttributeError: ... create_dataset`, 404 on the endpoint).

- [ ] **Step 3: Implement `create_dataset(self, name: str, variables: list[dict]) -> dict`** in `engine/datasets.py`.
  Validate everything first, then create (so a rejection leaves nothing behind). Error messages must contain the matched phrases above; prefix them with the variable name where one applies (e.g. `"group: add at least two categories"`). Name rule: `^[A-Za-z_][A-Za-z0-9_]*$`; uniqueness is case-insensitive (casefold). Category codes must be `int` and not `bool`; labels stripped and non-empty; Ordinal codes strictly increasing in the given order. Categories sent for non-category types are ignored.
  Create with `CREATE TABLE "<id>" ("<col>" <TYPE>, ...)` where `id = self._next_free_name(sanitize_table_name(name.strip()))`. Pass `extra = {col: {"label": label or col, "measure": ..., "value_labels": {str(code): label} or None}}` to `_sync_var_metadata`; for Date omit `measure` so the type default applies. Then store dataset_state rows `label` = `name.strip()` and `original_vars` = `json.dumps(extra)`, call `_log_op(id, "create", ...)`, `_snapshot_original(id)`, `_bump_version(id)`, and return `self.meta(id)`. The public method is locked automatically by `_lock_public_methods`.

- [ ] **Step 4: Supporting changes in `engine/datasets.py`**
  - `_label_for`: when there is no registry label, return the dataset_state `label` value if one exists, else the current title-case fallback.
  - `list_datasets`: read `SELECT DISTINCT dataset_id FROM dataset_ops WHERE op = 'create'` once and add `"hand_made": name in that set` to each entry.
  - `reset` (non-builtin branch): if dataset_state `original_vars` exists, pass `json.loads` of it as `extra` to `_sync_var_metadata` instead of the registry's variables.
  - `delete_dataset`: also `DELETE FROM dataset_state WHERE dataset_id = ? AND key IN ('label', 'original_vars')`.

- [ ] **Step 5: Add the route.** In `engine/schemas.py`: `CreateCategory(code: int, label: str)`, `CreateVariable(name: str, label: str = "", type: str, categories: list[CreateCategory] = [])` (use `Field(default_factory=list)`), `CreateDatasetRequest(name: str = "", variables: list[CreateVariable] = Field(default_factory=list))`. In `engine/routers/datasets.py`: `@router.post("/api/datasets/create")` → `datasets.create_dataset(body.name, [v.model_dump() for v in body.variables])`.

- [ ] **Step 6: Run the tests**

Run: `cd engine; .venv/Scripts/python -m pytest tests_auto/test_create_dataset.py tests_auto/test_datasets_presets.py tests_auto/test_api_app.py -q`
Expected: all pass.

- [ ] **Step 7: Commit**

```bash
git add engine/datasets.py engine/schemas.py engine/routers/datasets.py engine/tests_auto/test_create_dataset.py
git commit -m "Engine: create an empty, typed dataset from a variable list"
```

---

### Task 2: Frontend rules and start-up flow (no UI yet)

**Files:**
- Create: `frontend/src/lib/defineVariables.ts`, `frontend/src/lib/launch.ts`
- Modify: `frontend/src/lib/api.ts` (add `createDataset` after `addColumn`), `frontend/src/lib/types.ts` (`DatasetInfo.hand_made?: boolean`), `frontend/src/lib/stores.ts` (add `datasetPicked`), `frontend/src/lib/tableUtils.ts` (add `sheetRowCount`)
- Test: `frontend/src/lib/__tests__/defineVariables.test.ts`, `frontend/src/lib/__tests__/launch.test.ts`, add to `frontend/src/lib/__tests__/tableUtils.test.ts`

**Interfaces:**
- Consumes: `POST /api/datasets/create` and the variable shape from Task 1.
- Produces, in `defineVariables.ts`:
  - `type VarType = "nominal" | "ordinal" | "discrete" | "continuous" | "binary" | "date" | "text" | "id"`
  - `const VAR_TYPES: { id: VarType; label: string }[]` in the Global Constraints order (labels "Nominal" … "ID").
  - `const TYPE_HINTS: Record<VarType, string>` (copy below).
  - `interface CategoryDraft { code: string; label: string }` (code kept as typed text), `interface VarDraft { name: string; label: string; type: VarType; categories: CategoryDraft[] }`, `interface DatasetDraft { name: string; variables: VarDraft[] }`.
  - `newVariable(): VarDraft` → `{ name: "", label: "", type: "continuous", categories: [] }`; `emptyDraft(): DatasetDraft` → `{ name: "", variables: [newVariable()] }`.
  - `withType(v: VarDraft, t: VarType): VarDraft` — Binary with no or not-two categories gets `[{code:"0",label:"No"},{code:"1",label:"Yes"}]`; Nominal/Ordinal with fewer than two get padded to two empty chips coded `"1"`, `"2"` (keeping existing ones); other types keep `categories` untouched (not sent).
  - `interface DraftErrors { datasetName?: string; list?: string; vars: { name?: string; categories?: string }[] }`, `validateDraft(d: DatasetDraft): DraftErrors`, `hasErrors(e: DraftErrors): boolean`.
  - `interface CreateDatasetBody { name: string; variables: { name: string; label: string; type: VarType; categories: { code: number; label: string }[] }[] }`, `toCreateBody(d: DatasetDraft): CreateDatasetBody` (trims; categories only for nominal/ordinal/binary).
- Produces, in `api.ts`: `createDataset(body: CreateDatasetBody): Promise<DatasetMeta>` (POST JSON, `errDetail` on failure, like `addColumn`).
- Produces, in `stores.ts`: `datasetPicked = writable(0)`.
- Produces, in `launch.ts`:
  - `type LaunchStage = "closed" | "prompt" | "picker" | "import" | "define"`; `launchStage = writable<LaunchStage>("closed")`.
  - `defineDraft = writable<DatasetDraft>(emptyDraft())` (kept for the session; Back does not clear it).
  - `pendingImportFile = writable<File | null>(null)`; `openSpreadsheet = writable(0)`.
  - `IMPORT_ACCEPT = ".csv,.tsv,.txt,.xlsx,.xlsm,.ods,.sav,.zsav,.por,.dta,.sas7bdat,.xpt,.rds,.parquet"`.
  - `choosePicker(): void` (stage `picker`, remembers `datasetPicked`, calls `openDatasetPicker()`); a module-level `datasetPickerOpen` subscription that, when the picker closes while stage is `picker`, sets `closed` if `datasetPicked` changed since, else `prompt`.
  - `chooseImport(file: File): void` (stage `import`, sets `pendingImportFile`); `endImport(cancelled: boolean): void` (only when stage is `import`: `prompt` if cancelled, else `closed`).
  - `chooseDefine(): void`, `backToPrompt(): void`, `finishCreate(id: string): void` (sets `activeDatasetId`, bumps `openSpreadsheet`, resets `defineDraft` to `emptyDraft()`, stage `closed`), `closeLaunch(): void`.
  - `lastTimeLabel(datasets: DatasetInfo[], activeId: string | null): string | null` — label of `activeId` if listed, else of `defaultDatasetId(datasets)`, else null.
- Produces, in `tableUtils.ts`: `sheetRowCount(dataRows: number): number` → `21` when `dataRows === 0`, else `dataRows + 10`.

TYPE_HINTS copy:
- nominal: "Nominal: groups with no natural order, such as treatment arm or blood group."
- ordinal: "Ordinal: groups in a natural order, such as pain (mild, moderate, severe)."
- discrete: "Discrete: whole-number counts, such as number of children or visits."
- continuous: "Continuous: measurements on a scale, such as age, weight or blood pressure."
- binary: "Binary: exactly two groups, such as yes/no or smoker/non-smoker."
- date: "Date: calendar dates, such as date of birth. Type them as YYYY-MM-DD."
- text: "Text: free text, such as comments. Not used in calculations."
- id: "ID: a code that identifies each case, such as a patient number. Never averaged."

Error copy (validateDraft): dataset name blank → "Give the dataset a name."; no variables → "Add at least one variable."; name blank → "Give this variable a name."; bad name → "Use letters, digits and _ only, starting with a letter or _."; case-insensitive duplicate (on the later one) → "Another variable already has this name."; Nominal/Ordinal under two categories → "Add at least two categories."; Binary not two → "Binary needs exactly two categories."; code not a whole number (`/^-?\d+$/`) → "Codes must be whole numbers."; repeated code → "Each code can be used once."; blank category label → "Give each category a label."; Ordinal codes not increasing → "List ordinal categories with codes increasing in order.".

- [ ] **Step 1: Write the failing tests.**
  `defineVariables.test.ts`: `emptyDraft()` validates with `datasetName` "Give the dataset a name." and `vars[0].name` "Give this variable a name."; `Age`/`age` gives the duplicate error on index 1 only; `1x` and `a b` give the bad-name error; `withType(newVariable(), "binary").categories` equals the No/Yes pair; `withType` to nominal pads to two; nominal with codes `"1"`, `"1.5"` → "Codes must be whole numbers."; ordinal `"2"` then `"1"` → the increasing error; a valid draft gives `hasErrors(...) === false`; `toCreateBody` of a draft with a continuous variable that still carries categories sends `categories: []`, trims names and turns codes into numbers.
  `launch.test.ts` (fresh modules per test with `vi.resetModules()`): `choosePicker()` then `datasetPickerOpen.set(false)` → stage `prompt`; `choosePicker()`, `datasetPicked.update(n => n + 1)`, close → `closed`; `chooseImport(file)` sets `pendingImportFile` and stage `import`; `endImport(true)` → `prompt`; `endImport(false)` → `closed`; `endImport` while stage `closed` stays `closed`; `finishCreate("s")` sets `activeDatasetId` to `"s"`, increments `openSpreadsheet`, resets `defineDraft`; `lastTimeLabel` returns the active label, falls back to the `default: true` entry for an unknown id, and returns null for an empty list.
  `tableUtils.test.ts`: `sheetRowCount(0) === 21`, `sheetRowCount(5) === 15`.

- [ ] **Step 2: Run them to see them fail**

Run: `cd frontend; npx vitest run src/lib/__tests__/defineVariables.test.ts src/lib/__tests__/launch.test.ts src/lib/__tests__/tableUtils.test.ts`
Expected: FAIL (modules and exports missing).

- [ ] **Step 3: Implement the modules and exports** listed under Interfaces.

- [ ] **Step 4: Run the tests**

Run: same command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/lib/defineVariables.ts frontend/src/lib/launch.ts frontend/src/lib/api.ts frontend/src/lib/types.ts frontend/src/lib/stores.ts frontend/src/lib/tableUtils.ts frontend/src/lib/__tests__/defineVariables.test.ts frontend/src/lib/__tests__/launch.test.ts frontend/src/lib/__tests__/tableUtils.test.ts
git commit -m "Frontend: rules for defining variables and the start-up flow"
```

---

### Task 3: Define your variables modal

**Files:**
- Create: `frontend/src/lib/components/DefineVariablesModal.svelte`
- Test: `frontend/src/lib/components/__tests__/DefineVariablesModal.test.ts`

**Interfaces:**
- Consumes: everything in `defineVariables.ts`; `defineDraft`, `backToPrompt`, `finishCreate` from `launch.ts`; `createDataset` from `api.ts`.
- Produces: `<DefineVariablesModal />`, no props; App mounts it while `$launchStage === "define"`.

Layout follows mockup B (`.superpowers/brainstorm/771-1796754382/content/define-variables-v2.html`): `role="dialog"`, `aria-modal="true"`, `aria-labelledby` the title; Dataset name input at the top (placeholder "My study", autofocused); left list (~170 px) of variables showing name (or "Untitled") and type label, the selected one marked, a dot on any with an error after a Create attempt, then "+ Add variable" (adds `newVariable()` and selects it, focusing Name); right form with Name, Label (optional), Type (eight toggle buttons in a 4-column grid, `aria-pressed`), the hint line, and for Nominal/Ordinal/Binary a Categories row of chips, each chip two small inputs (code, label) and a remove ✕ (hidden for Binary), then "+ Add" (hidden for Binary; new code = highest code + 1). A "Remove variable" text button in the form, disabled when only one variable is left. Footer: "<k> variable(s)" left; Back and "Create and open spreadsheet" right. Errors appear next to their field only after the first Create attempt and then update live; on Create with errors, select the first variable with one. Engine errors show in the footer as text. Esc does the same as Back. Every edit writes to `defineDraft` (so Back keeps it).

- [ ] **Step 1: Write the failing tests** (jsdom; mock `../../api` with `vi.doMock` as `UpdateNotice.test.ts` does; fresh modules per test):
  - renders "Define your variables" and the eight type buttons in order Nominal … ID;
  - clicking "Binary" shows two chips with values `0`/`No` and `1`/`Yes` and the Binary hint text;
  - "Create and open spreadsheet" on the empty form shows "Give the dataset a name." and does not call `createDataset`;
  - fill Dataset name "My study", Name "age", Create → `createDataset` called once with `{ name: "My study", variables: [{ name: "age", label: "", type: "continuous", categories: [] }] }`, then `activeDatasetId` is the returned id and `launchStage` is `closed`;
  - `createDataset` rejecting with `Error("boom")` shows "boom" and keeps the modal open;
  - type a dataset name, click Back → `launchStage` is `prompt` and `get(defineDraft).name` keeps the name.

- [ ] **Step 2: Run them to see them fail**

Run: `cd frontend; npx vitest run src/lib/components/__tests__/DefineVariablesModal.test.ts`
Expected: FAIL (component missing).

- [ ] **Step 3: Implement `DefineVariablesModal.svelte`** as described; focus kept inside with `trapFocus` from `../focus-trap`; backdrop z-index 80 (below UpdateNotice's 90).

- [ ] **Step 4: Run the tests**

Run: same command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/lib/components/DefineVariablesModal.svelte frontend/src/lib/components/__tests__/DefineVariablesModal.test.ts
git commit -m "Define your variables modal"
```

---

### Task 4: Launch prompt modal

**Files:**
- Create: `frontend/src/lib/components/LaunchPrompt.svelte`
- Test: `frontend/src/lib/components/__tests__/LaunchPrompt.test.ts`

**Interfaces:**
- Consumes: `getDatasets` from `api.ts`; `choosePicker`, `chooseImport`, `chooseDefine`, `closeLaunch`, `lastTimeLabel`, `IMPORT_ACCEPT` from `launch.ts`; `activeDatasetId` from `stores.ts`.
- Produces: `<LaunchPrompt />`, no props; App mounts it while `$launchStage === "prompt"`.

Layout follows mockup A (`launch-prompt-layout.html`, option A): ✕ top right (`aria-label="Close"`), title, subtitle, three equal `<button>` cards side by side, each with a 32 px coloured icon tile (green, accent blue, amber), bold title and one line; footer as in Global Constraints. The built-in count is the number of `source === "builtin"` entries from `getDatasets()`; until it loads, the line reads "Ready-made datasets for learning and trying out tests". "Import your data" clicks a hidden `<input type="file" accept={IMPORT_ACCEPT}>` inside the prompt (so the click keeps the user gesture); its `change` with a file calls `chooseImport(file)`; cancelling the chooser leaves the prompt as it is. Esc and ✕ call `closeLaunch()`. Focus starts on the first card; `trapFocus`; backdrop z-index 80.

- [ ] **Step 1: Write the failing tests** (jsdom; mock `../../api` `getDatasets` to return two builtin entries, one with `default: true`, and one imported `{id: "mine", label: "Mine"}`):
  - shows "How would you like to start?" and "2 ready-made datasets for learning and trying out tests";
  - with `activeDatasetId` `"mine"` the footer shows "Last time: Mine" and "Press Esc to keep it"; with an unknown id it names the default dataset; with `getDatasets` returning `[]` the footer is absent;
  - Escape keydown → `launchStage` `closed` and `activeDatasetId` unchanged;
  - clicking "Use a built-in dataset" → `datasetPickerOpen` true and stage `picker`;
  - clicking "Enter data by hand" → stage `define`;
  - firing `change` on the file input with a `File` → stage `import` and `pendingImportFile` is that file.

- [ ] **Step 2: Run them to see them fail**

Run: `cd frontend; npx vitest run src/lib/components/__tests__/LaunchPrompt.test.ts`
Expected: FAIL.

- [ ] **Step 3: Implement `LaunchPrompt.svelte`.**

- [ ] **Step 4: Run the tests**

Run: same command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/lib/components/LaunchPrompt.svelte frontend/src/lib/components/__tests__/LaunchPrompt.test.ts
git commit -m "Launch prompt modal"
```

---

### Task 5: Wire it into the app

**Files:**
- Modify: `frontend/src/App.svelte` (imports ~line 8–36; start-up effect near the splash effect ~176; mounts after the About block ~294)
- Modify: `frontend/src/lib/components/DataPage.svelte` (`onImport`/`runImport` ~531–575; options Cancel ~890; `onReset` ~624; new effects near ~357)
- Modify: `frontend/src/lib/components/DatasetPickerModal.svelte` (`pick` ~71, `runTest` ~76)
- Modify: `frontend/src/lib/components/SpreadsheetView.svelte` (`setRowCount` ~141)

**Interfaces:**
- Consumes: all of `launch.ts`; `datasetPicked`; `sheetRowCount`; `DatasetInfo.hand_made`.

- [ ] **Step 1: App.svelte.** Mount `{#if $launchStage === "prompt"}<LaunchPrompt />{/if}` and `{#if $launchStage === "define"}<DefineVariablesModal />{/if}` inside `{#if ready}`. Add a one-shot effect: the first time `ready` is true, if `$engineOnline === true` set `launchStage` to `"prompt"`; otherwise never show it this run.

- [ ] **Step 2: DataPage.svelte.**
  - Split `onImport` into the input handler and `startImport(file: File)`; an effect takes a non-null `$pendingImportFile`, sets it back to null, and calls `startImport`.
  - Options Cancel also calls `endImport(true)`; `runImport` success and any import error (including the `fileSheets` error) call `endImport(false)`.
  - An effect on `$openSpreadsheet` (skip 0) refreshes the dataset list, selects `$activeDatasetId` and calls `switchTab("sheet")`.
  - `onReset`: when `activeInfo?.hand_made`, first open a confirm dialog built like the existing delete confirm (no typed name): title "Reset this dataset?", text "This removes every value typed into <label> and leaves its variables empty.", buttons "Cancel" and "Reset dataset"; Esc cancels. Other datasets reset as today.

- [ ] **Step 3: DatasetPickerModal.svelte.** `pick()` and `runTest()` do `datasetPicked.update((n) => n + 1)`.

- [ ] **Step 4: SpreadsheetView.svelte.** `sheet.setRowCount(nRows + 10)` becomes `sheet.setRowCount(sheetRowCount(nRows))`.

- [ ] **Step 5: Run the whole frontend suite and the build**

Run: `cd frontend; npx vitest run; npm run build`
Expected: all tests pass; build succeeds with no new errors.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/App.svelte frontend/src/lib/components/DataPage.svelte frontend/src/lib/components/DatasetPickerModal.svelte frontend/src/lib/components/SpreadsheetView.svelte
git commit -m "Show the launch prompt at start-up and connect it to the Data page"
```

---

### Task 6: Whole-branch check in the running app

**Files:** none unless a check fails.

- [ ] **Step 1: Engine suite**

Run: `cd engine; .venv/Scripts/python -m pytest tests_auto -q -x`
Expected: all pass (R-dependent tests may skip).

- [ ] **Step 2: Run the app** with a throwaway data dir (never `.devdata` or port 8765) and check by hand, with screenshots:
  1. The prompt appears after the splash with the right count and "Last time"; Esc closes it and the same dataset stays.
  2. Built-in: picking a dataset closes everything; closing the picker without choosing brings the prompt back.
  3. Import: cancelling the file chooser keeps the prompt; choosing an `.xlsx` and pressing Cancel in the options brings the prompt back; a CSV import closes everything.
  4. By hand: define `group` (Nominal), `age` (Continuous), `visit` (Date); Back and return keeps the form; Create opens the Spreadsheet tab with 20 blank rows; type two rows; Variable View shows the measures and value labels; the dataset list shows the typed name; Reset asks first and empties it.
  5. The update notice (if shown) can be clicked while the prompt is open.
  6. With the engine stopped before start-up, the error screen shows and the prompt does not.

- [ ] **Step 3: Fix anything found** (each fix with its own test where one fits), then commit.
