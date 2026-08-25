"""One-off: extract _TEST_DIAG_MAP from legacy features/finder_ui.py into engine/data/recommended_checks.json.

Usage:
  engine\\.venv\\Scripts\\python.exe scripts\\export_finder_data.py "D:\\Projects\\Statistics WebApp"
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEGACY = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"D:\Projects\Statistics WebApp")

finder_src = (LEGACY / "features" / "finder_ui.py").read_text(encoding="utf-8")
tree = ast.parse(finder_src)

diag_map = None
for node in tree.body:
    if isinstance(node, ast.Assign) and any(
        isinstance(t, ast.Name) and t.id == "_TEST_DIAG_MAP" for t in node.targets
    ):
        diag_map = ast.literal_eval(node.value)
        break

if diag_map is None:
    raise SystemExit("_TEST_DIAG_MAP not found")

out = ROOT / "engine" / "data" / "recommended_checks.json"
out.write_text(json.dumps(diag_map, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Wrote {out} ({len(diag_map)} entries)")
