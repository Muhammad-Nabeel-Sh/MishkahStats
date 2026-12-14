# Mishkah Stats — equivalence / TOST handlers (TOSTER).
#
# Input conventions (registered via r_runner.make_r_test):
#   * single-role columns arrive as params[["data"]][[role]] (use .vec(params, role))
#   * option fields arrive as top-level params (use .num / .text)
#
# The TOSTER 0.8 API still ships the classic flat-return helpers
# (TOSTpaired/TOSTone/TOSTtwo.prop); we suppress their deprecation warnings and
# read the flat fields directly.

.equivalence_result <- function(action, r, low, high, alpha, extra = list()) {
  tost_p <- max(c(r$TOST_p1, r$TOST_p2), na.rm = TRUE)
  equivalent <- is.finite(r$LL_CI_TOST) && is.finite(r$UL_CI_TOST) &&
    r$LL_CI_TOST >= low && r$UL_CI_TOST <= high
  c(list(
    estimate = r$diff %||% r$dif,
    low = low, high = high, alpha = alpha,
    ci_low = r$LL_CI_TOST, ci_high = r$UL_CI_TOST,
    p_nhst = r$NHST_p, tost_p = tost_p,
    equivalent = equivalent
  ), extra)
}

.register_actions(list(
  tost_paired = function(params) {
    .need("TOSTER")
    x <- .numvec(.vec(params, "x")); y <- .numvec(.vec(params, "y"))
    if (is.null(x) || is.null(y) || length(x) != length(y)) {
      stop("x and y must be paired columns of equal length")
    }
    ok <- is.finite(x) & is.finite(y); x <- x[ok]; y <- y[ok]
    if (length(x) < 3) stop("need at least 3 paired observations")
    low <- .num(params[["low"]], -0.5); high <- .num(params[["high"]], 0.5)
    alpha <- .num(params[["alpha"]], 0.05)
    # Bounds in the variable's units, as the result reports them (TOSTpaired takes
    # standardized dz bounds instead, which mislabelled the test).
    r <- suppressWarnings(TOSTER::TOSTpaired.raw(
      n = length(x), m1 = mean(x), m2 = mean(y),
      sd1 = stats::sd(x), sd2 = stats::sd(y), r12 = stats::cor(x, y),
      low_eqbound = low, high_eqbound = high, alpha = alpha,
      plot = FALSE, verbose = FALSE))
    .equivalence_result("tost_paired", r, low, high, alpha,
      extra = list(method = "TOST (paired, TOSTER)", n = length(x)))
  },

  tost_one = function(params) {
    .need("TOSTER")
    x <- .numvec(.vec(params, "x")); x <- x[is.finite(x)]
    if (length(x) < 3) stop("need at least 3 observations")
    mu <- .num(params[["mu"]], 0)
    low <- .num(params[["low"]], -0.5); high <- .num(params[["high"]], 0.5)
    alpha <- .num(params[["alpha"]], 0.05)
    r <- suppressWarnings(TOSTER::TOSTone(
      m = mean(x), mu = mu, sd = stats::sd(x), n = length(x),
      low_eqbound = low, high_eqbound = high, alpha = alpha,
      plot = FALSE, verbose = FALSE))
    .equivalence_result("tost_one", r, low, high, alpha,
      extra = list(method = "TOST (one-sample, TOSTER)", n = length(x), mu = mu))
  },

  tost_prop = function(params) {
    .need("TOSTER")
    p1 <- .num(params[["prop1"]], NA_real_); p2 <- .num(params[["prop2"]], NA_real_)
    n1 <- .num(params[["n1"]], NA_real_); n2 <- .num(params[["n2"]], NA_real_)
    if (any(!is.finite(c(p1, p2, n1, n2)))) stop("provide prop1, prop2, n1 and n2")
    low <- .num(params[["low"]], -0.1); high <- .num(params[["high"]], 0.1)
    alpha <- .num(params[["alpha"]], 0.05)
    r <- suppressWarnings(TOSTER::TOSTtwo.prop(
      prop1 = p1, prop2 = p2, n1 = n1, n2 = n2,
      low_eqbound = low, high_eqbound = high, alpha = alpha,
      plot = FALSE, verbose = FALSE))
    .equivalence_result("tost_prop", r, low, high, alpha,
      extra = list(method = "TOST (two proportions, TOSTER)",
                   prop1 = p1, prop2 = p2, n1 = n1, n2 = n2))
  }
))
