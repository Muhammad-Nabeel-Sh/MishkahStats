"""Interval-based in-app scheduler for pipelines and recipes.

A daemon thread wakes on a fixed tick, finds enabled schedules whose interval
has elapsed since their last run, and executes them (a saved pipeline, or an
inline recipe/batch). Each run is logged and the schedule's ``last_run_ts`` /
``last_status`` are updated. This gives unattended automation without an
external cron while the app is open.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta
from typing import Any

import pipelines
import recipes

TICK_SECONDS = 30
_MAX_STORED_RESULT = 1_500_000  # bytes of JSON kept per schedule


def _compact_result(payload: dict, limit: int = _MAX_STORED_RESULT) -> str:
    """Serialize a run payload for storage, dropping heavy blocks if huge.

    Figures/images can be large; if the JSON exceeds ``limit`` they are replaced
    by a short note so the schedule row stays bounded (tables/text remain).
    """
    encoded = json.dumps(payload, default=str)
    if len(encoded) <= limit:
        return encoded
    trimmed: dict[str, Any] = {"summary": payload.get("summary"), "results": []}
    for result in payload.get("results", []):
        blocks = []
        for block in result.get("blocks", []):
            if block.get("type") in ("image", "figure"):
                blocks.append({"type": "text",
                               "content": f"[{block.get('type')} omitted from stored output]"})
            else:
                blocks.append(block)
        trimmed["results"].append({
            **{k: result.get(k) for k in ("ok", "recipe", "steps", "stdout", "stderr", "error")},
            "blocks": blocks,
        })
    return json.dumps(trimmed, default=str)


class Scheduler:
    def __init__(self, datasets: Any, tick_seconds: int = TICK_SECONDS):
        self.datasets = datasets
        self.tick_seconds = max(5, int(tick_seconds))
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        # Serialize schedule runs so a slow pipeline cannot overlap itself.
        self._lock = threading.Lock()

    # ── lifecycle ────────────────────────────────────────────────────────
    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._loop, name="statsdesk-scheduler", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def _loop(self) -> None:
        while not self._stop.wait(self.tick_seconds):
            try:
                self.tick()
            except Exception:  # pragma: no cover — the loop must never die
                pass

    # ── scheduling ───────────────────────────────────────────────────────
    @staticmethod
    def _due(sched: dict, now: datetime) -> bool:
        last = sched.get("last_run_ts")
        interval = max(1, int(sched.get("interval_minutes") or 60))
        if not last:
            return True
        try:
            dt = datetime.fromisoformat(str(last))
        except ValueError:
            return True
        return now - dt >= timedelta(minutes=interval)

    def tick(self, now: datetime | None = None) -> list[str]:
        """Run every due schedule; returns the ids that ran."""
        now = now or datetime.now()
        ran: list[str] = []
        for sched in self.datasets.list_schedules(enabled_only=True):
            if self._due(sched, now):
                self.run_schedule(sched)
                ran.append(sched["id"])
        return ran

    def run_schedule(self, sched: dict) -> str:
        """Execute one schedule, update its bookkeeping, return the status."""
        with self._lock:
            status = "done"
            result_json: str | None = None
            try:
                payload = self.run_payload(sched)
                result_json = _compact_result(payload)
                if payload["summary"].get("failed", 0) > 0:
                    status = "error"
            except Exception as exc:  # noqa: BLE001 — record and keep going
                status = f"error: {exc}"[:300]
            try:
                self.datasets.mark_schedule_run(sched["id"], status, result_json)
                self.datasets.log_run(
                    kind="schedule",
                    ref=sched["id"],
                    title=sched.get("name") or "Schedule",
                    status="done" if status == "done" else "error",
                )
            except Exception:  # pragma: no cover
                pass
            return status

    def run_payload(self, sched: dict) -> dict:
        """Resolve a schedule to its result payload (pipeline or recipe batch)."""
        if sched.get("kind") == "pipeline":
            pipe = self.datasets.get_pipeline(sched.get("ref_id") or "")
            if pipe is None:
                raise KeyError(f"Unknown pipeline: {sched.get('ref_id')}")
            return pipelines.run_pipeline(pipe, self.datasets)
        payload = sched.get("payload") or {}
        if isinstance(payload, dict) and "recipes" in payload:
            batch = payload.get("recipes") or []
        else:
            batch = [payload] if payload else []
        return recipes.run_batch(batch, self.datasets)
