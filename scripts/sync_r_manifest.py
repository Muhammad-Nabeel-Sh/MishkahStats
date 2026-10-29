"""Copy the locked package versions into engine/r/manifest.json.

engine/r/r-lock.json (written by scripts/install_r_packages.R) is the source of
truth for what the bundle contains; the manifest's per-package "version" fields
are kept equal to it so the manifest describes the bundle. Run after
regenerating the lock:

    python scripts/sync_r_manifest.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "engine" / "r" / "manifest.json"
LOCK = ROOT / "engine" / "r" / "r-lock.json"


def main() -> int:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    locked = lock["packages"]
    missing = [p["name"] for p in manifest["packages"] if p["name"] not in locked]
    if missing:
        print(f"not in the lock: {', '.join(missing)}", file=sys.stderr)
        return 1
    changed = 0
    for p in manifest["packages"]:
        if p.get("version") != locked[p["name"]]:
            p["version"] = locked[p["name"]]
            changed += 1
    manifest["r"]["version"] = lock["r_version"]
    manifest["cran_snapshot"]["date"] = lock["snapshot"]
    manifest["cran_snapshot"]["url"] = f"https://packagemanager.posit.co/cran/{lock['snapshot']}"
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"manifest: {changed} package versions updated from the lock")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
