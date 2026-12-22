"""Receives the website's hero snapshots from scripts/capture_hero.js.

    python scripts/capture_hero_receiver.py [folder]     (default: website/hero)

Listens on this computer only. It writes just the files the hero uses
(<page>.html and app.css); stop it with Ctrl+C when the snapshots are done.
"""

import re
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "website" / "hero"


class Handler(BaseHTTPRequestHandler):
    def _reply(self, code, body=b"", kind="text/plain"):
        self.send_response(code)
        self.send_header("Access-Control-Allow-Origin", "http://localhost:1420")
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.split("?")[0] != "/capture_hero.js":
            return self._reply(404)
        self._reply(200, Path(__file__).with_name("capture_hero.js").read_bytes(), "text/javascript")

    def do_POST(self):
        name = self.path.lstrip("/")
        if self.headers.get("Origin") != "http://localhost:1420" or not re.fullmatch(r"[a-z]+\.html|app\.css", name):
            return self._reply(403)
        body = self.rfile.read(int(self.headers["Content-Length"]))
        (OUT / name).write_bytes(body)
        self._reply(200, f"{name}: {len(body)} bytes".encode())


if __name__ == "__main__":
    print(f"writing to {OUT}")
    HTTPServer(("127.0.0.1", 4177), Handler).serve_forever()
