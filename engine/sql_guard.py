"""Validate user-supplied SQL before it runs on the dataset connection.

The SQL console and the filter/compute expressions of Data Preparation run on
the same DuckDB connection the app uses for imports, so DuckDB's file access
cannot simply be switched off. Instead every user statement is parsed by DuckDB
itself (``json_serialize_sql``) and the AST is checked:

- exactly one statement, and it must be a SELECT (DuckDB refuses to serialize
  anything else, so DDL/DML/COPY/ATTACH/INSTALL never pass);
- every table reference must be an existing dataset or a CTE of the query
  (this blocks replacement scans such as ``FROM 'C:/secret.csv'`` and other
  catalogs);
- table functions are limited to a small allow-list (no ``read_csv``,
  ``read_parquet``, ``read_text``, ``glob``, scanners, …);
- a few scalar functions that reach outside the database are denied.
"""

from __future__ import annotations

import json
from typing import Any, Iterable

# Table functions that only generate values; everything else (file readers,
# scanners, metadata functions) is rejected.
ALLOWED_TABLE_FUNCTIONS = {"range", "generate_series", "unnest"}

DENIED_SCALAR_FUNCTIONS = {"getenv", "read_text", "read_blob", "glob"}


def _walk(node: Any) -> Iterable[dict]:
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for item in node:
            yield from _walk(item)


def _cte_names(ast: Any) -> set[str]:
    names: set[str] = set()
    for node in _walk(ast):
        cte_map = node.get("cte_map")
        if isinstance(cte_map, dict):
            for entry in cte_map.get("map") or []:
                key = entry.get("key") if isinstance(entry, dict) else None
                if key:
                    names.add(key.lower())
    return names


def check_select(conn, sql: str, allowed_tables: Iterable[str]) -> None:
    """Raise ValueError unless ``sql`` is one SELECT over ``allowed_tables``."""
    try:
        statements = conn.extract_statements(sql)
    except Exception as exc:  # DuckDB parser error
        raise ValueError(f"SQL syntax error: {exc}") from exc
    if len(statements) != 1:
        raise ValueError("Only a single SQL statement is allowed")

    raw = conn.execute("SELECT json_serialize_sql(?)", [sql]).fetchone()[0]
    ast = json.loads(raw)
    if ast.get("error"):
        message = ast.get("error_message") or "invalid statement"
        if "Only SELECT" in message:
            message = "Only SELECT or WITH ... SELECT statements are allowed"
        raise ValueError(message)

    tables = {t.lower() for t in allowed_tables} | _cte_names(ast)
    for node in _walk(ast):
        kind = node.get("type")
        if kind == "BASE_TABLE":
            name = (node.get("table_name") or "").lower()
            if node.get("catalog_name") or node.get("schema_name") not in ("", "main"):
                raise ValueError(f"Table '{node.get('table_name')}' is outside the dataset store")
            if name not in tables:
                raise ValueError(
                    f"Unknown table '{node.get('table_name')}': only datasets can be queried"
                )
        elif kind == "TABLE_FUNCTION":
            fn = ((node.get("function") or {}).get("function_name") or "").lower()
            if fn not in ALLOWED_TABLE_FUNCTIONS:
                raise ValueError(f"Table function '{fn}' is not allowed (no file or external access)")
        elif node.get("class") == "FUNCTION":
            fn = (node.get("function_name") or "").lower()
            if fn in DENIED_SCALAR_FUNCTIONS:
                raise ValueError(f"Function '{fn}' is not allowed")
