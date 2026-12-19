# Mishkah Stats — Bayesian inference (R-backed via BayesFactor).
#
# Registers Bayes-factor + posterior actions: t-test, ANOVA, linear regression,
# correlation, and a binomial proportion. Each returns the BF10/BF01 and a
# posterior summary (mean, median, 95% credible interval) per parameter.
#
# Tier 1 additions: directional (interval-null) t-tests, contingency tables,
# all-subsets regression, general linear models with per-term evidence,
# meta-analysis of t-tests, and random-effects linear models.

# Parse a comma/space/semicolon separated string (or JSON list/vector) into a
# numeric vector. Used for the meta-analysis ``t`` / ``n`` inputs.
.numlist <- function(x) {
  if (is.null(x)) return(numeric(0))
  if (is.character(x)) {
    s <- paste(x, collapse = ",")
    parts <- unlist(strsplit(s, "[,;[:space:]]+"))
    parts <- parts[nzchar(parts)]
    return(suppressWarnings(as.numeric(parts)))
  }
  .numvec(x)
}

# Map a direction select / explicit nullInterval to BayesFactor's nullInterval.
.null_interval <- function(params) {
  ni <- params[["nullInterval"]]
  if (!is.null(ni) && length(ni) >= 2) {
    v <- suppressWarnings(as.numeric(unlist(ni, use.names = FALSE)))
    if (length(v) >= 2 && all(is.finite(v[1:2]))) return(v[1:2])
  }
  d <- params[["direction"]]
  if (is.null(d)) return(NULL)
  d <- as.character(d)[[1]]
  if (d == "greater") return(c(0, Inf))
  if (d == "less") return(c(-Inf, 0))
  NULL
}

# Posterior rows from an ``mcmc`` summary, handling both the multi-parameter
# (matrix) case and the single-parameter (named numeric vector) case — the
# meta-analytic t-test posterior returns a single ``delta`` column.
.bf_post_rows <- function(post, qu, st) {
  if (is.matrix(st)) {
    nm <- rownames(st)
    if (is.null(nm)) nm <- as.character(seq_len(nrow(st)))
    return(lapply(seq_along(nm), function(i) list(
      term = nm[i],
      mean = as.numeric(st[i, "Mean"]),
      median = as.numeric(qu[i, "50%"]),
      ci_low = as.numeric(qu[i, "2.5%"]),
      ci_high = as.numeric(qu[i, "97.5%"])
    )))
  }
  nm <- colnames(post)
  if (is.null(nm) || length(nm) != 1 || !nzchar(nm[[1]])) nm <- "parameter"
  list(list(
    term = nm[[1]],
    mean = as.numeric(st[["Mean"]]),
    median = as.numeric(qu[["50%"]]),
    ci_low = as.numeric(qu[["2.5%"]]),
    ci_high = as.numeric(qu[["97.5%"]])
  ))
}

# Summarise a BayesFactor object into a JSON-friendly list.
.bf_result <- function(bf, iterations = 10000, index = 1) {
  ex <- BayesFactor::extractBF(bf)
  bf10 <- as.numeric(ex$bf[index])
  post <- BayesFactor::posterior(
    bf, index = index, iterations = as.integer(iterations), progress = FALSE
  )
  sm <- summary(post)
  rows <- .bf_post_rows(post, sm$quantiles, sm$statistics)
  list(
    bf10 = bf10,
    bf01 = if (is.finite(bf10) && bf10 > 0) 1 / bf10 else NA_real_,
    posterior = rows,
    iterations = as.integer(iterations)
  )
}

# Rank a set of Bayes factors (``extractBF`` data.frame, rownames = model) into
# a ``models`` list ordered best-first with a vs-best ratio.
.bf_models <- function(ex, label_fn = NULL) {
  bfs <- as.numeric(ex$bf)
  nms <- rownames(ex)
  if (is.null(nms)) nms <- as.character(seq_along(bfs))
  if (!is.null(label_fn)) nms <- vapply(nms, label_fn, character(1))
  ord <- order(bfs, decreasing = TRUE, na.last = TRUE)
  bfs <- bfs[ord]; nms <- nms[ord]
  best <- if (length(bfs)) bfs[[1]] else NA_real_
  lapply(seq_along(bfs), function(i) list(
    model = nms[[i]],
    bf = bfs[[i]],
    vs_best = if (is.finite(best) && best > 0 && is.finite(bfs[[i]])) bfs[[i]] / best else NA_real_
  ))
}

# Sample size for the table: both group sizes for a two-sample test.
.ttest_n <- function(x, y, test) {
  if (startsWith(test, "two-sample")) paste(length(x), "+", length(y)) else length(x)
}

# Every Bayesian action samples (posterior draws, and Monte-Carlo Bayes
# factors for some models), so each runs from a reported seed.
.seeded <- function(fn) {
  force(fn)
  function(params) {
    seed <- .use_seed(params)
    out <- fn(params)
    if (is.list(out)) out$seed <- seed
    out
  }
}

.register_actions(lapply(list(
  bayes_ttest = function(params) {
    .need("BayesFactor")
    x <- .numvec(.vec(params, "x"))
    if (is.null(x) || length(x) < 3) stop("Need at least 3 observations.")
    y <- .numvec(.vec(params, "y"))
    it <- .num(params[["iterations"]], 10000)
    rscale <- .num(params[["rscale"]], 0.707)
    paired <- isTRUE(params[["paired"]])
    # Missing values: dropped from each group, or by complete pairs when paired.
    if (!is.null(y) && paired) {
      keep <- is.finite(x) & is.finite(y)
      x <- x[keep]
      y <- y[keep]
    } else {
      x <- x[is.finite(x)]
      if (!is.null(y)) y <- y[is.finite(y)]
    }
    if (!is.null(y) && length(y) > 2) {
      bf <- if (paired) BayesFactor::ttestBF(x = x, y = y, paired = TRUE, rscale = rscale)
            else BayesFactor::ttestBF(x = x, y = y, rscale = rscale)
      test <- if (paired) "paired" else "two-sample"
    } else {
      bf <- BayesFactor::ttestBF(x = x, mu = .num(params[["mu"]], 0), rscale = rscale)
      test <- "one-sample"
    }
    res <- .bf_result(bf, it)
    c(list(test = test, n = .ttest_n(x, y, test), method = "BayesFactor::ttestBF",
           rscale = rscale), res)
  },

  bayes_anova = function(params) {
    .need("BayesFactor")
    dv <- .role_names(params, "dv")[1]
    grp <- .role_names(params, "group")[1]
    df <- .frame_of(params, c(dv, grp))
    if (nrow(df) < 4) stop("Need at least 4 complete observations.")
    df[[grp]] <- factor(df[[grp]])
    f <- stats::as.formula(sprintf("%s ~ %s", .bq(dv), .bq(grp)))
    bf <- BayesFactor::anovaBF(f, data = df)
    res <- .bf_result(bf, .num(params[["iterations"]], 10000))
    c(list(test = "anova", n = nrow(df), method = "BayesFactor::anovaBF"), res)
  },

  bayes_regression = function(params) {
    .need("BayesFactor")
    dv <- .role_names(params, "dv")[1]
    preds <- .role_names(params, "predictors")
    df <- .frame_of(params, c(dv, preds))
    if (nrow(df) < length(preds) + 3) stop("Too few complete observations.")
    rhs <- paste(.bq(preds), collapse = " + ")
    f <- stats::as.formula(sprintf("%s ~ %s", .bq(dv), rhs))
    bf <- BayesFactor::lmBF(f, data = df)
    res <- .bf_result(bf, .num(params[["iterations"]], 10000))
    c(list(test = "regression", n = nrow(df), method = "BayesFactor::lmBF"), res)
  },

  bayes_correlation = function(params) {
    .need("BayesFactor")
    x <- .numvec(.vec(params, "x"))
    y <- .numvec(.vec(params, "y"))
    n <- min(length(x), length(y))
    x <- x[seq_len(n)]; y <- y[seq_len(n)]
    if (n < 4) stop("Need at least 4 paired observations.")
    bf <- BayesFactor::correlationBF(x, y)
    res <- .bf_result(bf, .num(params[["iterations"]], 10000))
    c(list(test = "correlation", n = n, method = "BayesFactor::correlationBF"), res)
  },

  bayes_proportion = function(params) {
    .need("BayesFactor")
    y <- .num(params[["successes"]], NA_real_)
    n <- .num(params[["n"]], NA_real_)
    p <- .num(params[["p"]], 0.5)
    if (!is.finite(y) || !is.finite(n) || n <= 0) stop("Provide successes and n.")
    bf <- BayesFactor::proportionBF(y = y, N = n, p = p)
    res <- .bf_result(bf, .num(params[["iterations"]], 10000))
    c(list(test = "proportion", n = n, method = "BayesFactor::proportionBF"), res)
  },

  # Directional / interval-null t-test: the BF quantifies evidence for a
  # *one-sided* (or interval) alternative vs its complement.
  bayes_ttest_directional = function(params) {
    .need("BayesFactor")
    x <- .numvec(.vec(params, "x"))
    if (is.null(x) || length(x) < 3) stop("Need at least 3 observations.")
    y <- .numvec(.vec(params, "y"))
    it <- .num(params[["iterations"]], 10000)
    rscale <- .num(params[["rscale"]], 0.707)
    ni <- .null_interval(params)
    if (is.null(ni)) ni <- c(0, Inf)
    if (!is.null(y) && length(y) > 2) {
      paired <- isTRUE(params[["paired"]])
      bf <- BayesFactor::ttestBF(
        x = x, y = y, paired = paired, nullInterval = ni, rscale = rscale
      )
      test <- if (paired) "paired (directional)" else "two-sample (directional)"
    } else {
      bf <- BayesFactor::ttestBF(
        x = x, mu = .num(params[["mu"]], 0), nullInterval = ni, rscale = rscale
      )
      test <- "one-sample (directional)"
    }
    res <- .bf_result(bf, it, index = 1)
    # bf[1]: delta in the interval vs delta = 0; bf[2]: the complement vs delta = 0.
    exb <- as.numeric(BayesFactor::extractBF(bf)$bf)
    res$bf_vs_complement <- if (length(exb) >= 2 && exb[2] > 0) exb[1] / exb[2] else NA_real_
    c(list(test = test, n = .ttest_n(x, y, test),
           method = "BayesFactor::ttestBF (interval null)",
           null_interval = ni, direction = paste(ni, collapse = ".."),
           rscale = rscale), res)
  },

  # Contingency-table BF under a chosen sampling plan.
  bayes_contingency = function(params) {
    .need("BayesFactor")
    row <- .role_names(params, "row")[1]
    col <- .role_names(params, "col")[1]
    df <- .frame_of(params, c(row, col))
    if (nrow(df) < 4) stop("Need at least 4 complete observations.")
    df[[row]] <- factor(df[[row]])
    df[[col]] <- factor(df[[col]])
    tab <- table(df[[row]], df[[col]])
    st <- as.character(params[["sampling"]] %||% "jointMulti")[[1]]
    if (!st %in% c("indepMulti", "jointMulti", "poisson", "hypergeom")) st <- "jointMulti"
    if (st == "indepMulti") {
      fm <- as.character(params[["fixed_margin"]] %||% "rows")[[1]]
      if (!fm %in% c("rows", "cols")) fm <- "rows"
      bf <- BayesFactor::contingencyTableBF(tab, sampleType = st, fixedMargin = fm)
    } else {
      bf <- BayesFactor::contingencyTableBF(tab, sampleType = st)
    }
    res <- .bf_result(bf, .num(params[["iterations"]], 10000))
    c(list(test = "contingency table", n = sum(tab),
           method = "BayesFactor::contingencyTableBF", sample_type = st), res)
  },

  # All-subsets regression: rank every predictor subset by its BF vs the null.
  bayes_regression_subsets = function(params) {
    .need("BayesFactor")
    dv <- .role_names(params, "dv")[1]
    preds <- .role_names(params, "predictors")
    if (!length(preds)) stop("Select at least one predictor.")
    df <- .frame_of(params, c(dv, preds))
    if (nrow(df) < length(preds) + 3) stop("Too few complete observations.")
    rhs <- paste(.bq(preds), collapse = " + ")
    f <- stats::as.formula(sprintf("%s ~ %s", .bq(dv), rhs))
    bf <- BayesFactor::regressionBF(f, data = df)
    ex <- BayesFactor::extractBF(bf)
    models <- .bf_models(ex)
    bfs <- vapply(models, function(m) m$bf, numeric(1))
    best <- if (length(bfs)) max(bfs, na.rm = TRUE) else NA_real_
    c(list(test = "all-subsets regression", n = nrow(df),
           method = "BayesFactor::regressionBF", models = models,
           bf10 = best, bf01 = if (is.finite(best) && best > 0) 1 / best else NA_real_,
           n_models = length(models), iterations = NA_integer_))
  },

  # General linear model: per-term inclusion evidence from the top-down analysis
  # plus the full-model BF.
  bayes_general = function(params) {
    .need("BayesFactor")
    dv <- .role_names(params, "dv")[1]
    preds <- .role_names(params, "predictors")
    if (!length(preds)) stop("Select at least one predictor.")
    df <- .frame_of(params, c(dv, preds))
    if (nrow(df) < length(preds) + 3) stop("Too few complete observations.")
    rhs <- paste(.bq(preds), collapse = " + ")
    f <- stats::as.formula(sprintf("%s ~ %s", .bq(dv), rhs))
    full_terms <- attr(stats::terms(f), "term.labels")
    bf <- BayesFactor::generalTestBF(f, data = df, whichModels = "top")
    ex <- BayesFactor::extractBF(bf)
    nms <- rownames(ex)
    if (is.null(nms)) nms <- as.character(seq_along(ex$bf))
    rows <- lapply(seq_along(nms), function(i) {
      num_terms <- trimws(strsplit(nms[[i]], "\\+")[[1]])
      omitted <- setdiff(full_terms, num_terms)
      inc <- if (is.finite(ex$bf[[i]]) && ex$bf[[i]] > 0) 1 / ex$bf[[i]] else NA_real_
      list(
        model = if (length(omitted)) paste(omitted, collapse = " + ") else nms[[i]],
        bf = inc, vs_best = NA_real_
      )
    })
    bfs <- vapply(rows, function(m) m$bf, numeric(1))
    ord <- order(bfs, decreasing = TRUE, na.last = TRUE)
    rows <- rows[ord]; bfs <- bfs[ord]
    best <- if (length(bfs)) bfs[[1]] else NA_real_
    rows <- lapply(rows, function(m) {
      m$vs_best <- if (is.finite(best) && best > 0 && is.finite(m$bf)) m$bf / best else NA_real_
      m
    })
    bf_full <- tryCatch(
      as.numeric(BayesFactor::extractBF(BayesFactor::lmBF(f, data = df))$bf[1]),
      error = function(e) NA_real_
    )
    c(list(test = "general linear model", n = nrow(df),
           method = "BayesFactor::generalTestBF", models = rows,
           bf_full = bf_full,
           bf10 = bf_full,
           bf01 = if (is.finite(bf_full) && bf_full > 0) 1 / bf_full else NA_real_,
           n_models = length(rows), iterations = NA_integer_))
  },

  # Bayesian meta-analysis of (one-sample) t statistics.
  bayes_meta_ttest = function(params) {
    .need("BayesFactor")
    tvec <- .numlist(params[["t"]])
    nvec <- .numlist(params[["n"]])
    if (length(tvec) < 1) stop("Provide at least one t statistic.")
    if (length(nvec) != length(tvec)) {
      stop("Provide one sample size per t statistic.")
    }
    if (any(!is.finite(tvec)) || any(!is.finite(nvec)) || any(nvec <= 1)) {
      stop("t statistics and sample sizes must be finite and n > 1.")
    }
    it <- .num(params[["iterations"]], 10000)
    rscale <- .num(params[["rscale"]], 0.707)
    ni <- .null_interval(params)
    args <- list(t = tvec, n1 = nvec, rscale = rscale)
    if (!is.null(ni)) args$nullInterval <- ni
    bf <- do.call(BayesFactor::meta.ttestBF, args)
    res <- .bf_result(bf, it, index = 1)
    c(list(test = "meta-analysis of t-tests", n = length(tvec),
           method = "BayesFactor::meta.ttestBF", rscale = rscale,
           direction = if (is.null(ni)) "two-sided" else paste(ni, collapse = "..")),
      res)
  },

  # Random-effects linear Bayes factor (single grouping factor).
  bayes_mixed = function(params) {
    .need("BayesFactor")
    dv <- .role_names(params, "dv")[1]
    preds <- .role_names(params, "predictors")
    rand <- .role_names(params, "random")[1]
    if (!length(preds)) stop("Select at least one predictor.")
    if (is.null(rand) || is.na(rand)) stop("Select a random grouping variable.")
    df <- .frame_of(params, c(dv, preds, rand))
    if (nrow(df) < length(preds) + 3) stop("Too few complete observations.")
    df[[rand]] <- factor(df[[rand]])
    rhs <- paste(.bq(c(preds, rand)), collapse = " + ")
    f <- stats::as.formula(sprintf("%s ~ %s", .bq(dv), rhs))
    rscale <- .num(params[["rscale"]], 0.354)
    bf <- BayesFactor::lmBF(f, data = df, whichRandom = rand, rscaleCont = rscale)
    res <- .bf_result(bf, .num(params[["iterations"]], 10000))
    c(list(test = "random-effects linear model", n = nrow(df),
           method = "BayesFactor::lmBF (random effects)",
           random = rand, rscale = rscale), res)
  }
), .seeded))
