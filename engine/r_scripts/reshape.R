# Statistics Desktop — long <-> wide reshaping via tidyr.
#
# Called by the Data Preparation recipes (engine/tests/preparation.py). The
# whole dataset arrives as params$data (keyed by column name) with params$columns
# giving the column order; the result is returned as
# list(columns = <names>, n = <rows>, data = list(<col> = <values>)).
#
# Wider is a *spread in place*: every source row is kept and one column is added
# per distinct value of the key column, with each row's value placed in the
# column matching its own key (other cells blank). Nothing is collapsed.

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

  # ── long -> wide (spread in place) ─────────────────────────────────────────
  # Returns the NEW (spread) columns only, one row per source row, in order.
  reshape_wider = function(params) {
    .need("tidyr")
    cols <- as.character(unlist(params$columns))
    df <- .frame_of(params, cols)
    names_from <- .classical_chr(params$names_from, NULL)
    values_from <- .classical_chr(params$values_from, NULL)
    if (is.null(names_from) || is.null(values_from)) {
      stop("'names from' and 'values from' are required")
    }
    if (!names_from %in% colnames(df) || !values_from %in% colnames(df)) {
      stop("unknown 'names from' / 'values from' column")
    }
    key <- "..row_id"
    df[[key]] <- seq_len(nrow(df))
    wide <- tidyr::pivot_wider(
      df[, c(key, names_from, values_from), drop = FALSE],
      id_cols = tidyselect::all_of(key),
      names_from = tidyselect::all_of(names_from),
      values_from = tidyselect::all_of(values_from),
      values_fn = function(x) x[[1]]
    )
    wide <- wide[order(wide[[key]]), , drop = FALSE]
    wide[[key]] <- NULL
    .reshape_payload(wide)
  },

  # ── wide -> long ───────────────────────────────────────────────────────────
  reshape_longer = function(params) {
    .need("tidyr")
    cols <- as.character(unlist(params$columns))
    df <- .frame_of(params, cols)
    stack <- as.character(unlist(params$stack))
    if (!length(stack)) stop("select at least one column to stack")
    names_to <- .classical_chr(params$names_to, "variable")
    values_to <- .classical_chr(params$values_to, "value")
    out <- tidyr::pivot_longer(
      df,
      cols = tidyselect::all_of(stack),
      names_to = names_to,
      values_to = values_to
    )
    .reshape_payload(out)
  }
))
