"""The startup handshake the desktop shell reads from the engine's stdout."""

import subprocess
import sys
import urllib.request
from pathlib import Path

import pytest

from datasets import DatasetManager
from main import startup_error_message

ENGINE_DIR = Path(__file__).resolve().parent.parent


def _start(data_dir, *flags):
    return subprocess.Popen(
        [sys.executable, "main.py", "--data-dir", str(data_dir), *flags],
        cwd=ENGINE_DIR, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
    )


def _handshake(proc):
    """The first ENGINE_* line; browser-dev mode prints a note before it."""
    for line in proc.stdout:
        if line.startswith("ENGINE_"):
            return line.strip()
    return None


def test_port_is_announced_and_served_when_the_store_opens(tmp_path):
    proc = _start(tmp_path, "--auto-port")
    try:
        line = _handshake(proc)
        assert line.startswith("ENGINE_PORT=")
        port = line.removeprefix("ENGINE_PORT=")
        import time

        deadline = time.monotonic() + 60
        while True:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as res:
                    assert res.status == 200
                break
            except OSError:
                assert time.monotonic() < deadline, "engine never answered on its announced port"
                time.sleep(0.5)
    finally:
        proc.kill()
        proc.wait()
        proc.stdout.close()


def test_a_locked_store_reports_why_and_never_announces_a_port(tmp_path):
    holder = DatasetManager(data_dir=str(tmp_path))
    proc = _start(tmp_path, "--auto-port")
    try:
        output = proc.communicate(timeout=120)[0]
    finally:
        proc.kill()
        holder.conn.close()
    assert proc.returncode != 0
    assert "ENGINE_PORT" not in output
    error = next(l for l in output.splitlines() if l.startswith("ENGINE_ERROR="))
    assert "has your datasets open" in error and "Close it" in error


@pytest.mark.parametrize("text, expected", [
    ('IO Error: Cannot open file "x": used by another process.\n\nFile is already open in\npython.exe (PID 40880)',
     "engine (process 40880) has your datasets open"),
    ('IO Error: Could not set lock on file "x": Conflicting lock is held in /usr/bin/python (PID 7)',
     "engine (process 7) has your datasets open"),
    ('used by another process', "engine has your datasets open"),
    ("Serialization Error: bad file\nmore detail", "could not open your datasets: Serialization Error: bad file"),
    ("", "could not open your datasets: RuntimeError"),
])
def test_startup_error_messages_are_one_clear_line(text, expected):
    message = startup_error_message(RuntimeError(text))
    assert expected in message
    assert "\n" not in message
