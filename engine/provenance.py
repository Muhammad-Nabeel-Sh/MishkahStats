"""Software provenance attached to every analysis result.

A reviewer must be able to tell which implementation produced a number. Every
result from ``analyzer.analyze`` carries a ``provenance`` dict:

    {"app_version", "git_sha", "engine": "R" | "Python", "r_version",
     "r_library", "python_version", "python_packages", "fallback_reason",
     "test_id", "dataset_id", "dataset_version", "seed", "timestamp"}

``engine`` is decided by the runner. R-migrated tests mark which side actually
ran (see ``r_migration``) through the private ``_engine`` / ``_fallback_reason``
keys, which ``finalize`` folds into the provenance block.
"""

from __future__ import annotations

import json
import platform
import subprocess
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

APP_VERSION = "0.1.0"

ENGINE_DIR = Path(__file__).resolve().parent
_PY_PACKAGES = ("numpy", "scipy", "pandas", "statsmodels", "scikit-learn", "duckdb")


@lru_cache(maxsize=1)
def git_sha() -> str | None:
    """Source revision: build_info.json in an installed app, else git."""
    try:
        return json.loads((ENGINE_DIR / "build_info.json").read_text(encoding="utf-8-sig"))["git_sha"]
    except (OSError, ValueError, KeyError):
        pass
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ENGINE_DIR,
            capture_output=True, text=True, timeout=5,
        )
        return out.stdout.strip() or None if out.returncode == 0 else None
    except Exception:
        return None


@lru_cache(maxsize=1)
def python_packages() -> dict[str, str]:
    from importlib import metadata

    versions = {}
    for name in _PY_PACKAGES:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            continue
    return versions


@lru_cache(maxsize=1)
def r_version() -> str | None:
    import r_bridge

    return r_bridge.r_version()


@lru_cache(maxsize=1)
def r_library() -> str | None:
    """Identify the pinned R library (``engine/r/manifest.json``)."""
    try:
        manifest = json.loads((ENGINE_DIR / "r" / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    built = manifest.get("built")
    n = len(manifest.get("packages") or [])
    return f"{n} pinned packages" + (f" (built {built})" if built else "")


def build(
    *, engine: str, test_id: str, dataset_id: str | None,
    dataset_version=None, seed=None, fallback_reason: str | None = None,
) -> dict:
    prov = {
        "app_version": APP_VERSION,
        "git_sha": git_sha(),
        "engine": engine,
        "python_version": platform.python_version(),
        "python_packages": python_packages(),
        "test_id": test_id,
        "dataset_id": dataset_id,
        "dataset_version": dataset_version,
        "seed": seed,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    if engine == "R":
        prov["r_version"] = r_version()
        prov["r_library"] = r_library()
    if fallback_reason:
        prov["fallback_reason"] = fallback_reason
    return prov


def finalize(result: dict, entry: dict, *, test_id: str, dataset_id: str | None,
             dataset_version=None, params: dict | None = None) -> dict:
    """Attach ``provenance`` to ``result`` and surface any R→Python fallback."""
    from results import warning

    engine = result.pop("_engine", None) or ("R" if entry.get("kind") == "r" else "Python")
    reason = result.pop("_fallback_reason", None)
    seed = (params or {}).get("seed")
    try:
        seed = int(seed) if seed is not None and seed != "" else None
    except (TypeError, ValueError):
        seed = None
    result["provenance"] = build(
        engine=engine, test_id=test_id, dataset_id=dataset_id,
        dataset_version=dataset_version, seed=seed, fallback_reason=reason,
    )
    if reason and result.pop("_fallback_failed", False):
        result.setdefault("blocks", []).insert(0, warning(
            "**Computed with the Python implementation.** The R computation for this "
            f"analysis failed, so the app's Python fallback produced these results. "
            f"R error: {reason}"
        ))
    return result
