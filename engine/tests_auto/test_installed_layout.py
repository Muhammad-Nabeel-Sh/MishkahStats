"""The installed app runs the engine without the repository around it.

Regression tests for the 0.9.0-beta.1 installer: /api/tests failed because
shared/summary_tests.json was not bundled, and R failed to start because the
desktop shell passed an extended-length (\\\\?\\C:\\...) path as R's home.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import r_bridge

ENGINE = Path(__file__).resolve().parents[1]
REPO = ENGINE.parent


def test_strip_verbatim():
    s = r_bridge._strip_verbatim
    assert s("\\\\?\\C:\\Users\\a\\r\\win-x64") == "C:\\Users\\a\\r\\win-x64"
    assert s("\\\\?\\UNC\\srv\\share\\r") == "\\\\srv\\share\\r"
    assert s("C:\\plain") == "C:\\plain"
    assert s("/usr/lib/R") == "/usr/lib/R"


def test_verbatim_r_home_resolves_to_plain_path(monkeypatch, tmp_path):
    home = tmp_path / "r"
    home.mkdir()
    monkeypatch.setenv("STATISTICS_R_HOME", "\\\\?\\" + str(home) if sys.platform == "win32" else str(home))
    root = r_bridge._bundle_root()
    assert root is not None and not str(root).startswith("\\\\?\\")


def test_summary_manifest_found_inside_bundled_engine(tmp_path):
    """Copy summary_input.py into an engine folder with no repository parent:
    it must read engine/shared/summary_tests.json (what the bundle script stages)."""
    eng = tmp_path / "engine"
    (eng / "shared").mkdir(parents=True)
    shutil.copy(ENGINE / "summary_input.py", eng)
    shutil.copy(ENGINE / "provenance.py", eng)
    shutil.copy(REPO / "shared" / "summary_tests.json", eng / "shared")
    code = "import summary_input, json; print(len(summary_input.SUPPORTED))"
    out = subprocess.run([sys.executable, "-c", code], cwd=eng, capture_output=True, text=True,
                         env={**__import__("os").environ, "PYTHONPATH": str(eng)})
    assert out.returncode == 0, out.stderr
    assert int(out.stdout.strip()) == len(json.loads((REPO / "shared" / "summary_tests.json").read_text()))


def test_bundle_script_stages_shared_manifest():
    script = (REPO / "scripts" / "build_engine_bundle.ps1").read_text(encoding="utf-8")
    assert "shared/summary_tests.json" in script
    assert "list_tests()" in script  # smoke test exercises the /api/tests path
