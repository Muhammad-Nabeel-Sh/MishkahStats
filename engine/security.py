"""Request guard for the localhost engine API.

The engine listens on 127.0.0.1 and exposes endpoints that run arbitrary code
(scripts, R, SQL), so any web page open in a browser on the same machine must
not be able to reach it. Three checks run on every request:

1. **Bearer token.** The Tauri shell generates a random token per launch and
   passes it in ``MISHKAH_TOKEN``. When set, every request must carry
   ``Authorization: Bearer <token>``. The variable is removed from the process
   environment after it is read, so script/R child processes never inherit it.
2. **Origin allow-list.** Browsers attach ``Origin`` to cross-origin requests,
   including "simple" POSTs that skip the CORS preflight. A request with an
   ``Origin`` outside the allow-list is rejected before it reaches a route.
   Requests without ``Origin`` (CLI, curl, tests) are local processes and pass.
3. **Host check.** Only ``127.0.0.1`` / ``localhost`` hosts are accepted, which
   defeats DNS-rebinding attacks.

With no token configured (browser dev: ``python main.py`` + ``npm run dev``)
only checks 2 and 3 apply.
"""

from __future__ import annotations

import hmac
import os

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

TOKEN_ENV = "MISHKAH_TOKEN"
ORIGINS_ENV = "MISHKAH_ALLOWED_ORIGINS"
# Names used before the app was renamed (Statistics Desktop); still read.
OLD_TOKEN_ENV = "STATSDESKTOP_TOKEN"
OLD_ORIGINS_ENV = "STATSDESKTOP_ALLOWED_ORIGINS"

# Tauri webview origins (Windows/Android use http://tauri.localhost, macOS/Linux
# use tauri://localhost) and the Vite dev server.
DEFAULT_ORIGINS = (
    "tauri://localhost",
    "http://tauri.localhost",
    "https://tauri.localhost",
    "http://localhost:1420",
    "http://127.0.0.1:1420",
)

_ALLOWED_HOSTS = {"127.0.0.1", "localhost", "[::1]"}


def take_token() -> str | None:
    """Read the launch token and drop it from the environment."""
    token = os.environ.pop(TOKEN_ENV, None)
    old = os.environ.pop(OLD_TOKEN_ENV, None)
    token = token or old
    return token.strip() if token and token.strip() else None


def allowed_origins() -> list[str]:
    extra = [o.strip() for o in (os.environ.get(ORIGINS_ENV) or os.environ.get(OLD_ORIGINS_ENV, "")).split(",") if o.strip()]
    return [*DEFAULT_ORIGINS, *extra]


def _header(scope: Scope, name: bytes) -> str | None:
    for key, value in scope.get("headers") or ():
        if key == name:
            return value.decode("latin-1")
    return None


def _host_ok(host: str | None) -> bool:
    if not host:
        return False
    if host.startswith("["):
        name = host.split("]")[0] + "]"
    else:
        name = host.rsplit(":", 1)[0]
    return name.lower() in _ALLOWED_HOSTS


class EngineGuard:
    """ASGI middleware enforcing the token, Origin and Host checks."""

    def __init__(self, app: ASGIApp, token: str | None, origins: list[str]):
        self.app = app
        self.token = token
        self.origins = set(origins)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return

        if not _host_ok(_header(scope, b"host")):
            await JSONResponse({"detail": "Host not allowed"}, status_code=403)(scope, receive, send)
            return

        origin = _header(scope, b"origin")
        if origin is not None and origin not in self.origins:
            await JSONResponse({"detail": "Origin not allowed"}, status_code=403)(scope, receive, send)
            return

        # CORS preflights carry no credentials; CORSMiddleware (inside) answers them.
        if self.token and scope.get("method") != "OPTIONS":
            auth = _header(scope, b"authorization") or ""
            scheme, _, supplied = auth.partition(" ")
            if scheme.lower() != "bearer" or not hmac.compare_digest(supplied.strip(), self.token):
                await JSONResponse({"detail": "Missing or invalid engine token"}, status_code=401)(
                    scope, receive, send
                )
                return

        await self.app(scope, receive, send)
