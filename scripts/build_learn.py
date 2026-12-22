"""Build the Learn portal (website/learn/) from the learning materials in docs/.

    python scripts/build_learn.py           # write website/learn/
    python scripts/build_learn.py --check   # exit 1 if website/learn/ is out of date

Three sections, each from its own folder of Markdown:

- Course:    docs/manual/*.md        (the user manual, read in order; index from its README table)
- Labs:      docs/course/lab*.md     (instructor labs; index from docs/course/README.md)
- Tutorials: docs/tutorials/<track>/*.md, plus docs/cheat-sheets/*.md as quick references

The output is plain static HTML with its own CSS, script, logo and fonts under learn/assets/, so
the same folder works on the website and inside the desktop app (frontend/vite.config.ts copies it
into the app). Links between Markdown files become links between pages; links to anything else in
the repository go to GitHub.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import posixpath
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from learn_markdown import render, slugify  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
WEBSITE = ROOT / "website"
OUT = WEBSITE / "learn"
ASSETS_SRC = Path(__file__).resolve().parent / "learn_assets"
REPO_BLOB = "https://github.com/Muhammad-Nabeel-Sh/MishkahStats/blob/main/"
FONTS = [
    "source-sans-3-latin-400-normal.woff2",
    "source-sans-3-latin-600-normal.woff2",
    "source-sans-3-latin-700-normal.woff2",
    "source-serif-4-latin-opsz-normal.woff2",
    "source-code-pro-latin-400-normal.woff2",
]

SECTIONS = {
    "course": {
        "name": "Course",
        "tagline": "The whole app, chapter by chapter",
        "blurb": "Twenty-nine chapters that walk through Mishkah Stats in the order you meet it: from entering "
                 "data and running a first analysis to models, reports, scripting and extensions.",
    },
    "labs": {
        "name": "Labs",
        "tagline": "Classroom sessions with answers",
        "blurb": "Thirty one-hour labs for teaching statistics with the app. Each has learning goals, guided "
                 "steps, questions that need judgement, and verified answers for the instructor.",
    },
    "tutorials": {
        "name": "Tutorials",
        "tagline": "One task, five to fifteen minutes",
        "blurb": "Short walkthroughs of a single task, each on a bundled dataset with the values you should "
                 "see, the common pitfalls and where to go next. Quick-reference sheets sit alongside.",
    },
}


@dataclass
class Page:
    src: str            # docs-relative path, posix
    out: str            # learn-relative output path, posix
    section: str        # course | labs | tutorials
    title: str = ""
    short: str = ""     # title without "Lab 8:" or "10." prefixes
    number: str = ""    # chapter or lab number, when there is one
    summary: str = ""
    group: str = ""     # tutorial track key, or "reference" for cheat sheets
    level: str = ""
    time: str = ""
    datasets: list[str] = field(default_factory=list)
    body: str = ""
    headings: list = field(default_factory=list)
    meta_html: str = ""


# --------------------------------------------------------------------------- reading the indexes

def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def _table_rows(text: str) -> list[list[str]]:
    rows = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("|") and not re.match(r"^\|\s*:?-", s):
            cells = [c.strip() for c in s.strip("|").split("|")]
            rows.append(cells)
    return rows


def _link_target(cell: str) -> tuple[str, str] | None:
    m = re.search(r"\[([^\]]+)\]\(([^)#]+)(?:#[^)]*)?\)", cell)
    return (m.group(1), m.group(2)) if m else None


def _plain(md: str) -> str:
    md = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", md)
    md = re.sub(r"[*_`]", "", md)
    return md.strip()


def collect() -> tuple[list[Page], dict]:
    pages: list[Page] = []
    extra: dict = {"tracks": [], "reference_intro": ""}

    # Course = manual, in the README's order
    readme = _read(DOCS / "manual" / "README.md")
    for row in _table_rows(readme):
        if len(row) < 3:
            continue
        lt = _link_target(row[1])
        if not lt or not lt[1].endswith(".md"):
            continue
        src = f"manual/{lt[1]}"
        if not (DOCS / src).exists():
            continue
        pages.append(Page(src=src, out=f"course/{Path(lt[1]).stem}.html", section="course",
                          number=row[0].strip(), short=lt[0], summary=_plain(row[2])))

    # Labs, in the course README's order
    readme = _read(DOCS / "course" / "README.md")
    for row in _table_rows(readme):
        if len(row) < 4:
            continue
        lt = _link_target(row[0])
        if not lt or not lt[1].startswith("lab"):
            continue
        src = f"course/{lt[1]}"
        if not (DOCS / src).exists():
            continue
        datasets = re.findall(r"`([^`]+)`", row[2])
        pages.append(Page(src=src, out=f"labs/{Path(lt[1]).stem}.html", section="labs",
                          number=lt[0], short=_plain(row[1]), level=_plain(row[3]),
                          datasets=datasets))

    # Tutorials: tracks and their pages in the tutorials README's order
    readme = _read(DOCS / "tutorials" / "README.md")
    track_blurbs = {}
    for row in _table_rows(readme):
        if len(row) >= 3:
            lt = _link_target(row[1])
            if lt and lt[1].endswith("/"):
                track_blurbs[lt[1].strip("/")] = (_plain(row[0]), _plain(row[2]))
    for m in re.finditer(r"^## (Track ([A-Z]) — ([^\n]+))\n(.*?)(?=^## |\Z)", readme, re.M | re.S):
        letter, name, block = m.group(2), m.group(3).strip(), m.group(4)
        key = None
        for row in _table_rows(block):
            lt = _link_target(row[0])
            if not lt or "/" not in lt[1]:
                continue
            track = lt[1].split("/")[0]
            key = key or track
            src = f"tutorials/{lt[1]}"
            if not (DOCS / src).exists():
                continue
            pages.append(Page(src=src, out=f"tutorials/{lt[1][:-3]}.html", section="tutorials",
                              short=lt[0], group=track, time=_plain(row[1]) if len(row) > 1 else ""))
        if key:
            blurb = track_blurbs.get(key, ("", ""))[1]
            extra["tracks"].append({"key": key, "letter": letter, "name": name, "blurb": blurb})

    # Cheat sheets, as the Tutorials section's quick references
    readme = _read(DOCS / "cheat-sheets" / "README.md")
    for row in _table_rows(readme):
        if len(row) < 2:
            continue
        lt = _link_target(row[0])
        if not lt or not lt[1].endswith(".md"):
            continue
        src = f"cheat-sheets/{lt[1]}"
        if not (DOCS / src).exists():
            continue
        pages.append(Page(src=src, out=f"tutorials/reference/{Path(lt[1]).stem}.html", section="tutorials",
                          short=_plain(lt[0]), group="reference", summary=_plain(row[1])))
    return pages, extra


# --------------------------------------------------------------------------- links

def make_rewriter(page: Page, by_src: dict[str, Page]):
    src_dir = posixpath.dirname(page.src)
    out_dir = posixpath.dirname(page.out)

    def rel(target_out: str) -> str:
        return posixpath.relpath(target_out, out_dir or ".")

    def rewrite(href: str) -> str:
        if re.match(r"^[a-z]+:", href) or href.startswith("#"):
            return href
        path, _, anchor = href.partition("#")
        anchor = f"#{anchor}" if anchor else ""
        target = posixpath.normpath(posixpath.join(src_dir, path))
        if path.endswith("/"):
            target += "/"
        if target in by_src:
            return rel(by_src[target].out) + anchor
        special = {
            "manual/README.md": "course/index.html",
            "course/README.md": "labs/index.html",
            "tutorials/README.md": "tutorials/index.html",
            "cheat-sheets/README.md": "tutorials/index.html#reference",
        }
        if target in special:
            return rel(special[target]) + (anchor if "#" not in special[target] else "")
        if target.startswith("tutorials/") and target.endswith("/"):
            return rel("tutorials/index.html") + "#" + target.split("/")[1]
        repo_path = posixpath.normpath(posixpath.join("docs", target))
        if repo_path.startswith(".."):
            repo_path = target
        return REPO_BLOB + repo_path.rstrip("/") + anchor

    return rewrite


# --------------------------------------------------------------------------- page bodies

META_RE = re.compile(r"^<blockquote>(<p>.*?<strong>Level:</strong>.*?</p>)</blockquote>\n?", re.S)


def _meta(page: Page, body: str) -> str:
    """Lift the '> **Level:** … · **Time:** …' quote out of the body into a details strip."""
    m = META_RE.search(body)
    if not m:
        return body
    text = m.group(1)[3:-4]
    parts = [p.strip() for p in re.split(r"\s+·\s+|\s·$", text) if p.strip()]
    items = []
    for part in parts:
        pm = re.match(r"<strong>([^<]+):</strong>\s*(.*)", part, re.S)
        if not pm:
            continue
        key, val = pm.group(1).strip(), pm.group(2).strip().rstrip("·").strip()
        if key == "Level":
            page.level = re.sub(r"<[^>]+>", "", val)
        elif key == "Time":
            page.time = re.sub(r"<[^>]+>", "", val)
        elif key.startswith("Dataset"):
            page.datasets = re.findall(r"<code>([^<]+)</code>", val) or page.datasets
        items.append((key, val))
    rows = "".join(f'<div><dt>{html.escape(k)}</dt><dd>{v}</dd></div>' for k, v in items)
    page.meta_html = f'<dl class="facts">{rows}</dl>'
    return body[:m.start()] + body[m.end():]


def _sections(page: Page, body: str) -> str:
    """Give the sections readers look for their own look: results, pitfalls and answers."""
    chunks = re.split(r'(?=<h2 id=")', body)
    out = []
    for c in chunks:
        hm = re.match(r'<h2 id="[^"]*">(.*?)</h2>', c)
        title = re.sub(r"<[^>]+>", "", hm.group(1)).strip().lower() if hm else ""
        if title.startswith("what you should see"):
            out.append(f'<section class="callout see">{c}</section>')
        elif title.startswith("common pitfalls"):
            out.append(f'<section class="callout pitfalls">{c}</section>')
        elif title.startswith("instructor notes"):
            head_end = c.find("</h2>") + 5
            out.append(
                f'<section class="callout answers">{c[:head_end]}'
                f'<details><summary>Show the answers and teaching notes</summary>'
                f'<div class="answers-body">{c[head_end:]}</div></details></section>')
        else:
            out.append(c)
    return "".join(out)


def build_page(page: Page, by_src: dict[str, Page]) -> None:
    text = _read(DOCS / page.src)
    body, headings = render(text, make_rewriter(page, by_src))
    m = re.match(r'<h1 id="[^"]*">(.*?)</h1>\n?', body)
    if m:
        page.title = re.sub(r"<[^>]+>", "", m.group(1))
        body = body[m.end():]
    else:
        page.title = page.short
    body = _meta(page, body)
    body = _sections(page, body)
    page.body = body
    page.headings = [h for h in headings if h[0] == 2]
    if not page.short:
        page.short = page.title
    if not page.summary:
        page.summary = _summary(text)


def _summary(text: str) -> str:
    goal = re.search(r"^## Goal\s*\n+(.+?)(?:\n\s*\n|\Z)", text, re.M | re.S)
    if goal:
        return _plain(" ".join(goal.group(1).split()))
    goals = re.search(r"^## Learning goals\s*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if goals:
        bullets = re.findall(r"^[-*] (.+(?:\n {2,}.+)*)", goals.group(1), re.M)
        if bullets:
            joined = "; ".join(_plain(" ".join(b.split())).rstrip(";.") for b in bullets[:3])
            return joined[:1].upper() + joined[1:] + "."
    old = re.search(r"^\*\*Goals\.\*\*\s*(.+?)(?:\n\s*\n|\Z)", text, re.M | re.S)
    if old:
        return _plain(" ".join(old.group(1).split()))
    for para in re.split(r"\n\s*\n", text):
        p = para.strip()
        if p and not p.startswith(("#", ">", "|", "-", "*", "```", "1.")):
            return _plain(" ".join(p.split()))
    return ""


# --------------------------------------------------------------------------- templates

def esc(s: str) -> str:
    return html.escape(s, quote=True)


def _short_summary(s: str, limit: int = 190) -> str:
    if len(s) <= limit:
        return s
    cut = s[:limit].rsplit(" ", 1)[0].rstrip(",;:")
    return cut + "…"


def shell(*, depth: int, title: str, section: str, body: str, description: str, active: str = "") -> str:
    up = "../" * depth
    nav = "".join(
        f'<a href="{up}{key}/index.html" class="nav-{key}{" on" if active == key else ""}"'
        f'{" aria-current=\"page\"" if active == key else ""}>{SECTIONS[key]["name"]}</a>'
        for key in SECTIONS)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="icon" href="{up}assets/logo.svg" type="image/svg+xml">
<link rel="stylesheet" href="{up}assets/learn.css">
<script src="{up}assets/learn.js" defer></script>
</head>
<body class="sec-{section or 'home'}" data-root="{up}">
<a class="skip" href="#main">Skip to content</a>
<header class="top">
  <a class="brand" href="{up}index.html"><img src="{up}assets/logo.svg" alt="" width="30" height="30"><span>Mishkah Stats <b>Learn</b></span></a>
  <nav aria-label="Learn sections">{nav}</nav>
  <a class="site-link" href="{up}../index.html">Mishkah Stats website</a>
</header>
{body}
<footer class="foot">
  <p>Mishkah Stats learning materials. The numbers in them come from the app's bundled datasets; the source of every page is in the
  <a href="{REPO_BLOB}docs" rel="noopener" class="ext">project repository</a>.</p>
</footer>
</body>
</html>
"""


def chips(page: Page) -> str:
    bits = []
    if page.level:
        bits.append(f'<span class="chip level level-{esc(page.level.lower())}">{esc(page.level)}</span>')
    if page.time:
        bits.append(f'<span class="chip time">{esc(page.time)}</span>')
    return "".join(bits)


def render_article(page: Page, pages: list[Page], extra: dict) -> str:
    depth = page.out.count("/")
    up = "../" * depth
    here = posixpath.dirname(page.out)

    def href(p: Page) -> str:
        return posixpath.relpath(p.out, here)

    sibs = [p for p in pages if p.section == page.section]
    idx = sibs.index(page)
    prev_p = sibs[idx - 1] if idx > 0 else None
    next_p = sibs[idx + 1] if idx + 1 < len(sibs) else None

    # side navigation
    if page.section == "tutorials":
        groups = [(t["key"], f'{t["letter"]}. {t["name"]}') for t in extra["tracks"]] + [("reference", "Quick references")]
        nav_parts = []
        for key, label in groups:
            items = [p for p in sibs if p.group == key]
            if not items:
                continue
            open_attr = " open" if key == page.group else ""
            lis = "".join(
                f'<li><a href="{href(p)}"{" aria-current=\"page\"" if p is page else ""}>{esc(p.short)}</a></li>'
                for p in items)
            nav_parts.append(f'<details{open_attr}><summary>{esc(label)}</summary><ul>{lis}</ul></details>')
        side = "".join(nav_parts)
    else:
        lis = "".join(
            f'<li><a href="{href(p)}"{" aria-current=\"page\"" if p is page else ""}>'
            f'<span class="num">{esc(p.number.replace("Lab ", ""))}</span>{esc(p.short)}</a></li>'
            for p in sibs)
        side = f"<ol class=\"plain\">{lis}</ol>"

    toc = ""
    if len(page.headings) >= 2:
        toc = "<nav class=\"toc\" aria-label=\"On this page\"><p>On this page</p><ul>" + "".join(
            f'<li><a href="#{hid}">{esc(text)}</a></li>' for _, hid, text in page.headings) + "</ul></nav>"

    crumb_label = SECTIONS[page.section]["name"]
    if page.section == "tutorials":
        track = next((t for t in extra["tracks"] if t["key"] == page.group), None)
        group_label = f'Track {track["letter"]}: {track["name"]}' if track else "Quick reference"
        kicker = f'<a href="{up}tutorials/index.html#{page.group}">{esc(group_label)}</a>'
    elif page.section == "labs":
        kicker = f'<a href="{up}labs/index.html">{esc(page.number)}</a>'
    else:
        kicker = f'<a href="{up}course/index.html">Chapter {esc(page.number)}</a>'

    title = page.title
    title = re.sub(r"^Lab \d+:\s*", "", title)
    title = re.sub(r"^\d+\.\s*", "", title)

    pager = '<nav class="pager" aria-label="Previous and next">'
    pager += (f'<a class="prev" href="{href(prev_p)}"><span>Previous</span>{esc(prev_p.short)}</a>'
              if prev_p else "<span></span>")
    pager += (f'<a class="next" href="{href(next_p)}"><span>Next</span>{esc(next_p.short)}</a>'
              if next_p else "<span></span>")
    pager += "</nav>"

    body = f"""<div class="article-layout">
  <aside class="side" aria-label="{esc(crumb_label)} pages">
    <a class="side-head" href="{up}{page.section}/index.html">{esc(crumb_label)}</a>
    {side}
  </aside>
  <main id="main" class="article">
    <p class="kicker">{kicker}</p>
    <h1>{esc(title)}</h1>
    {page.meta_html}
    <div class="prose">
{page.body}
    </div>
    {pager}
  </main>
  {toc}
</div>"""
    return shell(depth=depth, title=f"{page.title} · Mishkah Stats Learn", section=page.section,
                 body=body, description=page.summary, active=page.section)


def render_section_index(section: str, pages: list[Page], extra: dict) -> str:
    info = SECTIONS[section]
    sibs = [p for p in pages if p.section == section]
    head = f"""<header class="section-hero">
  <p class="kicker"><a href="../index.html">Learn</a></p>
  <h1>{esc(info["name"])}</h1>
  <p class="lede">{esc(info["blurb"])}</p>
</header>"""
    if section == "course":
        items = "".join(
            f'<li><a href="{posixpath.relpath(p.out, "course")}"><span class="num">{esc(p.number)}</span>'
            f'<span class="t">{esc(p.short)}</span><span class="d">{esc(_short_summary(p.summary, 150))}</span></a></li>'
            for p in sibs)
        content = f'<ol class="chapters">{items}</ol>'
    elif section == "labs":
        groups = []
        for level, note in (("Intro", "First weeks of a course"), ("Core", "The heart of a first or second course"),
                            ("Advanced", "Later courses and specialist topics")):
            lp = [p for p in sibs if p.level == level]
            if not lp:
                continue
            cards = "".join(
                f'<li><a class="lab-card" href="{posixpath.relpath(p.out, "labs")}">'
                f'<span class="num">{esc(p.number)}</span><span class="t">{esc(p.short)}</span>'
                f'<span class="d">{esc(_short_summary(p.summary, 140))}</span>'
                f'<span class="ds">{"".join(f"<code>{esc(d)}</code>" for d in p.datasets[:3])}</span>'
                f'<span class="meta">{chips(p)}</span></a></li>'
                for p in lp)
            groups.append(f'<section class="level-group" id="{level.lower()}"><h2>{level}<small>{note}</small></h2>'
                          f'<ul class="lab-grid">{cards}</ul></section>')
        content = "".join(groups)
    else:
        jump = "".join(f'<a href="#{t["key"]}"><b>{t["letter"]}</b>{esc(t["name"])}</a>' for t in extra["tracks"])
        jump += '<a href="#reference"><b>★</b>Quick references</a>'
        filters = """<div class="filter" role="search">
  <label class="search"><span class="sr">Filter tutorials</span><input id="tut-filter" type="search" placeholder="Filter by task, test or dataset" autocomplete="off"></label>
  <div class="seg" role="group" aria-label="Level">
    <button type="button" data-level="" aria-pressed="true">All levels</button>
    <button type="button" data-level="intro" aria-pressed="false">Intro</button>
    <button type="button" data-level="core" aria-pressed="false">Core</button>
    <button type="button" data-level="advanced" aria-pressed="false">Advanced</button>
  </div>
  <p class="count" id="tut-count" aria-live="polite"></p>
</div>"""
        blocks = []
        for t in extra["tracks"] + [{"key": "reference", "letter": "★", "name": "Quick references",
                                     "blurb": "One-page sheets to keep open while you work."}]:
            tp = [p for p in sibs if p.group == t["key"]]
            if not tp:
                continue
            cards = "".join(
                f'<li class="tut" data-level="{esc(p.level.lower())}" data-text="{esc((p.short + " " + p.summary + " " + " ".join(p.datasets)).lower())}">'
                f'<a href="{posixpath.relpath(p.out, "tutorials")}"><span class="t">{esc(p.short)}</span>'
                f'<span class="d">{esc(_short_summary(p.summary, 130))}</span>'
                f'<span class="meta">{chips(p)}</span></a></li>'
                for p in tp)
            blocks.append(f'<section class="track" id="{t["key"]}"><h2><span class="letter">{esc(t["letter"])}</span>{esc(t["name"])}</h2>'
                          f'<p class="track-blurb">{esc(t["blurb"])}</p><ul class="tut-grid">{cards}</ul></section>')
        content = f'<nav class="track-jump" aria-label="Tracks">{jump}</nav>{filters}' + "".join(blocks) + \
                  '<p class="empty" id="tut-empty" hidden>No tutorial matches. Try a test name such as “t-test” or a dataset such as “mtcars”.</p>'
    body = f'<main id="main" class="section-page">{head}{content}</main>'
    return shell(depth=1, title=f"{info['name']} · Mishkah Stats Learn", section=section, body=body,
                 description=info["blurb"], active=section)


def render_home(pages: list[Page], extra: dict) -> str:
    def count(s): return sum(1 for p in pages if p.section == s)
    course = [p for p in pages if p.section == "course"]
    labs = [p for p in pages if p.section == "labs"]
    tut = [p for p in pages if p.section == "tutorials" and p.group != "reference"]
    ref = [p for p in pages if p.group == "reference"]

    spine = "".join(f'<li><span class="num">{esc(p.number)}</span>{esc(p.short)}</li>' for p in course[:7])
    lab_peek = "".join(
        f'<li><span class="num">{esc(p.number.replace("Lab ", ""))}</span>{esc(p.short)}'
        f'<code>{esc(p.datasets[0]) if p.datasets else ""}</code></li>'
        for p in [labs[i] for i in (0, 7, 13, 20) if i < len(labs)])
    tracks = "".join(f'<li><b>{t["letter"]}</b>{esc(t["name"])}</li>' for t in extra["tracks"])

    doors = f"""<div class="doors">
  <a class="door door-course" href="course/index.html">
    <span class="door-name">Course</span>
    <span class="door-line">{esc(SECTIONS["course"]["tagline"])}</span>
    <ol class="peek spine" aria-hidden="true">{spine}<li class="more">… {count("course") - 7} more chapters</li></ol>
    <span class="door-foot">{count("course")} chapters · start with the interface</span>
  </a>
  <a class="door door-labs" href="labs/index.html">
    <span class="door-name">Labs</span>
    <span class="door-line">{esc(SECTIONS["labs"]["tagline"])}</span>
    <ol class="peek labs-peek" aria-hidden="true">{lab_peek}</ol>
    <span class="door-foot">{count("labs")} labs · Intro, Core and Advanced</span>
  </a>
  <a class="door door-tutorials" href="tutorials/index.html">
    <span class="door-name">Tutorials</span>
    <span class="door-line">{esc(SECTIONS["tutorials"]["tagline"])}</span>
    <ul class="peek tracks-peek" aria-hidden="true">{tracks}</ul>
    <span class="door-foot">{len(tut)} tutorials in {len(extra["tracks"])} tracks · {len(ref)} quick references</span>
  </a>
</div>"""

    search = """<section class="find" aria-labelledby="find-h">
  <h2 id="find-h">Looking for something specific?</h2>
  <label class="search big"><span class="sr">Search all learning pages</span>
    <input id="learn-search" type="search" placeholder="Search every chapter, lab and tutorial, e.g. “Kaplan-Meier” or “missing values”" autocomplete="off"></label>
  <ol class="results" id="learn-results" aria-live="polite"></ol>
</section>"""

    paths = """<section class="paths" aria-labelledby="paths-h">
  <h2 id="paths-h">Where to start</h2>
  <div class="path-grid">
    <div><h3>New to the app</h3><p>Read <a href="course/01-introduction-and-interface.html">Introduction and the interface</a>, then try
      <a href="tutorials/first-steps/choose-and-open-dataset.html">Choose and open a dataset</a> and
      <a href="tutorials/descriptives/summary-statistics.html">Summary statistics in 60 seconds</a>.</p></div>
    <div><h3>Teaching a course</h3><p>Start with <a href="course/26-for-instructors.html">For instructors</a>, then pick labs by level from the
      <a href="labs/index.html">lab list</a>. Answers are folded away at the end of each lab.</p></div>
    <div><h3>Coming from other software</h3><p>Read <a href="course/23-migrating-from-spss-stata-sas-r.html">Coming from SPSS, Stata, R or SAS</a>
      and keep the <a href="tutorials/reference/which-analysis-decision-flow.html">Which analysis?</a> sheet open.</p></div>
  </div>
</section>"""

    body = f"""<main id="main" class="home">
<header class="home-hero">
  <h1>Learn statistics with Mishkah Stats</h1>
  <p class="lede">A course to read, labs to teach from and short tutorials to follow. Every example uses a dataset
    that comes with the app, so you can open it and get the same numbers.</p>
</header>
{doors}
{search}
{paths}
</main>"""
    return shell(depth=0, title="Learn · Mishkah Stats", section="", body=body,
                 description="Course, labs and tutorials for Mishkah Stats, the open statistics workbench.")


def search_index(pages: list[Page]) -> str:
    items = []
    for p in pages:
        items.append({
            "t": p.short if p.section != "course" else f"{p.number}. {p.short}",
            "s": _short_summary(p.summary, 160),
            "u": p.out,
            "k": SECTIONS[p.section]["name"] if p.group != "reference" else "Quick reference",
            "h": " ".join(t for _, _, t in p.headings),
            "d": " ".join(p.datasets),
        })
    return "window.LEARN_INDEX = " + json.dumps(items, ensure_ascii=False, separators=(",", ":")) + ";\n"


# --------------------------------------------------------------------------- build

def build() -> dict[str, bytes]:
    """Every output file, keyed by learn-relative path."""
    pages, extra = collect()
    by_src = {p.src: p for p in pages}
    for p in pages:
        build_page(p, by_src)
    files: dict[str, bytes] = {}
    for p in pages:
        files[p.out] = render_article(p, pages, extra).encode("utf-8")
    for s in SECTIONS:
        files[f"{s}/index.html"] = render_section_index(s, pages, extra).encode("utf-8")
    files["index.html"] = render_home(pages, extra).encode("utf-8")
    files["assets/search-index.js"] = search_index(pages).encode("utf-8")
    for name in ("learn.css", "learn.js"):
        files[f"assets/{name}"] = (ASSETS_SRC / name).read_bytes()
    files["assets/logo.svg"] = (WEBSITE / "logo.svg").read_bytes()
    for f in FONTS:
        files[f"assets/fonts/{f}"] = (WEBSITE / "fonts" / f).read_bytes()
    files["assets/fonts/LICENSE-source-sans-3.txt"] = (WEBSITE / "fonts" / "LICENSE-source-sans-3.txt").read_bytes()
    files["assets/fonts/LICENSE-source-serif-4.txt"] = (WEBSITE / "fonts" / "LICENSE-source-serif-4.txt").read_bytes()
    files["assets/fonts/LICENSE-source-code-pro.txt"] = (WEBSITE / "fonts" / "LICENSE-source-code-pro.txt").read_bytes()
    # normalise line endings so the check is stable across platforms
    return {k: (v.replace(b"\r\n", b"\n") if not k.endswith(".woff2") else v) for k, v in files.items()}


def seo_files(files: dict[str, bytes]) -> dict[str, bytes]:
    """sitemap.xml and robots.txt for the website root, at the address in index.html's canonical link."""
    site = re.search(r'<link rel="canonical" href="([^"]+/)">', _read(WEBSITE / "index.html")).group(1)
    paths = [""] + sorted("learn/" + k for k in files if k.endswith(".html"))
    urls = "".join(f"  <url><loc>{esc(site + p)}</loc></url>\n" for p in paths)
    return {
        "sitemap.xml": ('<?xml version="1.0" encoding="UTF-8"?>\n'
                        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                        f"{urls}</urlset>\n").encode("utf-8"),
        "robots.txt": f"User-agent: *\nAllow: /\n\nSitemap: {site}sitemap.xml\n".encode("utf-8"),
    }


def stale_seo_files(files: dict[str, bytes]) -> list[str]:
    return [name for name, data in seo_files(files).items()
            if not (WEBSITE / name).exists() or (WEBSITE / name).read_bytes().replace(b"\r\n", b"\n") != data]


def existing() -> dict[str, bytes]:
    if not OUT.exists():
        return {}
    return {p.relative_to(OUT).as_posix(): p.read_bytes().replace(b"\r\n", b"\n") if p.suffix != ".woff2" else p.read_bytes()
            for p in OUT.rglob("*") if p.is_file()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="fail if website/learn is out of date")
    args = ap.parse_args()
    files = build()
    if args.check:
        have = existing()
        stale = sorted(k for k in files if have.get(k) != files[k]) + stale_seo_files(files)
        extra_files = sorted(k for k in have if k not in files)
        if stale or extra_files:
            print("website/learn is out of date; run: python scripts/build_learn.py")
            for k in stale[:20]:
                print("  changed:", k)
            for k in extra_files[:20]:
                print("  not generated:", k)
            return 1
        print(f"website/learn is up to date ({len(files)} files)")
        return 0
    if OUT.exists():
        shutil.rmtree(OUT)
    for rel, data in files.items():
        dest = OUT / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    for name, data in seo_files(files).items():
        (WEBSITE / name).write_bytes(data)
    n_pages = sum(1 for k in files if k.endswith(".html"))
    print(f"wrote {len(files)} files ({n_pages} pages) to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
