"""One-off: export finder data from the legacy webapp into engine/data/.

  - test_definitions.json  <- core/test_definitions.py ALL_TESTS (source of truth;
    assets/test_definitions.json is an older snapshot with stale objectives)
  - recommended_checks.json <- features/finder_ui.py _TEST_DIAG_MAP (AST-extracted)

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

# --- test definitions (from the Python module, not the stale JSON snapshot) ---
sys.path.insert(0, str(LEGACY))
from core.test_definitions import ALL_TESTS  # noqa: E402

defs = []
for t in ALL_TESTS:
    defs.append({
        "name": t.name,
        "Objective": t.objective,
        "Dependent_Variable": t.dependent_var,
        "Independent_Variable": t.independent_var,
        "Groups": t.groups,
        "Relation": t.relation,
        "Distribution": t.distribution,
        "Explanation": t.explanation,
        "Example": t.example,
        "Formula": t.formula,
        "Decision Rules": t.decision_rules,
        "Core_Assumptions": t.core_assumptions,
        "Interpretation": t.interpretation,
        "Post-Hoc": t.post_hoc,
        "Realworld_Applications": t.realworld_apps,
    })

out_defs = ROOT / "engine" / "data" / "test_definitions.json"
out_defs.write_text(json.dumps(defs, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Wrote {out_defs} ({len(defs)} definitions)")

# --- recommended checks (AST: finder_ui.py imports streamlit, so parse the literal) ---
finder_src = (LEGACY / "features" / "finder_ui.py").read_text(encoding="utf-8")
tree = ast.parse(finder_src)

diag_map = None
for node in tree.body:
    if isinstance(node, ast.Assign) and any(
        isinstance(t2, ast.Name) and t2.id == "_TEST_DIAG_MAP" for t2 in node.targets
    ):
        diag_map = ast.literal_eval(node.value)
        break

if diag_map is None:
    raise SystemExit("_TEST_DIAG_MAP not found")

out_checks = ROOT / "engine" / "data" / "recommended_checks.json"
out_checks.write_text(json.dumps(diag_map, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Wrote {out_checks} ({len(diag_map)} entries)")
