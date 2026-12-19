"""Project files (``.mishkah``): datasets + variable metadata + the Output log.

A project is a zip archive::

    manifest.json              format, app/engine versions, contents
    datasets/<id>.parquet      the data (not for a bundled dataset that still holds its own)
    datasets/<id>.json         variables (label, measure, value labels,
                               user-missing codes) and the preparation log
    output.json                Output page entries (full result contract)
    typed_tables.json          Data Tables definitions
    reports.json               report builder documents (figures moved to media)
    reports/media/<name>.png   the report figures, 300 dpi
    notes.md                   the project's notes

A dataset's Select Cases, Weight Cases, Split File and multiple-imputation settings are
saved with it. Files written before 1.0 lack the last one: see ``_imputation_missing``.
``verify_project`` re-runs every saved result and compares its numbers, so a
reopened project can show that it reproduces.

Bundled datasets ship with the app, so one whose data is unchanged is recorded by id and
its variable definitions only; one whose data was edited is saved with its data
(``"edited": true``). Opening a project puts a bundled dataset's saved state on the app's
own copy when that copy still holds the shipped data, and otherwise registers it under
the next free name, so data edited in this session is never overwritten. Every other
dataset is registered under its own id when free (otherwise the next free name). The
Output entries are remapped to the ids actually used, and the Output log is replaced.
"""

from __future__ import annotations

import base64
import io
import json
import platform
import zipfile
from datetime import datetime, timezone

import pandas as pd

import provenance
from datasets import same_frame
from mi_pool import IMPUTATION_COLUMN

FORMAT = "mishkah-stats-project"
# Projects saved before the app was renamed (Statistics Desktop, .sdproj) still open.
OLD_FORMATS = ("statistics-desktop-project",)
EXTENSIONS = (".mishkah", ".sdproj")
FORMAT_VERSION = 1
CASE_KEYS = ("select", "weight", "split", "imputation", "mr_sets")


def _used_ids(entries: list[dict], typed_tables: list[dict], reports: list[dict],
              dataset_ids: list[str] | None = None) -> list[str]:
    """The datasets a project needs: those of Output (or ``dataset_ids``), the data tables and the reports."""
    return list(dict.fromkeys(
        (dataset_ids if dataset_ids is not None
         else [e["datasetId"] for e in entries if e.get("datasetId")])
        + [t["dataset_id"] for t in typed_tables if t.get("dataset_id")]
        + [d for r in reports for d in _report_dataset_ids(r)]
    ))


def project_contents(manager) -> dict:
    """What saving would write: ``used`` dataset ids, the user's own datasets that nothing uses
    (``unused``: left out unless asked for), and whether there is nothing at all to save (``empty``)."""
    entries, tables, reports = manager.list_output(), manager.list_typed_tables(), manager.list_reports()
    datasets = manager.list_datasets()
    known = {d["id"] for d in datasets}
    used = [d for d in _used_ids(entries, tables, reports) if d in known]
    unused = [{"id": d["id"], "label": d["label"], "n": d["n"]} for d in datasets
              if d["source"] != "builtin" and d["id"] not in used]
    return {"empty": not (entries or tables or reports or used or unused or manager.get_project_meta("notes").strip()),
            "used": used, "unused": unused}


def export_project(manager, dataset_ids: list[str] | None = None, include: list[str] | None = None) -> bytes:
    """Build a ``.mishkah`` archive and return its bytes.

    ``dataset_ids`` defaults to every dataset referenced by the Output log. Datasets that nothing
    uses are left out, because a project may be shared: name them in ``include`` to add them.
    """
    entries = manager.list_output()
    typed_tables = manager.list_typed_tables()
    reports = manager.list_reports()
    ids = list(dict.fromkeys(_used_ids(entries, typed_tables, reports, dataset_ids) + list(include or [])))
    known = {d["id"] for d in manager.list_datasets()}
    buf = io.BytesIO()
    contents = []
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for did in ids:
            if did not in known:
                continue
            meta = manager.meta(did)
            builtin = did in manager.builtin_names
            edited = builtin and not manager.builtin_is_original(did)
            info = {
                "id": did,
                "label": meta.get("label"),
                "builtin": builtin,
                "edited": edited,
                "n": meta.get("n"),
                "variables": [
                    {k: v.get(k) for k in ("name", "type", "label", "measure",
                                           "value_labels", "user_missing")}
                    for v in meta.get("variables", [])
                ],
                "syntax": [e["syntax"] for e in manager.syntax_log(did)],
                "state": {k: manager.get_state(did, k) for k in CASE_KEYS if manager.get_state(did, k)},
            }
            if edited or not builtin:
                pq = io.BytesIO()
                manager.get_df(did).to_parquet(pq, index=False)
                zf.writestr(f"datasets/{did}.parquet", pq.getvalue())
            zf.writestr(f"datasets/{did}.json", json.dumps(info, default=str, indent=1))
            contents.append({"id": did, "builtin": builtin, "edited": edited, "n": meta.get("n")})
        zf.writestr("output.json", json.dumps(entries, default=str))
        zf.writestr("typed_tables.json", json.dumps(typed_tables, default=str))
        zf.writestr("reports.json", json.dumps(_reports_out(reports, zf), default=str))
        zf.writestr("notes.md", manager.get_project_meta("notes"))
        zf.writestr("manifest.json", json.dumps({
            "format": FORMAT,
            "format_version": FORMAT_VERSION,
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "app_version": provenance.APP_VERSION,
            "git_sha": provenance.git_sha(),
            "python_version": platform.python_version(),
            "python_packages": provenance.python_packages(),
            "r_library": provenance.r_library(),
            "datasets": contents,
            "output_entries": len(entries),
            "typed_tables": len(typed_tables),
            "reports": len(reports),
        }, indent=1))
    return buf.getvalue()


def import_project(manager, raw: bytes) -> dict:
    """Open a ``.mishkah``: register its datasets and replace the Output log."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise ValueError("Not a Mishkah Stats project file (.mishkah)") from exc
    with zf:
        names = set(zf.namelist())
        if "manifest.json" not in names:
            raise ValueError("Not a Mishkah Stats project file: manifest.json missing")
        manifest = json.loads(zf.read("manifest.json"))
        if manifest.get("format") not in (FORMAT, *OLD_FORMATS):
            raise ValueError("Not a Mishkah Stats project file")
        if int(manifest.get("format_version", 0)) > FORMAT_VERSION:
            raise ValueError("This project was saved by a newer version of Mishkah Stats")

        known = {d["id"] for d in manager.list_datasets()}
        states: dict[str, dict] = {}
        id_map: dict[str, str] = {}
        missing: list[str] = []
        warnings: list[str] = []
        for item in manifest.get("datasets", []):
            did = item["id"]
            info = json.loads(zf.read(f"datasets/{did}.json"))
            saved = f"datasets/{did}.parquet" in names
            df = pd.read_parquet(io.BytesIO(zf.read(f"datasets/{did}.parquet"))) if saved else None
            if info.get("builtin"):
                if did not in known or did not in manager.builtin_names:
                    if df is None:
                        missing.append(did)
                        continue
                elif manager.builtin_is_original(did):
                    # The app's copy is as shipped: give it the project's data and definitions.
                    if df is not None:
                        manager.replace_dataframe(did, df, extra=_definitions(info),
                                                  user_missing=_user_missing(info))
                        manager._log_op(did, "project", f"* Opened from project file: the edited {did}.")
                    else:
                        _apply_definitions(manager, did, info)
                    id_map[did] = did
                    states[did] = info.get("state") or {}
                    continue
                else:
                    current = manager.get_df(did)
                    if df is not None and same_frame(current, df):
                        _apply_definitions(manager, did, info)
                        id_map[did] = did
                        states[did] = info.get("state") or {}
                        continue
                    # Edited in this session and different from the project's: keep it, open a copy.
                    if df is None:
                        df = manager.builtin_original_df(did)
            new_id = manager.register_project_dataset(
                df, did, _definitions(info),
                user_missing=_user_missing(info),
                syntax=info.get("syntax") or [],
            )
            id_map[did] = new_id
            states[new_id] = dict(info.get("state") or {})
            found = _imputation_missing(df, info, states[new_id])
            if found == "certain":
                states[new_id]["imputation"] = IMPUTATION_COLUMN
                warnings.append(
                    f"{new_id} is multiply imputed, but this project file was saved without that setting. It was put "
                    "back, so analyses are pooled over the imputations again. Results of this dataset that were made "
                    "after an earlier version reopened the project counted each copy as a separate case: run them again.")
            elif found == "possible":
                warnings.append(
                    f"{new_id} has a column {IMPUTATION_COLUMN} but is not set as multiply imputed, so its copies count "
                    "as separate cases. If Multiple Imputation made it, make it again before analysing it.")

        entries = json.loads(zf.read("output.json")) if "output.json" in names else []
        typed_tables = (
            json.loads(zf.read("typed_tables.json"))
            if "typed_tables.json" in names else []
        )
        notes = zf.read("notes.md").decode("utf-8") if "notes.md" in names else ""
        reports = _reports_in(json.loads(zf.read("reports.json")), zf) if "reports.json" in names else []
    for did, state in states.items():
        for key in CASE_KEYS:
            manager.set_state(did, key, state.get(key, ""))
    manager.set_project_meta("notes", notes)
    # The project's data tables replace the current workspace tables; their
    # analysis datasets are remapped exactly like Output entries.
    manager.clear_typed_tables()
    for table in typed_tables:
        table = dict(table)
        did = table.get("dataset_id")
        table["dataset_id"] = id_map.get(did, did) if did else None
        inner = table.get("table")
        if isinstance(inner, dict) and inner.get("datasetId"):
            inner_did = inner.get("datasetId")
            inner["datasetId"] = id_map.get(inner_did, inner_did)
        manager.upsert_typed_table(table)
    # Reports replace the current ones too; their sources' datasets are remapped.
    manager.clear_reports()
    for doc in reports:
        for block in doc.get("blocks") or []:
            src = block.get("source") if isinstance(block, dict) else None
            if isinstance(src, dict) and src.get("datasetId") in id_map:
                src["datasetId"] = id_map[src["datasetId"]]
        try:
            manager.upsert_report(doc)
        except ValueError:
            continue
    for e in entries:
        did = e.get("datasetId")
        if did in id_map:
            e["datasetId"] = id_map[did]
            if isinstance(e.get("result"), dict) and e["result"].get("dataset_id") == did:
                e["result"]["dataset_id"] = id_map[did]
    manager.clear_output()
    for pos, e in enumerate(entries):
        manager.upsert_output(e, pos)
    return {
        "datasets": id_map,
        "missing_builtin": missing,
        "warnings": warnings,
        "entries": manager.list_output(),
        "manifest": {k: manifest.get(k) for k in ("created", "app_version", "git_sha")},
        "notes": notes,
        "reports": manager.list_reports(),
    }


def _definitions(info: dict) -> dict[str, dict]:
    return {v["name"]: {"label": v.get("label"), "measure": v.get("measure"), "value_labels": v.get("value_labels")}
            for v in info.get("variables", [])}


def _user_missing(info: dict) -> dict[str, list[dict]]:
    return {v["name"]: v["user_missing"] for v in info.get("variables", []) if v.get("user_missing")}


def _apply_definitions(manager, dataset_id: str, info: dict) -> None:
    """Put the project's labels, measurement levels, value labels and user-missing codes on a dataset."""
    current = {v["name"]: v for v in manager.meta(dataset_id).get("variables", [])}
    changes = []
    for v in info.get("variables", []):
        now = current.get(v.get("name"))
        if now is None:
            continue
        change = {k: v.get(k) for k in ("label", "measure", "value_labels", "user_missing")
                  if v.get(k) != now.get(k)}
        if change:
            changes.append({"name": v["name"], **change})
    if changes:
        manager.update_variables(dataset_id, changes)


def _imputation_missing(df: pd.DataFrame, info: dict, state: dict) -> str | None:
    """Whether a dataset in the file lost its multiple-imputation setting: "certain", "possible" or None.

    Certain: its log has the two lines that only Multiple Imputation writes one after the other (the
    new dataset, then the name of the column that numbers the copies). A setting the user makes is
    logged after a checkpoint line, so a split by that column does not look the same.
    """
    if state.get("imputation") or IMPUTATION_COLUMN not in df.columns or df[IMPUTATION_COLUMN].nunique() < 2:
        return None
    log = [str(line) for line in info.get("syntax") or []]
    made = any(a.startswith("* Script output: ") and b == IMPUTATION_COLUMN for a, b in zip(log, log[1:]))
    return "certain" if made else "possible"


def _report_dataset_ids(doc: dict) -> list[str]:
    out = []
    for block in doc.get("blocks") or []:
        src = block.get("source") if isinstance(block, dict) else None
        if isinstance(src, dict) and src.get("datasetId"):
            out.append(str(src["datasetId"]))
    return out


def _reports_out(reports: list[dict], zf: zipfile.ZipFile) -> list[dict]:
    """Report documents for the archive, each figure's PNG written as its own file."""
    out = []
    for r_i, doc in enumerate(reports):
        doc = dict(doc)
        blocks = []
        for b_i, block in enumerate(doc.get("blocks") or []):
            if isinstance(block, dict) and block.get("kind") == "figure" and block.get("png"):
                block = dict(block)
                name = f"reports/media/{r_i + 1:02d}-{b_i + 1:03d}.png"
                zf.writestr(name, base64.b64decode(block.pop("png")))
                block["media"] = name
            blocks.append(block)
        doc["blocks"] = blocks
        out.append(doc)
    return out


def _reports_in(reports, zf: zipfile.ZipFile) -> list[dict]:
    """The archive's report documents with each figure's PNG read back in."""
    names = set(zf.namelist())
    out = []
    for doc in reports if isinstance(reports, list) else []:
        if not isinstance(doc, dict):
            continue
        blocks = []
        for block in doc.get("blocks") or []:
            if isinstance(block, dict) and block.get("kind") == "figure" and block.get("media"):
                block = dict(block)
                media = block.pop("media")
                if media in names:
                    block["png"] = base64.b64encode(zf.read(media)).decode("ascii")
            blocks.append(block)
        doc["blocks"] = blocks
        out.append(doc)
    return out


def _numbers(result: dict) -> list[float]:
    """Every number in a result's tables, in order (what 'the same numbers' means)."""
    out: list[float] = []
    for block in result.get("blocks") or []:
        for row in block.get("data") or []:
            for cell in row:
                if isinstance(cell, bool):
                    continue
                if isinstance(cell, (int, float)):
                    out.append(float(cell))
                elif isinstance(cell, list) and all(isinstance(c, (int, float)) for c in cell):
                    out.extend(float(c) for c in cell)
    return out


def verify_project(manager, analyze, rel_tol: float = 1e-9) -> dict:
    """Re-run every saved analysis and compare its numbers with the saved ones.

    Entries that change data (preparation steps, saving columns) are not re-run.
    """
    import math

    rows = []
    for e in manager.list_output():
        test_id, did, params = e.get("testId"), e.get("datasetId"), e.get("params") or {}
        title = e.get("title") or test_id
        if not test_id or not did or str(test_id).startswith("prep_") or test_id == "graph":
            rows.append({"id": e.get("id"), "title": title, "status": "skipped", "detail": "not an analysis"})
            continue
        if any(str(k).startswith("save_") and v for k, v in params.items()):
            rows.append({"id": e.get("id"), "title": title, "status": "skipped",
                         "detail": "saves columns to the dataset, so it is not re-run"})
            continue
        saved = _numbers(e.get("result") or {})
        try:
            fresh = analyze(test_id, did, params, manager)
        except Exception as exc:  # pragma: no cover - analyze reports errors as results
            rows.append({"id": e.get("id"), "title": title, "status": "error", "detail": str(exc)})
            continue
        if (fresh.get("blocks") or [{}])[0].get("type") == "error":
            rows.append({"id": e.get("id"), "title": title, "status": "error",
                         "detail": str(fresh["blocks"][0].get("content"))[:300]})
            continue
        now = _numbers(fresh)
        if len(now) != len(saved):
            rows.append({"id": e.get("id"), "title": title, "status": "differs",
                         "detail": f"{len(saved)} numbers saved, {len(now)} now"})
            continue
        worst, where = 0.0, None
        for i, (a, b) in enumerate(zip(saved, now)):
            if math.isnan(a) and math.isnan(b):
                continue
            diff = abs(a - b) / max(abs(a), abs(b), 1e-300) if a != b else 0.0
            if diff > worst:
                worst, where = diff, i
        status = "identical" if worst == 0 else ("same" if worst <= rel_tol else "differs")
        rows.append({"id": e.get("id"), "title": title, "status": status, "max_rel_diff": worst,
                     "detail": None if where is None else f"largest change at number {where + 1}"})
    counts = {s: sum(r["status"] == s for r in rows) for s in ("identical", "same", "differs", "error", "skipped")}
    return {"entries": rows, "counts": counts}



# ── autosave ────────────────────────────────────────────────────────────────

_AUTOSAVE_LOCK = __import__("threading").Lock()
_AUTOSAVE_TIMER: list = [None]
AUTOSAVE_DELAY = 2.0


def set_autosave(manager, path: str | None) -> str | None:
    """Choose (or clear) the project file kept up to date; writes it once now."""
    from pathlib import Path

    if not path:
        manager.set_project_meta("autosave_path", "")
        return None
    target = Path(path).expanduser()
    if target.suffix.lower() not in EXTENSIONS:
        raise ValueError("the autosave file must end in .mishkah")
    if not target.parent.is_dir():
        raise ValueError(f"the folder {target.parent} does not exist")
    manager.set_project_meta("autosave_path", str(target))
    write_autosave(manager)
    return str(target)


def write_autosave(manager) -> None:
    """Write the project to the autosave file, atomically (a crash never leaves half a file).

    Datasets that nothing uses are left out: there is nobody to ask (the Output page names them
    when autosave is switched on)."""
    import os
    from pathlib import Path

    path = manager.get_project_meta("autosave_path")
    if not path:
        return
    target = Path(path)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_bytes(export_project(manager))
    os.replace(tmp, target)


def autosave(manager) -> None:
    """Schedule a write a moment after the last change, so bursts of edits write once."""
    import threading

    if not manager.get_project_meta("autosave_path"):
        return
    with _AUTOSAVE_LOCK:
        if _AUTOSAVE_TIMER[0] is not None:
            _AUTOSAVE_TIMER[0].cancel()
        timer = threading.Timer(AUTOSAVE_DELAY, lambda: _safe_write(manager))
        timer.daemon = True
        _AUTOSAVE_TIMER[0] = timer
        timer.start()


def _safe_write(manager) -> None:
    try:
        write_autosave(manager)
    except Exception:  # an autosave failure must never break the app; the next change retries
        pass
