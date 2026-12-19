"""A small Markdown-to-HTML converter for the Learn portal (scripts/build_learn.py).

It covers the Markdown the learning materials use and nothing more: ATX headings, paragraphs,
emphasis, inline code, links, fenced code (also inside list items), block quotes, ordered and
unordered lists (nested, with continuation lines), pipe tables and rules. Raw HTML is not
supported: every `<` in the text is escaped, so `<dataset>` placeholders show as written.

Link targets go through a caller-supplied `rewrite(href) -> href`, so links between Markdown
files can become links between the generated pages.
"""
from __future__ import annotations

import html
import re
from typing import Callable

LIST_RE = re.compile(r"^( *)([-*+]|\d+[.)])( +|$)")
FENCE_RE = re.compile(r"^( *)(```+|~~~+)\s*([\w+-]*)\s*$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
HR_RE = re.compile(r"^ {0,3}([-*_])( *\1){2,}\s*$")
TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")


def slugify(text: str, used: dict[str, int] | None = None) -> str:
    """Heading anchor in the style MkDocs uses: lower case, punctuation dropped, spaces to -."""
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text).lower()
    text = re.sub(r"[^\w\s-]", "", text)
    slug = re.sub(r"[\s]+", "-", text.strip()) or "section"
    if used is not None:
        n = used.get(slug, 0)
        used[slug] = n + 1
        if n:
            slug = f"{slug}_{n}"
    return slug


class Renderer:
    def __init__(self, rewrite: Callable[[str], str] | None = None):
        self.rewrite = rewrite or (lambda h: h)
        self.headings: list[tuple[int, str, str]] = []  # (level, id, text)
        self._used: dict[str, int] = {}

    # ---------------------------------------------------------------- inline
    def inline(self, text: str) -> str:
        out: list[str] = []
        pos = 0
        for m in re.finditer(r"(`+)(.+?)\1", text):
            out.append(self._inline_text(text[pos:m.start()]))
            out.append(f"<code>{html.escape(m.group(2).strip(), quote=False)}</code>")
            pos = m.end()
        out.append(self._inline_text(text[pos:]))
        return "".join(out)

    def _inline_text(self, text: str) -> str:
        if not text:
            return ""
        links: list[str] = []

        def link(m: re.Match) -> str:
            label, href = m.group(1), m.group(2).strip()
            title = ""
            tm = re.match(r'^(\S+)\s+"(.*)"$', href)
            if tm:
                href, title = tm.group(1), tm.group(2)
            target = self.rewrite(href)
            ext = target.startswith(("http://", "https://"))
            attrs = f' href="{html.escape(target)}"'
            if title:
                attrs += f' title="{html.escape(title)}"'
            if ext:
                attrs += ' rel="noopener" class="ext"'
            links.append(f"<a{attrs}>{self._emphasis(html.escape(label, quote=False))}</a>")
            return f"\x00{len(links) - 1}\x00"

        text = re.sub(r"\[([^\]]+)\]\(([^)\s]+(?:\s+\"[^\"]*\")?)\)", link, text)
        text = self._emphasis(html.escape(text, quote=False))
        text = re.sub(r"(?<![\"'=/])(https?://[^\s<)]+[^\s<).,;:])",
                      lambda m: f'<a href="{m.group(1)}" rel="noopener" class="ext">{m.group(1)}</a>', text)
        return re.sub(r"\x00(\d+)\x00", lambda m: links[int(m.group(1))], text)

    @staticmethod
    def _emphasis(text: str) -> str:
        text = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", text)
        text = re.sub(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])", r"<em>\1</em>", text)
        text = re.sub(r"(?<![\w_])_(?=[^\s_])(.+?)(?<=[^\s_])_(?![\w_])", r"<em>\1</em>", text)
        return text

    # ---------------------------------------------------------------- blocks
    def render(self, text: str) -> str:
        lines = text.replace("\r\n", "\n").replace("\t", "    ").split("\n")
        return self.blocks(lines)

    def blocks(self, lines: list[str]) -> str:
        out: list[str] = []
        i, n = 0, len(lines)
        while i < n:
            line = lines[i]
            if not line.strip():
                i += 1
                continue
            m = FENCE_RE.match(line)
            if m:
                indent, fence, lang = len(m.group(1)), m.group(2), m.group(3)
                j = i + 1
                body: list[str] = []
                while j < n and not re.match(rf"^ *{re.escape(fence[0])}{{{len(fence)},}}\s*$", lines[j]):
                    body.append(lines[j][indent:] if lines[j][:indent].strip() == "" else lines[j].lstrip())
                    j += 1
                cls = f' class="language-{lang}"' if lang else ""
                code = html.escape("\n".join(body), quote=False)
                label = f'<span class="code-lang">{html.escape(lang)}</span>' if lang else ""
                out.append(f'<div class="code">{label}<pre><code{cls}>{code}</code></pre></div>')
                i = j + 1
                continue
            m = HEADING_RE.match(line)
            if m:
                level, raw = len(m.group(1)), m.group(2)
                inner = self.inline(raw)
                hid = slugify(inner, self._used)
                self.headings.append((level, hid, re.sub(r"<[^>]+>", "", inner)))
                out.append(f'<h{level} id="{hid}">{inner}</h{level}>')
                i += 1
                continue
            if HR_RE.match(line):
                out.append("<hr>")
                i += 1
                continue
            if line.lstrip().startswith(">"):
                j = i
                quoted: list[str] = []
                while j < n and lines[j].strip() and lines[j].lstrip().startswith(">"):
                    quoted.append(re.sub(r"^\s*> ?", "", lines[j]))
                    j += 1
                out.append(f"<blockquote>{self.blocks(quoted)}</blockquote>")
                i = j
                continue
            if "|" in line and i + 1 < n and TABLE_SEP_RE.match(lines[i + 1]) and "-" in lines[i + 1]:
                j = i + 2
                rows = [line]
                aligns = self._aligns(lines[i + 1])
                while j < n and lines[j].strip() and "|" in lines[j]:
                    rows.append(lines[j])
                    j += 1
                out.append(self._table(rows, aligns))
                i = j
                continue
            m = LIST_RE.match(line)
            if m:
                html_list, i = self._list(lines, i)
                out.append(html_list)
                continue
            # paragraph
            j = i
            para: list[str] = []
            while j < n and lines[j].strip():
                if j > i and (FENCE_RE.match(lines[j]) or HEADING_RE.match(lines[j])
                              or lines[j].lstrip().startswith(">") or HR_RE.match(lines[j])
                              or LIST_RE.match(lines[j])):
                    break
                para.append(lines[j].strip())
                j += 1
            out.append(f"<p>{self.inline(' '.join(para))}</p>")
            i = j
        return "\n".join(out)

    @staticmethod
    def _cells(row: str) -> list[str]:
        row = row.strip()
        if row.startswith("|"):
            row = row[1:]
        if row.endswith("|") and not row.endswith("\\|"):
            row = row[:-1]
        cells, cur, code = [], "", False
        k = 0
        while k < len(row):
            ch = row[k]
            if ch == "\\" and k + 1 < len(row) and row[k + 1] == "|":
                cur += "|"
                k += 2
                continue
            if ch == "`":
                code = not code
            if ch == "|" and not code:
                cells.append(cur.strip())
                cur = ""
            else:
                cur += ch
            k += 1
        cells.append(cur.strip())
        return cells

    def _aligns(self, sep: str) -> list[str]:
        out = []
        for c in self._cells(sep):
            left, right = c.startswith(":"), c.endswith(":")
            out.append("center" if left and right else "right" if right else "")
        return out

    def _table(self, rows: list[str], aligns: list[str]) -> str:
        def cell(tag: str, text: str, k: int) -> str:
            a = aligns[k] if k < len(aligns) else ""
            style = f' style="text-align:{a}"' if a else ""
            return f"<{tag}{style}>{self.inline(text)}</{tag}>"

        head = "".join(cell("th", c, k) for k, c in enumerate(self._cells(rows[0])))
        body = "".join(
            "<tr>" + "".join(cell("td", c, k) for k, c in enumerate(self._cells(r))) + "</tr>"
            for r in rows[1:]
        )
        return f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

    def _list(self, lines: list[str], i: int) -> tuple[str, int]:
        first = LIST_RE.match(lines[i])
        base = len(first.group(1))
        ordered = first.group(2)[0].isdigit()
        start = int(re.match(r"\d+", first.group(2)).group(0)) if ordered else 1
        items: list[list[str]] = []
        loose = False
        n = len(lines)
        while i < n:
            m = LIST_RE.match(lines[i])
            if not m or len(m.group(1)) != base or m.group(2)[0].isdigit() != ordered:
                break
            content_indent = len(m.group(1)) + len(m.group(2)) + max(1, len(m.group(3)))
            item = [lines[i][content_indent:] if m.group(3) else ""]
            dedent = content_indent
            i += 1
            in_fence = False
            while i < n:
                line = lines[i]
                if FENCE_RE.match(line) and (len(line) - len(line.lstrip())) >= base + 1:
                    in_fence = not in_fence
                if in_fence:
                    item.append(line[dedent:] if line[:dedent].strip() == "" else line.lstrip())
                    i += 1
                    continue
                if not line.strip():
                    # blank: the item goes on only if the next non-blank line is indented under it
                    k = i
                    while k < n and not lines[k].strip():
                        k += 1
                    if k < n and len(lines[k]) - len(lines[k].lstrip()) >= min(dedent, content_indent):
                        if LIST_RE.match(lines[k]) is None or len(LIST_RE.match(lines[k]).group(1)) > base:
                            loose = loose or not LIST_RE.match(lines[k])
                            item.extend([""] * (k - i))
                            i = k
                            continue
                    break
                indent = len(line) - len(line.lstrip())
                lm = LIST_RE.match(line)
                if lm and len(lm.group(1)) <= base:
                    break
                if indent >= dedent or (lm and len(lm.group(1)) > base):
                    if indent < dedent:
                        dedent = indent  # a nested list indented less than the item's text
                    item.append(line[dedent:])
                    i += 1
                    continue
                if HEADING_RE.match(line) or FENCE_RE.match(line) or line.lstrip().startswith(">"):
                    break
                item.append(line.strip())  # lazy continuation
                i += 1
            items.append(item)
            # a blank line before the next item of this list makes the list loose
            k = i
            while k < n and not lines[k].strip():
                k += 1
            nxt = LIST_RE.match(lines[k]) if k < n else None
            if nxt and len(nxt.group(1)) == base and nxt.group(2)[0].isdigit() == ordered:
                if k > i:
                    loose = True
                i = k
        tag = "ol" if ordered else "ul"
        start_attr = f' start="{start}"' if ordered and start != 1 else ""
        parts = []
        for item in items:
            inner = self.blocks(item)
            if not loose and inner.startswith("<p>"):
                # a tight item: unwrap its first paragraph
                end = inner.find("</p>")
                inner = inner[3:end] + inner[end + 4:]
            parts.append(f"<li>{inner}</li>")
        return f"<{tag}{start_attr}>" + "".join(parts) + f"</{tag}>", i


def render(text: str, rewrite: Callable[[str], str] | None = None) -> tuple[str, list[tuple[int, str, str]]]:
    r = Renderer(rewrite)
    body = r.render(text)
    return body, r.headings
