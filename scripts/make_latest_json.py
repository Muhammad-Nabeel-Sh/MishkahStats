"""Build the Tauri updater manifest (latest.json) for a published release.

CLI: make_latest_json.py --tag v0.9.0 --repo owner/name --sig-dir DIR --out latest.json
Every *.sig file in DIR is named after its asset (<asset>.sig) and holds the
signature text of that asset.
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

# Asset-name suffix -> Tauri updater platform key.
PLATFORMS = {
    "_x64-setup.exe": "windows-x86_64-nsis",
    "_x64_en-US.msi": "windows-x86_64-msi",
    "_aarch64.app.tar.gz": "darwin-aarch64",
    "_x64.app.tar.gz": "darwin-x86_64",
    "_amd64.deb": "linux-x86_64-deb",
}


def version_from_tag(tag: str) -> str:
    if not tag.startswith("v") or len(tag) == 1:
        raise ValueError(f"release tag must start with 'v': {tag!r}")
    return tag[1:]


def make_latest_json(version, tag, repo, assets, pub_date):
    platforms = {}
    for name, sig in assets.items():
        for suffix, key in PLATFORMS.items():
            # Exact name, so a tag that disagrees with the built version fails.
            if name == f"MishkahStats_{version}{suffix}":
                platforms[key] = {
                    "signature": sig,
                    "url": f"https://github.com/{repo}/releases/download/{tag}/{name}",
                }
    missing = [key for key in PLATFORMS.values() if key not in platforms]
    if missing:
        raise ValueError("no signed asset for: " + ", ".join(missing))
    return {
        "version": version,
        "notes": f"https://github.com/{repo}/releases/tag/{tag}",
        "pub_date": pub_date,
        "platforms": platforms,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--sig-dir", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    assets = {
        p.name[: -len(".sig")]: p.read_text(encoding="utf-8").rstrip()
        for p in sorted(Path(args.sig_dir).glob("*.sig"))
    }
    pub_date = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    manifest = make_latest_json(
        version_from_tag(args.tag), args.tag, args.repo, assets, pub_date
    )
    Path(args.out).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
