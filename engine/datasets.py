"""DuckDB dataset manager.

Datasets live in a persistent app DuckDB file under the user data dir.
Built-in datasets are re-registered on startup from the legacy repo's
`datasets/*.csv` folder (read-only). User imports persist.

Variable metadata (label, measure level, value labels) is stored in the
`dataset_vars` table; every data operation is appended to `dataset_ops`
as SPSS-style syntax (reproducibility log).

Phase 1 scope: imports (CSV/XLSX/SAV), variable metadata, transform ops
(filter, recode, compute, select/drop, sort), server-side paging of the
grid via Arrow IPC.
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import tempfile
import threading
import time
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pyarrow as pa
import pyreadstat

from sql_guard import check_select

TABLE_RE = re.compile(r"^[A-Za-z0-9_]+$")
MAX_IN_MEMORY_ROWS = 5_000_000
GRID_ROW_CAP = 500_000  # max rows served to the client grid in one request (Phase 1)

DEFAULT_LEGACY_DATASETS = (
    Path(__file__).resolve().parents[2] / "Statistics WebApp" / "datasets"
)

# Self-contained example datasets bundled with the desktop app (not part of the
# legacy repo). Every CSV here is registered as a builtin on startup.
EMBEDDED_DATASETS_DIR = Path(__file__).resolve().parent / "data" / "datasets"

# Registry describing the embedded presets: display metadata, provenance,
# license, the analyses each illustrates (recommended_for), and variable
# labels/measures. Regenerate the CSVs with scripts/fetch_datasets.py.
DATASETS_REGISTRY = Path(__file__).resolve().parent / "data" / "datasets.json"


def _load_registry() -> dict[str, dict]:
    """Load the preset dataset registry keyed by dataset id (filename stem)."""
    try:
        data = json.loads(DATASETS_REGISTRY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    out: dict[str, dict] = {}
    for entry in data.get("datasets", []):
        did = entry.get("id")
        if did:
            out[sanitize_table_name(did)] = entry
    return out

_MEASURE_BY_TYPE = {
    "BIGINT": "scale", "HUGEINT": "scale", "INTEGER": "scale", "SMALLINT": "scale",
    "TINYINT": "scale", "UTINYINT": "scale", "UINTEGER": "scale", "UBIGINT": "scale",
    "USMALLINT": "scale", "DOUBLE": "scale", "FLOAT": "scale", "REAL": "scale",
    "DECIMAL": "scale", "DATE": "ordinal", "TIMESTAMP": "ordinal", "TIME": "ordinal",
}

def _type_family(duck_type: str) -> str:
    """number, date or text: the kind of values a DuckDB column type holds."""
    t = (duck_type or "").upper()
    if t.startswith(_DATE_DUCK_PREFIXES):
        return "date"
    return "number" if _MEASURE_BY_TYPE.get(t) == "scale" or t.startswith("DECIMAL") else "text"


# The variable types used across the app (Define variables, Variable View,
# Test finder). Each sets the 3-level measure the analyses read; None keeps
# the measure as it is (a date keeps its column's default).
VAR_KINDS = ("nominal", "ordinal", "binary", "discrete", "continuous", "date", "text", "id")
MEASURE_FOR_KIND = {
    "nominal": "nominal", "ordinal": "ordinal", "binary": "nominal",
    "discrete": "scale", "continuous": "scale", "date": None,
    "text": "nominal", "id": "nominal",
}
_DATE_DUCK_PREFIXES = ("DATE", "TIMESTAMP", "TIME")


def infer_kind(duck_type: str, measure: str | None) -> str:
    """The type of a variable with no stored type (imported, or set before
    types were stored): dates by storage type, otherwise from the measure."""
    t = (duck_type or "").upper()
    if t.startswith(_DATE_DUCK_PREFIXES):
        return "date"
    if measure == "ordinal":
        return "ordinal"
    if measure == "scale":
        return "continuous"
    return "nominal"


_NUMERIC_DUCK_TYPES = {
    "BIGINT", "HUGEINT", "INTEGER", "SMALLINT", "TINYINT", "UTINYINT", "UINTEGER",
    "UBIGINT", "USMALLINT", "DOUBLE", "FLOAT", "REAL", "DECIMAL",
}

# Internal bookkeeping tables that must never appear as user datasets.
_META_TABLES = {
    "dataset_vars", "dataset_ops", "dataset_versions", "dataset_state", "run_history",
    "pipelines", "schedules", "output_log", "output_archive", "project_meta", "audit_log", "typed_tables", "reports",
}

# Functions DuckDB catalogs as 'aggregate' but that only make sense over a
# window (OVER clause). Surfaced separately in the console's helper.
WINDOW_FUNCS = {
    "row_number", "rank", "dense_rank", "percent_rank", "ntile",
    "lag", "lead", "first_value", "last_value", "nth_value",
    "cume_dist",
}


def is_numeric_type(dtype: str) -> bool:
    """True for a DuckDB numeric type, including parameterised ones such as DECIMAL(10,2)."""
    return str(dtype or "").upper().split("(")[0].strip() in _NUMERIC_DUCK_TYPES


def sanitize_table_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", name).strip("_")
    if not cleaned:
        cleaned = "dataset"
    if cleaned[0].isdigit():
        cleaned = "ds_" + cleaned
    return cleaned


def _connect_store(path: Path):
    """Open the dataset store, recovering a WAL that DuckDB fails to replay.

    DuckDB 1.5 can fail to replay some WAL entries when the file is opened as
    the default database (InternalException "Failure while replaying WAL ...
    GetDefaultDatabase"). The same WAL replays fine when the file is ATTACHed
    to an in-memory connection, so do that, checkpoint it into the file, and
    reopen. The original files are copied to ``wal-recovery-<time>/`` first.
    """
    try:
        return duckdb.connect(str(path))
    except duckdb.InternalException as exc:
        wal = Path(f"{path}.wal")
        if "replaying WAL" not in str(exc) or not wal.exists():
            raise
    backup = path.parent / f"wal-recovery-{datetime.now():%Y%m%d-%H%M%S}"
    backup.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, backup / path.name)
    shutil.copy2(wal, backup / wal.name)
    mem = duckdb.connect()
    try:
        escaped = str(path).replace("\\", "/").replace("'", "''")
        mem.execute(f"ATTACH '{escaped}' AS store")
        mem.execute("CHECKPOINT store")
        mem.execute("DETACH store")
    finally:
        mem.close()
    return duckdb.connect(str(path))


def same_frame(a: pd.DataFrame, b: pd.DataFrame) -> bool:
    """Same columns, rows and values (dtypes may differ, e.g. after a Parquet round trip)."""
    if list(map(str, a.columns)) != list(map(str, b.columns)) or a.shape != b.shape:
        return False
    try:
        pd.testing.assert_frame_equal(a.reset_index(drop=True), b.reset_index(drop=True),
                                      check_dtype=False, check_exact=True)
    except AssertionError:
        return False
    return True


def _apply_user_missing(df: pd.DataFrame, missing_ranges: dict) -> dict[str, list[dict]]:
    """Blank SPSS user-missing codes in place; return the spec per column.

    ``missing_ranges`` is pyreadstat's ``{col: [{"lo": .., "hi": ..}, ...]}``
    (a discrete code has lo == hi). Matches SPSS, which excludes these codes
    from every analysis.
    """
    spec: dict[str, list[dict]] = {}
    for col, ranges in missing_ranges.items():
        if col not in df.columns or not ranges:
            continue
        series = df[col]
        mask = pd.Series(False, index=df.index)
        clean = []
        for r in ranges:
            lo, hi = r.get("lo"), r.get("hi")
            if isinstance(lo, str) or isinstance(hi, str):
                mask |= series.isin({lo, hi})
            else:
                num = pd.to_numeric(series, errors="coerce")
                mask |= (num >= lo) & (num <= hi)
            clean.append({"lo": lo, "hi": hi})
        df.loc[mask, col] = np.nan if pd.api.types.is_numeric_dtype(series) else None
        spec[col] = clean
    return spec


def _fmt_missing(r: dict) -> str:
    lo, hi = r.get("lo"), r.get("hi")
    if lo == hi:
        return repr(lo) if isinstance(lo, str) else f"{lo:g}"
    return f"{lo:g} THRU {hi:g}"


class _ThreadSafeConn:
    """Serialize low-level DuckDB calls on the single shared connection.

    The engine is multi-threaded (FastAPI sync routes run on a threadpool, and
    the analysis job workers run on their own pool), but a single shared
    DuckDB connection is not safe to touch from two threads at once: doing so
    corrupts prepared-statement state across the connection and can crash the
    engine process, which the browser surfaces as "TypeError: Failed to
    fetch". Every connection call is therefore serialized. Because DuckDB
    keeps prepared-statement/parameter state on the connection, an execute and
    its fetch must stay atomic (never let another thread execute between them);
    DatasetManager public methods hold ``self._conn_lock`` across their whole
    DB operation to guarantee this.
    """

    def __init__(self, conn, lock):
        self._conn = conn
        self._lock = lock

    def execute(self, *args, **kwargs):
        with self._lock:
            return self._conn.execute(*args, **kwargs)

    def register(self, *args, **kwargs):
        with self._lock:
            return self._conn.register(*args, **kwargs)

    def extract_statements(self, *args, **kwargs):
        with self._lock:
            return self._conn.extract_statements(*args, **kwargs)

    def unregister(self, *args, **kwargs):
        with self._lock:
            return self._conn.unregister(*args, **kwargs)

    def close(self):
        with self._lock:
            return self._conn.close()


def default_data_dir() -> Path:
    """~/.mishkah-stats, or the folder used before the app was renamed
    (~/.statistics-desktop) when that one holds data and the new one does not,
    so datasets saved by 0.9.0-beta.1 stay where they are."""
    new, old = Path.home() / ".mishkah-stats", Path.home() / ".statistics-desktop"
    if not new.exists() and (old / "datasets.duckdb").exists():
        return old
    return new


class DatasetManager:
    def __init__(self, data_dir: str | os.PathLike | None = None, legacy_dir=None):
        if data_dir is None:
            data_dir = os.environ.get("MISHKAH_DATA_DIR") or os.environ.get("STATSDESKTOP_DATA_DIR")
        if data_dir is None:
            data_dir = default_data_dir()
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        # A single shared DuckDB connection must never be touched by two
        # threads at once (FastAPI sync routes run on a threadpool, and the
        # analysis job workers run on their own pool too). Doing so corrupts
        # the connection and can crash the engine process, which the browser
        # surfaces as "TypeError: Failed to fetch". Wrap the connection so
        # every low-level call is serialized; the lock is released before any
        # CPU-heavy work (e.g. plotting), so reads are not meaningfully slowed.
        self._conn_lock = threading.RLock()
        self.conn = _ThreadSafeConn(
            _connect_store(self.data_dir / "datasets.duckdb"), self._conn_lock
        )
        if legacy_dir is None:
            legacy_dir = os.environ.get("MISHKAH_LEGACY_DATASETS") or os.environ.get("STATSDESKTOP_LEGACY_DATASETS")
        self.legacy_dir = Path(legacy_dir) if legacy_dir else DEFAULT_LEGACY_DATASETS
        self.builtin_names: set[str] = set()
        self._checkpoints: dict[str, list[str]] = {}
        self._snap_seq = 0  # snapshot tables are numbered from this, so a name is never reused
        # Multiple-response sets saved with each snapshot table: {dataset: {table: (revision, json)}}
        self._mr_snaps: dict[str, dict[str, tuple]] = {}
        self._mr_rev: dict[str, int] = {}
        # Variable definitions and user-missing codes held with each snapshot table.
        self._def_snaps: dict[str, dict[str, tuple]] = {}
        self._undo: dict[str, list[str]] = {}
        self._redo: dict[str, list[str]] = {}
        self._summary_cache: dict[tuple[str, int], dict] = {}
        self._registry: dict[str, dict] = _load_registry()
        self._init_meta_tables()
        self._drop_leftover_snapshots()
        self._register_builtins()

    # ------------------------------------------------------------------
    # setup
    # ------------------------------------------------------------------

    _SNAPSHOT_PREFIXES = ("__undo_", "__redo_", "__ckpt_")

    def _drop_leftover_snapshots(self):
        """Drop undo, redo and checkpoint tables left by an earlier session.

        Their stacks lived in memory, so nothing can use them any more. The prefixes are matched
        literally (not with LIKE, where "_" is a wildcard); a dataset name never starts with "__"
        (sanitize_table_name strips it), so no user dataset can match. Never stops the app starting.
        """
        try:
            names = [n for n in self._table_names() if n.startswith(self._SNAPSHOT_PREFIXES)]
        except Exception as exc:
            logging.getLogger(__name__).warning("could not list leftover snapshots: %s", exc)
            return
        for name in names:
            try:
                self.conn.execute(f'DROP TABLE IF EXISTS "{name.replace(chr(34), chr(34) * 2)}"')
            except Exception as exc:
                logging.getLogger(__name__).warning("could not drop %s: %s", name, exc)

    def _init_meta_tables(self):
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dataset_vars (
                dataset_id VARCHAR,
                name VARCHAR,
                label VARCHAR,
                measure VARCHAR,
                value_labels VARCHAR,
                PRIMARY KEY (dataset_id, name)
            )
            """
        )
        # The 8-type variable kind (VAR_KINDS); NULL = inferred on read.
        self.conn.execute("ALTER TABLE dataset_vars ADD COLUMN IF NOT EXISTS kind VARCHAR")
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dataset_ops (
                dataset_id VARCHAR,
                op VARCHAR,
                syntax VARCHAR,
                ts TIMESTAMP DEFAULT current_timestamp
            )
            """
        )
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dataset_versions (
                dataset_id VARCHAR PRIMARY KEY,
                version BIGINT
            )
            """
        )
        # Project-wide settings: notes, the autosave file.
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS project_meta (key VARCHAR PRIMARY KEY, value VARCHAR)"
        )
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dataset_state (
                dataset_id VARCHAR,
                key VARCHAR,
                value VARCHAR,
                PRIMARY KEY (dataset_id, key)
            )
            """
        )
        # Unified run record: every analysis / script / prep run is logged so it
        # can be replayed and exported as runnable code (audit P0 #1).
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS run_history (
                id VARCHAR PRIMARY KEY,
                ts TIMESTAMP DEFAULT current_timestamp,
                kind VARCHAR,
                ref VARCHAR,
                title VARCHAR,
                dataset_id VARCHAR,
                language VARCHAR,
                params_json VARCHAR,
                source VARCHAR,
                status VARCHAR,
                duration_ms BIGINT,
                seed BIGINT,
                engine VARCHAR
            )
            """
        )
        # Added after the first release: full software provenance per run.
        self.conn.execute(
            "ALTER TABLE run_history ADD COLUMN IF NOT EXISTS provenance_json VARCHAR"
        )
        # Saved pipelines (automation): an ordered list of steps (JSON).
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pipelines (
                id VARCHAR PRIMARY KEY,
                name VARCHAR,
                dataset_id VARCHAR,
                steps_json VARCHAR,
                created_ts TIMESTAMP DEFAULT current_timestamp,
                updated_ts TIMESTAMP DEFAULT current_timestamp
            )
            """
        )
        # Scheduled automation: run a pipeline or an inline recipe on an interval.
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schedules (
                id VARCHAR PRIMARY KEY,
                name VARCHAR,
                kind VARCHAR,
                ref_id VARCHAR,
                payload_json VARCHAR,
                interval_minutes INTEGER,
                enabled BOOLEAN DEFAULT TRUE,
                last_run_ts TIMESTAMP,
                last_status VARCHAR,
                created_ts TIMESTAMP DEFAULT current_timestamp
            )
            """
        )
        # Migration for databases created before last_result_json existed.
        try:
            self.conn.execute(
                "ALTER TABLE schedules ADD COLUMN IF NOT EXISTS last_result_json VARCHAR"
            )
        except Exception:  # pragma: no cover — older DuckDB without IF NOT EXISTS
            try:
                self.conn.execute("ALTER TABLE schedules ADD COLUMN last_result_json VARCHAR")
            except Exception:
                pass
        # The Output page's result log, persisted so it survives restarts.
        # `result_json` is the full result contract; `position` is the order.
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS output_log (
                id VARCHAR PRIMARY KEY,
                position BIGINT,
                ts BIGINT,
                title VARCHAR,
                dataset_id VARCHAR,
                test_id VARCHAR,
                params_json VARCHAR,
                result_json VARCHAR
            )
            """
        )
        # Output from earlier sessions. Each launch starts with an empty Output
        # page: the previous log moves here, and the user can bring it back.
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS output_archive (
                id VARCHAR PRIMARY KEY,
                position BIGINT,
                ts BIGINT,
                title VARCHAR,
                dataset_id VARCHAR,
                test_id VARCHAR,
                params_json VARCHAR,
                result_json VARCHAR,
                archived_ts BIGINT
            )
            """
        )
        # Prism-style typed data tables: the complete editable table definition
        # (layout, cells, replicate settings, chosen analyses, view options) is
        # kept as JSON so the workspace survives restarts and travels in
        # .mishkah files. The long-format analysis dataset is referenced by id.
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS typed_tables (
                id VARCHAR PRIMARY KEY,
                name VARCHAR,
                table_json VARCHAR,
                dataset_id VARCHAR,
                position BIGINT,
                updated_ts TIMESTAMP DEFAULT current_timestamp
            )
            """
        )
        # Report builder documents (frontend/src/lib/report): the whole block
        # list as JSON, figures inline as base64 PNG. Saved in .mishkah too.
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reports (
                id VARCHAR PRIMARY KEY,
                title VARCHAR,
                doc_json VARCHAR,
                position BIGINT,
                updated_ts TIMESTAMP DEFAULT current_timestamp
            )
            """
        )
        # Write the schema migrations into the database file now. DuckDB 1.5
        # cannot replay an ALTER TABLE ... ADD COLUMN on a table with a
        # `DEFAULT current_timestamp` column from the WAL ("GetDefaultDatabase
        # with no default database set"), so if the engine is killed before
        # its next automatic checkpoint, the store would no longer open.
        self.conn.execute("CHECKPOINT")

    def _register_builtins(self):
        # Legacy repo datasets (read-only, if the folder exists).
        if self.legacy_dir.is_dir():
            for csv_file in sorted(self.legacy_dir.glob("*.csv")):
                name = sanitize_table_name(csv_file.stem)
                self.conn.execute(
                    f'CREATE OR REPLACE TABLE "{name}" AS SELECT * FROM read_csv_auto(?)',
                    [str(csv_file)],
                )
                self.builtin_names.add(name)
                self._sync_var_metadata(name)
        # Self-contained example datasets bundled with the desktop app.
        if EMBEDDED_DATASETS_DIR.is_dir():
            for csv_file in sorted(EMBEDDED_DATASETS_DIR.glob("*.csv")):
                name = sanitize_table_name(csv_file.stem)
                self.conn.execute(
                    f'CREATE OR REPLACE TABLE "{name}" AS SELECT * FROM read_csv_auto(?)',
                    [str(csv_file)],
                )
                self.builtin_names.add(name)
                entry = self._registry.get(name, {})
                self._sync_var_metadata(name, entry.get("variables"))
        # Illustrative synthetic dataset used by the Tabulation page's preset
        # example mode (so every section works without importing data).
        self._register_synthetic_examples()
        # Synthetic datasets for domains without a clean open dataset.
        self._register_synthetic_domains()

    def _register_synthetic_examples(self):
        """Register a deterministic clinical-style example dataset.

        Columns are crafted so that every Tabulation engine test has a
        meaningful combination: numeric variables for frequency/distribution
        tables, matched factor/binary pairs for cross-tabs & odds ratios, a
        numeric test + binary reference for diagnostic accuracy, two raters
        for agreement, responders for regression, and enough variables + a
        grouping factor for multiple-testing correction.
        """
        name = "clinical_example"
        if name in self._table_names():
            self.conn.execute(f'DROP TABLE IF EXISTS "{name}"')

        rng = np.random.default_rng(20260905)
        n = 240

        group = rng.choice(["A", "B", "C", "D"], size=n)
        grp_mean = np.array([30.0, 42.0, 54.0, 66.0])
        grp_base = np.array([{"A": 0, "B": 1, "C": 2, "D": 3}[g] for g in group])
        score = grp_base.astype(float) * 12 + 30 + rng.normal(0, 7, n)

        age = rng.integers(18, 81, size=n).astype(float)
        sex = rng.choice(["M", "F"], size=n)
        site = rng.choice(["Clinic A", "Clinic B", "Clinic C"], size=n)
        response = rng.choice(["Success", "Fail"], size=n, p=[0.72, 0.28])

        exposed = rng.random(n) < 0.45
        p_outcome = np.where(exposed, 0.45, 0.18)
        outcome = rng.random(n) < p_outcome
        exposure = np.where(exposed, "Exposed", "Unexposed")
        outcome_lbl = np.where(outcome, "Diseased", "Healthy")

        test_marker = 16.0 + np.where(outcome, 16.0, 0.0) + rng.normal(0, 5, n)
        reference = np.where(outcome, "Positive", "Negative")

        base_rating = rng.choice(["Low", "Med", "High"], size=n, p=[0.3, 0.4, 0.3])
        rater1v = base_rating.copy()
        rater2v = base_rating.copy()
        flips = rng.random(n) < 0.12
        rater2v[flips] = rng.choice(["Low", "Med", "High"], size=int(flips.sum()))

        pred1 = rng.normal(0, 1, n)
        pred2 = rng.normal(0, 1, n)
        pred3 = rng.normal(0, 1, n)
        dv = 50 + 3.2 * pred1 - 2.1 * pred2 + 1.4 * pred3 + rng.normal(0, 2, n)

        time_months = rng.uniform(1, 48, n)
        event = rng.random(n) < 0.10 + 0.10 * (time_months / 48)

        df = pd.DataFrame(
            {
                "group": group,
                "sex": sex,
                "site": site,
                "age": age,
                "score": np.round(score, 2),
                "response": response,
                "exposure": exposure,
                "outcome": outcome_lbl,
                "test_marker": np.round(test_marker, 2),
                "reference": reference,
                "rater1": rater1v,
                "rater2": rater2v,
                "reaction": np.round(0.35 * (score - 40) + rng.normal(0, 5, n), 2),
                "bp": np.round(110 + 0.25 * age + rng.normal(0, 9, n), 2),
                "cholesterol": np.round(150 + 0.35 * age + rng.normal(0, 18, n), 2),
                "dv": np.round(dv, 2),
                "pred1": np.round(pred1, 3),
                "pred2": np.round(pred2, 3),
                "pred3": np.round(pred3, 3),
                "time_months": np.round(time_months, 1),
                "event": event.astype(int),
            }
        )

        self._put_synthetic(
            name,
            df,
            {
                "group": {"label": "Treatment Group", "measure": "nominal"},
                "sex": {"label": "Sex", "measure": "nominal"},
                "site": {"label": "Study Site", "measure": "nominal"},
                "age": {"label": "Age (years)", "measure": "scale"},
                "score": {"label": "Outcome Score", "measure": "scale"},
                "response": {"label": "Treatment Response", "measure": "nominal"},
                "exposure": {"label": "Exposure Status", "measure": "nominal"},
                "outcome": {"label": "Disease Status", "measure": "nominal"},
                "test_marker": {"label": "Biomarker Level", "measure": "scale"},
                "reference": {"label": "Reference (Gold Standard)", "measure": "nominal"},
                "rater1": {"label": "Rater 1 Rating", "measure": "ordinal"},
                "rater2": {"label": "Rater 2 Rating", "measure": "ordinal"},
                "reaction": {"label": "Reaction Time (ms)", "measure": "scale"},
                "bp": {"label": "Systolic BP (mmHg)", "measure": "scale"},
                "cholesterol": {"label": "Cholesterol (mg/dL)", "measure": "scale"},
                "dv": {"label": "Dependent Variable", "measure": "scale"},
                "pred1": {"label": "Predictor 1", "measure": "scale"},
                "pred2": {"label": "Predictor 2", "measure": "scale"},
                "pred3": {"label": "Predictor 3", "measure": "scale"},
                "time_months": {"label": "Follow-up (months)", "measure": "scale"},
                "event": {"label": "Event Indicator", "measure": "ordinal"},
            },
        )

    def _put_synthetic(self, name: str, df: pd.DataFrame, extra: dict | None = None):
        # Kept so Reset to original can restore a generated dataset, which
        # has no CSV to re-read.
        if not hasattr(self, "_synthetic"):
            self._synthetic = {}
        self._synthetic[name] = (df.copy(), extra)
        if name in self._table_names():
            self.conn.execute(f'DROP TABLE IF EXISTS "{name}"')
        self.conn.register("__syn_view", df)
        self.conn.execute(f'CREATE OR REPLACE TABLE "{name}" AS SELECT * FROM __syn_view')
        self.conn.unregister("__syn_view")
        self.builtin_names.add(name)
        self._sync_var_metadata(name, extra)

    def _register_synthetic_domains(self):
        """Deterministic synthetic datasets for domains without a clean open
        real dataset: repeated-measures (MMRM), competing risks, and DIF."""
        # ── Repeated-measures trial (MMRM) with dropout ──
        rng = np.random.default_rng(20260910)
        visits = [0, 4, 8, 12, 16]
        rows = []
        for i in range(1, 121):
            trt = "Drug" if rng.random() < 0.5 else "Placebo"
            base = rng.normal(50, 8)
            slope = rng.normal(-1.4 if trt == "Drug" else -0.7, 0.4)
            drop_visit = int(rng.choice(visits[1:])) if rng.random() < 0.25 else 99
            for v in visits:
                outcome = None if v > drop_visit else round(base + slope * v + rng.normal(0, 3), 2)
                rows.append({"subject": i, "visit": v, "trt": trt,
                             "baseline": round(base, 2), "outcome": outcome})
        self._put_synthetic("mmrm_trial", pd.DataFrame(rows), {
            "subject": {"label": "Subject id", "measure": "nominal"},
            "visit": {"label": "Visit (weeks)", "measure": "ordinal"},
            "trt": {"label": "Treatment", "measure": "nominal"},
            "baseline": {"label": "Baseline score", "measure": "scale"},
            "outcome": {"label": "Outcome score", "measure": "scale"},
        })

        # ── Competing risks (death vs transplant vs censoring) ──
        rng = np.random.default_rng(20260911)
        n = 400
        age = rng.integers(40, 85, n).astype(float)
        sex = rng.choice(["M", "F"], n)
        trt = rng.choice(["A", "B"], n)
        t_event = rng.exponential(28, n)
        t_comp = rng.exponential(45, n)
        t_cens = rng.exponential(40, n)
        time = np.minimum.reduce([t_event, t_comp, t_cens])
        status = np.where(
            (t_event <= t_comp) & (t_event <= t_cens), 1,
            np.where((t_comp < t_event) & (t_comp <= t_cens), 2, 0),
        )
        self._put_synthetic("competing_risks", pd.DataFrame({
            "id": np.arange(1, n + 1),
            "time": np.round(time, 1),
            "status": status,
            "age": age,
            "sex": sex,
            "trt": trt,
        }), {
            "time": {"label": "Follow-up time", "measure": "scale"},
            "status": {"label": "Status (0=censored, 1=event, 2=competing)", "measure": "nominal"},
            "age": {"label": "Age (years)", "measure": "scale"},
            "sex": {"label": "Sex", "measure": "nominal"},
            "trt": {"label": "Treatment", "measure": "nominal"},
        })

        # ── DIF: 6 dichotomous items, item3 flagged by group ──
        rng = np.random.default_rng(20260912)
        n = 400
        group = rng.choice(["A", "B"], n)
        theta = rng.normal(0, 1, n)
        dif_shift = np.where(group == "B", 0.9, 0.0)
        data = {"group": group}
        difficulties = rng.normal(0, 1, 6)
        for j in range(6):
            shift = dif_shift if j == 2 else 0.0
            p = 1 / (1 + np.exp(-(theta - difficulties[j] + shift)))
            data[f"item{j + 1}"] = (rng.random(n) < p).astype(int)
        extra = {"group": {"label": "Group", "measure": "nominal"}}
        for j in range(6):
            extra[f"item{j + 1}"] = {"label": f"Item {j + 1}", "measure": "ordinal"}
        self._put_synthetic("dif_items", pd.DataFrame(data), extra)

    def _table_names(self) -> list[str]:
        rows = self.conn.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'"
        ).fetchall()
        return [r[0] for r in rows]

    def _validate_id(self, dataset_id: str):
        if not TABLE_RE.match(dataset_id or "") or dataset_id not in self._table_names():
            raise KeyError(f"Unknown dataset: {dataset_id}")

    def _label_for(self, dataset_id: str) -> str:
        entry = self._registry.get(dataset_id)
        if entry and entry.get("label"):
            return entry["label"]
        row = self.conn.execute(
            "SELECT value FROM dataset_state WHERE dataset_id = ? AND key = 'label'",
            [dataset_id],
        ).fetchone()
        if row and row[0]:
            return row[0]
        return dataset_id.replace("_", " ").title()

    def _provenance(self, dataset_id: str) -> dict:
        """Registry metadata for a preset (empty for imports/unknown)."""
        entry = self._registry.get(dataset_id) or {}
        return {
            "description": entry.get("description"),
            "domain": entry.get("domain"),
            "tags": entry.get("tags", []),
            "license": entry.get("license"),
            "origin": entry.get("source"),
            "source_url": entry.get("source_url"),
            "citation": entry.get("citation"),
            "recommended_for": entry.get("recommended_for", []),
        }

    def recommended_dataset(self, test_id: str) -> dict | None:
        """Return the preset dataset that best illustrates a given test id."""
        for did, entry in self._registry.items():
            if test_id in (entry.get("recommended_for") or []) and did in self.builtin_names:
                return {"dataset_id": did, "label": self._label_for(did)}
        for did, entry in self._registry.items():
            if entry.get("default") and did in self.builtin_names:
                return {"dataset_id": did, "label": self._label_for(did)}
        return None

    def _describe(self, dataset_id: str) -> list[tuple]:
        return self.conn.execute(f'DESCRIBE "{dataset_id}"').fetchall()

    def _next_free_name(self, base: str) -> str:
        # DuckDB identifiers are case-insensitive: "My_table" and "my_table"
        # are the same table. Compare casefolded names so a differently-cased
        # request gets a numbered id instead of a CREATE TABLE collision.
        existing = {n.casefold() for n in self._table_names()}
        name = base
        i = 2
        while name.casefold() in existing:
            name = f"{base}_{i}"
            i += 1
        return name

    def _register_df(self, df: pd.DataFrame, base: str) -> str:
        name = self._next_free_name(base)
        self.conn.register("__import_view", df)
        self.conn.execute(f'CREATE TABLE "{name}" AS SELECT * FROM __import_view')
        self.conn.unregister("__import_view")
        return name

    def register_dataframe(self, df: pd.DataFrame, base: str,
                           extra: dict[str, dict] | None = None) -> str:
        """Register a DataFrame as a new dataset.

        Used by user scripts (``statsdesk.save_dataset``) to hand data back to
        the app. Returns the (possibly de-duplicated) dataset id.
        """
        name = self._register_df(df, sanitize_table_name(str(base)) or "dataset")
        self._sync_var_metadata(name, extra)
        self._log_op(name, "script", f"* Script output: {name}")
        self._bump_version(name)
        return name

    _CREATE_TYPES = {
        # type id: (DuckDB type, measure or None for the type default, needs categories)
        "nominal": ("BIGINT", "nominal", True),
        "ordinal": ("BIGINT", "ordinal", True),
        "binary": ("BIGINT", "nominal", True),
        "discrete": ("BIGINT", "scale", False),
        "continuous": ("DOUBLE", "scale", False),
        "date": ("DATE", None, False),
        "text": ("VARCHAR", "nominal", False),
        "id": ("VARCHAR", "nominal", False),
    }

    def create_dataset(self, name: str, variables: list[dict]) -> dict:
        """Create an empty (zero-row) typed dataset from a variable list."""
        name = (name or "").strip()
        if not name:
            raise ValueError("Enter a dataset name.")
        if not variables:
            raise ValueError("Add at least one variable.")
        specs: list[tuple[str, str, str, str | None, dict | None]] = []
        seen: set[str] = set()
        for var in variables:
            col = str(var.get("name") or "").strip()
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", col):
                raise ValueError(
                    f"{col or 'variable'}: names use letters, digits and _ only, "
                    "and cannot start with a digit."
                )
            if col.casefold() == "rowid":
                raise ValueError(f"{col}: rowid is reserved; choose another name.")
            if col.casefold() in seen:
                raise ValueError(f"{col}: a variable name is used more than once.")
            seen.add(col.casefold())
            vtype = str(var.get("type") or "").lower()
            if vtype not in self._CREATE_TYPES:
                raise ValueError(f"{col}: unknown type {var.get('type')!r}.")
            duck, measure, needs_cats = self._CREATE_TYPES[vtype]
            value_labels = None
            if needs_cats:
                cats = var.get("categories") or []
                if vtype == "binary":
                    if len(cats) != 2:
                        raise ValueError(f"{col}: a binary variable has exactly two categories.")
                elif len(cats) < 2:
                    raise ValueError(f"{col}: add at least two categories.")
                codes: list[int] = []
                value_labels = {}
                for cat in cats:
                    code, label = cat.get("code"), str(cat.get("label") or "").strip()
                    if not isinstance(code, int) or isinstance(code, bool):
                        raise ValueError(f"{col}: category codes must be whole numbers.")
                    if code in codes:
                        raise ValueError(f"{col}: a category code is used more than once.")
                    if not label:
                        raise ValueError(f"{col}: every category needs a label.")
                    codes.append(code)
                    value_labels[str(code)] = label
                if vtype == "ordinal" and any(b <= a for a, b in zip(codes, codes[1:])):
                    raise ValueError(f"{col}: ordinal codes must increase in the order listed.")
            specs.append((col, str(var.get("label") or "").strip(), duck, measure, value_labels, vtype))

        ds = self._next_free_name(sanitize_table_name(name))
        cols_sql = ", ".join(f'"{col}" {duck}' for col, _l, duck, _m, _v, _k in specs)
        self.conn.execute(f'CREATE TABLE "{ds}" ({cols_sql})')
        extra: dict[str, dict] = {}
        for col, label, _duck, measure, value_labels, kind in specs:
            info: dict = {"label": label or col, "value_labels": value_labels, "kind": kind}
            if measure:
                info["measure"] = measure
            extra[col] = info
        self._sync_var_metadata(ds, extra)
        for key, value in (("label", name), ("original_vars", json.dumps(extra))):
            self.conn.execute(
                "INSERT INTO dataset_state (dataset_id, key, value) VALUES (?, ?, ?) "
                "ON CONFLICT (dataset_id, key) DO UPDATE SET value = excluded.value",
                [ds, key, value],
            )
        n = len(specs)
        self._log_op(ds, "create",
                     f"* Created dataset {ds} by hand ({n} variable{'' if n == 1 else 's'})")
        self._snapshot_original(ds)
        self._bump_version(ds)
        return self.meta(ds)

    def register_project_dataset(self, df: pd.DataFrame, base: str,
                                 extra: dict[str, dict] | None = None,
                                 user_missing: dict[str, list[dict]] | None = None,
                                 syntax: list[str] | None = None) -> str:
        """Register a dataset read from a project file, with its metadata and log.

        Uses ``base`` as the id when it is free, otherwise the next free name.
        """
        name = self._register_df(df, sanitize_table_name(str(base)) or "dataset")
        self._sync_var_metadata(name, extra)
        if user_missing:
            self.conn.execute(
                "INSERT INTO dataset_state (dataset_id, key, value) VALUES (?, 'user_missing', ?) "
                "ON CONFLICT (dataset_id, key) DO UPDATE SET value = excluded.value",
                [name, json.dumps(user_missing)],
            )
        for line in syntax or []:
            self._log_op(name, "project", line)
        self._log_op(name, "project", f"* Opened from project file as {name}.")
        self._snapshot_original(name)
        self._bump_version(name)
        return name

    def replace_dataframe(self, dataset_id: str, df, log: str | None = None,
                          extra: dict[str, dict] | None = None,
                          user_missing: dict[str, list[dict]] | None = None) -> dict:
        """Replace a dataset's contents with a DataFrame (same id, new schema).

        Used by the tidyr-backed long<->wide reshape recipes. The new table is
        built under a temporary name first, so a frame DuckDB cannot store
        leaves the original table, variables and version untouched.
        ``extra`` seeds variable metadata (see ``_sync_var_metadata``) and
        ``user_missing``, when given, replaces the stored user-missing spec.
        """
        self._validate_id(dataset_id)
        tmp = self._next_free_name(f"__replace_{dataset_id}")
        self.conn.register("__reshape_view", df)
        try:
            try:
                self.conn.execute(f'CREATE TABLE "{tmp}" AS SELECT * FROM __reshape_view')
            except Exception:
                self.conn.execute(f'DROP TABLE IF EXISTS "{tmp}"')
                raise
        finally:
            self.conn.unregister("__reshape_view")
        self.conn.execute(f'DROP TABLE IF EXISTS "{dataset_id}"')
        self.conn.execute(f'ALTER TABLE "{tmp}" RENAME TO "{dataset_id}"')
        self.conn.execute("DELETE FROM dataset_vars WHERE dataset_id = ?", [dataset_id])
        self._sync_var_metadata(dataset_id, extra)
        if user_missing is not None:
            self._write_user_missing(dataset_id, user_missing)
        if log:
            self._log_op(dataset_id, "pivot", log)
        self._bump_version(dataset_id)
        return self.meta(dataset_id)

    def variable_metadata(self, dataset_id: str) -> dict[str, dict]:
        """Per-variable label / measure / value labels / kind, keyed by name."""
        self._validate_id(dataset_id)
        out: dict[str, dict] = {}
        for name, label, measure, vl, kind in self.conn.execute(
            "SELECT name, label, measure, value_labels, kind FROM dataset_vars "
            "WHERE dataset_id = ?", [dataset_id]
        ).fetchall():
            out[name] = {"label": label, "measure": measure, "kind": kind,
                         "value_labels": json.loads(vl) if vl else None}
        return out

    def _write_user_missing(self, dataset_id: str, spec: dict[str, list[dict]]):
        """Store the user-missing spec without logging (a carried-over copy)."""
        self.conn.execute(
            "INSERT INTO dataset_state (dataset_id, key, value) VALUES (?, 'user_missing', ?) "
            "ON CONFLICT (dataset_id, key) DO UPDATE SET value = excluded.value",
            [dataset_id, json.dumps(spec)],
        )

    def clone_dataset(self, dataset_id: str, base: str) -> str:
        """Copy a dataset (structure, variable metadata and case settings) under a new name.

        Used by pipelines so destructive prep steps run on a copy. The copy keeps Select Cases,
        Weight Cases, Split File, the multiple-imputation setting, user-missing codes and
        multiple-response sets: without them its analyses would count other cases.
        """
        self._validate_id(dataset_id)
        name = self._next_free_name(sanitize_table_name(str(base)) or f"{dataset_id}_copy")
        self.conn.execute(f'CREATE TABLE "{name}" AS SELECT * FROM "{dataset_id}"')
        rows = self.conn.execute(
            "SELECT name, label, measure, value_labels, kind FROM dataset_vars WHERE dataset_id = ?",
            [dataset_id],
        ).fetchall()
        for col, label, measure, value_labels, kind in rows:
            self.conn.execute(
                "INSERT INTO dataset_vars (dataset_id, name, label, measure, value_labels, kind) "
                "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (dataset_id, name) DO NOTHING",
                [name, col, label, measure, value_labels, kind],
            )
        import mr_sets
        mr_sets.copy_to(self, dataset_id, name)
        kept = [k for k in ("select", "weight", "split", "imputation", "user_missing") if self.get_state(dataset_id, k)]
        for key in kept:
            self.conn.execute(
                "INSERT INTO dataset_state (dataset_id, key, value) VALUES (?, ?, ?) "
                "ON CONFLICT (dataset_id, key) DO UPDATE SET value = excluded.value",
                [name, key, self.get_state(dataset_id, key)],
            )
        self._bump_version(name)
        self._log_op(name, "clone", f"* Clone of {dataset_id}" + (f", with its settings: {', '.join(kept)}" if kept else ""))
        return name

    def _sync_var_metadata(self, dataset_id: str, extra: dict[str, dict] | None = None):
        """Seed metadata rows for new columns (label=name, inferred measure).

        Existing rows keep what the user set. A field is overwritten only when
        the caller supplies it through ``extra``.
        """
        rows = self._describe(dataset_id)
        for col_name, col_type, *_ in rows:
            info = (extra or {}).get(col_name) or {}
            label = info.get("label")
            measure = info.get("measure")
            kind = info.get("kind")
            value_labels = info.get("value_labels")
            vl_json = json.dumps(value_labels) if value_labels else None
            self.conn.execute(
                """
                INSERT INTO dataset_vars (dataset_id, name, label, measure, value_labels, kind)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (dataset_id, name) DO UPDATE SET
                    label = COALESCE(?, dataset_vars.label),
                    measure = COALESCE(?, dataset_vars.measure),
                    value_labels = COALESCE(?, dataset_vars.value_labels),
                    kind = COALESCE(?, dataset_vars.kind)
                """,
                [dataset_id, col_name,
                 label or col_name,
                 measure or _MEASURE_BY_TYPE.get(col_type.upper(), "nominal"),
                 vl_json, kind,
                 label, measure, vl_json, kind],
            )

    def _prune_stale_vars(self, dataset_id: str):
        """Drop metadata rows for columns the table no longer has, so a later
        rename cannot collide with a stale (dataset_id, name) key."""
        current = sorted(self._column_set(dataset_id))
        if current:
            marks = ", ".join("?" for _ in current)
            self.conn.execute(
                f"DELETE FROM dataset_vars WHERE dataset_id = ? AND name NOT IN ({marks})",
                [dataset_id, *current],
            )
        else:
            self.conn.execute("DELETE FROM dataset_vars WHERE dataset_id = ?", [dataset_id])

    def _log_op(self, dataset_id: str, op: str, syntax: str):
        self.conn.execute(
            "INSERT INTO dataset_ops (dataset_id, op, syntax) VALUES (?, ?, ?)",
            [dataset_id, op, syntax],
        )
        import audit_trail

        audit_trail.append(self.conn, f"data:{op}", syntax, dataset_id)

    def _rebuild(self, dataset_id: str, select_sql: str, params: list | None = None):
        """Atomically replace a table with the result of a SELECT.

        `select_sql` must reference the source table as {src} (a formatted
        placeholder), because DuckDB forbids reading and replacing the same
        table name in one statement.
        """
        tmp = f"__rebuild_{dataset_id}"
        self.conn.execute(f'ALTER TABLE "{dataset_id}" RENAME TO "{tmp}"')
        try:
            self.conn.execute(
                f'CREATE TABLE "{dataset_id}" AS ' + select_sql.replace("{src}", f'"{tmp}"'),
                params or [],
            )
        except Exception:
            self.conn.execute(f'ALTER TABLE "{tmp}" RENAME TO "{dataset_id}"')
            raise
        self.conn.execute(f'DROP TABLE "{tmp}"')

    def _compact_rows(self, dataset_id: str):
        """Renumber rows 0..n-1 in their current order.

        DuckDB keeps a deleted row's rowid as a gap, but spreadsheet edits
        (update_cells) and delete_rows address rows by position, which is
        rowid only while rowids have no gaps. Call after deleting rows.
        """
        n, top = self.conn.execute(
            f'SELECT COUNT(*), MAX(rowid) FROM "{dataset_id}"'
        ).fetchone()
        if n and top is not None and top + 1 != n:
            self._rebuild(dataset_id, "SELECT * FROM {src} ORDER BY rowid")

    def _check_user_sql(self, dataset_id: str, select_sql: str):
        """Reject user SQL that is not a single SELECT over datasets (sql_guard)."""
        allowed = (set(self._table_names()) - _META_TABLES) | {dataset_id}
        check_select(self.conn, select_sql.replace("{src}", f'"{dataset_id}"'), allowed)

    _SQL_TOKEN = re.compile(r"""'(?:[^']|'')*'|"(?:[^"]|"")*"|[A-Za-z_][A-Za-z0-9_]*""")

    def _quote_reserved_columns(self, dataset_id: str, expr: str) -> str:
        """``expr`` with bare column names that are reserved SQL words (group,
        order, end ...) put in double quotes. String literals and names that
        are already quoted are left alone."""
        reserved = {r[0].lower() for r in self.conn.execute(
            "SELECT keyword_name FROM duckdb_keywords() WHERE keyword_category = 'reserved'").fetchall()}
        cols = {c.lower(): c for c in self._columns(dataset_id) if c.lower() in reserved}
        if not cols:
            return expr

        def repl(m):
            tok = m.group(0)
            if tok[0] in "'\"":
                return tok
            col = cols.get(tok.lower())
            if col is None:
                return tok
            return '"' + col.replace('"', '""') + '"'

        return self._SQL_TOKEN.sub(repl, expr)

    def _user_condition(self, dataset_id: str, expr: str, template: str) -> str:
        """The user's condition, checked inside ``template`` (which holds
        ``{expr}`` and ``{src}``). If it does not parse only because it names
        a column called after a reserved word, the quoted form is used."""
        try:
            self._check_user_sql(dataset_id, template.replace("{expr}", expr))
            return expr
        except ValueError as exc:
            quoted = self._quote_reserved_columns(dataset_id, expr)
            if quoted == expr or not str(exc).startswith("SQL syntax error"):
                raise
            try:
                self._check_user_sql(dataset_id, template.replace("{expr}", quoted))
            except ValueError:
                raise exc from None
            return quoted

    # ------------------------------------------------------------------
    # dataset listing / meta
    # ------------------------------------------------------------------

    def list_datasets(self) -> list[dict]:
        out = []
        hand_made = {r[0] for r in self.conn.execute(
            "SELECT DISTINCT dataset_id FROM dataset_ops WHERE op = 'create'").fetchall()}
        for name in self._table_names():
            if name.startswith("__") or name in _META_TABLES:
                continue
            n = self.conn.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
            n_vars = len(self._describe(name))
            out.append(
                {
                    "id": name,
                    "label": self._label_for(name),
                    "n": n,
                    "n_vars": n_vars,
                    "source": "builtin" if name in self.builtin_names else "imported",
                    "default": bool((self._registry.get(name) or {}).get("default")),
                    "hand_made": name in hand_made,
                    **self._provenance(name),
                }
            )
        return sorted(out, key=lambda d: (d["source"] != "builtin", d["label"].lower()))

    def meta(self, dataset_id: str) -> dict:
        self._validate_id(dataset_id)
        rows = self._describe(dataset_id)
        n = self.conn.execute(f'SELECT COUNT(*) FROM "{dataset_id}"').fetchone()[0]
        user_missing = self.user_missing(dataset_id)
        variables = []
        for name, dtype, *_ in rows:
            label, measure, value_labels, kind = name, "nominal", None, None
            meta_row = self.conn.execute(
                "SELECT label, measure, value_labels, kind FROM dataset_vars "
                "WHERE dataset_id = ? AND name = ?",
                [dataset_id, name],
            ).fetchone()
            if meta_row:
                label, measure, value_labels, kind = meta_row
                if value_labels:
                    value_labels = json.loads(value_labels)
            missing = None
            if n <= 1_000_000:
                missing = self.conn.execute(
                    f'SELECT COUNT(*) FROM "{dataset_id}" WHERE "{name}" IS NULL'
                ).fetchone()[0]
            variables.append(
                {
                    "name": name,
                    "type": dtype,
                    "label": label,
                    "measure": measure,
                    "kind": kind or infer_kind(dtype, measure),
                    "value_labels": value_labels,
                    "missing": missing,
                    "user_missing": user_missing.get(name),
                }
            )
        return {"id": dataset_id, "label": self._label_for(dataset_id), "n": n,
                "variables": variables, **self._provenance(dataset_id)}

    def sql_functions(self, query: str = "", limit: int = 1500) -> dict:
        """Return a curated, searchable list of scalar / aggregate / window
        functions available in the SQL console."""
        q = (query or "").strip().lower()
        rows = self.conn.execute(
            "SELECT DISTINCT function_name, function_type FROM duckdb_functions()"
        ).fetchall()
        bucket: dict[str, set[str]] = {"scalar": set(), "aggregate": set(), "window": set()}
        for name, ftype in rows:
            if not name or ftype not in ("scalar", "aggregate"):
                continue
            if name.lower() in WINDOW_FUNCS:
                bucket["window"].add(name)
            else:
                bucket[ftype].add(name)
        entries = []
        for ftype, names in bucket.items():
            if q:
                names = {n for n in names if q in n.lower()}
            for name in sorted(names)[:limit]:
                entries.append({"name": name, "type": ftype})
        return {"count": len(entries), "functions": entries}

    def _snapshot_original(self, dataset_id: str):
        """Save the import-time state so the dataset can be reset later."""
        snap = f"__orig_{dataset_id}"
        self.conn.execute(f'DROP TABLE IF EXISTS "{snap}"')
        self.conn.execute(
            f'CREATE TABLE "{snap}" AS SELECT * FROM "{dataset_id}"'
        )

    def builtin_original_df(self, dataset_id: str) -> pd.DataFrame:
        """A built-in dataset's data as the app ships it (read the way the store reads it)."""
        self._validate_id(dataset_id)
        if dataset_id not in self.builtin_names:
            raise ValueError(f"'{dataset_id}' is not a built-in dataset")
        synthetic = getattr(self, "_synthetic", {}).get(dataset_id)
        with self._conn_lock:
            if synthetic is not None:
                self.conn.register("__orig_view", synthetic[0])
                try:
                    return self.conn.execute("SELECT * FROM __orig_view").fetchdf()
                finally:
                    self.conn.unregister("__orig_view")
            csv_file = EMBEDDED_DATASETS_DIR / f"{dataset_id}.csv"
            if not csv_file.exists():
                csv_file = self.legacy_dir / f"{dataset_id}.csv"
            return self.conn.execute("SELECT * FROM read_csv_auto(?)", [str(csv_file)]).fetchdf()

    def builtin_is_original(self, dataset_id: str) -> bool:
        """Whether a built-in dataset still holds the data it ships with (its definitions aside)."""
        return same_frame(self.get_df(dataset_id), self.builtin_original_df(dataset_id))

    def reset(self, dataset_id: str) -> dict:
        """Reset a dataset to its import-time state (or re-read builtin CSV).

        The ops log remains as a record; version bumps so cached results
        invalidate.
        """
        self._validate_id(dataset_id)
        synthetic = getattr(self, "_synthetic", {}).get(dataset_id)
        if synthetic is not None:
            self.conn.register("__syn_view", synthetic[0])
            self.conn.execute(f'CREATE OR REPLACE TABLE "{dataset_id}" AS SELECT * FROM __syn_view')
            self.conn.unregister("__syn_view")
        elif dataset_id in self.builtin_names:
            csv_file = EMBEDDED_DATASETS_DIR / f"{dataset_id}.csv"
            if not csv_file.exists():
                csv_file = self.legacy_dir / f"{dataset_id}.csv"
            if not csv_file.exists():
                raise ValueError(f"Original CSV not found for builtin '{dataset_id}'")
            self.conn.execute(
                f'CREATE OR REPLACE TABLE "{dataset_id}" AS SELECT * FROM read_csv_auto(?)',
                [str(csv_file)],
            )
        else:
            snap = f"__orig_{dataset_id}"
            has_snap = self.conn.execute(
                "SELECT COUNT(*) FROM information_schema.tables "
                "WHERE table_schema = 'main' AND table_name = ?",
                [snap],
            ).fetchone()[0]
            if not has_snap:
                raise ValueError(
                    f"No original snapshot for '{dataset_id}' (reset is available "
                    "for datasets imported after this update)."
                )
            self.conn.execute(
                f'CREATE OR REPLACE TABLE "{dataset_id}" AS SELECT * FROM "{snap}"'
            )
        extra = (self._registry.get(dataset_id) or {}).get("variables")
        if synthetic is not None:
            extra = synthetic[1]
        elif dataset_id not in self.builtin_names:
            saved = self.conn.execute(
                "SELECT value FROM dataset_state WHERE dataset_id = ? AND key = 'original_vars'",
                [dataset_id],
            ).fetchone()
            if saved and saved[0]:
                extra = json.loads(saved[0])
        if extra:
            # Restore the original metadata exactly: drop every row (stale
            # names, later edits in Variable View) and seed from the original.
            self.conn.execute("DELETE FROM dataset_vars WHERE dataset_id = ?", [dataset_id])
        else:
            self._prune_stale_vars(dataset_id)
        self._sync_var_metadata(dataset_id, extra)
        self._log_op(dataset_id, "reset", "RESET DATASET TO ORIGINAL STATE.")
        self._bump_version(dataset_id)
        return self.meta(dataset_id)

    def add_column(self, dataset_id: str, name: str, dtype: str = "VARCHAR") -> dict:
        """Add a new (empty) column to a dataset."""
        self._validate_id(dataset_id)
        col = sanitize_table_name(name)
        if not col or col in self._column_set(dataset_id):
            raise ValueError(f"Invalid or duplicate column name: {name!r}")
        duck_type = dtype.upper() if dtype.upper() in ("VARCHAR", "DOUBLE", "BIGINT", "BOOLEAN", "DATE") else "VARCHAR"
        self.conn.execute(f'ALTER TABLE "{dataset_id}" ADD COLUMN "{col}" {duck_type}')
        self._sync_var_metadata(dataset_id)
        self._log_op(dataset_id, "add_variable", f"ADD VARIABLE {col} ({duck_type}).")
        self._bump_version(dataset_id)
        return self.meta(dataset_id)

    def save_computed_columns(self, dataset_id: str, columns: list[dict], expect_version: int | None = None) -> list[dict]:
        """Append an analysis's per-row results (residuals, ...) as new variables.

        ``columns`` holds ``{"prefix", "label", "values"}``, with one value per row in
        the order ``get_df`` returned them. Names follow SPSS (``RES_1``, then
        ``RES_2``). Undoable like a spreadsheet edit. Refused when the dataset changed
        since the analysis read it, because the rows might no longer line up.
        """
        import pandas as pd

        with self._conn_lock:
            self._validate_id(dataset_id)
            if expect_version is not None and self.version(dataset_id) != expect_version:
                raise ValueError("the dataset changed while the analysis ran")
            n = self.conn.execute(f'SELECT COUNT(*) FROM "{dataset_id}"').fetchone()[0]
            taken = {c.lower() for c in self._column_set(dataset_id)}
            frame: dict[str, list] = {}
            saved: list[dict] = []
            k = 1
            while any(f"{c['prefix']}_{k}".lower() in taken for c in columns):
                k += 1
            for c in columns:
                if len(c["values"]) != n:
                    raise ValueError(f"expected {n} values for {c['prefix']}, got {len(c['values'])}")
                name = f"{c['prefix']}_{k}"
                frame[name] = c["values"]
                saved.append({"name": name, "label": c["label"]})
            new = pd.DataFrame(frame, dtype="float64")
            self.mark(dataset_id)
            view = f"__save_{dataset_id}"
            self.conn.register(view, new)
            try:
                self._rebuild(dataset_id, f'SELECT * FROM {{src}} POSITIONAL JOIN "{view}"')
            finally:
                self.conn.unregister(view)
            self._sync_var_metadata(dataset_id, {s["name"]: {"label": s["label"], "measure": "scale"} for s in saved})
            self._log_op(dataset_id, "save_columns",
                         "SAVE " + ", ".join(f'{s["name"]} ("{s["label"]}")' for s in saved) + ".")
            self._bump_version(dataset_id)
        return saved

    def delete_dataset(self, dataset_id: str):
        self._validate_id(dataset_id)
        self.conn.execute(f'DROP TABLE "{dataset_id}"')
        self.conn.execute(f'DROP TABLE IF EXISTS "__orig_{dataset_id}"')
        self.conn.execute("DELETE FROM dataset_vars WHERE dataset_id = ?", [dataset_id])
        self.conn.execute("DELETE FROM dataset_ops WHERE dataset_id = ?", [dataset_id])
        # All state goes (label, weight, filter, split, ...), so a new dataset
        # created later under the same id starts clean.
        self.conn.execute("DELETE FROM dataset_state WHERE dataset_id = ?", [dataset_id])
        # The history goes too: a dataset created later under this id must not undo into this one.
        for stack in (self._undo.pop(dataset_id, []), self._redo.pop(dataset_id, []),
                      self._checkpoints.pop(dataset_id, [])):
            for table in stack:
                self.conn.execute(f'DROP TABLE IF EXISTS "{table}"')
        self._mr_snaps.pop(dataset_id, None)
        self._mr_rev.pop(dataset_id, None)
        self._def_snaps.pop(dataset_id, None)

    # ------------------------------------------------------------------
    # variables metadata
    # ------------------------------------------------------------------

    def update_variables(self, dataset_id: str, variables: list[dict]):
        self._validate_id(dataset_id)
        meta_vars = self.meta(dataset_id)["variables"]
        known = {v["name"] for v in meta_vars}
        types = {v["name"]: str(v["type"]) for v in meta_vars}
        auto = self._auto_typed(dataset_id)
        for var in variables:
            name = var.get("name")
            if name not in known:
                raise ValueError(f"Unknown column: {name}")
            label = var.get("label")
            measure = var.get("measure")
            if measure is not None and measure not in ("nominal", "ordinal", "scale"):
                raise ValueError(f"Bad measure level: {measure}")
            kind = var.get("kind")
            if kind is not None and kind not in VAR_KINDS:
                raise ValueError(f"Bad variable type: {kind}")
            if kind is not None:
                # The type sets the measure the analyses read.
                measure = MEASURE_FOR_KIND[kind] or measure
            assignments = ["label = COALESCE(?, label)", "measure = COALESCE(?, measure)"]
            params: list = [label, measure]
            if kind is not None:
                assignments.append("kind = ?")
                params.append(kind)
            elif measure is not None:
                # A measure set on its own: the type is inferred from it again.
                assignments.append("kind = NULL")
            value_labels = var.get("value_labels", None)
            if "value_labels" in var:
                if value_labels is not None and not isinstance(value_labels, dict):
                    raise ValueError("value_labels must be an object of code -> label")
                assignments.append("value_labels = ?")
                params.append(json.dumps(value_labels) if value_labels else None)
            params.extend([dataset_id, name])
            self.conn.execute(
                "UPDATE dataset_vars SET " + ", ".join(assignments) +
                " WHERE dataset_id = ? AND name = ?",
                params,
            )
            if measure is not None or kind is not None:
                auto.discard(name)  # the user chose: the type no longer follows the contents
            # Continuous (scale) on a text column that holds only numbers: store numbers,
            # or analyses and the spreadsheet keep treating them as text.
            if (measure == "scale" and types[name].upper().startswith("VARCHAR")
                    and self._all_numeric(dataset_id, name)):
                self._to_double(dataset_id, name)
            if label:
                self._log_op(dataset_id, "variable_label",
                             f'VARIABLE LABELS {name} "{label}".')
            if value_labels:
                pairs = ", ".join(f'{k} "{v}"' for k, v in value_labels.items())
                self._log_op(dataset_id, "value_labels",
                             f"VALUE LABELS {name} {pairs}.")
        missing_updates = {
            var.get("name"): var.get("user_missing")
            for var in variables if "user_missing" in var
        }
        if missing_updates:
            spec = self.user_missing(dataset_id)
            for name, ranges in missing_updates.items():
                if ranges:
                    clean = []
                    for r in ranges:
                        lo = r.get("lo")
                        hi = r.get("hi", lo)
                        if lo is None:
                            continue
                        clean.append({"lo": lo, "hi": hi})
                    if clean:
                        spec[name] = clean
                    else:
                        spec.pop(name, None)
                else:
                    spec.pop(name, None)
            self._store_user_missing(dataset_id, spec)
        self._auto_typed_set(dataset_id, auto)
        self._bump_version(dataset_id)
        return self.meta(dataset_id)

    # ------------------------------------------------------------------
    # imports
    # ------------------------------------------------------------------

    def import_file(self, raw: bytes, filename: str, options: dict | None = None) -> dict:
        """Import a data file. ``options`` (data_io.py): an Excel/ODS ``sheet`` and
        ``range``, or a text file's ``delimiter``, ``decimal``, ``thousands``,
        ``encoding``, ``missing`` and ``header``."""
        import data_io

        options = options or {}
        stem = sanitize_table_name(Path(filename).stem)
        ext = Path(filename).suffix.lower()
        if ext and ext not in data_io.READABLE and ext != ".xls":
            raise ValueError(f"cannot read {ext} files; readable: {', '.join(data_io.READABLE)}")
        with tempfile.NamedTemporaryFile(suffix=ext or ".csv", delete=False) as tmp:
            tmp.write(raw)
            tmp_path = tmp.name
        import_notes: list[str] = []
        try:
            if ext in (".sav", ".zsav"):
                # Read the raw codes so the declared user-missing values can be
                # recorded, then blank them exactly as SPSS does in analyses.
                df, sav_meta = pyreadstat.read_sav(tmp_path, user_missing=True)
                user_missing = _apply_user_missing(df, sav_meta.missing_ranges or {})
                extra = {}
                for name in df.columns:
                    extra[name] = {
                        "label": sav_meta.column_names_to_labels.get(name),
                        "measure": sav_meta.variable_measure.get(name) or None,
                        "value_labels": (
                            {str(k): v for k, v in
                             sav_meta.variable_value_labels.get(name, {}).items()}
                            or None
                        ),
                    }
                name = self._register_df(df, stem)
                self._sync_var_metadata(name, extra)
                if user_missing:
                    self._store_user_missing(name, user_missing)
                import mr_sets
                sets, import_notes = mr_sets.from_sav(
                    getattr(sav_meta, "mr_sets", None) or {}, self._columns(name),
                    mr_sets.read_records(raw))
                import_notes = mr_sets.store_imported(self, name, sets, import_notes)
            elif ext in (".csv", ".tsv", ".txt", "") and not data_io.has_text_options(options) and ext != ".tsv":
                name = self._next_free_name(stem)
                self.conn.execute(
                    f'CREATE TABLE "{name}" AS SELECT * FROM read_csv_auto(?)', [tmp_path]
                )
                self._sync_var_metadata(name)
            elif ext == ".xls":
                raise ValueError("old .xls workbooks cannot be read; save the file as .xlsx")
            else:
                df, extra, user_missing = data_io.read(tmp_path, ext, options)
                if df.empty and not len(df.columns):
                    raise ValueError("the file has no data")
                name = self._register_df(df, stem)
                self._sync_var_metadata(name, extra or None)
                if user_missing:
                    self._store_user_missing(name, user_missing)
        finally:
            os.unlink(tmp_path)
        self._log_op(name, "import", f"GET FILE = '{filename}'.")
        self._snapshot_original(name)
        out = self.meta(name)
        if import_notes:
            out["import_notes"] = import_notes
        return out

    # ------------------------------------------------------------------
    # transforms
    # ------------------------------------------------------------------

    def _column_set(self, dataset_id: str) -> set[str]:
        return {row[0] for row in self._describe(dataset_id)}

    def _columns(self, dataset_id: str) -> list[str]:
        """The columns in table order (a rebuild must keep it; a set would shuffle it)."""
        return [row[0] for row in self._describe(dataset_id)]

    def _col_type(self, dataset_id: str, column: str) -> str:
        for name, dtype, *_ in self._describe(dataset_id):
            if name == column:
                return dtype.upper()
        return ""

    def _require_numeric(self, dataset_id: str, columns: list[str]):
        for col in columns:
            if col not in self._column_set(dataset_id):
                raise ValueError(f"Unknown column: {col}")
            if not is_numeric_type(self._col_type(dataset_id, col)):
                raise ValueError(f"Column is not numeric: {col}")

    def transform(self, dataset_id: str, ops: list[dict]) -> dict:
        self._validate_id(dataset_id)
        target_id = dataset_id
        for op in ops:
            kind = op.get("op")
            if kind == "filter":
                expr = op.get("expr")
                if not expr:
                    raise ValueError("filter requires 'expr'")
                expr = self._user_condition(dataset_id, expr, "SELECT * FROM {src} WHERE {expr}")
                select_sql = f"SELECT * FROM {{src}} WHERE {expr}"
                self._rebuild(dataset_id, select_sql)
                self._log_op(dataset_id, "filter", f"FILTER CASES WHERE {expr}.")
            elif kind == "drop_columns":
                cols = op.get("columns") or []
                drop = {c for c in cols if c in self._column_set(dataset_id)}
                keep = [c for c in self._columns(dataset_id) if c not in drop]
                if not keep:
                    raise ValueError("Cannot drop all columns")
                self._imputation_dropped(dataset_id, drop)
                keep_sql = ", ".join(f'"{c}"' for c in keep)
                self._rebuild(dataset_id, f"SELECT {keep_sql} FROM {{src}}")
                if drop:
                    self.conn.execute(
                        "DELETE FROM dataset_vars WHERE dataset_id = ? AND name IN "
                        f"({','.join('?' * len(drop))})",
                        [dataset_id, *drop],
                    )
                import mr_sets
                for gone in drop:
                    mr_sets.on_delete(self, dataset_id, gone)
                self._log_op(dataset_id, "drop_columns",
                             f"DELETE VARIABLES {' '.join(sorted(drop))}.")
            elif kind == "rename_column":
                column = op.get("column")
                to = op.get("to") or op.get("new_name")
                if column not in self._column_set(dataset_id):
                    raise ValueError(f"Unknown column: {column}")
                new_name = sanitize_table_name(str(to or ""))
                if not new_name:
                    raise ValueError("rename_column requires a non-empty 'to'")
                if new_name in self._column_set(dataset_id):
                    raise ValueError(f"Column already exists: {new_name}")
                # Metadata first: a stale row for the new name (left by an
                # undo) must not make the rename fail half-way.
                self.conn.execute(
                    "DELETE FROM dataset_vars WHERE dataset_id = ? AND name = ?",
                    [dataset_id, new_name],
                )
                self.conn.execute(
                    "UPDATE dataset_vars SET name = ? WHERE dataset_id = ? AND name = ?",
                    [new_name, dataset_id, column],
                )
                try:
                    self.conn.execute(
                        f'ALTER TABLE "{dataset_id}" RENAME COLUMN "{column}" TO "{new_name}"'
                    )
                except Exception:
                    self.conn.execute(
                        "UPDATE dataset_vars SET name = ? WHERE dataset_id = ? AND name = ?",
                        [column, dataset_id, new_name],
                    )
                    raise
                import mr_sets
                mr_sets.on_rename(self, dataset_id, column, new_name)
                self._imputation_renamed(dataset_id, column, new_name)
                self._auto_typed_renamed(dataset_id, column, new_name)
                self._log_op(dataset_id, "rename_column",
                             f"RENAME {column} TO {new_name}.")
            elif kind == "add_column":
                name = sanitize_table_name(str(op.get("name") or op.get("column") or ""))
                if not name:
                    raise ValueError("add_column requires 'name'")
                if name in self._column_set(dataset_id):
                    raise ValueError(f"Column already exists: {name}")
                requested = str(op.get("dtype", "VARCHAR")).upper()
                # AUTO (a column added in the spreadsheet): numeric until text is
                # typed into it; its type follows what it holds (_retype_auto).
                auto = requested == "AUTO"
                duck_type = (
                    "DOUBLE" if auto else requested
                    if requested in ("VARCHAR", "DOUBLE", "BIGINT", "BOOLEAN", "DATE", "INTEGER")
                    else "VARCHAR"
                )
                self.conn.execute(
                    f'ALTER TABLE "{dataset_id}" ADD COLUMN "{name}" {duck_type}'
                )
                if auto:
                    self._auto_typed_set(dataset_id, self._auto_typed(dataset_id) | {name})
                self._sync_var_metadata(dataset_id)
                self._log_op(dataset_id, "add_column", f"ADD VARIABLE {name} ({duck_type}).")
            elif kind == "insert_rows":
                count = int(op.get("count") or 1)
                if count < 1:
                    raise ValueError("insert_rows requires count >= 1")
                at = op.get("at")
                total = self.conn.execute(f'SELECT COUNT(*) FROM "{dataset_id}"').fetchone()[0]
                if at is not None and not 0 <= int(at) <= total:
                    raise ValueError(f"insert_rows: 'at' must be between 0 and {total}")
                if at is None or int(at) == total:
                    ncols = len(self._column_set(dataset_id))
                    nulls = ", ".join(["NULL"] * ncols)
                    self.conn.execute(
                        f'INSERT INTO "{dataset_id}" SELECT {nulls} FROM range(?)',
                        [count],
                    )
                else:
                    # Blank rows before position `at` (0-based): the rows from
                    # `at` on move down; rowids stay gap-free.
                    self._compact_rows(dataset_id)
                    at = int(at)
                    cols = self._describe(dataset_id)
                    col_sql = ", ".join(f'"{c[0]}"' for c in cols)
                    nulls = ", ".join(f'CAST(NULL AS {c[1]}) AS "{c[0]}"' for c in cols)
                    self._rebuild(
                        dataset_id,
                        f"SELECT {col_sql} FROM ("
                        f"SELECT {col_sql}, CASE WHEN rowid < {at} THEN rowid "
                        f"ELSE rowid + {count} END AS __pos FROM {{src}} "
                        f"UNION ALL SELECT {nulls}, {at} + range AS __pos FROM range({count})"
                        f") ORDER BY __pos",
                    )
                self._log_op(dataset_id, "insert_rows", f"INSERT {count} ROW(S).")
            elif kind == "delete_rows":
                rowids = [int(r) for r in (op.get("rowids") or [])]
                if not rowids:
                    raise ValueError("delete_rows requires 'rowids'")
                placeholders = ",".join("?" * len(rowids))
                self.conn.execute(
                    f'DELETE FROM "{dataset_id}" WHERE rowid IN ({placeholders})',
                    rowids,
                )
                self._compact_rows(dataset_id)
                self._log_op(dataset_id, "delete_rows", f"DELETE {len(rowids)} ROW(S).")
            elif kind == "select_columns":
                cols = op.get("columns") or []
                missing = [c for c in cols if c not in self._column_set(dataset_id)]
                if missing:
                    raise ValueError(f"Unknown columns: {missing}")
                if not cols:
                    raise ValueError("select_columns requires non-empty 'columns'")
                self._imputation_dropped(dataset_id, self._column_set(dataset_id) - set(cols))
                cols_sql = ", ".join(f'"{c}"' for c in cols)
                self._rebuild(dataset_id, f"SELECT {cols_sql} FROM {{src}}")
                self._log_op(dataset_id, "select_columns",
                             f"KEEP VARIABLES {' '.join(cols)}.")
            elif kind == "recode":
                column = op.get("column")
                mapping = op.get("mapping") or {}
                into_new = op.get("into_new") or ""
                if column not in self._column_set(dataset_id):
                    raise ValueError(f"Unknown column: {column}")
                if into_new and into_new in self._column_set(dataset_id):
                    raise ValueError(f"Column already exists: {into_new} (drop it first)")
                cases, params = [], []
                for old, new in mapping.items():
                    cases.append(f'WHEN "{column}" = ? THEN ?')
                    params.extend([old, new])
                if not cases:
                    raise ValueError("recode requires non-empty 'mapping'")
                case_sql = " ".join(cases)
                if into_new:
                    cols_sql = ", ".join(f'"{c}"' for c in self._columns(dataset_id))
                    self._rebuild(
                        dataset_id,
                        f'SELECT {cols_sql}, CASE {case_sql} '
                        f'ELSE CAST("{column}" AS VARCHAR) END AS "{into_new}" '
                        f"FROM {{src}}",
                        params,
                    )
                    self._sync_var_metadata(dataset_id)
                    self._log_op(
                        dataset_id, "recode",
                        f"RECODE {column} ({' '.join(f'{k}={v}' for k, v in mapping.items())}) "
                        f"INTO {into_new}.",
                    )
                else:
                    self._rebuild(
                        dataset_id,
                        f'SELECT * REPLACE (CASE {case_sql} '
                        f'ELSE CAST("{column}" AS VARCHAR) END AS "{column}") '
                        f"FROM {{src}}",
                        params,
                    )
                    self._log_op(
                        dataset_id, "recode",
                        f"RECODE {column} ({' '.join(f'{k}={v}' for k, v in mapping.items())}) "
                        f"INTO {column}.",
                    )
            elif kind == "compute":
                column = op.get("column")
                expr = op.get("expr")
                if not column or not expr:
                    raise ValueError("compute requires 'column' and 'expr'")
                if column in self._column_set(dataset_id):
                    raise ValueError(f"Column already exists: {column} (drop it first)")
                cols_sql = ", ".join(f'"{c}"' for c in self._columns(dataset_id))
                expr = self._user_condition(
                    dataset_id, expr, f"SELECT {cols_sql}, ({{expr}}) AS \"{column}\" FROM {{src}}")
                select_sql = f"SELECT {cols_sql}, ({expr}) AS \"{column}\" FROM {{src}}"
                self._rebuild(dataset_id, select_sql)
                self._sync_var_metadata(dataset_id)
                self._log_op(dataset_id, "compute", f"COMPUTE {column} = {expr}.")
            elif kind == "drop_na":
                cols = op.get("columns") or [c for c in self._column_set(dataset_id)]
                mode = op.get("mode") or "any"
                missing = [c for c in cols if c not in self._column_set(dataset_id)]
                if missing:
                    raise ValueError(f"Unknown columns: {missing}")
                if mode == "all":
                    where = " AND ".join(f'"{c}" IS NULL' for c in cols)
                elif mode == "any":
                    where = " OR ".join(f'"{c}" IS NULL' for c in cols)
                else:
                    raise ValueError(f"Bad drop_na mode: {mode} (use 'any' or 'all')")
                self.conn.execute(f'DELETE FROM "{dataset_id}" WHERE {where}')
                self._compact_rows(dataset_id)
                self._log_op(
                    dataset_id, "drop_na",
                    f"SELECT IF (NOT MISSING({' '.join(cols)})) ({mode.upper()}).",
                )
            elif kind == "fill_na":
                column = op.get("column")
                strategy = op.get("strategy")
                value = op.get("value")
                if column not in self._column_set(dataset_id):
                    raise ValueError(f"Unknown column: {column}")
                col_type = {r[0]: r[1] for r in self._describe(dataset_id)}[column].upper()
                if strategy in ("mean", "median"):
                    agg = "MEAN" if strategy == "mean" else "MEDIAN"
                    stat = self.conn.execute(
                        f'SELECT {agg}(TRY_CAST("{column}" AS DOUBLE)) FROM "{dataset_id}" '
                        f'WHERE TRY_CAST("{column}" AS DOUBLE) IS NOT NULL'
                    ).fetchone()[0]
                    if stat is None:
                        raise ValueError(
                            f"Cannot compute {strategy} of column '{column}' (no numeric values)"
                        )
                    val = str(stat) if col_type == "VARCHAR" else stat
                    self.conn.execute(
                        f'UPDATE "{dataset_id}" SET "{column}" = ? WHERE "{column}" IS NULL',
                        [val],
                    )
                    self._log_op(dataset_id, "fill_na",
                                 f"MISSING VALUES {column} ({strategy.upper()}).")
                elif strategy == "constant":
                    val = str(value) if col_type == "VARCHAR" else value
                    self.conn.execute(
                        f'UPDATE "{dataset_id}" SET "{column}" = ? WHERE "{column}" IS NULL',
                        [val],
                    )
                    self._log_op(dataset_id, "fill_na",
                                 f"MISSING VALUES {column} ({value}).")
                elif strategy == "mode":
                    mode_val = self.conn.execute(
                        f'SELECT MODE("{column}") FROM "{dataset_id}" '
                        f'WHERE "{column}" IS NOT NULL'
                    ).fetchone()[0]
                    if mode_val is None:
                        raise ValueError(
                            f"Cannot compute mode of column '{column}' (no non-null values)"
                        )
                    self.conn.execute(
                        f'UPDATE "{dataset_id}" SET "{column}" = ? WHERE "{column}" IS NULL',
                        [mode_val],
                    )
                    self._log_op(dataset_id, "fill_na",
                                 f"MISSING VALUES {column} (MODE).")
                elif strategy == "locf":
                    self._rebuild(
                        dataset_id,
                        f'SELECT * EXCLUDE (__rn) REPLACE ('
                        f'LAST_VALUE("{column}" IGNORE NULLS) OVER ('
                        f'ORDER BY __rn ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW'
                        f') AS "{column}") '
                        f'FROM (SELECT *, ROW_NUMBER() OVER () AS __rn FROM {{src}}) sub',
                    )
                    self._log_op(dataset_id, "fill_na",
                                 f"MISSING VALUES {column} (LOCF).")
                else:
                    raise ValueError(f"Bad fill strategy: {strategy}")
            elif kind == "sort":
                specs = op.get("columns") or []
                clauses = []
                for spec in specs:
                    col = spec.get("col") if isinstance(spec, dict) else str(spec)
                    direction = (spec.get("dir") or "asc") if isinstance(spec, dict) else "asc"
                    if col not in self._column_set(dataset_id):
                        raise ValueError(f"Unknown column: {col}")
                    if direction not in ("asc", "desc"):
                        raise ValueError(f"Bad direction: {direction}")
                    clauses.append(f'"{col}" {direction.upper()}')
                if not clauses:
                    raise ValueError("sort requires non-empty 'columns'")
                # Stable sort: ties keep their current row order. Without the
                # row-number tie-breaker DuckDB may return tied rows in any order.
                self._rebuild(
                    dataset_id,
                    f'SELECT * EXCLUDE (__rn) FROM '
                    f'(SELECT *, ROW_NUMBER() OVER () AS __rn FROM {{src}}) sub '
                    f'ORDER BY {", ".join(clauses)}, __rn',
                )
                self._log_op(dataset_id, "sort", f"SORT CASES BY {', '.join(clauses)}.")
            elif kind == "rename":
                mapping = op.get("mapping") or {}
                if not mapping:
                    raise ValueError("rename requires non-empty 'mapping'")
                current = self._column_set(dataset_id)
                targets = [str(new) for new in mapping.values()]
                if any(not str(t).strip() for t in targets):
                    raise ValueError("rename: new names must be non-empty")
                if len(targets) != len(set(targets)):
                    raise ValueError("rename: duplicate target names")
                for old, new in mapping.items():
                    if old not in current:
                        raise ValueError(f"Unknown column: {old}")
                    if new in current and new != old:
                        raise ValueError(f"Column already exists: {new}")
                for old, new in mapping.items():
                    self.conn.execute(
                        f'ALTER TABLE "{dataset_id}" RENAME COLUMN "{old}" TO "{new}"'
                    )
                    self.conn.execute(
                        "UPDATE dataset_vars SET name = ? WHERE dataset_id = ? AND name = ?",
                        [new, dataset_id, old],
                    )
                import mr_sets
                for old, new in mapping.items():
                    mr_sets.on_rename(self, dataset_id, old, new)
                    self._imputation_renamed(dataset_id, old, new)
                    self._auto_typed_renamed(dataset_id, old, new)
                self._log_op(
                    dataset_id, "rename",
                    f"RENAME VARIABLES ({' '.join(f'{k}={v}' for k, v in mapping.items())}).",
                )
            elif kind == "alter_type":
                column = op.get("column")
                to = (op.get("to") or "").upper()
                if column not in self._column_set(dataset_id):
                    raise ValueError(f"Unknown column: {column}")
                if to not in ("DOUBLE", "VARCHAR", "DATE", "TIMESTAMP", "BIGINT", "BOOLEAN"):
                    raise ValueError(f"Bad target type: {to}")
                fmt = (op.get("format") or "").strip()
                if fmt and to not in ("DATE", "TIMESTAMP"):
                    raise ValueError("a format applies to dates and times")
                # Text written in a stated format (15/01/2024 with %d/%m/%Y); the
                # format is a bound parameter, never part of the SQL text.
                conv = (f'CAST(TRY_STRPTIME(CAST("{column}" AS VARCHAR), ?) AS {to})' if fmt
                        else f'TRY_CAST("{column}" AS {to})')
                bind = [fmt] if fmt else []
                n_failed = self.conn.execute(
                    f'SELECT COUNT(*) FROM "{dataset_id}" WHERE "{column}" IS NOT NULL AND {conv} IS NULL', bind
                ).fetchone()[0]
                self._rebuild(dataset_id, f'SELECT * REPLACE ({conv} AS "{column}") FROM {{src}}', bind)
                self._sync_var_metadata(dataset_id)
                self._log_op(
                    dataset_id, "alter_type",
                    f"ALTER TYPE {column} ({to})"
                    + (f" — {n_failed} VALUE(S) COULD NOT BE CONVERTED." if n_failed else "."),
                )
            elif kind == "bin":
                column = op.get("column")
                new_column = op.get("new_column")
                self._require_numeric(dataset_id, [column])
                if not new_column:
                    raise ValueError("bin requires 'new_column'")
                if new_column in self._column_set(dataset_id):
                    raise ValueError(f"Column already exists: {new_column} (drop it first)")
                strategy = op.get("strategy") or "equal_width"
                labels = op.get("labels") or []
                params: list = []
                if strategy == "custom":
                    cutpoints = op.get("cutpoints") or []
                    if len(cutpoints) < 1:
                        raise ValueError("custom binning requires 'cutpoints'")
                    if any(cp <= prev for prev, cp in zip(cutpoints, cutpoints[1:])):
                        raise ValueError("cutpoints must be strictly increasing")
                    lab = labels or [str(i) for i in range(1, len(cutpoints) + 2)]
                    if len(lab) != len(cutpoints) + 1:
                        raise ValueError(f"labels must have {len(cutpoints) + 1} entries")
                    cases = []
                    for cp, l in zip(cutpoints, lab[:-1]):
                        cases.append(f'WHEN "{column}" <= ? THEN ?')
                        params.extend([cp, l])
                    case_sql = " ".join(cases) + " ELSE ?"
                    params.append(lab[-1])
                    self._rebuild(
                        dataset_id,
                        f'SELECT *, CASE WHEN "{column}" IS NULL THEN NULL {case_sql} END AS "{new_column}" FROM {{src}}',
                        params,
                    )
                elif strategy in ("equal_width", "equal_count"):
                    n_bins = int(op.get("n") or 4)
                    if n_bins < 2 or n_bins > 20:
                        raise ValueError("n must be between 2 and 20")
                    lab = labels or [str(i) for i in range(1, n_bins + 1)]
                    if len(lab) != n_bins:
                        raise ValueError(f"labels must have {n_bins} entries")
                    if strategy == "equal_width":
                        lo, hi = self.conn.execute(
                            f'SELECT MIN("{column}"), MAX("{column}") FROM "{dataset_id}"'
                        ).fetchone()
                        if lo is None or hi is None or lo == hi:
                            raise ValueError(
                                "equal_width binning requires at least two distinct values"
                            )
                        cutpoints = [lo + (hi - lo) * i / n_bins for i in range(1, n_bins)]
                        cases = []
                        for cp, l in zip(cutpoints, lab[:-1]):
                            cases.append(f'WHEN "{column}" <= ? THEN ?')
                            params.extend([cp, l])
                        case_sql = " ".join(cases) + " ELSE ?"
                        params.append(lab[-1])
                        self._rebuild(
                            dataset_id,
                            f'SELECT *, CASE WHEN "{column}" IS NULL THEN NULL {case_sql} END AS "{new_column}" FROM {{src}}',
                            params,
                        )
                    else:  # equal_count
                        # Missing values form their own partition and are blanked below,
                        # so the n groups are counted over the observed values only.
                        bucket = (f'CASE WHEN "{column}" IS NULL THEN NULL ELSE NTILE({n_bins}) OVER '
                                  f'(PARTITION BY "{column}" IS NULL ORDER BY "{column}") END')
                        cases = []
                        for i, l in enumerate(lab, start=1):
                            cases.append(f"WHEN {i} THEN ?")
                            params.append(l)
                        case_sql = " ".join(cases) + " ELSE NULL"
                        self._rebuild(
                            dataset_id,
                            f'SELECT *, CASE {bucket} {case_sql} END AS "{new_column}" FROM {{src}}',
                            params,
                        )
                else:
                    raise ValueError(f"Bad bin strategy: {strategy}")
                self._sync_var_metadata(dataset_id)
                self._log_op(
                    dataset_id, "bin",
                    f"RECODE {column} INTO {new_column} (BINNED, {strategy.upper()}).",
                )
            elif kind == "standardize":
                columns = op.get("columns") or []
                group_by = op.get("group_by") or ""
                if not columns:
                    raise ValueError("standardize requires 'columns'")
                self._require_numeric(dataset_id, columns)
                if group_by and group_by not in self._column_set(dataset_id):
                    raise ValueError(f"Unknown column: {group_by}")
                part = f'PARTITION BY "{group_by}"' if group_by else ""
                rep = ", ".join(
                    f'("{c}" - AVG("{c}") OVER ({part})) / '
                    f'NULLIF(STDDEV_SAMP("{c}") OVER ({part}), 0) AS "{c}"'
                    for c in columns
                )
                self._rebuild(dataset_id, f"SELECT * REPLACE ({rep}) FROM {{src}}")
                self._log_op(
                    dataset_id, "standardize",
                    f"ZSCORE VARIABLES {' '.join(columns)}"
                    + (f" BY {group_by}." if group_by else "."),
                )
            elif kind == "rescale":
                columns = op.get("columns") or []
                to = op.get("to") or "01"
                if not columns:
                    raise ValueError("rescale requires 'columns'")
                self._require_numeric(dataset_id, columns)
                if to not in ("01", "n1p1"):
                    raise ValueError(f"Bad rescale target: {to}")
                rep = []
                for c in columns:
                    norm = (
                        f'("{c}" - MIN("{c}") OVER ()) / '
                        f'NULLIF(MAX("{c}") OVER () - MIN("{c}") OVER (), 0)'
                    )
                    rep.append(
                        f"(2.0 * ({norm}) - 1.0) AS \"{c}\"" if to == "n1p1"
                        else f"({norm}) AS \"{c}\""
                    )
                self._rebuild(dataset_id, f"SELECT * REPLACE ({', '.join(rep)}) FROM {{src}}")
                self._log_op(
                    dataset_id, "rescale",
                    f"RESCALE VARIABLES {' '.join(columns)} TO {to.upper()}.",
                )
            elif kind == "math_transform":
                columns = op.get("columns") or []
                fn = op.get("fn") or ""
                winsorize_pct = float(op.get("winsorize_pct") or 0.05)
                if not columns:
                    raise ValueError("math_transform requires 'columns'")
                self._require_numeric(dataset_id, columns)
                guard = {"log": "<= 0", "ln": "<= 0", "sqrt": "< 0", "reciprocal": "= 0"}
                if fn in guard:
                    for c in columns:
                        n_bad = self.conn.execute(
                            f'SELECT COUNT(*) FROM "{dataset_id}" WHERE "{c}" {guard[fn]}'
                        ).fetchone()[0]
                        if n_bad:
                            req = ("positive" if fn in ("log", "ln")
                                   else "non-negative" if fn == "sqrt" else "non-zero")
                            raise ValueError(
                                f"{fn}({c}) is undefined for {n_bad} row(s) "
                                f"(requires {req} values)"
                            )
                rep = []
                for c in columns:
                    if fn == "log":
                        e = f'LOG10("{c}")'
                    elif fn == "ln":
                        e = f'LN("{c}")'
                    elif fn == "sqrt":
                        e = f'SQRT("{c}")'
                    elif fn == "square":
                        e = f'("{c}" * "{c}")'
                    elif fn == "reciprocal":
                        e = f'(1.0 / "{c}")'
                    elif fn == "winsorize":
                        e = (
                            f'LEAST(GREATEST("{c}", (SELECT QUANTILE_CONT("{c}", '
                            f'{winsorize_pct}) FROM {{src}})), '
                            f'(SELECT QUANTILE_CONT("{c}", {1 - winsorize_pct}) FROM {{src}}))'
                        )
                    else:
                        raise ValueError(
                            f"Unknown transform fn: {fn} "
                            "(use log, ln, sqrt, square, reciprocal, winsorize)"
                        )
                    rep.append(f'({e}) AS "{c}"')
                self._rebuild(dataset_id, f"SELECT * REPLACE ({', '.join(rep)}) FROM {{src}}")
                self._log_op(
                    dataset_id, "math_transform",
                    f"COMPUTE {' '.join(columns)} = {fn.upper()}() IN PLACE.",
                )
            elif kind == "rank":
                column = op.get("column")
                new_column = op.get("new_column")
                self._require_numeric(dataset_id, [column])
                if not new_column:
                    raise ValueError("rank requires 'new_column'")
                if new_column in self._column_set(dataset_id):
                    raise ValueError(f"Column already exists: {new_column} (drop it first)")
                ties = op.get("ties") or "mean"
                direction = op.get("direction") or "asc"
                order = "ASC" if direction == "asc" else "DESC"
                nn = f'"{column}" IS NULL'
                if ties == "mean":
                    # Mean of the positions a tied group occupies; missing values last, unranked.
                    sql = (
                        f'SELECT * EXCLUDE (__rn), CASE WHEN {nn} THEN NULL ELSE '
                        f'AVG(__rn) OVER (PARTITION BY "{column}") END '
                        f'AS "{new_column}" FROM (SELECT *, ROW_NUMBER() OVER '
                        f'(ORDER BY "{column}" {order} NULLS LAST) AS __rn FROM {{src}}) sub'
                    )
                elif ties == "low":
                    sql = (
                        f'SELECT *, CASE WHEN {nn} THEN NULL ELSE '
                        f'RANK() OVER (ORDER BY "{column}" {order} NULLS LAST) END '
                        f'AS "{new_column}" FROM {{src}}'
                    )
                elif ties == "high":
                    # Highest position of the tied group = values ranked at or before it.
                    sql = (
                        f'SELECT *, CASE WHEN {nn} THEN NULL ELSE '
                        f'COUNT("{column}") OVER (ORDER BY "{column}" {order} NULLS LAST) END '
                        f'AS "{new_column}" FROM {{src}}'
                    )
                else:
                    raise ValueError(f"Bad ties method: {ties} (use mean, low, high)")
                self._rebuild(dataset_id, sql)
                self._sync_var_metadata(dataset_id)
                self._log_op(
                    dataset_id, "rank",
                    f"RANK VARIABLES={column} INTO {new_column} "
                    f"(TIES={ties.upper()}, {direction.upper()}).",
                )
            elif kind == "indicator":
                column = op.get("column")
                prefix = op.get("prefix") or f"{column}_d"
                reference = op.get("reference")
                if column not in self._column_set(dataset_id):
                    raise ValueError(f"Unknown column: {column}")
                rows = self.conn.execute(
                    f'SELECT DISTINCT "{column}" FROM "{dataset_id}" '
                    f'WHERE "{column}" IS NOT NULL ORDER BY 1 LIMIT 51'
                ).fetchall()
                vals = [r[0] for r in rows]
                if len(vals) > 50:
                    raise ValueError("indicator supports at most 50 distinct values")
                if reference is not None:
                    vals = [v for v in vals if v != reference]
                if not vals:
                    raise ValueError("no categories to dummy-code")
                exprs, params = [], []
                seen: set[str] = set()
                for v in vals:
                    base = sanitize_table_name(str(v)) or "cat"
                    tgt = f"{prefix}_{base}"
                    i = 2
                    while tgt in self._column_set(dataset_id) or tgt in seen:
                        tgt = f"{prefix}_{base}_{i}"
                        i += 1
                    seen.add(tgt)
                    exprs.append(f'CASE WHEN "{column}" IS NULL THEN NULL WHEN "{column}" = ? THEN 1 ELSE 0 END AS "{tgt}"')
                    params.append(v)
                cols_sql = ", ".join(f'"{c}"' for c in self._columns(dataset_id))
                self._rebuild(
                    dataset_id,
                    f'SELECT {cols_sql}, {", ".join(exprs)} FROM {{src}}',
                    params,
                )
                self._sync_var_metadata(dataset_id)
                self._log_op(
                    dataset_id, "indicator",
                    f"DUMMY CODE {column} INTO {' '.join(sorted(seen))}.",
                )
            elif kind == "missing_indicator":
                columns = op.get("columns") or []
                exprs = []
                for c in columns:
                    if c not in self._column_set(dataset_id):
                        raise ValueError(f"Unknown column: {c}")
                    tgt = f"{c}_missing"
                    if tgt in self._column_set(dataset_id):
                        raise ValueError(f"Column already exists: {tgt}")
                    exprs.append(f'CASE WHEN "{c}" IS NULL THEN 1 ELSE 0 END AS "{tgt}"')
                if not exprs:
                    raise ValueError("missing_indicator requires 'columns'")
                cols_sql = ", ".join(f'"{c}"' for c in self._columns(dataset_id))
                self._rebuild(
                    dataset_id,
                    f'SELECT {cols_sql}, {", ".join(exprs)} FROM {{src}}',
                )
                self._sync_var_metadata(dataset_id)
                self._log_op(
                    dataset_id, "missing_indicator",
                    f"MISSING INDICATOR {' '.join(columns)}.",
                )
            elif kind == "sql":
                sql = (op.get("sql") or "").strip()
                if not sql:
                    raise ValueError("sql requires 'sql'")
                stripped = sql.rstrip().rstrip(";").rstrip()
                if ";" in stripped:
                    raise ValueError(
                        "Only a single SQL statement is allowed (remove extra ';')"
                    )
                if not re.match(r"^(SELECT|WITH)\b", stripped, re.IGNORECASE):
                    raise ValueError(
                        "Only SELECT or WITH ... SELECT statements are allowed "
                        "(INSERT/UPDATE/DELETE/DROP/CREATE are blocked)"
                    )
                # DuckDB allows DML inside CTEs (chained SQL) — scan outside
                # quotes and reject any data-definition/manipulation keyword so
                # the SELECT-only guarantee holds.
                forbidden = re.search(
                    r"""(?x)
                        (?:"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')   # skip quoted text
                      | \b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|COPY|ATTACH|PRAGMA|EXPORT|IMPORT)\b
                    """,
                    stripped,
                    re.IGNORECASE,
                )
                if forbidden and forbidden.group(1):
                    raise ValueError(
                        f"'{forbidden.group(1).upper()}' is not allowed — only SELECT "
                        "or WITH ... SELECT statements may run"
                    )
                # Build the result in a temp table so the statement can
                # reference the active dataset by its real name (or {src}),
                # then swap it into place.
                tmp = f"__sql_tmp_{dataset_id}"
                self.conn.execute(f'DROP TABLE IF EXISTS "{tmp}"')
                resolved = stripped.replace("{src}", f'"{dataset_id}"')
                self._check_user_sql(dataset_id, resolved)
                try:
                    self.conn.execute(f'CREATE TABLE "{tmp}" AS {resolved}')
                except Exception:
                    self.conn.execute(f'DROP TABLE IF EXISTS "{tmp}"')
                    raise
                self.conn.execute(f'DROP TABLE "{dataset_id}"')
                self.conn.execute(f'ALTER TABLE "{tmp}" RENAME TO "{dataset_id}"')
                self._sync_var_metadata(dataset_id)
                self._log_op(
                    dataset_id, "sql",
                    f"SQL EXECUTE: {stripped[:200]}" + ("..." if len(stripped) > 200 else "") + ".",
                )
            elif kind == "aggregate":
                group_by = op.get("group_by") or []
                column = op.get("column")
                statistic = op.get("statistic") or "mean"
                if not group_by or not column:
                    raise ValueError("aggregate requires 'group_by' and 'column'")
                for g in group_by:
                    if g not in self._column_set(dataset_id):
                        raise ValueError(f"Unknown column: {g}")
                fn_map = {
                    "mean": "AVG", "sum": "SUM", "count": "COUNT",
                    "sd": "STDDEV_SAMP", "median": "MEDIAN",
                    "min": "MIN", "max": "MAX",
                }
                if statistic not in fn_map:
                    raise ValueError(
                        f"Bad statistic: {statistic} (use {', '.join(fn_map)})"
                    )
                if statistic in ("mean", "sd", "median"):
                    self._require_numeric(dataset_id, [column])
                name = self._next_free_name(sanitize_table_name(
                    op.get("new_dataset_name") or f"{dataset_id}_{column}_{statistic}"
                ))
                g_sql = ", ".join(f'"{g}"' for g in group_by)
                self.conn.execute(
                    f'CREATE TABLE "{name}" AS SELECT {g_sql}, '
                    f'{fn_map[statistic]}("{column}") AS "{column}_{statistic}" '
                    f'FROM "{dataset_id}" GROUP BY {g_sql}'
                )
                self._sync_var_metadata(name)
                self._snapshot_original(name)
                self._log_op(
                    name, "aggregate",
                    f"AGGREGATE {column} ({statistic.upper()}) BY {' '.join(group_by)}.",
                )
                self._log_op(
                    dataset_id, "aggregate",
                    f"AGGREGATE {column} ({statistic.upper()}) BY "
                    f"{' '.join(group_by)} INTO {name}.",
                )
                target_id = name
            else:
                raise ValueError(f"Unknown transform op: {kind}")
        self._bump_version(dataset_id)
        return self.meta(target_id)

    # ------------------------------------------------------------------
    # long <-> wide reshaping (DuckDB PIVOT / UNPIVOT)
    # ------------------------------------------------------------------

    def reshape(self, dataset_id: str, spec: dict) -> dict:
        """Reshape a dataset between long and wide forms (DuckDB PIVOT / UNPIVOT).

        ``spec`` keys:
          * ``direction`` — ``"wider"`` (long→wide) or ``"longer"`` (wide→long)
          * ``output``    — ``"replace"`` (default) or ``"new"`` (a new dataset)
          * wider: ``names_from``, ``values_from``
          * longer: ``cols`` (list), ``names_to``, ``values_to``
          * ``new_dataset_name`` — optional name for the ``new`` output
        """
        self._validate_id(dataset_id)
        direction = spec.get("direction")
        output = str(spec.get("output") or "replace").lower()
        cols = self._column_set(dataset_id)

        if direction == "wider":
            names_from = spec.get("names_from")
            values_from = spec.get("values_from")
            if names_from not in cols or values_from not in cols:
                raise ValueError("Pivot wider requires valid 'names_from' and 'values_from'")
            # No GROUP BY: DuckDB groups by every column not in ON/USING.
            inner = f'PIVOT {{src}} ON "{names_from}" USING first("{values_from}")'
            syntax = f"PIVOT WIDER ON {names_from} USING first({values_from})"
        elif direction == "longer":
            sel = [c for c in (spec.get("cols") or []) if c in cols]
            if not sel:
                raise ValueError("Pivot longer requires at least one column")
            names_to = sanitize_table_name(spec.get("names_to") or "variable") or "variable"
            values_to = sanitize_table_name(spec.get("values_to") or "value") or "value"
            col_sql = ", ".join(f'"{c}"' for c in sel)
            inner = f'UNPIVOT {{src}} ON {col_sql} INTO NAME "{names_to}" VALUE "{values_to}"'
            syntax = f"UNPIVOT ON {' '.join(sel)} INTO NAME {names_to} VALUE {values_to}"
        else:
            raise ValueError("reshape requires direction 'wider' or 'longer'")

        if output == "replace":
            self._rebuild(dataset_id, f"SELECT * FROM ({inner})")
            self._sync_var_metadata(dataset_id)
            self._log_op(dataset_id, "pivot", syntax + ".")
            target = dataset_id
        elif output == "new":
            name = self._next_free_name(sanitize_table_name(
                spec.get("new_dataset_name") or f"{dataset_id}_reshaped"))
            self.conn.execute(
                f'CREATE TABLE "{name}" AS SELECT * FROM ('
                + inner.replace("{src}", f'"{dataset_id}"') + ")")
            self._sync_var_metadata(name)
            self._snapshot_original(name)
            self._log_op(name, "pivot", syntax + ".")
            self._log_op(dataset_id, "pivot", syntax + f" INTO {name}.")
            target = name
        else:
            raise ValueError(f"Unknown output: {output}")

        self._bump_version(dataset_id)
        return self.meta(target)

    # ------------------------------------------------------------------
    # preview / checkpoint / rollback (preparation safety net)
    # ------------------------------------------------------------------

    def preview_transform(self, dataset_id: str, ops: list[dict]) -> dict:
        """Dry-run transform ops on a temp copy; nothing is committed.

        Metadata, ops log and version rows for the temp table are cleaned up
        afterwards. A single ``aggregate`` op can be previewed: the grouped
        result is computed into the temp table (the source dataset is left
        untouched).
        """
        self._validate_id(dataset_id)
        agg_ops = [o for o in ops if o.get("op") == "aggregate"]
        if agg_ops and len(ops) > 1:
            raise ValueError("preview supports only one 'aggregate' op per step")
        tmp = f"__preview_{dataset_id}"
        self.conn.execute(f'DROP TABLE IF EXISTS "{tmp}"')
        self.conn.execute("DELETE FROM dataset_vars WHERE dataset_id = ?", [tmp])
        self.conn.execute(
            "INSERT INTO dataset_vars (dataset_id, name, label, measure, value_labels, kind) "
            "SELECT ?, name, label, measure, value_labels, kind FROM dataset_vars "
            "WHERE dataset_id = ?",
            [tmp, dataset_id],
        )
        rows_before = self.conn.execute(f'SELECT COUNT(*) FROM "{dataset_id}"').fetchone()[0]
        cols_before = len(self._column_set(dataset_id))
        error = None
        rows_after = cols_after = None
        head = None
        try:
            if agg_ops:
                op = agg_ops[0]
                group_by = op.get("group_by") or []
                column = op.get("column")
                statistic = op.get("statistic") or "mean"
                if not group_by or not column:
                    raise ValueError("aggregate requires 'group_by' and 'column'")
                for g in group_by:
                    if g not in self._column_set(dataset_id):
                        raise ValueError(f"Unknown column: {g}")
                fn_map = {
                    "mean": "AVG", "sum": "SUM", "count": "COUNT",
                    "sd": "STDDEV_SAMP", "median": "MEDIAN",
                    "min": "MIN", "max": "MAX",
                }
                if statistic not in fn_map:
                    raise ValueError(f"Bad statistic: {statistic}")
                if statistic in ("mean", "sd", "median"):
                    self._require_numeric(dataset_id, [column])
                g_sql = ", ".join(f'"{g}"' for g in group_by)
                self.conn.execute(
                    f'CREATE TABLE "{tmp}" AS SELECT {g_sql}, '
                    f'{fn_map[statistic]}("{column}") AS "{column}_{statistic}" '
                    f'FROM "{dataset_id}" GROUP BY {g_sql}'
                )
            else:
                self.conn.execute(f'CREATE TABLE "{tmp}" AS SELECT * FROM "{dataset_id}"')
                self.transform(tmp, ops)
            rows_after = self.conn.execute(f'SELECT COUNT(*) FROM "{tmp}"').fetchone()[0]
            cols_after = len(self._column_set(tmp))
            head = self.window(tmp, limit=10, offset=0)
        except Exception as exc:  # noqa: BLE001 — surface as preview error
            error = str(exc)
        self.conn.execute(f'DROP TABLE IF EXISTS "{tmp}"')
        self.conn.execute("DELETE FROM dataset_vars WHERE dataset_id = ?", [tmp])
        self.conn.execute("DELETE FROM dataset_ops WHERE dataset_id = ?", [tmp])
        self.conn.execute("DELETE FROM dataset_versions WHERE dataset_id = ?", [tmp])
        return {
            "ok": error is None,
            "error": error,
            "rows_before": rows_before,
            "rows_after": rows_after,
            "columns_before": cols_before,
            "columns_after": cols_after,
            "head": head,
        }

    def _snap_name(self, kind: str, dataset_id: str) -> str:
        """A new snapshot table name; a number is never used twice, so trimming a history
        stack can never make a new snapshot overwrite one that is still in use."""
        self._snap_seq += 1
        return f"__{kind}_{dataset_id}_{self._snap_seq}"

    def checkpoint(self, dataset_id: str) -> dict:
        """Save an in-memory checkpoint of the current dataset state."""
        self._validate_id(dataset_id)
        stack = self._checkpoints.setdefault(dataset_id, [])
        name = self._snap_name("ckpt", dataset_id)
        self.conn.execute(f'DROP TABLE IF EXISTS "{name}"')
        self.conn.execute(f'CREATE TABLE "{name}" AS SELECT * FROM "{dataset_id}"')
        self._snap_keep(dataset_id, name)
        stack.append(name)
        if len(stack) > 5:
            old = stack.pop(0)
            self.conn.execute(f'DROP TABLE IF EXISTS "{old}"')
            self._snap_forget(dataset_id, old)
        self._log_op(dataset_id, "checkpoint", "SAVE CHECKPOINT.")
        return {"dataset_id": dataset_id, "depth": len(stack)}

    def rollback(self, dataset_id: str) -> dict:
        """Restore the most recent checkpoint, if any."""
        self._validate_id(dataset_id)
        stack = self._checkpoints.get(dataset_id) or []
        if not stack:
            raise ValueError(f"No checkpoint available for '{dataset_id}'")
        name = stack[-1]
        self._rebuild(dataset_id, f'SELECT * FROM "{name}"')
        stack.pop()  # only now: a failed rebuild keeps the checkpoint
        self.conn.execute(f'DROP TABLE IF EXISTS "{name}"')
        self._snap_restore(dataset_id, name)
        self._prune_stale_vars(dataset_id)
        self._sync_var_metadata(dataset_id)
        self._log_op(dataset_id, "rollback", "ROLLBACK TO CHECKPOINT.")
        self._bump_version(dataset_id)
        return self.meta(dataset_id)

    def discard_last_checkpoint(self, dataset_id: str):
        """Silently drop the most recent checkpoint (used when an operation
        that was checkpointed ahead of time fails without mutating)."""
        stack = self._checkpoints.get(dataset_id) or []
        if not stack:
            return
        name = stack.pop()
        self.conn.execute(f'DROP TABLE IF EXISTS "{name}"')
        self._snap_forget(dataset_id, name)

    def _mr_keep(self, dataset_id: str, table: str) -> None:
        """Remember the multiple-response sets that go with a snapshot table."""
        import mr_sets
        self._mr_snaps.setdefault(dataset_id, {})[table] = mr_sets.snapshot(self, dataset_id)

    def _mr_forget(self, dataset_id: str, table: str) -> None:
        snaps = self._mr_snaps.get(dataset_id)
        if snaps is not None:
            snaps.pop(table, None)
            if not snaps:
                self._mr_snaps.pop(dataset_id, None)

    def _mr_restore(self, dataset_id: str, table: str) -> None:
        """Bring back a snapshot's sets (unless the user saved sets since) and forget it."""
        import mr_sets
        snap = (self._mr_snaps.get(dataset_id) or {}).get(table)
        self._mr_forget(dataset_id, table)
        if snap is not None:
            mr_sets.restore(self, dataset_id, snap)

    def _defs_keep(self, dataset_id: str, table: str) -> None:
        """Remember the variable definitions and user-missing codes that go with a snapshot table."""
        rows = self.conn.execute(
            "SELECT name, label, measure, value_labels, kind FROM dataset_vars WHERE dataset_id = ?",
            [dataset_id],
        ).fetchall()
        self._def_snaps.setdefault(dataset_id, {})[table] = (rows, self.user_missing(dataset_id))

    def _defs_forget(self, dataset_id: str, table: str) -> None:
        snaps = self._def_snaps.get(dataset_id)
        if snaps is not None:
            snaps.pop(table, None)
            if not snaps:
                self._def_snaps.pop(dataset_id, None)

    def _defs_restore(self, dataset_id: str, table: str) -> None:
        """Put a snapshot's definitions and missing codes back exactly, and forget it.

        Run after the table itself is restored; columns the table no longer has are pruned after.
        A Variable View edit made after the snapshot is undone with it (the redo snapshot keeps it).
        """
        snap = (self._def_snaps.get(dataset_id) or {}).get(table)
        self._defs_forget(dataset_id, table)
        if snap is None:
            return
        rows, missing = snap
        self.conn.execute("DELETE FROM dataset_vars WHERE dataset_id = ?", [dataset_id])
        for name, label, measure, value_labels, kind in rows:
            self.conn.execute(
                "INSERT INTO dataset_vars (dataset_id, name, label, measure, value_labels, kind) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                [dataset_id, name, label, measure, value_labels, kind],
            )
        if missing:
            self._write_user_missing(dataset_id, missing)
        else:
            self.conn.execute(
                "DELETE FROM dataset_state WHERE dataset_id = ? AND key = 'user_missing'", [dataset_id])

    def _snap_keep(self, dataset_id: str, table: str) -> None:
        """Everything a snapshot table brings back besides the data: MR sets and definitions."""
        self._mr_keep(dataset_id, table)
        self._defs_keep(dataset_id, table)

    def _snap_forget(self, dataset_id: str, table: str) -> None:
        self._mr_forget(dataset_id, table)
        self._defs_forget(dataset_id, table)

    def _snap_restore(self, dataset_id: str, table: str) -> None:
        self._mr_restore(dataset_id, table)
        self._defs_restore(dataset_id, table)

    # ------------------------------------------------------------------
    # undo / redo (spreadsheet edit history; separate from prep checkpoints)
    # ------------------------------------------------------------------

    def mark(self, dataset_id: str) -> dict:
        """Snapshot the dataset before a mutation so it can be undone."""
        self._validate_id(dataset_id)
        stack = self._undo.setdefault(dataset_id, [])
        name = self._snap_name("undo", dataset_id)
        self.conn.execute(f'DROP TABLE IF EXISTS "{name}"')
        self.conn.execute(f'CREATE TABLE "{name}" AS SELECT * FROM "{dataset_id}"')
        self._snap_keep(dataset_id, name)
        stack.append(name)
        while len(stack) > 10:
            old = stack.pop(0)
            self.conn.execute(f'DROP TABLE IF EXISTS "{old}"')
            self._snap_forget(dataset_id, old)
        for stale in self._redo.pop(dataset_id, []):
            self.conn.execute(f'DROP TABLE IF EXISTS "{stale}"')
            self._snap_forget(dataset_id, stale)
        self._log_op(dataset_id, "mark", "MARK FOR UNDO.")
        return {"dataset_id": dataset_id, "undo_depth": len(stack)}

    def undo(self, dataset_id: str) -> dict:
        self._validate_id(dataset_id)
        ustack = self._undo.get(dataset_id) or []
        if not ustack:
            raise ValueError(f"Nothing to undo for '{dataset_id}'")
        rstack = self._redo.setdefault(dataset_id, [])
        name = self._snap_name("redo", dataset_id)
        self.conn.execute(f'DROP TABLE IF EXISTS "{name}"')
        self.conn.execute(f'CREATE TABLE "{name}" AS SELECT * FROM "{dataset_id}"')
        self._snap_keep(dataset_id, name)
        snapshot = ustack[-1]
        try:
            self._rebuild(dataset_id, f'SELECT * FROM "{snapshot}"')
        except Exception:
            # nothing changed: the step stays on the undo stack
            self.conn.execute(f'DROP TABLE IF EXISTS "{name}"')
            self._snap_forget(dataset_id, name)
            raise
        ustack.pop()
        rstack.append(name)
        self.conn.execute(f'DROP TABLE IF EXISTS "{snapshot}"')
        self._snap_restore(dataset_id, snapshot)
        self._prune_stale_vars(dataset_id)
        self._sync_var_metadata(dataset_id)
        self._log_op(dataset_id, "undo", "UNDO.")
        self._bump_version(dataset_id)
        return self.meta(dataset_id)

    def redo(self, dataset_id: str) -> dict:
        self._validate_id(dataset_id)
        rstack = self._redo.get(dataset_id) or []
        if not rstack:
            raise ValueError(f"Nothing to redo for '{dataset_id}'")
        ustack = self._undo.setdefault(dataset_id, [])
        name = self._snap_name("undo", dataset_id)
        self.conn.execute(f'DROP TABLE IF EXISTS "{name}"')
        self.conn.execute(f'CREATE TABLE "{name}" AS SELECT * FROM "{dataset_id}"')
        self._snap_keep(dataset_id, name)
        snapshot = rstack[-1]
        try:
            self._rebuild(dataset_id, f'SELECT * FROM "{snapshot}"')
        except Exception:
            self.conn.execute(f'DROP TABLE IF EXISTS "{name}"')
            self._snap_forget(dataset_id, name)
            raise
        rstack.pop()
        ustack.append(name)
        self.conn.execute(f'DROP TABLE IF EXISTS "{snapshot}"')
        self._snap_restore(dataset_id, snapshot)
        self._prune_stale_vars(dataset_id)
        self._sync_var_metadata(dataset_id)
        self._log_op(dataset_id, "redo", "REDO.")
        self._bump_version(dataset_id)
        return self.meta(dataset_id)

    def history(self, dataset_id: str) -> dict:
        self._validate_id(dataset_id)
        return {
            "undo": len(self._undo.get(dataset_id) or []),
            "redo": len(self._redo.get(dataset_id) or []),
        }

    def merge(self, left: str, right: str, how: str, name: str | None = None,
              left_on: str | None = None, right_on: str | None = None) -> dict:
        """Merge two datasets: 'append' (union by name) or 'join' (inner)."""
        for ds in (left, right):
            self._validate_id(ds)
        if how not in ("append", "join"):
            raise ValueError(f"Bad merge mode: {how}")
        base = sanitize_table_name(name or f"{left}_{how}_{right}")
        result = self._next_free_name(base)

        if how == "append":
            self.conn.execute(
                f'CREATE TABLE "{result}" AS SELECT * FROM "{left}" '
                f'UNION ALL BY NAME SELECT * FROM "{right}"'
            )
        else:
            if not left_on or not right_on:
                raise ValueError("join requires left_on and right_on")
            if left_on not in self._column_set(left):
                raise ValueError(f"Unknown column: {left_on}")
            if right_on not in self._column_set(right):
                raise ValueError(f"Unknown column: {right_on}")
            left_cols = [c for c in self._column_set(left)]
            right_cols = [c for c in self._column_set(right) if c != right_on and c not in left_cols]
            left_sql = ", ".join(f'l."{c}"' for c in left_cols)
            right_sql = ", ".join(f'r."{c}"' for c in right_cols)
            join_sql = f'SELECT {left_sql}'
            if right_sql:
                join_sql += f", {right_sql}"
            join_sql += (
                f' FROM "{left}" l JOIN "{right}" r ON l."{left_on}" = r."{right_on}"'
            )
            # Key diagnostics, before the join: duplicate keys on each side decide the
            # relationship, and unmatched keys are rows the inner join drops.
            def dup(table, col):
                return int(self.conn.execute(
                    f'SELECT COALESCE(SUM(n - 1), 0) FROM (SELECT COUNT(*) AS n FROM "{table}" '
                    f'WHERE "{col}" IS NOT NULL GROUP BY "{col}" HAVING COUNT(*) > 1)').fetchone()[0])

            def unmatched(a, ca, b, cb):
                return int(self.conn.execute(
                    f'SELECT COUNT(*) FROM "{a}" x WHERE NOT EXISTS '
                    f'(SELECT 1 FROM "{b}" y WHERE y."{cb}" = x."{ca}")').fetchone()[0])

            dl, dr = dup(left, left_on), dup(right, right_on)
            kind = {(False, False): "one-to-one", (True, False): "many-to-one",
                    (False, True): "one-to-many", (True, True): "many-to-many"}[(dl > 0, dr > 0)]
            diagnostics = {"relationship": kind, "duplicate_left": dl, "duplicate_right": dr,
                           "unmatched_left": unmatched(left, left_on, right, right_on),
                           "unmatched_right": unmatched(right, right_on, left, left_on)}
            self.conn.execute(f'CREATE TABLE "{result}" AS {join_sql}')

        self._sync_var_metadata(result)
        self._log_op(
            result, "merge",
            f"MERGE {left} WITH {right} (MODE={how.upper()}) INTO {result}.",
        )
        self._snapshot_original(result)
        out = self.meta(result)
        if how == "join":
            out["merge_diagnostics"] = diagnostics
        return out

    def version(self, dataset_id: str) -> int:
        """Monotonic version of dataset content (bumped by every mutation)."""
        self._validate_id(dataset_id)
        row = self.conn.execute(
            "SELECT version FROM dataset_versions WHERE dataset_id = ?", [dataset_id]
        ).fetchone()
        return row[0] if row else 0

    def _bump_version(self, dataset_id: str):
        self.conn.execute(
            "INSERT INTO dataset_versions (dataset_id, version) VALUES (?, 1) "
            "ON CONFLICT (dataset_id) DO UPDATE SET version = version + 1",
            [dataset_id],
        )

    def syntax_log(self, dataset_id: str) -> list[dict]:
        self._validate_id(dataset_id)
        rows = self.conn.execute(
            "SELECT op, syntax, ts FROM dataset_ops WHERE dataset_id = ? ORDER BY rowid",
            [dataset_id],
        ).fetchall()
        return [{"op": r[0], "syntax": r[1], "ts": str(r[2])} for r in rows]

    # ------------------------------------------------------------------
    # run history (reproducibility: replay + code export)
    # ------------------------------------------------------------------

    def log_run(
        self,
        *,
        kind: str,
        ref: str,
        title: str = "",
        dataset_id: str | None = None,
        language: str | None = None,
        params: dict | None = None,
        source: str | None = None,
        status: str = "done",
        duration_ms: int | None = None,
        seed: int | None = None,
        engine: str | None = None,
        run_id: str | None = None,
        provenance: dict | None = None,
    ) -> str:
        """Append a run record and return its id."""
        rid = run_id or f"{int(time.time() * 1000)}-{uuid.uuid4().hex[:8]}"
        try:
            params_json = json.dumps(params or {}, sort_keys=True, default=str)
        except TypeError:  # pragma: no cover
            params_json = "{}"
        self.conn.execute(
            """
            INSERT OR REPLACE INTO run_history
                (id, kind, ref, title, dataset_id, language, params_json,
                 source, status, duration_ms, seed, engine, provenance_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [rid, kind, ref, title, dataset_id, language, params_json,
             source, status, duration_ms, seed, engine,
             json.dumps(provenance, default=str) if provenance else None],
        )
        # The audit trail keeps every run (run_history below is trimmed).
        import audit_trail

        audit_trail.append(self.conn, f"run:{kind}", ref, dataset_id,
                           {"run_id": rid, "title": title, "params": params or {}, "status": status, "engine": engine})
        # Keep the log bounded.
        try:
            self.conn.execute(
                "DELETE FROM run_history WHERE id NOT IN "
                "(SELECT id FROM run_history ORDER BY ts DESC LIMIT 500)"
            )
        except Exception:  # pragma: no cover
            pass
        return rid

    def list_runs(self, limit: int = 100, kind: str | None = None) -> list[dict]:
        sql = (
            "SELECT id, ts, kind, ref, title, dataset_id, language, params_json, "
            "source, status, duration_ms, seed, engine, provenance_json FROM run_history"
        )
        params: list = []
        if kind:
            sql += " WHERE kind = ?"
            params.append(kind)
        sql += " ORDER BY ts DESC, id DESC LIMIT ?"
        params.append(int(limit))
        rows = self.conn.execute(sql, params).fetchall()
        cols = ["id", "ts", "kind", "ref", "title", "dataset_id", "language",
                "params_json", "source", "status", "duration_ms", "seed", "engine",
                "provenance_json"]
        out = []
        for row in rows:
            rec = dict(zip(cols, row))
            rec["ts"] = str(rec["ts"])
            try:
                rec["params"] = json.loads(rec.pop("params_json") or "{}")
            except json.JSONDecodeError:
                rec["params"] = {}
            try:
                rec["provenance"] = json.loads(rec.pop("provenance_json") or "null")
            except json.JSONDecodeError:
                rec["provenance"] = None
            out.append(rec)
        return out

    def get_run(self, run_id: str) -> dict | None:
        recs = [
            r for r in self.list_runs(limit=500) if r["id"] == run_id
        ]
        return recs[0] if recs else None

    def delete_run(self, run_id: str) -> bool:
        self.conn.execute("DELETE FROM run_history WHERE id = ?", [run_id])
        return True

    def clear_runs(self) -> int:
        n = self.conn.execute("SELECT COUNT(*) FROM run_history").fetchone()[0]
        self.conn.execute("DELETE FROM run_history")
        return int(n)

    # ------------------------------------------------------------------
    # pipelines (visual automation: an ordered list of steps)
    # ------------------------------------------------------------------

    def save_pipeline(self, pipeline_id: str | None, name: str,
                      dataset_id: str | None, steps: list[dict]) -> dict:
        pid = pipeline_id or f"pipe_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}"
        steps_json = json.dumps(steps or [], default=str)
        now = datetime.now()
        self.conn.execute(
            """
            INSERT INTO pipelines (id, name, dataset_id, steps_json, created_ts, updated_ts)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (id) DO UPDATE SET
                name = excluded.name,
                dataset_id = excluded.dataset_id,
                steps_json = excluded.steps_json,
                updated_ts = excluded.updated_ts
            """,
            [pid, name or "Pipeline", dataset_id, steps_json, now, now],
        )
        return self.get_pipeline(pid)

    def list_pipelines(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT id, name, dataset_id, steps_json, updated_ts FROM pipelines "
            "ORDER BY updated_ts DESC"
        ).fetchall()
        out = []
        for pid, name, dataset_id, steps_json, updated in rows:
            try:
                steps = json.loads(steps_json or "[]")
            except json.JSONDecodeError:
                steps = []
            out.append({
                "id": pid, "name": name, "dataset_id": dataset_id,
                "steps": steps, "n_steps": len(steps), "updated_ts": str(updated),
            })
        return out

    def get_pipeline(self, pipeline_id: str) -> dict | None:
        row = self.conn.execute(
            "SELECT id, name, dataset_id, steps_json, updated_ts FROM pipelines WHERE id = ?",
            [pipeline_id],
        ).fetchone()
        if not row:
            return None
        try:
            steps = json.loads(row[3] or "[]")
        except json.JSONDecodeError:
            steps = []
        return {"id": row[0], "name": row[1], "dataset_id": row[2],
                "steps": steps, "updated_ts": str(row[4])}

    # ------------------------------------------------------------------
    # output log (the Output page; survives restarts)
    # ------------------------------------------------------------------

    def list_output(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT id, ts, title, dataset_id, test_id, params_json, result_json "
            "FROM output_log ORDER BY position, ts"
        ).fetchall()
        out = []
        for rid, ts, title, dataset_id, test_id, params_json, result_json in rows:
            try:
                result = json.loads(result_json or "{}")
                params = json.loads(params_json or "{}")
            except json.JSONDecodeError:
                continue
            out.append({"id": rid, "ts": ts, "title": title, "datasetId": dataset_id,
                        "testId": test_id, "params": params, "result": result})
        return out

    def upsert_output(self, entry: dict, position: int | None = None) -> dict:
        rid = str(entry.get("id") or "").strip()
        if not rid:
            raise ValueError("output entry needs an 'id'")
        if position is None:
            row = self.conn.execute(
                "SELECT position FROM output_log WHERE id = ?", [rid]).fetchone()
            position = row[0] if row else self.conn.execute(
                "SELECT COALESCE(MAX(position), -1) + 1 FROM output_log").fetchone()[0]
        self.conn.execute(
            "INSERT OR REPLACE INTO output_log "
            "(id, position, ts, title, dataset_id, test_id, params_json, result_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [rid, int(position), int(entry.get("ts") or time.time() * 1000),
             entry.get("title") or "", entry.get("datasetId"), entry.get("testId"),
             json.dumps(entry.get("params") or {}, default=str),
             json.dumps(entry.get("result") or {}, default=str)],
        )
        return {"id": rid, "position": int(position)}

    def delete_output(self, entry_id: str) -> bool:
        self.conn.execute("DELETE FROM output_log WHERE id = ?", [entry_id])
        return True

    def order_output(self, ids: list[str]) -> int:
        for pos, rid in enumerate(ids):
            self.conn.execute("UPDATE output_log SET position = ? WHERE id = ?", [pos, rid])
        return len(ids)

    def clear_output(self) -> int:
        n = self.conn.execute("SELECT COUNT(*) FROM output_log").fetchone()[0]
        self.conn.execute("DELETE FROM output_log")
        return int(n)

    _OUTPUT_COLS = "id, position, ts, title, dataset_id, test_id, params_json, result_json"

    def archive_output(self) -> dict:
        """Start a fresh Output log: move the current one to the archive.

        A project autosave path is switched off too, so the first new result
        cannot overwrite the autosaved project with a near-empty log; it comes
        back when the earlier output is restored.
        """
        with self._conn_lock:
            n = int(self.conn.execute("SELECT COUNT(*) FROM output_log").fetchone()[0])
            if n:
                stamp = int(time.time() * 1000)
                self.conn.execute(
                    f"INSERT OR REPLACE INTO output_archive ({self._OUTPUT_COLS}, archived_ts) "
                    f"SELECT {self._OUTPUT_COLS}, ? FROM output_log", [stamp])
                self.conn.execute("DELETE FROM output_log")
            path = self.get_project_meta("autosave_path")
            if path:
                self.set_project_meta("archived_autosave_path", path)
                self.set_project_meta("autosave_path", "")
        return {"archived": n, "autosavePaused": path or None}

    def output_archive_count(self) -> int:
        return int(self.conn.execute("SELECT COUNT(*) FROM output_archive").fetchone()[0])

    def restore_output_archive(self) -> list[dict]:
        """Put the archived output back, before this session's results; returns the log."""
        with self._conn_lock:
            rows = self.conn.execute(
                f"SELECT {self._OUTPUT_COLS} FROM output_archive "
                "WHERE id NOT IN (SELECT id FROM output_log) "
                "ORDER BY archived_ts, position, ts").fetchall()
            self.conn.execute("UPDATE output_log SET position = position + ?", [len(rows)])
            for i, row in enumerate(rows):
                self.conn.execute(
                    f"INSERT INTO output_log ({self._OUTPUT_COLS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    [row[0], i, *row[2:]])
            self.conn.execute("DELETE FROM output_archive")
            paused = self.get_project_meta("archived_autosave_path")
            if paused and not self.get_project_meta("autosave_path"):
                self.set_project_meta("autosave_path", paused)
            self.set_project_meta("archived_autosave_path", "")
        return self.list_output()

    def clear_output_archive(self) -> int:
        with self._conn_lock:
            n = self.output_archive_count()
            self.conn.execute("DELETE FROM output_archive")
            self.set_project_meta("archived_autosave_path", "")
        return n

    def delete_pipeline(self, pipeline_id: str) -> bool:
        self.conn.execute("DELETE FROM pipelines WHERE id = ?", [pipeline_id])
        self.conn.execute("DELETE FROM schedules WHERE kind = 'pipeline' AND ref_id = ?",
                          [pipeline_id])
        return True

    # ------------------------------------------------------------------
    # schedules (interval-based automation)
    # ------------------------------------------------------------------

    def save_schedule(self, schedule_id: str | None, *, name: str, kind: str,
                      ref_id: str | None = None, payload: dict | None = None,
                      interval_minutes: int = 60, enabled: bool = True) -> dict:
        sid = schedule_id or f"sched_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}"
        self.conn.execute(
            """
            INSERT INTO schedules (id, name, kind, ref_id, payload_json, interval_minutes, enabled)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (id) DO UPDATE SET
                name = excluded.name, kind = excluded.kind, ref_id = excluded.ref_id,
                payload_json = excluded.payload_json,
                interval_minutes = excluded.interval_minutes,
                enabled = excluded.enabled
            """,
            [sid, name or "Schedule", kind, ref_id,
             json.dumps(payload or {}, default=str), int(interval_minutes), bool(enabled)],
        )
        return self.get_schedule(sid)

    def _schedule_row(self, row) -> dict:
        (sid, name, kind, ref_id, payload_json, interval, enabled,
         last_run, last_status, created) = row
        try:
            payload = json.loads(payload_json or "{}")
        except json.JSONDecodeError:
            payload = {}
        return {
            "id": sid, "name": name, "kind": kind, "ref_id": ref_id,
            "payload": payload, "interval_minutes": interval, "enabled": bool(enabled),
            "last_run_ts": str(last_run) if last_run else None,
            "last_status": last_status,
            "created_ts": str(created) if created else None,
        }

    _SCHED_COLS = ("id, name, kind, ref_id, payload_json, interval_minutes, "
                   "enabled, last_run_ts, last_status, created_ts")

    def list_schedules(self, enabled_only: bool = False) -> list[dict]:
        sql = f"SELECT {self._SCHED_COLS} FROM schedules"
        if enabled_only:
            sql += " WHERE enabled = TRUE"
        sql += " ORDER BY created_ts DESC"
        return [self._schedule_row(r) for r in self.conn.execute(sql).fetchall()]

    def get_schedule(self, schedule_id: str) -> dict | None:
        row = self.conn.execute(
            f"SELECT {self._SCHED_COLS} FROM schedules WHERE id = ?", [schedule_id]
        ).fetchone()
        return self._schedule_row(row) if row else None

    def delete_schedule(self, schedule_id: str) -> bool:
        self.conn.execute("DELETE FROM schedules WHERE id = ?", [schedule_id])
        return True

    def mark_schedule_run(self, schedule_id: str, status: str,
                          result_json: str | None = None) -> None:
        self.conn.execute(
            "UPDATE schedules SET last_run_ts = current_timestamp, last_status = ?, "
            "last_result_json = ? WHERE id = ?",
            [status, result_json, schedule_id],
        )

    def get_schedule_result(self, schedule_id: str) -> dict | None:
        """The stored result envelope of a schedule's most recent run."""
        row = self.conn.execute(
            "SELECT last_result_json FROM schedules WHERE id = ?", [schedule_id]
        ).fetchone()
        if not row or not row[0]:
            return None
        try:
            return json.loads(row[0])
        except json.JSONDecodeError:
            return None

    # ------------------------------------------------------------------
    # dataset state (split file / weight, consumed by report tests)
    # ------------------------------------------------------------------

    def get_project_meta(self, key: str) -> str:
        with self._conn_lock:
            row = self.conn.execute("SELECT value FROM project_meta WHERE key = ?", [key]).fetchone()
        return row[0] if row else ""

    def set_project_meta(self, key: str, value: str) -> None:
        with self._conn_lock:
            self.conn.execute(
                "INSERT INTO project_meta (key, value) VALUES (?, ?) "
                "ON CONFLICT (key) DO UPDATE SET value = excluded.value", [key, value or ""])

    # ------------------------------------------------------------------
    # typed data tables (Prism-style workspace; part of the project file)
    # ------------------------------------------------------------------

    def _typed_table_row(self, row) -> dict:
        table_id, name, table_json, dataset_id, position, updated_ts = row
        try:
            table = json.loads(table_json) if table_json else {}
        except json.JSONDecodeError:
            table = {}
        return {
            "id": table_id,
            "name": name,
            "dataset_id": dataset_id,
            "table": table,
            "position": position,
            "updated_at": updated_ts.isoformat() if hasattr(updated_ts, "isoformat") else updated_ts,
        }

    def list_typed_tables(self) -> list[dict]:
        with self._conn_lock:
            rows = self.conn.execute(
                "SELECT id, name, table_json, dataset_id, position, updated_ts "
                "FROM typed_tables ORDER BY position NULLS LAST, updated_ts, name"
            ).fetchall()
        return [self._typed_table_row(r) for r in rows]

    def get_typed_table(self, table_id: str) -> dict:
        with self._conn_lock:
            row = self.conn.execute(
                "SELECT id, name, table_json, dataset_id, position, updated_ts "
                "FROM typed_tables WHERE id = ?", [table_id]
            ).fetchone()
        if not row:
            raise KeyError(f"Unknown data table: {table_id}")
        return self._typed_table_row(row)

    def upsert_typed_table(self, payload: dict) -> dict:
        """Create or update a table definition without touching its dataset."""
        table_id = str(payload.get("id") or "").strip()
        if not table_id:
            table_id = f"tt_{uuid.uuid4().hex[:12]}"
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", table_id):
            raise ValueError("table id may contain letters, digits, _ and - only")
        table = payload.get("table")
        if not isinstance(table, dict):
            raise ValueError("table must be a JSON object")
        name = str(payload.get("name") or table.get("name") or "Table").strip()[:200] or "Table"
        has_dataset_id = "dataset_id" in payload
        dataset_id = payload.get("dataset_id") or table.get("datasetId")
        if dataset_id is not None:
            dataset_id = str(dataset_id)
            if dataset_id and (not TABLE_RE.match(dataset_id) or dataset_id not in self._table_names()):
                # Keep the definition; a deleted dataset is recreated on the next
                # save. Do not block renames or project imports on it.
                dataset_id = None
        table_json = json.dumps(table, default=str)
        with self._conn_lock:
            existing = self.conn.execute(
                "SELECT position, dataset_id FROM typed_tables WHERE id = ?", [table_id]
            ).fetchone()
            if existing:
                # Metadata-only updates must not clear the working dataset known
                # to the engine; only an explicit dataset_id (or project import)
                # can change it.
                if not has_dataset_id:
                    dataset_id = existing[1]
                self.conn.execute(
                    "UPDATE typed_tables SET name = ?, table_json = ?, dataset_id = ?, "
                    "updated_ts = current_timestamp WHERE id = ?",
                    [name, table_json, dataset_id, table_id],
                )
            else:
                pos = self.conn.execute(
                    "SELECT COALESCE(MAX(position), 0) + 1 FROM typed_tables"
                ).fetchone()[0]
                self.conn.execute(
                    "INSERT INTO typed_tables (id, name, table_json, dataset_id, position) "
                    "VALUES (?, ?, ?, ?, ?)",
                    [table_id, name, table_json, dataset_id, pos],
                )
        return self.get_typed_table(table_id)

    def delete_typed_table(self, table_id: str) -> None:
        with self._conn_lock:
            self.conn.execute("DELETE FROM typed_tables WHERE id = ?", [table_id])

    def clear_typed_tables(self) -> None:
        with self._conn_lock:
            self.conn.execute("DELETE FROM typed_tables")

    # ------------------------------------------------------------------
    # report builder documents (part of the project file)
    # ------------------------------------------------------------------

    def list_reports(self) -> list[dict]:
        with self._conn_lock:
            rows = self.conn.execute(
                "SELECT id, doc_json FROM reports ORDER BY position NULLS LAST, updated_ts"
            ).fetchall()
        out = []
        for _id, doc_json in rows:
            try:
                doc = json.loads(doc_json) if doc_json else {}
            except json.JSONDecodeError:
                continue
            if isinstance(doc, dict):
                doc["id"] = _id
                out.append(doc)
        return out

    def upsert_report(self, doc: dict) -> dict:
        """Create or replace a report document (validated only for shape)."""
        if not isinstance(doc, dict):
            raise ValueError("report must be a JSON object")
        report_id = str(doc.get("id") or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", report_id):
            raise ValueError("report id may contain letters, digits, _ and - only")
        if not isinstance(doc.get("blocks", []), list):
            raise ValueError("report blocks must be a list")
        title = str(doc.get("title") or "Report")[:300]
        doc_json = json.dumps(doc, default=str)
        with self._conn_lock:
            exists = self.conn.execute("SELECT 1 FROM reports WHERE id = ?", [report_id]).fetchone()
            if exists:
                self.conn.execute(
                    "UPDATE reports SET title = ?, doc_json = ?, updated_ts = current_timestamp WHERE id = ?",
                    [title, doc_json, report_id],
                )
            else:
                pos = self.conn.execute("SELECT COALESCE(MAX(position), 0) + 1 FROM reports").fetchone()[0]
                self.conn.execute(
                    "INSERT INTO reports (id, title, doc_json, position) VALUES (?, ?, ?, ?)",
                    [report_id, title, doc_json, pos],
                )
        return doc

    def delete_report(self, report_id: str) -> None:
        with self._conn_lock:
            self.conn.execute("DELETE FROM reports WHERE id = ?", [report_id])

    def clear_reports(self) -> None:
        with self._conn_lock:
            self.conn.execute("DELETE FROM reports")

    def set_state(self, dataset_id: str, key: str, value: str) -> dict:
        self._validate_id(dataset_id)
        self.conn.execute(
            "INSERT INTO dataset_state (dataset_id, key, value) VALUES (?, ?, ?) "
            "ON CONFLICT (dataset_id, key) DO UPDATE SET value = excluded.value",
            [dataset_id, key, value or ""],
        )
        self._log_op(dataset_id, key, value or "")
        return {"dataset_id": dataset_id, "key": key, "value": value or ""}

    def _imputation_renamed(self, dataset_id: str, old: str, new: str) -> None:
        """The multiple-imputation setting follows its column (it cannot be set again by hand)."""
        if old != new and self.get_state(dataset_id, "imputation") == old:
            self.set_state(dataset_id, "imputation", new)

    def _imputation_dropped(self, dataset_id: str, gone: set[str]) -> None:
        """Deleting the imputation numbers of a dataset that holds ONE imputation makes it an ordinary
        dataset. With several, the setting stays and analyses refuse (``case_state.run``): the copies
        of a case must not count as separate cases. Call before the column goes."""
        col = self.get_state(dataset_id, "imputation")
        if col and col in gone and self.conn.execute(
                f'SELECT COUNT(DISTINCT "{col}") FROM "{dataset_id}"').fetchone()[0] <= 1:
            self.set_state(dataset_id, "imputation", "")

    def _store_user_missing(self, dataset_id: str, spec: dict[str, list[dict]]):
        self.conn.execute(
            "INSERT INTO dataset_state (dataset_id, key, value) VALUES (?, 'user_missing', ?) "
            "ON CONFLICT (dataset_id, key) DO UPDATE SET value = excluded.value",
            [dataset_id, json.dumps(spec)],
        )
        for col, ranges in spec.items():
            self._log_op(dataset_id, "missing_values",
                         f"MISSING VALUES {col} ({', '.join(_fmt_missing(r) for r in ranges)}).")

    def user_missing(self, dataset_id: str) -> dict[str, list[dict]]:
        """Declared user-missing codes per column.

        After an SPSS import the codes stay in the stored data and
        ``get_analysis_df`` masks them for analyses; Define Missing Values
        blanks the matching values in the data as well. Either way this
        records the definitions so they stay visible and are exported again.
        """
        raw = self.get_state(dataset_id, "user_missing")
        try:
            return json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            return {}

    def get_state(self, dataset_id: str, key: str) -> str:
        self._validate_id(dataset_id)
        row = self.conn.execute(
            "SELECT value FROM dataset_state WHERE dataset_id = ? AND key = ?",
            [dataset_id, key],
        ).fetchone()
        return row[0] if row else ""

    def get_analysis_df(
        self, dataset_id: str, columns: list[str] | None = None,
        max_rows: int = MAX_IN_MEMORY_ROWS,
    ):
        """Data for analyses, with declared user-missing codes masked.

        The stored values are left untouched (as SPSS does); only the analysis
        view treats the declared codes as missing. Exports and the data grid keep
        the raw values.
        """
        df = self.get_df(dataset_id, columns=columns, max_rows=max_rows)
        for col, ranges in self.user_missing(dataset_id).items():
            if col not in df.columns:
                continue
            series = df[col]
            mask = None
            for r in ranges:
                lo, hi = r.get("lo"), r.get("hi", r.get("lo"))
                if lo is None:
                    continue
                if isinstance(lo, str) or isinstance(hi, str):
                    piece = series.isin({lo, hi})
                else:
                    num = pd.to_numeric(series, errors="coerce")
                    piece = (num >= lo) & (num <= hi)
                mask = piece if mask is None else (mask | piece)
            if mask is not None:
                df.loc[mask, col] = np.nan if pd.api.types.is_numeric_dtype(series) else None
        return df

    # ------------------------------------------------------------------
    # data access
    # ------------------------------------------------------------------

    def levels(self, dataset_id: str, column: str) -> list:
        """Distinct values of a column (for dialog level pickers), capped."""
        self._validate_id(dataset_id)
        known = self._column_set(dataset_id)
        if column not in known:
            raise ValueError(f"Unknown column: {column}")
        rows = self.conn.execute(
            f'SELECT DISTINCT "{column}" FROM "{dataset_id}" WHERE "{column}" IS NOT NULL '
            f'ORDER BY 1 LIMIT 200'
        ).fetchall()
        return [r[0] for r in rows]

    def get_df(self, dataset_id: str, columns: list[str] | None = None, max_rows: int = MAX_IN_MEMORY_ROWS) -> "object":
        with self._conn_lock:
            self._validate_id(dataset_id)
            col_sql = "*" if not columns else ", ".join(f'"{c}"' for c in columns)
            df = self.conn.execute(
                f'SELECT {col_sql} FROM "{dataset_id}" LIMIT {max_rows + 1}'
            ).fetchdf()
        if len(df) > max_rows:
            raise ValueError(
                f"Dataset exceeds in-memory limit ({max_rows:,} rows); "
                "server-side aggregation lands in Phase 1."
            )
        return df

    def case_mask(self, dataset_id: str, expr: str) -> list[bool]:
        """Select Cases: whether each row (in table order) satisfies a guarded SQL condition.

        A missing (NULL) result counts as not selected, as in SPSS.
        """
        expr = (expr or "").strip()
        if not expr:
            raise ValueError("give a condition, e.g. age >= 18")
        template = "SELECT COALESCE(CAST(({expr}) AS BOOLEAN), FALSE) AS keep FROM {src}"
        with self._conn_lock:
            self._validate_id(dataset_id)
            try:
                expr = self._user_condition(dataset_id, expr, template)
                select_sql = template.replace("{expr}", expr)
                rows = self.conn.execute(select_sql.replace("{src}", f'"{dataset_id}"')).fetchall()
            except ValueError:
                raise
            except Exception as exc:  # DuckDB parse / binder errors
                raise ValueError(f"could not use the condition '{expr}': {exc}") from exc
        return [bool(r[0]) for r in rows]

    def get_df_sample(self, dataset_id: str, max_rows: int) -> "tuple[object, int]":
        """Up to ``max_rows`` rows for a fast chart preview, plus the true row
        count. Larger datasets are reduced to a repeatable random sample (not
        the first rows, which would bias any sorted dataset)."""
        max_rows = max(1, int(max_rows))
        with self._conn_lock:
            self._validate_id(dataset_id)
            total = self.conn.execute(f'SELECT COUNT(*) FROM "{dataset_id}"').fetchone()[0]
            if total <= max_rows:
                df = self.conn.execute(f'SELECT * FROM "{dataset_id}"').fetchdf()
            else:
                df = self.conn.execute(
                    f'SELECT * FROM "{dataset_id}" '
                    f"USING SAMPLE reservoir({max_rows} ROWS) REPEATABLE (42)"
                ).fetchdf()
        return df, int(total)

    def window(self, dataset_id: str, limit: int = 100_000, offset: int = 0) -> dict:
        """Row window for the spreadsheet view (JSON; Arrow later if needed)."""
        with self._conn_lock:
            self._validate_id(dataset_id)
            cols = [row[0] for row in self._describe(dataset_id)]
            n = self.conn.execute(f'SELECT COUNT(*) FROM "{dataset_id}"').fetchone()[0]
            col_sql = ", ".join(f'"{c}"' for c in cols)
            rows = self.conn.execute(
                f'SELECT {col_sql} FROM "{dataset_id}" LIMIT ? OFFSET ?',
                [int(limit), int(offset)],
            ).fetchall()
        return {
            "offset": offset,
            "limit": limit,
            "total": n,
            "columns": cols,
            "rows": [list(r) for r in rows],
        }

    @staticmethod
    def _coerce_cell(value, dtype: str):
        """Coerce a spreadsheet value to the target DuckDB column type.

        Raises ValueError when the value cannot represent the type, so the
        caller can report a per-cell error instead of failing the batch.
        """
        if value is None or value == "":
            return None
        dt = (dtype or "VARCHAR").upper()
        base = dt.split("(")[0]
        if base in _NUMERIC_DUCK_TYPES:
            if isinstance(value, bool):
                return int(value)
            if isinstance(value, (int, float)):
                return value
            text = str(value).strip()
            if base in {"DECIMAL", "DOUBLE", "FLOAT", "REAL"}:
                try:
                    return float(text)
                except ValueError:
                    raise ValueError(f"'{value}' is not a valid number")
            try:
                return int(float(text))
            except ValueError:
                raise ValueError(f"'{value}' is not a valid integer")
        if base == "BOOLEAN":
            if isinstance(value, bool):
                return value
            text = str(value).strip().lower()
            if text in {"true", "1", "yes", "y"}:
                return True
            if text in {"false", "0", "no", "n"}:
                return False
            raise ValueError(f"'{value}' is not a valid boolean")
        if (
            (base == "DATE" or base.startswith("TIMESTAMP"))
            and isinstance(value, (int, float))
            and not isinstance(value, bool)
        ):
            # The grid sends typed dates as spreadsheet serials (days since 1899-12-30).
            try:
                if base == "DATE":
                    return date(1899, 12, 30) + timedelta(days=int(value))
                return datetime(1899, 12, 30) + timedelta(days=float(value))
            except (OverflowError, ValueError):
                raise ValueError(f"'{value}' is not a valid date")
        return value

    # Columns added in the spreadsheet whose type follows their contents until the
    # user sets a type or measure for them in Variable View.
    def _auto_typed(self, dataset_id: str, present: bool = True) -> set[str]:
        raw = self.get_state(dataset_id, "auto_typed")
        try:
            names = set(json.loads(raw)) if raw else set()
        except (json.JSONDecodeError, TypeError):
            names = set()
        return names & self._column_set(dataset_id) if present else names

    def _auto_typed_renamed(self, dataset_id: str, old: str, new: str) -> None:
        auto = self._auto_typed(dataset_id, present=False)
        if old in auto:
            self._auto_typed_set(dataset_id, (auto - {old}) | {new})

    def _auto_typed_set(self, dataset_id: str, names: set[str]) -> None:
        self.conn.execute(
            "INSERT INTO dataset_state (dataset_id, key, value) VALUES (?, 'auto_typed', ?) "
            "ON CONFLICT (dataset_id, key) DO UPDATE SET value = excluded.value",
            [dataset_id, json.dumps(sorted(names))],
        )

    def _all_numeric(self, dataset_id: str, col: str) -> bool:
        """Every value of the column reads as a number (and there is at least one)."""
        n, bad = self.conn.execute(
            f'SELECT COUNT("{col}"), COUNT(*) FILTER (WHERE "{col}" IS NOT NULL AND '
            f'TRY_CAST(TRIM(CAST("{col}" AS VARCHAR)) AS DOUBLE) IS NULL) FROM "{dataset_id}"'
        ).fetchone()
        return n > 0 and bad == 0

    def _to_double(self, dataset_id: str, col: str) -> None:
        self._rebuild(dataset_id, f'SELECT * REPLACE (TRY_CAST(TRIM("{col}") AS DOUBLE) AS "{col}") FROM {{src}}')
        self._log_op(dataset_id, "alter_type", f"ALTER TYPE {col} (DOUBLE).")

    def _to_text(self, dataset_id: str, col: str) -> None:
        # Whole numbers read 5, not 5.0.
        self._rebuild(
            dataset_id,
            f'SELECT * REPLACE (CASE WHEN "{col}" = TRUNC("{col}") AND ABS("{col}") < 1e15 '
            f'THEN CAST(CAST("{col}" AS BIGINT) AS VARCHAR) ELSE CAST("{col}" AS VARCHAR) END '
            f'AS "{col}") FROM {{src}}',
        )
        self._log_op(dataset_id, "alter_type", f"ALTER TYPE {col} (VARCHAR).")

    def _set_measure(self, dataset_id: str, col: str, measure: str) -> None:
        self.conn.execute(
            "UPDATE dataset_vars SET measure = ?, kind = NULL WHERE dataset_id = ? AND name = ?",
            [measure, dataset_id, col],
        )

    def update_cells(self, dataset_id: str, edits: list[dict], offset: int = 0) -> dict:
        """Write spreadsheet edits back to DuckDB by rowid.

        Sheet layout: row 0 = header (column names), data rows start at 1.
        Dataset row index = sheet_row - 1; duckdb rowid = offset + row index.

        Values are coerced to the target column type; each failure is reported
        as ``{"row", "column", "message"}`` (row is the data-row index) so the
        grid can highlight the offending cell.
        """
        self._validate_id(dataset_id)
        # Rows deleted in place (by an older version) leave rowid gaps.
        self._compact_rows(dataset_id)
        describe = self._describe(dataset_id)
        cols = [row[0] for row in describe]
        types = {row[0]: row[1] for row in describe}
        # A spreadsheet-added column still numeric becomes text when text is typed in.
        auto = self._auto_typed(dataset_id)
        touched_auto: set[str] = set()
        for edit in edits:
            for col_idx, val in (edit.get("values") or {}).items():
                i = int(col_idx)
                if not (0 <= i < len(cols)) or cols[i] not in auto:
                    continue
                col = cols[i]
                touched_auto.add(col)
                if (isinstance(val, str) and val.strip()
                        and types[col].upper().split("(")[0] in _NUMERIC_DUCK_TYPES):
                    try:
                        float(val.strip())
                    except ValueError:
                        self._to_text(dataset_id, col)
                        self._set_measure(dataset_id, col, "nominal")
                        types[col] = "VARCHAR"
        updated = 0
        errors: list[dict] = []
        for edit in edits:
            sheet_row = edit.get("row")
            values = edit.get("values") or {}
            if sheet_row is None:
                continue
            data_row = int(sheet_row) - 1
            if data_row < 0:
                continue  # header row: not part of the dataset
            rowid_val = int(offset) + data_row
            for col_idx, val in values.items():
                col_idx = int(col_idx)
                if not (0 <= col_idx < len(cols)):
                    errors.append(
                        {"row": data_row, "column": f"#{col_idx}",
                         "message": f"Column index out of range: {col_idx}"}
                    )
                    continue
                col = cols[col_idx]
                try:
                    coerced = self._coerce_cell(val, types.get(col, "VARCHAR"))
                    changed = self.conn.execute(
                        f'UPDATE "{dataset_id}" SET "{col}" = ? WHERE rowid = ? RETURNING 1',
                        [coerced, rowid_val],
                    ).fetchall()
                    if not changed:
                        errors.append(
                            {"row": data_row, "column": col,
                             "message": "This row does not exist in the dataset yet."}
                        )
                        continue
                    updated += 1
                except Exception as exc:  # type mismatch etc.
                    errors.append(
                        {"row": data_row, "column": col, "message": str(exc)}
                    )
        # ...and numeric again once every value it holds is a number.
        for col in touched_auto:
            if types[col].upper().startswith("VARCHAR") and self._all_numeric(dataset_id, col):
                self._to_double(dataset_id, col)
                self._set_measure(dataset_id, col, "scale")
        if updated:
            self._log_op(
                dataset_id, "edit_cells",
                f"MODIFY CELLS {updated} VALUE(S) IN DATASET.",
            )
            self._bump_version(dataset_id)
        return {"updated": updated, "errors": errors}

    def replace_dataset(self, dataset_id: str, columns: list, rows: list[list]) -> dict:
        """Replace the dataset wholesale with the spreadsheet's current content.

        Used for structural edits (insert/delete column/row, header renames)
        made in the Univer sheet. Column names are sanitized and uniquified.
        """
        self._validate_id(dataset_id)
        seen: set[str] = set()
        final_cols: list[str] = []
        for col in columns:
            base = sanitize_table_name(str(col) if col not in (None, "") else "col")
            name = base
            i = 2
            while name.casefold() in seen:
                name = f"{base}_{i}"
                i += 1
            seen.add(name.casefold())
            final_cols.append(name)

        old_vars = self.variable_metadata(dataset_id)
        old_types = {name: _type_family(t) for name, t, *_ in self._describe(dataset_id)}
        df = pd.DataFrame(rows, columns=final_cols)
        tmp = self._next_free_name(f"__replace_{dataset_id}")
        self.conn.register("__replace_view", df)
        try:
            try:
                self.conn.execute(f'CREATE TABLE "{tmp}" AS SELECT * FROM __replace_view')
            except Exception:
                self.conn.execute(f'DROP TABLE IF EXISTS "{tmp}"')
                raise
        finally:
            self.conn.unregister("__replace_view")
        self.conn.execute(f'DROP TABLE "{dataset_id}"')
        self.conn.execute(f'ALTER TABLE "{tmp}" RENAME TO "{dataset_id}"')

        self.conn.execute("DELETE FROM dataset_vars WHERE dataset_id = ?", [dataset_id])
        # A column that keeps its name keeps its label; its measure, value labels and type too
        # while it holds the same kind of values (number, text or date).
        new_types = {name: _type_family(t) for name, t, *_ in self._describe(dataset_id)}
        extra = {}
        for name in final_cols:
            if name not in old_vars:
                continue
            if old_types.get(name) == new_types.get(name):
                extra[name] = old_vars[name]
            else:
                extra[name] = {"label": old_vars[name]["label"]}
        self._sync_var_metadata(dataset_id, extra or None)
        self._log_op(dataset_id, "replace", "REPLACE DATASET FROM SPREADSHEET.")
        self._bump_version(dataset_id)
        return self.meta(dataset_id)

    def query_arrow(
        self,
        dataset_id: str,
        columns: list[str] | None = None,
        offset: int = 0,
        limit: int | None = None,
        sort: str | None = None,
        filters: list[dict] | None = None,
        labels: bool = False,
        search: str | None = None,
    ) -> bytes:
        """Return an Arrow IPC stream (grid data never goes through JSON).

        When ``labels`` is true the Arrow schema fields are the variable
        *labels* (uniquified) rather than the raw column names — used by the
        read-only Data View so headers are human-friendly.

        ``search`` applies a case-insensitive substring match across every
        selected column (cast to text), combined with any ``filters``.
        """
        with self._conn_lock:
            self._validate_id(dataset_id)
            known = self._column_set(dataset_id)
            if not columns:
                columns = [row[0] for row in self._describe(dataset_id)]
            for c in columns:
                if c not in known:
                    raise ValueError(f"Unknown column: {c}")
            if limit is None or limit > GRID_ROW_CAP:
                limit = GRID_ROW_CAP
            if labels:
                label_map = dict(
                    self.conn.execute(
                        "SELECT name, label FROM dataset_vars WHERE dataset_id = ?",
                        [dataset_id],
                    ).fetchall()
                )
                used: set[str] = set()
                select_list = []
                for c in columns:
                    alias = label_map.get(c) or c
                    base, i = alias, 2
                    while alias in used:
                        alias = f"{base} ({i})"
                        i += 1
                    used.add(alias)
                    select_list.append(f'"{c}" AS "{alias.replace(chr(34), chr(34) * 2)}"')
                select_sql = ", ".join(select_list)
            else:
                select_sql = ", ".join(f'"{c}"' for c in columns)
            sql = f'SELECT {select_sql} FROM "{dataset_id}"'
            params: list = []
            where: list[str] = []
            if filters:
                allowed_ops = {"=", "!=", "<", "<=", ">", ">=", "LIKE"}
                for f in filters:
                    col, op, value = f.get("col"), f.get("op"), f.get("value")
                    if col not in known:
                        raise ValueError(f"Unknown column in filter: {col}")
                    if op not in allowed_ops:
                        raise ValueError(f"Unsupported filter op: {op}")
                    where.append(f'"{col}" {op} ?')
                    params.append(value)
            if search:
                term = f"%{search}%"
                ors = " OR ".join(f'CAST("{c}" AS VARCHAR) ILIKE ?' for c in columns)
                where.append(f"({ors})")
                params.extend([term] * len(columns))
            if where:
                sql += " WHERE " + " AND ".join(where)
            if sort:
                try:
                    col, direction = sort.rsplit(":", 1)
                except ValueError:
                    raise ValueError(f"Bad sort spec: {sort}")
                if col not in known or direction not in ("asc", "desc"):
                    raise ValueError(f"Bad sort spec: {sort}")
                sql += f' ORDER BY "{col}" {direction.upper()}'
            sql += f" LIMIT {int(limit)} OFFSET {int(offset)}"
            table = self.conn.execute(sql, params).to_arrow_table()
        sink = pa.BufferOutputStream()
        with pa.ipc.new_stream(sink, table.schema) as writer:
            writer.write_table(table)
        return sink.getvalue().to_pybytes()

    def count(self, dataset_id: str, search: str | None = None) -> dict:
        """Row counts for grid paging: total rows and rows matching ``search``."""
        self._validate_id(dataset_id)
        with self._conn_lock:
            total = self.conn.execute(
                f'SELECT COUNT(*) FROM "{dataset_id}"'
            ).fetchone()[0]
            if not search:
                return {"total": total, "matched": total}
            cols = [row[0] for row in self._describe(dataset_id)]
            term = f"%{search}%"
            ors = " OR ".join(f'CAST("{c}" AS VARCHAR) ILIKE ?' for c in cols)
            matched = self.conn.execute(
                f'SELECT COUNT(*) FROM "{dataset_id}" WHERE {ors}',
                [term] * len(cols),
            ).fetchone()[0]
        return {"total": total, "matched": matched}

    def summary(self, dataset_id: str) -> dict:
        """Per-column profile via DuckDB ``SUMMARIZE`` (type, null %, distinct,
        min/max/mean/std, quartiles). Cached per dataset version."""
        self._validate_id(dataset_id)
        version = self.version(dataset_id)
        key = (dataset_id, version)
        cached = self._summary_cache.get(key)
        if cached is not None:
            return cached
        with self._conn_lock:
            rows = self.conn.execute(f'SUMMARIZE "{dataset_id}"').fetchall()
            # SUMMARIZE's approx_unique is a HyperLogLog estimate (33 distinct
            # names in mtcars's 32 rows); count exactly instead.
            names = [r[0] for r in rows]
            exact = {}
            if names:
                sel = ", ".join('COUNT(DISTINCT "' + n.replace('"', '""') + '")' for n in names)
                exact = dict(zip(names, self.conn.execute(f'SELECT {sel} FROM "{dataset_id}"').fetchone()))
        cols = [
            "column_name", "column_type", "min", "max", "approx_unique",
            "avg", "std", "q25", "q50", "q75", "count", "null_percentage",
        ]
        variables = []
        for row in rows:
            d = dict(zip(cols, row))
            variables.append(
                {
                    "name": d["column_name"],
                    "type": d["column_type"],
                    "min": d["min"],
                    "max": d["max"],
                    "distinct": int(exact[d["column_name"]]) if d["column_name"] in exact else None,
                    "mean": d["avg"],
                    "std": d["std"],
                    "q25": d["q25"],
                    "median": d["q50"],
                    "q75": d["q75"],
                    "count": int(d["count"]) if d["count"] is not None else None,
                    "null_pct": float(d["null_percentage"]) if d["null_percentage"] is not None else None,
                }
            )
        out = {
            "id": dataset_id,
            "n": self.meta(dataset_id)["n"],
            "version": version,
            "variables": variables,
        }
        self._summary_cache[key] = out
        for stale in [k for k in self._summary_cache if k[0] == dataset_id and k != key]:
            self._summary_cache.pop(stale, None)
        return out

    def export_dataset(self, dataset_id: str, fmt: str) -> tuple[bytes, list[str]]:
        """The dataset as SPSS, Stata, Excel, Parquet or CSV, with its variable metadata."""
        import data_io

        df = self.get_df(dataset_id)
        um = self.user_missing(dataset_id)
        meta = {v["name"]: {"label": v.get("label"), "measure": v.get("measure"), "value_labels": v.get("value_labels"),
                            "user_missing": um.get(v["name"])}
                for v in self.meta(dataset_id).get("variables", [])}
        return data_io.write(df, meta, fmt)

    def export_csv(self, dataset_id: str, columns: list[str] | None = None) -> str:
        """Whole-dataset CSV export (optionally a column subset)."""
        self._validate_id(dataset_id)
        known = self._column_set(dataset_id)
        if columns:
            for c in columns:
                if c not in known:
                    raise ValueError(f"Unknown column: {c}")
            select_sql = ", ".join(f'"{c}"' for c in columns)
        else:
            select_sql = "*"
        with self._conn_lock:
            df = self.conn.execute(
                f'SELECT {select_sql} FROM "{dataset_id}"'
            ).fetchdf()
        return df.to_csv(index=False)


# Methods that are heavy on pure-Python materialization (rows / DataFrames /
# Arrow payloads) manage their own `_conn_lock` scoped narrowly around the
# actual DuckDB query, so they never hold the connection lock while allocating
# large Python structures (which made navigation feel slow). Everything else
# gets a whole-method lock: DuckDB keeps prepared-statement/parameter state on
# the single shared connection, so an execute + its fetch must be atomic or a
# second thread's unrelated query corrupts it (intermittent 500s /
# "TypeError: Failed to fetch").
_HEAVY_SELF_LOCKED = {"get_df", "window", "query_arrow", "summary", "export_csv", "count"}


def _lock_public_methods(cls):
    """Acquire ``self._conn_lock`` for the whole body of each public method."""
    for name, value in list(vars(cls).items()):
        if name.startswith("_") or name in _HEAVY_SELF_LOCKED or not callable(value):
            continue
        method = value

        def wrap(method=method):
            def locked(self, *args, **kwargs):
                with self._conn_lock:
                    return method(self, *args, **kwargs)

            locked.__name__ = method.__name__
            locked.__doc__ = method.__doc__
            return locked

        setattr(cls, name, wrap(method))
    return cls


DatasetManager = _lock_public_methods(DatasetManager)
