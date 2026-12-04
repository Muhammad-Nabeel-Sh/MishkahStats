# Statistics Desktop — reporting / publication table handlers.
#
# Publication tables are built with gtsummary and exported with flextable +
# officer. Shared helpers live in dispatch.R. File-returning actions emit
# {filename, mime, base64} for the frontend download channel (POST /api/r/file).

# ── gtsummary → {columns, rows} grid ────────────────────────────────────────

.clean_label <- function(x) {
  x <- as.character(x)
  x <- gsub("\\*\\*", "", x)
  x <- gsub("[[:space:]]+", " ", gsub("\n", " ", x))
  trimws(x)
}

# Flatten a gtsummary/gt table into a plain grid using the underlying
# table_body + header labels (version-tolerant, no gt HTML dependency).
.gtsummary_grid <- function(x) {
  # gtsummary's own formatting for every cell (counts, %, estimates, CIs),
  # except p and q values, which stay numeric so the app's number style
  # (APA, AMA, NEJM) formats them.
  shown <- tryCatch(as.data.frame(gtsummary::as_tibble(x, col_labels = FALSE), stringsAsFactors = FALSE),
                    error = function(e) NULL)
  raw <- as.data.frame(x$table_body, stringsAsFactors = FALSE)
  body <- raw
  if (!is.null(shown) && nrow(shown) == nrow(raw)) {
    for (cn in setdiff(names(shown), c("p.value", "q.value"))) body[[cn]] <- shown[[cn]]
  }
  hdr <- as.data.frame(x$table_styling$header, stringsAsFactors = FALSE)
  hdr <- hdr[hdr$column %in% names(body), , drop = FALSE]
  if ("hide" %in% names(hdr)) {
    hide <- hdr$hide
    hide[is.na(hide)] <- FALSE
    hdr <- hdr[!hide, , drop = FALSE]
  }
  cols <- as.character(hdr$column)
  labels <- vapply(hdr$label, .clean_label, character(1), USE.NAMES = FALSE)
  if (length(labels) && !nzchar(labels[[1]])) labels[[1]] <- "Characteristic"
  rows <- lapply(seq_len(nrow(body)), function(i) {
    unname(lapply(cols, function(cn) {
      v <- body[[cn]][i]
      if (length(v) == 0 || is.na(v)) "" else as.character(v)
    }))
  })
  list(columns = as.list(labels), rows = rows, n = nrow(body))
}

# Value labels (in code order) and variable labels, from the dataset; gtsummary
# reads the "label" attribute of each column.
.apply_labels <- function(df, params) {
  order <- params$value_order %||% list()
  for (nm in intersect(names(order), names(df))) {
    lv <- unlist(order[[nm]])
    df[[nm]] <- factor(as.character(df[[nm]]), levels = union(lv, sort(unique(stats::na.omit(as.character(df[[nm]]))))))
  }
  labs <- params$var_labels %||% list()
  for (nm in intersect(names(labs), names(df))) attr(df[[nm]], "label") <- as.character(labs[[nm]])
  df
}

# Columns named for gtsummary's formula, carrying the dataset's level order and
# variable labels from the roles they came from.
.labelled_pair <- function(params, cols, roles) {
  order <- params$value_order %||% list()
  labs <- params$var_labels %||% list()
  out <- list()
  for (nm in names(cols)) {
    src <- .role_names(params, roles[[nm]])
    v <- cols[[nm]]
    lv <- if (length(src)) unlist(order[[src]]) else NULL
    v <- if (is.numeric(v) && !length(lv)) v else
      factor(as.character(v), levels = union(lv, sort(unique(stats::na.omit(as.character(v))))))
    attr(v, "label") <- if (length(src)) as.character(labs[[src]] %||% src) else nm
    out[[nm]] <- v
  }
  as.data.frame(out, stringsAsFactors = FALSE)
}

# ── Table 1 / summary tables ────────────────────────────────────────────────

reporting_summary_table <- function(params) {
  .need("gtsummary")
  vars <- .role_names(params, "variables")
  if (!length(vars)) stop("select at least one variable")
  by_vals <- .vec(params, "strata")
  df <- .apply_labels(.frame_of(params, vars), params)
  by_name <- NULL
  if (!is.null(by_vals)) {
    strata <- .role_names(params, "strata")
    order <- if (length(strata)) unlist((params$value_order %||% list())[[strata]]) else NULL
    by_chr <- as.character(by_vals)
    df[["..by"]] <- if (length(order)) factor(by_chr, levels = union(order, sort(unique(stats::na.omit(by_chr))))) else as.factor(by_chr)
    by_name <- "..by"
  }
  args <- list(data = df, include = vars, missing = params$missing %||% "ifany")
  if (!is.null(by_name)) args$by <- by_name
  t <- do.call(gtsummary::tbl_summary, args)

  test <- params$test %||% "auto"
  if (!is.null(by_name) && !identical(params$add_p, FALSE)) {
    if (identical(test, "parametric")) {
      t <- gtsummary::add_p(t, test = list(
        gtsummary::all_continuous() ~ "t.test",
        gtsummary::all_categorical() ~ "chisq.test"
      ))
    } else if (identical(test, "nonparametric")) {
      t <- gtsummary::add_p(t, test = list(
        gtsummary::all_continuous() ~ "wilcox.test",
        gtsummary::all_categorical() ~ "fisher.test"
      ))
    } else {
      t <- gtsummary::add_p(t)
    }
  }
  if (isTRUE(params$add_overall)) t <- gtsummary::add_overall(t)
  if (isTRUE(params$add_n)) t <- gtsummary::add_n(t)
  if (isTRUE(params$add_ci)) t <- gtsummary::add_ci(t)
  if (isTRUE(params$add_difference) && !is.null(by_name)) t <- gtsummary::add_difference(t)
  if (isTRUE(params$add_q)) t <- gtsummary::add_q(t)

  g <- .gtsummary_grid(t)
  g$n <- nrow(df)
  g$stratified <- !is.null(by_name)
  g
}

# ── Cross-tabulation ────────────────────────────────────────────────────────

reporting_cross_table <- function(params) {
  .need("gtsummary")
  row <- .vec(params, "row")
  col <- .vec(params, "column")
  if (is.null(row) || is.null(col)) stop("row and column are required")
  df <- .labelled_pair(params, list(row = row, column = col), c(row = "row", column = "column"))
  t <- gtsummary::tbl_cross(df, row = "row", col = "column",
                            percent = params$percent %||% "column")
  if (!identical(params$add_p, FALSE)) t <- gtsummary::add_p(t)
  .gtsummary_grid(t)
}

# ── Continuous outcome by group ─────────────────────────────────────────────

reporting_continuous_table <- function(params) {
  .need("gtsummary")
  y <- .numvec(.vec(params, "outcome"))
  by <- .vec(params, "by")
  if (is.null(y) || is.null(by)) stop("outcome and grouping variable are required")
  df <- .labelled_pair(params, list(y = y, by = by), c(y = "outcome", by = "by"))
  df$y <- y
  t <- gtsummary::tbl_summary(
    df, by = "by", include = "y",
    statistic = list(y ~ "{mean} ({sd})")
  )
  # The table shows means, so the p-value compares means: Welch's t-test for two
  # groups, Welch's one-way ANOVA for more (gtsummary's default would be rank-based).
  ng <- length(unique(stats::na.omit(df$by)))
  welch <- if (ng > 2) "oneway.test" else "t.test"
  if (!identical(params$add_p, FALSE)) t <- gtsummary::add_p(t, test = list(y ~ welch))
  g <- .gtsummary_grid(t)
  g$test_used <- if (ng > 2) "Welch one-way ANOVA" else "Welch t-test"
  g
}

# ── Univariate (screening) regression ───────────────────────────────────────

reporting_univariate_regression <- function(params) {
  .need("gtsummary")
  .need("survival")
  preds <- .role_names(params, "predictors")
  if (!length(preds)) stop("select at least one predictor")
  .bq(preds)  # gtsummary builds its own formula from these names, without this check
  model_type <- params$model_type %||% "logistic"  # the dialog's default
  df <- .apply_labels(.frame_of(params, preds), params)
  Surv <- survival::Surv
  # Hazard and odds ratios, as in the multivariable regression table.
  if (identical(model_type, "cox")) {
    df$.time <- .numvec(.vec(params, "time"))
    df$.status <- .numvec(.vec(params, "status"))
    t <- gtsummary::tbl_uvregression(df, y = Surv(.time, .status), method = survival::coxph,
                                     exponentiate = TRUE)
  } else if (identical(model_type, "logistic")) {
    df$.outcome <- .numvec(.vec(params, "outcome"))
    t <- gtsummary::tbl_uvregression(df, y = .outcome, method = stats::glm,
                                     method.args = list(family = stats::binomial()),
                                     exponentiate = TRUE)
  } else {
    df$.outcome <- .numvec(.vec(params, "outcome"))
    t <- gtsummary::tbl_uvregression(df, y = .outcome, method = stats::lm)
  }
  .gtsummary_grid(t)
}

# ── Multivariable regression table ──────────────────────────────────────────

reporting_regression_table <- function(params) {
  .need("gtsummary")
  .need("survival")
  preds <- .role_names(params, "predictors")
  model_type <- params$model_type %||% "logistic"
  if (!length(preds)) stop("select at least one predictor")
  df <- .apply_labels(.frame_of(params, preds), params)
  Surv <- survival::Surv
  if (identical(model_type, "cox")) {
    df$.time <- .numvec(.vec(params, "time"))
    df$.status <- .numvec(.vec(params, "status"))
    fit <- survival::coxph(.mk_formula(quote(Surv(.time, .status)), preds), data = df)
  } else if (identical(model_type, "logistic")) {
    df$.outcome <- .numvec(.vec(params, "outcome"))
    fit <- stats::glm(.mk_formula(".outcome", preds), data = df, family = stats::binomial(),
                      control = .glm_control("binomial"))
  } else {
    df$.outcome <- .numvec(.vec(params, "outcome"))
    fit <- stats::lm(.mk_formula(".outcome", preds), data = df)
  }
  t <- gtsummary::tbl_regression(fit, exponentiate = !identical(model_type, "linear"))
  g <- .gtsummary_grid(t)
  g$model_type <- model_type
  g$n <- nrow(df)
  g
}

# ── Survival summary (median survival by group) ─────────────────────────────

reporting_survival_table <- function(params) {
  .need("gtsummary")
  .need("survival")
  time <- .numvec(.vec(params, "time"))
  status <- .numvec(.vec(params, "status"))
  group <- .vec(params, "group")
  if (is.null(time) || is.null(status)) stop("time and status are required")
  df <- data.frame(time = time, status = status)
  Surv <- survival::Surv
  if (!is.null(group)) {
    df$group <- as.factor(group)
    fit <- survival::survfit(Surv(time, status) ~ group, data = df)
  } else {
    fit <- survival::survfit(Surv(time, status) ~ 1, data = df)
  }
  times_raw <- params$times
  times <- if (!is.null(times_raw) && length(times_raw) && !identical(times_raw, "")) {
    as.numeric(unlist(times_raw, use.names = FALSE))
  } else {
    # gtsummary loses the statistic column for a time like 8.1739...; a rounded
    # median follow-up keeps it (and reads better).
    signif(stats::median(time), 2)
  }
  t <- gtsummary::tbl_survfit(fit, times = times)
  .gtsummary_grid(t)
}

# ── Export a single table to DOCX / PPTX / CSV ──────────────────────────────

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

# A report figure: the PNG the app rendered at its print size (300 dpi).
.report_png <- function(s) {
  f <- tempfile(fileext = ".png")
  writeBin(jsonlite::base64_dec(s$image), f)
  f
}

# A journal-style table: rules above and below the header and at the foot only
# (booktabs, as APA and most journals), the table's footnote underneath.
.report_flextable <- function(s) {
  ft <- flextable::flextable(.table_df(s$table$columns, s$table$rows))
  ft <- flextable::theme_booktabs(ft)
  ft <- flextable::fontsize(ft, size = 10, part = "all")
  ft <- flextable::bold(ft, part = "header")
  foot <- trimws(paste(c(if (!is.null(s$footnote) && nzchar(s$footnote)) paste("Note.", s$footnote)), collapse = " "))
  if (nzchar(foot)) {
    ft <- flextable::add_footer_lines(ft, foot)
    ft <- flextable::fontsize(ft, size = 9, part = "footer")
  }
  flextable::autofit(ft)
}

reporting_export_report <- function(params) {
  .need("officer")
  .need("flextable")
  fmt <- params$format %||% "docx"
  sections <- params$sections %||% list()
  title <- params$title %||% "Report"
  if (identical(fmt, "docx")) {
    doc <- officer::read_docx()
    if (nzchar(title)) doc <- officer::body_add_par(doc, title, style = "heading 1")
    for (s in sections) {
      if (!is.null(s$title) && nzchar(s$title)) {
        doc <- officer::body_add_par(doc, s$title, style = "heading 2")
      }
      if (!is.null(s$text) && nzchar(s$text)) {
        doc <- officer::body_add_par(doc, s$text)
      }
      if (!is.null(s$image)) {
        doc <- officer::body_add_img(doc, src = .report_png(s), width = as.numeric(s$width %||% 6),
                                     height = as.numeric(s$height %||% 4))
      } else if (!is.null(s$table)) {
        doc <- flextable::body_add_flextable(doc, .report_flextable(s))
      }
    }
    tmp <- tempfile(fileext = ".docx")
    print(doc, target = tmp)
  } else if (identical(fmt, "pptx")) {
    doc <- officer::read_pptx()
    doc <- officer::add_slide(doc, layout = "Title and Content", master = "Office Theme")
    doc <- officer::ph_with(doc, title, location = officer::ph_location_type(type = "title"))
    for (s in sections) {
      doc <- officer::add_slide(doc, layout = "Title and Content", master = "Office Theme")
      doc <- officer::ph_with(doc, s$title %||% "", location = officer::ph_location_type(type = "title"))
      if (!is.null(s$image)) {
        doc <- officer::ph_with(doc, officer::external_img(.report_png(s), width = as.numeric(s$width %||% 6),
                                                           height = as.numeric(s$height %||% 4)),
                                location = officer::ph_location_type(type = "body"), use_loc_size = FALSE)
      } else if (!is.null(s$table)) {
        doc <- officer::ph_with(doc, .report_flextable(s),
                                location = officer::ph_location_type(type = "body"))
      } else if (!is.null(s$text) && nzchar(s$text)) {
        doc <- officer::ph_with(doc, s$text, location = officer::ph_location_type(type = "body"))
      }
    }
    tmp <- tempfile(fileext = ".pptx")
    print(doc, target = tmp)
  } else {
    stop(sprintf("unsupported report format: %s", fmt))
  }
  .as_file(tmp, fmt, params$filename %||% paste0("report.", fmt))
}

.register_actions(list(
  summary_table = reporting_summary_table,
  cross_table = reporting_cross_table,
  continuous_table = reporting_continuous_table,
  univariate_regression = reporting_univariate_regression,
  regression_table = reporting_regression_table,
  survival_table = reporting_survival_table,
  export_table = reporting_export_table,
  export_report = reporting_export_report
))
