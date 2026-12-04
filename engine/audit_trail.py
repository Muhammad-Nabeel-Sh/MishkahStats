"""An append-only, hash-chained audit trail of analyses and data changes.

Every data operation (import, edit, transform) and every analysis run is
recorded with its time, the operating-system user, what was done and a SHA-256
hash that covers the entry and the previous entry's hash. Changing or deleting
any past entry breaks the chain from that point, which ``verify`` reports.

Signatures record who approved or reviewed a result, the meaning of the
signature and when, inside the same chain (the "signature manifestation" of
21 CFR 11.50). The app does not itself verify identity with credentials (11.200):
a regulated deployment must run it under individual operating-system accounts
and procedural controls; the qualification report says so.
"""

from __future__ import annotations

import getpass
import hashlib
import json
import threading
from datetime import datetime, timezone
from typing import Any

GENESIS = "0" * 64
_LOCK = threading.Lock()  # analyses run concurrently; the chain must stay linear


def _user() -> str:
    try:
        return getpass.getuser()
    except Exception:  # pragma: no cover - no login name available
        return "unknown"


def ensure_table(conn) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            seq BIGINT PRIMARY KEY, ts VARCHAR, user_name VARCHAR, action VARCHAR, ref VARCHAR,
            dataset_id VARCHAR, details VARCHAR, prev_hash VARCHAR, hash VARCHAR)""")


def _digest(seq: int, ts: str, user: str, action: str, ref: str, dataset_id: str, details: str, prev: str) -> str:
    payload = json.dumps([seq, ts, user, action, ref, dataset_id, details, prev], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def append(conn, action: str, ref: str = "", dataset_id: str | None = None, details: Any = None,
           user: str | None = None) -> dict:
    with _LOCK:
        return _append(conn, action, ref, dataset_id, details, user)


def _append(conn, action, ref, dataset_id, details, user) -> dict:
    ensure_table(conn)
    last = conn.execute("SELECT seq, hash FROM audit_log ORDER BY seq DESC LIMIT 1").fetchone()
    seq = (last[0] + 1) if last else 1
    prev = last[1] if last else GENESIS
    ts = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    who = user or _user()
    det = json.dumps(details, default=str, sort_keys=True, ensure_ascii=False) if details is not None else ""
    h = _digest(seq, ts, who, action, ref or "", dataset_id or "", det, prev)
    conn.execute("INSERT INTO audit_log VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                 [seq, ts, who, action, ref or "", dataset_id or "", det, prev, h])
    return {"seq": seq, "ts": ts, "user": who, "hash": h}


def entries(conn, limit: int = 500) -> list[dict]:
    ensure_table(conn)
    rows = conn.execute("SELECT seq, ts, user_name, action, ref, dataset_id, details, prev_hash, hash FROM audit_log "
                        "ORDER BY seq DESC LIMIT ?", [limit]).fetchall()
    keys = ["seq", "ts", "user", "action", "ref", "dataset_id", "details", "prev_hash", "hash"]
    return [dict(zip(keys, r)) for r in rows]


def verify(conn) -> dict:
    """Recompute the chain; the first entry that does not match is where tampering starts."""
    ensure_table(conn)
    prev = GENESIS
    n = 0
    for seq, ts, user, action, ref, ds, det, prev_hash, h in conn.execute(
            "SELECT seq, ts, user_name, action, ref, dataset_id, details, prev_hash, hash FROM audit_log ORDER BY seq"
    ).fetchall():
        n += 1
        if seq != n or prev_hash != prev or _digest(seq, ts, user, action, ref, ds, det, prev_hash) != h:
            return {"intact": False, "entries": n - 1, "broken_at": seq}
        prev = h
    return {"intact": True, "entries": n, "broken_at": None, "head": prev}


def sign(conn, ref: str, signer: str, meaning: str, comment: str = "") -> dict:
    if meaning not in ("authored", "reviewed", "approved"):
        raise ValueError("the meaning of a signature is authored, reviewed or approved")
    if not signer.strip():
        raise ValueError("give the signer's full name")
    return append(conn, "signature", ref, None, {"signer": signer.strip(), "meaning": meaning, "comment": comment,
                                                 "account": _user()})
