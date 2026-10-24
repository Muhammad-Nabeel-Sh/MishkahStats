"""Project files (``.sdproj``): datasets + variable metadata + the Output log.

A project is a zip archive::

    manifest.json              format, app/engine versions, contents
    datasets/<id>.parquet      the data (imported/edited datasets only)
    datasets/<id>.json         variables (label, measure, value labels,
                               user-missing codes) and the preparation log
    output.json                Output page entries (full result contract)

Bundled datasets ship with the app, so they are recorded by id only. Opening a
project registers each dataset under its own id when free (otherwise the next
free name), remaps the Output entries to the ids actually used, and replaces
the Output log.
"""

from __future__ import annotations

import io
import json
import platform
import zipfile
from datetime import datetime, timezone

import pandas as pd

import provenance

FORMAT = "statistics-desktop-project"
FORMAT_VERSION = 1


def export_project(manager, dataset_ids: list[str] | None = None) -> bytes:
    """Build a ``.sdproj`` archive and return its bytes.

    ``dataset_ids`` defaults to every dataset referenced by the Output log.
    """
    entries = manager.list_output()
    ids = list(dict.fromkeys(
        dataset_ids if dataset_ids is not None
        else [e["datasetId"] for e in entries if e.get("datasetId")]
    ))
    known = {d["id"] for d in manager.list_datasets()}
    buf = io.BytesIO()
    contents = []
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for did in ids:
            if did not in known:
                continue
            meta = manager.meta(did)
            builtin = did in manager.builtin_names
            info = {
                "id": did,
                "label": meta.get("label"),
                "builtin": builtin,
                "n": meta.get("n"),
                "variables": [
                    {k: v.get(k) for k in ("name", "type", "label", "measure",
                                           "value_labels", "user_missing")}
                    for v in meta.get("variables", [])
                ],
                "syntax": [e["syntax"] for e in manager.syntax_log(did)],
            }
            if not builtin:
                pq = io.BytesIO()
                manager.get_df(did).to_parquet(pq, index=False)
                zf.writestr(f"datasets/{did}.parquet", pq.getvalue())
            zf.writestr(f"datasets/{did}.json", json.dumps(info, default=str, indent=1))
            contents.append({"id": did, "builtin": builtin, "n": meta.get("n")})
        zf.writestr("output.json", json.dumps(entries, default=str))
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
        }, indent=1))
    return buf.getvalue()


def import_project(manager, raw: bytes) -> dict:
    """Open a ``.sdproj``: register its datasets and replace the Output log."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise ValueError("Not a Statistics Desktop project file (.sdproj)") from exc
    with zf:
        names = set(zf.namelist())
        if "manifest.json" not in names:
            raise ValueError("Not a Statistics Desktop project file: manifest.json missing")
        manifest = json.loads(zf.read("manifest.json"))
        if manifest.get("format") != FORMAT:
            raise ValueError("Not a Statistics Desktop project file")
        if int(manifest.get("format_version", 0)) > FORMAT_VERSION:
            raise ValueError("This project was saved by a newer version of Statistics Desktop")

        known = {d["id"] for d in manager.list_datasets()}
        id_map: dict[str, str] = {}
        missing: list[str] = []
        for item in manifest.get("datasets", []):
            did = item["id"]
            info = json.loads(zf.read(f"datasets/{did}.json"))
            if info.get("builtin"):
                if did in known:
                    id_map[did] = did
                else:
                    missing.append(did)
                continue
            df = pd.read_parquet(io.BytesIO(zf.read(f"datasets/{did}.parquet")))
            extra = {
                v["name"]: {"label": v.get("label"), "measure": v.get("measure"),
                            "value_labels": v.get("value_labels")}
                for v in info.get("variables", [])
            }
            new_id = manager.register_project_dataset(
                df, did, extra,
                user_missing={v["name"]: v["user_missing"]
                              for v in info.get("variables", []) if v.get("user_missing")},
                syntax=info.get("syntax") or [],
            )
            id_map[did] = new_id

        entries = json.loads(zf.read("output.json")) if "output.json" in names else []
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
        "entries": manager.list_output(),
        "manifest": {k: manifest.get(k) for k in ("created", "app_version", "git_sha")},
    }
