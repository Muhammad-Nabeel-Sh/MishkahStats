"""statsdesk — the Python scripting SDK injected into user scripts.

A user script runs inside an isolated child process (``script_runner`` +
``scripting/bootstrap``). The bootstrap imports this module and copies its
public names into the script's global namespace, so a script can simply write::

    data                                  # active dataset as a pandas DataFrame
    print(data.head())
    table(data.describe(), title="Summary")
    figure(px.scatter(data, x="age", y="score"), title="Age vs score")
    save_dataset("clean", data.dropna())

Blocks are appended to module-level lists and serialized by the bootstrap into
the same result-block contract the rest of the app uses (``engine/results.py``),
so script output renders through the ordinary OutputPage renderers.

The SDK deliberately exposes ``analyze()`` and ``r_call()`` so a script can
reuse every registered analysis and R action instead of re-implementing
statistics. ``sql()`` gives ad-hoc DuckDB queries over the loaded datasets.
"""

from __future__ import annotations

import base64
import io
import os
import re
import sys
from typing import Any

__all__ = [
    "data",
    "datasets",
    "params",
    "dataset_name",
    "case_settings",
    "text",
    "info",
    "success",
    "warning",
    "error",
    "table",
    "figure",
    "step",
    "show",
    "analyze",
    "sql",
    "r_call",
    "save_dataset",
    "session",
]

# ── module state (populated by configure()) ────────────────────────────────

data: Any = None
datasets: dict[str, Any] = {}
params: dict[str, Any] = {}
dataset_name: str | None = None
save_dir: str | None = None
# The active dataset's Select Cases, Weight Cases, Split File and imputation settings, with
# ``selected`` (Select Cases' row mask, or None). ``data`` holds every row; ``analyze()`` on it
# applies these settings as the app does.
case_settings: dict[str, Any] = {}

_blocks: list[dict] = []
_steps: list[dict] = []
_saved: list[dict] = []
_emitted_figs: set[int] = set()
_script_ns: dict | None = None
_configured = False


def reset() -> None:
    """Clear all collected output (called once per run)."""
    global data, datasets, params, dataset_name, save_dir, case_settings, _script_ns, _configured
    data = None
    datasets = {}
    params = {}
    dataset_name = None
    case_settings = {}
    save_dir = None
    _script_ns = None
    _configured = False
    _blocks.clear()
    _steps.clear()
    _saved.clear()
    _emitted_figs.clear()


def configure(
    *,
    dataset_name: str | None = None,
    data: Any = None,
    datasets: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
    save_dir: str | None = None,
    case_settings: dict[str, Any] | None = None,
) -> None:
    """Bind the run's inputs. Called by the bootstrap before executing code."""
    global _configured
    globals()["case_settings"] = dict(case_settings or {})
    globals()["dataset_name"] = dataset_name
    globals()["data"] = data
    globals()["datasets"] = dict(datasets or {})
    globals()["params"] = dict(params or {})
    globals()["save_dir"] = save_dir
    _configured = True


# ── internal helpers ────────────────────────────────────────────────────────

def _sanitize(value: Any) -> Any:
    """NaN/Inf -> None, numpy scalars -> Python scalars (recursively)."""
    import math

    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    try:
        import numpy as np

        if isinstance(value, np.ndarray):
            return [_sanitize(v) for v in value.tolist()]
        if isinstance(value, np.generic):
            return _sanitize(value.item())
    except ImportError:  # pragma: no cover
        pass
    if isinstance(value, dict):
        return {k: _sanitize(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize(v) for v in value]
    return value


def _active_data() -> Any:
    """The current value of ``data`` in the running script (may be rebound)."""
    if _script_ns is not None and "data" in _script_ns:
        candidate = _script_ns["data"]
        if candidate is not None:
            return candidate
    return data


def _is_nan(value: Any) -> bool:
    try:
        import math

        return isinstance(value, float) and math.isnan(value)
    except Exception:  # pragma: no cover
        return False


_P_LIKE = re.compile(r"^(p|p[_\-\s]?value|sig\.?|significance|asymp\.?\s*sig\.?)$", re.I)


def _col_spec(name: str, values: list[Any]) -> dict:
    import numbers

    nonnull = [v for v in values if v is not None and not _is_nan(v)]
    if not nonnull:
        return {"name": str(name), "type": "str"}
    is_bool = all(isinstance(v, bool) for v in nonnull)
    is_int = all(isinstance(v, numbers.Integral) and not isinstance(v, bool) for v in nonnull)
    is_num = all(isinstance(v, numbers.Real) and not isinstance(v, bool) for v in nonnull)
    if is_bool:
        return {"name": str(name), "type": "str"}
    if is_int:
        return {"name": str(name), "type": "int"}
    if is_num:
        fmt = ".4f" if _P_LIKE.match(str(name).strip()) else ".3f"
        return {"name": str(name), "type": "float", "format": fmt}
    return {"name": str(name), "type": "str"}


def _normalize_table(obj: Any, columns: list[str] | None):
    """Return (column_names, rows) or None when the object is not tabular."""
    import pandas as pd

    if isinstance(obj, pd.DataFrame):
        cols = [str(c) for c in obj.columns]
        # Build rows column-wise so each column keeps its own dtype (a mixed
        # frame's .values would upcast an int column to float).
        series = [obj[c].tolist() for c in obj.columns]
        rows = [list(r) for r in zip(*series)] if series else []
        return cols, rows
    if isinstance(obj, pd.Series):
        return [str(obj.name or "value")], [[v] for v in obj.tolist()]
    if isinstance(obj, dict):
        keys = [str(k) for k in obj.keys()] or ["value"]
        vals = list(obj.values())
        if vals and all(isinstance(v, (list, tuple)) for v in vals):
            columns_list = [_as_list(v) for v in vals]
            n = max((len(v) for v in columns_list), default=0)
            rows = [
                [(col[i] if i < len(col) else None) for col in columns_list]
                for i in range(n)
            ]
        else:
            rows = [[v] for v in vals]
        return keys, rows
    if isinstance(obj, (list, tuple)):
        if not obj:
            return columns or [], []
        if all(isinstance(r, dict) for r in obj):
            keys: list[str] = []
            for r in obj:
                for k in r.keys():
                    if str(k) not in keys:
                        keys.append(str(k))
            rows = [[r.get(k) for k in keys] for r in obj]
            return keys, rows
        if all(isinstance(r, (list, tuple)) for r in obj):
            n = max(len(r) for r in obj)
            cols = columns or [f"V{i + 1}" for i in range(n)]
            return [str(c) for c in cols], [list(r) for r in obj]
        # flat list -> single column
        name = (columns or ["value"])[0]
        return [str(name)], [[v] for v in obj]
    return None


def _as_list(v):
    if isinstance(v, (list, tuple)):
        return list(v)
    try:
        import numpy as np

        if isinstance(v, np.ndarray):
            return v.tolist()
    except Exception:  # pragma: no cover
        pass
    return [v]


# ── output blocks ───────────────────────────────────────────────────────────

def text(content: Any) -> None:
    """Append a plain text block."""
    _blocks.append({"type": "text", "content": str(content)})


def info(content: Any) -> None:
    _blocks.append({"type": "info", "content": str(content)})


def success(content: Any) -> None:
    _blocks.append({"type": "success", "content": str(content)})


def warning(content: Any) -> None:
    _blocks.append({"type": "warning", "content": str(content)})


def error(content: Any) -> None:
    _blocks.append({"type": "error", "content": str(content)})


def table(obj: Any, title: str = "Table", *, columns: list[str] | None = None,
          footnote: str | None = None) -> None:
    """Append a table block from a DataFrame / dict / list of rows."""
    normalized = _normalize_table(obj, columns)
    if normalized is None:
        text(str(obj))
        return
    names, rows = normalized
    specs = [_col_spec(names[i], [r[i] for r in rows]) for i in range(len(names))]
    clean = [[_sanitize(v) for v in row] for row in rows]
    _blocks.append(
        {
            "type": "table",
            "title": str(title),
            "columns": specs,
            "data": clean,
            "footnote": footnote,
            "style": "apa",
        }
    )


def _plotly_dict(obj: Any):
    if isinstance(obj, dict):
        if "data" in obj or "layout" in obj:
            return obj
        return None
    to_json = getattr(obj, "to_plotly_json", None)
    if callable(to_json):
        try:
            return _sanitize(to_json())
        except Exception:  # pragma: no cover
            pass
    to_dict = getattr(obj, "to_dict", None)
    if callable(to_dict) and type(obj).__module__.startswith("plotly"):
        try:
            return _sanitize(to_dict())
        except Exception:  # pragma: no cover
            pass
    return None


def _mpl_png(fig: Any) -> str | None:
    try:
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight", dpi=110)
        return base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:  # pragma: no cover
        return None


def _mpl_to_plotly(fig: Any):
    try:
        import plotly.tools as tls

        return _sanitize(tls.mpl_to_plotly(fig, strip_style=True).to_dict())
    except Exception:  # pragma: no cover
        return None


def figure(obj: Any = None, title: str = "Figure") -> None:
    """Append a figure block from a plotly or matplotlib figure.

    With no argument, captures every currently-open matplotlib figure.
    """
    if obj is None:
        capture_open_figures()
        return

    # matplotlib Axes -> its Figure
    if type(obj).__module__.startswith("matplotlib") and hasattr(obj, "figure"):
        obj = obj.figure

    is_mpl = type(obj).__module__.startswith("matplotlib")
    if is_mpl:
        _emitted_figs.add(id(obj))
        plotly = _mpl_to_plotly(obj)
        if plotly is not None:
            _blocks.append({"type": "figure", "title": str(title), "plotly": plotly})
            return
        png = _mpl_png(obj)
        if png:
            _blocks.append(
                {"type": "image", "title": str(title), "base64": png, "mime": "image/png"}
            )
            return
        warning(f"Could not render figure '{title}'.")
        return

    plotly = _plotly_dict(obj)
    if plotly is not None:
        _emitted_figs.add(id(obj))
        _blocks.append({"type": "figure", "title": str(title), "plotly": plotly})
        return
    warning(f"figure(): unsupported object of type {type(obj).__name__}.")


def capture_open_figures() -> None:
    """Emit any matplotlib figures the script left open (auto-capture)."""
    try:
        import matplotlib.pyplot as plt

        nums = list(plt.get_fignums())
    except Exception:  # pragma: no cover
        return
    for num in nums:
        try:
            fig = plt.figure(num)
        except Exception:  # pragma: no cover
            continue
        if id(fig) in _emitted_figs:
            continue
        _emitted_figs.add(id(fig))
        plotly = _mpl_to_plotly(fig)
        if plotly is not None:
            _blocks.append({"type": "figure", "title": "Figure", "plotly": plotly})
        else:
            png = _mpl_png(fig)
            if png:
                _blocks.append(
                    {"type": "image", "title": "Figure", "base64": png, "mime": "image/png"}
                )
    try:
        import matplotlib.pyplot as plt

        plt.close("all")
    except Exception:  # pragma: no cover
        pass


def step(num: int, title: str, formula: str | None = None,
         subresult: str | None = None, table: dict | None = None) -> None:
    """Append a step-by-step derivation entry."""
    entry: dict[str, Any] = {"num": num, "title": str(title)}
    if formula is not None:
        entry["formula"] = formula
    if subresult is not None:
        entry["subresult"] = subresult
    if table is not None:
        entry["table"] = table
    _steps.append(entry)


def show(obj: Any) -> None:
    """Print a repr (DataFrame-aware) as a text block, notebook-style.

    Text blocks are Markdown, which collapses runs of spaces, so the text goes
    in a code fence: it is shown in a monospaced font with its columns aligned.
    """
    import pandas as pd

    printed = obj.to_string(max_rows=50) if isinstance(obj, (pd.DataFrame, pd.Series)) else repr(obj)
    text(f"```\n{printed}\n```")


# ── engine integration ──────────────────────────────────────────────────────

def analyze(test_id: str, data: Any = None, **kwargs: Any) -> dict:
    """Run any registered analysis and append its blocks to the output.

    Reuses ``analyzer.TEST_REGISTRY`` exactly like the UI does, so a script can
    compose the app's own analyses instead of re-implementing them::

        analyze("independent_ttest", data=data, dv="score", group="group")
    """
    from analyzer import TEST_REGISTRY

    entry = TEST_REGISTRY.get(test_id)
    if entry is None:
        raise KeyError(f"Unknown test id: {test_id!r}")
    if entry.get("kind") == "prep":
        raise ValueError(
            "Data-preparation tests mutate the dataset and cannot be run from a script."
        )
    frame = data if data is not None else _active_data()
    if frame is None:
        raise ValueError("No dataset is loaded; pass data=... to analyze().")
    res = _run_with_settings(entry, test_id, frame, kwargs)
    import provenance

    provenance.finalize(res, entry, test_id=test_id,
                        dataset_id=globals().get("dataset_name"), params=kwargs)
    _blocks.extend(res.get("blocks") or [])
    if res.get("steps"):
        _steps.extend(res["steps"])
    return res


class _SelectedRows:
    """Stands in for the dataset manager: Select Cases' mask, computed by the app."""

    def __init__(self, settings: dict):
        self._settings = settings

    def case_mask(self, dataset_id: Any, expr: str) -> list[bool]:
        if self._settings.get("select_error"):
            raise ValueError(self._settings["select_error"])
        return list(self._settings.get("selected") or [])


def _settings_state():
    import case_state

    s = globals().get("case_settings") or {}
    return case_state.CaseState(select=str(s.get("select") or ""), weight=str(s.get("weight") or ""),
                                split=[str(v) for v in s.get("split") or []],
                                imputation=str(s.get("imputation") or ""))


def _run_with_settings(entry: dict, test_id: str, frame: Any, kwargs: dict) -> dict:
    """Run on the active dataset under its case settings, as the app does; a frame the
    script made is analysed as given, with a note when the dataset has settings."""
    import case_state
    from results import info

    dataset_id = globals().get("dataset_name")
    state = _settings_state()
    if frame is globals().get("data"):
        return case_state.run(entry, test_id, frame, dataset_id, dict(kwargs), state,
                              _SelectedRows(globals().get("case_settings") or {}))
    res = entry["run"](df=frame, dataset_id=dataset_id, **kwargs)
    if state.active and isinstance(res.get("blocks"), list):
        on = [label for label, v in (("Select Cases", state.select), ("Weight Cases", state.weight),
                                     ("Split File", ", ".join(state.split)), ("Multiple imputation", state.imputation))
              if v]
        res["blocks"].insert(0, info(
            f"{', '.join(on)} {'is' if len(on) == 1 else 'are'} on for '{dataset_id}' but not applied: this analysis "
            "ran on the data frame the script passed, as given. Pass the dataset itself (data) to apply them."))
    return res


def sql(query: str):
    """Run a DuckDB query over the loaded datasets; returns a DataFrame.

    The active dataset is registered both under its own name and as ``data``.
    """
    import duckdb

    con = duckdb.connect()
    try:
        frames: dict[str, Any] = {}
        if dataset_name:
            frames[_safe_ident(dataset_name)] = _active_data()
        frames["data"] = _active_data()
        for name, frame in datasets.items():
            frames[_safe_ident(name)] = frame
        for name, frame in frames.items():
            if frame is not None:
                con.register(name, frame)
        return con.execute(query).df()
    finally:
        con.close()


def r_call(action: str, params: dict | None = None) -> Any:
    """Call any registered R action (see ``engine/r_scripts/*.R``)."""
    import r_bridge

    return r_bridge.run_r(action, params or {})


def save_dataset(name: str, obj: Any = None):
    """Hand a new dataset back to the app (Parquet handoff).

    Returns the DataFrame that was saved so the script can keep using it.
    """
    import pandas as pd

    frame = obj if obj is not None else _active_data()
    if not isinstance(frame, pd.DataFrame):
        frame = pd.DataFrame(frame)
    safe = _safe_ident(name)
    if save_dir is None:
        raise RuntimeError("save_dataset is unavailable in this run.")
    os.makedirs(save_dir, exist_ok=True)
    path = os.path.join(save_dir, f"{safe}.parquet")
    frame.to_parquet(path, index=False)
    _saved.append(
        {
            "name": safe,
            "path": path,
            "rows": int(len(frame)),
            "cols": int(frame.shape[1]),
        }
    )
    datasets[safe] = frame
    return frame


def _safe_ident(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", str(name)).strip("_")
    if not cleaned:
        cleaned = "dataset"
    if cleaned[0].isdigit():
        cleaned = "d_" + cleaned
    return cleaned


def session() -> dict:
    """Python + key package versions (provenance for the run record)."""
    versions = {}
    for mod in (
        "numpy", "pandas", "scipy", "statsmodels", "sklearn",
        "plotly", "matplotlib", "duckdb", "lifelines",
    ):
        try:
            versions[mod] = getattr(__import__(mod), "__version__", "?")
        except Exception:  # pragma: no cover
            continue
    return {
        "language": "python",
        "version": sys.version.split()[0],
        "executable": sys.executable,
        "packages": versions,
    }


# ── accessors used by the bootstrap ─────────────────────────────────────────

def blocks() -> list[dict]:
    return list(_blocks)


def steps() -> list[dict]:
    return list(_steps)


def saved_datasets() -> list[dict]:
    return list(_saved)


def script_namespace() -> dict:
    """Build the global namespace injected into the user script."""
    ns: dict[str, Any] = {}
    for name in __all__:
        ns[name] = globals()[name]
    ns["data"] = data
    ns["datasets"] = datasets
    ns["params"] = params
    ns["dataset_name"] = dataset_name
    ns["case_settings"] = case_settings
    ns["__name__"] = "__main__"
    ns["__builtins__"] = __builtins__
    # Convenience libraries so scripts are ergonomic without imports.
    try:
        import numpy as np
        import pandas as pd

        ns["np"] = np
        ns["pd"] = pd
    except Exception:  # pragma: no cover
        pass
    try:
        import matplotlib

        matplotlib.use("Agg", force=True)
        import matplotlib.pyplot as plt

        ns["plt"] = plt
    except Exception:  # pragma: no cover
        pass
    try:
        import plotly.express as px
        import plotly.graph_objects as go

        ns["px"] = px
        ns["go"] = go
    except Exception:  # pragma: no cover
        pass
    return ns
