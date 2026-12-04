"""Graph Explorer compute package (desktop port).

Each category module exports a ``GRAPHS`` dict mapping display name -> a
``GraphSpec`` dict:

    {
        "id":       str                      # stable slug for the frontend
        "render":   fn(controls, dataset=None) -> go.Figure|dict
        "controls": list[control_spec]       # controls schema for the UI
        "help":     dict[str, list[str]]     # interpretation blocks
    }

A ``control_spec`` mirrors ``GenericDialog`` kinds:

    {"name", "kind" (number|boolean|select|select_slider),
     "min","max","step","default","options","help"}

``render`` must be a pure function: it takes a controls dict (values keyed by
control ``name``) and an optional ``dataset`` (a pandas DataFrame when the user
is running the widget on their current dataset; ``None`` for synthetic data).
It returns a Plotly figure (go.Figure or a dict) built from deterministic
synthetic data — no Streamlit, no session state, no I/O.
"""

from __future__ import annotations

import threading

import numpy as np

from results import _sanitize_nan

from . import distribution
from . import comparison
from . import correlation
from . import regression
from . import diagnostic
from . import agreement
from . import multivariate
from . import survival
from . import meta_analysis
from . import post_hoc

_CATEGORY_MODULES = [
    ("Distribution Plots", distribution),
    ("Comparison Plots", comparison),
    ("Correlation Plots", correlation),
    ("Regression Plots", regression),
    ("Diagnostic Accuracy Plots", diagnostic),
    ("Agreement Plots", agreement),
    ("Multivariate Plots", multivariate),
    ("Survival Analysis Plots", survival),
    ("Meta-Analysis Visualizations", meta_analysis),
    ("Post-Hoc Plots", post_hoc),
]

CATEGORIES = [c for c, _ in _CATEGORY_MODULES]

_RENDER_LOCK = threading.Lock()


def _build_registry():
    registry = {}
    for category, module in _CATEGORY_MODULES:
        for name, spec in getattr(module, "GRAPHS", {}).items():
            spec.setdefault("category", category)
            spec.setdefault("id", name.lower().replace(" / ", "-").replace(" ", "-"))
            registry[name] = spec
    return registry


graphs = _build_registry()

GRAPHS_BY_ID = {spec["id"]: (name, spec) for name, spec in graphs.items()}


def get_catalog() -> list[dict]:
    """Describe the full catalog for the frontend (category → graphs)."""
    out = []
    for category, module in _CATEGORY_MODULES:
        items = []
        for name, spec in getattr(module, "GRAPHS", {}).items():
            items.append({
                "id": spec["id"],
                "name": name,
                "controls": spec.get("controls", []),
                "help": spec.get("help", {}),
            })
        out.append({"category": category, "graphs": items})
    return out


def render_graph(graph_id: str, controls: dict, dataset=None) -> dict:
    """Render a graph by id.

    Returns a JSON-safe dict ``{"plotly": {...}}``. Raises KeyError if the id
    is unknown; the widget's own ``render`` handles bad-control fallbacks.
    """
    name, spec = GRAPHS_BY_ID[graph_id]
    # The widgets seed and draw from NumPy's *global* generator. Requests run
    # on a thread pool, so serialise renders (two at once would interleave
    # draws and break determinism) and put the global state back afterwards
    # so a render never reseeds the generator for the rest of the engine.
    with _RENDER_LOCK:
        state = np.random.get_state()
        try:
            result = spec["render"](controls or {}, dataset)
        finally:
            np.random.set_state(state)
    # ``render`` returns either a go.Figure or a dict (already serialized).
    import plotly.graph_objects as go
    if isinstance(result, go.Figure):
        result = result.to_dict()
    return {"plotly": _sanitize_nan(result)}
