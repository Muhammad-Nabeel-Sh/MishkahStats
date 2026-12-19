"""How well each analysis is checked: its validation tier, derived from the evidence
in this repository so the label can't claim more than the tests show.

* **validated**: reproduces values printed in a published reference, by the
  validation dossier (NIST StRD, the NIST/SEMATECH e-Handbook and textbook worked
  examples, ``engine/validation``) or by a test against a published example
  (``PUBLISHED`` below, each with its source).
* **cross-checked**: an automated test compares its numbers with an independent
  implementation (R against scipy or statsmodels, a hand-written formula, a
  simulation). The test files are listed as the evidence.
* **experimental**: it runs and is smoke-tested, but no test checks its numbers
  against anything independent. Use it with care and check important results.

``validation_tiers.json`` is the committed list; a test fails when it no longer
matches this derivation. Regenerate after adding evidence:

    python -m validation_tiers --write
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
TIERS_FILE = ENGINE / "validation_tiers.json"
DOC_SECTION = "tiers"  # in docs/VALIDATION.md (doc_sections)

LABELS = {
    "validated": "Validated",
    "cross-checked": "Cross-checked",
    "experimental": "Experimental",
}
MEANING = {
    "validated": "Reproduces values printed in a published reference.",
    "cross-checked": "An automated test compares its numbers with another calculation (another library, a formula, "
                     "or an equivalent model).",
    "experimental": "Not yet checked against an independent reference; check important results.",
}

# Tests that reproduce a published example (beyond the dossier's own cases).
PUBLISHED = {
    "r_mixed_model": "Bates, Mächler, Bolker & Walker (2015) sleepstudy results (tests_auto/test_mixed_model.py)",
    "r_generalized_mixed_model": "lme4's published cbpp fit (tests_auto/test_glmm_model.py)",
    "r_survival_model": "Gehan (1965) 6-MP leukaemia trial (tests_auto/test_survival_model.py)",
    "r_generalized_linear_model": "Dobson (1990) Poisson example (tests_auto/test_glm_model.py)",
    "reference_intervals": "CLSI EP28-A3c nonparametric rank table (tests_auto/test_lab_methods.py)",
    "tolerance_interval": "Natrella (1963) and Odeh & Owen factor tables (tests_auto/test_spc_ts_extra.py)",
}

# Test files that run analyses without checking their numbers against anything
# independent (smoke runs, contracts, UI plumbing, pinned regression values).
NOT_EVIDENCE = re.compile(
    r"test_(api_app|audit_trail|automation|case_state|catalog|cdisc_release|cli|corner_cases|datasets_presets|"
    r"definitions_schema|diagnostics_steps|engine_startup|example_datasets|examples|figure_reduce|finder.*|graph_.*|"
    r"guardrails|jobs_cancel|model_aliases|model_compat|module_sdk|output_project|project_reproduce|provenance|"
    r"qualification|r_pool|r_runner|r_scripts|r_transfer|registry_specs|report_export|result_contract|scripts|"
    r"security|sql_guard|steps_.*|store_wal|syntax_export|model_syntax|table_cells|text_cannot_run_code|"
    r"typed_tables.*|variable_labels|spss_missing|data_io|prep_.*|dataset_mi|validation_reference|"
    r"validation_strd|power_calculators|trial_design|website_numbers)\.py$")
NUMERIC = re.compile(r"pytest\.approx|assert_allclose|np\.isclose|math\.isclose|abs\([^)]*\)\s*<")


def _dossier() -> dict[str, list[str]]:
    from validation import reference, textbook

    out: dict[str, list[str]] = {}
    for case in [*reference.CASES, *textbook.CASES]:
        out.setdefault(case.analysis, []).append(f"{case.name} ({case.url})")
    strd = {
        "multiple_linear_regression": "NIST StRD linear regression (11 datasets)",
        "one_way_anova": "NIST StRD analysis of variance (11 datasets)",
        "explore_summary": "NIST StRD univariate summary statistics (9 datasets)",
        "r_nonlinear_regression": "NIST StRD nonlinear regression (27 models, both starting points)",
    }
    for tid, what in strd.items():
        out.setdefault(tid, []).append(what)
    return out


def _run_names() -> dict[str, set[str]]:
    """Function name -> analysis ids, for tests that call an analysis directly."""
    from analyzer import TEST_REGISTRY

    out: dict[str, set[str]] = {}
    for tid, e in TEST_REGISTRY.items():
        fn = e.get("run")
        name = getattr(fn, "__name__", "")
        if name and name not in ("run", "migrated_run", "_run", "wrapper"):
            out.setdefault(name, set()).add(tid)
    return out


def _cross_checks(ids: set[str]) -> dict[str, list[str]]:
    """An analysis counts as cross-checked only when a test function that itself
    compares numbers names it: as a string, through a module-level helper that
    names it (one level), or by calling its function directly. A file that merely
    lists analyses (registration, catalogue, smoke runs) is not evidence."""
    import ast

    by_name = _run_names()
    out: dict[str, set[str]] = {}
    for f in sorted((ENGINE / "tests_auto").glob("test_*.py")):
        if NOT_EVIDENCE.search(f.name):
            continue
        src = f.read_text(encoding="utf-8")
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue

        def strings(node):
            return {c.value for c in ast.walk(node) if isinstance(c, ast.Constant) and isinstance(c.value, str)}

        def called(node):
            names = set()
            for c in ast.walk(node):
                if isinstance(c, ast.Call):
                    if isinstance(c.func, ast.Name):
                        names.add(c.func.id)
                    elif isinstance(c.func, ast.Attribute):
                        names.add(c.func.attr)
            return names

        helpers = {n.name: strings(n) & ids for n in tree.body
                   if isinstance(n, ast.FunctionDef) and not n.name.startswith("test_")}
        for fn in ast.walk(tree):
            if not (isinstance(fn, ast.FunctionDef) and fn.name.startswith("test_")):
                continue
            body = "\n".join(ast.get_source_segment(src, n) or "" for n in fn.body)
            if not NUMERIC.search(body):
                continue
            found = strings(fn) & ids
            calls = called(fn)
            for h in calls & set(helpers):
                found |= helpers[h]
            for name in calls:
                found |= by_name.get(name, set()) & ids
            for tid in found:
                out.setdefault(tid, set()).add(f"tests_auto/{f.name}::{fn.name}")
    return {k: sorted(v) for k, v in out.items()}


def derive() -> dict:
    from analyzer import TEST_REGISTRY

    ids = {tid for tid, e in TEST_REGISTRY.items() if e.get("kind") in ("dataset", "r") and not e.get("module")}
    dossier = _dossier()
    cross = _cross_checks(ids)
    tiers = {}
    for tid in sorted(ids):
        if tid in dossier or tid in PUBLISHED:
            ev = dossier.get(tid, []) + ([PUBLISHED[tid]] if tid in PUBLISHED else [])
            tiers[tid] = {"tier": "validated", "evidence": ev}
        elif tid in cross:
            tiers[tid] = {"tier": "cross-checked", "evidence": cross[tid]}
        else:
            tiers[tid] = {"tier": "experimental", "evidence": []}
    counts = {t: sum(1 for v in tiers.values() if v["tier"] == t) for t in LABELS}
    return {"counts": counts, "analyses": tiers}


def load() -> dict:
    try:
        return json.loads(TIERS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"counts": {}, "analyses": {}}


_CACHE: dict | None = None


def tier_of(test_id: str) -> dict:
    """{"tier", "label", "meaning", "evidence"} for an analysis (experimental if unknown)."""
    global _CACHE
    if _CACHE is None:
        _CACHE = load().get("analyses", {})
    t = _CACHE.get(test_id) or {"tier": "experimental", "evidence": []}
    return {"tier": t["tier"], "label": LABELS[t["tier"]], "meaning": MEANING[t["tier"]], "evidence": t["evidence"]}


def attach(registry: dict) -> None:
    """Put each analysis's tier on its registry entry (shown in dialogs and the catalogue)."""
    for tid, entry in registry.items():
        if entry.get("kind") in ("dataset", "r"):
            entry["validation"] = {k: v for k, v in tier_of(tid).items() if k != "evidence"}


def markdown(data: dict) -> str:
    from analyzer import TEST_REGISTRY

    c = data["counts"]
    total = sum(c.values())
    lines = ["# Validation tiers", "",
             "How well each analysis is checked, derived from the evidence in this repository "
             "(`engine/validation_tiers.py`). The app shows the tier in each analysis dialog and on every result.", "",
             f"| Tier | Analyses | Meaning |", "|---|---|---|"]
    for t in LABELS:
        lines.append(f"| **{LABELS[t]}** | {c.get(t, 0)} of {total} | {MEANING[t]} |")
    lines += ["", "A result's tier describes the analysis, not your data: a validated analysis can still be the "
              "wrong one for a question, and an experimental one may be right. Reports of wrong results are "
              "welcome and are treated as the most serious kind of bug.", ""]
    for t in LABELS:
        lines += [f"## {LABELS[t]}", ""]
        for tid, v in data["analyses"].items():
            if v["tier"] != t:
                continue
            name = TEST_REGISTRY.get(tid, {}).get("name", tid)
            ev = "; ".join(v["evidence"][:3]) + (f"; +{len(v['evidence']) - 3} more" if len(v["evidence"]) > 3 else "")
            lines.append(f"- **{name}** (`{tid}`)" + (f": {ev}" if ev else ""))
        lines.append("")
    return "\n".join(lines)


def write() -> dict:
    data = derive()
    TIERS_FILE.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    from doc_sections import VALIDATION, write_section
    write_section(VALIDATION, DOC_SECTION, markdown(data), "engine/validation_tiers.py")
    return data


if __name__ == "__main__":
    if "--write" in sys.argv:
        d = write()
        print("wrote", TIERS_FILE.name, "and the tiers in docs/VALIDATION.md", d["counts"])
    else:
        print(derive()["counts"])
