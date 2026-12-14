# Mishkah Stats — long <-> wide reshaping via tidyr.
#
# Called by the Data Preparation recipes (engine/tests/preparation.py). The
# whole dataset arrives as params[["data"]] (keyed by column name) with params[["columns"]]
# giving the column order; the result is returned as
# list(columns = <names>, n = <rows>, data = list(<col> = <values>)).
#
# Wider unstacks the key column: each distinct value of `names_from` becomes its
# own column, filled with that group's `values_from` values in order (aligned by
# position within the group).  Wider (Values, Groups) -> (C1, C2).

.reshape_payload <- function(out) {
  cols <- colnames(out)
  data <- list()
  for (cn in cols) {
    v <- out[[cn]]
    if (is.factor(v)) v <- as.character(v)
    data[[cn]] <- as.list(v)
  }
  list(columns = cols, n = nrow(out), data = data)
}

.register_actions(list(

  # ── long -> wide (unstack the key column) ──────────────────────────────────
  reshape_wider = function(params) {
    .need("tidyr")
    cols <- as.character(unlist(params[["columns"]]))
    df <- .frame_of(params, cols)
    names_from <- .classical_chr(params[["names_from"]], NULL)
    values_from <- .classical_chr(params[["values_from"]], NULL)
    if (is.null(names_from) || is.null(values_from)) {
      stop("'names from' and 'values from' are required")
    }
    if (!names_from %in% colnames(df) || !values_from %in% colnames(df)) {
      stop("unknown 'names from' / 'values from' column")
    }
    # Position within each group becomes the row id, so every value is kept
    # (nothing is aggregated) and the groups line up side by side.
    df[["..row_id"]] <- stats::ave(seq_len(nrow(df)), df[[names_from]],
                                   FUN = seq_along)
    wide <- tidyr::pivot_wider(
      df,
      id_cols = "..row_id",
      names_from = tidyselect::all_of(names_from),
      values_from = tidyselect::all_of(values_from),
      values_fn = function(x) x[[1]]
    )
    wide[["..row_id"]] <- NULL
    .reshape_payload(wide)
  },

  # ── wide -> long (stack the chosen columns) ────────────────────────────────
  reshape_longer = function(params) {
    .need("tidyr")
    cols <- as.character(unlist(params[["columns"]]))
    df <- .frame_of(params, cols)
    stack <- as.character(unlist(params[["stack"]]))
    if (!length(stack)) stop("select at least one column to stack")
    names_to <- .classical_chr(params[["names_to"]], "variable")
    values_to <- .classical_chr(params[["values_to"]], "value")
    out <- tidyr::pivot_longer(
      df,
      cols = tidyselect::all_of(stack),
      names_to = names_to,
      values_to = values_to
    )
    # Match the tidy example exactly: rows grouped by the name column (all C1,
    # then all C2, ...) and the value column before the name column.
    nm <- as.character(out[[names_to]])
    out <- out[order(match(nm, unique(nm))), , drop = FALSE]
    ids <- setdiff(colnames(out), c(names_to, values_to))
    out <- out[, c(ids, values_to, names_to), drop = FALSE]
    .reshape_payload(out)
  }
))
