"""Reading and writing the data formats of other statistics programs.

Import: SPSS (.sav, .zsav, .por), Stata (.dta), SAS (.sas7bdat, .xpt), R (.rds,
read by the bundled R), Parquet, Excel (.xlsx/.xlsm, with a sheet and a cell
range) and OpenDocument spreadsheets (.ods, read here from the file's XML), and
delimited text with locale options (delimiter, decimal mark, thousands
separator, encoding, missing-value codes).

Export: SPSS .sav and Stata .dta (with variable labels, value labels and, for
SPSS, measurement levels), Excel .xlsx (data plus a Variables sheet), Parquet
(labels kept in the file's metadata) and CSV.

Each reader returns ``(DataFrame, variable metadata, user-missing ranges)``; the
metadata is ``{column: {"label", "measure", "value_labels"}}`` as the dataset
manager stores it.
"""

from __future__ import annotations

import io
import json
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

import pandas as pd

READABLE = (".csv", ".tsv", ".txt", ".sav", ".zsav", ".por", ".dta", ".sas7bdat", ".xpt", ".rds", ".parquet",
            ".xlsx", ".xlsm", ".ods")
WRITABLE = ("csv", "sav", "dta", "xlsx", "parquet", "xpt")


# ── metadata from pyreadstat ────────────────────────────────────────────────

def _meta_from_readstat(df: pd.DataFrame, meta: Any) -> dict[str, dict]:
    labels = getattr(meta, "column_names_to_labels", {}) or {}
    value_labels = getattr(meta, "variable_value_labels", {}) or {}
    measures = getattr(meta, "variable_measure", {}) or {}
    out = {}
    for name in df.columns:
        vl = value_labels.get(name) or {}
        out[name] = {"label": labels.get(name) or None,
                     "measure": (measures.get(name) if measures.get(name) not in ("unknown", None) else None),
                     "value_labels": {str(_plain(k)): v for k, v in vl.items()} or None}
    return out


def _plain(v: Any) -> Any:
    """1.0 -> 1, so value-label keys match how the values print."""
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


# ── readers ─────────────────────────────────────────────────────────────────

def _read_rds(path: str) -> tuple[pd.DataFrame, dict, dict]:
    """An R data frame, through the bundled R and haven (factor levels become value labels)."""
    import pyreadstat
    import r_bridge

    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "data.sav"
        code = (
            "args <- commandArgs(trailingOnly = TRUE); x <- readRDS(args[[1]]); "
            "if (!is.data.frame(x)) stop('the .rds file holds a ', class(x)[[1]], ', not a data frame'); "
            "x <- as.data.frame(x); haven::write_sav(x, args[[2]])"
        )
        run = subprocess.run([r_bridge.find_rscript(), "--vanilla", "-e", code, path, str(out)],
                             capture_output=True, text=True, timeout=300)
        if run.returncode != 0:
            raise ValueError(f"R could not read the .rds file: {run.stderr.strip()[-300:]}")
        df, meta = pyreadstat.read_sav(str(out))
        return df, _meta_from_readstat(df, meta), {}


_ODS = {"table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
        "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
        "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0"}


def _ods_tables(path: str) -> list[ET.Element]:
    with zipfile.ZipFile(path) as zf:
        root = ET.fromstring(zf.read("content.xml"))
    return root.findall(f".//{{{_ODS['table']}}}table")


def _ods_cell(cell: ET.Element) -> Any:
    o, t = _ODS["office"], _ODS["table"]
    kind = cell.get(f"{{{o}}}value-type")
    if kind in ("float", "percentage", "currency"):
        return float(cell.get(f"{{{o}}}value"))
    if kind == "boolean":
        return cell.get(f"{{{o}}}boolean-value") == "true"
    if kind == "date":
        return pd.Timestamp(cell.get(f"{{{o}}}date-value"))
    text = "\n".join("".join(p.itertext()) for p in cell.findall(f"{{{_ODS['text']}}}p"))
    return text if text != "" else None


def _read_ods(path: str, sheet: str | None) -> pd.DataFrame:
    t = _ODS["table"]
    tables = _ods_tables(path)
    if not tables:
        raise ValueError("the .ods file has no sheets")
    names = [tb.get(f"{{{t}}}name") for tb in tables]
    table = tables[names.index(sheet)] if sheet else tables[0]
    if sheet and sheet not in names:
        raise ValueError(f"no sheet '{sheet}' (sheets: {', '.join(names)})")
    rows: list[list[Any]] = []
    for row in table.iter(f"{{{t}}}table-row"):
        values: list[Any] = []
        for cell in row:
            if cell.tag not in (f"{{{t}}}table-cell", f"{{{t}}}covered-table-cell"):
                continue
            repeat = min(int(cell.get(f"{{{t}}}number-columns-repeated", "1")), 1024)
            values.extend([_ods_cell(cell)] * repeat)
        repeat_rows = min(int(row.get(f"{{{t}}}number-rows-repeated", "1")), 100_000)
        rows.extend([values] * repeat_rows)
    # Trailing empty cells and rows are padding in the file format.
    rows = [r for r in rows]
    while rows and all(v is None for v in rows[-1]):
        rows.pop()
    width = max((max((i + 1 for i, v in enumerate(r) if v is not None), default=0) for r in rows), default=0)
    rows = [(r + [None] * width)[:width] for r in rows]
    if not rows:
        raise ValueError("the sheet is empty")
    header = [str(h) if h is not None else f"V{i + 1}" for i, h in enumerate(rows[0])]
    return pd.DataFrame(rows[1:], columns=header).infer_objects()


_RANGE = re.compile(r"^\s*([A-Za-z]{1,3})(\d+)\s*:\s*([A-Za-z]{1,3})(\d+)\s*$")


def _col_index(letters: str) -> int:
    n = 0
    for ch in letters.upper():
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def _read_excel(path: str, sheet: str | None, cells: str | None) -> pd.DataFrame:
    sheet_name: Any = sheet if sheet else 0
    if not cells:
        return pd.read_excel(path, sheet_name=sheet_name)
    m = _RANGE.match(cells)
    if not m:
        raise ValueError("give the cell range like A1:F200 (the first row holds the variable names)")
    c0, r0, c1, r1 = _col_index(m.group(1)), int(m.group(2)), _col_index(m.group(3)), int(m.group(4))
    if c1 < c0 or r1 <= r0:
        raise ValueError("the range must run from its top-left to its bottom-right cell, with at least two rows")
    return pd.read_excel(path, sheet_name=sheet_name, header=0, skiprows=r0 - 1, nrows=r1 - r0,
                         usecols=list(range(c0, c1 + 1)))


def read_text(path: str, options: dict) -> pd.DataFrame:
    """Delimited text with explicit locale options (pandas)."""
    delim = options.get("delimiter") or ","
    delim = {"tab": "\t", "\\t": "\t", "semicolon": ";", "comma": ",", "space": r"\s+", "pipe": "|"}.get(delim, delim)
    na = options.get("missing")
    return pd.read_csv(path, sep=delim, decimal=options.get("decimal") or ".",
                       thousands=options.get("thousands") or None, encoding=options.get("encoding") or "utf-8",
                       header=0 if options.get("header", True) else None,
                       na_values=[s.strip() for s in str(na).split(",")] if na else None,
                       engine="python" if delim == r"\s+" else "c")


def has_text_options(options: dict) -> bool:
    return any(options.get(k) not in (None, "", True) for k in ("delimiter", "decimal", "thousands", "encoding",
                                                                  "missing")) or options.get("header") is False


def read(path: str, ext: str, options: dict | None = None) -> tuple[pd.DataFrame, dict, dict]:
    """Read a file of a non-CSV format; returns (data, variable metadata, user-missing)."""
    import pyreadstat

    options = options or {}
    ext = ext.lower()
    if ext == ".dta":
        df, meta = pyreadstat.read_dta(path)
        return df, _meta_from_readstat(df, meta), {}
    if ext == ".sas7bdat":
        df, meta = pyreadstat.read_sas7bdat(path)
        return df, _meta_from_readstat(df, meta), {}
    if ext == ".xpt":
        df, meta = pyreadstat.read_xport(path)
        return df, _meta_from_readstat(df, meta), {}
    if ext == ".por":
        df, meta = pyreadstat.read_por(path)
        return df, _meta_from_readstat(df, meta), {}
    if ext == ".rds":
        return _read_rds(path)
    if ext == ".parquet":
        df = pd.read_parquet(path)
        meta: dict = {}
        try:
            import pyarrow.parquet as pq

            md = pq.read_schema(path).metadata or {}
            raw = md.get(b"mishkah_stats") or md.get(b"statistics_desktop")  # old key still read
            if raw:
                meta = json.loads(raw)
        except Exception:  # metadata is a convenience; the data are what matter
            meta = {}
        return df, meta, {}
    if ext in (".xlsx", ".xlsm"):
        return _read_excel(path, options.get("sheet"), options.get("range")), {}, {}
    if ext == ".ods":
        if options.get("range"):
            raise ValueError("a cell range is available for Excel files; for .ods, pick the sheet")
        return _read_ods(path, options.get("sheet")), {}, {}
    if ext in (".csv", ".tsv", ".txt"):
        if ext == ".tsv" and not options.get("delimiter"):
            options = {**options, "delimiter": "tab"}
        return read_text(path, options), {}, {}
    raise ValueError(f"cannot read {ext} files (readable: {', '.join(READABLE)})")


def sheets(raw: bytes, filename: str) -> list[str]:
    """Sheet names of an Excel or OpenDocument file, for the import dialog."""
    ext = Path(filename).suffix.lower()
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(raw)
        path = tmp.name
    try:
        if ext in (".xlsx", ".xlsm"):
            import openpyxl

            wb = openpyxl.load_workbook(path, read_only=True)
            try:
                return list(wb.sheetnames)
            finally:
                wb.close()
        if ext == ".ods":
            return [tb.get(f"{{{_ODS['table']}}}name") for tb in _ods_tables(path)]
        return []
    finally:
        Path(path).unlink(missing_ok=True)


# ── writers ─────────────────────────────────────────────────────────────────

_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_.]*$")


def _safe_names(columns: list[str], limit: int) -> dict[str, str]:
    """Column -> a valid SPSS/Stata variable name (letters, digits, _), unique."""
    out: dict[str, str] = {}
    used: set[str] = set()
    for c in columns:
        name = re.sub(r"[^A-Za-z0-9_]", "_", str(c))
        if not name or not name[0].isalpha():
            name = "v_" + name
        name = name[:limit]
        base, k = name, 2
        while name.lower() in used:
            suffix = f"_{k}"
            name = base[: limit - len(suffix)] + suffix
            k += 1
        used.add(name.lower())
        out[c] = name
    return out


def _value_labels(meta: dict, df: pd.DataFrame, names: dict[str, str], numeric_only: bool) -> dict[str, dict]:
    out = {}
    for col, info in meta.items():
        vl = (info or {}).get("value_labels")
        if not vl or col not in df.columns:
            continue
        if numeric_only and not pd.api.types.is_numeric_dtype(df[col]):
            continue
        labels = {}
        for k, v in vl.items():
            try:
                labels[float(k) if pd.api.types.is_numeric_dtype(df[col]) else str(k)] = str(v)
            except ValueError:
                continue
        if labels:
            out[names[col]] = labels
    return out


def write(df: pd.DataFrame, meta: dict, fmt: str) -> tuple[bytes, list[str]]:
    """The dataset in ``fmt``; returns (bytes, notes about renamed variables and so on)."""
    import pyreadstat

    fmt = fmt.lower()
    notes: list[str] = []
    if fmt == "csv":
        return df.to_csv(index=False).encode("utf-8"), notes
    if fmt == "parquet":
        import pyarrow as pa
        import pyarrow.parquet as pq

        table = pa.Table.from_pandas(df, preserve_index=False)
        table = table.replace_schema_metadata({**(table.schema.metadata or {}),
                                               b"mishkah_stats": json.dumps(meta, default=str).encode()})
        buf = io.BytesIO()
        pq.write_table(table, buf)
        return buf.getvalue(), notes
    if fmt == "xlsx":
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as xw:
            df.to_excel(xw, sheet_name="Data", index=False)
            rows = [{"Variable": c, "Label": (meta.get(c) or {}).get("label"),
                     "Measure": (meta.get(c) or {}).get("measure"),
                     "Value labels": "; ".join(f"{k} = {v}" for k, v in ((meta.get(c) or {}).get("value_labels") or {}).items())}
                    for c in df.columns]
            pd.DataFrame(rows).to_excel(xw, sheet_name="Variables", index=False)
        return buf.getvalue(), notes
    if fmt == "xpt":
        # SAS transport v5 (the FDA submission format): names of up to 8 characters,
        # labels of up to 40; value labels need a SAS format catalogue, so they are dropped.
        names = _safe_names(list(df.columns), 8)
        renamed = [f"{a} → {b}" for a, b in names.items() if a != b]
        if renamed:
            notes.append("Renamed to valid SAS names (8 characters): " + ", ".join(renamed))
        if any((meta.get(c) or {}).get("value_labels") for c in df.columns):
            notes.append("Value labels are not stored in a transport file; keep them in a SAS format catalogue.")
        out = df.rename(columns=names)
        for c in out.columns:
            if out[c].dtype == object:
                out[c] = out[c].astype("string").astype(object).where(out[c].notna(), None)
        labels = {names[c]: str((meta.get(c) or {}).get("label"))[:40] for c in df.columns if (meta.get(c) or {}).get("label")}
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "data.xpt")
            pyreadstat.write_xport(out, path, column_labels=labels or None, table_name="DATA")
            return Path(path).read_bytes(), notes
    if fmt in ("sav", "dta"):
        limit = 64 if fmt == "sav" else 32
        names = _safe_names(list(df.columns), limit)
        renamed = [f"{a} → {b}" for a, b in names.items() if a != b]
        if renamed:
            notes.append(f"Renamed to valid {'SPSS' if fmt == 'sav' else 'Stata'} names: " + ", ".join(renamed))
        out = df.rename(columns=names)
        # Strings and numbers only; other types (dates kept as datetime) pass through pyreadstat.
        for c in out.columns:
            if out[c].dtype == object:
                out[c] = out[c].astype("string").astype(object).where(out[c].notna(), None)
        labels = {names[c]: (meta.get(c) or {}).get("label") for c in df.columns if (meta.get(c) or {}).get("label")}
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / f"data.{fmt}")
            if fmt == "sav":
                measure = {names[c]: m for c in df.columns
                           if (m := (meta.get(c) or {}).get("measure")) in ("nominal", "ordinal", "scale")}
                # Declared user-missing codes (MISSING VALUES); the data hold them as blanks.
                missing = {}
                for c in df.columns:
                    ranges = (meta.get(c) or {}).get("user_missing") or []
                    numeric = [r for r in ranges if not isinstance(r.get("lo"), str)]
                    if numeric and pd.api.types.is_numeric_dtype(out[names[c]]):
                        missing[names[c]] = [r["lo"] if r["lo"] == r["hi"] else {"lo": r["lo"], "hi": r["hi"]}
                                             for r in numeric][:3]
                pyreadstat.write_sav(out, path, column_labels=labels or None,
                                     variable_value_labels=_value_labels(meta, df, names, False) or None,
                                     variable_measure=measure or None, missing_ranges=missing or None)
            else:
                pyreadstat.write_dta(out, path, column_labels=labels or None,
                                     variable_value_labels=_value_labels(meta, df, names, True) or None)
            return Path(path).read_bytes(), notes
    raise ValueError(f"cannot write '{fmt}' (formats: {', '.join(WRITABLE)})")
