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
import os
import re
import tempfile
from pathlib import Path

import duckdb
import pandas as pd
import pyarrow as pa
import pyreadstat

TABLE_RE = re.compile(r"^[A-Za-z0-9_]+$")
MAX_IN_MEMORY_ROWS = 5_000_000
GRID_ROW_CAP = 500_000  # max rows served to the client grid in one request (Phase 1)

DEFAULT_LEGACY_DATASETS = (
    Path(__file__).resolve().parents[2] / "Statistics WebApp" / "datasets"
)

# Self-contained example datasets bundled with the desktop app (not part of the
# legacy repo). Every CSV here is registered as a builtin on startup.
EMBEDDED_DATASETS_DIR = Path(__file__).resolve().parent / "data" / "datasets"

_MEASURE_BY_TYPE = {
    "BIGINT": "scale", "HUGEINT": "scale", "INTEGER": "scale", "SMALLINT": "scale",
    "TINYINT": "scale", "UTINYINT": "scale", "UINTEGER": "scale", "UBIGINT": "scale",
    "USMALLINT": "scale", "DOUBLE": "scale", "FLOAT": "scale", "REAL": "scale",
    "DECIMAL": "scale", "DATE": "ordinal", "TIMESTAMP": "ordinal", "TIME": "ordinal",
}


def sanitize_table_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", name).strip("_")
    if not cleaned:
        cleaned = "dataset"
    if cleaned[0].isdigit():
        cleaned = "ds_" + cleaned
    return cleaned


class DatasetManager:
    def __init__(self, data_dir: str | os.PathLike | None = None, legacy_dir=None):
        if data_dir is None:
            data_dir = os.environ.get("STATSDESKTOP_DATA_DIR")
        if data_dir is None:
            data_dir = Path.home() / ".statistics-desktop"
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.conn = duckdb.connect(str(self.data_dir / "datasets.duckdb"))
        if legacy_dir is None:
            legacy_dir = os.environ.get("STATSDESKTOP_LEGACY_DATASETS")
        self.legacy_dir = Path(legacy_dir) if legacy_dir else DEFAULT_LEGACY_DATASETS
        self.builtin_names: set[str] = set()
        self._init_meta_tables()
        self._register_builtins()

    # ------------------------------------------------------------------
    # setup
    # ------------------------------------------------------------------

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
                self._sync_var_metadata(name)

    def _table_names(self) -> list[str]:
        rows = self.conn.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'"
        ).fetchall()
        return [r[0] for r in rows]

    def _validate_id(self, dataset_id: str):
        if not TABLE_RE.match(dataset_id or "") or dataset_id not in self._table_names():
            raise KeyError(f"Unknown dataset: {dataset_id}")

    def _label_for(self, dataset_id: str) -> str:
        return dataset_id.replace("_", " ").title()

    def _describe(self, dataset_id: str) -> list[tuple]:
        return self.conn.execute(f'DESCRIBE "{dataset_id}"').fetchall()

    def _next_free_name(self, base: str) -> str:
        existing = set(self._table_names())
        name = base
        i = 2
        while name in existing:
            name = f"{base}_{i}"
            i += 1
        return name

    def _register_df(self, df: pd.DataFrame, base: str) -> str:
        name = self._next_free_name(base)
        self.conn.register("__import_view", df)
        self.conn.execute(f'CREATE TABLE "{name}" AS SELECT * FROM __import_view')
        self.conn.unregister("__import_view")
        return name

    def _sync_var_metadata(self, dataset_id: str, extra: dict[str, dict] | None = None):
        """Seed metadata rows for every column (label=name, inferred measure)."""
        rows = self._describe(dataset_id)
        for col_name, col_type, *_ in rows:
            info = (extra or {}).get(col_name, {})
            label = info.get("label", col_name)
            measure = info.get(
                "measure", _MEASURE_BY_TYPE.get(col_type.upper(), "nominal")
            )
            value_labels = info.get("value_labels")
            self.conn.execute(
                """
                INSERT INTO dataset_vars (dataset_id, name, label, measure, value_labels)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (dataset_id, name) DO UPDATE SET
                    label = COALESCE(excluded.label, dataset_vars.label),
                    measure = COALESCE(excluded.measure, dataset_vars.measure),
                    value_labels = COALESCE(excluded.value_labels, dataset_vars.value_labels)
                """,
                [dataset_id, col_name, label, measure,
                 json.dumps(value_labels) if value_labels else None],
            )

    def _log_op(self, dataset_id: str, op: str, syntax: str):
        self.conn.execute(
            "INSERT INTO dataset_ops (dataset_id, op, syntax) VALUES (?, ?, ?)",
            [dataset_id, op, syntax],
        )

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

    # ------------------------------------------------------------------
    # dataset listing / meta
    # ------------------------------------------------------------------

    def list_datasets(self) -> list[dict]:
        out = []
        for name in self._table_names():
            if name.startswith("__"):
                continue
            n = self.conn.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
            out.append(
                {
                    "id": name,
                    "label": self._label_for(name),
                    "n": n,
                    "source": "builtin" if name in self.builtin_names else "imported",
                }
            )
        return sorted(out, key=lambda d: (d["source"] != "builtin", d["label"].lower()))

    def meta(self, dataset_id: str) -> dict:
        self._validate_id(dataset_id)
        rows = self._describe(dataset_id)
        n = self.conn.execute(f'SELECT COUNT(*) FROM "{dataset_id}"').fetchone()[0]
        variables = []
        for name, dtype, *_ in rows:
            label, measure, value_labels = name, "nominal", None
            meta_row = self.conn.execute(
                "SELECT label, measure, value_labels FROM dataset_vars "
                "WHERE dataset_id = ? AND name = ?",
                [dataset_id, name],
            ).fetchone()
            if meta_row:
                label, measure, value_labels = meta_row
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
                    "value_labels": value_labels,
                    "missing": missing,
                }
            )
        return {"id": dataset_id, "label": self._label_for(dataset_id), "n": n, "variables": variables}

    def _snapshot_original(self, dataset_id: str):
        """Save the import-time state so the dataset can be reset later."""
        snap = f"__orig_{dataset_id}"
        self.conn.execute(f'DROP TABLE IF EXISTS "{snap}"')
        self.conn.execute(
            f'CREATE TABLE "{snap}" AS SELECT * FROM "{dataset_id}"'
        )

    def reset(self, dataset_id: str) -> dict:
        """Reset a dataset to its import-time state (or re-read builtin CSV).

        The ops log remains as a record; version bumps so cached results
        invalidate.
        """
        self._validate_id(dataset_id)
        if dataset_id in self.builtin_names:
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
        self._sync_var_metadata(dataset_id)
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

    def delete_dataset(self, dataset_id: str):
        self._validate_id(dataset_id)
        self.conn.execute(f'DROP TABLE "{dataset_id}"')
        self.conn.execute(f'DROP TABLE IF EXISTS "__orig_{dataset_id}"')
        self.conn.execute("DELETE FROM dataset_vars WHERE dataset_id = ?", [dataset_id])
        self.conn.execute("DELETE FROM dataset_ops WHERE dataset_id = ?", [dataset_id])

    # ------------------------------------------------------------------
    # variables metadata
    # ------------------------------------------------------------------

    def update_variables(self, dataset_id: str, variables: list[dict]):
        self._validate_id(dataset_id)
        known = {v["name"] for v in self.meta(dataset_id)["variables"]}
        for var in variables:
            name = var.get("name")
            if name not in known:
                raise ValueError(f"Unknown column: {name}")
            label = var.get("label")
            measure = var.get("measure")
            if measure is not None and measure not in ("nominal", "ordinal", "scale"):
                raise ValueError(f"Bad measure level: {measure}")
            self.conn.execute(
                "UPDATE dataset_vars SET label = COALESCE(?, label), "
                "measure = COALESCE(?, measure) WHERE dataset_id = ? AND name = ?",
                [label, measure, dataset_id, name],
            )
            if label:
                self._log_op(dataset_id, "variable_label",
                             f'VARIABLE LABELS {name} "{label}".')
        return self.meta(dataset_id)

    # ------------------------------------------------------------------
    # imports
    # ------------------------------------------------------------------

    def import_file(self, raw: bytes, filename: str) -> dict:
        stem = sanitize_table_name(Path(filename).stem)
        ext = Path(filename).suffix.lower()
        with tempfile.NamedTemporaryFile(suffix=ext or ".csv", delete=False) as tmp:
            tmp.write(raw)
            tmp_path = tmp.name
        try:
            if ext == ".sav":
                df, sav_meta = pyreadstat.read_sav(tmp_path)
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
            elif ext in (".xlsx", ".xlsm"):
                df = pd.read_excel(tmp_path)
                name = self._register_df(df, stem)
                self._sync_var_metadata(name)
            else:
                name = self._next_free_name(stem)
                self.conn.execute(
                    f'CREATE TABLE "{name}" AS SELECT * FROM read_csv_auto(?)', [tmp_path]
                )
                self._sync_var_metadata(name)
        finally:
            os.unlink(tmp_path)
        self._log_op(name, "import", f"GET FILE = '{filename}'.")
        self._snapshot_original(name)
        return self.meta(name)

    # ------------------------------------------------------------------
    # transforms
    # ------------------------------------------------------------------

    def _column_set(self, dataset_id: str) -> set[str]:
        return {row[0] for row in self._describe(dataset_id)}

    def transform(self, dataset_id: str, ops: list[dict]) -> dict:
        self._validate_id(dataset_id)
        for op in ops:
            kind = op.get("op")
            if kind == "filter":
                expr = op.get("expr")
                if not expr:
                    raise ValueError("filter requires 'expr'")
                self._rebuild(dataset_id, f"SELECT * FROM {{src}} WHERE {expr}")
                self._log_op(dataset_id, "filter", f"FILTER CASES WHERE {expr}.")
            elif kind == "drop_columns":
                cols = op.get("columns") or []
                drop = {c for c in cols if c in self._column_set(dataset_id)}
                keep = [c for c in self._column_set(dataset_id) if c not in drop]
                if not keep:
                    raise ValueError("Cannot drop all columns")
                keep_sql = ", ".join(f'"{c}"' for c in keep)
                self._rebuild(dataset_id, f"SELECT {keep_sql} FROM {{src}}")
                if drop:
                    self.conn.execute(
                        "DELETE FROM dataset_vars WHERE dataset_id = ? AND name IN "
                        f"({','.join('?' * len(drop))})",
                        [dataset_id, *drop],
                    )
                self._log_op(dataset_id, "drop_columns",
                             f"DELETE VARIABLES {' '.join(sorted(drop))}.")
            elif kind == "select_columns":
                cols = op.get("columns") or []
                missing = [c for c in cols if c not in self._column_set(dataset_id)]
                if missing:
                    raise ValueError(f"Unknown columns: {missing}")
                if not cols:
                    raise ValueError("select_columns requires non-empty 'columns'")
                cols_sql = ", ".join(f'"{c}"' for c in cols)
                self._rebuild(dataset_id, f"SELECT {cols_sql} FROM {{src}}")
                self._log_op(dataset_id, "select_columns",
                             f"KEEP VARIABLES {' '.join(cols)}.")
            elif kind == "recode":
                column = op.get("column")
                mapping = op.get("mapping") or {}
                if column not in self._column_set(dataset_id):
                    raise ValueError(f"Unknown column: {column}")
                cases, params = [], []
                for old, new in mapping.items():
                    cases.append(f'WHEN "{column}" = ? THEN ?')
                    params.extend([old, new])
                if not cases:
                    raise ValueError("recode requires non-empty 'mapping'")
                case_sql = " ".join(cases)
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
                cols_sql = ", ".join(f'"{c}"' for c in self._column_set(dataset_id))
                self._rebuild(
                    dataset_id,
                    f"SELECT {cols_sql}, ({expr}) AS \"{column}\" FROM {{src}}",
                )
                self._sync_var_metadata(dataset_id)
                self._log_op(dataset_id, "compute", f"COMPUTE {column} = {expr}.")
            elif kind == "drop_na":
                cols = op.get("columns") or [c for c in self._column_set(dataset_id)]
                missing = [c for c in cols if c not in self._column_set(dataset_id)]
                if missing:
                    raise ValueError(f"Unknown columns: {missing}")
                where = " OR ".join(f'"{c}" IS NULL' for c in cols)
                self.conn.execute(f'DELETE FROM "{dataset_id}" WHERE {where}')
                self._log_op(
                    dataset_id, "drop_na",
                    f"SELECT IF (NOT MISSING({' '.join(cols)})).",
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
                self._rebuild(
                    dataset_id,
                    f'SELECT * FROM {{src}} ORDER BY {", ".join(clauses)}',
                )
                self._log_op(dataset_id, "sort", f"SORT CASES BY {', '.join(clauses)}.")
            else:
                raise ValueError(f"Unknown transform op: {kind}")
        self._bump_version(dataset_id)
        return self.meta(dataset_id)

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
            self.conn.execute(f'CREATE TABLE "{result}" AS {join_sql}')

        self._sync_var_metadata(result)
        self._log_op(
            result, "merge",
            f"MERGE {left} WITH {right} (MODE={how.upper()}) INTO {result}.",
        )
        self._snapshot_original(result)
        return self.meta(result)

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

    def window(self, dataset_id: str, limit: int = 100_000, offset: int = 0) -> dict:
        """Row window for the spreadsheet view (JSON; Arrow later if needed)."""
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

    def update_cells(self, dataset_id: str, edits: list[dict], offset: int = 0) -> dict:
        """Write spreadsheet edits back to DuckDB by rowid.

        Sheet layout: row 0 = header (column names), data rows start at 1.
        Dataset row index = sheet_row - 1; duckdb rowid = offset + row index.
        """
        self._validate_id(dataset_id)
        cols = [row[0] for row in self._describe(dataset_id)]
        updated = 0
        errors = []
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
                    errors.append(f"Column index out of range: {col_idx}")
                    continue
                col = cols[col_idx]
                try:
                    self.conn.execute(
                        f'UPDATE "{dataset_id}" SET "{col}" = ? WHERE rowid = ?',
                        [val, rowid_val],
                    )
                    updated += 1
                except Exception as exc:  # type mismatch etc.
                    errors.append(f"{col}: {exc}")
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
            while name in seen:
                name = f"{base}_{i}"
                i += 1
            seen.add(name)
            final_cols.append(name)

        old_vars = {v["name"]: v for v in self.meta(dataset_id)["variables"]}
        df = pd.DataFrame(rows, columns=final_cols)
        tmp = f"__replace_{dataset_id}"
        self.conn.register("__replace_view", df)
        try:
            self.conn.execute(f'CREATE TABLE "{tmp}" AS SELECT * FROM __replace_view')
        finally:
            self.conn.unregister("__replace_view")
        self.conn.execute(f'DROP TABLE "{dataset_id}"')
        self.conn.execute(f'ALTER TABLE "{tmp}" RENAME TO "{dataset_id}"')

        self.conn.execute("DELETE FROM dataset_vars WHERE dataset_id = ?", [dataset_id])
        extra = {
            name: {"label": old_vars[name]["label"]}
            for name in final_cols
            if name in old_vars and old_vars[name]["label"] != name
        }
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
    ) -> bytes:
        """Return an Arrow IPC stream (grid data never goes through JSON)."""
        self._validate_id(dataset_id)
        known = self._column_set(dataset_id)
        if not columns:
            columns = [row[0] for row in self._describe(dataset_id)]
        for c in columns:
            if c not in known:
                raise ValueError(f"Unknown column: {c}")
        if limit is None or limit > GRID_ROW_CAP:
            limit = GRID_ROW_CAP
        sql = f'SELECT {", ".join(f"\"{c}\"" for c in columns)} FROM "{dataset_id}"'
        params: list = []
        if filters:
            clauses = []
            allowed_ops = {"=", "!=", "<", "<=", ">", ">=", "LIKE"}
            for f in filters:
                col, op, value = f.get("col"), f.get("op"), f.get("value")
                if col not in known:
                    raise ValueError(f"Unknown column in filter: {col}")
                if op not in allowed_ops:
                    raise ValueError(f"Unsupported filter op: {op}")
                clauses.append(f'"{col}" {op} ?')
                params.append(value)
            sql += " WHERE " + " AND ".join(clauses)
        if sort:
            try:
                col, direction = sort.rsplit(":", 1)
            except ValueError:
                raise ValueError(f"Bad sort spec: {sort}")
            if col not in known or direction not in ("asc", "desc"):
                raise ValueError(f"Bad sort spec: {sort}")
            sql += f' ORDER BY "{col}" {direction.upper()}'
        sql += f" LIMIT {int(limit)} OFFSET {int(offset)}"
        table = self.conn.execute(sql, params).fetch_arrow_table()
        sink = pa.BufferOutputStream()
        with pa.ipc.new_stream(sink, table.schema) as writer:
            writer.write_table(table)
        return sink.getvalue().to_pybytes()
