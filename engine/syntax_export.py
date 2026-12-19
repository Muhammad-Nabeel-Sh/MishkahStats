"""Code that reproduces an analysis outside the app.

* Model-builder dialogs write readable R (``r_scripts/model_syntax.R``): the same
  model with ``lm``, ``glm``, ``lmer``, ``coxph``... on the dataset saved as CSV.
* Other R-backed analyses get an R script that runs the app's own R code (the
  bundled ``r_scripts`` folder) on the CSV, with the same settings.
* Python analyses get a Python script that runs the app's engine on the CSV.

The dataset's Select Cases, Weight Cases and Split File settings are written as
a note at the top: apply them to the CSV first, or turn them off in the app.
"""

from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path
from typing import Any

ENGINE_DIR = Path(__file__).resolve().parent
R_SCRIPTS = ENGINE_DIR / "r_scripts"


def comment_text(text: Any) -> str:
    """Stored text (a condition, a variable or set name) made safe inside a one-line comment.

    Datasets and projects are shared, so such text must never become code. Everything that ends a
    line in Python, R or an editor becomes a space, and "coding:" is broken up: in the first two lines of a
    Python file it would change how the rest of the file is read (PEP 263).
    """
    text = re.sub(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]+", " ", str(text))
    return re.sub(r"(coding)(?=[:=])", r"\1 ", text, flags=re.IGNORECASE)


def _case_note(state: Any, comment: str) -> str:
    if state is None or not state.active:
        return ""
    parts = []
    if state.select:
        parts.append(f"Select Cases ({comment_text(state.select)})")
    if state.weight:
        parts.append(f"Weight Cases by {comment_text(state.weight)}")
    if state.split:
        parts.append(f"Split File by {comment_text(', '.join(state.split))}")
    if getattr(state, "imputation", ""):
        parts.append(f"multiple imputation (one run per value of {comment_text(state.imputation)}, then pooled)")
    return (f"{comment} Note: in the app, {', '.join(parts)} was on for this dataset. This code uses every row of\n"
            f"{comment} data.csv, so keep only those cases (or repeat rows by their weight, or run per group) first.\n")


def _jsonable(v: Any) -> Any:
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    if isinstance(v, (list, tuple)):
        return [_jsonable(x) for x in v]
    if isinstance(v, dict):
        return {str(k): _jsonable(x) for k, x in v.items()}
    return str(v)


def _r_string(s: str) -> str:
    return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'"


def _r_dispatch(entry: dict, test_id: str, params: dict) -> str:
    call = entry["r_call"]
    roles: dict[str, list[str]] = {}
    for role in call["roles"]:
        if params.get(role):
            roles[role] = [str(params[role])]
    for role in call["multi"]:
        value = params.get(role)
        if value:
            roles[role] = [str(v) for v in ([value] if isinstance(value, str) else value)]
    columns = sorted({c for names in roles.values() for c in names})
    options = {o: _jsonable(params[o]) for o in call["options"] if params.get(o) is not None}
    folder = str(R_SCRIPTS).replace("\\", "/")
    return "\n".join([
        f"# R code for: {comment_text(entry.get('name', test_id))}",
        "# Written by Mishkah Stats. It runs the app's own R code for this analysis on data.csv,",
        "# so the numbers are the app's. Save the dataset next to this file as data.csv (Data > Export > CSV).",
        f'app_r_scripts <- "{folder}"  # the R folder inside your Mishkah Stats installation',
        "",
        'data <- utils::read.csv("data.csv", check.names = FALSE, stringsAsFactors = FALSE)',
        f"params <- jsonlite::fromJSON({_r_string(json.dumps(options))}, simplifyVector = FALSE)",
        f"params$roles <- jsonlite::fromJSON({_r_string(json.dumps(roles))}, simplifyVector = FALSE)",
        f"params$data <- as.list(data[{_r_string(json.dumps(columns))} |> jsonlite::fromJSON()])",
        *[f"params$data[[{_r_string(role)}]] <- data[[{_r_string(str(params[role]))}]]  # as the app passes it"
          for role in call["roles"] if params.get(role)],
        "",
        "options(mishkah.r_scripts = app_r_scripts)",
        'source(file.path(app_r_scripts, "dispatch.R"))',
        f'result <- dispatch_action("{call["action"]}", params)',
        'if (!isTRUE(result$ok)) stop(paste(unlist(result$errors), collapse = "; "))',
        "str(result$result, max.level = 2)",
        "",
    ])


def _python(entry: dict, test_id: str, params: dict) -> str:
    clean = {k: _jsonable(v) for k, v in params.items() if not str(k).startswith("_")}
    return "\n".join([
        f"# Python code for: {comment_text(entry.get('name', test_id))}",
        "# Written by Mishkah Stats. It runs the app's own engine on data.csv, so the numbers are the",
        "# app's. Run it with the engine's Python; save the dataset next to this file as data.csv.",
        "import json",
        "import sys",
        "",
        f"sys.path.insert(0, {str(ENGINE_DIR)!r})  # the engine folder inside your installation",
        "import pandas as pd",
        "from analyzer import TEST_REGISTRY",
        "",
        'df = pd.read_csv("data.csv")',
        f"params = json.loads({json.dumps(json.dumps(clean))})",
        f'result = TEST_REGISTRY["{test_id}"]["run"](df=df, dataset_id=None, **params)',
        'for block in result["blocks"]:',
        '    if block.get("type") == "table":',
        '        print(block.get("title"))',
        '        for row in block.get("data") or []:',
        "            print(\"  \", row)",
        '    elif block.get("content"):',
        '        print(block["content"])',
        "",
    ])


def export(test_id: str, params: dict, registry: dict, result: dict | None = None, state: Any = None) -> dict:
    """{'language', 'code', 'filename'} for an analysis and its settings."""
    entry = registry.get(test_id)
    if entry is None:
        raise KeyError(f"Unknown test id: {test_id}")
    if entry.get("kind") == "prep":
        raise ValueError("data-preparation steps are recorded in the dataset's syntax log, not exported as code")
    syntax = (result or {}).get("syntax")
    if syntax and syntax.get("code"):
        language, code = syntax.get("language", "r"), syntax["code"]
    elif entry.get("r_call"):
        language, code = "r", _r_dispatch(entry, test_id, params)
    else:
        language, code = "python", _python(entry, test_id, params)
    if state is not None and entry.get("unweighted"):
        state = replace(state, weight="")  # not applied in the app either
    note = _case_note(state, "#")
    if note:
        lines = code.split("\n")
        code = "\n".join(lines[:1]) + "\n" + note + "\n".join(lines[1:])
    return {"language": language, "code": code, "filename": f"{test_id}.{'R' if language == 'r' else 'py'}"}


def _comment_only(test_id: str, why: str) -> dict:
    return {"language": "python", "filename": f"{test_id}.py", "code": f"# Cannot rebuild this analysis: {comment_text(why)}\n"}


def analysis_code(datasets, test_id: str, dataset_id: str | None, params: dict, run: dict | None = None) -> dict:
    """``export`` for an analysis on a stored dataset: the dataset's case settings are noted, and the
    set names of a multiple-response analysis become the sets' definitions (``mr_sets.resolve``).

    ``run`` is given for a run-history record (its ``provenance``). The definitions saved with the run
    are used as they are; for an older record, without them, today's definitions are used and a first
    line says so. For a record, a missing set or dataset gives one comment line instead of an error.
    Raises KeyError for an unknown test and ValueError for a prep step (or, without ``run``, a set problem)."""
    import case_state
    from analyzer import TEST_REGISTRY

    entry = TEST_REGISTRY.get(test_id) or {}
    params = params or {}
    note = ""
    if entry.get("mr_sets") and dataset_id:
        import mr_sets

        recorded = ((run or {}).get("provenance") or {}).get("mr_resolved")
        if recorded:
            params = {**params, **recorded}
        else:
            try:
                params = mr_sets.resolve(datasets, dataset_id, params, entry["spec"])  # names -> definitions
            except KeyError:
                if run is None:
                    raise
                return _comment_only(test_id, f"the dataset {dataset_id} is no longer in the app.")
            except ValueError as exc:
                if run is None:
                    raise
                return _comment_only(test_id, str(exc))
            if run is not None:
                note = ("# This run did not keep the multiple-response set's definition: the definition below is the\n"
                        "# current one, so it may differ from the set as it was when the analysis ran.\n")
    kept = ((run or {}).get("provenance") or {}).get("case_settings")
    if isinstance(kept, dict):
        state = case_state.CaseState(select=str(kept.get("select") or ""), weight=str(kept.get("weight") or ""),
                                     split=[str(s) for s in kept.get("split") or []],
                                     imputation=str(kept.get("imputation") or ""))
    else:
        try:
            state = case_state.read(datasets, dataset_id) if dataset_id else None
        except KeyError:
            state = None
        if run is not None:
            note += ("# This run did not keep the dataset's Select Cases, Weight Cases and Split File settings: any\n"
                     "# named below are the current ones, so they may differ from those when the analysis ran.\n")
    out = export(test_id, params, TEST_REGISTRY, state=state)
    out["code"] = note + out["code"]
    return out
