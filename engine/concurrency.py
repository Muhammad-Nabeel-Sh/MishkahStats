"""Shared concurrency guard for long-running work.

Scripts, pipelines, and analysis jobs all spawn subprocesses / heavy compute;
bounding them together keeps the engine responsive and prevents a queue of
child processes.
"""

from __future__ import annotations

import threading

MAX_IN_FLIGHT = 2

SLOTS = threading.Semaphore(MAX_IN_FLIGHT)
