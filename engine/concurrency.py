"""Shared concurrency guards for long-running work.

``SLOTS`` bounds scripts and pipelines, which spawn subprocesses / heavy
compute, so the engine stays responsive and child processes do not pile up.

``DATA_RW`` lets analyses run concurrently while dataset-changing steps run
alone: analyses only read datasets and take it shared; data-preparation
steps take it exclusively, so no analysis ever reads a half-applied change.
"""

from __future__ import annotations

import threading
from contextlib import contextmanager
from typing import Iterator

MAX_IN_FLIGHT = 2

SLOTS = threading.Semaphore(MAX_IN_FLIGHT)


class ReadWriteLock:
    """Many readers or one writer; a waiting writer blocks new readers."""

    def __init__(self) -> None:
        self._cond = threading.Condition(threading.Lock())
        self._readers = 0
        self._writer = False
        self._writers_waiting = 0

    @contextmanager
    def read(self) -> Iterator[None]:
        with self._cond:
            while self._writer or self._writers_waiting:
                self._cond.wait()
            self._readers += 1
        try:
            yield
        finally:
            with self._cond:
                self._readers -= 1
                if self._readers == 0:
                    self._cond.notify_all()

    @contextmanager
    def write(self) -> Iterator[None]:
        with self._cond:
            self._writers_waiting += 1
            try:
                while self._writer or self._readers:
                    self._cond.wait()
            finally:
                self._writers_waiting -= 1
            self._writer = True
        try:
            yield
        finally:
            with self._cond:
                self._writer = False
                self._cond.notify_all()


DATA_RW = ReadWriteLock()
