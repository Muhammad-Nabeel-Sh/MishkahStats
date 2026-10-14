# Statistics Desktop — Bayesian inference (R-backed via BayesFactor).
#
# Registers Bayes-factor + posterior actions: t-test, ANOVA, linear regression,
# correlation, and a binomial proportion. Each returns the BF10/BF01 and a
# posterior summary (mean, median, 95% credible interval) per parameter.

# Summarise a BayesFactor object into a JSON-friendly list.
.bf_result <- function(bf, iterations = 10000) {
  ex <- BayesFactor::extractBF(bf)
  bf10 <- as.numeric(ex$bf[1])
  post <- BayesFactor::posterior(bf, iterations = as.integer(iterations), progress = FALSE)
  sm <- summary(post)
  qu <- sm$quantiles
  st <- sm$statistics
  nm <- rownames(qu)
  rows <- lapply(seq_along(nm), function(i) list(
    term = nm[i],
    mean = as.numeric(st[i, "Mean"]),
    median = as.numeric(qu[i, "50%"]),
    ci_low = as.numeric(qu[i, "2.5%"]),
    ci_high = as.numeric(qu[i, "97.5%"])
  ))
  list(
    bf10 = bf10,
    bf01 = if (is.finite(bf10) && bf10 > 0) 1 / bf10 else NA_real_,
    posterior = rows,
    iterations = as.integer(iterations)
  )
}

.register_actions(list(
  bayes_ttest = function(params) {
    .need("BayesFactor")
    x <- .numvec(.vec(params, "x"))
    if (is.null(x) || length(x) < 3) stop("Need at least 3 observations.")
    y <- .numvec(.vec(params, "y"))
    it <- .num(params$iterations, 10000)
    if (!is.null(y) && length(y) > 2) {
      paired <- isTRUE(params$paired)
      bf <- if (paired) BayesFactor::ttestBF(x = x, y = y, paired = TRUE)
            else BayesFactor::ttestBF(x = x, y = y)
      test <- if (paired) "paired" else "two-sample"
    } else {
      bf <- BayesFactor::ttestBF(x = x, mu = .num(params$mu, 0))
      test <- "one-sample"
    }
    res <- .bf_result(bf, it)
    c(list(test = test, n = length(x), method = "BayesFactor::ttestBF"), res)
  },

  bayes_anova = function(params) {
    .need("BayesFactor")
    dv <- .role_names(params, "dv")[1]
    grp <- .role_names(params, "group")[1]
    df <- .frame_of(params, c(dv, grp))
    if (nrow(df) < 4) stop("Need at least 4 complete observations.")
    df[[grp]] <- factor(df[[grp]])
    f <- stats::as.formula(sprintf("`%s` ~ `%s`", dv, grp))
    bf <- BayesFactor::anovaBF(f, data = df)
    res <- .bf_result(bf, .num(params$iterations, 10000))
    c(list(test = "anova", n = nrow(df), method = "BayesFactor::anovaBF"), res)
  },

  bayes_regression = function(params) {
    .need("BayesFactor")
    dv <- .role_names(params, "dv")[1]
    preds <- .role_names(params, "predictors")
    df <- .frame_of(params, c(dv, preds))
    if (nrow(df) < length(preds) + 3) stop("Too few complete observations.")
    rhs <- paste(sprintf("`%s`", preds), collapse = " + ")
    f <- stats::as.formula(sprintf("`%s` ~ %s", dv, rhs))
    bf <- BayesFactor::lmBF(f, data = df)
    res <- .bf_result(bf, .num(params$iterations, 10000))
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
    res <- .bf_result(bf, .num(params$iterations, 10000))
    c(list(test = "correlation", n = n, method = "BayesFactor::correlationBF"), res)
  },

  bayes_proportion = function(params) {
    .need("BayesFactor")
    y <- .num(params$successes, NA_real_)
    n <- .num(params$n, NA_real_)
    p <- .num(params$p, 0.5)
    if (!is.finite(y) || !is.finite(n) || n <= 0) stop("Provide successes and n.")
    bf <- BayesFactor::proportionBF(y = y, N = n, p = p)
    res <- .bf_result(bf, .num(params$iterations, 10000))
    c(list(test = "proportion", n = n, method = "BayesFactor::proportionBF"), res)
  }
))
