"""Pytest bootstrap: make the engine package importable and serialization-safe.

Adding the engine dir to sys.path lets tests import engine modules exactly the
way the FastAPI app does (`from tests.parametric import ...`).
"""

import os
import sys
import tempfile
from pathlib import Path

# A test that builds DatasetManager() or create_app() without a data folder must never reach the
# user's real data: point the default at a throwaway folder for the whole test session.
os.environ["MISHKAH_DATA_DIR"] = tempfile.mkdtemp(prefix="mishkah-tests-")
os.environ.pop("STATSDESKTOP_DATA_DIR", None)

ENGINE_DIR = Path(__file__).resolve().parents[1]
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))