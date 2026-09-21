# Statistics Desktop — reporting / publication export handlers.
#
# Packages: tableone, broom, flextable, officer. Shared helpers live in
# dispatch.R. File-returning actions emit {filename, mime, base64} for the
# frontend download channel (POST /api/r/file).

# Build a data.frame from a serialized {columns, rows} table payload.
.table_df <- function(columns, rows) {
  cols <- as.character(unlist(columns, use.names = FALSE))
  mat <- do.call(rbind, lapply(rows, function(r) {
    v <- unlist(r, use.names = FALSE)
    length(v) <- length(cols)
    as.character(v)
  }))
  if (is.null(mat)) mat <- matrix(character(0), nrow = 0, ncol = length(cols))
  df <- as.data.frame(mat, stringsAsFactors = FALSE)
  names(df) <- cols
  df
}

.as_file <- function(tmp, fmt, filename) {
  raw <- readBin(tmp, "raw", file.info(tmp)$size)
  b64 <- gsub("[\r\n]", "", jsonlite::base64_enc(raw))
  unlink(tmp)
  mime <- switch(
    fmt,
    docx = "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    pptx = "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    csv = "text/csv",
    "application/octet-stream"
  )
  list(filename = filename, mime = mime, base64 = b64)
}

# ── Table 1 (baseline characteristics) ──────────────────────────────────────

reporting_table1 <- function(params) {
  .need("tableone")
  vars <- .role_names(params, "variables")
  if (!length(vars)) stop("select at least one variable")
  strata_vals <- .vec(params, "strata")
  df <- .frame_of(params, vars)
  strata_name <- NULL
  if (!is.null(strata_vals)) {
    df$.strata <- as.factor(strata_vals)
    strata_name <- ".strata"
  }
  factor_vars <- names(df)[vapply(df, function(x) {
    is.character(x) || is.factor(x) || (is.numeric(x) && length(unique(x[!is.na(x)])) <= 5)
  }, logical(1))]

  tab <- tableone::CreateTableOne(
    vars = vars, strata = strata_name, data = df,
    factorVars = intersect(factor_vars, vars), test = !is.null(strata_name)
  )
  mat <- print(tab, showAllLevels = TRUE, printToggle = FALSE, noSpaces = TRUE)
  list(
    columns = c("Variable", colnames(mat)),
    rows = lapply(seq_len(nrow(mat)), function(i) {
      as.list(c(rownames(mat)[i], as.character(mat[i, ])))
    }),
    n = nrow(df),
    stratified = !is.null(strata_name)
  )
}

# ── Regression table (linear / logistic / Cox) ──────────────────────────────

reporting_regression_table <- function(params) {
  .need("broom")
  .need("survival")
  preds <- .role_names(params, "predictors")
  model_type <- params$model_type %||% "linear"
  if (!length(preds)) stop("select at least one predictor")
  df <- .frame_of(params, preds)
  Surv <- survival::Surv
  if (identical(model_type, "cox")) {
    df$.time <- .numvec(.vec(params, "time"))
    df$.status <- .numvec(.vec(params, "status"))
    fit <- survival::coxph(.mk_formula("Surv(.time, .status)", preds), data = df)
  } else if (identical(model_type, "logistic")) {
    df$.outcome <- .numvec(.vec(params, "outcome"))
    fit <- stats::glm(.mk_formula(".outcome", preds), data = df, family = stats::binomial())
  } else {
    df$.outcome <- .numvec(.vec(params, "outcome"))
    fit <- stats::lm(.mk_formula(".outcome", preds), data = df)
  }
  exponentiate <- !identical(model_type, "linear")
  td <- broom::tidy(fit, conf.int = TRUE, exponentiate = exponentiate)
  list(
    columns = names(td),
    rows = lapply(seq_len(nrow(td)), function(i) {
      as.list(vapply(td[i, ], function(v) if (is.numeric(v)) as.numeric(v) else as.character(v), character(1)))
    }),
    model_type = model_type,
    exponentiate = exponentiate,
    n = nrow(df)
  )
}

# ── Export a single table to DOCX / PPTX / CSV ──────────────────────────────

reporting_export_table <- function(params) {
  .need("officer")
  .need("flextable")
  fmt <- params$format %||% "docx"
  df <- .table_df(params$columns, params$rows)
  title <- params$title %||% "Table"
  tmp <- tempfile(fileext = paste0(".", fmt))
  if (identical(fmt, "csv")) {
    utils::write.csv(df, tmp, row.names = FALSE)
  } else if (identical(fmt, "docx")) {
    doc <- officer::read_docx()
    doc <- officer::body_add_par(doc, title, style = "heading 1")
    doc <- flextable::body_add_flextable(doc, flextable::flextable(df))
    print(doc, target = tmp)
  } else if (identical(fmt, "pptx")) {
    doc <- officer::read_pptx()
    doc <- officer::add_slide(doc, layout = "Title and Content", master = "Office Theme")
    doc <- officer::ph_with(doc, title, location = officer::ph_location_type(type = "title"))
    doc <- officer::ph_with(doc, flextable::flextable(df), location = officer::ph_location_type(type = "body"))
    print(doc, target = tmp)
  } else {
    stop(sprintf("unsupported export format: %s", fmt))
  }
  .as_file(tmp, fmt, params$filename %||% paste0("table.", fmt))
}

# ── Export a multi-section report to DOCX ───────────────────────────────────

reporting_export_report <- function(params) {
  .need("officer")
  .need("flextable")
  fmt <- params$format %||% "docx"
  sections <- params$sections %||% list()
  if (!identical(fmt, "docx")) stop("report export currently supports docx")
  doc <- officer::read_docx()
  if (!is.null(params$title) && nzchar(params$title)) {
    doc <- officer::body_add_par(doc, params$title, style = "heading 1")
  }
  for (s in sections) {
    if (!is.null(s$title) && nzchar(s$title)) {
      doc <- officer::body_add_par(doc, s$title, style = "heading 2")
    }
    if (!is.null(s$text) && nzchar(s$text)) {
      doc <- officer::body_add_par(doc, s$text)
    }
    if (!is.null(s$table)) {
      df <- .table_df(s$table$columns, s$table$rows)
      doc <- flextable::body_add_flextable(doc, flextable::flextable(df))
    }
  }
  tmp <- tempfile(fileext = ".docx")
  print(doc, target = tmp)
  .as_file(tmp, "docx", params$filename %||% "report.docx")
}

.register_actions(list(
  table1 = reporting_table1,
  regression_table = reporting_regression_table,
  export_table = reporting_export_table,
  export_report = reporting_export_report
))
