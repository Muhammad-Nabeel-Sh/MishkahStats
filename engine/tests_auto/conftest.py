"""Pytest bootstrap: make the engine package importable and serialization-safe.

Adding the engine dir to sys.path lets tests import engine modules exactly the
way the FastAPI app does (`from tests.parametric import ...`).
"""

import sys
from pathlib import Path

ENGINE_DIR = Path(__file__).resolve().parents[1]
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))