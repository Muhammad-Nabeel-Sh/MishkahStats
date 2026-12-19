"""Analysis modules: add analyses to the app without changing it.

A module is a folder (or a .zip of one) with a ``module.json`` manifest and a
Python file. The manifest declares the analysis the way the app's own are
declared, so it gets the same dialog, output, code export and checklists:

    {
      "id": "kappa_weighted",                 # unique; becomes "mod_kappa_weighted"
      "name": "Weighted kappa",
      "version": "1.0.0",
      "author": "A. Author", "license": "MIT",
      "description": "Agreement between two ordinal raters.",
      "category": "Agreement",
      "entry": "analysis.py:run",             # file:function in the module folder
      "roles":   [{"name": "rater1", "label": "Rater 1", "kind": "variable", "required": true}, ...],
      "options": [{"name": "weights", "label": "Weights", "kind": "select", "default": "linear",
                   "options": [{"value": "linear", "label": "Linear"}]}],
      "citations": ["Cohen J (1968) ..."],
      "requires": {"app": ">=0.1"}
    }

The entry function is ``run(df, dataset_id, **params) -> result`` and builds its
result with the helpers in ``results`` (``result``, ``table``, ``info``, ...),
which the module imports as ``from results import ...``.

Modules run with the app's permissions, like an R package: install only modules
you trust. They are loaded from the app's bundled ``engine/modules`` folder and
from the user's ``modules`` folder in the data directory; a module with an
invalid manifest is skipped and reported, never half-loaded.
"""

from __future__ import annotations

import importlib.util
import io
import json
import re
import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import Any

BUNDLED = Path(__file__).resolve().parent / "modules"
ROLE_KINDS = {"variable", "variables", "variables_multi"}
OPTION_KINDS = {"checkbox", "number", "select", "text", "terms"}
_ID = re.compile(r"^[a-z][a-z0-9_]{1,40}$")

LOADED: dict[str, dict] = {}
PROBLEMS: dict[str, str] = {}


def validate(manifest: dict) -> list[str]:
    """Problems with a manifest; empty when it is valid."""
    errs = []
    for key in ("id", "name", "version", "entry", "roles"):
        if key not in manifest:
            errs.append(f"missing '{key}'")
    if errs:
        return errs
    if not _ID.match(str(manifest["id"])):
        errs.append("'id' must be lower-case letters, digits and _ (2-41 characters), starting with a letter")
    if not re.match(r"^[^/\\:]+\.py:[A-Za-z_][A-Za-z0-9_]*$", str(manifest["entry"])):
        errs.append("'entry' must be 'file.py:function' inside the module folder")
    names = set()
    for r in manifest.get("roles", []):
        if not isinstance(r, dict) or "name" not in r or r.get("kind") not in ROLE_KINDS:
            errs.append(f"role {r!r}: needs a name and a kind ({', '.join(sorted(ROLE_KINDS))})")
        elif r["name"] in names:
            errs.append(f"duplicate field '{r['name']}'")
        else:
            names.add(r["name"])
    for o in manifest.get("options", []):
        if not isinstance(o, dict) or "name" not in o or o.get("kind") not in OPTION_KINDS:
            errs.append(f"option {o!r}: needs a name and a kind ({', '.join(sorted(OPTION_KINDS))})")
        elif o["name"] in names:
            errs.append(f"duplicate field '{o['name']}'")
        else:
            names.add(o["name"])
            if o.get("kind") == "select" and not o.get("options"):
                errs.append(f"select option '{o['name']}' needs its choices")
    return errs


def _load_one(folder: Path, registry: dict, source: str) -> None:
    mf = folder / "module.json"
    try:
        manifest = json.loads(mf.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        PROBLEMS[folder.name] = f"unreadable module.json: {exc}"
        return
    errs = validate(manifest)
    if errs:
        PROBLEMS[folder.name] = "; ".join(errs)
        return
    test_id = f"mod_{manifest['id']}"
    if test_id in registry and test_id not in LOADED:
        PROBLEMS[folder.name] = f"'{test_id}' clashes with an existing analysis"
        return
    file_name, func = manifest["entry"].split(":")
    path = (folder / file_name).resolve()
    if folder.resolve() not in path.parents:
        PROBLEMS[folder.name] = "the entry file must be inside the module folder"
        return
    try:
        spec = importlib.util.spec_from_file_location(f"sd_module_{manifest['id']}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        fn = getattr(mod, func)
    except Exception as exc:  # a broken module is reported, not fatal
        PROBLEMS[folder.name] = f"could not load {manifest['entry']}: {exc}"
        return

    def run(df, dataset_id=None, **params):
        out = fn(df, dataset_id, **params)
        if isinstance(out, dict):
            out.setdefault("citations", []).extend(manifest.get("citations") or [])
            out["module"] = {"id": manifest["id"], "version": manifest["version"], "author": manifest.get("author")}
        return out

    registry[test_id] = {
        "name": manifest["name"], "category": manifest.get("category") or "Modules", "group": "Modules",
        "kind": "dataset",
        "spec": {"roles": manifest["roles"], "levels": [], "options": manifest.get("options", [])},
        "run": run,
        "module": {k: manifest.get(k) for k in ("id", "name", "version", "author", "license", "description")}
                  | {"source": source, "folder": str(folder)},
    }
    LOADED[test_id] = registry[test_id]["module"]


def load_all(registry: dict, user_dir: Path | None = None) -> None:
    for test_id in list(LOADED):
        registry.pop(test_id, None)
    LOADED.clear()
    PROBLEMS.clear()
    for base, source in ((BUNDLED, "bundled"), (user_dir, "installed")):
        if base and base.is_dir():
            for folder in sorted(p for p in base.iterdir()
                                 if p.is_dir() and not p.name.startswith(".")
                                 and (p / "module.json").exists()):
                _load_one(folder, registry, source)


def install_zip(raw: bytes, user_dir: Path, registry: dict) -> dict:
    """Install a module from a .zip (its module.json at the root or in one top folder)."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise ValueError("not a .zip file") from exc
    names = zf.namelist()
    roots = {n.split("/")[0] for n in names}
    prefix = "" if "module.json" in names else (next(iter(roots)) + "/" if len(roots) == 1 else None)
    if prefix is None or f"{prefix}module.json" not in names:
        raise ValueError("module.json must be at the root of the zip, or in its single top folder")
    manifest = json.loads(zf.read(f"{prefix}module.json"))
    errs = validate(manifest)
    if errs:
        raise ValueError("invalid module.json: " + "; ".join(errs))
    # Check every path before anything touches the disk.
    members = []
    for n in names:
        if not n.startswith(prefix) or n.endswith("/"):
            continue
        rel = Path(n[len(prefix):])
        if rel.is_absolute() or rel.drive or ".." in rel.parts:
            raise ValueError(f"unsafe path in the zip: {n}")
        members.append((n, rel))
    module_id = manifest["id"]
    target = user_dir / module_id
    # Unpack beside the target (a dot folder load_all never reads), and only
    # replace the installed copy once the new one has loaded.
    user_dir.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".install-{module_id}-", dir=user_dir))
    backup = None
    try:
        for n, rel in members:
            out = staging / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(zf.read(n))
        if target.exists():
            backup = user_dir / f".previous-{module_id}"
            if backup.exists():
                shutil.rmtree(backup)
            target.rename(backup)
        staging.rename(target)
        load_all(registry, user_dir)
        if f"mod_{module_id}" not in LOADED:
            problem = PROBLEMS.get(module_id, "the module did not load")
            shutil.rmtree(target, ignore_errors=True)
            if backup is not None:
                backup.rename(target)
                backup = None
            load_all(registry, user_dir)
            raise ValueError(problem)
    except Exception:
        if backup is not None and not target.exists():
            backup.rename(target)
            backup = None
            load_all(registry, user_dir)
        raise
    finally:
        shutil.rmtree(staging, ignore_errors=True)
        if backup is not None:
            shutil.rmtree(backup, ignore_errors=True)
    return LOADED[f"mod_{module_id}"]


def uninstall(module_id: str, user_dir: Path, registry: dict) -> bool:
    target = user_dir / module_id
    if not _ID.match(module_id) or not target.is_dir():
        return False
    shutil.rmtree(target)
    load_all(registry, user_dir)
    return True
