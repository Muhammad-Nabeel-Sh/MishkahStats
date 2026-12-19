"""Locked release builds with documented defaults.

A release ships ``release_defaults.json``: every built-in analysis (installed
modules are versioned on their own) with
each option's default, and a SHA-256 of the whole list. Installation
qualification (``qualification.iq``) recomputes it from the installed engine, so
a build whose defaults differ from the documented ones fails IQ, and
``docs/VALIDATION.md`` §5 holds the human-readable copy.

Regenerate both after a deliberate change of a default:

    python -m release_lock --write
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ENGINE = Path(__file__).resolve().parent
LOCK_FILE = ENGINE / "release_defaults.json"
DOC_SECTION = "release-defaults"  # in docs/VALIDATION.md (doc_sections)


def _jsonable(v: Any) -> Any:
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    if isinstance(v, (list, tuple)):
        return [_jsonable(x) for x in v]
    if isinstance(v, dict):
        return {str(k): _jsonable(x) for k, x in v.items()}
    return str(v)


def current() -> dict:
    """Every analysis's options and defaults, from the live registry."""
    from analyzer import TEST_REGISTRY

    analyses = {}
    for tid in sorted(TEST_REGISTRY):
        entry = TEST_REGISTRY[tid]
        if entry.get("module"):  # installed modules are not part of the release
            continue
        spec = entry.get("spec") or {}
        opts = {}
        for o in spec.get("options") or []:
            if "name" in o:
                opts[str(o["name"])] = _jsonable(o.get("default"))
        analyses[tid] = {"name": entry.get("name"), "options": opts}
    body = json.dumps(analyses, sort_keys=True, ensure_ascii=False)
    return {"analyses": analyses, "count": len(analyses),
            "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest()}


def locked() -> dict | None:
    if not LOCK_FILE.exists():
        return None
    return json.loads(LOCK_FILE.read_text(encoding="utf-8"))


def diff(a: dict, b: dict) -> list[str]:
    """Differences between two manifests, as readable lines."""
    out = []
    aa, bb = a.get("analyses", {}), b.get("analyses", {})
    for tid in sorted(set(aa) | set(bb)):
        if tid not in aa:
            out.append(f"{tid}: added")
        elif tid not in bb:
            out.append(f"{tid}: removed")
        else:
            oa, ob = aa[tid]["options"], bb[tid]["options"]
            for k in sorted(set(oa) | set(ob)):
                if oa.get(k, "<none>") != ob.get(k, "<none>"):
                    out.append(f"{tid}.{k}: {oa.get(k, '<none>')!r} -> {ob.get(k, '<none>')!r}")
    return out


def check() -> dict:
    """IQ check: the installed defaults are the documented ones."""
    lock, now = locked(), current()
    if lock is None:
        return {"pass": False, "expected": "release_defaults.json", "found": "missing", "differences": []}
    d = diff(lock, now)
    return {"pass": lock["sha256"] == now["sha256"], "expected": lock["sha256"][:16], "found": now["sha256"][:16],
            "differences": d[:50], "count": now["count"]}


def markdown(manifest: dict) -> str:
    lines = ["# Release defaults", "",
             "Every analysis and the default of each of its options in this release. Installation qualification "
             "recomputes this list from the installed engine and fails if it differs "
             f"(SHA-256 `{manifest['sha256']}`, {manifest['count']} analyses).", "",
             "Regenerate with `python -m release_lock --write` after a deliberate change.", ""]
    for tid, a in manifest["analyses"].items():
        opts = a["options"]
        shown = ", ".join(f"`{k}` = {json.dumps(v, ensure_ascii=False)}" for k, v in opts.items()) or "no options"
        lines.append(f"- **{a['name']}** (`{tid}`): {shown}")
    return "\n".join(lines) + "\n"


def write() -> dict:
    m = current()
    LOCK_FILE.write_text(json.dumps(m, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    from doc_sections import VALIDATION, write_section
    write_section(VALIDATION, DOC_SECTION, markdown(json.loads(LOCK_FILE.read_text(encoding="utf-8"))),
                  "engine/release_lock.py")  # from the stored (sorted) lock, as the doc test reads it
    return m


if __name__ == "__main__":
    if "--write" in sys.argv:
        m = write()
        print(f"wrote {LOCK_FILE.name} and the release defaults in docs/VALIDATION.md: {m['count']} analyses, {m['sha256'][:16]}")
    else:
        r = check()
        print("defaults match the release lock" if r["pass"] else "\n".join(["DIFFERENT:", *r["differences"]]))
