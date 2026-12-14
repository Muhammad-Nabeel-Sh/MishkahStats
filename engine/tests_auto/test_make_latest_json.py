"""scripts/make_latest_json.py builds the updater manifest from a release's signatures."""
import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "make_latest_json", REPO_ROOT / "scripts" / "make_latest_json.py"
)
mlj = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mlj)

V = "0.9.0-beta.4"
TAG = "v" + V
REPO = "Muhammad-Nabeel-Sh/MishkahStats"
SIGNED = {
    "windows-x86_64-nsis": f"MishkahStats_{V}_x64-setup.exe",
    "windows-x86_64-msi": f"MishkahStats_{V}_x64_en-US.msi",
    "darwin-aarch64": f"MishkahStats_{V}_aarch64.app.tar.gz",
    "darwin-x86_64": f"MishkahStats_{V}_x64.app.tar.gz",
    "linux-x86_64-deb": f"MishkahStats_{V}_amd64.deb",
}
DMGS = [f"MishkahStats_{V}_aarch64.dmg", f"MishkahStats_{V}_x64.dmg"]


def _assets(skip=None):
    a = {n: "sig-" + n for k, n in SIGNED.items() if k != skip}
    a.update({n: "dmg-sig" for n in DMGS})
    return a


def test_all_platforms():
    out = mlj.make_latest_json(V, TAG, REPO, _assets(), "2026-12-07T00:00:00Z")
    assert out["version"] == V
    assert out["notes"] == f"https://github.com/{REPO}/releases/tag/{TAG}"
    assert out["pub_date"] == "2026-12-07T00:00:00Z"
    assert set(out["platforms"]) == set(SIGNED)
    for key, name in SIGNED.items():
        p = out["platforms"][key]
        assert p["url"] == f"https://github.com/{REPO}/releases/download/{TAG}/{name}"
        assert p["signature"] == "sig-" + name


def test_missing_platform_fails():
    with pytest.raises(ValueError, match="linux-x86_64-deb"):
        mlj.make_latest_json(V, TAG, REPO, _assets("linux-x86_64-deb"), "x")


def test_assets_of_another_version_fail():
    old = {n.replace(V, "0.9.0-beta.3"): sig for n, sig in _assets().items()}
    with pytest.raises(ValueError, match="no signed asset for"):
        mlj.make_latest_json(V, TAG, REPO, old, "x")


def test_version_from_tag():
    assert mlj.version_from_tag("v0.9.0-beta.4") == "0.9.0-beta.4"
    with pytest.raises(ValueError):
        mlj.version_from_tag("0.9.0-beta.4")


@pytest.mark.parametrize("older, newer", [
    ("0.9.0-beta.2", "0.9.0-beta.10"),  # numeric pre-release parts compare as numbers
    ("0.9.0-beta.4", "0.9.0"),  # a release is newer than its pre-releases
    ("0.9.0", "1.0.0-rc.1"),
    ("1.0.0-alpha", "1.0.0-alpha.1"),
    ("1.0.0-alpha.beta", "1.0.0-beta"),
    ("1.0.0", "1.0.1"),
    ("1.9.0", "1.10.0"),
])
def test_version_order(older, newer):
    assert mlj.version_key(older) < mlj.version_key(newer)
    assert mlj.version_key(newer) > mlj.version_key(older)


def test_an_older_release_does_not_replace_the_manifest(tmp_path):
    sigs = tmp_path / "sigs"
    sigs.mkdir()
    for name in SIGNED.values():
        (sigs / f"{name}.sig").write_text("sig", encoding="utf-8")
    current = tmp_path / "current.json"
    out = tmp_path / "latest.json"
    args = ["--tag", TAG, "--repo", REPO, "--sig-dir", str(sigs), "--out", str(out),
            "--current", str(current)]

    current.write_text('{"version": "1.0.0"}', encoding="utf-8")
    mlj.main(args)
    assert not out.exists()  # 0.9.0-beta.4 published after 1.0.0: keep 1.0.0

    current.write_text('{"version": "0.9.0-beta.3"}', encoding="utf-8")
    mlj.main(args)
    assert '"version": "0.9.0-beta.4"' in out.read_text(encoding="utf-8")

    out.unlink()
    current.unlink()  # no manifest yet: build one
    mlj.main(args)
    assert out.exists()
