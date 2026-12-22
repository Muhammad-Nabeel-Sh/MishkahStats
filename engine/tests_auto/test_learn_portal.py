"""The Learn portal (website/learn, built by scripts/build_learn.py) matches docs/, and the
website's counts of its pages are right."""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _builder():
    spec = importlib.util.spec_from_file_location("build_learn", ROOT / "scripts" / "build_learn.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["build_learn"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_portal_is_up_to_date() -> None:
    b = _builder()
    files = b.build()
    have = b.existing()
    stale = sorted(k for k in files if have.get(k) != files[k]) + b.stale_seo_files(files)
    extra = sorted(k for k in have if k not in files)
    assert not stale and not extra, (
        "website/learn is out of date; run: python scripts/build_learn.py\n"
        f"changed: {stale[:10]}\nnot generated: {extra[:10]}"
    )


def test_website_counts_match_the_portal() -> None:
    b = _builder()
    pages, extra = b.collect()
    n = {s: sum(1 for p in pages if p.section == s and p.group != "reference") for s in b.SECTIONS}
    index = (ROOT / "website" / "index.html").read_text(encoding="utf-8")
    assert f"{n['course']} chapters" in index
    assert f"{n['labs']} classroom labs" in index
    assert f"{n['tutorials']} five-to-fifteen-minute tasks" in index


def test_every_internal_link_resolves() -> None:
    out = ROOT / "website" / "learn"
    bad = []
    for page in out.rglob("*.html"):
        for href in re.findall(r'href="([^"#]+)(?:#[^"]*)?"', page.read_text(encoding="utf-8")):
            if re.match(r"^[a-z]+:", href):
                continue
            target = (page.parent / href).resolve()
            if not target.exists():
                bad.append(f"{page.relative_to(out)} -> {href}")
    assert not bad, "\n".join(bad[:20])
