# Statistics Desktop - the model specification shared by the model builders.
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

# Each coding's columns are named by what its coefficient means.
.ms_contrast <- function(levels, coding) {
  n <- length(levels)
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

  y <- .as_column(params$data[[y_name]])
  if (is.logical(y)) y <- as.numeric(y)
  # A family may recode its outcome (two categories to 0/1) and validate it.
  if (!is.null(response_fn)) y <- response_fn(y, y_name)
  if (!is.numeric(y)) stop(sprintf("the response '%s' must be numeric", y_name), call. = FALSE)
  n_total <- length(y)
  d <- list(.y. = y)
  for (nm in covariates) {
    v <- .as_column(params$data[[nm]])
    if (is.logical(v)) v <- as.numeric(v)
    if (!is.numeric(v)) stop(sprintf("the covariate '%s' must be numeric", nm), call. = FALSE)
    d[[map[[nm]]]] <- v
  }
  for (nm in c(factors, groups)) d[[map[[nm]]]] <- .as_column(params$data[[nm]])
  w <- NULL
  if (length(weight)) {
    w <- suppressWarnings(as.numeric(.as_column(params$data[[weight]])))
    if (any(w < 0, na.rm = TRUE)) stop("weights cannot be negative", call. = FALSE)
    w[!is.na(w) & w == 0] <- NA_real_
    d$.w. <- w
  }
  exposure <- .role_names(params, "exposure")
  if (length(exposure)) {
    e <- suppressWarnings(as.numeric(.as_column(params$data[[exposure]])))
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

  coding <- as.character(params$contrast %||% "treatment")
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
    contrasts[[tok]] <- .ms_contrast(lv, coding)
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
  block_text <- as.character(params$blocks %||% "")
  block_text <- trimws(unlist(strsplit(block_text, "[\r\n;]+")))
  block_text <- block_text[nzchar(block_text)]
  terms_text <- trimws(as.character(params$terms %||% ""))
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
       intercept = !identical(params$intercept, FALSE), contrast = coding,
       contrasts = contrasts, sum_contrasts = sum_contrasts, kept = kept,
       n_total = n_total, n_excluded = n_total - nrow(d), unused = unused,
       missing_mode = missing_mode, imputable = imputable, missing_by_var = missing_by_var,
       # Imputation only runs when a predictor is actually missing in the rows kept.
       mi = length(imputable) > 0L && anyNA(d[, imputable, drop = FALSE]))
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
