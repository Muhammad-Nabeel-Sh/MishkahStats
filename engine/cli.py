"""Headless runner — execute scripts / recipes / batches without the server.

Examples::

    python main.py --run-script analysis.py --dataset iris --out report.html
    python main.py --run-recipe recipe.json --out result.json
    python main.py --run-batch batch.json --out report.html --stop-on-error

This makes the app scriptable from cron / Task Scheduler / CI while reusing the
exact same runner and result contract as the UI.
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

import recipes


# ── HTML rendering (self-contained report) ──────────────────────────────────

_CSS = """
body{font-family:'Source Sans 3',system-ui,sans-serif;background:#0e1117;color:#fafafa;
     padding:28px;font-size:14px;line-height:1.5;max-width:1000px;margin:auto}
h1{font-size:22px}
h2{font-size:17px;margin:26px 0 6px;border-bottom:1px solid #2a2d38;padding-bottom:6px}
.muted{color:#a3a8b8;font-size:12px}
.sec{border-left:4px solid #4da3ff;background:rgba(77,163,255,.09);padding:12px 15px;
     border-radius:10px;margin:10px 0;white-space:pre-wrap}
.sec-teal{border-left-color:#21c354;background:rgba(33,195,84,.09)}
.sec-amber{border-left-color:#ffa421;background:rgba(255,164,33,.09)}
.sec-error{border-left-color:#ff4b4b;background:rgba(255,75,75,.09)}
table{border-collapse:collapse;margin:10px 0 18px}
th{text-align:left;border-bottom:2px solid #fafafa;padding:6px 14px 6px 0}
td{border-bottom:1px solid #3c3f4a;padding:6px 14px 6px 0}
pre{font-family:'Source Code Pro',monospace;font-size:12.5px;background:rgba(0,0,0,.3);
    padding:10px;border-radius:8px;white-space:pre-wrap}
img{max-width:100%;border-radius:6px;background:#fff}
.summary{background:rgba(38,39,48,.5);border:1px solid #2a2d38;border-radius:10px;padding:12px 16px}
.badge{display:inline-block;border-radius:12px;padding:2px 10px;font-size:12px;margin-right:8px}
.ok{background:rgba(33,195,84,.2);color:#8be0a8}
.bad{background:rgba(255,75,75,.2);color:#ffb4b4}
"""


def _fmt(value: Any, fmt: str | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        if fmt and fmt.endswith("f"):
            try:
                digits = int(fmt.split(".")[-1][:-1])
                return f"{value:.{digits}f}"
            except (ValueError, IndexError):
                pass
        return str(value)
    return str(value)


def blocks_to_html(blocks: list[dict], *, _state: dict | None = None) -> str:
    import plotly.graph_objects as go
    import plotly.io as pio

    state = _state if _state is not None else {"plotlyjs": False}
    parts: list[str] = []
    for b in blocks or []:
        kind = b.get("type")
        if kind in ("text", "info", "success", "warning", "error"):
            css = {
                "success": "sec-teal", "warning": "sec-amber", "error": "sec-error",
            }.get(kind, "")
            parts.append(f'<div class="sec {css}">{html.escape(str(b.get("content","")))}</div>')
        elif kind == "table":
            cols = b.get("columns") or []
            head = "".join(f"<th>{html.escape(str(c.get('name','')))}</th>" for c in cols)
            rows = []
            for row in b.get("data") or []:
                cells = "".join(
                    f"<td>{html.escape(_fmt(row[i] if i < len(row) else None, (cols[i] or {}).get('format')))}</td>"
                    for i in range(len(cols))
                )
                rows.append(f"<tr>{cells}</tr>")
            title = html.escape(str(b.get("title", "")))
            parts.append(f"<h2>{title}</h2><table><thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table>")
        elif kind == "image":
            src = f"data:{b.get('mime') or 'image/png'};base64,{b.get('base64','')}"
            parts.append(f'<h2>{html.escape(str(b.get("title","")))}</h2><img src="{src}" alt="">')
        elif kind == "figure":
            try:
                fig = go.Figure(b.get("plotly") or {})
                include = "cdn" if not state["plotlyjs"] else False
                state["plotlyjs"] = True
                parts.append(
                    f'<h2>{html.escape(str(b.get("title","")))}</h2>'
                    + pio.to_html(fig, full_html=False, include_plotlyjs=include)
                )
            except Exception:  # pragma: no cover — a bad figure must not kill the report
                parts.append(f'<h2>{html.escape(str(b.get("title","")))}</h2><p class="muted">(figure could not be rendered)</p>')
    return "".join(parts)


def render_html(payload: dict, title: str = "Statistics Desktop report") -> str:
    results = payload.get("results") or [payload]
    summary = payload.get("summary")
    state = {"plotlyjs": False}
    body: list[str] = [f"<h1>{html.escape(title)}</h1>"]
    if summary:
        body.append(
            '<div class="summary">'
            f'<span class="badge ok">{summary.get("ok",0)} ok</span>'
            f'<span class="badge bad">{summary.get("failed",0)} failed</span>'
            f'<span class="muted">{summary.get("ran",0)} of {summary.get("total",0)} run</span>'
            "</div>"
        )
    for env in results:
        head = env.get("title") or (env.get("recipe") or {}).get("title") or "Result"
        status = "ok" if env.get("ok") else "failed"
        body.append(f'<h2>{html.escape(str(head))} <span class="badge {"ok" if env.get("ok") else "bad"}">{status}</span></h2>')
        body.append(blocks_to_html(env.get("blocks") or [], _state=state))
        if env.get("stdout"):
            body.append(f"<h2>stdout</h2><pre>{html.escape(env['stdout'])}</pre>")
        if env.get("stderr"):
            body.append(f"<h2>stderr</h2><pre>{html.escape(env['stderr'])}</pre>")
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        f"<title>{html.escape(title)}</title><style>{_CSS}</style></head><body>"
        + "".join(body)
        + "</body></html>"
    )


# ── headless entrypoint ─────────────────────────────────────────────────────

def _read_json(path: str):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def run_headless(args) -> int:
    """Execute the CLI request described by ``args``; returns an exit code."""
    from datasets import DatasetManager

    manager = DatasetManager(data_dir=args.data_dir, legacy_dir=args.legacy_dir)
    try:
        if args.run_script:
            source = Path(args.run_script).read_text(encoding="utf-8")
            batch = [{
                "kind": "script",
                "title": Path(args.run_script).stem,
                "language": args.language,
                "source": source,
                "dataset_id": args.dataset,
            }]
        elif args.run_recipe:
            data = _read_json(args.run_recipe)
            batch = data if isinstance(data, list) else [data]
        else:
            data = _read_json(args.run_batch)
            batch = data.get("recipes") if isinstance(data, dict) else data

        payload = recipes.run_batch(
            batch or [],
            manager,
            stop_on_error=args.stop_on_error,
            timeout=args.timeout,
            record=not args.no_record,
        )

        out = args.out
        if out and out.lower().endswith(".html"):
            Path(out).write_text(render_html(payload), encoding="utf-8")
        else:
            text = json.dumps(payload, indent=2, default=str)
            if out:
                Path(out).write_text(text, encoding="utf-8")
            else:
                print(text)

        summary = payload["summary"]
        return 0 if summary["failed"] == 0 and summary["ran"] == summary["total"] else 1
    finally:
        manager.conn.close()
