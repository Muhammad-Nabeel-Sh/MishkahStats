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
    assert msi_version("1.0.0-rc.1") == "1.0.51"
    assert msi_version("1.0.0") == "1.0.100"
    assert msi_version("1.0.1") == "1.0.101"
    for bad in ("1.0.0-alpha.1", "1.0.1-beta.1", "1.0.0-beta.50", "1.0.0-rc.50"):
        with pytest.raises(ValueError):
            msi_version(bad)


def _msi_key(v):
    return tuple(int(x) for x in msi_version(v).split("."))


def test_msi_versions_always_rise():
    # Windows upgrades an MSI only to a higher version.
    order = ["0.9.0-beta.2", "0.9.0-beta.12", "0.9.0", "1.0.0-beta.1", "1.0.0-beta.49",
             "1.0.0-rc.1", "1.0.0-rc.49", "1.0.0", "1.0.1", "1.0.9", "1.1.0-beta.1", "1.1.0",
             "2.0.0"]
    keys = [_msi_key(v) for v in order]
    assert keys == sorted(keys) and len(set(keys)) == len(keys)
    assert all(k[2] <= 65535 for k in keys)  # MSI's build field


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


def _ver(v):
    return tuple(int(x) for x in v.split("-")[0].split("."))


def test_updates_must_be_signed_for_their_version():
    # The updater refuses a package whose signature names another version
    # than latest.json announces (a tampered manifest pairing a new version
    # number with an older, genuinely signed release). It needs the Tauri CLI
    # that writes the version into signatures (2.13) and the plugin that
    # reads the setting (2.14).
    assert _conf()["plugins"]["updater"]["requireSignedVersion"] is True
    lock = json.loads((REPO / "desktop" / "package-lock.json").read_text(encoding="utf-8"))
    assert _ver(lock["packages"]["node_modules/@tauri-apps/cli"]["version"]) >= (2, 13, 0)
    cargo_lock = (REPO / "desktop" / "src-tauri" / "Cargo.lock").read_text(encoding="utf-8")
    plugin = re.search(r'name = "tauri-plugin-updater"\nversion = "([^"]+)"', cargo_lock).group(1)
    assert _ver(plugin) >= (2, 14, 0)
