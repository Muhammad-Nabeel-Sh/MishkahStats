# Mishkah Stats - the model specification shared by the model builders.
#
# A specification is: a response, factors, covariates, optional weights, a
# term expression ("A*B + x", "A + B + A:B", "(A+B+C)^2", "A/B", "I(x^2)"),
# a contrast coding and an intercept flag. .ms_build() turns it into a
# complete-case data frame, a contrast list and term labels; each model family
# (Linear Models now, GLM/Mixed/Survival later) only adds its fitting call.
#
# Columns are renamed to safe internal names (.v1., .v2., ...) for fitting, so a
# column called "weight (kg)" cannot break car or emmeans, and are mapped back
# for display. Term expressions may come from a shared project file, so they
# are parsed and checked against an allow-list before anything is evaluated.

.MS_MAX_LEVELS <- 100L
.MS_TERM_FUNCTIONS <- c("log", "log10", "log2", "log1p", "sqrt", "exp")

.ms_check <- function(e, vars, covariates) {
  if (is.symbol(e)) {
    nm <- as.character(e)
    if (nm %in% vars) return(invisible())
    stop(sprintf("'%s' in the model terms is not a selected factor or covariate", nm), call. = FALSE)
  }
  if (is.numeric(e)) {
    stop("numbers are not model terms; use the Intercept option to remove the intercept", call. = FALSE)
  }
  if (!is.call(e) || !is.symbol(e[[1L]]) || !is.null(names(e))) {
    stop("the model terms can only use variables, + * : / ^ - %in% ( ), I(), poly() and log/sqrt/exp",
         call. = FALSE)
  }
  fn <- as.character(e[[1L]])
  nargs <- length(e) - 1L
  args <- as.list(e)[-1L]
  if ((fn %in% c("+", "*", ":", "/", "-", "%in%") && nargs == 2L) || (fn == "(" && nargs == 1L)) {
    for (a in args) .ms_check(a, vars, covariates)
  } else if (fn == "^" && nargs == 2L) {
    k <- args[[2L]]
    if (!is.numeric(k) || length(k) != 1L || k != round(k) || k < 1 || k > 10) {
      stop("in (terms)^k, k must be a whole number from 1 to 10", call. = FALSE)
    }
    .ms_check(args[[1L]], vars, covariates)
  } else if (fn == "I" && nargs == 1L) {
    .nls_check(args[[1L]], covariates)
  } else if (fn %in% .MS_TERM_FUNCTIONS && nargs == 1L) {
    .nls_check(args[[1L]], covariates)
  } else if (fn == "poly" && nargs == 2L) {
    k <- args[[2L]]
    if (!is.symbol(args[[1L]]) || !(as.character(args[[1L]]) %in% covariates) ||
        !is.numeric(k) || length(k) != 1L || k != round(k) || k < 1 || k > 10) {
      stop("use poly(covariate, degree) with a selected covariate and a degree from 1 to 10", call. = FALSE)
    }
  } else {
    stop(sprintf("'%s' is not allowed in the model terms", fn), call. = FALSE)
  }
  invisible()
}

.ms_subst <- function(e, map) {
  if (is.symbol(e)) {
    nm <- as.character(e)
    return(if (nm %in% names(map)) as.name(map[[nm]]) else e)
  }
  if (is.call(e)) {
    for (i in seq_along(e)[-1L]) e[[i]] <- .ms_subst(e[[i]], map)
  }
  e
}

# Term labels (in internal names) of one term expression.
.ms_term_labels <- function(text, map, covariates) {
  s <- gsub("×", ":", gsub("−", "-", text, fixed = TRUE), fixed = TRUE)
  s <- gsub("[\r\n]+", " ", s)
  exprs <- tryCatch(parse(text = s, keep.source = FALSE), error = function(e) {
    stop(sprintf("could not read the model terms '%s'. Put names with spaces in `backticks`.", text),
         call. = FALSE)
  })
  if (length(exprs) != 1L) stop("give the model terms as one expression, e.g. A*B + x", call. = FALSE)
  .ms_check(exprs[[1L]], names(map), covariates)
  e <- .ms_subst(exprs[[1L]], map)
  attr(stats::terms(stats::as.formula(call("~", e))), "term.labels")
}

# The display form of an internal term or coefficient name. Contrast columns
# are named after what they compare, so ".v1.Male" reads "Sex [Male]".
.ms_display <- function(x, spec) {
  out <- as.character(x)
  for (nm in spec$factors) {
    tok <- spec$map[[nm]]
    pat <- paste0(gsub(".", "\\.", tok, fixed = TRUE), "([^:]+)")
    out <- gsub(pat, paste0("\001[\\1]"), out)
    out <- gsub("\001", paste0(gsub("\\", "\\\\", nm, fixed = TRUE), " "), out, fixed = TRUE)
    out <- gsub(tok, nm, out, fixed = TRUE)
  }
  for (nm in c(spec$covariates, spec$groups)) out <- gsub(spec$map[[nm]], nm, out, fixed = TRUE)
  gsub(":", " × ", out, fixed = TRUE)
}

# Coding columns whose coefficients are exactly the comparisons in `h` (one row
# per comparison, each summing to zero), with the intercept at the unweighted
# mean of the levels: invert the full hypothesis matrix.
.ms_from_hypothesis <- function(h, names, levels) {
  n <- ncol(h)
  m <- solve(rbind(rep(1 / n, n), h))[, -1L, drop = FALSE]
  colnames(m) <- names
  rownames(m) <- levels
  m
}

.MS_CODINGS <- c("treatment", "treatment_last", "sum", "simple", "simple_last", "helmert", "difference",
                 "repeated", "polynomial")

# Each coding's columns are named by what its coefficient means.
.ms_contrast <- function(levels, coding) {
  n <- length(levels)
  unit <- function(j) replace(numeric(n), j, 1)
  rows <- function(f, idx) matrix(unlist(lapply(idx, f)), ncol = n, byrow = TRUE)
  if (coding == "simple") {
    # SPSS SIMPLE: each level against the reference, intercept at the grand mean.
    return(.ms_from_hypothesis(rows(function(j) unit(j) - unit(1), 2:n),
                               paste(levels[-1L], "vs", levels[[1L]]), levels))
  }
  if (coding == "simple_last") {
    return(.ms_from_hypothesis(rows(function(j) unit(j) - unit(n), seq_len(n - 1L)),
                               paste(levels[-n], "vs", levels[[n]]), levels))
  }
  if (coding == "difference") {
    # SPSS DIFFERENCE (reverse Helmert): each level against the mean of the earlier ones.
    return(.ms_from_hypothesis(rows(function(j) unit(j) - c(rep(1 / (j - 1), j - 1), numeric(n - j + 1)), 2:n),
                               paste(levels[-1L], "vs earlier"), levels))
  }
  if (coding == "repeated") {
    # SPSS REPEATED: each level against the next.
    return(.ms_from_hypothesis(rows(function(j) unit(j) - unit(j + 1L), seq_len(n - 1L)),
                               paste(levels[-n], "vs", levels[-1L]), levels))
  }
  if (coding == "treatment") {
    m <- stats::contr.treatment(n)
    colnames(m) <- levels[-1L]
  } else if (coding == "treatment_last") {
    m <- stats::contr.treatment(n, base = n)
    colnames(m) <- levels[-n]
  } else if (coding == "sum") {
    m <- stats::contr.sum(n)
    colnames(m) <- levels[-n]
  } else if (coding == "helmert") {
    # Each level against the mean of the later ones, with the coefficient equal
    # to that difference (R's contr.helmert has neither property).
    h <- matrix(0, n - 1L, n)
    for (j in seq_len(n - 1L)) {
      h[j, j] <- 1
      h[j, (j + 1L):n] <- -1 / (n - j)
    }
    m <- solve(rbind(rep(1 / n, n), h))[, -1L, drop = FALSE]
    colnames(m) <- paste0(levels[-n], " vs later")
  } else if (coding == "polynomial") {
    m <- stats::contr.poly(n)
    colnames(m) <- c("linear", "quadratic", "cubic", if (n > 4L) paste0("degree ", 4:(n - 1L)) else NULL)[seq_len(n - 1L)]
  } else {
    stop(sprintf("unknown contrast coding '%s'", coding), call. = FALSE)
  }
  rownames(m) <- levels
  m
}

# params -> list(d, y, map, factors, covariates, labels, blocks, intercept,
#                contrasts, sum_contrasts, kept, n_total, n_excluded, w,
#                missing_by_var, mi, imputable); see model_mi.R for missing = "mi".
.ms_build <- function(params, response_fn = NULL, group_roles = "groups", extra_columns = NULL,
                      extra_labels = NULL) {
  y_name <- .role_names(params, "dv")
  if (!length(y_name)) stop("select a response variable", call. = FALSE)
  factors <- .role_names(params, "factors")
  covariates <- .role_names(params, "covariates")
  weight <- .role_names(params, "weight")
  if (!length(factors) && !length(covariates)) {
    stop("select at least one factor or covariate", call. = FALSE)
  }
  both <- intersect(factors, covariates)
  if (length(both)) {
    stop(sprintf("'%s' is selected both as a factor and as a covariate", both[[1L]]), call. = FALSE)
  }
  if (y_name %in% c(factors, covariates)) {
    stop(sprintf("the response '%s' cannot also be a predictor", y_name), call. = FALSE)
  }
  # Clusters for random effects, strata: categorical, but not fixed effects.
  groups <- unique(unlist(lapply(group_roles, function(r) .role_names(params, r))))
  overlap <- intersect(groups, c(factors, covariates, y_name))
  if (length(overlap)) {
    stop(sprintf("'%s' is a grouping variable, so it cannot also be a fixed effect or the response. Use it in one role.",
                 overlap[[1L]]), call. = FALSE)
  }
  vars <- c(factors, covariates, groups)
  map <- as.list(sprintf(".v%d.", seq_along(vars)))
  names(map) <- vars

  y <- .as_column(params[["data"]][[y_name]])
  if (is.logical(y)) y <- as.numeric(y)
  # A family may recode its outcome (two categories to 0/1) and validate it.
  if (!is.null(response_fn)) y <- response_fn(y, y_name)
  if (!is.numeric(y)) stop(sprintf("the response '%s' must be numeric", y_name), call. = FALSE)
  n_total <- length(y)
  d <- list(.y. = y)
  for (nm in covariates) {
    v <- .as_column(params[["data"]][[nm]])
    if (is.logical(v)) v <- as.numeric(v)
    if (!is.numeric(v)) stop(sprintf("the covariate '%s' must be numeric", nm), call. = FALSE)
    d[[map[[nm]]]] <- v
  }
  for (nm in c(factors, groups)) d[[map[[nm]]]] <- .as_column(params[["data"]][[nm]])
  w <- NULL
  if (length(weight)) {
    w <- suppressWarnings(as.numeric(.as_column(params[["data"]][[weight]])))
    if (any(w < 0, na.rm = TRUE)) stop("weights cannot be negative", call. = FALSE)
    w[!is.na(w) & w == 0] <- NA_real_
    d$.w. <- w
  }
  exposure <- .role_names(params, "exposure")
  if (length(exposure)) {
    e <- suppressWarnings(as.numeric(.as_column(params[["data"]][[exposure]])))
    if (any(e <= 0, na.rm = TRUE)) stop("exposure must be positive", call. = FALSE)
    d$.e. <- e
  }
  # Family-specific numeric columns (a survival event indicator) that must be
  # complete, like the response.
  if (!is.null(extra_columns)) d <- c(d, extra_columns(params))
  d <- as.data.frame(d, stringsAsFactors = FALSE, check.names = FALSE)
  # Infinite or NaN numbers count as missing.
  for (nm in names(d)) if (is.numeric(d[[nm]])) d[[nm]][!is.finite(d[[nm]])] <- NA

  missing_mode <- as.character(params[["missing"]] %||% "listwise")
  if (!missing_mode %in% c("listwise", "mi")) stop("missing data must be 'listwise' or 'mi'", call. = FALSE)
  # Only fixed-effect predictors are imputed; everything else must be observed.
  imputable <- if (missing_mode == "mi") unlist(map[c(factors, covariates)], use.names = FALSE) else character(0)
  # An MNAR sensitivity analysis of the response imputes the response too, and
  # keeps those rows: their shifted values are what the analysis is about.
  mnar <- trimws(as.character(params[["mnar_variable"]] %||% ""))
  if (missing_mode == "mi" && nzchar(mnar)) {
    if (identical(mnar, y_name)) {
      imputable <- c(".y.", imputable)
    } else if (!mnar %in% c(factors, covariates)) {
      stop(sprintf("the MNAR variable '%s' must be the response or a selected predictor", mnar), call. = FALSE)
    }
  }
  names_of <- c(.y. = y_name, if (length(map)) stats::setNames(names(map), unlist(map)), if (length(weight)) c(.w. = weight),
                if (length(exposure)) c(.e. = exposure), extra_labels)
  roles_of <- c(.y. = "response", if (length(factors)) stats::setNames(rep("factor", length(factors)), unlist(map[factors])),
                if (length(covariates)) stats::setNames(rep("covariate", length(covariates)), unlist(map[covariates])),
                if (length(groups)) stats::setNames(rep("grouping", length(groups)), unlist(map[groups])),
                if (length(weight)) c(.w. = "weight (missing or zero)"), if (length(exposure)) c(.e. = "exposure"))
  n_missing <- vapply(d, function(v) sum(is.na(v)), integer(1L))
  missing_by_var <- list(
    variable = unname(ifelse(names(d) %in% names(names_of), names_of[names(d)], names(d))),
    role = unname(ifelse(names(d) %in% names(roles_of), roles_of[names(d)], "required")),
    n_missing = unname(n_missing), imputed = unname(names(d) %in% imputable))
  kept <- stats::complete.cases(d[, setdiff(names(d), imputable), drop = FALSE])
  d <- d[kept, , drop = FALSE]
  if (!nrow(d)) stop("no complete cases: every row has a missing value in a selected variable", call. = FALSE)

  coding <- as.character(params[["contrast"]] %||% "treatment")
  if (!coding %in% .MS_CODINGS) stop(sprintf("unknown contrast coding '%s'", coding), call. = FALSE)
  coding_of <- .ms_factor_coding(params[["factor_coding"]], factors, coding)
  contrasts <- list()
  sum_contrasts <- list()
  for (nm in factors) {
    tok <- map[[nm]]
    v <- d[[tok]]
    lv <- if (is.numeric(v)) as.character(sort(unique(v))) else sort(unique(as.character(v)), method = "radix")
    if (length(lv) < 2L) {
      stop(sprintf("the factor '%s' has only one level in the complete cases", nm), call. = FALSE)
    }
    if (length(lv) > .MS_MAX_LEVELS) {
      stop(sprintf("the factor '%s' has %d levels; should it be a covariate?", nm, length(lv)), call. = FALSE)
    }
    d[[tok]] <- factor(as.character(v), levels = lv)
    contrasts[[tok]] <- .ms_contrast(lv, coding_of[[nm]])
    sum_contrasts[[tok]] <- .ms_contrast(lv, "sum")
  }
  for (nm in groups) {
    tok <- map[[nm]]
    d[[tok]] <- factor(as.character(d[[tok]]))
    if (nlevels(d[[tok]]) < 2L) {
      stop(sprintf("the grouping variable '%s' has only one group in the complete cases", nm), call. = FALSE)
    }
  }

  default_terms <- function() {
    # All factor interactions, covariates as main effects (SPSS and jamovi's default).
    c(if (length(factors)) {
      rhs <- paste(unlist(map[factors], use.names = FALSE), collapse = " * ")
      attr(stats::terms(stats::as.formula(paste("~", rhs))), "term.labels")
    }, unlist(map[covariates], use.names = FALSE))
  }
  block_text <- as.character(params[["blocks"]] %||% "")
  block_text <- trimws(unlist(strsplit(block_text, "[\r\n;]+")))
  block_text <- block_text[nzchar(block_text)]
  terms_text <- trimws(as.character(params[["terms"]] %||% ""))
  blocks <- NULL
  if (length(block_text)) {
    if (nzchar(terms_text)) {
      stop("give either model terms or hierarchical blocks, not both", call. = FALSE)
    }
    blocks <- lapply(block_text, .ms_term_labels, map = map, covariates = covariates)
    labels <- unique(unlist(blocks))
  } else if (nzchar(terms_text)) {
    labels <- .ms_term_labels(terms_text, map, covariates)
  } else {
    labels <- default_terms()
  }
  if (!length(labels)) stop("the model has no terms", call. = FALSE)
  fixed_vars <- c(factors, covariates)
  unused <- fixed_vars[!vapply(fixed_vars, function(nm) {
    any(grepl(map[[nm]], labels, fixed = TRUE))
  }, logical(1L))]

  list(d = d, y_name = y_name, map = map, factors = factors, covariates = covariates, groups = groups,
       weight = weight, exposure = exposure, labels = labels, blocks = blocks, block_text = block_text,
       intercept = !identical(params[["intercept"]], FALSE), contrast = coding,
       coding = if (length(factors)) list(factor = factors, coding = unname(unlist(coding_of[factors]))) else NULL,
       contrasts = contrasts, sum_contrasts = sum_contrasts, kept = kept,
       n_total = n_total, n_excluded = n_total - nrow(d), unused = unused,
       missing_mode = missing_mode, imputable = imputable, missing_by_var = missing_by_var,
       # Imputation only runs when a predictor is actually missing in the rows kept.
       mi = length(imputable) > 0L && anyNA(d[, imputable, drop = FALSE]))
}

# "Dose = polynomial; Group = helmert": a coding for some factors, the dialog's
# coding for the rest.
.ms_factor_coding <- function(text, factors, default) {
  out <- stats::setNames(as.list(rep(default, length(factors))), factors)
  text <- trimws(as.character(text %||% ""))
  if (!nzchar(text)) return(out)
  for (part in trimws(unlist(strsplit(text, "[;\r\n]+")))) {
    if (!nzchar(part)) next
    kv <- trimws(strsplit(part, "=", fixed = TRUE)[[1L]])
    if (length(kv) != 2L) stop(sprintf("could not read the factor coding '%s'; use Factor = coding", part), call. = FALSE)
    nm <- gsub("`", "", kv[[1L]], fixed = TRUE)
    if (!nm %in% factors) stop(sprintf("'%s' in the factor coding is not a selected factor", nm), call. = FALSE)
    if (!kv[[2L]] %in% .MS_CODINGS) {
      stop(sprintf("'%s' is not a coding; use one of %s", kv[[2L]], paste(.MS_CODINGS, collapse = ", ")), call. = FALSE)
    }
    out[[nm]] <- kv[[2L]]
  }
  out
}

# Planned contrasts, one per line: "[label =] Group: 2 -1 -1" (weights for the
# levels in order) or "A:B: 1 -1 -1 1" (weights for the cells, the first factor
# varying fastest). Each is a weighted sum of estimated marginal means.
.ms_planned_specs <- function(text, spec, d) {
  lines <- trimws(unlist(strsplit(as.character(text %||% ""), "[\r\n;]+")))
  lines <- lines[nzchar(lines)]
  lapply(lines, function(original) {
    line <- original
    label <- NULL
    eq <- regexpr("=", line, fixed = TRUE)
    if (eq > 0) {
      label <- trimws(substr(line, 1L, eq - 1L))
      line <- trimws(substr(line, eq + 1L, nchar(line)))
    }
    colon <- regexpr(":[^:]*$", line)
    if (colon < 0) stop(sprintf("could not read the planned contrast '%s'; use Factor: weights", original), call. = FALSE)
    lhs <- trimws(substr(line, 1L, colon - 1L))
    w_text <- trimws(substr(line, colon + 1L, nchar(line)))
    main <- gsub("`", "", trimws(unlist(strsplit(gsub("\u00d7", ":", lhs, fixed = TRUE), "[:*]"))), fixed = TRUE)
    bad <- setdiff(main, spec$factors)
    if (length(bad)) stop(sprintf("'%s' in the planned contrasts is not a selected factor", bad[[1L]]), call. = FALSE)
    pieces <- unlist(strsplit(w_text, "[, ]+"))
    w <- suppressWarnings(as.numeric(pieces[nzchar(pieces)]))
    if (!length(w) || anyNA(w)) stop(sprintf("the weights in '%s' must be numbers", original), call. = FALSE)
    toks <- unlist(spec$map[main], use.names = FALSE)
    k <- prod(vapply(toks, function(t) nlevels(d[[t]]), 1L))
    if (length(w) != k) {
      stop(sprintf("'%s' needs %d weights, one per %s; it has %d", original, k,
                   if (length(main) > 1L) "cell" else "level", length(w)), call. = FALSE)
    }
    if (all(w == 0)) stop(sprintf("the weights in '%s' are all zero", original), call. = FALSE)
    if (abs(sum(w)) > 1e-8 * max(abs(w))) {
      stop(sprintf("the weights in '%s' sum to %s, not zero, so it is not a contrast", original, format(sum(w))),
           call. = FALSE)
    }
    list(label = label %||% paste0(paste(main, collapse = " \u00d7 "), ": ", paste(format(w, trim = TRUE), collapse = " ")),
         main = main, toks = toks, weights = w)
  })
}

.ms_ratio_link <- function(fit) {
  link <- tryCatch(stats::family(fit)$link, error = function(e) "")
  isTRUE(link %in% c("log", "logit"))
}

# Estimates, tests and intervals for planned contrasts on the marginal means of
# `fit`. `df` NULL uses the fit's own df (residual, Satterthwaite...); Inf is z.
# `exp_scale` adds the exponentiated estimate (a ratio) for log and logit links.
.ms_planned <- function(fit, spec, d, text, alpha, adjust = "none", df = NULL, exp_scale = FALSE, ...) {
  if (!nzchar(trimws(as.character(text %||% "")))) return(NULL)
  .need("emmeans")
  specs <- .ms_planned_specs(text, spec, d)
  keys <- vapply(specs, function(s) paste(s$main, collapse = ":"), "")
  adj <- if (adjust %in% c("skip", "tukey")) "none" else adjust
  first <- function(pt, cols) pt[[intersect(cols, names(pt))[[1L]]]]
  lapply(unique(keys), function(key) {
    group <- specs[keys == key]
    toks <- group[[1L]]$toks
    g <- suppressMessages(if (is.null(df)) {
      emmeans::emmeans(fit, specs = toks, data = d, ...)
    } else {
      emmeans::emmeans(fit, specs = toks, data = d, df = df, ...)
    })
    cells <- do.call(paste, c(lapply(toks, function(t) as.character(g@grid[[t]])), sep = " / "))
    method <- stats::setNames(lapply(group, `[[`, "weights"), vapply(group, `[[`, "", "label"))
    sm <- summary(emmeans::contrast(g, method = method, adjust = adj), level = 1 - alpha, infer = c(TRUE, TRUE))
    pt <- as.data.frame(sm)
    w <- do.call(rbind, lapply(group, `[[`, "weights"))
    cross <- w %*% t(w)
    low <- first(pt, c("lower.CL", "asymp.LCL"))
    high <- first(pt, c("upper.CL", "asymp.UCL"))
    list(factor = paste(group[[1L]]$main, collapse = " \u00d7 "), cells = cells, label = names(method),
         weights = vapply(group, function(s) paste(format(s$weights, trim = TRUE), collapse = " "), ""),
         estimate = pt$estimate, se = pt$SE, df = pt$df, stat = first(pt, c("t.ratio", "z.ratio")),
         p = pt$p.value, low = low, high = high,
         ratio = if (exp_scale) exp(pt$estimate) else NULL,
         ratio_low = if (exp_scale) exp(low) else NULL, ratio_high = if (exp_scale) exp(high) else NULL,
         orthogonal = nrow(w) < 2L || all(abs(cross[upper.tri(cross)]) < 1e-10),
         adjust = adj, note = paste(attr(sm, "mesg"), collapse = ". "))
  })
}

# A formula for these term labels, sorted by degree as terms() sorts them.
.ms_formula <- function(labels, intercept, env, offset = FALSE) {
  rhs <- paste(c(if (length(labels)) labels else if (intercept) "1" else "0",
                 if (offset) "offset(log(.e.))"), collapse = " + ")
  f <- stats::as.formula(paste0(".y. ~ ", rhs, if (intercept || !length(labels)) "" else " - 1"))
  environment(f) <- env
  f
}

# Partial eta squared and its two-sided CI by inverting the noncentral F
# (Steiger 2004): eta = lambda / (lambda + df1 + df2 + 1). The conventional
# level for matching an F test at alpha is 1 - 2 * alpha.
.ms_eta_ci <- function(f, df1, df2, conf) {
  if (!is.finite(f) || !is.finite(df1) || !is.finite(df2) || df1 <= 0 || df2 <= 0) {
    return(c(NA_real_, NA_real_))
  }
  tail <- (1 - conf) / 2
  limit <- function(target) {
    if (stats::pf(f, df1, df2) < target) return(0)
    upper <- max(1, f * df1)
    while (stats::pf(f, df1, df2, ncp = upper) > target) {
      upper <- upper * 2
      if (upper > 1e12) return(Inf)
    }
    stats::uniroot(function(l) stats::pf(f, df1, df2, ncp = l) - target,
                   c(0, upper), tol = 1e-10)$root
  }
  lambda <- c(limit(1 - tail), limit(tail))
  ifelse(is.finite(lambda), lambda / (lambda + df1 + df2 + 1), 1)
}

# Rows of a table (data.frame) as named parallel vectors for the JSON envelope.
.ms_columns <- function(df) {
  out <- lapply(df, function(v) if (is.factor(v)) as.character(v) else as.vector(v))
  names(out) <- names(df)
  out
}
