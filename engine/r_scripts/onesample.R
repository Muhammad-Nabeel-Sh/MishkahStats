# Mishkah Stats — one-sample Hotelling T^2 handler.
#
# Input conventions (registered via r_runner.make_r_test):
#   * the multi-column role "variables" arrives as params[["roles"]][["variables"]]
#     (use .role_names(params, "variables")) with the selected columns in
#     params[["data"]] (use .frame_of(params, names)).
#   * the text option "mu" arrives as a top-level string of comma-separated
#     hypothesized means (use .onesample_mu).
#
# The CRAN Hotelling package implements the *two-sample* statistic
# (hotelling.test(x, y) / hotelling.stat) — its default method has no `mu`
# argument, so it cannot serve a one-sample test directly.  The one-sample test
# against a hypothesized mean vector is provided by
# SHT::mean1.1931Hotelling; we use it when available and otherwise fall back to
# the closed-form Hotelling T^2 (the statistic the Hotelling package
# generalises).  Both routes yield the same T^2 / F / p.

# Parse the comma-separated hypothesized-mean vector.  If the number of
# supplied values does not match the number of variables, fall back to zeros.
.onesample_mu <- function(params, p) {
  raw <- params[["mu"]]
  mu0 <- suppressWarnings(as.numeric(unlist(strsplit(
    paste(unlist(raw %||% ""), collapse = " "), "[,\\s]+"))))
  mu0 <- mu0[is.finite(mu0)]
  if (length(mu0) != p) mu0 <- rep(0, p)
  mu0
}

.register_actions(list(
  one_sample_hotelling = function(params) {
    .need("Hotelling")
    vars <- .role_names(params, "variables")
    if (length(vars) < 2) stop("select at least two numeric variables")
    df <- .frame_of(params, vars)
    if (!ncol(df)) stop("no data columns found")

    X <- as.matrix(df)
    storage.mode(X) <- "double"
    ok <- stats::complete.cases(X)
    X <- X[ok, , drop = FALSE]
    n <- nrow(X)
    p <- ncol(X)
    if (n <= p) stop("need more observations than variables")
    if (n < 3) stop("need at least 3 complete observations")

    mu0 <- .onesample_mu(params, p)
    xbar <- colMeans(X)

    # One-sample Hotelling T^2 against the hypothesized mean vector.
    T2 <- NA_real_
    pval <- NA_real_
    method <- "Hotelling T^2 (closed form)"
    if (requireNamespace("SHT", quietly = TRUE)) {
      ht <- tryCatch(SHT::mean1.1931Hotelling(X, mu0 = mu0),
                     error = function(e) NULL)
      if (!is.null(ht)) {
        T2 <- as.numeric(ht$statistic)
        pval <- as.numeric(ht$p.value)
        method <- "SHT::mean1.1931Hotelling"
      }
    }
    if (!is.finite(T2)) {
      S <- stats::cov(X)
      d <- xbar - mu0
      T2 <- as.numeric(n * drop(t(d) %*% solve(S) %*% d))
      method <- "Hotelling T^2 (closed form)"
    }

    df1 <- p
    df2 <- n - p
    f <- ((n - p) * T2) / (p * (n - 1))
    if (!is.finite(pval)) pval <- stats::pf(f, df1, df2, lower.tail = FALSE)

    list(
      t2 = T2, f = f, df1 = df1, df2 = df2, p = pval,
      n = n, n_vars = p,
      means = as.list(stats::setNames(as.numeric(xbar), vars)),
      mu = as.list(stats::setNames(as.numeric(mu0), vars)),
      method = method
    )
  }
))
