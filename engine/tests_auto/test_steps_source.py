"""Source-level guard: every engine test function that returns a `result(...)`
must pass `steps=`, so the step-by-step migration can't silently regress when a
new test is added.

The only allowed exceptions are non-analysis routines that are not derivations:
Explore-page helpers (`explore_*`), preparation operations (`prep_*`,
`_apply_prep`), the retired `factor_analysis` stub, and the `run_posthoc` helper
(the clickable post-hoc *test* is `tab_posthoc`, which does emit steps).
"""

import ast
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parents[1] / "tests"

# Result-producing functions that intentionally have no step-by-step derivation.
# _finish_reshape builds the result of the prep_reshape and prep_varstocases steps (prep steps carry no steps).
_EXEMPT_EXACT = {"_apply_prep", "_finish_reshape", "factor_analysis", "run_posthoc"}
_EXEMPT_PREFIXES = ("explore_", "prep_")


def _calls_result(node: ast.FunctionDef) -> list[ast.Call]:
    return [
        n
        for n in ast.walk(node)
        if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "result"
    ]


def _iter_result_functions():
    for path in sorted(TESTS_DIR.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            if node.name in _EXEMPT_EXACT or node.name.startswith(_EXEMPT_PREFIXES):
                continue
            calls = _calls_result(node)
            if calls:
                yield path.name, node.name, calls


def test_every_result_function_passes_steps():
    # Functions may also have degenerate early-return `result(...)` guard paths
    # (e.g. "not enough data") that carry no steps; require that at least one
    # result call — the analysis result — passes `steps=`.
    missing: list[str] = []
    for filename, name, calls in _iter_result_functions():
        if not any(any(k.arg == "steps" for k in call.keywords) for call in calls):
            missing.append(f"{filename}::{name}")
    assert not missing, "result(...) without steps=: " + ", ".join(missing)
