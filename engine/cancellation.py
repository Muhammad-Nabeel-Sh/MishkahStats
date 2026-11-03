"""Cooperative cancellation for analysis jobs.

A job runs with a ``CancelToken`` bound to its thread (``bound(token)``).
Cancelling the token

* makes ``check()`` raise ``JobCancelled`` at the next check point, and
* runs the callbacks registered with ``on_cancel()``, e.g. killing the R
  process currently computing for the job, so a long R call stops at once.

``JobCancelled`` derives from ``BaseException`` on purpose: the engine's many
``except Exception`` handlers (including the R -> Python fallback) must not
swallow a cancellation and carry on computing.

Without a bound token (synchronous requests, scripts, tests) every function
here is a no-op.
"""

from __future__ import annotations

import contextvars
import threading
from contextlib import contextmanager
from typing import Callable, Iterable, Iterator, TypeVar

T = TypeVar("T")


class JobCancelled(BaseException):
    """The analysis was cancelled by the user."""


class CancelToken:
    def __init__(self) -> None:
        self._event = threading.Event()
        self._lock = threading.Lock()
        self._callbacks: list[Callable[[], None]] = []

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def cancel(self) -> None:
        with self._lock:
            if self._event.is_set():
                return
            self._event.set()
            callbacks = list(self._callbacks)
        for callback in callbacks:
            try:
                callback()
            except Exception:  # a failing cleanup must not stop the others
                pass

    def check(self) -> None:
        if self._event.is_set():
            raise JobCancelled()

    @contextmanager
    def on_cancel(self, callback: Callable[[], None]) -> Iterator[None]:
        """Run ``callback`` if the token is cancelled while inside the block."""
        with self._lock:
            already = self._event.is_set()
            if not already:
                self._callbacks.append(callback)
        if already:
            raise JobCancelled()
        try:
            yield
        finally:
            with self._lock:
                if callback in self._callbacks:
                    self._callbacks.remove(callback)


_current: contextvars.ContextVar[CancelToken | None] = contextvars.ContextVar(
    "statsdesktop_cancel_token", default=None)


def current() -> CancelToken | None:
    return _current.get()


@contextmanager
def bound(token: CancelToken) -> Iterator[CancelToken]:
    """Bind ``token`` to the current thread for the duration of the block."""
    reset = _current.set(token)
    try:
        yield token
    finally:
        _current.reset(reset)


@contextmanager
def shielded() -> Iterator[None]:
    """Run the block uninterruptibly (no token): for work that must not stop
    half-way, such as a data-preparation step changing a dataset."""
    reset = _current.set(None)
    try:
        yield
    finally:
        _current.reset(reset)


def check() -> None:
    """Raise ``JobCancelled`` if the current job was cancelled (no-op otherwise)."""
    token = _current.get()
    if token is not None:
        token.check()


def checked(iterable: Iterable[T], every: int = 25) -> Iterator[T]:
    """Iterate, raising ``JobCancelled`` (checked every ``every`` items) once the
    current job is cancelled. For long resampling / simulation loops."""
    token = _current.get()
    if token is None:
        yield from iterable
        return
    for i, item in enumerate(iterable):
        if i % every == 0:
            token.check()
        yield item


def cancelled() -> bool:
    token = _current.get()
    return token is not None and token.cancelled


@contextmanager
def on_cancel(callback: Callable[[], None]) -> Iterator[None]:
    """Register ``callback`` with the current job's token (no-op without one)."""
    token = _current.get()
    if token is None:
        yield
        return
    with token.on_cancel(callback):
        yield
