"""Validate tutorial/lab docs: dataset IDs, metadata, index links, relative links.

Run from the engine directory:
    .venv\\Scripts\\python.exe -m pytest tests_auto\\test_tutorial_docs.py -q
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
COURSE = DOCS / "course"
TUTORIALS = DOCS / "tutorials"
CHEATS = DOCS / "cheat-sheets"

EMBEDDED = {p.stem for p in (ROOT / "engine" / "data" / "datasets").glob("*.csv")}
SYNTHETIC = {"clinical_example", "mmrm_trial", "competing_risks", "dif_items"}
KNOWN_DATASETS = EMBEDDED | SYNTHETIC

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
DATASET_RE = re.compile(r"\*\*Datasets?:\*\*\s*([^\n·]+)")
BACKTICK_RE = re.compile(r"`([^`]+)`")
LEVEL_RE = re.compile(r"\*\*Level:\*\*\s*(Intro|Core|Advanced)")
TIME_RE = re.compile(r"\*\*Time:\*\*\s*\d")


def _tutorial_pages() -> list[Path]:
    if not TUTORIALS.is_dir():
        return []
    return sorted(
        p for p in TUTORIALS.rglob("*.md")
        if p.name not in {"README.md", "TUTORIAL_PLAN.md", "_TEMPLATE.md"}
        and not p.name.startswith("_")
    )


def _lab_pages() -> list[Path]:
    # New labs (two-digit numbering); existing lab1-3 keep the original format.
    if not COURSE.is_dir():
        return []
    return sorted(p for p in COURSE.glob("lab[0-9][0-9]-*.md"))


def _cheat_pages() -> list[Path]:
    if not CHEATS.is_dir():
        return []
    return sorted(p for p in CHEATS.glob("*.md") if p.name != "README.md")


def _text(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def _datasets_in(text: str) -> list[str]:
    m = DATASET_RE.search(text)
    if not m:
        return []
    return BACKTICK_RE.findall(m.group(1))


def test_tutorial_library_is_not_empty() -> None:
    assert _lab_pages() or _tutorial_pages() or _cheat_pages(), (
        "No tutorial pages found under docs/course, docs/tutorials or docs/cheat-sheets."
    )


def test_metadata_and_sections_present() -> None:
    errors: list[str] = []
    for p in _lab_pages() + _tutorial_pages():
        text = _text(p)
        where = p.relative_to(ROOT)
        if not LEVEL_RE.search(text):
            errors.append(f"{where}: missing **Level:** Intro|Core|Advanced")
        if not TIME_RE.search(text):
            errors.append(f"{where}: missing **Time:** <minutes>")
        if not DATASET_RE.search(text):
            errors.append(f"{where}: missing **Datasets:** line")
        if p in _lab_pages():
            if "## Learning goals" not in text:
                errors.append(f"{where}: missing '## Learning goals'")
            if "## Instructor notes and answers" not in text:
                errors.append(f"{where}: missing '## Instructor notes and answers'")
        else:
            if "## Goal" not in text:
                errors.append(f"{where}: missing '## Goal'")
            if "## Steps" not in text:
                errors.append(f"{where}: missing '## Steps'")
            if "## What you should see" not in text:
                errors.append(f"{where}: missing '## What you should see'")
    assert not errors, "\n".join(errors)


def test_metadata_datasets_are_bundled() -> None:
    errors: list[str] = []
    for p in _lab_pages() + _tutorial_pages():
        text = _text(p)
        for ds in _datasets_in(text):
            if ds not in KNOWN_DATASETS:
                errors.append(
                    f"{p.relative_to(ROOT)}: dataset '{ds}' is not embedded/synthetic"
                )
    assert not errors, "\n".join(errors)


def test_tutorials_are_in_the_tutorial_index() -> None:
    index = TUTORIALS / "README.md"
    if not _tutorial_pages():
        pytest.skip("No micro-tutorials yet")
    text = _text(index) if index.exists() else ""
    missing = []
    for p in _tutorial_pages():
        rel = p.relative_to(TUTORIALS).as_posix()
        if rel not in text:
            missing.append(rel)
    assert not missing, (
        "Tutorials not linked from docs/tutorials/README.md: " + ", ".join(missing)
    )


def test_new_labs_are_in_the_course_index() -> None:
    index = COURSE / "README.md"
    if not _lab_pages():
        pytest.skip("No new labs yet")
    text = _text(index) if index.exists() else ""
    missing = [p.name for p in _lab_pages() if p.name not in text]
    assert not missing, (
        "Labs not listed in docs/course/README.md: " + ", ".join(missing)
    )


def test_cheat_sheets_are_in_the_cheat_index() -> None:
    index = CHEATS / "README.md"
    if not _cheat_pages():
        pytest.skip("No cheat sheets yet")
    text = _text(index) if index.exists() else ""
    missing = [p.name for p in _cheat_pages() if p.name not in text]
    assert not missing, (
        "Cheat sheets not listed in docs/cheat-sheets/README.md: " + ", ".join(missing)
    )


def test_relative_markdown_links_resolve() -> None:
    errors: list[str] = []
    check_dirs = [COURSE, TUTORIALS, CHEATS]
    pages: list[Path] = []
    for d in check_dirs:
        if d.is_dir():
            pages.extend(sorted(d.rglob("*.md")))
    for p in pages:
        if p.name.startswith("_"):
            continue  # templates contain placeholder links
        text = _text(p)
        for target in LINK_RE.findall(text):
            target = target.strip()
            if not target or target.startswith(("#", "http://", "https://", "mailto:")):
                continue
            target = target.split("#", 1)[0]
            if not target.lower().endswith(".md"):
                continue
            dest = (p.parent / target).resolve()
            if not dest.exists():
                errors.append(f"{p.relative_to(ROOT)} -> {target} (not found)")
    assert not errors, "\n".join(errors)
