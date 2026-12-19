# Mishkah Stats — reporting / publication table handlers.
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
  order <- params[["value_order"]] %||% list()
  for (nm in intersect(names(order), names(df))) {
    lv <- unlist(order[[nm]])
    df[[nm]] <- factor(as.character(df[[nm]]), levels = union(lv, sort(unique(stats::na.omit(as.character(df[[nm]]))))))
  }
  labs <- params[["var_labels"]] %||% list()
  for (nm in intersect(names(labs), names(df))) attr(df[[nm]], "label") <- as.character(labs[[nm]])
  df
}

# Columns named for gtsummary's formula, carrying the dataset's level order and
# variable labels from the roles they came from.
.labelled_pair <- function(params, cols, roles) {
  order <- params[["value_order"]] %||% list()
  labs <- params[["var_labels"]] %||% list()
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
    order <- if (length(strata)) unlist((params[["value_order"]] %||% list())[[strata]]) else NULL
    by_chr <- as.character(by_vals)
    df[["..by"]] <- if (length(order)) factor(by_chr, levels = union(order, sort(unique(stats::na.omit(by_chr))))) else as.factor(by_chr)
    by_name <- "..by"
  }
  args <- list(data = df, include = vars, missing = params[["missing"]] %||% "ifany")
  if (!is.null(by_name)) args$by <- by_name
  test <- params[["test"]] %||% "auto"
  # Parametric tests compare means, so the table shows mean (SD) to match.
  if (identical(test, "parametric")) {
    args$statistic <- list(gtsummary::all_continuous() ~ "{mean} ({sd})")
  }
  t <- do.call(gtsummary::tbl_summary, args)

  tests_used <- list()
  if (!is.null(by_name) && !identical(params[["add_p"]], FALSE)) {
    # Two-group tests (t, Wilcoxon) leave the p-value blank for 3+ groups,
    # so pick the k-group version by the number of groups.
    ng <- length(unique(stats::na.omit(df[[by_name]])))
    if (identical(test, "parametric")) {
      t <- gtsummary::add_p(t, test = list(
        gtsummary::all_continuous() ~ (if (ng > 2) "oneway.test" else "t.test"),
        gtsummary::all_categorical() ~ "chisq.test"
      ))
    } else if (identical(test, "nonparametric")) {
      t <- gtsummary::add_p(t, test = list(
        gtsummary::all_continuous() ~ (if (ng > 2) "kruskal.test" else "wilcox.test"),
        gtsummary::all_categorical() ~ "fisher.test"
      ))
    } else {
      t <- gtsummary::add_p(t)
    }
    tb <- t$table_body
    if (all(c("variable", "label", "test_name", "row_type") %in% names(tb))) {
      lab <- tb[tb$row_type == "label", , drop = FALSE]
      tests_used <- lapply(seq_len(nrow(lab)), function(i)
        list(label = .clean_label(lab$label[i]), test = as.character(lab$test_name[i])))
    }
  }
  if (isTRUE(params[["add_overall"]])) t <- gtsummary::add_overall(t)
  if (isTRUE(params[["add_n"]])) t <- gtsummary::add_n(t)
  if (isTRUE(params[["add_ci"]])) t <- gtsummary::add_ci(t)
  if (isTRUE(params[["add_difference"]]) && !is.null(by_name)) t <- gtsummary::add_difference(t)
  if (isTRUE(params[["add_q"]])) t <- gtsummary::add_q(t)

  g <- .gtsummary_grid(t)
  g$n <- nrow(df)
  g$stratified <- !is.null(by_name)
  g$tests_used <- tests_used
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
                            percent = params[["percent"]] %||% "column")
  if (!identical(params[["add_p"]], FALSE)) t <- gtsummary::add_p(t)
  .gtsummary_grid(t)
}

# ── Continuous outcome by group ─────────────────────────────────────────────

reporting_continuous_table <- function(params) {
  .need("gtsummary")
  y <- .numvec(.vec(params, "outcome"))
  by <- .vec(params, "by")
  if (is.null(y) || is.null(by)) stop("outcome and grouping variable are required")
  df <- .labelled_pair(params, list(y = y, by = by), c(y = "outcome", by = "by"))
  # Keep the numeric outcome and its label (the variable label or name),
  # which gtsummary shows as the row name.
  lab <- attr(df$y, "label")
  df$y <- y
  attr(df$y, "label") <- lab
  t <- gtsummary::tbl_summary(
    df, by = "by", include = "y",
    statistic = list(y ~ "{mean} ({sd})")
  )
  # The table shows means, so the p-value compares means: Welch's t-test for two
  # groups, Welch's one-way ANOVA for more (gtsummary's default would be rank-based).
  ng <- length(unique(stats::na.omit(df$by)))
  welch <- if (ng > 2) "oneway.test" else "t.test"
  if (!identical(params[["add_p"]], FALSE)) t <- gtsummary::add_p(t, test = list(y ~ welch))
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
  model_type <- params[["model_type"]] %||% "logistic"  # the dialog's default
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
  model_type <- params[["model_type"]] %||% "logistic"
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
  times_raw <- params[["times"]]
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
  fmt <- params[["format"]] %||% "docx"
  df <- .table_df(params[["columns"]], params[["rows"]])
  title <- params[["title"]] %||% "Table"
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
  .as_file(tmp, fmt, params[["filename"]] %||% paste0("table.", fmt))
}

# ── Export a report (the app's report builder) ──────────────────────────────
#
# The app sends its layout (frontend/src/lib/report/render.ts, reportPayload):
# a title, numbered tables and figures with their captions and notes, headings
# and paragraphs as formatted runs, page breaks, the template's fonts and the
# page setup. Word gets every paragraph the preview shows, in the same order
# (engine/tests_auto/test_report_export.py holds it to the app's text sequence).


.rp_num <- function(x, default) {
  v <- suppressWarnings(as.numeric(x %||% default))
  if (length(v) == 0 || is.na(v)) default else v
}

.rp_text <- function(tpl, size = NULL, bold = FALSE, italic = FALSE, code = FALSE) {
  officer::fp_text_lite(
    font.family = if (isTRUE(code)) "Consolas" else (tpl$font %||% "Times New Roman"),
    font.size = .rp_num(size, .rp_num(tpl$size, 12)),
    bold = isTRUE(bold), italic = isTRUE(italic), color = "black"
  )
}

.rp_par <- function(tpl, align = "left", spacing = NULL, after = 0, before = 0, left = 0, keep = FALSE) {
  officer::fp_par(
    text.align = align,
    line_spacing = .rp_num(spacing, .rp_num(tpl$line_spacing, 1)),
    padding.bottom = after, padding.top = before, padding.left = left,
    keep_with_next = isTRUE(keep)
  )
}

# Runs ({text, b, i, code}) as one paragraph; `prefix` is a list marker.
.rp_fpar <- function(runs, tpl, fp_p, size = NULL, bold = FALSE, italic = FALSE, prefix = "") {
  chunks <- list()
  if (nzchar(prefix %||% "")) {
    chunks[[length(chunks) + 1]] <- officer::ftext(paste0(prefix, " "), .rp_text(tpl, size, bold, italic))
  }
  for (r in runs %||% list()) {
    txt <- as.character(r$text %||% "")
    if (!nzchar(txt)) next
    chunks[[length(chunks) + 1]] <- officer::ftext(
      txt, .rp_text(tpl, size, bold || isTRUE(r$b), italic || isTRUE(r$i), isTRUE(r$code))
    )
  }
  if (!length(chunks)) chunks <- list(officer::ftext("", .rp_text(tpl, size)))
  do.call(officer::fpar, c(chunks, list(fp_p = fp_p)))
}

.rp_plain_fpar <- function(text, tpl, fp_p, size = NULL, bold = FALSE, italic = FALSE) {
  .rp_fpar(list(list(text = text)), tpl, fp_p, size = size, bold = bold, italic = italic)
}

# Caption lines above a table or figure (or below a figure in the plain template).
.rp_caption <- function(doc, b, tpl) {
  label <- as.character(b$label %||% "")
  caption <- as.character(b$caption %||% "")
  single <- .rp_par(tpl, spacing = 1, keep = TRUE)
  if (identical(tpl$captions, "apa")) {
    doc <- officer::body_add_fpar(doc, .rp_plain_fpar(label, tpl, single, bold = TRUE))
    if (nzchar(caption)) {
      doc <- officer::body_add_fpar(doc, .rp_plain_fpar(caption, tpl, .rp_par(tpl, spacing = 1, after = 4, keep = TRUE), italic = TRUE))
    }
  } else {
    p <- officer::fpar(
      officer::ftext(paste0(label, "."), .rp_text(tpl, bold = TRUE)),
      officer::ftext(if (nzchar(caption)) paste0(" ", caption) else "", .rp_text(tpl)),
      fp_p = .rp_par(tpl, spacing = 1, after = 4, keep = TRUE)
    )
    doc <- officer::body_add_fpar(doc, p)
  }
  doc
}

.rp_note <- function(doc, note, tpl) {
  note <- as.character(note %||% "")
  if (!nzchar(note)) return(doc)
  size <- max(9, .rp_num(tpl$size, 12) - 2)
  p <- officer::fpar(
    officer::ftext("Note.", .rp_text(tpl, size, italic = TRUE)),
    officer::ftext(paste0(" ", note), .rp_text(tpl, size)),
    fp_p = .rp_par(tpl, spacing = 1, before = 4, after = 8)
  )
  officer::body_add_fpar(doc, p)
}

# A journal-style table: rules above and below the header and at the foot only
# (booktabs, as APA and most journals). Column keys are made unique so that
# repeated or empty header labels survive.
.rp_flextable <- function(b, tpl, max_width) {
  labels <- as.character(unlist(b$columns, use.names = FALSE))
  keys <- paste0("c", seq_along(labels))
  df <- .table_df(as.list(keys), b$rows %||% list())
  ft <- flextable::flextable(df, col_keys = keys)
  ft <- flextable::set_header_labels(ft, values = stats::setNames(as.list(labels), keys))
  ft <- flextable::theme_booktabs(ft)
  ft <- flextable::font(ft, fontname = tpl$font %||% "Times New Roman", part = "all")
  ft <- flextable::fontsize(ft, size = max(9, .rp_num(tpl$size, 12) - 1), part = "all")
  ft <- flextable::bold(ft, part = "header")
  ft <- flextable::align(ft, align = "left", part = "all")
  ft <- flextable::line_spacing(ft, space = 1, part = "all")
  ft <- flextable::padding(ft, padding.top = 2, padding.bottom = 2, part = "all")
  ft <- flextable::autofit(ft)
  if (flextable::flextable_dim(ft)$widths > max_width) ft <- flextable::fit_to_width(ft, max_width)
  ft
}

.rp_section <- function(page, landscape) {
  footer <- if (isTRUE(page$page_numbers)) {
    officer::block_list(officer::fpar(officer::run_word_field("PAGE"), fp_p = officer::fp_par(text.align = "center")))
  } else NULL
  m <- .rp_num(page$margin, 1)
  args <- list(
    page_size = officer::page_size(width = .rp_num(page$width, 8.27), height = .rp_num(page$height, 11.69),
                                   orient = if (landscape) "landscape" else "portrait"),
    page_margins = officer::page_mar(bottom = m, top = m, right = m, left = m, header = 0.5, footer = 0.5, gutter = 0),
    type = "nextPage"
  )
  if (!is.null(footer)) args$footer_default <- footer
  do.call(officer::prop_section, args)
}

.rp_docx <- function(params) {
  tpl <- params[["template"]] %||% list()
  page <- params[["page"]] %||% list()
  doc_landscape <- identical(page$orientation, "landscape")
  m <- .rp_num(page$margin, 1)
  pw <- .rp_num(page$width, 8.27)
  ph <- .rp_num(page$height, 11.69)
  usable <- (if (doc_landscape) ph else pw) - 2 * m
  wide_usable <- ph - 2 * m
  heading_pt <- unlist(tpl$heading_pt %||% list(12, 12, 12))
  apa <- identical(tpl$captions, "apa")
  doc <- officer::read_docx()
  for (b in params[["blocks"]] %||% list()) {
    kind <- b$kind %||% ""
    if (identical(kind, "title")) {
      fp <- .rp_par(tpl, align = if (apa) "center" else "left", spacing = 1, after = 12)
      doc <- officer::body_add_fpar(doc, .rp_plain_fpar(b$text %||% "", tpl, fp, size = tpl$title_pt, bold = TRUE))
    } else if (identical(kind, "heading")) {
      level <- min(3, max(1, as.integer(b$level %||% 1)))
      align <- if (apa && level == 1) "center" else "left"
      fp <- .rp_par(tpl, align = align, before = 12, after = 6, keep = TRUE)
      p <- .rp_fpar(b$runs, tpl, fp, size = heading_pt[level], bold = TRUE, italic = apa && level == 3)
      doc <- officer::body_add_fpar(doc, p, style = paste("heading", level))
    } else if (identical(kind, "paragraph")) {
      marker <- as.character(b$marker %||% "")
      left <- if (isTRUE(b$hanging)) 36 else if (nzchar(marker)) 18 else 0
      fp <- .rp_par(tpl, after = if (apa) 0 else 6, left = left)
      doc <- officer::body_add_fpar(doc, .rp_fpar(b$runs, tpl, fp, prefix = marker))
    } else if (identical(kind, "table")) {
      wide <- isTRUE(b$landscape) && !doc_landscape
      if (wide) doc <- officer::body_end_block_section(doc, officer::block_section(.rp_section(page, FALSE)))
      doc <- .rp_caption(doc, b, tpl)
      doc <- flextable::body_add_flextable(doc, .rp_flextable(b, tpl, if (wide) wide_usable else usable), align = "left")
      doc <- .rp_note(doc, b$note, tpl)
      if (wide) doc <- officer::body_end_block_section(doc, officer::block_section(.rp_section(page, TRUE)))
    } else if (identical(kind, "figure")) {
      w <- .rp_num(b$width, 6)
      h <- .rp_num(b$height, 4)
      if (w > usable) {
        h <- h * usable / w
        w <- usable
      }
      f <- tempfile(fileext = ".png")
      writeBin(jsonlite::base64_dec(b$image), f)
      if (apa) doc <- .rp_caption(doc, b, tpl)
      doc <- officer::body_add_img(doc, src = f, width = w, height = h)
      if (!apa) doc <- .rp_caption(doc, b, tpl)
      doc <- .rp_note(doc, b$note, tpl)
    } else if (identical(kind, "pagebreak")) {
      doc <- officer::body_add_break(doc)
    }
  }
  doc <- officer::body_set_default_section(doc, .rp_section(page, doc_landscape))
  doc
}

# PowerPoint: one slide per table or figure; headings title the text that follows.
.rp_pptx <- function(params) {
  doc <- officer::read_pptx()
  slide <- function(doc, title) {
    doc <- officer::add_slide(doc, layout = "Title and Content", master = "Office Theme")
    officer::ph_with(doc, title, location = officer::ph_location_type(type = "title"))
  }
  heading <- ""
  pending <- character(0)
  flush <- function(doc) {
    if (length(pending)) {
      doc <- slide(doc, heading)
      doc <- officer::ph_with(doc, pending, location = officer::ph_location_type(type = "body"))
    }
    doc
  }
  run_text <- function(runs) paste(vapply(runs %||% list(), function(r) as.character(r$text %||% ""), ""), collapse = "")
  for (b in params[["blocks"]] %||% list()) {
    kind <- b$kind %||% ""
    if (identical(kind, "title")) {
      doc <- officer::add_slide(doc, layout = "Title Slide", master = "Office Theme")
      doc <- officer::ph_with(doc, b$text %||% "", location = officer::ph_location_type(type = "ctrTitle"))
    } else if (identical(kind, "heading")) {
      doc <- flush(doc)
      pending <- character(0)
      heading <- run_text(b$runs)
    } else if (identical(kind, "paragraph")) {
      marker <- as.character(b$marker %||% "")
      pending <- c(pending, paste0(if (nzchar(marker)) paste0(marker, " ") else "", run_text(b$runs)))
    } else if (kind %in% c("table", "figure")) {
      doc <- flush(doc)
      pending <- character(0)
      cap <- as.character(b$caption %||% "")
      doc <- slide(doc, paste0(b$label %||% "", if (nzchar(cap)) paste0(". ", cap) else ""))
      if (identical(kind, "table")) {
        tpl <- params[["template"]] %||% list()
        doc <- officer::ph_with(doc, .rp_flextable(b, tpl, 9), location = officer::ph_location_type(type = "body"))
      } else {
        f <- tempfile(fileext = ".png")
        writeBin(jsonlite::base64_dec(b$image), f)
        doc <- officer::ph_with(doc, officer::external_img(f, width = .rp_num(b$width, 6), height = .rp_num(b$height, 4)),
                                location = officer::ph_location_type(type = "body"), use_loc_size = FALSE)
      }
    }
  }
  flush(doc)
}

reporting_export_report <- function(params) {
  .need("officer")
  .need("flextable")
  fmt <- params[["format"]] %||% "docx"
  if (identical(fmt, "docx")) {
    doc <- .rp_docx(params)
  } else if (identical(fmt, "pptx")) {
    doc <- .rp_pptx(params)
  } else {
    stop(sprintf("unsupported report format: %s", fmt))
  }
  tmp <- tempfile(fileext = paste0(".", fmt))
  print(doc, target = tmp)
  .as_file(tmp, fmt, params[["filename"]] %||% paste0("report.", fmt))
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
