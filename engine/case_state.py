"""Select Cases, Weight Cases and Split File, honoured by every analysis.

These are settings on a dataset (``dataset_state``), as in SPSS, not changes to
it. Every analysis that reads the dataset's columns runs on:

* **Select Cases**: only the rows where the expression is true (a guarded SQL
  condition evaluated by DuckDB); the other rows stay in the dataset.
* **Weight Cases**: frequency weights. Each case counts as many times as its
  weight, which is exact for whole-number counts and is done by repeating rows,
  so every analysis treats them alike. Fractional weights are refused (they are
  not counts); a model's own Weights role takes precision weights instead. Cases
  with a missing, zero or negative weight are left out, as SPSS does.
  An analysis marked ``unweighted`` in the registry ignores the weight and says so.
* **Split File**: the analysis is run once for each combination of the split
  variables' values (missing is a group of its own), with a heading per group.

Values an analysis saves back to the dataset are put on the rows they came from;
under Weight Cases nothing is saved, because a repeated row is not a case.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any, Callable

import numpy as np
import pandas as pd

from mi_pool import IMPUTATION_COLUMN
from results import error_result, info, warning

MAX_WEIGHTED_ROWS = 5_000_000


@dataclass
class CaseState:
    select: str = ""
    weight: str = ""
    split: list[str] = field(default_factory=list)
    imputation: str = ""

    @property
    def active(self) -> bool:
        return bool(self.select or self.weight or self.split or self.imputation)

    def key(self) -> str:
        return (f"select={self.select}|weight={self.weight}|split={','.join(self.split)}"
                + (f"|imputation={self.imputation}" if self.imputation else ""))


def read(datasets: Any, dataset_id: str) -> CaseState:
    get = getattr(datasets, "get_state", None)
    if not callable(get):
        return CaseState()

    def value(key: str) -> str:
        try:
            return str(get(dataset_id, key) or "").strip()
        except Exception:  # no state stored
            return ""

    split = [s.strip() for s in value("split").split(",") if s.strip()]
    return CaseState(select=value("select"), weight=value("weight"), split=split, imputation=value("imputation"))


def _uses_columns(df: pd.DataFrame, params: dict) -> bool:
    """Whether an analysis reads this dataset at all (calculators do not)."""
    columns = set(map(str, df.columns))

    def walk(v: Any) -> bool:
        if isinstance(v, str):
            return v in columns
        if isinstance(v, (list, tuple)):
            return any(walk(x) for x in v)
        if isinstance(v, dict):
            return any(walk(x) for x in v.values())
        return False

    return any(walk(v) for k, v in params.items() if not str(k).startswith("_"))


def _group_label(names: list[str], values: tuple) -> str:
    def show(v: Any) -> str:
        return "missing" if v is None or (isinstance(v, float) and np.isnan(v)) or v is pd.NA else str(v)

    return ", ".join(f"{n} = {show(v)}" for n, v in zip(names, values))


def _split_groups(work: pd.DataFrame, split: list[str]) -> list[tuple[tuple, np.ndarray]]:
    """The Split File groups of ``work``: (values, row positions), in display order (missing last)."""
    keys = work[split].astype(object).where(work[split].notna(), None)
    groups: dict[tuple, list[int]] = {}
    for i, row in enumerate(keys.itertuples(index=False, name=None)):
        groups.setdefault(row, []).append(i)
    return [(k, np.asarray(groups[k])) for k in sorted(groups, key=_group_order)]


def _group_order(k: tuple) -> tuple:
    return tuple((v is None, str(type(v)), v if v is not None else 0) for v in k)


def _place(result: dict, positions: np.ndarray, n_total: int) -> None:
    """Map saved per-row values from the analysed rows back to dataset rows."""
    for col in result.get("save_columns") or []:
        values = list(col.get("values") or [])
        full: list[Any] = [None] * n_total
        for pos, v in zip(positions, values):
            full[int(pos)] = v
        col["values"] = full


def run(entry: dict, test_id: str, df: pd.DataFrame, dataset_id: str, params: dict, state: CaseState,
        datasets: Any) -> dict:
    """Run one analysis under the dataset's case settings."""
    analysis: Callable[..., dict] = entry["run"]
    if entry.get("unweighted") and state.weight:
        out = run(entry, test_id, df, dataset_id, params, replace(state, weight=""), datasets)
        if out.get("title") != "Error":
            out["blocks"].insert(0, warning(
                f"Weight Cases by {state.weight} is on but was not applied: this analysis is unweighted, "
                "so each row counts as one case."))
        return out
    if not _uses_columns(df, params):
        return analysis(df=df, dataset_id=dataset_id, **params)
    if state.imputation and state.imputation not in df.columns:
        if IMPUTATION_COLUMN not in df.columns:
            return error_result(test_id, (
                f"this dataset holds multiply imputed copies of each case, but the column {state.imputation} that "
                "numbers them was removed, so the copies would count as separate cases. Undo the step that removed "
                "it, or make the dataset again with Multiple Imputation."))
        state = replace(state, imputation=IMPUTATION_COLUMN)  # a rename that was undone
    if not state.imputation and _unmarked_copies(df, params, state):
        out = _with_settings(entry, test_id, df, dataset_id, params, state, datasets, analysis)
        if out.get("title") != "Error" and out.get("blocks") is not None:
            out["blocks"].insert(0, warning(
                f"This dataset has a column {IMPUTATION_COLUMN}, so it probably holds imputed copies of each case, but "
                "it is not set as multiply imputed: the copies were analysed as separate cases, which makes the "
                "sample look larger and the p-values too small. Make it again with Multiple Imputation to pool the "
                f"results, or use Split File by {IMPUTATION_COLUMN}."))
        return out
    return _with_settings(entry, test_id, df, dataset_id, params, state, datasets, analysis)


def _unmarked_copies(df: pd.DataFrame, params: dict, state: CaseState) -> bool:
    """Several imputations in the data that nothing tells apart: no setting, split, condition or role."""
    col = IMPUTATION_COLUMN
    return (col in df.columns and col not in state.split and col.casefold() not in state.select.casefold()
            and not _uses_columns(df[[col]], params) and df[col].nunique() > 1)


def _with_settings(entry: dict, test_id: str, df: pd.DataFrame, dataset_id: str, params: dict, state: CaseState,
                   datasets: Any, analysis: Callable[..., dict]) -> dict:
    if not state.active:
        return analysis(df=df, dataset_id=dataset_id, **params)
    if state.imputation:
        out = _run_imputed(entry, test_id, df, dataset_id, params, state, datasets, analysis)
    else:
        out = _run(entry, test_id, df, dataset_id, params, state, datasets, analysis)
    # Exported code runs on the whole CSV; say which settings it does not apply.
    syntax = out.get("syntax") if isinstance(out, dict) else None
    if syntax and syntax.get("code"):
        from syntax_export import _case_note

        lines = syntax["code"].split("\n")
        syntax["code"] = "\n".join(lines[:1]) + "\n" + _case_note(state, "#") + "\n".join(lines[1:])
    return out


def _run_imputed(entry: dict, test_id: str, df: pd.DataFrame, dataset_id: str, params: dict, state: CaseState,
                 datasets: Any, analysis: Callable[..., dict]) -> dict:
    """A multiply imputed dataset: run on each imputation, then pool (``mi_pool``)."""
    import mi_pool

    col = state.imputation
    work = df
    notes = []
    if state.select:
        try:
            mask = np.asarray(datasets.case_mask(dataset_id, state.select), dtype=bool)
        except ValueError as exc:
            return error_result(test_id, f"Select Cases: {exc}")
        work = df[mask]
        notes.append(f"Select Cases: {state.select}.")
    if any(col in (v if isinstance(v, (list, tuple)) else [v]) for v in params.values()):
        return error_result(test_id, f"{col} numbers the imputations; it cannot be an analysis variable.")
    levels = sorted(pd.unique(work[col].dropna()))
    if state.split:
        return _run_imputed_split(entry, test_id, work, dataset_id, params, state, datasets, analysis, levels, notes)
    inner = CaseState(weight=state.weight)
    results = []
    for level in levels:
        sub = work[work[col] == level].drop(columns=[col]).reset_index(drop=True)
        if inner.active:
            results.append(_run(entry, test_id, sub, dataset_id, params, inner, datasets, analysis))
        else:
            try:
                results.append(analysis(df=sub, dataset_id=dataset_id, **params))
            except (KeyError, ValueError) as exc:
                results.append(error_result(test_id, str(exc)))
    if not results:
        return error_result(test_id, "no imputations to analyse")
    out = mi_pool.pool(results, len(results), col)
    if any(r.get("save_columns") for r in results):
        out["blocks"].append(warning("Nothing was saved to the dataset: each imputation would give different values."))
    if notes:
        out["blocks"].insert(0, info(" ".join(notes)))
    if out.get("title") == "Error":
        out["title"] = entry.get("name", test_id)
    return out


def _run_imputed_split(entry: dict, test_id: str, work: pd.DataFrame, dataset_id: str, params: dict,
                       state: CaseState, datasets: Any, analysis: Callable[..., dict], levels: list,
                       notes: list[str]) -> dict:
    """Split File on a multiply imputed dataset: each group is analysed in every imputation and its m
    results are pooled (``mi_pool``), as an unsplit imputed analysis is. A split variable that was
    imputed can put a case in different groups in different imputations; each imputation's groups
    are its own."""
    import mi_pool

    col = state.imputation
    missing = [c for c in state.split if c not in work.columns]
    if missing:
        return error_result(test_id, f"the split variable '{missing[0]}' is not in the dataset; turn Split File off")
    if col in state.split:
        return error_result(test_id, f"{col} numbers the imputations; to analyse each imputation on its own, "
                                     "make a copy of the dataset that is not set as multiply imputed.")
    inner = CaseState(weight=state.weight)
    per_group: dict[tuple, list[dict]] = {}
    sizes: dict[tuple, list[int]] = {}
    saved = False
    for level in levels:
        sub = work[work[col] == level].drop(columns=[col]).reset_index(drop=True)
        for key, idx in _split_groups(sub, state.split):
            data = sub.iloc[idx].reset_index(drop=True)
            if inner.active:
                res = _run(entry, test_id, data, dataset_id, params, inner, datasets, analysis)
            else:
                try:
                    res = analysis(df=data, dataset_id=dataset_id, **params)
                except (KeyError, ValueError) as exc:
                    res = error_result(test_id, str(exc))
            saved = saved or bool(res.get("save_columns"))
            per_group.setdefault(key, []).append(res)
            sizes.setdefault(key, []).append(len(idx))
    if not per_group:
        return error_result(test_id, "no imputations to analyse")
    m = len(levels)
    keys = sorted(per_group, key=_group_order)
    blocks: list[dict] = [info(
        f"**Multiple imputation:** this dataset holds {m} imputed copies ({col}). The analysis ran on each, "
        "within each Split File group, and each group is pooled below: Rubin's rules where a table gives an "
        "estimate with its standard error, otherwise the median and range over the imputations. Figures are "
        "from imputation 1.")]
    combined: dict[str, Any] | None = None
    for key in keys:
        results = per_group[key]
        pooled = mi_pool.pool(results, len(results), col, header=False)
        if combined is None or combined.get("title") == "Error":
            combined = {k: v for k, v in pooled.items() if k not in ("blocks", "save_columns")}
        lo, hi = min(sizes[key]), max(sizes[key])
        count = (f"{lo:,} cases in each imputation" if lo == hi else
                 f"{lo:,} to {hi:,} cases; the group's size differs between imputations")
        blocks.append(info(f"**Split File: {_group_label(state.split, key)}** ({count})"))
        if len(results) < m:
            blocks.append(warning(f"This group has no cases in {m - len(results)} of the {m} imputations; it is "
                                  f"pooled over the {len(results)} that have it."))
        blocks.extend(pooled.get("blocks") or [])
    assert combined is not None
    notes.append(f"Split File by {', '.join(state.split)}: {len(keys)} groups.")
    if saved:
        blocks.append(warning("Nothing was saved to the dataset: each imputation would give different values."))
    combined["blocks"] = [info(" ".join(notes))] + blocks
    combined["mi_pooled"] = {"m": m, "column": col}
    if combined.get("title") == "Error":
        combined["title"] = entry.get("name", test_id)
    return combined


def _run(entry: dict, test_id: str, df: pd.DataFrame, dataset_id: str, params: dict, state: CaseState,
         datasets: Any, analysis: Callable[..., dict]) -> dict:

    n_total = len(df)
    notes: list[str] = []
    positions = np.arange(n_total)
    if state.select:
        try:
            mask = np.asarray(datasets.case_mask(dataset_id, state.select), dtype=bool)
        except ValueError as exc:
            return error_result(test_id, f"Select Cases: {exc}")
        positions = positions[mask]
        notes.append(f"Select Cases: {state.select} ({len(positions):,} of {n_total:,} cases).")
        if not len(positions):
            return error_result(test_id, f"Select Cases keeps no cases: {state.select}")

    work = df.iloc[positions].reset_index(drop=True)
    weighted = False
    if state.weight:
        if state.weight not in work.columns:
            return error_result(test_id, f"the weight variable '{state.weight}' is not in the dataset; turn Weight Cases off")
        w = pd.to_numeric(work[state.weight], errors="coerce").to_numpy(dtype=float)
        keep = np.isfinite(w) & (w > 0)
        if not np.all(np.isclose(w[keep], np.round(w[keep]))):
            return error_result(test_id, (
                f"Weight Cases uses '{state.weight}' as frequency weights (how many cases each row stands for), "
                "so it needs whole numbers. For fractional sampling or precision weights, turn Weight Cases off and "
                "use the analysis's own Weights role where it has one."))
        counts = np.round(w[keep]).astype(int)
        if counts.sum() > MAX_WEIGHTED_ROWS:
            return error_result(test_id, f"the weights add up to {counts.sum():,} cases, more than {MAX_WEIGHTED_ROWS:,}")
        dropped = int((~keep).sum())
        rows = np.repeat(np.flatnonzero(keep), counts)
        work = work.iloc[rows].reset_index(drop=True)
        positions = positions[rows]
        weighted = True
        notes.append(f"Weight Cases by {state.weight}: {len(work):,} weighted cases from {int(keep.sum()):,} rows"
                     + (f"; {dropped:,} rows with a missing, zero or negative weight left out." if dropped else "."))

    def one(data: pd.DataFrame, where: np.ndarray) -> dict:
        try:
            out = analysis(df=data, dataset_id=dataset_id, **params)
        except (KeyError, ValueError) as exc:
            return error_result(test_id, str(exc))
        if weighted and out.get("save_columns"):
            out.pop("save_columns")
            out.setdefault("blocks", []).append(warning(
                "Nothing was saved to the dataset: with Weight Cases on, each row is repeated, so per-row values "
                "cannot be put back on one case. Turn Weight Cases off to save them."))
        elif out.get("save_columns"):
            _place(out, where, n_total)
        return out

    if not state.split:
        out = one(work, positions)
        if out.get("blocks") is not None and out.get("title") != "Error":
            out["blocks"].insert(0, info(" ".join(notes)))
        return out

    missing = [c for c in state.split if c not in work.columns]
    if missing:
        return error_result(test_id, f"the split variable '{missing[0]}' is not in the dataset; turn Split File off")
    groups = _split_groups(work, state.split)
    combined: dict[str, Any] | None = None
    blocks: list[dict] = []
    saves: dict[str, dict] = {}
    for k, idx in groups:
        out = one(work.iloc[idx].reset_index(drop=True), positions[idx])
        if combined is None:
            combined = {key: v for key, v in out.items() if key not in ("blocks", "save_columns")}
        blocks.append(info(f"**Split File: {_group_label(state.split, k)}** ({len(idx):,} cases)"))
        blocks.extend(out.get("blocks") or [])
        for col in out.get("save_columns") or []:
            name = str(col.get("prefix")) + "|" + str(col.get("label"))
            if name not in saves:
                saves[name] = dict(col)
            else:
                saves[name]["values"] = [a if a is not None else b for a, b in zip(saves[name]["values"], col["values"])]
    assert combined is not None
    notes.append(f"Split File by {', '.join(state.split)}: {len(groups)} groups.")
    combined["blocks"] = [info(" ".join(notes))] + blocks
    if combined.get("title") == "Error":
        combined["title"] = entry.get("name", test_id)
    if saves:
        combined["save_columns"] = list(saves.values())
    return combined
