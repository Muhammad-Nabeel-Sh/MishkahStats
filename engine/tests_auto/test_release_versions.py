"""Every stored app version agrees, and the MSI version rises with each release."""

import json
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

from release_versions import msi_version  # noqa: E402

import provenance  # noqa: E402

TAURI_CONF = REPO / "desktop" / "src-tauri" / "tauri.conf.json"


def _conf():
    return json.loads(TAURI_CONF.read_text(encoding="utf-8"))


def test_msi_version_scheme():
    assert msi_version("0.9.0-beta.3") == "0.9.3"
    assert msi_version("0.9.0-beta.12") == "0.9.12"
    assert msi_version("0.9.0") == "0.9.100"
    assert msi_version("1.2.0") == "1.2.0"
    with pytest.raises(ValueError):
        msi_version("0.9.0-rc.1")


def test_versions_agree():
    version = _conf()["version"]
    cargo = (REPO / "desktop" / "src-tauri" / "Cargo.toml").read_text(encoding="utf-8")
    cargo_version = re.search(r'^version\s*=\s*"([^"]+)"', cargo, re.M).group(1)
    assert cargo_version == version
    for rel in ("desktop/package.json", "frontend/package.json"):
        pkg = json.loads((REPO / rel).read_text(encoding="utf-8"))
        assert pkg["version"] == version, rel
    assert provenance.APP_VERSION == version


def test_wix_version_follows_scheme():
    conf = _conf()
    assert conf["bundle"]["windows"]["wix"]["version"] == msi_version(conf["version"])
